"""Meldung der Anteilscheine, die seit längerem unbezahlt sind."""
from django.db.models import F, Q
from juntagrico.entity.share import Share

from gartenberg.jobs.recipients import mail_to_permission
from gartenberg.reports import UNPAID_DAYS, latest_unpaid_date


def unpaid_shares():
    """Ein fehlendes Erzeugungsdatum gilt als alt, sonst fiele der Anteilschein nie auf."""
    return (
        Share.objects.unpaid().usable().filter(Q(creation_date__lte=latest_unpaid_date()) | Q(creation_date__isnull=True))
        .select_related('member').order_by(F('creation_date').asc(nulls_first=True), 'pk')
    )


def report_unpaid_shares(log):
    """Mailt die unbezahlten Anteilscheine, wöchentlich, bis sie bezahlt oder gekündigt sind."""
    shares = list(unpaid_shares())
    if not shares:
        return 'Keine unbezahlten Anteilscheine.'
    for share in shares:
        log(f'Unbezahlt: Anteilschein {share.pk}')
    mailed = mail_to_permission(
        'receive_unpaid_shares', f'Unbezahlte Anteilscheine ({len(shares)})', 'gartenberg/mails/unpaid_shares.txt',
        {'shares': shares, 'days': UNPAID_DAYS}, log)
    return f'Unbezahlte Anteilscheine: {len(shares)}. {mailed.text}'
