"""Canonical data model.

Source-agnostic: nothing here knows about Xero. Connector apps (e.g. ``xero``) map their source schema onto
these models. Every tenant row carries ``organisation`` plus ``source_system``/``source_id`` for tie-back to the
record it came from. Rows created in iLA itself use ``source_system="ila"`` and may leave ``source_id`` blank.

Sign convention: amounts are stored as the source presents them on the document (positive totals). Journal lines
are signed, debit positive.
"""

import hashlib
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

MONEY = {"max_digits": 19, "decimal_places": 2}
QUANTITY = {"max_digits": 19, "decimal_places": 4}


class SourceSystem(models.TextChoices):
    XERO = "xero", "Xero"
    ILA = "ila", "iLA"
    IMPORT = "import", "Customer file import"


class LineAmountType(models.TextChoices):
    EXCLUSIVE = "exclusive", "Tax exclusive"
    INCLUSIVE = "inclusive", "Tax inclusive"
    NO_TAX = "no_tax", "No tax"


class ReconMethod(models.TextChoices):
    """How a balance sheet account is reconciled at month end: what the Xero balance is compared with."""

    BANK = "bank", "Bank statement"
    SUBLEDGER = "subledger", "Debtors/creditors ledger"
    NIL = "nil", "Should be nil"
    SCHEDULE = "schedule", "Schedule"
    OPEN_ITEMS = "open_items", "Open items (roll-forward)"
    FIXED_ASSETS = "fixed_assets", "Fixed asset register"
    GST = "gst", "GST return"
    INTERCOMPANY = "intercompany", "Intercompany"
    NONE = "none", "Not reconciled"


class Organisation(models.Model):
    """A customer organisation: the tenant. One organisation may later be connected to several source systems,
    so the per-system identifiers (e.g. Xero tenant ID) live on the connector's connection model."""

    name = models.CharField(max_length=255)
    base_currency = models.CharField(max_length=3, default="AUD")
    timezone = models.CharField(max_length=64, default="Australia/Brisbane")
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="organisations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class TenantQuerySet(models.QuerySet):
    def for_organisation(self, organisation):
        return self.filter(organisation=organisation)


class TenantModel(models.Model):
    organisation = models.ForeignKey(Organisation, on_delete=models.CASCADE, related_name="+")
    source_system = models.CharField(max_length=20, choices=SourceSystem.choices, default=SourceSystem.ILA)
    source_id = models.CharField(max_length=255, blank=True)
    source_updated_at = models.DateTimeField(null=True, blank=True)
    # Hash of the source payload as last synced; a change marks tags on this row stale.
    source_hash = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint(
                fields=["organisation", "source_system", "source_id"],
                condition=~Q(source_id=""),
                name="%(app_label)s_%(class)s_source_uniq",
            )
        ]


# --- Source mirrors -------------------------------------------------------------------------------------------


class Account(TenantModel):
    class AccountClass(models.TextChoices):
        ASSET = "asset", "Asset"
        LIABILITY = "liability", "Liability"
        EQUITY = "equity", "Equity"
        REVENUE = "revenue", "Revenue"
        EXPENSE = "expense", "Expense"

    code = models.CharField(max_length=20, blank=True)
    name = models.CharField(max_length=255)
    account_class = models.CharField(max_length=20, choices=AccountClass.choices)
    source_type = models.CharField(max_length=50, blank=True, help_text="Account type as named in the source.")
    is_bank_account = models.BooleanField(default=False)
    tax_code = models.CharField(max_length=50, blank=True)
    currency_code = models.CharField(max_length=3, blank=True)
    system_account = models.CharField(max_length=30, blank=True, help_text="e.g. DEBTORS, CREDITORS, GST.")
    is_active = models.BooleanField(default=True)
    # Month-end balance sheet reconciliation, preset by an admin and kept when the chart is refreshed.
    recon_method = models.CharField("reconciliation method", max_length=20, choices=ReconMethod.choices, blank=True)
    recon_threshold = models.DecimalField(
        "materiality threshold", max_digits=14, decimal_places=2, default=Decimal("0"),
        help_text="A reconciliation is needed when the balance is at least this (either sign). 0 = any balance.")

    class Meta(TenantModel.Meta):
        indexes = [models.Index(fields=["organisation", "code"])]
        verbose_name = "account (chart of accounts)"
        verbose_name_plural = "chart of accounts"

    def __str__(self):
        return f"{self.code} {self.name}".strip()

    @property
    def is_balance_sheet(self):
        return self.account_class in (self.AccountClass.ASSET, self.AccountClass.LIABILITY, self.AccountClass.EQUITY)


class Contact(TenantModel):
    name = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    account_number = models.CharField(max_length=50, blank=True)
    tax_number = models.CharField(max_length=50, blank=True)
    is_customer = models.BooleanField(default=False)
    is_supplier = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta(TenantModel.Meta):
        indexes = [models.Index(fields=["organisation", "name"])]

    def __str__(self):
        return self.name


class TrackingCategory(TenantModel):
    """Mirrors the source system's own tracking categories (read-only in v1)."""

    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta(TenantModel.Meta):
        verbose_name_plural = "tracking categories"

    def __str__(self):
        return self.name


class TrackingOption(TenantModel):
    category = models.ForeignKey(TrackingCategory, on_delete=models.CASCADE, related_name="options")
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.category}: {self.name}"


