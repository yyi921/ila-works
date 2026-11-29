"""Labour by event from a pay run's breakdown by date: the journal that tags the payroll journal already in Xero.

``/splittag --labour << breakdown by date.csv`` (optionally with the payroll journal's own file as well).

The payroll journal is posted in Xero by GL account and department, with no events on it. The breakdown by date says
which day every dollar was earned. This builds the journal that moves the labour onto events:

1. **Days to events.** Each breakdown row goes to its work date's event(s) by the Labour view's rule (event day, then
   bump day, then season; several events share equally), if its cost centre can go to an event (Admin > Labour >
   Cost accounts). A cost centre iLA doesn't have is treated as the one with the same first six characters. An event
   with no dates in iLA is dated from its code (261113PBR: 13 November, one day).
2. **The fortnight's on-costs** (rows with no employee: payroll tax, workcover) follow all wages on each date.
3. **The payroll journal** comes from its file if one is given, else from iLA's copy of Xero. Each of its lines is
   shared across events as its cost centre's rows are (its department's, when the journal has no cost centres).
4. **The journal built**: a credit per GL account and department for what goes to events (no event), and a debit per
   department and event, on the account in Labour settings ("Labour by event goes to", e.g. 6345) or, when that is
   blank, on each line's own account. What can't be tagged stays where it is.

It is saved as iLA's draft in the bucket of overlay journals (replaced each time the same pay run is sent). Nothing
is posted, and a draft copy of its file is registered for a look.
"""

import csv
import io
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction

from core import overlay
from core.event_dates import code_date
from core.models import Adjustment, AdjustmentLine, DimensionValue, Journal

from . import allocation
from .journal import _event_tracking, month_end
from .ledger import _date_texts, settings_for
from .models import CostAccount

ORIGIN = "labour-events"
ZERO, ONE, CENT = Decimal("0"), Decimal("1"), Decimal("0.01")
TOLERANCE = Decimal("0.05")
BREAKDOWN_COLUMNS = ("employee code", "work date", "cost centre", "gl account", "amount")
MAX_BYTES = 10 * 1024 * 1024


class EventJournalError(Exception):
    """The files can't be turned into the journal; the message says why, in plain English."""


@dataclass
class Row:
    """A breakdown row. ``employee`` is blank for the fortnight's on-costs."""

    employee: str
    day: date
    cost_centre: str
    account: str
    amount: Decimal


@dataclass
class JournalLine:
    account: str
    amount: Decimal
    department: str
    cost_centre: str = ""


@dataclass
class PayrollJournal:
    lines: list
    narration: str
    day: date
    tax_rate: str = ""
    where: str = ""  # "file" or "Xero"


@dataclass
class Plan:
    period_end: date
    breakdown_total: Decimal
    journal: PayrollJournal
    target: str  # the account the events' debits go to; "" = each line's own
    by_cost_centre: bool
    rows: list = field(default_factory=list)  # (account, department, value or None, amount)
    days: list = field(default_factory=list)  # (day, total, to events, why)
    groups: list = field(default_factory=list)  # (cost centre or department, breakdown, journal, share to events)
    notes: list = field(default_factory=list)

    @property
    def journal_total(self):
        return sum((line.amount for line in self.journal.lines), ZERO)

    @property
    def to_events(self):
        return sum((amount for _, _, value, amount in self.rows if value is not None), ZERO)

    def by_account(self):
        """[(account, in Xero now, this journal, after)]."""
        now, moved = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
        for line in self.journal.lines:
            now[line.account] += line.amount
        for account, _, _, amount in self.rows:
            moved[account] += amount
        return [(a, now[a], moved[a], now[a] + moved[a]) for a in sorted(set(now) | set(moved))]

    def by_event(self):
        """[(department, value, amount)] for the debits."""
        return [(dept, value, amount) for _, dept, value, amount in self.rows if value is not None]


# --- Reading the files ----------------------------------------------------------------------------------------------

def _text(upload):
    if upload.size > MAX_BYTES:
        raise EventJournalError("Files can be at most 10 MB.")
    data = upload.read()
    upload.seek(0)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _money(text):
    try:
        return Decimal(text.replace(",", "").replace("$", "").strip() or "0")
    except InvalidOperation:
        return None


