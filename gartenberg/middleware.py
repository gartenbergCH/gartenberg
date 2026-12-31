import logging

from django.db import transaction
from django.urls import reverse

logger = logging.getLogger(__name__)

# Seiten von juntagrico mit dem Mail-Formular (juntagrico.views.email.email_view)
EMAIL_VIEW_NAMES = {'email-write', 'email-to-member', 'email-to-depot', 'email-to-area', 'email-to-job'}

# (Feld im Formular, Wert oder None für «ausgefüllt», Bezeichnung der Empfängergruppe), in Anzeigereihenfolge
_RECIPIENT_GROUPS = (
    ('to_list', 'all', 'Alle'),
    ('to_list', 'all_memberships', 'Alle mit Mitgliedschaft'),
    ('to_list', 'all_subscriptions', 'Abo-BezieherInnen'),
    ('to_categories', None, 'Abo-BezieherInnen nach Abokategorie'),
    ('to_list', 'all_shares', 'Anteilsschein-BesitzerInnen'),
    ('to_members', None, 'Einzelne Mitglieder'),
    ('to_areas', None, 'Tätigkeitsbereiche'),
    ('to_area', None, 'Tätigkeitsbereich'),
    ('to_jobs', None, 'Einsätze'),
    ('to_job', None, 'Einsatz'),
    ('to_depots', None, 'Depots'),
    ('to_depot', None, 'Depot'),
    ('copy', None, 'Kopie an Absender'),
)


def _recipient_groups(post):
    return [label for field, value, label in _RECIPIENT_GROUPS
            if (value in post.getlist(field) if value else any(post.getlist(field)))]


class EmailAuditMiddleware:
    """Protokolliert jeden Versand über das Mail-Formular (`EmailAuditLog`).

    juntagrico meldet den Versand nicht per Signal. Nach einem erfolgreichen Versand, und nur dann, leitet das Formular
    auf die Seite `email-sent` weiter; ungültige Eingaben, Vorbefüllen und Versandfehler zeigen wieder das Formular.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if self._is_sent(request, response):
            try:
                with transaction.atomic():
                    self._record(request)
            except Exception:
                # Das Mail ist bereits verschickt; ein Fehler hier würde zum nochmaligen Senden verleiten
                logger.exception('Mailversand über %s konnte nicht protokolliert werden', request.path)
        return response

    @staticmethod
    def _is_sent(request, response):
        match = request.resolver_match
        return (request.method == 'POST' and match is not None and match.url_name in EMAIL_VIEW_NAMES
                and response.status_code == 302 and response.url == reverse('email-sent'))

    @staticmethod
    def _record(request):
        from gartenberg.models import EmailAuditLog

        # Das Formular übermittelt nur eine Kennung wie «private» oder «general»
        identifier = request.POST['from_email']
        EmailAuditLog.objects.create(
            sender=dict(request.user.member.all_emails()).get(identifier, identifier),
            subject=request.POST['subject'][:EmailAuditLog._meta.get_field('subject').max_length],
            recipient_groups=', '.join(_recipient_groups(request.POST)) or '–',
            url=request.path,
        )