class Document(TenantModel):
    """Invoices, bills and credit notes."""

    class Type(models.TextChoices):
        INVOICE = "invoice", "Invoice"
        BILL = "bill", "Bill"
        CREDIT_NOTE = "credit_note", "Credit note"

    class Ledger(models.TextChoices):
        RECEIVABLE = "receivable", "Accounts receivable"
        PAYABLE = "payable", "Accounts payable"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        AUTHORISED = "authorised", "Authorised"
        PAID = "paid", "Paid"
        VOIDED = "voided", "Voided"
        DELETED = "deleted", "Deleted"

    type = models.CharField(max_length=20, choices=Type.choices)
    # Needed to tell sales credit notes from supplier credit notes.
    ledger = models.CharField(max_length=20, choices=Ledger.choices)
    number = models.CharField(max_length=255, blank=True)
    reference = models.CharField(max_length=255, blank=True)
    contact = models.ForeignKey(Contact, null=True, blank=True, on_delete=models.PROTECT, related_name="documents")
    status = models.CharField(max_length=20, choices=Status.choices)
    date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    currency_code = models.CharField(max_length=3, blank=True)
    currency_rate = models.DecimalField(max_digits=19, decimal_places=6, null=True, blank=True)
    line_amount_type = models.CharField(max_length=20, choices=LineAmountType.choices, blank=True)
    subtotal = models.DecimalField(default=0, **MONEY)
    total_tax = models.DecimalField(default=0, **MONEY)
    total = models.DecimalField(default=0, **MONEY)
    amount_due = models.DecimalField(default=0, **MONEY)
    amount_paid = models.DecimalField(default=0, **MONEY)
    amount_credited = models.DecimalField(default=0, **MONEY)
    has_attachments = models.BooleanField(default=False)

    class Meta(TenantModel.Meta):
        indexes = [
            models.Index(fields=["organisation", "ledger", "status"]),
            models.Index(fields=["organisation", "date"]),
            models.Index(fields=["organisation", "number"]),
        ]

    def __str__(self):
        return self.number or f"{self.get_type_display()} {self.source_id}"


class SourceLine(TenantModel):
    line_number = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    item_code = models.CharField(max_length=100, blank=True)
    quantity = models.DecimalField(null=True, blank=True, **QUANTITY)
    unit_amount = models.DecimalField(null=True, blank=True, **QUANTITY)
    account = models.ForeignKey(Account, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    tax_code = models.CharField(max_length=50, blank=True)
    tax_amount = models.DecimalField(default=0, **MONEY)
    line_amount = models.DecimalField(default=0, **MONEY)
    tracking = models.ManyToManyField(TrackingOption, blank=True, related_name="+")

    class Meta(TenantModel.Meta):
        abstract = True
        ordering = ["line_number", "pk"]

    def __str__(self):
        return self.description[:60] or f"Line {self.line_number}"


class DocumentLine(SourceLine):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="lines")


class BankTransaction(TenantModel):
    class Direction(models.TextChoices):
        RECEIVE = "receive", "Receive money"
        SPEND = "spend", "Spend money"

    class Status(models.TextChoices):
        AUTHORISED = "authorised", "Authorised"
        VOIDED = "voided", "Voided"
        DELETED = "deleted", "Deleted"

    direction = models.CharField(max_length=10, choices=Direction.choices)
    source_type = models.CharField(max_length=50, blank=True, help_text="Transaction type as named in the source.")
    bank_account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+")
    contact = models.ForeignKey(Contact, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    date = models.DateField()
    reference = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices)
    is_reconciled = models.BooleanField(default=False)
    currency_code = models.CharField(max_length=3, blank=True)
    currency_rate = models.DecimalField(max_digits=19, decimal_places=6, null=True, blank=True)
    line_amount_type = models.CharField(max_length=20, choices=LineAmountType.choices, blank=True)
    subtotal = models.DecimalField(default=0, **MONEY)
    total_tax = models.DecimalField(default=0, **MONEY)
    total = models.DecimalField(default=0, **MONEY)
    has_attachments = models.BooleanField(default=False)

    class Meta(TenantModel.Meta):
        indexes = [models.Index(fields=["organisation", "date"])]

    def __str__(self):
        return f"{self.get_direction_display()} {self.total} on {self.date}"


class BankTransactionLine(SourceLine):
    """Split lines of a bank transaction: they carry the P&L account, so tagging and the tie-out need them."""

    bank_transaction = models.ForeignKey(BankTransaction, on_delete=models.CASCADE, related_name="lines")


