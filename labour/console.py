"""/labour in the console: upload a pay-run file (<<) or list the pay runs.

``/labour << breakdown.xlsx``  reads the file into the labour ledger, then shows what it adds up to by cost account
                               and against the payroll journal posted in Xero for the same pay run.
``/labour``                    lists the latest pay runs.
``/labour --<month>``          the month's labour: pay runs (their days in the month) and the estimate for days with
                               no pay run yet, against Xero; then by department, event and pay run.
"""

from datetime import timedelta

from django.urls import reverse

from console.output import DATE, MONEY, NUMBER, PCT, TEXT, Column, Figure, Figures, Note, Result, Table
from console.registry import CommandError, read_params
from xero.api import XeroAPIError
from xero.sync import copy_period

from . import event_journal, journal, ledger
from . import review as labour_review
from .micropay import FileError
from .models import PayRun

TITLE = "/labour"
RECENT = 12


def run(ctx, cmd):
    if ctx.organisation is None:
        raise CommandError("No organisation selected. Use /orgs to list them and /use <name> to pick one.")
    if cmd.text:
        raise CommandError(f'Put every option after "--", e.g. /labour --{cmd.text}.')
    params = read_params(cmd, ctx, period=True)
    if ctx.input_file is not None:
        if params.period:
            raise CommandError("A pay-run file says its own period: drop the period, e.g. /labour << file.xlsx.")
        return _upload(ctx, ctx.input_file)
    if params.period:
        return _review(ctx, params.period)
    return _list(ctx, None)


def _upload(ctx, upload):
    if not upload.name.lower().endswith((".xlsx", ".xlsm")):
        raise CommandError(f"{upload.name} isn't an Excel workbook. Upload the Micropay employee breakdown (.xlsx) "
                           "as it came.")
    try:
        result = ledger.upload(ctx.organisation, ctx.user, upload.name, upload.read())
    except FileError as exc:
        raise CommandError(f"{upload.name}: {exc}") from None
    run = result.run
    settings = ledger.settings_for(ctx.organisation)
    xero_note = _refresh_journals(ctx, run)
    result.learned += ledger.match_xero(run, settings)

    title = "Unchanged" if result.unchanged else "Replaced" if result.replaced else "Saved"
    out = Result(f"{TITLE} · {title}: pay run ending {run.period_end:%d/%m/%Y}", subtitle=run.file_name)
    figures = [Figure("Days worked", f"{run.period_start:%d/%m/%Y} – {run.period_end:%d/%m/%Y}", TEXT),
               Figure("Pay date", run.pay_date, DATE), Figure("Employees", run.employee_count, NUMBER),
               Figure("Lines", run.line_count, NUMBER), Figure("Total (before on-costs)", run.total)]
    if run.summary_total is not None:
        figures.append(Figure("Summary sheet", run.summary_total,
                              detail="Ties" if run.summary_total == run.total else "Doesn't tie"))
    out.add(Figures(figures))
    _cost_account_table(out, run)
    _xero_table(out, run, settings)
    if xero_note:
        out.add(Note(xero_note, "warning"))
    unset = [c for c in result.new_components if not c.gl_account]
    if unset:
        out.add(Note("New pay components without a GL account: " + ", ".join(c.code for c in unset)
                     + ". Give each a GL account in admin (Labour → Pay components).", "warning"))
        out.link = reverse("admin:labour_paycomponent_changelist") + "?mapping=missing"
        out.link_text = "Set up the new pay components"
    if result.new_cost_accounts:
        out.add(Note("New cost accounts: " + ", ".join(str(c) for c in result.new_cost_accounts)
                     + ". Give each a department and say whether it can go to an event, in admin (Labour → Cost "
                     "accounts).", "warning"))
        out.link = reverse("admin:labour_costaccount_changelist") + "?mapping=missing"
        out.link_text = "Set up the new cost accounts"
    for text in result.warnings + result.learned:
        out.add(Note(text, "warning"))
    summary, problems = journal.upload_notes(run, ctx.user)
    out.add(Note(summary))
    for text in problems:
        out.add(Note(text, "warning"))
    out.add(Note("Only each employee's code and name are kept from the file. Uploading the same pay run again "
                 "replaces it."))
    return out


