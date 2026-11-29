from django.db import migrations, models

NAME = "Xero manual journal CSV"


def add_format(apps, schema_editor):
    from core.journal_file import XERO_MANUAL_JOURNAL_COLUMNS, XERO_MANUAL_JOURNAL_NOTES

    apps.get_model("core", "ImportFormat").objects.update_or_create(
        name=NAME,
        defaults={"system": "xero", "document_type": "manual_journal", "columns": XERO_MANUAL_JOURNAL_COLUMNS,
                  "file_type": "csv", "date_format": "%d/%m/%Y", "notes": XERO_MANUAL_JOURNAL_NOTES},
    )


def remove_format(apps, schema_editor):
    apps.get_model("core", "ImportFormat").objects.filter(name=NAME).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0016_one_bucket_data")]
    operations = [
        migrations.AddField(
            model_name="importformat",
            name="date_format",
            field=models.CharField(
                choices=[("%d/%m/%Y", "Day first (31/10/2026)"), ("%m/%d/%Y", "Month first (10/31/2026)"),
                         ("%Y-%m-%d", "ISO (2026-10-31)")],
                default="%d/%m/%Y",
                help_text="How dates are written in journal files. Invoice files take theirs from the invoice "
                          "set-up.",
                max_length=20),
        ),
        migrations.AlterField(
            model_name="importformat",
            name="document_type",
            field=models.CharField(choices=[("sales_invoice", "Sales invoice"), ("manual_journal", "Manual journal")],
                                   default="sales_invoice", max_length=30),
        ),
        migrations.AlterField(
            model_name="importformat",
            name="is_active",
            field=models.BooleanField(default=True, help_text="Journal files use the first active Manual journal "
                                                              "format for the system, by name."),
        ),
        migrations.AlterField(
            model_name="importfile",
            name="status",
            field=models.CharField(
                choices=[("built", "Built"), ("stamped", "Stamped"), ("posted", "Posted"), ("rejected", "Rejected"),
                         ("draft_copy", "Draft copy")],
                default="built", max_length=20),
        ),
        migrations.RunPython(add_format, remove_format),
    ]