class Journal(TenantModel):
    """Manual journals from the source system (v1 does not use Xero's premium Journals endpoint)."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Posted"
        VOIDED = "voided", "Voided"
        DELETED = "deleted", "Deleted"

    number = models.CharField(max_length=255, blank=True)
    date = models.DateField()
    narration = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices)
    line_amount_type = models.CharField(max_length=20, choices=LineAmountType.choices, blank=True)
    has_attachments = models.BooleanField(default=False)

    class Meta(TenantModel.Meta):
        indexes = [models.Index(fields=["organisation", "date"])]

    def __str__(self):
        return self.number or f"Journal {self.date}"


class JournalLine(TenantModel):
    journal = models.ForeignKey(Journal, on_delete=models.CASCADE, related_name="lines")
    line_number = models.PositiveIntegerField(default=0)
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="+")
    description = models.TextField(blank=True)
    amount = models.DecimalField(help_text="Signed: debit positive, credit negative.", **MONEY)
    tax_code = models.CharField(max_length=50, blank=True)
    tax_amount = models.DecimalField(default=0, **MONEY)
    tracking = models.ManyToManyField(TrackingOption, blank=True, related_name="+")

    class Meta(TenantModel.Meta):
        ordering = ["line_number", "pk"]

    def __str__(self):
        return f"{self.account} {self.amount}"


# --- iLA analysis layer (never written back to the source) ----------------------------------------------------


class Dimension(TenantModel):
    """A customer-defined analysis dimension, e.g. event, department, venue, campaign."""

    class AttributeType(models.TextChoices):
        TEXT = "text", "Text"
        NUMBER = "number", "Number"
        DATE = "date", "Date (YYYY-MM-DD)"
        BOOLEAN = "boolean", "Yes/no"

    code = models.SlugField(max_length=50)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    tracking_category = models.ForeignKey(
        TrackingCategory, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Source tracking category this dimension was imported from, if any.",
    )
    replaces_source = models.BooleanField(
        "replaces a category in the accounting system", default=False,
        help_text="Tick when this dimension stands in for one the accounting system already has (e.g. Xero's "
                  "Event tracking): iLA shows your names and details instead of the system's codes. The accounting "
                  "system itself isn't changed.",
    )
    source_name = models.CharField(
        "name in the accounting system", max_length=100, blank=True,
        help_text="What the accounting system calls it, e.g. Events Department. Needed when it replaces one.",
    )
    attribute_fields = models.JSONField(
        default=list, blank=True,
        help_text='Customer-defined fields for this dimension\'s values: a list of {"key", "label", "type", '
                  '"required"} with type one of text, number, date, boolean.',
    )
    bump_in_days = models.PositiveSmallIntegerField(
        "bump-in days", default=2,
        help_text="Days before a value's start date that still count as its days (set-up), unless the value says "
                  "otherwise.")
    bump_out_days = models.PositiveSmallIntegerField(
        "bump-out days", default=2,
        help_text="Days after a value's end date that still count as its days (pack-down), unless the value says "
                  "otherwise.")
    season_days = models.PositiveSmallIntegerField(
        "season after (days)", default=7,
        help_text="A value running longer than this many days is a season (e.g. a sports season): it only takes a "
                  "day when no other value is on.")
    is_active = models.BooleanField(default=True)

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            # Codes are unique ignoring case: "Event" and "event" can't both exist.
            models.UniqueConstraint("organisation", Lower("code"), name="core_dimension_code_uniq",
                                    violation_error_message="Another dimension already uses this code.")
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if not isinstance(self.attribute_fields, list):
            raise ValidationError({"attribute_fields": "Must be a list of field definitions."})
        keys = set()
        for spec in self.attribute_fields:
            key = spec.get("key") if isinstance(spec, dict) else None
            if not key or not isinstance(key, str):
                raise ValidationError({"attribute_fields": f"Field definition {spec!r} needs a text key."})
            if key in keys:
                raise ValidationError({"attribute_fields": f"Field key {key!r} is defined twice."})
            if spec.get("type", "text") not in self.AttributeType.values:
                raise ValidationError({"attribute_fields": f"Field {key!r} has unknown type {spec.get('type')!r}."})
            keys.add(key)
        if self.replaces_source and not self.source_name.strip():
            raise ValidationError({"source_name": "Say what the accounting system calls the category it replaces."})


def _attribute_ok(kind, value):
    if kind == Dimension.AttributeType.NUMBER:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if kind == Dimension.AttributeType.BOOLEAN:
        return isinstance(value, bool)
    if kind == Dimension.AttributeType.DATE:
        try:
            date.fromisoformat(value)
            return len(value) == 10
        except (TypeError, ValueError):
            return False
    return isinstance(value, str)


class DimensionValue(TenantModel):
    dimension = models.ForeignKey(Dimension, on_delete=models.CASCADE, related_name="values")
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    tracking_option = models.ForeignKey(
        TrackingOption, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    attributes = models.JSONField(default=dict, blank=True,
                                  help_text="Values for the fields defined in the dimension's attribute_fields.")
    start_date = models.DateField("start", null=True, blank=True, help_text="First day, e.g. the event day.")
    end_date = models.DateField("end", null=True, blank=True, help_text="Last day. Blank: the same as the start.")
    bump_in_days = models.PositiveSmallIntegerField(
        "bump-in days", null=True, blank=True,
        help_text="Set-up days before the start. Blank: the dimension's default.")
    bump_out_days = models.PositiveSmallIntegerField(
        "bump-out days", null=True, blank=True,
        help_text="Pack-down days after the end. Blank: the dimension's default.")
    season = models.BooleanField(
        null=True, blank=True,
        help_text="A season only takes a day when nothing else is on. Blank: worked out from its length.")
    is_active = models.BooleanField(default=True)

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            models.UniqueConstraint("dimension", Lower("code"), name="core_dimensionvalue_code_uniq",
                                    violation_error_message="Another value in this dimension already uses this code."),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(start_date__isnull=False, end_date__gte=F("start_date")),
                name="core_dimensionvalue_end_after_start",
                violation_error_message="The end can't be before the start, and needs a start."),
        ]

    def __str__(self):
        return f"{self.dimension}: {self.name}"

    @property
    def last_date(self):
        """The last day, or None without dates."""
        return self.end_date or self.start_date

    @property
    def is_season(self):
        """Explicitly a season, or (when not set) longer than the dimension's season length."""
        if self.season is not None:
            return self.season
        if self.start_date is None:
            return False
        return (self.last_date - self.start_date).days + 1 > self.dimension.season_days

    def window(self):
        """(first bump day, start, end, last bump day), or None without a start date."""
        if self.start_date is None:
            return None
        before = self.dimension.bump_in_days if self.bump_in_days is None else self.bump_in_days
        after = self.dimension.bump_out_days if self.bump_out_days is None else self.bump_out_days
        return (self.start_date - timedelta(days=before), self.start_date, self.last_date,
                self.last_date + timedelta(days=after))

    def clean(self):
        """Check the dates and ``attributes`` against the dimension's field definitions: no unknown keys, required
        fields present, and each value of the declared type."""
        super().clean()
        if self.end_date and not self.start_date:
            raise ValidationError({"start_date": "Give the start as well as the end."})
        if self.end_date and self.start_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "The end can't be before the start."})
        if not isinstance(self.attributes, dict):
            raise ValidationError({"attributes": "Must be an object of field values."})
        specs = {spec["key"]: spec for spec in self.dimension.attribute_fields}
        errors = [f"Unknown field {key!r}." for key in self.attributes if key not in specs]
        for key, spec in specs.items():
            value = self.attributes.get(key)
            if value in (None, ""):
                if spec.get("required"):
                    errors.append(f"{spec.get('label', key)} is required.")
            elif not _attribute_ok(spec.get("type", "text"), value):
                errors.append(f"{spec.get('label', key)} must be a {spec.get('type', 'text')} value.")
        if errors:
            raise ValidationError({"attributes": errors})


