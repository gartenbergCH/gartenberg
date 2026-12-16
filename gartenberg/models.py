import datetime
import secrets

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models
from django.utils import timezone
from django.db.models.signals import post_migrate
from django.dispatch import receiver


class EmailAuditLog(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    sender = models.CharField(max_length=254)
    subject = models.CharField(max_length=500)
    recipient_groups = models.CharField(max_length=500)
    url = models.CharField(max_length=200)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f'{self.timestamp:%Y-%m-%d %H:%M} | {self.sender} | {self.subject}'


class SubscriptionTypeProductSize(models.Model):
    """Produktgrösse, die ein Abo-Typ auf den Depotlisten bezieht.

    juntagrico zählt einen Bestandteil in jeder Produktgrösse seines Abo-Pakets. Die Pakete
    "Mehl" und "Glarner Alpkäse" enthalten alle Grössen, die bestellte Grösse steckt nur im
    Abo-Typ. Pro Grösse ein eigenes Paket anzulegen, würde im Bestellformular die
    Paket-Überschriften ausblenden; darum wird die Grösse hier je Typ zugeordnet.
    """
    subscription_type = models.OneToOneField(
        'juntagrico.SubscriptionType', on_delete=models.CASCADE, related_name='depot_list_product_size',
        verbose_name='Abo-Typ',
    )
    product_size = models.ForeignKey(
        'juntagrico.ProductSize', on_delete=models.CASCADE, related_name='+', verbose_name='Produktgrösse',
    )

    class Meta:
        verbose_name = 'Produktgrösse auf Depotliste'
        verbose_name_plural = 'Produktgrösse auf Depotliste'

    def __str__(self):
        return f'{self.subscription_type} → {self.product_size}'

    def clean(self):
        try:
            bundle = self.subscription_type.bundle
        except ObjectDoesNotExist:
            return  # Abo-Typ bzw. Paket noch nicht gesetzt; das meldet dessen eigenes Formular
        if not bundle.product_sizes.filter(pk=self.product_size_id).exists():
            raise ValidationError(
                {'product_size': f'Die Produktgrösse ist nicht im Abo-Paket "{bundle.long_name}" enthalten.'}
            )


class ApiToken(models.Model):
    """Festes Bearer-Token für die API (genau ein Datensatz, wird nach `migrate` automatisch angelegt)."""
    token = models.CharField(max_length=100, unique=True)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'API-Token (erstellt {self.created:%Y-%m-%d})'


class ApiAccessLog(models.Model):
    """Protokoll der API-Aufrufe (ohne Token). Einträge älter als `RETENTION` werden beim Schreiben gelöscht."""
    RETENTION = datetime.timedelta(days=90)

    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    method = models.CharField(max_length=10)
    path = models.CharField(max_length=200)
    status = models.PositiveSmallIntegerField()
    ip = models.GenericIPAddressField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(
        'Dauer (ms)', null=True, blank=True,
        help_text='Verarbeitungsdauer der API-View in Millisekunden (ohne Middleware und Netzwerk).')

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'API-Zugriff'
        verbose_name_plural = 'API-Zugriffe'

    def __str__(self):
        return f'{self.timestamp:%Y-%m-%d %H:%M} | {self.method} {self.path} | {self.status}'

    @classmethod
    def record(cls, method, path, status, ip, duration_ms=None):
        cls.objects.filter(timestamp__lt=timezone.now() - cls.RETENTION).delete()
        return cls.objects.create(method=method[:10], path=path[:200], status=status, ip=ip or None,
                                  duration_ms=duration_ms)


@receiver(post_migrate, dispatch_uid='gartenberg_create_api_token')
def create_api_token(sender, **kwargs):
    """Legt das Token an, falls noch keines existiert; ein vorhandenes bleibt unverändert."""
    if sender.name != 'gartenberg':
        return
    using = kwargs.get('using', 'default')
    if not ApiToken.objects.using(using).exists():
        ApiToken.objects.using(using).create(token=secrets.token_urlsafe(32))
