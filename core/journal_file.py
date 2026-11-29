"""Manual journal import files, laid out as the Import format in admin says (Core > Import formats, document type
Manual journal). Overlay journals (/OJ, labour's pay-run journals) and the accrual journal all write through here,
so changing the format in admin changes every journal file.

A row is a list in ``FIELDS`` order, with the date already as text (``format_date``) and the amount to two decimals.
"""

import csv
import io

FIELDS = ("narration", "date", "description", "account_code", "tax_rate", "amount", "tracking_name1",
          "tracking_option1", "tracking_name2", "tracking_option2")
DEFAULT_NAME = "Xero manual journal CSV"
DEFAULT_DATE_FORMAT = "%d/%m/%Y"
# Xero's own template (Accounting > Manual journals > Import).
XERO_MANUAL_JOURNAL_COLUMNS = [
    {"name": "*Narration", "field": "narration"}, {"name": "*Date", "field": "date"},
    {"name": "Description", "field": "description"}, {"name": "*AccountCode", "field": "account_code"},
    {"name": "*TaxRate", "field": "tax_rate"}, {"name": "*Amount", "field": "amount"},
    {"name": "TrackingName1", "field": "tracking_name1"}, {"name": "TrackingOption1", "field": "tracking_option1"},
    {"name": "TrackingName2", "field": "tracking_name2"}, {"name": "TrackingOption2", "field": "tracking_option2"},
]
XERO_MANUAL_JOURNAL_NOTES = (
    "Xero: Accounting > Manual journals > Import. One row per journal line; rows with the same narration and date "
    "make one journal, which must add up to nil. Debits are positive, credits negative. Journals import as drafts. "
    "Fields iLA can fill: " + ", ".join(FIELDS) + "."
)


def journal_format(system="xero"):
    """The active Manual journal format for the system (the first by name), or None: then Xero's own layout."""
    from .models import ImportFormat

    return (ImportFormat.objects.filter(document_type=ImportFormat.DocumentType.MANUAL_JOURNAL, system=system,
                                        is_active=True).order_by("name").first())


def columns(fmt=None):
    return (fmt.columns if fmt is not None and fmt.columns else None) or XERO_MANUAL_JOURNAL_COLUMNS


def headers(fmt=None):
    return [c["name"] for c in columns(fmt)]


def profile(fmt=None):
    """The name kept on the import file's row in the register."""
    return fmt.name if fmt is not None else DEFAULT_NAME


def format_date(day, fmt=None):
    return day.strftime((fmt.date_format if fmt is not None else "") or DEFAULT_DATE_FORMAT)


def to_csv(rows, fmt=None):
    """The file's bytes: the format's headings, then each row's values in the format's column order. A column whose
    field iLA doesn't have is left empty."""
    index = {name: i for i, name in enumerate(FIELDS)}
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers(fmt))
    for row in rows:
        writer.writerow([row[index[c["field"]]] if c.get("field") in index else "" for c in columns(fmt)])
    return out.getvalue().encode("utf-8")