_ONE_LINE = (
    Q(document_line__isnull=False, bank_transaction_line__isnull=True, journal_line__isnull=True)
    | Q(document_line__isnull=True, bank_transaction_line__isnull=False, journal_line__isnull=True)
    | Q(document_line__isnull=True, bank_transaction_line__isnull=True, journal_line__isnull=False)
)


class Tag(TenantModel):
    """Attributes a share (``allocation``) of one source line to one value of a dimension.

    Tags are the per-line result reports read. They are derived from ``Assignment`` rows (what someone or some
    rule decided, at line or transaction level) by ``core.tagging.apply_assignments``.

    A line's live tags within one dimension must sum to exactly 1.0, so P&L by dimension (amount x allocation)
    ties to the source without double counting. That cross-row rule can't be a database constraint: write tags
    only through ``core.tagging`` and check with ``core.tagging.unbalanced_lines``.
    """

    class Method(models.TextChoices):
        RULE = "rule", "Attribution rule"
        TRACKING = "tracking", "From source tracking category"
        IMPORT = "import", "File import"
        MANUAL = "manual", "Manual"

    class Confidence(models.TextChoices):
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Status(models.TextChoices):
        PROPOSED = "proposed", "Proposed"
        CONFIRMED = "confirmed", "Confirmed"
        REJECTED = "rejected", "Rejected"
        SUPERSEDED = "superseded", "Superseded by a later tagging"
        STALE = "stale", "Stale (source changed)"

    NOT_LIVE = (Status.REJECTED, Status.SUPERSEDED)

    document_line = models.ForeignKey(DocumentLine, null=True, blank=True, on_delete=models.CASCADE, related_name="tags")
    bank_transaction_line = models.ForeignKey(
        BankTransactionLine, null=True, blank=True, on_delete=models.CASCADE, related_name="tags"
    )
    journal_line = models.ForeignKey(JournalLine, null=True, blank=True, on_delete=models.CASCADE, related_name="tags")
    dimension = models.ForeignKey(Dimension, on_delete=models.CASCADE, related_name="+", editable=False)
    dimension_value = models.ForeignKey(DimensionValue, on_delete=models.PROTECT, related_name="tags")
    allocation = models.DecimalField(max_digits=13, decimal_places=12, default=Decimal("1"),
                                     help_text="Share of the line attributed to this value, 0 < allocation <= 1.")
    method = models.CharField(max_length=20, choices=Method.choices)
    rule = models.CharField(max_length=100, blank=True, help_text="Identifier of the rule that proposed the tag.")
    confidence = models.CharField(max_length=10, choices=Confidence.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROPOSED)
    set_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Empty when set by the system.",
    )
    set_at = models.DateTimeField(default=timezone.now)
    line_source_hash = models.CharField(max_length=64, blank=True, help_text="Line's source_hash when tagged.")
    note = models.TextField(blank=True)
    assignment = models.ForeignKey(
        "Assignment", null=True, blank=True, on_delete=models.CASCADE, related_name="tags",
        help_text="The assignment this tag was derived from.",
    )

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            models.CheckConstraint(condition=_ONE_LINE, name="core_tag_exactly_one_line"),
            models.CheckConstraint(condition=Q(allocation__gt=0, allocation__lte=1), name="core_tag_allocation_range"),
        ] + [
            # A value appears at most once among a line's live tags; splits use different values.
            models.UniqueConstraint(
                fields=[field, "dimension_value"],
                condition=~Q(status__in=["rejected", "superseded"]) & Q(**{f"{field}__isnull": False}),
                name=f"core_tag_live_value_per_{field}",
            )
            for field in ("document_line", "bank_transaction_line", "journal_line")
        ]
        indexes = [models.Index(fields=["organisation", "status"])]

    @property
    def line(self):
        return self.document_line or self.bank_transaction_line or self.journal_line

    @property
    def is_stale(self):
        return self.status == self.Status.STALE or self.line_source_hash != self.line.source_hash

    def save(self, *args, **kwargs):
        self.dimension_id = self.dimension_value.dimension_id
        if not self.pk and not self.line_source_hash:
            self.line_source_hash = self.line.source_hash
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.line} -> {self.dimension_value}"


