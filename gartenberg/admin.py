from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect
from django.urls import path
from django.utils.decorators import method_decorator
from django.utils.formats import date_format
from django.views.decorators.http import require_POST

from juntagrico.entity.share import Share
from juntagrico.entity.subtypes import SubscriptionType
from juntagrico.util import addons

from .jobs.registry import jobs
from .jobs.runner import start_in_background
from .processes import mail_admin  # noqa: F401 (registriert die Mailvorlagen)
from .models import (
    ApiAccessLog, ApiToken, BrevoAccount, BrevoProtectedAddress, EmailAuditLog, JobRun, ShareLoan,
    SubscriptionTypeProductSize, WatchedEmailAddress, WatchedEmailLog,
)


class SubscriptionTypeProductSizeInline(admin.TabularInline):
    model = SubscriptionTypeProductSize
    extra = 0
    max_num = 1


# Wie juntagrico-billing: Inline am juntagrico-Admin des Abo-Typs anhängen, statt
# dessen ModelAdmin neu zu registrieren. Funktioniert, weil 'gartenberg' in
# INSTALLED_APPS vor 'juntagrico' steht und dieses Modul daher früher geladen wird.
addons.config.register_model_inline(SubscriptionType, SubscriptionTypeProductSizeInline)


class ShareLoanInline(admin.StackedInline):
    """Checkbox «Ausgeliehen» am Anteilschein; immer genau eine Zeile, die Rechte sind die des Anteilscheins."""
    model = ShareLoan
    extra = 0
    min_num = 1  # immer sichtbar und nicht entfernbar; unverändert entsteht kein Datensatz
    max_num = 1
    can_delete = False

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm('juntagrico.view_share') or self.has_change_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm('juntagrico.change_share')

    def has_add_permission(self, request, obj=None):
        # Beim ersten Setzen an einem bestehenden Anteilschein entsteht der Datensatz: dafür genügt «ändern»
        return request.user.has_perm('juntagrico.add_share') or self.has_change_permission(request, obj)

    def get_readonly_fields(self, request, obj=None):
        # Die Zeile ohne Datensatz (`min_num`) zeigt Django auch bei reinem Leserecht als Eingabefeld
        can_edit = self.has_change_permission(request, obj) if obj else self.has_add_permission(request, obj)
        return () if can_edit else ('borrowed',)


addons.config.register_model_inline(Share, ShareLoanInline)


@admin.register(EmailAuditLog)
class EmailAuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'sender', 'subject', 'recipient_groups', 'url')
    list_filter = ('sender', 'url')
    search_fields = ('sender', 'subject')
    readonly_fields = ('timestamp', 'sender', 'subject', 'recipient_groups', 'url')
    ordering = ('-timestamp',)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ApiToken)
class ApiTokenAdmin(admin.ModelAdmin):
    """Token nur lesen (Superuser); Rotation: Datensatz löschen und `migrate` ausführen."""
    list_display = ('__str__', 'token')
    readonly_fields = ('token', 'created')

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(ApiAccessLog)
class ApiAccessLogAdmin(admin.ModelAdmin):
    """Nur lesen (Superuser, enthält IP-Adressen); Einträge verfallen nach 90 Tagen von selbst."""
    list_display = ('timestamp', 'method', 'path', 'status', 'duration_ms', 'ip')
    list_filter = ('status',)
    search_fields = ('path', 'ip')
    readonly_fields = ('timestamp', 'method', 'path', 'status', 'duration_ms', 'ip')

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WatchedEmailAddress)
class WatchedEmailAddressAdmin(admin.ModelAdmin):
    """Adressen, deren Mailempfang protokolliert wird (siehe `WatchedEmailLog`)."""
    list_display = ('address', 'note', 'created')
    search_fields = ('address', 'note')
    readonly_fields = ('created',)


@admin.register(WatchedEmailLog)
class WatchedEmailLogAdmin(admin.ModelAdmin):
    """Nur lesen; Einträge verfallen nach 90 Tagen von selbst."""
    list_display = ('timestamp', 'address', 'role', 'sender', 'subject', 'status')
    list_filter = ('status', 'role', 'address')
    search_fields = ('address', 'subject', 'sender')
    readonly_fields = ('timestamp', 'address', 'role', 'sender', 'subject', 'status', 'error')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(JobRun)
class JobRunAdmin(admin.ModelAdmin):
    """Protokoll der wiederkehrenden Aufgaben mit Start von Hand; nur lesen, Einträge verfallen nach 90 Tagen."""
    change_list_template = 'gartenberg/admin/job_runs.html'
    list_display = ('started_at', 'job', 'day', 'finished_at', 'status', 'result')
    list_filter = ('job', 'status')
    fields = readonly_fields = ('job', 'day', 'started_at', 'finished_at', 'status', 'result', 'log')

    @admin.display(description='Tag', ordering='due_date')
    def day(self, run):
        if run.preview:
            return 'Vorschau'
        if run.due_date is None:
            return 'von Hand'
        job = jobs.get(run.job)
        return date_format(run.due_date) + (f', {run.due_hour} Uhr' if job and job.hourly else '')

    def get_urls(self):
        return [
            path('start', self.admin_site.admin_view(self.start_view), name='gartenberg_jobrun_start'), *super().get_urls()]

    def has_start_permission(self, request):
        return self.has_view_permission(request) and request.user.has_perm('gartenberg.run_jobs')

    def changelist_view(self, request, extra_context=None):
        startable = jobs.values() if self.has_start_permission(request) else []
        return super().changelist_view(request, {**(extra_context or {}), 'startable_jobs': startable})

    @method_decorator(require_POST)
    def start_view(self, request):
        """Startet eine Aufgabe oder ihre Vorschau im Hintergrund und führt zum neuen Lauf."""
        if not self.has_start_permission(request):
            raise PermissionDenied
        job, preview = jobs.get(request.POST.get('job')), 'preview' in request.POST
        if job is None or (preview and not job.has_preview):
            raise Http404
        run = start_in_background(job, request.user, preview=preview)
        if run is None:
            messages.warning(request, f'Nicht gestartet: Die Aufgabe «{job.label}» läuft bereits.')
            return redirect('admin:gartenberg_jobrun_changelist')
        return redirect('admin:gartenberg_jobrun_change', run.pk)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BrevoAccount)
class BrevoAccountAdmin(admin.ModelAdmin):
    """Einstellungen des Kontaktsyncs; vom Schlüssel ist nur zu sehen, ob er gesetzt ist."""
    list_display = ('account', 'active', 'delete_unlisted', 'key_status')
    fields = ('account', *BrevoAccount.LIST_FIELDS, 'delete_unlisted', 'active', 'key_status')
    readonly_fields = ('key_status',)

    @admin.display(description='API-Schlüssel')
    def key_status(self, account):
        if not account.account:
            return 'aus der Umgebungsvariable ' + ' bzw. '.join(
                BrevoAccount.key_name(name) for name, _ in BrevoAccount.ACCOUNT_CHOICES)
        return f'{BrevoAccount.key_name(account.account)} ist {"gesetzt" if account.api_key else "nicht gesetzt"}'


@admin.register(BrevoProtectedAddress)
class BrevoProtectedAddressAdmin(admin.ModelAdmin):
    list_display = ('address', 'note')
    search_fields = ('address', 'note')
