from django.contrib.auth.management import create_permissions
from django.db import migrations

# UC-001 Nachbedingung, UC-011 GR-008: Die Koordination wird über beantragte und gekündigte
# Mitgliedschaften informiert. juntagrico 2.1 verschickt dafür eigene Mails an Inhaber/innen von
# notified_on_membership_creation bzw. _cancellation; diese neuen Berechtigungen hängen an keiner
# Gruppe. Sie gehen an jede Gruppe, die schon über neue Abos informiert wird.
MEMBERSHIP_PERMISSIONS = ['notified_on_membership_creation', 'notified_on_membership_cancellation']
REFERENCE_PERMISSION = 'notified_on_subscription_creation'


def grant_membership_notifications(apps, schema_editor):
    # Django legt Berechtigungen erst nach allen Migrationen (post_migrate) an; beim Upgrade
    # fehlen die neuen deshalb hier noch.
    juntagrico_config = apps.get_app_config('juntagrico')
    juntagrico_config.models_module = True
    create_permissions(juntagrico_config, apps=apps, verbosity=0)
    juntagrico_config.models_module = None

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    permissions = Permission.objects.filter(
        content_type__app_label='juntagrico', codename__in=MEMBERSHIP_PERMISSIONS,
    )
    groups = Group.objects.filter(
        permissions__content_type__app_label='juntagrico', permissions__codename=REFERENCE_PERMISSION,
    ).distinct()
    for group in groups:
        group.permissions.add(*permissions)


class Migration(migrations.Migration):

    dependencies = [
        ('gartenberg', '0005_trial_types_without_membership'),
        ('juntagrico', '0064_alter_specialroles_options'),
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [
        migrations.RunPython(grant_membership_notifications, migrations.RunPython.noop),
    ]