def _day(text):
    try:
        d, m, y = (int(part) for part in text.strip().split("/"))
        return date(y if y > 99 else 2000 + y, m, d)
    except ValueError:
        return None


def is_breakdown(upload):
    return _text(upload)[:300].lower().lstrip().startswith("employee code")


def read_breakdown(upload):
    """The rows of a breakdown by date, checked against the file's own Subtotal."""
    table = list(csv.reader(io.StringIO(_text(upload))))
    if not table:
        raise EventJournalError(f"{upload.name} is empty.")
    head = [h.strip().lower() for h in table[0]]
    missing = [c for c in BREAKDOWN_COLUMNS if c not in head]
    if missing:
        raise EventJournalError(f"{upload.name} isn't a breakdown by date: it has no column called "
                                + ", ".join(f'"{c.capitalize()}"' for c in missing) + ".")
    at = {name: head.index(name) for name in BREAKDOWN_COLUMNS}
    rows, subtotal = [], None
    for number, cells in enumerate(table[1:], 2):
        if len(cells) > 1 and cells[1].strip().lower().startswith("subtotal"):
            subtotal = next((_money(c) for c in reversed(cells) if c.strip()), None)
            break
        if len(cells) <= at["amount"] or not cells[at["cost centre"]].strip():
            continue
        amount, text = _money(cells[at["amount"]]), cells[at["work date"]].strip()
        day = _day(text) if text else None
        if amount is None or (text and day is None):
            raise EventJournalError(f"{upload.name}, row {number}: the amount or the work date can't be read "
                                    "(dates are written 13/11/2026).")
        rows.append(Row(cells[at["employee code"]].strip(), day, cells[at["cost centre"]].strip(),
                        cells[at["gl account"]].strip(), amount))
    if not any(r.day for r in rows):
        raise EventJournalError(f"{upload.name} has no rows with a work date.")
    total = sum((r.amount for r in rows), ZERO)
    if subtotal is not None and abs(total - subtotal) > TOLERANCE:
        raise EventJournalError(f"{upload.name}: its rows add up to {total:,.2f} but its Subtotal says "
                                f"{subtotal:,.2f}.")
    return rows


def read_journal_file(upload, settings):
    """The payroll journal from its Xero import file. A cost centre in the last column (as TECC's file has) is kept,
    so each line is shared as its own cost centre is."""
    table = list(csv.reader(io.StringIO(_text(upload))))
    head = [h.strip().lower().lstrip("*") for h in table[0]] if table else []
    needed = ("narration", "date", "accountcode", "amount")
    if any(c not in head for c in needed):
        raise EventJournalError(f"{upload.name} isn't a journal in Xero's layout (it needs *Narration, *Date, "
                                "*AccountCode and *Amount).")
    at = {name: head.index(name) for name in head}
    lines, narration, day, tax = [], "", None, ""
    for number, cells in enumerate(table[1:], 2):
        if not any(c.strip() for c in cells):
            continue
        cells = cells + [""] * (len(head) - len(cells))
        amount = _money(cells[at["amount"]])
        if amount is None:
            raise EventJournalError(f"{upload.name}, row {number}: the amount can't be read.")
        narration = narration or cells[at["narration"]].strip()
        day = day or _day(cells[at["date"]])
        tax = tax or (cells[at["taxrate"]].strip() if "taxrate" in at else "")
        account = cells[at["accountcode"]].strip()
        if account == settings.credit_account:
            continue
        department = cells[at["trackingoption1"]].strip() if "trackingoption1" in at else ""
        # TECC's file carries the cost centre under TrackingOption2 with no TrackingName2: Xero ignores it.
        extra = cells[at["trackingoption2"]].strip() if "trackingoption2" in at else ""
        named = cells[at["trackingname2"]].strip() if "trackingname2" in at else ""
        lines.append(JournalLine(account, amount, department, "" if named else extra))
    if not lines or day is None:
        raise EventJournalError(f"{upload.name} has no journal lines with a date.")
    return PayrollJournal(lines, narration, day, tax, "file")


