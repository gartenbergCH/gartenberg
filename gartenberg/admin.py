from django.contrib import admin
from django.utils.formats import date_format

from juntagrico.entity.share import Share
from juntagrico.entity.subtypes import SubscriptionType
from juntagrico.util import addons

from .models import (
    ApiAccessLog, ApiToken, EmailAuditLog, JobRun, ShareLoan, SubscriptionTypeProductSize, WatchedEmailAddress,
    WatchedEmailLog,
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
    """Protokoll der wiederkehrenden Aufgaben, nur lesen; Einträge verfallen nach 90 Tagen von selbst."""
    list_display = ('started_at', 'job', 'day', 'finished_at', 'status', 'result')
    list_filter = ('job', 'status')
    fields = readonly_fields = ('job', 'day', 'started_at', 'finished_at', 'status', 'result')

    @admin.display(description='Tag', ordering='due_date')
    def day(self, run):
        return date_format(run.due_date) if run.due_date else 'von Hand'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
