"""Admin for email routines: authorised senders, the routines with what they send back, and the mail log."""

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse

from console import builder
from console.parser import CommandSyntaxError, parse
from console.registry import lookup
from core.models import Dimension, Organisation

from .models import AuthorisedSender, EmailRoutine, MailMessage, RoutineOutput

# The first routine this was designed for; added (switched off) from the routines page as something to start from.
LABOUR_EXAMPLE = {
    "name": "Labour by event",
    "trigger": "/splittag --labour",
    "steps": "/splittag --labour {params}",
    "approval": EmailRoutine.Approval.NONE,
    "after_approval": "",
    "reply_intro": "The journal that tags this pay run's payroll journal by event is attached as a draft copy. "
                   "Nothing has been posted.",
    "note": "Example added by iLA. Email the pay run's breakdown by date as an attachment (and, if the payroll "
            "journal isn't in Xero yet, its file too). Change anything, then switch it on.",
}


def _command_problems(text, *, many):
    """Problems with command lines typed in admin, using the builder's checks ({text} and {params} allowed)."""
    try:
        steps = builder.clean_steps(text)
    except ValueError as exc:
        return list(exc.args)
    return [] if many or len(steps) == 1 else ["Give one command."]


class RoutineForm(forms.ModelForm):
    class Meta:
        model = EmailRoutine
        fields = "__all__"
        widgets = {"steps": forms.Textarea(attrs={"rows": 4, "cols": 90}),
                   "after_approval": forms.Textarea(attrs={"rows": 3, "cols": 90}),
                   "reply_intro": forms.Textarea(attrs={"rows": 2, "cols": 90}),
                   "note": forms.Textarea(attrs={"rows": 2, "cols": 90}),
                   "trigger": forms.TextInput(attrs={"size": 60})}

    def clean_trigger(self):
        trigger = " ".join(self.cleaned_data["trigger"].split())
        if trigger.startswith(("/", "_")):
            try:
                parsed = parse(trigger)
            except CommandSyntaxError as exc:
                raise forms.ValidationError(str(exc)) from None
            if not parsed.name.startswith("_") and lookup(parsed.name) is None:
                raise forms.ValidationError(f"There's no /{parsed.name} command.")
        return trigger

    def clean_steps(self):
        text = self.cleaned_data["steps"].strip()
        if text:
            problems = _command_problems(text, many=True)
            if problems:
                raise forms.ValidationError(problems)
        return text

    def clean_after_approval(self):
        text = self.cleaned_data["after_approval"].strip()
        if text:
            problems = _command_problems(text, many=True)
            if problems:
                raise forms.ValidationError(problems)
        return text

    def clean(self):
        data = super().clean()
        trigger, steps = data.get("trigger", ""), data.get("steps", "")
        if trigger and not steps and not trigger.startswith(("/", "_")):
            self.add_error("steps", "A trigger in your own words needs the commands to run.")
        if data.get("after_approval") and data.get("approval") != EmailRoutine.Approval.REPLY:
            self.add_error("after_approval", "Only for a routine that waits for approval.")
        if data.get("approval") == EmailRoutine.Approval.REPLY and not (data.get("approval_word") or "").strip():
            self.add_error("approval_word", "Give the word the sender replies with, e.g. approve.")
        organisation = data.get("organisation")
        for sender in data.get("also_send_to") or []:
            if organisation and sender.organisation_id != organisation.pk:
                self.add_error("also_send_to", f"{sender.email} isn't an authorised sender of {organisation.name}.")
        return data


class OutputForm(forms.ModelForm):
    class Meta:
        model = RoutineOutput
        fields = "__all__"
        widgets = {"command": forms.TextInput(attrs={"size": 44}), "accounts": forms.TextInput(attrs={"size": 22}),
                   "file_name": forms.TextInput(attrs={"size": 26})}

    def clean_command(self):
        command = self.cleaned_data["command"].strip()
        if command:
            problems = _command_problems(command, many=False)
            if problems:
                raise forms.ValidationError(problems)
        return command