def journal_in_xero(org, settings, period_end):
    """The payroll journal for the pay run in iLA's copy of Xero, or None."""
    if not settings.journal_match:
        return None
    candidates = Journal.objects.filter(
        organisation=org, status=Journal.Status.POSTED, narration__icontains=settings.journal_match,
        date__range=(period_end - timedelta(days=7), period_end + timedelta(days=21)))
    texts = _date_texts(period_end)
    found = next((j for j in candidates.order_by("date", "pk") if any(t in j.narration for t in texts)), None)
    if found is None:
        return None
    lines = []
    for line in found.lines.select_related("account").prefetch_related("tracking__category"):
        if line.account.code == settings.credit_account:
            continue
        department = next((o.name for o in line.tracking.all()
                           if o.category.name.lower() == (settings.department_tracking or "").lower()), "")
        lines.append(JournalLine(line.account.code, line.amount, department))
    return PayrollJournal(lines, found.narration.strip(), found.date, settings.tax_rate, "Xero")


# --- Working it out -------------------------------------------------------------------------------------------------

class _CostCentres:
    """Whether a cost centre can go to an event and its department, from Admin > Labour > Cost accounts. One iLA
    doesn't have is treated as the one with the same first six characters."""

    def __init__(self, org):
        self.known = {c.code: c for c in CostAccount.objects.filter(organisation=org)}
        self.matched, self.unknown = {}, set()

    def _find(self, code):
        if code in self.known:
            return self.known[code]
        twin = next((c for key, c in sorted(self.known.items()) if key[:6] == code[:6]), None)
        if twin is None:
            self.unknown.add(code)
        else:
            self.matched[code] = twin.code
        return twin

    def taggable(self, code):
        found = self._find(code)
        return True if found is None else found.taggable

    def department(self, code):
        found = self._find(code)
        return found.department if found is not None else ""


def _calendar(dimension, first, last):
    """allocation.calendar, plus events with no dates in iLA, dated from their code as one-day events.
    Returns ({day: [(value, kind, offset)]}, the events dated from their code)."""
    on_day = allocation.calendar(dimension, first, last)
    assumed = []
    before, after = timedelta(days=dimension.bump_in_days), timedelta(days=dimension.bump_out_days)
    for value in DimensionValue.objects.filter(dimension=dimension, is_active=True, start_date__isnull=True):
        start = code_date(value.code)
        if start is None or start + after < first or start - before > last:
            continue
        assumed.append(value)
        day = max(first, start - before)
        while day <= min(last, start + after):
            on_day[day].append((value, "event" if day == start else "bump", (day - start).days))
            day += timedelta(days=1)
    return on_day, assumed


def _events_on(on_day, day):
    """([(value, share)], why) for a day, by the Labour view's rule."""
    if day is None:
        return [], "Undated"
    entries = on_day.get(day, [])
    for kind in ("event", "bump", "season"):
        found = [(v, offset) for v, k, offset in entries if k == kind]
        if not found:
            continue
        codes = ", ".join(v.code for v, _ in found)
        if kind == "bump":
            why = "; ".join(f"Bump-{'in ' if off < 0 else 'out +'}{off}: {v.code}" for v, off in found)
        else:
            why = f"{'Event day' if kind == 'event' else 'Season'}: {codes}"
        return [(v, ONE / len(found)) for v, _ in found], why + (" (split equally)" if len(found) > 1 else "")
    return [], "No event"