TARGET_FIELDS = (
    "document_line", "bank_transaction_line", "journal_line",  # line level
    "document", "bank_transaction", "journal",  # transaction level
)
_ONE_TARGET = Q()
for _field in TARGET_FIELDS:
    _ONE_TARGET |= Q(**{f"{_field}__isnull": False}) & Q(
        *(Q(**{f"{other}__isnull": True}) for other in TARGET_FIELDS if other != _field)
    )


class Assignment(TenantModel):
    """A decision that one line, or every line of one transaction, belongs to one or more values of a dimension
    (split by ``AssignmentShare.allocation``). Tagging a group of transactions creates one transaction-level
    assignment per transaction, sharing a ``batch`` id.

    For each line, the winning live assignment is chosen by precedence: manual beats system (rule, tracking,
    import), then line level beats transaction level, then the newest wins. ``core.tagging.apply_assignments``
    turns winners into ``Tag`` rows. A transaction-level assignment also covers lines added later in the source.
    """

    class Level(models.TextChoices):
        LINE = "line", "Line"
        TRANSACTION = "transaction", "Transaction"

    document_line = models.ForeignKey(DocumentLine, null=True, blank=True, on_delete=models.CASCADE,
                                      related_name="assignments")
    bank_transaction_line = models.ForeignKey(BankTransactionLine, null=True, blank=True, on_delete=models.CASCADE,
                                              related_name="assignments")
    journal_line = models.ForeignKey(JournalLine, null=True, blank=True, on_delete=models.CASCADE,
                                     related_name="assignments")
    document = models.ForeignKey(Document, null=True, blank=True, on_delete=models.CASCADE,
                                 related_name="assignments")
    bank_transaction = models.ForeignKey(BankTransaction, null=True, blank=True, on_delete=models.CASCADE,
                                         related_name="assignments")
    journal = models.ForeignKey(Journal, null=True, blank=True, on_delete=models.CASCADE, related_name="assignments")
    level = models.CharField(max_length=20, choices=Level.choices, editable=False)
    dimension = models.ForeignKey(Dimension, on_delete=models.CASCADE, related_name="assignments")
    method = models.CharField(max_length=20, choices=Tag.Method.choices)
    rule = models.CharField(max_length=100, blank=True, help_text="Identifier of the rule that proposed it.")
    confidence = models.CharField(max_length=10, choices=Tag.Confidence.choices)
    status = models.CharField(max_length=20, choices=Tag.Status.choices, default=Tag.Status.PROPOSED)
    batch = models.UUIDField(null=True, blank=True, db_index=True,
                             help_text="Shared by assignments made together, e.g. tagging a group of transactions.")
    set_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
        help_text="Empty when set by the system.",
    )
    set_at = models.DateTimeField(default=timezone.now)
    note = models.TextField(blank=True)

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            models.CheckConstraint(condition=_ONE_TARGET, name="core_assignment_exactly_one_target"),
        ]
        indexes = [models.Index(fields=["organisation", "dimension", "status"])]

    @property
    def target_field(self):
        return next(field for field in TARGET_FIELDS if getattr(self, f"{field}_id"))

    @property
    def target(self):
        return getattr(self, self.target_field)

    @property
    def is_manual(self):
        return self.method == Tag.Method.MANUAL

    def save(self, *args, **kwargs):
        self.level = self.Level.LINE if self.target_field.endswith("_line") else self.Level.TRANSACTION
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.target} -> {self.dimension} ({self.get_method_display()})"


class AssignmentShare(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="shares")
    dimension_value = models.ForeignKey(DimensionValue, on_delete=models.PROTECT, related_name="+")
    allocation = models.DecimalField(max_digits=13, decimal_places=12, default=Decimal("1"))

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assignment", "dimension_value"], name="core_assignmentshare_uniq"),
            models.CheckConstraint(condition=Q(allocation__gt=0, allocation__lte=1),
                                   name="core_assignmentshare_allocation_range"),
        ]

    def __str__(self):
        return f"{self.dimension_value} {self.allocation}"