def _refresh_journals(ctx, run):
    """Copy Xero's journals around the pay run's end so a just-posted payroll journal is found."""
    try:
        copy_period(ctx.organisation, ctx.source, ("journals",), run.period_end - timedelta(days=7),
                    run.period_end + timedelta(days=21))
    except XeroAPIError as exc:
        return f"Xero couldn't be read ({exc}), so the comparison uses iLA's last copy of Xero's journals."
    return ""


def _cost_account_table(out, run):
    table = out.add(Table([Column("Cost account"), Column("Department"), Column("Can go to an event"),
                           Column("Employees", NUMBER), Column("Hours", NUMBER), Column("Amount", MONEY)],
                          title="By cost account"))
    for account, employees, hours, amount in ledger.by_cost_account(run):
        table.add(str(account), account.department or "Not set", "Yes" if account.taggable else "No", employees,
                  hours, amount)
    table.add("Total", "", "", run.employee_count, None, run.total, total=True)
    table = out.add(Table([Column("Pay component"), Column("GL"), Column("Hours", NUMBER), Column("Amount", MONEY)],
                          title="By pay component"))
    for component, hours, amount in ledger.by_component(run):
        table.add(str(component), component.gl_account or "Not set", hours, amount)
    table.add("Total", "", None, run.total, total=True)


def _xero_table(out, run, settings):
    found = ledger.xero_comparison(run, settings)
    if found is None:
        gl, on_costs = ledger.by_gl(run, settings)
        table = out.add(Table([Column("GL"), Column("Amount", MONEY)],
                              title="By GL account (not in Xero yet)"))
        for code, amount in sorted(gl.items()):
            table.add(code, amount)
        for cost, amount in on_costs:
            table.add(f"{cost.account} {cost.name}" + (f" at {cost.rate * 100:.3f}%" if cost.rate is not None
                                                       else " (rate not set)"), amount)
        return
    rows, (ila, xero, diff) = found
    table = out.add(Table([Column("GL"), Column("Account"), Column("iLA", MONEY), Column("Xero", MONEY),
                           Column("Difference", MONEY)],
                          title=f"Against Xero: {run.xero_journal.narration.strip()}"))
    for code, name, a, b, d in rows:
        table.add(code, name, a, b, d, tone="" if not d else "warn")
    table.add("Total", "", ila, xero, diff, total=True)


def _list(ctx, period):
    runs = PayRun.objects.filter(organisation=ctx.organisation).select_related("xero_journal")
    if period:
        runs = ledger.runs_touching(ctx.organisation, period.start, period.end).select_related("xero_journal")
    else:
        runs = runs[:RECENT]
    out = Result(TITLE, subtitle=f"Pay runs touching {period.label}" if period else "Latest pay runs")
    table = out.add(Table([Column("Pay run ending", DATE), Column("Days worked from", DATE), Column("Pay date", DATE),
                           Column("Employees", NUMBER), Column("Total", MONEY), Column("In Xero"),
                           Column("Difference to Xero", MONEY)]))
    settings = ledger.settings_for(ctx.organisation)
    for run in runs:
        found = ledger.xero_comparison(run, settings) if run.xero_journal_id else None
        table.add(run.period_end, run.period_start, run.pay_date, run.employee_count, run.total,
                  "Yes" if found else "Not yet", found[1][2] if found else None)
    if not table.rows:
        out.add(Note("No pay runs yet. Upload the payroll file for a pay run with /labour << breakdown.xlsx.",
                     "warning"))
    else:
        out.add(Note("Upload another pay run with /labour << breakdown.xlsx. Each pay run's lines are in admin "
                     "(Labour → Pay runs)."))
    return out


