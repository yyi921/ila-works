"""Email routines: who may send iLA a command by email, what each kind of email runs, whether it needs approval, and
what goes back. Set up in admin (Email routines). The mail log records every email iLA has looked at.

Nothing here reads or sends mail by itself: these are the settings the mail runner follows.
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.models import Dimension, ImportFormat, Organisation, TenantModel


class EmailRoutine(TenantModel):
    """A named recipe: an email whose first line starts with the trigger runs the steps and gets the outputs back."""

    class Approval(models.TextChoices):
        NONE = "none", "No approval: run it and reply"
        REPLY = "reply", "Preview first; a reply with the approval word saves it"

    name = models.CharField(max_length=80, help_text='Your name for it, e.g. "Labour by event".')
    trigger = models.CharField(
        max_length=200,
        help_text="What the email's first line (or subject) starts with: a command such as /splittag --labour, or "
                  "words of your own such as labour by event. The longest trigger that fits wins. Capitals don't "
                  "matter.")
    steps = models.TextField(
        blank=True,
        help_text="The iLA commands to run, one per line, up to 10. {text} and {params} stand for whatever follows "
                  "the trigger in the email, e.g. /splittag --labour {params}. Files attached to the email go to "
                  "the commands that take a file. Blank: the email's own command is run as typed (the trigger must "
                  "then be a command).")
    approval = models.CharField(max_length=10, choices=Approval.choices, default=Approval.NONE)
    approval_word = models.CharField(max_length=30, default="approve",
                                     help_text="What the sender replies to save a preview.")
    after_approval = models.TextField(
        blank=True,
        help_text="Commands to run once it is approved, one per line, e.g. /pl --event {params} --L0. Their results "
                  "go back with the confirmation.")
    reply_intro = models.TextField(blank=True, help_text="A sentence or two at the top of iLA's reply. Optional.")
    also_send_to = models.ManyToManyField("AuthorisedSender", blank=True, related_name="+",
                                          help_text="Authorised senders who get a copy of every reply.")
    is_active = models.BooleanField(default=True)
    note = models.TextField(blank=True, help_text="For your own reference: what it's for, who uses it.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", editable=False)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", editable=False)

    class Meta(TenantModel.Meta):
        ordering = ["organisation", "name"]
        constraints = TenantModel.Meta.constraints + [
            models.UniqueConstraint(fields=["organisation", "name"], name="mailroom_routine_name")]

    def __str__(self):
        return self.name

    @property
    def step_lines(self):
        return [line.strip() for line in self.steps.splitlines() if line.strip()]

    @property
    def after_lines(self):
        return [line.strip() for line in self.after_approval.splitlines() if line.strip()]

    @property
    def needs_approval(self):
        return self.approval == self.Approval.REPLY

    def clean(self):
        self.trigger = " ".join((self.trigger or "").split())
        if self.organisation_id and self.trigger:
            same = EmailRoutine.objects.filter(organisation_id=self.organisation_id, trigger__iexact=self.trigger)
            if same.exclude(pk=self.pk).exists():
                raise ValidationError({"trigger": "Another routine for this organisation has the same trigger."})

    def describe(self):
        """What the routine does, in plain words (shown in admin)."""
        if not self.pk:
            return ""
        lines = [f'An authorised sender emails a first line starting with "{self.trigger}".']
        steps = self.step_lines
        lines.append("iLA runs: " + "; ".join(steps) + "." if steps else "iLA runs the email's command as typed.")
        outputs = list(self.outputs.all())
        first = [o.describe() for o in outputs if o.when != RoutineOutput.When.APPROVED]
        later = [o.describe() for o in outputs if o.when != RoutineOutput.When.PREVIEW]
        if not self.needs_approval:
            lines.append("It replies with: " + ("; ".join(first + [x for x in later if x not in first])
                                                or "the results in the email") + ".")
            return " ".join(lines)
        lines.append("It replies with the preview: " + ("; ".join(first) or "the results in the email") + ".")
        lines.append(f'Nothing is saved until the sender replies "{self.approval_word}".')
        after = self.after_lines
        lines.append("Then iLA saves it" + (", runs: " + "; ".join(after) if after else "")
                     + " and replies with: " + ("; ".join(later) or "a confirmation") + ".")
        return " ".join(lines)


class RoutineOutput(models.Model):
    """One thing a routine sends back: a report (a command's result) or a journal file in an import format."""

    class Kind(models.TextChoices):
        REPORT = "report", "Report: a command's result"
        JOURNAL = "journal", "Journal file, in a Manual journal import format"

    class When(models.TextChoices):
        PREVIEW = "preview", "With the first reply"
        APPROVED = "approved", "After approval"
        BOTH = "both", "Both"

    class Journal(models.TextChoices):
        STEPS = "steps", "The journal the steps build (e.g. labour by event from a breakdown by date)"
        TAGGED = "tagged", "Journals already in Xero for the period, with the tags applied"
        LABOUR = "labour", "Labour pay-run journals for the period (GL account × department × event)"
        OJ_DRAFT = "oj_draft", "Overlay journals for the period: drafts"
        OJ_TO_POST = "oj_to_post", "Overlay journals for the period: To be posted"
        OJ_ALL = "oj_all", "Overlay journals for the period: drafts and To be posted"
        ACCRUAL = "accrual", "Accrual journal for the month, with its reversal"

    routine = models.ForeignKey(EmailRoutine, on_delete=models.CASCADE, related_name="outputs")
    order = models.PositiveSmallIntegerField(default=1)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.REPORT)
    when = models.CharField(max_length=10, choices=When.choices, default=When.PREVIEW,
                            help_text="A routine with no approval sends everything in its one reply.")
    # A report
    command = models.CharField(
        max_length=300, blank=True,
        help_text="Report: the command whose result to send, e.g. /pl --event {params} --L0. Blank: the results of "
                  "the routine's own steps.")
    in_body = models.BooleanField("In the email", default=True, help_text="Report: figures and tables in the email.")
    as_excel = models.BooleanField("As Excel", default=False, help_text="Report: attached as an .xlsx file.")
    # A journal file
    journal = models.CharField("Which journal", max_length=12, choices=Journal.choices, blank=True)
    import_format = models.ForeignKey(
        ImportFormat, null=True, blank=True, on_delete=models.PROTECT, related_name="+",
        limit_choices_to={"document_type": ImportFormat.DocumentType.MANUAL_JOURNAL},
        help_text="Journal file: its layout. Blank: the first active Manual journal format (Core > Import formats).")
    dimension = models.ForeignKey(
        Dimension, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Journal file with tags: whose tags, e.g. Event. Blank: the dimension in the email's command.")
    accounts = models.CharField(
        max_length=200, blank=True,
        help_text="Journal file: only lines on these GL accounts, e.g. 6300-6380; 6400. Blank: every line.")
    file_name = models.CharField(
        max_length=120, blank=True,
        help_text="The attachment's name without its ending; {period} and {routine} are filled in, e.g. Labour "
                  "journal {period}. Blank: iLA names it.")

    class Meta:
        ordering = ["routine", "order", "pk"]

    def __str__(self):
        return self.describe()

    def clean(self):
        problems = {}
        if self.kind == self.Kind.JOURNAL:
            if not self.journal:
                problems["journal"] = "Choose which journal goes in the file."
            if self.command:
                problems["command"] = "A journal file doesn't take a command; add a Report output for that."
        else:
            if not (self.in_body or self.as_excel):
                problems["in_body"] = "Send a report in the email, as Excel, or both."
            for field in ("journal", "import_format", "dimension", "accounts"):
                if getattr(self, field):
                    problems[field] = "Only for a journal file."
        if problems:
            raise ValidationError(problems)

    def describe(self):
        if self.kind == self.Kind.JOURNAL:
            text = "a draft copy of: " + (self.get_journal_display().lower() if self.journal else "a journal")
            if self.dimension_id:
                text += f" ({self.dimension.name})"
            if self.accounts:
                text += f", accounts {self.accounts}"
            return text + f" [{self.import_format.name if self.import_format_id else 'default journal format'}]"
        how = " and ".join(x for x, on in (("in the email", self.in_body), ("as Excel", self.as_excel)) if on)
        return (f"the result of {self.command}" if self.command else "the results of the steps") + f" ({how})"


class AuthorisedSender(TenantModel):
    """An email address iLA takes commands from, and the iLA user it acts as."""

    email = models.EmailField(help_text="Exactly as it appears in From. Mail from any other address is ignored.")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+",
                             help_text="The iLA user the commands run as (in the audit log and for what they may "
                                       "see). Must belong to the organisation.")
    may_approve = models.BooleanField(default=True, help_text="May reply with the approval word to save a preview.")
    routines = models.ManyToManyField(EmailRoutine, blank=True, related_name="senders",
                                      help_text="The routines this address may run. None chosen: every active "
                                                "routine of the organisation.")
    is_active = models.BooleanField(default=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["organisation", "email"]
        constraints = TenantModel.Meta.constraints + [
            models.UniqueConstraint(fields=["organisation", "email"], name="mailroom_sender_email")]

    def __str__(self):
        return self.email

    def clean(self):
        self.email = (self.email or "").strip().lower()
        if self.organisation_id and self.user_id and not Organisation.objects.filter(
                pk=self.organisation_id, members=self.user_id).exists():
            raise ValidationError({"user": "This user doesn't belong to the organisation."})

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        super().save(*args, **kwargs)


class MailMessage(models.Model):
    """One email iLA looked at: who sent it, what it ran, what went back, or why it was refused. Only the command
    line is kept, not the rest of the email."""

    class Status(models.TextChoices):
        RECEIVED = "received", "Received"
        REFUSED = "refused", "Refused"
        AWAITING = "awaiting", "Preview sent, awaiting approval"
        DONE = "done", "Done"
        EXPIRED = "expired", "Approval expired"
        FAILED = "failed", "Failed"

    organisation = models.ForeignKey(Organisation, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    sender = models.ForeignKey(AuthorisedSender, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    routine = models.ForeignKey(EmailRoutine, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    message_id = models.CharField(max_length=255, unique=True, help_text="The email's own Message-ID.")
    in_reply_to = models.CharField(max_length=255, blank=True)
    from_address = models.CharField(max_length=255)
    subject = models.CharField(max_length=255, blank=True)
    command = models.TextField(blank=True, help_text="The line iLA read as the command.")
    received_at = models.DateTimeField()
    checks = models.JSONField(default=dict, blank=True, help_text="The sender checks: SPF, DKIM, DMARC.")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RECEIVED)
    reason = models.CharField(max_length=300, blank=True, help_text="Why it was refused or failed.")
    result = models.JSONField(default=dict, blank=True, help_text="What ran and what was sent back.")
    approval_code_hash = models.CharField(max_length=64, blank=True, editable=False)
    approval_expires_at = models.DateTimeField(null=True, blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        verbose_name = "mail log entry"
        verbose_name_plural = "mail log"

    def __str__(self):
        return f"{self.from_address}: {self.command or self.subject}"[:120]
