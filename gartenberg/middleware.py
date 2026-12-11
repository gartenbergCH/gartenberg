import re

# Mail-Versand-Endpunkte ab juntagrico 2.0 (POST). Die Zähl-Endpunkte
# (.../recipients/count) und die Ergebnisseite (/email/sent) sind bewusst
# nicht enthalten. In 1.7 waren dies /my/mails/send[/depot|/area|/job].
EMAIL_SEND_PATH_RE = re.compile(r'^/email/(write|to/\d+|depot/\d+|area/\d+|job/\d+)/$')


# (Bedingung auf dem POST, Bezeichnung der Empfängergruppe), in Anzeigereihenfolge
_RECIPIENT_GROUPS = (
    (lambda post: 'all_subscriptions' in post.getlist('to_list'), 'Abo-BezieherInnen'),
    (lambda post: post.getlist('to_categories'), 'Abo-BezieherInnen nach Abokategorie'),
    (lambda post: 'all_shares' in post.getlist('to_list'), 'Anteilsschein-BesitzerInnen'),
    (lambda post: post.getlist('to_members'), 'Einzelne Mitglieder'),
    (lambda post: post.getlist('to_areas'), 'Tätigkeitsbereiche'),
    (lambda post: post.getlist('to_jobs'), 'Einsätze'),
    (lambda post: post.getlist('to_depots'), 'Depots'),
    (lambda post: post.get('copy') == 'on', 'Kopie an Absender'),
)


def _recipient_groups(post):
    return [label for matches, label in _RECIPIENT_GROUPS if matches(post)]


class EmailAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Nur echte Sende-Versuche auditieren: die Form trägt den Submit-Button
        # 'submit'. Ein POST mit 'members' ohne 'submit' ist nur ein Vorbefüllen des
        # Formulars (juntagrico.views.email.write behandelt es wie ein GET).
        if (request.method == 'POST'
                and EMAIL_SEND_PATH_RE.match(request.path)
                and 'submit' in request.POST):
            groups = _recipient_groups(request.POST)
            sender = request.POST.get('from_email', '–')
            subject = request.POST.get('subject', '–')
            try:
                from gartenberg.models import EmailAuditLog
                EmailAuditLog.objects.create(
                    sender=sender,
                    subject=subject,
                    recipient_groups=', '.join(groups) or '–',
                    url=request.path,
                )
            except Exception:
                pass
        return self.get_response(request)
