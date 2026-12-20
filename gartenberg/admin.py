from django.contrib import admin

from juntagrico.entity.subtypes import SubscriptionType
from juntagrico.util import addons

from .models import ApiAccessLog, ApiToken, EmailAuditLog, SubscriptionTypeProductSize, WatchedEmailAddress, WatchedEmailLog


class SubscriptionTypeProductSizeInline(admin.TabularInline):
    model = SubscriptionTypeProductSize
    extra = 0
    max_num = 1


# Wie juntagrico-billing: Inline am juntagrico-Admin des Abo-Typs anhängen, statt
# dessen ModelAdmin neu zu registrieren. Funktioniert, weil 'gartenberg' in
# INSTALLED_APPS vor 'juntagrico' steht und dieses Modul daher früher geladen wird.
addons.config.register_model_inline(SubscriptionType, SubscriptionTypeProductSizeInline)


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