class ImportFile(TenantModel):
    """Register of import files built for posting into a target system. Stamping records who approved the file
    and the SHA-256 of its exact bytes; any later edit to the file invalidates the stamp."""

    class Status(models.TextChoices):
        BUILT = "built", "Built"
        STAMPED = "stamped", "Stamped"
        POSTED = "posted", "Posted"
        REJECTED = "rejected", "Rejected"
        # A copy of journals still in draft, e.g. sent by email for a look: never stamped, not for import.
        DRAFT_COPY = "draft_copy", "Draft copy"

    target_system = models.CharField(max_length=20, choices=SourceSystem.choices, default=SourceSystem.XERO)
    profile = models.CharField(max_length=100, help_text="Output profile used to build the file.")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.BUILT)
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=1024, blank=True)
    row_count = models.PositiveIntegerField(default=0)
    validation = models.JSONField(default=dict, blank=True)
    sha256 = models.CharField(max_length=64, blank=True, help_text="Hash of the file bytes at stamp time.")
    built_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    stamped_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    stamped_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    posted_at = models.DateTimeField(null=True, blank=True)
    rejected_reason = models.TextField(blank=True)
    # The file itself, kept so it can be downloaded again and its stamp re-checked. Import files are small.
    content = models.BinaryField(null=True, blank=True, editable=False)
    content_type = models.CharField(max_length=100, blank=True)
    invoice_setup = models.ForeignKey("InvoiceSetup", null=True, blank=True, on_delete=models.SET_NULL,
                                      related_name="files")

    class Meta(TenantModel.Meta):
        indexes = [models.Index(fields=["organisation", "status"])]

    def __str__(self):
        return f"{self.file_name} ({self.get_status_display()})"

    @staticmethod
    def hash_bytes(content):
        return hashlib.sha256(content).hexdigest()

    def stamp(self, user, content):
        if self.status != self.Status.BUILT:
            raise ValidationError(f"Only built files can be stamped (status is {self.status}).")
        self.sha256 = self.hash_bytes(content)
        self.stamped_by = user
        self.stamped_at = timezone.now()
        self.status = self.Status.STAMPED
        self.save()

    def stamp_is_valid(self, content):
        return bool(self.sha256) and self.hash_bytes(content) == self.sha256


# --- Invoice set-up ---------------------------------------------------------------------------------------------

class ImportFormat(models.Model):
    """The layout a target system accepts for importing a document, e.g. Xero's sales invoice CSV. Shared by every
    organisation using that system; an organisation with a customised system gets a format of its own."""

    class DocumentType(models.TextChoices):
        SALES_INVOICE = "sales_invoice", "Sales invoice"
        MANUAL_JOURNAL = "manual_journal", "Manual journal"

    class DateFormat(models.TextChoices):
        DAY_FIRST = "%d/%m/%Y", "Day first (31/10/2026)"
        MONTH_FIRST = "%m/%d/%Y", "Month first (10/31/2026)"
        ISO = "%Y-%m-%d", "ISO (2026-10-31)"

    name = models.CharField(max_length=100, unique=True)
    system = models.CharField(max_length=20, choices=SourceSystem.choices)
    document_type = models.CharField(max_length=30, choices=DocumentType.choices, default=DocumentType.SALES_INVOICE)
    columns = models.JSONField(
        default=list, help_text='Columns in file order: [{"name": "*ContactName", "field": "contact_name"}, ...]. '
                                'A leading * marks a column the system requires.')
    file_type = models.CharField(max_length=10, default="csv")
    date_format = models.CharField(max_length=20, choices=DateFormat.choices, default=DateFormat.DAY_FIRST,
                                   help_text="How dates are written in journal files. Invoice files take theirs "
                                             "from the invoice set-up.")
    notes = models.TextField(blank=True, help_text="How the system reads the file: date format, grouping, limits.")
    is_active = models.BooleanField(default=True, help_text="Journal files use the first active Manual journal "
                                                            "format for the system, by name.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["system", "name"]

    def __str__(self):
        return self.name

    @property
    def headers(self):
        return [c["name"] for c in self.columns]

    @property
    def required_fields(self):
        return [c["field"] for c in self.columns if c["name"].startswith("*")]


class InvoiceSetup(TenantModel):
    """How one organisation creates customer invoices in one of its systems: the import format, defaults, the
    items it bills, where the billing information comes from and what to ask before approval. Read by
    /_createInvoice."""

    class DateFormat(models.TextChoices):
        DAY_FIRST = "%d/%m/%Y", "Day first (31/10/2026)"
        MONTH_FIRST = "%m/%d/%Y", "Month first (10/31/2026)"
        ISO = "%Y-%m-%d", "ISO (2026-10-31)"

    name = models.CharField(max_length=100, help_text='e.g. "Event invoices" or "Labour hire invoices".')
    system = models.CharField(max_length=20, choices=SourceSystem.choices, default=SourceSystem.XERO)
    import_format = models.ForeignKey(ImportFormat, on_delete=models.PROTECT, related_name="setups")
    tax_basis = models.CharField(max_length=20, choices=LineAmountType.choices, default=LineAmountType.EXCLUSIVE,
                                 help_text="Whether prices are entered including or excluding tax. Choose the same "
                                           "on the system's import screen.")
    date_format = models.CharField(max_length=20, choices=DateFormat.choices, default=DateFormat.DAY_FIRST,
                                   help_text="Must match the organisation's region in the system.")
    due_days = models.PositiveIntegerField(default=14, help_text="Due date = invoice date + this many days.")
    branding_theme = models.CharField(max_length=100, blank=True)
    default_account_code = models.CharField(max_length=20, blank=True)
    default_tax_type = models.CharField(max_length=100, blank=True, help_text='As named in the system, e.g. "GST on Income".')
    tracking_name = models.CharField(max_length=100, blank=True,
                                     help_text="Tracking category each line is tagged to, e.g. Event or Job.")
    reference_pattern = models.CharField(max_length=200, blank=True,
                                         help_text='How the reference is written, e.g. "{event} - {event_date}" or "{customer_job}".')
    sources = models.TextField(blank=True, help_text="Where billing information comes from, one per line, e.g. "
                                                     "hire agreement, event order, supplier bills, timesheets.")
    questions = models.TextField(blank=True, help_text="Questions to ask before approval, one per line.")
    instructions = models.TextField(blank=True, help_text="Anything else /_createInvoice should know about how "
                                                          "this organisation bills.")
    is_active = models.BooleanField(default=True)

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            models.UniqueConstraint(fields=["organisation", "system", "name"], name="core_invoicesetup_name_uniq"),
        ]
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.get_system_display()})"

    def clean(self):
        if self.import_format_id and self.import_format.system != self.system:
            raise ValidationError({"import_format": "Choose a format for the same system."})


