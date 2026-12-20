import logging

from juntagrico.backends.email import EmailBackend, extract_email

log = logging.getLogger(__name__)


class WatchedEmailBackend(EmailBackend):
    """juntagrico-Backend, das Mails an beobachtete Adressen (`WatchedEmailAddress`) protokolliert.

    Protokolliert wird nach dem Filtern von juntagrico (Debug-Whitelist), also nur, was wirklich
    versendet wird. Ein Fehler beim Protokollieren verhindert den Versand nie.
    """

    def send_messages(self, email_messages):
        messages = self.clean_messages(email_messages)
        hits = self._watched_hits(messages)
        try:
            sent = self.send_cleaned_messages(messages)
        except Exception as exc:
            self._record(hits, 'error', str(exc))
            raise
        if sent:
            self._record(hits, 'sent')
        else:
            # z. B. fail_silently=True: Django meldet 0 statt eine Ausnahme auszulösen
            self._record(hits, 'error', 'Mailserver hat keine Nachricht versendet (Rückgabewert 0)')
        return sent

    @staticmethod
    def _watched_hits(messages):
        """Liste von (Adresse, Rolle, Absender, Betreff); leer, wenn nichts beobachtet wird."""
        if not messages:
            return []
        try:
            from gartenberg.models import WatchedEmailAddress
            watched = set(WatchedEmailAddress.objects.values_list('address', flat=True))
            if not watched:
                return []
            hits = []
            for message in messages:
                for role, recipients in (('to', message.to), ('cc', message.cc), ('bcc', message.bcc)):
                    for recipient in recipients:
                        address = extract_email(recipient).lower()
                        if address in watched:
                            hits.append((address, role, message.from_email, message.subject))
            return hits
        except Exception:
            log.exception('Beobachtete Adressen konnten nicht ermittelt werden')
            return []

    @staticmethod
    def _record(hits, status, error=''):
        if not hits:
            return
        try:
            from gartenberg.models import WatchedEmailLog
            for address, role, sender, subject in hits:
                WatchedEmailLog.record(address, role, sender, subject, status, error)
        except Exception:
            log.exception('Mail an beobachtete Adresse konnte nicht protokolliert werden')
