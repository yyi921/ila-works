"""/splittag --labour << breakdown by date: the journal that tags the payroll journal already in Xero by event."""

import csv
import io
from datetime import date
from decimal import Decimal as D

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.models import (
    Account,
    Adjustment,
    Dimension,
    DimensionValue,
    ImportFile,
    Journal,
    JournalLine,
    Organisation,
    TrackingCategory,
    TrackingOption,
)
from labour import ledger
from labour.models import CostAccount

FB, EH = "Food and Beverage Services", "Event Hire & Service Recoveries"
HEAD = ("Employee code,Employee,Work date,Day,Cost centre,Cost centre description,Pay code,Pay code description,"
        "GL account,Hours,Amount,How dated")
# 13 Nov is 261113PBR's day (dated from its code), 3 Nov is 261103FIR's, 10 Nov has no event.
ROWS = [
    "1,Ann Lee,13/11/2026,Fri,700-3000,TECC - F&B Service,Normal,Normal Pay,6345,8,600.00,Date in IQB",
    "1,Ann Lee,10/11/2026,Tue,700-3000,TECC - F&B Service,Normal,Normal Pay,6345,6,400.00,Date in IQB",
    "2,Bo Chen,13/11/2026,Fri,700-2100,TECC - Fixed Wages,Normal,Normal Pay,6345,8,1000.00,Date in IQB",
    "3,Cy Dunn,3/11/2026,Tue,700-50ST,TECC - Steward,Normal,Normal Pay,6345,4,200.00,Date in IQB",
    "1,Ann Lee,13/11/2026,Fri,700-3000,,Super,Superannuation,6370,,60.00,Fortnight amount split by wages",
    "1,Ann Lee,10/11/2026,Tue,700-3000,,Super,Superannuation,6370,,40.00,Fortnight amount split by wages",
    ",,13/11/2026,Fri,700-2100,,,Labour - Payroll Tax,6335,,80.00,Fortnight amount split by wages",
    ",,10/11/2026,Tue,700-2100,,,Labour - Payroll Tax,6335,,20.00,Fortnight amount split by wages",
    ",,3/11/2026,Tue,700-2100,,,Labour - Payroll Tax,6335,,10.00,Fortnight amount split by wages",
]
NARRATION = "Ville for TECC Payroll Journal FNE: 13/11/2026"
# The payroll journal books super and payroll tax a little differently from the breakdown; the total is the same.
JOURNAL = [("6345", "1000.00", FB, "700-3000"), ("6345", "1000.00", EH, "700-2100"), ("6345", "200.00", FB, "700-50ST"),
           ("6370", "110.00", FB, "700-3000"), ("6335", "100.00", EH, "700-2100"), ("2350", "-2410.00", "", "")]


def breakdown(rows=ROWS, subtotal="2410.00", name="breakdown by date.csv"):
    text = "\n".join([HEAD, *rows, f",Subtotal (ex GST),,,,,,,,,{subtotal}", "", "Totals by work date"])
    return SimpleUploadedFile(name, text.encode(), content_type="text/csv")


def journal_file(name="journal.csv"):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["*Narration", "*Date", "Description", "*AccountCode", "*TaxRate", "*Amount", "TrackingName1",
                     "TrackingOption1", "TrackingOption2"])
    for code, amount, department, cost_centre in JOURNAL:
        writer.writerow([NARRATION, "13/11/2026", NARRATION, code, "BAS Excluded", amount,
                         "Departments" if department else "", department, cost_centre])
    return SimpleUploadedFile(name, out.getvalue().encode(), content_type="text/csv")


@pytest.fixture
def org(db):
    user = get_user_model().objects.create_user("finance", password="pw")
    org = Organisation.objects.create(name="TECC")
    org.members.add(user)
    for code, name, kind in (("6345", "Wages", "expense"), ("6370", "Superannuation", "expense"),
                             ("6335", "Payroll tax", "expense"), ("2350", "Payroll Clearing", "liability")):
        Account.objects.create(organisation=org, code=code, name=name, account_class=kind)
    departments = TrackingCategory.objects.create(organisation=org, name="Departments", source_system="xero",
                                                  source_id="tc-d")
    for number, name in enumerate((FB, EH)):
        TrackingOption.objects.create(organisation=org, category=departments, name=name, source_system="xero",
                                      source_id=f"to-d{number}")
    events = TrackingCategory.objects.create(organisation=org, name="Event", source_system="xero", source_id="tc-e")
    dim = Dimension.objects.create(organisation=org, code="event", name="Event", tracking_category=events)
    pbr = TrackingOption.objects.create(organisation=org, category=events, name="261113PBR", source_system="xero",
                                        source_id="to-pbr")
    DimensionValue.objects.create(organisation=org, dimension=dim, code="261113PBR", name="PBR", tracking_option=pbr)
    DimensionValue.objects.create(organisation=org, dimension=dim, code="261103FIR", name="Fire Game 2",
                                  start_date=date(2026, 11, 3))  # only in iLA: no Xero option
    for code, department, taggable in (("700-3000", FB, True), ("700-2100", EH, False), ("700-5000", FB, True)):
        CostAccount.objects.create(organisation=org, code=code, department=department, taggable=taggable)
    settings = ledger.settings_for(org)
    settings.event_account = "6345"
    settings.save()
    assert (settings.credit_account, settings.department_tracking) == ("2350", "Departments")
    return org, user


