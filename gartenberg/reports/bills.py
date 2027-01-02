"""Meldung der offenen Punkte bei den Rechnungen, in der Reihenfolge des Ablaufs: erstellen, veröffentlichen, per Mail
ankündigen, bezahlen.

Gezählt wird mit den Funktionen von juntagrico-billing, damit die Mail nicht von dessen Seiten abweicht.
"""
from juntagrico_billing.models.bill import Bill, BusinessYear
from juntagrico_billing.util.billing import get_billable_items, get_unpublished_bills, group_billables_by_member

from gartenberg.jobs.recipients import mail_to_permission
from gartenberg.reports import UNPAID_DAYS, latest_unpaid_date


def pending_bills():
    """Je Geschäftsjahr mit anstehenden Rechnungen `(Geschäftsjahr, Mitglieder)`, wie auf «Anstehende Rechnungen»."""
    years = ((year, list(group_billables_by_member(get_billable_items(year))))
             for year in BusinessYear.objects.order_by('start_date'))
    return [(year, members) for year, members in years if members]


def unannounced_bills():
    """Enger als «E-Mails für Rechnungen senden»: Unveröffentlichte sind zuerst zu veröffentlichen."""
    return Bill.objects.published().filter(notification_sent=False)


def unpaid_bills():
    return (
        Bill.objects.published().filter(paid=False, bill_date__lte=latest_unpaid_date())
        .select_related('member', 'business_year').prefetch_related('payments').order_by('bill_date', 'pk')
    )


def report_bills(log):
    """Mailt alle offenen Punkte bei den Rechnungen, wöchentlich, bis sie erledigt sind."""
    pending = pending_bills()
    unpublished = list(get_unpublished_bills().order_by('pk'))
    unannounced = list(unannounced_bills().order_by('pk'))
    unpaid = list(unpaid_bills())
    pending_count = sum(len(members) for _, members in pending)
    counts = ((pending_count, 'anstehend'), (len(unpublished), 'unveröffentlicht'),
              (len(unannounced), 'nicht angekündigt'), (len(unpaid), 'unbezahlt'))
    summary = ', '.join(f'{count} {label}' for count, label in counts if count)
    if not summary:
        return 'Keine offenen Punkte bei den Rechnungen.'

    for year, members in pending:
        log(f'Anstehend: Geschäftsjahr {year}, Mitglied {_ids(members)}')
    if unpublished:
        log(f'Unveröffentlicht: Rechnung {_ids(unpublished)}')
    if unannounced:
        log(f'Nicht angekündigt: Rechnung {_ids(unannounced)}')
    for bill in unpaid:
        log(f'Unbezahlt: Rechnung {bill.pk}')
    mailed = mail_to_permission(
        'receive_unpaid_bills', f'Rechnungen: {summary}', 'gartenberg/mails/bills.txt',
        {'pending': pending, 'unpublished': unpublished, 'unannounced': unannounced, 'unpaid': unpaid,
         'total_open': sum(bill.amount_open for bill in unpaid), 'days': UNPAID_DAYS}, log)
    return f'Rechnungen: {summary}. {mailed.text}'


def _ids(objects):
    return ', '.join(str(obj.pk) for obj in objects)