def plan(org, rows, journal, settings=None):
    settings = settings or settings_for(org)
    dimension = settings.event_dimension
    if dimension is None:
        raise EventJournalError("Choose the dimension labour is shared by (e.g. Event) in Labour settings first.")
    centres = _CostCentres(org)
    first, last = min(r.day for r in rows if r.day), max(r.day for r in rows if r.day)
    on_day, assumed = _calendar(dimension, first, last)
    by_cost_centre = all(line.cost_centre for line in journal.lines)

    def key(cost_centre):
        return cost_centre if by_cost_centre else centres.department(cost_centre)

    # Wages on each date by event (None: not to an event), which the fortnight's on-costs follow.
    wages = defaultdict(lambda: defaultdict(lambda: ZERO))
    wage_accounts = _wage_accounts(rows, journal)
    for r in rows:
        if r.employee and r.day and r.account in wage_accounts:
            shares = _events_on(on_day, r.day)[0] if centres.taggable(r.cost_centre) else []
            for value, share in shares or [(None, ONE)]:
                wages[r.day][value] += r.amount * share

    group_events = defaultdict(lambda: defaultdict(lambda: ZERO))  # key -> event -> amount (employees' rows)
    group_total = defaultdict(lambda: ZERO)
    on_cost_events = defaultdict(lambda: defaultdict(lambda: ZERO))  # (account, key) -> event -> amount
    on_cost_total = defaultdict(lambda: ZERO)
    day_total, day_events = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
    for r in rows:
        k = key(r.cost_centre)
        if not r.employee:
            base = wages.get(r.day, {})
            whole = sum(base.values(), ZERO)
            parts = [(v, a / whole) for v, a in base.items()] if whole else [(None, ONE)]
            on_cost_total[(r.account, k)] += r.amount
        elif not centres.taggable(r.cost_centre):
            parts = [(None, ONE)]
        else:
            parts = _events_on(on_day, r.day)[0] or [(None, ONE)]
        if r.employee:
            group_total[k] += r.amount
        day_total[r.day] += r.amount
        for value, share in parts:
            if value is None:
                continue
            day_events[r.day] += r.amount * share
            if r.employee:
                group_events[k][value] += r.amount * share
            else:
                on_cost_events[(r.account, k)][value] += r.amount * share

    # Each journal line is shared as its cost centre's (or department's) rows are.
    amounts, department_of = defaultdict(lambda: ZERO), {}
    for line in journal.lines:
        k = line.cost_centre if by_cost_centre else line.department
        amounts[(line.account, k)] += line.amount
        department_of[k] = line.department
    moving = defaultdict(lambda: ZERO)  # (account, department, value) -> amount leaving the account for the event
    for (account, k), amount in amounts.items():
        rest = amount - on_cost_total.get((account, k), ZERO)
        for value, part in on_cost_events.get((account, k), {}).items():
            moving[(account, department_of[k], value)] += part
        if group_total.get(k):
            for value, part in group_events[k].items():
                moving[(account, department_of[k], value)] += rest * part / group_total[k]

    target = (settings.event_account or "").strip()
    credits, debits = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
    for (account, department, value), amount in moving.items():
        amount = amount.quantize(CENT, ROUND_HALF_UP)
        credits[(account, department)] += amount
        debits[(target or account, department, value)] += amount
    p = Plan(last, sum((r.amount for r in rows), ZERO), journal, target, by_cost_centre)
    p.rows = [(account, department, None, -amount) for (account, department), amount in sorted(credits.items())
              if amount]
    p.rows += [(account, department, value, amount) for (account, department, value), amount
               in sorted(debits.items(), key=lambda item: (item[0][0], item[0][1], item[0][2].code)) if amount]

    for day in sorted(d for d in day_total if d):
        p.days.append((day, day_total[day], day_events[day], _events_on(on_day, day)[1]))
    if None in day_total:
        p.days.append((None, day_total[None], ZERO, "Undated"))
    for k in sorted(set(group_total) | {k for _, k in amounts}):
        booked = (sum((a for (_, j), a in amounts.items() if j == k), ZERO)
                  - sum((a for (_, j), a in on_cost_total.items() if j == k), ZERO))
        share = sum(group_events[k].values(), ZERO) / group_total[k] if group_total.get(k) else None
        p.groups.append((k or "(no department)", group_total.get(k, ZERO), booked, share))
    _notes(p, centres, assumed, moving, journal, settings)
    return p


def _wage_accounts(rows, journal):
    """The accounts where the breakdown and the journal agree in total: wages and leave taken, which the fortnight's
    on-costs follow. (Leave accruals and on-costs are booked to different accounts in the two.)"""
    ours, theirs = defaultdict(lambda: ZERO), defaultdict(lambda: ZERO)
    for r in rows:
        if r.employee:
            ours[r.account] += r.amount
    for line in journal.lines:
        theirs[line.account] += line.amount
    same = {a for a in ours if abs(ours[a] - theirs.get(a, ZERO)) <= TOLERANCE and ours[a] > 0}
    return same or set(ours)


