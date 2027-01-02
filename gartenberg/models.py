import datetime
import secrets

from dateutil.relativedelta import relativedelta
from django.apps import apps as global_apps
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.db.models.signals import post_migrate
from django.dispatch import receiver
from juntagrico.entity import LowercaseEmailField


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
    address = LowercaseEmailField(
        'E-Mail-Adresse', unique=True, error_messages={'unique': 'Diese Adresse wird bereits beobachtet.'})
    note = models.CharField('Notiz', max_length=500, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['address']
        verbose_name = 'Beobachtete E-Mail-Adresse'
        verbose_name_plural = 'Beobachtete E-Mail-Adressen'

    def __str__(self):
        return self.address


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

    Die Constraints sind zugleich die Sperre: höchstens ein automatischer Lauf je Aufgabe und Fälligkeit, und nie zwei
    Läufe derselben Aufgabe gleichzeitig. `due_date` ist der vorgesehene Tag, bei wöchentlichen Aufgaben der Montag, bei
    monatlichen der Erste; Läufe von Hand und Vorschauen haben keines. `due_hour` ist nur bei stündlichen Aufgaben von
    Bedeutung, sonst 0. Was länger als `STALE_AFTER` läuft, gilt beim nächsten Start als abgebrochen; Einträge älter als
    `RETENTION` löscht der Runner. `RETENTION` muss länger sein als die längste Periode, sonst ginge die Sperre verloren.

    Trägt auch die Berechtigungen der Meldungen aus `gartenberg.reports`, die kein eigenes Modell haben.
    """
    RETENTION = datetime.timedelta(days=90)
    STALE_AFTER = datetime.timedelta(hours=1)
    RUNNING, SUCCEEDED, FAILED = 'running', 'succeeded', 'failed'
    STATUS_CHOICES = [(RUNNING, 'läuft'), (SUCCEEDED, 'erfolgreich'), (FAILED, 'fehlgeschlagen')]

    job = models.CharField('Aufgabe', max_length=100)
    due_date = models.DateField('Tag', null=True)
    due_hour = models.PositiveSmallIntegerField('Stunde', default=0)
    started_at = models.DateTimeField('Beginn', db_index=True)
    finished_at = models.DateTimeField('Ende', null=True)
    status = models.CharField('Status', max_length=10, choices=STATUS_CHOICES, default=RUNNING)
    result = models.TextField('Ergebnis', blank=True)
    preview = models.BooleanField('Vorschau', default=False)
    # Bleibt bis zum erfolgreichen Versand gesetzt; der Runner holt sie beim nächsten Auslösen nach
    failure_mail_pending = models.BooleanField('Fehlermail ausstehend', default=False)
    log = models.TextField('Ablauf', blank=True)  # ohne Namen, E-Mail-Adressen und Telefonnummern

    class Meta:
        ordering = ['-started_at']
        default_permissions = ('view',)
        permissions = [
            ('run_jobs', 'Aufgaben starten'),
            ('receive_job_failures', 'Fehlermeldungen der Aufgaben erhalten'),
            ('receive_first_signups', 'Meldung von Ersteinschreibungen erhalten'),
            ('receive_unpinned_jobs', 'Meldung nicht gepinnter Einsätze erhalten'),
            ('receive_inconsistent_subscriptions', 'Meldung inkonsistenter Abos erhalten'),
            ('receive_unpaid_shares', 'Meldung unbezahlter Anteilscheine erhalten'),
            ('receive_unpaid_bills', 'Meldung unbezahlter Rechnungen erhalten'),
            ('receive_missing_business_year', 'Meldung eines fehlenden Geschäftsjahrs erhalten'),
            ('receive_distribution_staffing', 'Meldung zur Besetzung der Ernteverteilung erhalten'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['job', 'due_date', 'due_hour'], name='jobrun_once_per_due_date'),
            models.UniqueConstraint(fields=['job'], condition=models.Q(status='running'), name='jobrun_one_running'),
        ]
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


class EarlyAssignmentEntry(models.Model):
    """Bestätigung, dass ein verfrühter Arbeitseinsatz nachgetragen ist, geschrieben von `gartenberg.early_assignments`.

    Bewusst nicht in der Datenverwaltung registriert: Sonst verlangte sie beim Löschen eines Einsatzes auch dafür ein Recht.
    """
    assignment = models.OneToOneField(
        'juntagrico.Assignment', on_delete=models.CASCADE, related_name='early_entry', verbose_name='Arbeitseinsatz')
    confirmed_at = models.DateTimeField('Bestätigt')
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Bestätigt durch')
    confirmed_by_name = models.CharField('Name', max_length=150)  # bleibt, wenn das Konto gelöscht wird

    class Meta:
        default_permissions = ()
        permissions = [('receive_early_assignments', 'Meldung verfrühter Arbeitseinsätze erhalten')]
        verbose_name = 'Nachtrag eines verfrühten Arbeitseinsatzes'
        verbose_name_plural = 'Nachträge verfrühter Arbeitseinsätze'

    def __str__(self):
        return f'Einsatz {self.assignment_id}'


class FirstSignupNotice(models.Model):
    """Vermerk, dass die Ersteinschreibung eines Mitglieds gemeldet ist, geschrieben von `gartenberg.reports.assignments`.

    Bewusst nicht in der Datenverwaltung registriert: Sonst verlangte sie beim Löschen eines Mitglieds auch dafür ein Recht.
    """
    member = models.OneToOneField(
        'juntagrico.Member', on_delete=models.CASCADE, related_name='first_signup_notice', verbose_name='Mitglied')
    notified_at = models.DateTimeField('Gemeldet')

    class Meta:
        default_permissions = ()
        verbose_name = 'Gemeldete Ersteinschreibung'
        verbose_name_plural = 'Gemeldete Ersteinschreibungen'

    def __str__(self):
        return f'Mitglied {self.member_id}'


class Process(models.Model):
    """Begleiteter Ablauf zu einem Anlass wie einer Kündigung, geschrieben von `gartenberg.processes.engine`.

    Der Stand der Schritte ist nicht gespeichert, er ergibt sich aus der Definition der Prozessart, den Betriebsdaten und
    den erledigten Schritten. `Unique(type, key)` ist zugleich die Sperre gegen doppelte Starts; `key` bestimmt die
    Prozessart.

    Trägt auch die Berechtigungen. Bewusst nicht in der Datenverwaltung registriert, ebenso wenig Schritte und
    Mailvermerke: Superuser sähen sie dort ohne Zuweisung.
    """
    RETENTION = relativedelta(months=24)  # ab dem Ende, danach löscht ihn die tägliche Aufgabe

    RUNNING, COMPLETED, ABORTED = 'running', 'completed', 'aborted'
    STATUS_CHOICES = [(RUNNING, 'läuft'), (COMPLETED, 'abgeschlossen'), (ABORTED, 'abgebrochen')]

    type = models.CharField('Prozessart', max_length=50)
    key = models.CharField('Schlüssel', max_length=200)
    subject_id = models.PositiveBigIntegerField('Id des Gegenstands')
    member = models.ForeignKey(
        'juntagrico.Member', on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Mitglied')
    member_name = models.CharField('Name des Mitglieds', max_length=100)  # bleibt, wenn das Mitglied gelöscht wird
    data = models.JSONField('Angaben zum Anlass', default=dict, encoder=DjangoJSONEncoder)
    assignee = models.ForeignKey(
        'juntagrico.Member', on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Zuständig')
    status = models.CharField('Status', max_length=10, choices=STATUS_CHOICES, default=RUNNING)
    started_at = models.DateTimeField('Beginn')
    ended_at = models.DateTimeField('Ende', null=True)
    end_reason = models.TextField('Grund des Abbruchs', blank=True)
    # Was die tägliche Aufgabe noch zu melden hat
    start_reported_at = models.DateTimeField('Beginn gemeldet', null=True)
    abort_report_pending = models.BooleanField('Meldung des Abbruchs ausstehend', default=False)

    class Meta:
        ordering = ['started_at', 'id']
        default_permissions = ()
        permissions = [
            ('manage_processes', 'Prozesse bearbeiten'),
            ('receive_unassigned_processes', 'Meldung nicht zugewiesener Prozesse erhalten'),
        ]
        constraints = [models.UniqueConstraint(fields=['type', 'key'], name='process_once_per_key')]
        verbose_name = 'Prozess'
        verbose_name_plural = 'Prozesse'

    def __str__(self):
        return f'{self.type} {self.pk}'


class ProcessStep(models.Model):
    """Was zu einem Schritt festzuhalten ist: Erledigung, Angaben, Notiz oder eigene Frist. Vorher fehlt der Eintrag."""
    MANUAL, AUTO, MAIL = 'manual', 'auto', 'mail'
    SOURCE_CHOICES = [(MANUAL, 'von Hand'), (AUTO, 'automatisch erkannt'), (MAIL, 'durch Mail')]

    process = models.ForeignKey(Process, on_delete=models.CASCADE, related_name='steps', verbose_name='Prozess')
    key = models.CharField('Schritt', max_length=50)
    label = models.CharField('Bezeichnung', max_length=200)  # bleibt, wenn die Definition den Schritt nicht mehr kennt
    completed_at = models.DateTimeField('Erledigt', null=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Erledigt durch')
    completed_by_name = models.CharField('Name', max_length=150, blank=True)  # bleibt, wenn das Konto gelöscht wird
    source = models.CharField('Weg', max_length=10, choices=SOURCE_CHOICES, blank=True)
    outcome = models.CharField('Ausgang', max_length=50, blank=True)
    note = models.TextField('Notiz', blank=True)
    data = models.JSONField('Angaben', default=dict, encoder=DjangoJSONEncoder)
    custom_due = models.DateField('Eigene Frist', null=True)

    class Meta:
        ordering = ['completed_at', 'id']
        default_permissions = ()
        constraints = [models.UniqueConstraint(fields=['process', 'key'], name='processstep_once_per_process')]
        verbose_name = 'Prozessschritt'
        verbose_name_plural = 'Prozessschritte'

    def __str__(self):
        return f'{self.process_id}: {self.key}'


class ProcessMail(models.Model):
    """Vermerk einer Mail, die aus einem Schritt versendet wurde."""
    process = models.ForeignKey(Process, on_delete=models.CASCADE, related_name='mails', verbose_name='Prozess')
    step_key = models.CharField('Schritt', max_length=50)
    sent_at = models.DateTimeField('Versendet')
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+', verbose_name='Versendet durch')
    sent_by_name = models.CharField('Name', max_length=150)  # bleibt, wenn das Konto gelöscht wird
    subject = models.CharField('Betreff', max_length=500)
    attachments = models.JSONField('Namen der Beilagen', default=list)

    class Meta:
        ordering = ['sent_at', 'id']
        default_permissions = ()
        verbose_name = 'Mail eines Prozesses'
        verbose_name_plural = 'Mails der Prozesse'

    def __str__(self):
        return f'{self.process_id}: {self.step_key}'


class ProcessMailTemplate(models.Model):
    """Vorlage einer Mail, die eine Prozessart vorsieht; nach `migrate` automatisch leer angelegt."""
    key = models.CharField('Schlüssel', max_length=101, unique=True)  # `registry.mail_key`
    subject = models.CharField('Betreff', max_length=500, blank=True)
    body = models.TextField('Text', blank=True)

    class Meta:
        ordering = ['key']
        default_permissions = ('view', 'change', 'delete')
        verbose_name = 'Mailvorlage der Prozesse'
        verbose_name_plural = 'Mailvorlagen der Prozesse'

    def __str__(self):
        from gartenberg.processes.registry import process_mails
        definition, mail = process_mails().get(self.key, (None, None))
        return f'{definition.label}: {mail.label}' if mail else self.key


class ProcessMailAttachmentManager(models.Manager):
    """Lädt den Inhalt erst, wenn er gebraucht wird, damit ihn keine Liste und kein Formular mitlädt."""
    def get_queryset(self):
        return super().get_queryset().defer('content')


class ProcessMailAttachment(models.Model):
    """Datei, die mit jeder Mail einer Vorlage mitgeht. In der Datenbank, damit sie im Dump mitgesichert ist."""
    template = models.ForeignKey(
        ProcessMailTemplate, on_delete=models.CASCADE, related_name='attachments', verbose_name='Vorlage')
    name = models.CharField('Dateiname', max_length=255)
    content_type = models.CharField('Inhaltstyp', max_length=50)
    size = models.PositiveIntegerField('Grösse in Bytes')
    content = models.BinaryField('Inhalt')

    objects = ProcessMailAttachmentManager()

    class Meta:
        ordering = ['id']
        default_permissions = ()  # es gelten die der Vorlage
        verbose_name = 'Beilage'
        verbose_name_plural = 'Beilagen'

    def __str__(self):
        return self.name


class BrevoAccount(models.Model):
    """Einstellungen eines Brevo-Kontos für den Kontaktsync (`gartenberg.brevo`); der Schlüssel kommt aus der Umgebung.

    Trägt auch die Berechtigung für die Seite «Kontaktsync» und die Mails.
    """
    GARTENBERG, IRENE = 'gartenberg', 'irene'
    ACCOUNT_CHOICES = [(GARTENBERG, 'GartenBerg'), (IRENE, 'Irene')]
    LIST_FIELDS = ('main_list', 'co_list', 'no_subscription_list', 'interested_list', 'interested_manual_list')

    account = models.CharField('Konto', max_length=20, choices=ACCOUNT_CHOICES, unique=True)
    main_list = models.PositiveIntegerField(
        'Liste Hauptbezüger', validators=[MinValueValidator(1)], help_text='Nummer der Liste bei Brevo.')
    co_list = models.PositiveIntegerField('Liste Nebenbezüger', validators=[MinValueValidator(1)])
    no_subscription_list = models.PositiveIntegerField('Liste Genossenschafter ohne Abo', validators=[MinValueValidator(1)])
    interested_list = models.PositiveIntegerField(
        'Liste Interessierte', null=True, blank=True, validators=[MinValueValidator(1)],
        help_text='Für Personen mit ausgelaufenem Abo. Leer: Sie kommen in diesem Konto auf keine Liste.')
    interested_manual_list = models.PositiveIntegerField(
        'Liste Interessierte (manuell)', null=True, blank=True, validators=[MinValueValidator(1)],
        help_text='Wird nie verändert. Wer nur dort steht, wird bei einer Blockierung nicht gemeldet.')
    delete_unlisted = models.BooleanField(
        'Alle Kontakte ohne Liste löschen', default=False,
        help_text='Löscht auch Kontakte, die schon vorher auf keiner Liste standen, ausser geschützte Adressen.')
    active = models.BooleanField(
        'Aktiv', default=False,
        help_text='Erst einschalten, wenn die Vorschau bei den Aufgabenläufen keine unerwartete Änderung zeigt.')

    class Meta:
        ordering = ['account']
        permissions = [('view_contact_sync', 'Kontaktsync ansehen und Meldungen erhalten')]
        verbose_name = 'Brevo-Konto'
        verbose_name_plural = 'Brevo-Konten'

    def __str__(self):
        return self.get_account_display()

    def clean(self):
        seen, errors = set(), {}
        for field in self.LIST_FIELDS:
            number = getattr(self, field)
            if number is not None and number in seen:
                errors[field] = 'Diese Nummer ist in diesem Konto bereits für eine andere Liste hinterlegt.'
            seen.add(number)
        if errors:
            raise ValidationError(errors)

    @staticmethod
    def key_name(account):
        return f'BREVO_API_KEY_{account.upper()}'

    @property
    def api_key(self):
        return settings.BREVO_API_KEYS[self.account]


class BrevoProtectedAddress(models.Model):
    """E-Mail-Adresse, deren Kontakt der Kontaktsync in keinem Konto löscht, etwa Testempfänger einer Kampagne."""
    address = LowercaseEmailField(
        'E-Mail-Adresse', unique=True, error_messages={'unique': 'Diese Adresse ist bereits geschützt.'})
    note = models.CharField('Notiz', max_length=500, blank=True)

    class Meta:
        ordering = ['address']
        verbose_name = 'Geschützte Adresse (Brevo)'
        verbose_name_plural = 'Geschützte Adressen (Brevo)'

    def __str__(self):
        return self.address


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


@receiver(post_migrate, dispatch_uid='gartenberg_create_process_mail_templates')
def create_process_mail_templates(sender, apps=global_apps, using='default', **kwargs):
    """Legt zu jeder Mail der Prozessarten eine leere Vorlage an; vorhandene bleiben unverändert."""
    from gartenberg.processes.registry import process_mails
    if sender.name != 'gartenberg':
        return
    try:
        templates = apps.get_model('gartenberg', 'ProcessMailTemplate').objects.using(using)
    except LookupError:  # Migration auf einen früheren Stand
        return
    existing = set(templates.values_list('key', flat=True))
    templates.bulk_create(templates.model(key=key) for key in process_mails() if key not in existing)