@pytest.fixture
def client(client, org):
    client.force_login(org[1])
    return client


def say(client, text, files=()):
    data = client.post("/console/run/", {"command": text, "file": list(files)}).json()
    assert data["ok"], data
    return data["result"]


def error(client, text, files=()):
    data = client.post("/console/run/", {"command": text, "file": list(files)}).json()
    assert not data["ok"]
    return data["error"]


def notes(result):
    return " ".join(b["text"] for b in result["blocks"] if b["type"] == "note")


def table(result, title):
    found = next(b for b in result["blocks"] if b["type"] == "table" and b["title"].startswith(title))
    return [r["cells"] for r in found["rows"]]


def lines_of(adj):
    return [(l.account_code, l.tracking_option1, l.tracking_option2, l.amount) for l in adj.lines.all()]


def test_labour_moves_to_events_by_work_date_and_the_rest_stays(client, org):
    result = say(client, "/splittag --labour << breakdown.csv", [breakdown(), journal_file()])
    assert result["title"] == "Labour by event: pay run ending 13/11/2026"
    assert "payroll journal from its file" in result["subtitle"] and "OJ-0001-d" in result["subtitle"]

    adj = Adjustment.objects.get()
    assert (adj.status, adj.by_ila, adj.origin, adj.origin_ref) == ("draft", True, "labour-events", "2026-11-13")
    assert (adj.date, adj.period_end, adj.narration) == (date(2026, 11, 13), date(2026, 11, 30),
                                                         f"Labour by event: {NARRATION}")
    # Ann's 13 Nov goes to PBR (60% of her cost centre); Cy's 700-50ST is treated as 700-5000 and goes to the Fire
    # game; Bo's Fixed Wages can't go to an event; payroll tax follows all wages on each date (600 of 1,600 on the
    # 13th). Everything going to events lands in 6345.
    assert lines_of(adj) == [
        ("6335", EH, "", D("-40.00")), ("6345", FB, "", D("-800.00")), ("6370", FB, "", D("-66.00")),
        ("6345", EH, "261103FIR", D("10.00")), ("6345", EH, "261113PBR", D("30.00")),
        ("6345", FB, "261103FIR", D("200.00")), ("6345", FB, "261113PBR", D("666.00"))]
    last = adj.lines.last()
    assert (last.tracking_name1, last.tracking_name2, last.tax_rate) == ("Departments", "Event", "BAS Excluded")
    assert sum(l.amount for l in adj.lines.all()) == 0

    assert table(result, "Debits by department and event") == [
        [EH, "10.00", "30.00", "40.00"], [FB, "200.00", "666.00", "866.00"], ["Total", "210.00", "696.00", "906.00"]]
    assert table(result, "By account") == [
        ["6335", "100.00", "(40.00)", "60.00"], ["6345", "2,200.00", "106.00", "2,306.00"],
        ["6370", "110.00", "(66.00)", "44.00"], ["Total", "2,410.00", "0.00", "2,410.00"]]
    assert table(result, "Days and events") == [
        ["03/11/2026", "Tue", "210.00", "210.00", "Event day: 261103FIR"],
        ["10/11/2026", "Tue", "460.00", "0.00", "No event"],
        ["13/11/2026", "Fri", "1,740.00", "690.00", "Event day: 261113PBR"],
        ["Total", "", "2,410.00", "900.00", ""]]
    assert table(result, "Tie-out")[1] == ["700-3000", "1,100.00", "1,110.00", "10.00", "60.0%"]
    text = notes(result)
    assert "Dated from their code" in text and "261113PBR 13/11/2026" in text
    assert "Not an Event option in Xero" in text and "261103FIR" in text
    assert "700-50ST as 700-5000" in text and "Not shared out by event (Cost accounts): 700-2100" in text

    # The download is a draft copy in the journal template: the journal stays a draft
    copy = ImportFile.objects.get()
    assert (copy.status, copy.file_name) == ("draft_copy", f"DRAFT OJ-0001-d Labour by event: {NARRATION}.csv"[:200])
    rows = list(csv.reader(io.StringIO(client.get(result["link"]).content.decode())))
    assert rows[0][:6] == ["*Narration", "*Date", "Description", "*AccountCode", "*TaxRate", "*Amount"]
    assert rows[1][1:] == ["13/11/2026", "Labour moved to events", "6335", "BAS Excluded", "-40.00", "Departments", EH,
                           "", ""]
    assert rows[7][1:] == ["13/11/2026", "Labour by event: 261113PBR", "6345", "BAS Excluded", "666.00", "Departments",
                           FB, "Event", "261113PBR"]

    # Sending the same pay run again replaces the draft: same number
    say(client, "/splittag --labour << breakdown.csv", [breakdown(), journal_file()])
    assert Adjustment.objects.get().reference == "OJ-0001-d"