class OutputInline(admin.StackedInline):
    model = RoutineOutput
    form = OutputForm
    extra = 0
    verbose_name = "output"
    verbose_name_plural = ("What goes back (outputs). None: the results of the steps, in the email. A journal file "
                           "is always a draft copy: sending it never changes a journal's status")
    fieldsets = (
        (None, {"fields": (("order", "kind", "when"),)}),
        ("If it is a report", {"fields": (("command",), ("in_body", "as_excel"))}),
        ("If it is a journal file", {"fields": (("journal", "import_format"), ("dimension", "accounts"))}),
        ("Attachment", {"fields": ("file_name",)}),
    )

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "dimension":
            routine_id = request.resolver_match.kwargs.get("object_id") if request.resolver_match else None
            routine = EmailRoutine.objects.filter(pk=routine_id).first() if routine_id else None
            kwargs["queryset"] = (Dimension.objects.filter(organisation=routine.organisation) if routine
                                  else Dimension.objects.all())
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(EmailRoutine)
class EmailRoutineAdmin(admin.ModelAdmin):
    """What an email to iLA runs and what goes back. One routine per kind of email."""

    form = RoutineForm
    inlines = [OutputInline]
    change_list_template = "admin/mailroom/emailroutine/change_list.html"
    list_display = ("name", "organisation", "trigger", "approval", "outputs_count", "senders_count", "is_active")
    list_filter = ("organisation", "is_active", "approval")
    search_fields = ("name", "trigger")
    readonly_fields = ("in_words",)
    filter_horizontal = ("also_send_to",)
    fieldsets = (
        (None, {"fields": ("organisation", "name", "is_active", "in_words")}),
        ("What comes in", {"fields": ("trigger",)}),
        ("What iLA runs", {"fields": ("steps",)}),
        ("Approval", {"fields": ("approval", "approval_word", "after_approval")}),
        ("The reply", {"fields": ("reply_intro", "also_send_to")}),
        ("Notes", {"fields": ("note",)}),
    )

    @admin.display(description="In words")
    def in_words(self, obj):
        return obj.describe() or "Shown once the routine is saved."

    @admin.display(description="Outputs")
    def outputs_count(self, obj):
        return obj.outputs.count() or "Results in the email"

    @admin.display(description="Senders")
    def senders_count(self, obj):
        own = obj.senders.filter(is_active=True).count()
        everyone = AuthorisedSender.objects.filter(organisation=obj.organisation, is_active=True,
                                                   routines__isnull=True).count()
        return own + everyone

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "also_send_to":
            kwargs["queryset"] = AuthorisedSender.objects.select_related("organisation").filter(is_active=True)
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def changelist_view(self, request, extra_context=None):
        context = {"example_organisations": Organisation.objects.order_by("name")}
        return super().changelist_view(request, {**context, **(extra_context or {})})

    def get_urls(self):
        return [path("example/<int:organisation_id>/", self.admin_site.admin_view(self.add_example),
                     name="mailroom_emailroutine_example")] + super().get_urls()

    def add_example(self, request, organisation_id):
        """Add the labour-by-event routine for an organisation, switched off, as something to start from."""
        if request.method != "POST" or not self.has_add_permission(request):
            raise PermissionDenied
        organisation = get_object_or_404(Organisation, pk=organisation_id)
        name, number = LABOUR_EXAMPLE["name"], 1
        while EmailRoutine.objects.filter(organisation=organisation, name=name).exists():
            number += 1
            name = f"{LABOUR_EXAMPLE['name']} {number}"
        taken = EmailRoutine.objects.filter(organisation=organisation,
                                            trigger__iexact=LABOUR_EXAMPLE["trigger"]).exists()
        routine = EmailRoutine.objects.create(
            organisation=organisation, is_active=False, created_by=request.user, updated_by=request.user,
            **{**LABOUR_EXAMPLE, "name": name,
               "trigger": LABOUR_EXAMPLE["trigger"] + (f" (example {number})" if taken else "")})
        RoutineOutput.objects.bulk_create([
            RoutineOutput(routine=routine, order=1, kind=RoutineOutput.Kind.REPORT, when=RoutineOutput.When.PREVIEW,
                          in_body=True, as_excel=False),
            RoutineOutput(routine=routine, order=2, kind=RoutineOutput.Kind.JOURNAL, when=RoutineOutput.When.PREVIEW,
                          journal=RoutineOutput.Journal.STEPS, in_body=False,
                          file_name="Labour by event {period}"),
        ])
        messages.success(request, f'Added "{routine.name}" for {organisation.name}, switched off. Change what you '
                                  "need, then tick Is active.")
        return redirect(reverse("admin:mailroom_emailroutine_change", args=[routine.pk]))


class SenderForm(forms.ModelForm):
    class Meta:
        model = AuthorisedSender
        fields = "__all__"

    def clean(self):
        data = super().clean()
        organisation = data.get("organisation")
        for routine in data.get("routines") or []:
            if organisation and routine.organisation_id != organisation.pk:
                self.add_error("routines", f'"{routine.name}" belongs to another organisation.')
        return data


@admin.register(AuthorisedSender)
class AuthorisedSenderAdmin(admin.ModelAdmin):
    """Who iLA takes commands from by email. Anyone else is ignored and gets no reply."""

    form = SenderForm
    list_display = ("email", "organisation", "user", "may_approve", "routines_allowed", "is_active")
    list_filter = ("organisation", "is_active", "may_approve")
    search_fields = ("email", "note")
    filter_horizontal = ("routines",)
    fields = ("organisation", "email", "user", "may_approve", "routines", "is_active", "note")

    @admin.display(description="Routines")
    def routines_allowed(self, obj):
        names = [r.name for r in obj.routines.all()]
        return ", ".join(names) if names else "Every active routine"


@admin.register(MailMessage)
class MailMessageAdmin(admin.ModelAdmin):
    """Every email iLA looked at. Read only."""

    list_display = ("received_at", "from_address", "command", "organisation", "routine", "status", "reason")
    list_filter = ("status", "organisation", "routine")
    search_fields = ("from_address", "subject", "command")
    date_hierarchy = "received_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
