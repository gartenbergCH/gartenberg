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


class WatchedEmailAddress(models.Model):
    """E-Mail-Adresse "unter Beobachtung": Mails an sie werden im `WatchedEmailLog` protokolliert."""
    address = models.EmailField('E-Mail-Adresse', unique=True)
    note = models.CharField('Notiz', max_length=500, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['address']
        verbose_name = 'Beobachtete E-Mail-Adresse'
        verbose_name_plural = 'Beobachtete E-Mail-Adressen'

    def __str__(self):
        return self.address

    def clean(self):
        self.address = (self.address or '').strip().lower()
        if self.address and WatchedEmailAddress.objects.filter(
                address=self.address).exclude(pk=self.pk).exists():
            raise ValidationError({'address': 'Diese Adresse wird bereits beobachtet.'})

    def save(self, *args, **kwargs):
        self.address = (self.address or '').strip().lower()
        super().save(*args, **kwargs)


class WatchedEmailLog(models.Model):
    """Mail an eine beobachtete Adresse (nur Metadaten). Einträge älter als `RETENTION` werden beim Schreiben gelöscht."""
    RETENTION = datetime.timedelta(days=90)
    ROLE_CHOICES = [('to', 'To'), ('cc', 'Cc'), ('bcc', 'Bcc')]
    STATUS_CHOICES = [('sent', 'gesendet'), ('error', 'Fehler')]

    timestamp = models.DateTimeField('Zeitpunkt', auto_now_add=True, db_index=True)
    address = models.CharField('Beobachtete Adresse', max_length=254, db_index=True)
    role = models.CharField('Rolle', max_length=3, choices=ROLE_CHOICES)
    sender = models.CharField('Absender', max_length=254)
    subject = models.CharField('Betreff', max_length=500)
    status = models.CharField('Status', max_length=5, choices=STATUS_CHOICES)
    error = models.TextField('Fehlermeldung', blank=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Mail an beobachtete Adresse'
        verbose_name_plural = 'Mails an beobachtete Adressen'

    def __str__(self):
        return f'{self.timestamp:%Y-%m-%d %H:%M} | {self.address} | {self.subject}'

    @classmethod
    def record(cls, address, role, sender, subject, status, error=''):
        cls.objects.filter(timestamp__lt=timezone.now() - cls.RETENTION).delete()
        return cls.objects.create(address=address, role=role, sender=sender[:254], subject=subject[:500],
                                  status=status, error=error)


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


class ShareLoan(models.Model):
    """Angabe, ob ein Anteilschein nur ausgeliehen ist.

    `Share` gehört juntagrico und lässt sich nicht um ein Feld erweitern, darum ein eigenes Modell. juntagrico
    erzeugt Anteilscheine ohne diesen Datensatz: Fehlt er, ist der Anteilschein nicht ausgeliehen.
    """
    share = models.OneToOneField(
        'juntagrico.Share', on_delete=models.CASCADE, related_name='share_loan', verbose_name='Anteilschein',
    )
    borrowed = models.BooleanField(
        'Ausgeliehen', default=False,
        help_text='Das Mitglied hat den Anteilschein nur geliehen. Reine Information, z.B. für die Rückzahlung.')

    class Meta:
        verbose_name = 'Ausleihe'
        verbose_name_plural = 'Ausleihe'

    def __str__(self):
        return 'ausgeliehen' if self.borrowed else 'nicht ausgeliehen'


class DepotChange(models.Model):
    """Depotänderung eines Abos, geschrieben von `gartenberg.depot_changes`.

    juntagrico kennt nur das aktuelle und das zukünftige Depot; nach dem Anwenden sind das alte Depot und der
    Zeitpunkt verloren. Der Status wird aus den Zeitpunkten abgeleitet, damit er ihnen nie widersprechen kann.
    Die Namen sind Kopien für den Fall, dass ein Depot gelöscht wird.
    """
    PENDING, APPLIED, WITHDRAWN = 'pending', 'applied', 'withdrawn'
    STATUS_FILTERS = {
        PENDING: models.Q(applied_at__isnull=True, withdrawn_at__isnull=True),
        APPLIED: models.Q(applied_at__isnull=False),
        WITHDRAWN: models.Q(withdrawn_at__isnull=False),
    }

    subscription = models.ForeignKey(
        'juntagrico.Subscription', on_delete=models.CASCADE, related_name='depot_changes', verbose_name='Abo')
    old_depot = models.ForeignKey(
        'juntagrico.Depot', on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Altes Depot')
    old_depot_name = models.CharField('Name des alten Depots', max_length=100)
    new_depot = models.ForeignKey(
        'juntagrico.Depot', on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Neues Depot')
    new_depot_name = models.CharField('Name des neuen Depots', max_length=100)
    requested_at = models.DateTimeField(
        'Gemeldet', null=True, help_text='Leer bei sofort wirksamer Änderung oder unbekanntem Zeitpunkt.')
    applied_at = models.DateTimeField('Angewendet', null=True)
    withdrawn_at = models.DateTimeField('Zurückgezogen', null=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Depotänderung'
        verbose_name_plural = 'Depotänderungen'

    def __str__(self):
        return f'{self.old_depot_name} → {self.new_depot_name} ({self.status})'

    @property
    def status(self):
        if self.applied_at:
            return self.APPLIED
        return self.WITHDRAWN if self.withdrawn_at else self.PENDING


class KeyFigures(models.Model):
    """Träger der Berechtigung für die Kennzahlen, ohne Datensätze (wie `JuntagricoPGRoles` in juntagrico-pg).

    Bewusst nicht `managed = False`: Ohne Tabelle bricht `dumpdata` ab.
    """
    class Meta:
        default_permissions = ()
        permissions = [('view_key_figures', 'Kennzahlen ansehen')]
        verbose_name = 'Kennzahlen'
        verbose_name_plural = 'Kennzahlen'


class JobRun(models.Model):
    """Lauf einer wiederkehrenden Aufgabe, geschrieben von `gartenberg.jobs.runner`.

    Der Constraint ist zugleich die Sperre: höchstens ein automatischer Lauf je Aufgabe und Tag. Läufe von Hand haben
    kein `due_date` und sind davon nicht betroffen. Einträge älter als `RETENTION` löscht der Runner.
    """
    RETENTION = datetime.timedelta(days=90)
    RUNNING, SUCCEEDED, FAILED = 'running', 'succeeded', 'failed'
    STATUS_CHOICES = [(RUNNING, 'läuft'), (SUCCEEDED, 'erfolgreich'), (FAILED, 'fehlgeschlagen')]

    job = models.CharField('Aufgabe', max_length=100)
    due_date = models.DateField('Tag', null=True)
    started_at = models.DateTimeField('Beginn', db_index=True)
    finished_at = models.DateTimeField('Ende', null=True)
    status = models.CharField('Status', max_length=10, choices=STATUS_CHOICES, default=RUNNING)
    result = models.TextField('Ergebnis', blank=True)

    class Meta:
        ordering = ['-started_at']
        default_permissions = ('view',)
        constraints = [models.UniqueConstraint(fields=['job', 'due_date'], name='jobrun_once_per_day')]
        verbose_name = 'Aufgabenlauf'
        verbose_name_plural = 'Aufgabenläufe'

    def __str__(self):
        return f'{self.job} | {timezone.localtime(self.started_at):%Y-%m-%d %H:%M} | {self.get_status_display()}'


class TellidepotChatEntry(models.Model):
    """Was im WhatsApp-Chat des Tellidepots über eine Person bekannt ist, geschrieben von `gartenberg.tellidepot`.

    Gespeichert wird nur, was nicht in den Betriebsdaten steht; der Status wird daraus und aus dem aktuellen Depot
    abgeleitet. Ein gelöschtes Mitglied steht noch im Chat, deshalb `SET_NULL` und die Kopien von Name und E-Mail-Adresse.
    """
    member = models.OneToOneField(
        'juntagrico.Member', on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Mitglied')
    name = models.CharField('Name', max_length=100)
    email = models.EmailField('E-Mail-Adresse')
    chat_number = models.CharField('Nummer im Chat', max_length=50, blank=True)
    no_whatsapp = models.BooleanField('Kein WhatsApp', default=False)
    confirmed_at = models.DateTimeField('Bestätigt')

    class Meta:
        default_permissions = ()
        permissions = [('manage_tellidepot', 'Tellidepot verwalten')]
        constraints = [models.CheckConstraint(
            condition=models.Q(no_whatsapp=True, chat_number='') | models.Q(no_whatsapp=False) & ~models.Q(chat_number=''),
            name='tellidepot_number_or_no_whatsapp')]
        verbose_name = 'Tellidepot-Chat-Eintrag'
        verbose_name_plural = 'Tellidepot-Chat-Einträge'

    def __str__(self):
        return self.name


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
