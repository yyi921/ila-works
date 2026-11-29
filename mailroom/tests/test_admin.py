"""Email routines in admin: the settings pages, the checks on what is typed, and the labour example."""

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.models import Dimension, ImportFormat, Organisation
from mailroom.admin import OutputForm, RoutineForm, SenderForm
from mailroom.models import AuthorisedSender, EmailRoutine, MailMessage, RoutineOutput


@pytest.fixture
def org(db):
    user = get_user_model().objects.create_user("finance", password="pw")
    org = Organisation.objects.create(name="TECC")
    org.members.add(user)
    Dimension.objects.create(organisation=org, code="event", name="Event")
    return org, user


def routine_data(org, **changes):
    return {"organisation": org.pk, "name": "Labour by event", "trigger": "/splittag  --labour",
            "steps": "/splittag --labour {params}", "approval": "reply", "approval_word": "approve",
            "after_approval": "/pl --event {params} --L0", "reply_intro": "", "note": "", "is_active": "on",
            "source_system": "ila", "source_id": "", "source_hash": ""} | changes


def output_data(routine, **changes):
    return {"routine": routine.pk, "order": 1, "kind": "report", "when": "preview", "command": "", "in_body": "on",
            "journal": "", "accounts": "", "file_name": ""} | changes


def test_a_routine_is_checked_as_it_is_typed(org):
    form = RoutineForm(routine_data(org[0]))
    assert form.is_valid(), form.errors
    routine = form.save()
    assert routine.trigger == "/splittag --labour"  # spaces tidied
    assert routine.step_lines == ["/splittag --labour {params}"] and routine.needs_approval

    def errors(**changes):
        form = RoutineForm(routine_data(org[0], name="Another", trigger="another one") | changes)
        assert not form.is_valid()
        return str(form.errors)

    assert "no /nosuch command" in errors(trigger="/nosuch")
    assert "no /nosuch command" in errors(steps="/pl\n/nosuch")
    assert "isn&#x27;t a placeholder" in errors(steps="/pl {month}")
    assert "needs the commands to run" in errors(steps="")
    assert "Only for a routine that waits for approval" in errors(approval="none")
    assert "same trigger" in errors(trigger="/SPLITTAG --labour")
    # a trigger that is a command may leave the steps out: the email's command runs as typed
    assert RoutineForm(routine_data(org[0], name="Reports", trigger="/pl", steps="", approval="none",
                                    after_approval="")).is_valid()


def test_an_output_is_a_report_or_a_journal_file(org):
    routine = EmailRoutine.objects.create(organisation=org[0], name="R", trigger="/pl")
    fmt = ImportFormat.objects.get(name="Xero manual journal CSV")
    event = Dimension.objects.get(code="event")

    report = OutputForm(output_data(routine, command="/pl --event {params} --L0", as_excel="on"))
    assert report.is_valid(), report.errors
    assert report.save().describe() == "the result of /pl --event {params} --L0 (in the email and as Excel)"

    journal = OutputForm(output_data(routine, kind="journal", journal="tagged", import_format=fmt.pk,
                                     dimension=event.pk, accounts="6300-6380", in_body=""))
    assert journal.is_valid(), journal.errors
    assert journal.save().describe() == ("a draft copy of: journals already in xero for the period, with the tags "
                                         "applied (Event), accounts 6300-6380 [Xero manual journal CSV]")

    def errors(**changes):
        form = OutputForm(output_data(routine) | changes)
        assert not form.is_valid()
        return str(form.errors)

    assert "Choose which journal" in errors(kind="journal")
    assert "Only for a journal file" in errors(journal="labour")
    assert "in the email, as Excel, or both" in errors(in_body="")
    assert "no /nosuch command" in errors(command="/nosuch")
    assert "Give one command" in errors(command="/pl\n/bs")
    # only Manual journal formats can be chosen for a journal file
    invoice = ImportFormat.objects.get(name="Xero sales invoice CSV")
    assert "Select a valid choice" in errors(kind="journal", journal="labour", import_format=invoice.pk, in_body="")


def test_a_sender_acts_as_a_member_of_the_organisation(org):
    outsider = get_user_model().objects.create_user("outsider", password="pw")
    sender = AuthorisedSender(organisation=org[0], email=" Yuan@Example.com ", user=outsider)
    with pytest.raises(ValidationError, match="doesn't belong"):
        sender.full_clean()
    sender.user = org[1]
    sender.full_clean()
    sender.save()
    assert sender.email == "yuan@example.com"

    other = Organisation.objects.create(name="C&M")
    theirs = EmailRoutine.objects.create(organisation=other, name="Theirs", trigger="/bs")
    form = SenderForm({"organisation": org[0].pk, "email": "b@example.com", "user": org[1].pk, "routines": [theirs.pk],
                       "may_approve": "on", "is_active": "on", "note": "", "source_system": "ila", "source_id": "",
                       "source_hash": ""})
    assert not form.is_valid() and "belongs to another organisation" in str(form.errors)


def test_the_labour_example_and_the_admin_pages(admin_client, org):
    page = admin_client.get("/admin/mailroom/emailroutine/").content.decode()
    assert "Add example: labour by event (TECC)" in page
    assert admin_client.get(f"/admin/mailroom/emailroutine/example/{org[0].pk}/").status_code == 403  # POST only

    response = admin_client.post(f"/admin/mailroom/emailroutine/example/{org[0].pk}/")
    routine = EmailRoutine.objects.get()
    assert response.url == f"/admin/mailroom/emailroutine/{routine.pk}/change/"
    assert (routine.name, routine.trigger, routine.is_active) == ("Labour by event", "/splittag --labour", False)
    assert [(o.kind, o.when, o.journal) for o in routine.outputs.all()] == [
        ("report", "preview", ""), ("journal", "preview", "steps")]
    words = routine.describe()
    assert 'first line starting with "/splittag --labour"' in words
    assert "iLA runs: /splittag --labour {params}." in words
    assert "a draft copy of: the journal the steps build" in words

    page = admin_client.get(response.url).content.decode()
    assert "a draft copy of: the journal the steps build" in page and "What goes back (outputs)" in page

    # a routine that waits for approval says so in words
    routine.approval, routine.after_approval = "reply", "/pl --event {params} --L0"
    routine.save()
    words = routine.describe()
    assert 'Nothing is saved until the sender replies "approve".' in words
    assert "runs: /pl --event {params} --L0" in words
    routine.approval, routine.after_approval = "none", ""
    routine.save()
    # a second example for the same organisation gets its own name and trigger
    admin_client.post(f"/admin/mailroom/emailroutine/example/{org[0].pk}/")
    second = EmailRoutine.objects.exclude(pk=routine.pk).get()
    assert (second.name, second.trigger) == ("Labour by event 2", "/splittag --labour (example 2)")

    AuthorisedSender.objects.create(organisation=org[0], email="yuan@example.com", user=org[1])
    MailMessage.objects.create(message_id="<1@example.com>", from_address="who@example.com", subject="hello",
                               received_at=timezone.now(), status="refused", reason="Not an authorised sender")
    for url in ("/admin/mailroom/authorisedsender/", "/admin/mailroom/authorisedsender/add/",
                "/admin/mailroom/emailroutine/add/", "/admin/mailroom/mailmessage/"):
        assert admin_client.get(url).status_code == 200, url
    assert "Not an authorised sender" in admin_client.get("/admin/mailroom/mailmessage/").content.decode()
    assert admin_client.get("/admin/mailroom/mailmessage/add/").status_code == 403  # the log is read only
    assert admin_client.get("/admin/core/importformat/").status_code == 200