def test_the_payroll_journal_is_taken_from_xero_when_no_file_is_given(client, org, monkeypatch):
    from console.tests.fake_xero import fake_source

    source = fake_source()
    source.raw_manual_journals = lambda start, end: []  # nothing new in Xero when iLA looks again
    monkeypatch.setattr("console.views.source_for", lambda organisation: source)
    assert "isn't in Xero yet" in error(client, "/splittag --labour << breakdown.csv", [breakdown()])
    posted = Journal.objects.create(organisation=org[0], date=date(2026, 11, 13), status=Journal.Status.POSTED,
                                    narration=NARRATION, source_system="xero", source_id="j-1")
    accounts = {a.code: a for a in Account.objects.filter(organisation=org[0])}
    options = {o.name: o for o in TrackingOption.objects.filter(category__name="Departments")}
    for number, (code, amount, department) in enumerate((
            ("6345", "1200.00", FB), ("6345", "1000.00", EH), ("6370", "110.00", FB), ("6335", "100.00", EH),
            ("2350", "-2410.00", "")), 1):
        line = JournalLine.objects.create(organisation=org[0], journal=posted, line_number=number,
                                          account=accounts[code], amount=D(amount))
        if department:
            line.tracking.add(options[department])

    result = say(client, "/splittag --labour << breakdown.csv", [breakdown()])
    assert "payroll journal from Xero" in result["subtitle"]
    # Xero's lines have no cost centre, so each is shared as its department's rows are (F&B: 860 of 1,300)
    assert table(result, "Tie-out") == [[EH, "1,000.00", "990.00", "(10.00)", "0.0%"],
                                        [FB, "1,300.00", "1,310.00", "10.00", "66.2%"]]
    assert table(result, "Debits by department and event")[-1] == ["Total", "211.54", "695.08", "906.62"]
    assert sum(l.amount for l in Adjustment.objects.get().lines.all()) == 0


def test_without_an_account_in_labour_settings_each_line_keeps_its_own(client, org):
    settings = ledger.settings_for(org[0])
    settings.event_account = ""
    settings.save()
    result = say(client, "/splittag --labour << breakdown.csv", [breakdown(), journal_file()])
    assert ("6370", FB, "261113PBR", D("66.00")) in lines_of(Adjustment.objects.get())
    assert "each line's own account" in notes(result)


def test_files_that_cannot_be_used_are_explained(client, org):
    assert "rows add up to 2,410.00 but its Subtotal says 2,400.00" in error(
        client, "/splittag --labour << b.csv", [breakdown(subtotal="2400.00"), journal_file()])
    assert "Choose the pay run's breakdown by date" in error(client, "/splittag --labour << j.csv", [journal_file()])
    assert "isn't a journal in Xero's layout" in error(
        client, "/splittag --labour << b.csv",
        [breakdown(), SimpleUploadedFile("notes.csv", b"a,b\n1,2\n", content_type="text/csv")])
    assert "Choose one file" in error(client, "/splittag << rules.csv", [breakdown(), journal_file()])
    assert not Adjustment.objects.exists()

    # Once someone has made it To be posted, it isn't rebuilt underneath them
    say(client, "/splittag --labour << breakdown.csv", [breakdown(), journal_file()])
    Adjustment.objects.update(status=Adjustment.Status.TO_POST, file_revision=1)
    assert "already To be posted" in error(client, "/splittag --labour << b.csv", [breakdown(), journal_file()])