def _review(ctx, period):
    r = labour_review.month_review(ctx.organisation, period.start, period.end)
    out = Result(f"{TITLE} · {period.label}", subtitle=f"Labour accounts: {r.accounts_label} ({r.accounts_how})")
    stub = (f"{r.stub_days[0]:%d/%m}–{r.stub_days[-1]:%d/%m}" if r.stub_days else "")
    table = out.add(Table([Column("Line"), Column("$", MONEY)]))
    table.add(f"Labour per pay runs ({period.label} days)", r.pay_runs)
    if r.stub_days:
        table.add(f"Estimate, no pay run yet ({stub})", r.estimate_total)
    table.add("Labour for the month", r.month_total, total=True)
    table.add("In Xero now", r.xero)
    table.add("Difference", r.difference, total=True)
    for run, amount, in_xero in r.runs:
        if not in_xero and amount:
            table.add(f"  of which: pay run {run.period_end:%d/%m} not in Xero", amount)
    if r.stub_days:
        table.add(f"  of which: estimate {stub}", r.estimate_total)
    table.add("  of which: other (accruals, reversals, timing, mapping)", r.other)

    accounts = out.add(Table([Column("Account"), Column("Pay-run journals", MONEY), Column("In Xero", MONEY),
                              Column("Difference", MONEY)], title="By account"))
    for code in sorted(set(r.journal_by_account) | set(r.xero_by_account)):
        a, x = r.journal_by_account.get(code, 0), r.xero_by_account.get(code, 0)
        accounts.add(code, a, x, a - x, tone="warn" if a != x else "")
    a, x = sum(r.journal_by_account.values()), sum(r.xero_by_account.values())
    accounts.add("Total", a, x, a - x, total=True)

    departments = out.add(Table([Column("Department"), Column("Employees", NUMBER), Column("Hours", NUMBER),
                                 Column("$", MONEY)], title="By department (pay runs)"))
    for name, employees, hours, amount in r.departments:
        departments.add(name, employees, hours, amount)
    departments.add("Total", None, None, sum(d[3] for d in r.departments), total=True)

    events = out.add(Table([Column("Event"), Column("$", MONEY), Column("Share", PCT)], title="By event (pay runs)"))
    event_total = sum(a for _, a in r.events) + r.unassigned
    for value, amount in r.events:
        events.add(f"{value.code} {value.name}" if value.name != value.code else value.code, amount,
                   amount / event_total if event_total else None)
    events.add("Unassigned", r.unassigned, r.unassigned / event_total if event_total else None)
    events.add("Total", event_total, 1 if event_total else None, total=True)

    runs = out.add(Table([Column("Pay run ending", DATE), Column("Days worked from", DATE),
                          Column(f"{period.label} days", MONEY), Column("In Xero")], title="By pay run"))
    for run, amount, in_xero in r.runs:
        runs.add(run.period_end, run.period_start, amount, "Yes" if in_xero else "Not yet")
    if r.estimate:
        out.add(Note(f"{r.estimate.reference}: {r.estimate.narration}, {r.estimate.evidence}. "
                     f"{r.estimate.note} A draft overlay journal; replaced when the pay run arrives."))
    out.add(Note("Employees and days: Admin → Labour → Labour view. Share labour out by event: "
                 f"/splittag --labour --{period.label}."))
    out.link = reverse("admin:labour_view") + f"?organisation={ctx.organisation.pk}&month={period.start:%Y-%m}"
    out.link_text = "Open the Labour view"
    return out


# --- /splittag --labour << breakdown by date.csv ----------------------------------------------------------------------