class InvoiceItem(TenantModel):
    """Something the organisation bills, with how it is priced and coded."""

    class Unit(models.TextChoices):
        FLAT = "flat", "Flat fee"
        HOUR = "hour", "Per hour"
        DAY = "day", "Per day"
        HEAD = "head", "Per head"
        EACH = "each", "Each"
        PERCENT = "percent", "% of an amount"
        AT_COST = "at_cost", "At cost (from supplier bill)"

    setup = models.ForeignKey(InvoiceSetup, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=200, help_text="As it should appear on the invoice.")
    aliases = models.CharField(max_length=500, blank=True,
                               help_text='Other names in source documents, comma separated, e.g. "Fire Warden".')
    unit = models.CharField(max_length=20, choices=Unit.choices, default=Unit.FLAT)
    rate = models.DecimalField(null=True, blank=True, **MONEY, help_text="Standard rate; leave blank if it varies.")
    markup_percent = models.DecimalField(null=True, blank=True, max_digits=7, decimal_places=2)
    account_code = models.CharField(max_length=20, blank=True, help_text="Blank = the set-up's default.")
    tax_type = models.CharField(max_length=100, blank=True, help_text="Blank = the set-up's default.")
    item_code = models.CharField(max_length=50, blank=True, help_text="The system's inventory item code, if used.")
    notes = models.CharField(max_length=500, blank=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta(TenantModel.Meta):
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.organisation_id = self.setup.organisation_id
        super().save(*args, **kwargs)


class AuditLog(TenantModel):
    """Append-only log of every command, approval, stamp and override."""

    class Action(models.TextChoices):
        COMMAND = "command", "Command"
        APPROVAL = "approval", "Approval"
        STAMP = "stamp", "Stamp"
        OVERRIDE = "override", "Override"
        CONNECT = "connect", "Connect"
        DISCONNECT = "disconnect", "Disconnect"
        SYNC = "sync", "Sync"
        BUILD = "build", "Builder change"
        DOWNLOAD = "download", "File download"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=20, choices=Action.choices)
    input = models.TextField(blank=True)
    result = models.JSONField(default=dict, blank=True)
    succeeded = models.BooleanField(default=True)
    target_type = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=255, blank=True)

    class Meta(TenantModel.Meta):
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["organisation", "created_at"])]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("Audit log entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Audit log entries cannot be deleted.")

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} {self.input[:40]}"


# --- Balance sheet reconciliation -------------------------------------------------------------------------------


class Reconciliation(TenantModel):
    """One balance sheet account reconciled at one period end: the Xero balance, what supports it (a statement
    balance, the ledger, a schedule), the reconciling items between them and who prepared and reviewed it.

    The Xero balance should equal the supporting balance plus the reconciling items. ``items``: [{"description",
    "amount", "date", "source": "manual" | "carried" | "xero"}], amounts signed the way they move the Xero balance.
    Any change after sign-off clears it, and so does a change in the Xero balance, so a signed reconciliation
    always matches the figure it was signed against."""

    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="reconciliations")
    period_end = models.DateField()
    method = models.CharField(max_length=20, choices=ReconMethod.choices)
    gl_balance = models.DecimalField(**MONEY, default=Decimal("0"), help_text="Xero balance when last worked on.")
    support_balance = models.DecimalField(**MONEY, null=True, blank=True,
                                          help_text="The supporting balance: the bank statement's closing balance, "
                                                    "the ledger, a schedule or a third-party statement.")
    items = models.JSONField(default=list, blank=True)
    schedule = models.JSONField(default=list, blank=True, help_text="The lines making up the supporting balance: "
                                "[{description, reference, amount, from, to, notes}].")
    schedule_source = models.JSONField(default=dict, blank=True,
                                       help_text="Where the schedule came from: file name, SHA-256, rows, who, when. "
                                                 "The file itself isn't kept.")
    notes = models.TextField(blank=True)
    prepared_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    prepared_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            models.UniqueConstraint(fields=["account", "period_end"], name="core_reconciliation_account_period_uniq"),
        ]
        ordering = ["period_end", "account__code"]

    def __str__(self):
        return f"{self.account} at {self.period_end:%d %b %Y}"

    @property
    def items_total(self):
        return sum((Decimal(i["amount"]) for i in self.items), Decimal("0"))

    @property
    def difference(self):
        """Unexplained: Xero balance less support less reconciling items. None until there's a supporting balance."""
        if self.support_balance is None:
            return None
        return self.gl_balance - self.support_balance - self.items_total

    @property
    def self_reviewed(self):
        return self.reviewed_by_id is not None and self.reviewed_by_id == self.prepared_by_id

    def clear_signoff(self):
        changed = bool(self.prepared_at or self.reviewed_at)
        self.prepared_by = self.prepared_at = self.reviewed_by = self.reviewed_at = None
        return changed


