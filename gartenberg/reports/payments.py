"""Meldungen über Anteilscheine und Rechnungen, die seit längerem unbezahlt sind."""
import datetime

from django.db.models import F, Q
from django.utils import timezone
from juntagrico.entity.share import Share
from juntagrico_billing.models.bill import Bill

from gartenberg.jobs.recipients import mail_to_permission

UNPAID_DAYS = 30


def _latest_date():
    return timezone.localdate() - datetime.timedelta(days=UNPAID_DAYS)


def unpaid_shares():
    """Ein fehlendes Erzeugungsdatum gilt als alt, sonst fiele der Anteilschein nie auf."""
    return (
        Share.objects.unpaid().usable().filter(Q(creation_date__lte=_latest_date()) | Q(creation_date__isnull=True))
        .select_related('member').order_by(F('creation_date').asc(nulls_first=True), 'pk')
    )


def unpaid_bills():
    return (
        Bill.objects.filter(paid=False, published=True, bill_date__lte=_latest_date())
        .select_related('member', 'business_year').prefetch_related('payments').order_by('bill_date', 'pk')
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


def report_unpaid_bills(log):
    """Mailt die unbezahlten Rechnungen, wöchentlich, bis sie als bezahlt gelten."""
    bills = list(unpaid_bills())
    if not bills:
        return 'Keine unbezahlten Rechnungen.'
    for bill in bills:
        log(f'Unbezahlt: Rechnung {bill.pk}')
    mailed = mail_to_permission(
        'receive_unpaid_bills', f'Unbezahlte Rechnungen ({len(bills)})', 'gartenberg/mails/unpaid_bills.txt',
        {'bills': bills, 'total_open': sum(bill.amount_open for bill in bills), 'days': UNPAID_DAYS}, log)
    return f'Unbezahlte Rechnungen: {len(bills)}. {mailed.text}'