def _notes(p, centres, assumed, moving, journal, settings):
    difference = p.breakdown_total - p.journal_total
    if abs(difference) > TOLERANCE:
        p.notes.append(("warning", f"The breakdown ({p.breakdown_total:,.2f}) and the payroll journal "
                                   f"({p.journal_total:,.2f}) differ by {difference:,.2f}: check they are the same "
                                   "pay run."))
    off = [f"{k} {booked - ours:,.2f}" for k, ours, booked, _ in p.groups if abs(booked - ours) > TOLERANCE]
    if off:
        p.notes.append(("warning", ("Cost centres" if p.by_cost_centre else "Departments") + " where the journal "
                        "and the breakdown differ (journal less breakdown): " + "; ".join(off) + ". Check the "
                        "departments in Admin > Labour > Cost accounts."))
    if assumed:
        p.notes.append(("info", "Dated from their code, as one-day events (they have no dates in iLA): "
                        + ", ".join(f"{v.code} {code_date(v.code):%d/%m/%Y}" for v in assumed) + "."))
    used = {value for (_, _, value) in moving}
    no_option = sorted(v.code for v in used if not v.tracking_option_id)
    if no_option:
        p.notes.append(("warning", "Not an Event option in Xero, so Xero will reject these lines until it is added: "
                        + ", ".join(no_option) + "."))
    if centres.matched:
        p.notes.append(("info", "Cost centres treated as another (same first six characters): "
                        + ", ".join(f"{a} as {b}" for a, b in sorted(centres.matched.items())) + "."))
    if centres.unknown:
        p.notes.append(("warning", "Cost centres not in iLA, taken as able to go to an event: "
                        + ", ".join(sorted(centres.unknown)) + ". Add them in Admin > Labour > Cost accounts."))
    untaggable = sorted(c.code for c in centres.known.values() if not c.taggable)
    if untaggable:
        p.notes.append(("info", "Not shared out by event (Cost accounts): " + ", ".join(untaggable) + "."))
    p.notes.append(("info", "Labour by event goes to " + (f"{p.target} (Labour settings)." if p.target else
                    "each line's own account (set an account in Labour settings to gather it in one).")))


# --- Saving it as iLA's draft ---------------------------------------------------------------------------------------

def _option(value):
    return value.tracking_option.name if value.tracking_option_id else value.code


@transaction.atomic
def save(org, user, p, evidence=""):
    """Keep the journal in the bucket as iLA's draft, replacing the one made earlier for the same pay run."""
    if not p.rows:
        raise EventJournalError("Nothing in this pay run goes to an event: check the event dates (Admin > "
                                "Dimension values) and the cost accounts.")
    settings = settings_for(org)
    ref = p.period_end.isoformat()
    existing = Adjustment.objects.filter(organisation=org, origin=ORIGIN, origin_ref=ref)
    locked = existing.exclude(status=Adjustment.Status.DRAFT).first()
    if locked is not None:
        raise EventJournalError(f"{locked.reference} for this pay run is already To be posted. Take it back to draft "
                                f"in /OJ (back {locked.number}) before building it again.")
    adj = existing.filter(made_by__isnull=True).first() or Adjustment(organisation=org, origin=ORIGIN,
                                                                      origin_ref=ref)
    adj.date, adj.period_end = p.journal.day, month_end(p.journal.day)
    adj.narration = f"Labour by event: {p.journal.narration}"[:255]
    adj.evidence = evidence[:255]
    adj.save()
    adj.lines.all().delete()
    event_name, tax = _event_tracking(settings), p.journal.tax_rate or settings.tax_rate
    AdjustmentLine.objects.bulk_create(
        AdjustmentLine(
            adjustment=adj, line_number=number, account_code=account, amount=amount, tax_rate=tax,
            description=(f"Labour by event: {value.code}" if value else "Labour moved to events")[:255],
            tracking_name1=settings.department_tracking if department else "", tracking_option1=department,
            tracking_name2=(event_name or "Event") if value else "", tracking_option2=_option(value) if value else "",
            value=value)
        for number, (account, department, value, amount) in enumerate(p.rows, 1))
    overlay.record(adj, user, f"labour by event from {evidence or 'the breakdown by date'}")
    return adj