def events_from_breakdown(ctx, files):
    """Build the journal that tags a pay run's payroll journal by event, from its breakdown by date (and, if given,
    the payroll journal's own file), and keep it as iLA's draft in the bucket."""
    from core import overlay  # noqa: PLC0415

    org = ctx.organisation
    settings = ledger.settings_for(org)
    try:
        breakdown = [f for f in files if event_journal.is_breakdown(f)]
        others = [f for f in files if f not in breakdown]
        if len(breakdown) != 1:
            raise event_journal.EventJournalError(
                "Choose the pay run's breakdown by date (a CSV starting with Employee code, Employee, Work date), "
                "and, if you have it, the payroll journal's file.")
        rows = event_journal.read_breakdown(breakdown[0])
        period_end = max(r.day for r in rows if r.day)
        if others:
            payroll = event_journal.read_journal_file(others[0], settings)
        else:
            payroll = event_journal.journal_in_xero(org, settings, period_end)
            if payroll is None:
                copy_period(org, ctx.source, ["journals"], period_end - timedelta(days=7),
                            period_end + timedelta(days=21))
                payroll = event_journal.journal_in_xero(org, settings, period_end)
        if payroll is None:
            raise event_journal.EventJournalError(
                f"The payroll journal for the pay run ending {period_end:%d/%m/%Y} isn't in Xero yet (iLA looks for "
                f'"{settings.journal_match}" and the date in the narration). Import it into Xero first, or choose '
                "its file together with the breakdown.")
        plan = event_journal.plan(org, rows, payroll, settings)
        adj = event_journal.save(org, ctx.user, plan, evidence=breakdown[0].name)
    except event_journal.EventJournalError as exc:
        raise CommandError(str(exc)) from None
    except XeroAPIError as exc:
        raise CommandError(f"Couldn't read the payroll journal from Xero: {exc}") from None
    copy = overlay.draft_copy(org, ctx.user, [adj])

    total = plan.journal_total
    result = Result(f"Labour by event: pay run ending {plan.period_end:%d/%m/%Y}",
                    subtitle=f"{org.name} · payroll journal from {'its file' if payroll.where == 'file' else 'Xero'} "
                             f"· {adj.reference} is iLA's draft: nothing is posted")
    result.add(Figures([
        Figure("Breakdown by date", plan.breakdown_total),
        Figure("Payroll journal", total, detail=payroll.narration[:60]),
        Figure("To events", plan.to_events, detail=f"{plan.to_events / total:.1%} of the pay run" if total else ""),
        Figure("Left untagged", total - plan.to_events),
        Figure("Journal", adj.reference, TEXT, detail=f"{len(plan.rows)} lines, dated {adj.date:%d/%m/%Y}"),
    ]))

    events = sorted({value for _, value, _ in plan.by_event()}, key=lambda v: v.code)
    table = result.add(Table([Column("Department")] + [Column(v.code, MONEY) for v in events]
                             + [Column("To events", MONEY)],
                             title=f"Debits by department and event ({plan.target or 'each line\'s own account'})"))
    by = {}
    for department, value, amount in plan.by_event():
        by[(department, value.pk)] = by.get((department, value.pk), 0) + amount
    departments = sorted({d for d, _ in by})
    for department in departments:
        cells = [by.get((department, v.pk), 0) for v in events]
        table.add(department or "(no department)", *cells, sum(cells))
    cells = [sum(by.get((d, v.pk), 0) for d in departments) for v in events]
    table.add("Total", *cells, sum(cells), total=True)

    table = result.add(Table([Column("Account"), Column("In Xero now", MONEY), Column("This journal", MONEY),
                              Column("After", MONEY)], title="By account"))
    rows_by_account = plan.by_account()
    for account, now, moved, after in rows_by_account:
        table.add(account, now, moved, after)
    table.add("Total", sum(r[1] for r in rows_by_account), sum(r[2] for r in rows_by_account),
              sum(r[3] for r in rows_by_account), total=True)

    table = result.add(Table([Column("Work date"), Column("Day"), Column("Breakdown", MONEY),
                              Column("To events", MONEY), Column("Why")], title="Days and events"))
    for day, amount, to_events, why in plan.days:
        table.add(f"{day:%d/%m/%Y}" if day else "Undated", f"{day:%a}" if day else "", amount, to_events, why)
    table.add("Total", "", sum(d[1] for d in plan.days), sum(d[2] for d in plan.days), "", total=True)

    table = result.add(Table([Column("Cost centre" if plan.by_cost_centre else "Department"),
                              Column("Breakdown", MONEY), Column("Payroll journal", MONEY),
                              Column("Difference", MONEY), Column("To events", PCT)],
                             title="Tie-out: the breakdown's rows against the payroll journal's lines"))
    for name, ours, booked, share in plan.groups:
        table.add(name, ours, booked, booked - ours, share)

    for level, text in plan.notes:
        result.add(Note(text, level))
    result.add(Note(f"{adj.reference} is in the bucket of overlay journals as iLA's draft. Open it with /OJ "
                    f"--{adj.period_end:%b %Y}; generating its Xero file there makes it To be posted. The download "
                    "here is a draft copy: it changes nothing."))
    result.link = reverse("console:file_download", args=[copy.pk])
    result.link_text = f"Download {copy.file_name}"
    return result
