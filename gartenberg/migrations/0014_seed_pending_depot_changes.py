from django.db import migrations
from django.db.models import F


# Bei der Einführung ausstehende Depotänderungen übernehmen. Wann sie gemeldet wurden, ist nicht bekannt.
def seed_pending_depot_changes(apps, schema_editor):
    Subscription = apps.get_model('juntagrico', 'Subscription')
    DepotChange = apps.get_model('gartenberg', 'DepotChange')
    pending = Subscription.objects.filter(future_depot__isnull=False).exclude(future_depot=F('depot'))
    DepotChange.objects.bulk_create(
        DepotChange(subscription_id=pk, old_depot_id=old_id, old_depot_name=old_name,
                    new_depot_id=new_id, new_depot_name=new_name)
        for pk, old_id, old_name, new_id, new_name in pending.order_by('pk').values_list(
            'pk', 'depot_id', 'depot__name', 'future_depot_id', 'future_depot__name'))


class Migration(migrations.Migration):

    dependencies = [
        ('gartenberg', '0013_depotchange'),
    ]

    operations = [
        migrations.RunPython(seed_pending_depot_changes, migrations.RunPython.noop),
    ]