# --- Overlay journals -------------------------------------------------------------------------------------------

class OverlayCounter(models.Model):
    """The last overlay journal number given out in an organisation. Numbers are never used again, even after a
    journal has left the bucket."""

    organisation = models.OneToOneField(Organisation, on_delete=models.CASCADE, related_name="+")
    last = models.PositiveIntegerField(default=0)


class Adjustment(TenantModel):
    """An overlay journal (OJ-0012): the difference between what the accounts should be and what is in Xero. There
    is one bucket of them, whoever made them (a person in /OJ, or iLA from labour, accruals, …), with two statuses:

    * **Draft**: being worked on. A person's draft is private to them; iLA's drafts (``made_by`` empty) are seen by
      everyone and kept up to date by iLA.
    * **To be posted**: its Xero import file has been generated (that is what makes it To be posted). Locked until
      it's taken back to Draft, which cancels the file.

    Once a journal is in Xero it leaves the bucket (the row is deleted; the audit log keeps the record), so nothing
    is counted twice. iLA never posts to Xero.
    """

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        TO_POST = "to_post", "To be posted"

    number = models.PositiveIntegerField(editable=False)
    date = models.DateField(help_text="The journal date.")
    period_end = models.DateField(help_text="Last day of the month it belongs to.")
    narration = models.CharField(max_length=255)
    origin = models.CharField(max_length=30, blank=True, help_text="What made it: labour, labour-estimate, … "
                                                                   "Blank: composed by a person.")
    origin_ref = models.CharField(max_length=100, blank=True, help_text="e.g. the pay run it was built from.")
    evidence = models.CharField(max_length=255, blank=True, help_text="e.g. the pay-run file.")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    made_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+", help_text="Blank: made by iLA.")
    reverse_date = models.DateField(null=True, blank=True, help_text="Blank: doesn't reverse.")
    file_revision = models.PositiveSmallIntegerField(default=0, help_text="Import files generated for it so far.")
    import_file = models.ForeignKey(ImportFile, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    version = models.PositiveIntegerField(default=0, help_text="The version shown (for undo and redo).")
    note = models.TextField(blank=True)

    class Meta(TenantModel.Meta):
        constraints = TenantModel.Meta.constraints + [
            models.UniqueConstraint(fields=["organisation", "number"], name="core_adjustment_number_uniq")]
        ordering = ["number"]
        verbose_name = "overlay journal"

    def __str__(self):
        return f"{self.reference} {self.narration} ({self.date:%d/%m/%Y})"

    @property
    def code(self):
        """OJ-0012: the part that never changes."""
        return f"OJ-{self.number:04d}"

    @property
    def reference(self):
        """OJ-0012-d while a draft; OJ-0012-p2 once its second import file has been generated."""
        return f"{self.code}-d" if self.status == self.Status.DRAFT else f"{self.code}-p{self.file_revision}"

    @property
    def is_draft(self):
        return self.status == self.Status.DRAFT

    @property
    def by_ila(self):
        return self.made_by_id is None

    def save(self, *args, **kwargs):
        if not self.number:
            from django.db import transaction  # noqa: PLC0415

            with transaction.atomic():
                counter, _ = OverlayCounter.objects.select_for_update().get_or_create(organisation=self.organisation)
                counter.last += 1
                counter.save()
                self.number = counter.last
        super().save(*args, **kwargs)

    @property
    def debit_total(self):
        return sum((line.amount for line in self.lines.all() if line.amount > 0), Decimal("0"))

    @property
    def out_by(self):
        """Debits less credits: zero when it balances."""
        return sum((line.amount for line in self.lines.all()), Decimal("0"))


class AdjustmentLine(models.Model):
    """One line of an overlay journal, as it would go into Xero: account, amount (debit positive) and up to two
    tracking options. ``value`` is the dimension value the line carries (e.g. the event), if any."""

    adjustment = models.ForeignKey(Adjustment, on_delete=models.CASCADE, related_name="lines")
    line_number = models.PositiveIntegerField(default=0)
    account_code = models.CharField(max_length=20)
    description = models.CharField(max_length=255, blank=True)
    amount = models.DecimalField(help_text="Signed: debit positive, credit negative.", **MONEY)
    tax_rate = models.CharField(max_length=50, blank=True, help_text="Blank: BAS Excluded.")
    tracking_name1 = models.CharField(max_length=100, blank=True)
    tracking_option1 = models.CharField(max_length=100, blank=True)
    tracking_name2 = models.CharField(max_length=100, blank=True)
    tracking_option2 = models.CharField(max_length=100, blank=True)
    value = models.ForeignKey(DimensionValue, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["adjustment", "line_number"]

    def __str__(self):
        return f"{self.account_code} {self.amount}"


class AdjustmentVersion(models.Model):
    """The journal as it stood after a change, for undo, redo and going back to an earlier version."""

    adjustment = models.ForeignKey(Adjustment, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    what = models.CharField(max_length=255, blank=True, help_text="The change that made it.")
    snapshot = models.JSONField()
    made_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["adjustment", "number"]
        constraints = [models.UniqueConstraint(fields=["adjustment", "number"], name="core_adjustmentversion_uniq")]
