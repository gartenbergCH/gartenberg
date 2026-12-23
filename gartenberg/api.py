"""Kleine schreibgeschützte JSON-API (Bearer-Token) mit öffentlicher OpenAPI-Spezifikation."""
import datetime
import functools
import ipaddress
import logging
import secrets
import time
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from juntagrico.entity.jobs import Assignment
from juntagrico.entity.member import Member, Share
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico_billing.models.bill import Bill
from ninja import Field, NinjaAPI, Query, Schema
from ninja.errors import HttpError
from ninja.pagination import LimitOffsetPagination, paginate
from ninja.security import HttpBearer

from .auth import client_ip
from .models import ApiAccessLog, ApiToken, DepotChange

logger = logging.getLogger(__name__)


class BearerAuth(HttpBearer):
    def authenticate(self, request, token):
        stored = ApiToken.objects.values_list('token', flat=True).first()
        if stored and secrets.compare_digest(stored.encode(), token.encode()):
            return token
        return None


class MemberOut(Schema):
    id: int
    first_name: str
    last_name: str
    email: str


class MemberDetailOut(MemberOut):
    addr_street: str
    addr_zipcode: str
    addr_location: str
    notes: str = ''


class MemberLoginOut(MemberOut):
    login_active: bool = Field(
        description='true = Login nicht gesperrt; false = das Benutzerkonto ist deaktiviert oder das '
                    'Deaktivierungsdatum des Mitglieds ist erreicht (beides sperrt das Login in juntagrico). Nie null. '
                    'Sagt nichts über eine unbestätigte E-Mail-Adresse oder ein fehlendes Passwort.')

    @staticmethod
    def resolve_login_active(obj):
        # juntagrico sperrt das Login über beide Wege unabhängig voneinander (juntagrico.util.auth)
        return obj.user.is_active and not obj.inactive


class MemberBankOut(MemberLoginOut):
    addr_street: str = Field(description='Strasse und Hausnummer des Mitglieds, unverändert wie in juntagrico '
                                         'erfasst; "", wenn nicht erfasst.')
    addr_zipcode: str = Field(description='PLZ des Mitglieds, unverändert wie in juntagrico erfasst; "", wenn '
                                          'nicht erfasst.')
    addr_location: str = Field(description='Ort des Mitglieds, unverändert wie in juntagrico erfasst; "", wenn '
                                           'nicht erfasst.')
    iban: str = Field(description='IBAN des Mitglieds, genau so wie in juntagrico erfasst (unverändert, ohne '
                                  'Formatierung oder Prüfung); "", wenn keine erfasst ist. Nur an Anteilscheinen.')


class DepotOut(Schema):
    id: int
    name: str


def _money(value):
    """Dezimalzahl als String mit zwei Nachkommastellen, kaufmännisch gerundet."""
    return str(Decimal(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


class ShareOut(Schema):
    id: int
    value: str = Field(description='Wert des Anteilscheins in CHF als Dezimalzahl in einem String mit zwei '
                                   'Nachkommastellen, z.B. "250.00"')
    paid_date: datetime.date | None = None
    cancelled_date: datetime.date | None = None
    termination_date: datetime.date | None = None
    payback_date: datetime.date | None = None
    notes: str = ''
    borrowed: bool = Field(
        description='true = der Anteilschein ist als ausgeliehen erfasst (das Mitglied hat ihn nur geliehen, z.B. '
                    'relevant für die Rückzahlung); sonst false, auch wenn nie etwas erfasst wurde. Nie null.')
    member: MemberBankOut

    @staticmethod
    def resolve_value(obj):
        return _money(obj.value)

    @staticmethod
    def resolve_borrowed(obj):
        loan = getattr(obj, 'share_loan', None)  # ohne Datensatz nicht ausgeliehen
        return loan is not None and loan.borrowed


class PartTypeOut(Schema):
    id: int = Field(description='Id des Bestandteil-Typs')
    name: str = Field(description='Name des Bestandteil-Typs')
    category: str = Field(description='Name der Abo-Kategorie, leer ohne Kategorie')
    bundle_name: str = Field(description='Name des Abo-Pakets, leer ohne Paket')
    required_assignments: float = Field(
        description='Soll-Einsätze pro Jahr für diesen Bestandteil-Typ. Nicht anteilig nach Dauer des Bestandteils '
                    'und ohne Zuschläge und Absenzen; kein berechnetes Soll.')
    trial_days: int = Field(
        description='Probedauer in Tagen; 0 = kein Probe-Typ, `> 0` bezeichnet genau die Probe-Typen. '
                    'Bei einem Probe-Typ bezieht sich das Soll auf die Probedauer statt auf ein Jahr.')

    @staticmethod
    def resolve_category(obj):
        category = obj.bundle.category
        return category.name if category else ''

    @staticmethod
    def resolve_bundle_name(obj):
        return obj.bundle.long_name


class PartOut(Schema):
    id: int = Field(description='Id des Bestandteils; unterscheidet mehrere Bestandteile desselben Typs')
    type: PartTypeOut = Field(description='Typ des Bestandteils')
    activation_date: datetime.date | None = Field(
        None, description='Aktivierungsdatum des Bestandteils; null = nicht aktiviert. Kann in der Zukunft liegen '
                          '(Bestandteil wartet). Beginn des Bestandteils: dieses Datum, sonst `start_date` des Abos.')
    cancellation_date: datetime.date | None = Field(None, description='Kündigungsdatum des Bestandteils; null = nicht gekündigt')
    deactivation_date: datetime.date | None = Field(
        None, description='Deaktivierungsdatum des Bestandteils; null = nicht deaktiviert. Ende des Bestandteils: '
                          'dieses Datum, sonst `deactivation_date` des Abos, sonst `end_date` des Abos, sonst offen '
                          '(unbegrenzt, nicht automatisch 31.12.). Ein Bestandteil hat keine eigenen `start_date`/`end_date`.')


class MemberRefOut(Schema):
    id: int = Field(description='Id des Mitglieds')
    first_name: str = Field(description='Vorname')
    last_name: str = Field(description='Nachname')


class MembershipOut(Schema):
    member: MemberRefOut = Field(description='Mitglied des Abos (ohne E-Mail und Adresse)')
    join_date: datetime.date | None = Field(
        None, description='Erster Tag, an dem das Mitglied das Abo bezieht; null = Beitritt ausstehend '
                          '(zählt dann keine Einsätze)')
    leave_date: datetime.date | None = Field(
        None, description='Letzter Tag, an dem das Mitglied das Abo bezieht (inklusive); null = offen, unbegrenzt')


class BillOut(Schema):
    id: int
    date: datetime.date = Field(alias='bill_date')
    paid: bool
    amount: float
    member_id: int
    published: bool = Field(description='Für das Mitglied veröffentlicht (in juntagrico sichtbar). Sagt nichts '
                                        'darüber aus, ob die Benachrichtigung versandt wurde; siehe `notification_sent`')
    notification_sent: bool = Field(description='Benachrichtigung zur Rechnung als versandt markiert. Unabhängig von '
                                                '`published`; ein Zeitpunkt des Versands wird nicht erfasst')
    subscription_ids: list[int] = Field(
        description='Ids der Abos, deren Bestandteile auf der Rechnung stehen (aufsteigend, ohne Duplikate); '
                    '[] ohne Bestandteil-Position (z. B. nur freie Positionen)')
    open_amount: float = Field(description='Rechnungsbetrag abzüglich der Zahlungen')
    member: MemberOut

    @staticmethod
    def resolve_subscription_ids(obj):
        # Aus dem Prefetch der Positionen ableiten
        return sorted({item.subscription_part.subscription_id for item in obj.items.all() if item.subscription_part})

    @staticmethod
    def resolve_open_amount(obj):
        # Aus dem Prefetch summieren; gerundet, damit keine Gleitkomma-Reste erscheinen
        return round(obj.amount - sum(payment.amount for payment in obj.payments.all()), 2)


class SubscriptionOut(Schema):
    id: int
    activation_date: datetime.date | None = None
    cancellation_date: datetime.date | None = None
    deactivation_date: datetime.date | None = None
    end_date: datetime.date | None = Field(None, description='Gewünschtes Enddatum des Abos; wird nur bei der '
                                                             'Kündigung gesetzt, sonst null = offen')
    creation_date: datetime.date | None = None
    start_date: datetime.date = Field(description='Gewünschtes Startdatum des Abos (Wunschdatum, nicht der '
                                                  'Aktivierungstag); Ersatz für den Beginn eines nicht aktivierten Bestandteils')
    depot: DepotOut
    notes: str = ''
    primary_member: MemberDetailOut | None = None
    parts: list[PartOut] = Field(description='Alle Bestandteile des Abos, auch beendete, künftige und nicht aktivierte; '
                                             'aufsteigend nach activation_date (nicht aktivierte zuletzt), dann id')
    memberships: list[MembershipOut] = Field(
        description='Alle erfassten Mitgliedschaften des Abos (Haupt- und Mitbezüger), auch noch nicht beigetretene '
                    '(join_date = null) und beendete, aufsteigend nach Id. Anders als in der Work-History ergänzt '
                    'die API nichts: ohne erfasste Mitgliedschaft ist die Liste leer.')
    bills: list[BillOut] = Field(
        description='Alle Rechnungen des Hauptbezügers, auch solche, die dieses Abo nicht betreffen; der Bezug zum '
                    'Abo steht in `subscription_ids` jeder Rechnung. Aufsteigend nach Datum und Id.')

    @staticmethod
    def resolve_memberships(obj):
        # Aus dem Prefetch, unverändert (keine Ergänzung des Hauptbezügers)
        return [{'member': ms.member, 'join_date': ms.join_date, 'leave_date': ms.leave_date}
                for ms in sorted(obj.subscriptionmembership_set.all(), key=lambda ms: ms.id)]

    @staticmethod
    def resolve_parts(obj):
        # Aus dem Prefetch sortieren, damit keine weitere Abfrage entsteht
        return sorted(obj.parts.all(), key=lambda part: (part.activation_date or datetime.date.max, part.id))

    @staticmethod
    def resolve_bills(obj):
        return list(obj.primary_member.bills.all()) if obj.primary_member else []


class ChangedDepotOut(Schema):
    id: int | None = Field(description='Id des Depots; null = das Depot wurde inzwischen gelöscht')
    name: str = Field(description='Name des Depots; bei einem gelöschten Depot der zuletzt aufgezeichnete Name')


DepotChangeStatus = Literal['pending', 'applied', 'withdrawn']


class DepotChangeOut(Schema):
    id: int = Field(description='Id der Depotänderung; bleibt von der Meldung bis zur Anwendung gleich')
    subscription_id: int = Field(description='Id des Abos; Angaben zu Abo und Mitglied über `/api/subscriptions?ids=…`')
    status: DepotChangeStatus = Field(
        description='`pending` = gemeldet, noch nicht angewendet; `applied` = das neue Depot gilt; `withdrawn` = vor '
                    'der Anwendung zurückgezogen oder durch eine andere Änderung ersetzt')
    old_depot: ChangedDepotOut = Field(description='Depot vor der Änderung')
    new_depot: ChangedDepotOut = Field(description='Depot nach der Änderung')
    requested_at: datetime.datetime | None = Field(
        description='Zeitpunkt der Meldung. null = sofort wirksame Änderung ohne Meldung (direkt im Admin oder bei '
                    'einem noch nicht aktiven Abo) oder schon vor der Einführung der Aufzeichnung gemeldet.')
    applied_at: datetime.datetime | None = Field(description='Zeitpunkt der Anwendung; null = nicht angewendet')
    withdrawn_at: datetime.datetime | None = Field(description='Zeitpunkt des Rückzugs; null = nicht zurückgezogen')

    @staticmethod
    def resolve_old_depot(obj):
        return obj.old_depot or {'id': None, 'name': obj.old_depot_name}

    @staticmethod
    def resolve_new_depot(obj):
        return obj.new_depot or {'id': None, 'name': obj.new_depot_name}


class ErrorOut(Schema):
    detail: str



class HistorySubscriptionOut(Schema):
    id: int = Field(description='Id des Abos; entspricht `subscription_id` in `assignment_years[].subscriptions`')
    start_date: datetime.date = Field(description='Gewünschtes Startdatum des Abos (Wunschdatum, nicht der Aktivierungstag); '
                                                  'Ersatz für den Beginn eines nicht aktivierten Bestandteils')
    end_date: datetime.date | None = Field(None, description='Gewünschtes Enddatum des Abos; wird nur bei der Kündigung '
                                                             'gesetzt, sonst null = offen')
    activation_date: datetime.date | None = Field(None, description='Aktivierungsdatum; null = nicht aktiviert')
    cancellation_date: datetime.date | None = Field(None, description='Kündigungsdatum; null = nicht gekündigt')
    deactivation_date: datetime.date | None = Field(None, description='Deaktivierungsdatum; null = nicht deaktiviert')
    primary_member: MemberRefOut | None = Field(None, description='Hauptbezüger; null = keiner')
    memberships: list[MembershipOut] = Field(
        description='Alle Mitglieder des Abos (Haupt- und Mitbezüger) mit ihrem Zeitfenster. Fehlt für den '
                    'Hauptbezüger ein Eintrag, ergänzt ihn die API: join_date = Aktivierungsdatum (sonst '
                    'start_date), leave_date = Deaktivierungsdatum (sonst end_date).')
    parts: list[PartOut] = Field(description='Alle Bestandteile des Abos, auch beendete, künftige und nicht aktivierte; '
                                             'aufsteigend nach activation_date (nicht aktivierte zuletzt), dann id')


class AssignmentSubscriptionOut(Schema):
    subscription_id: int = Field(description='Id des Abos aus `subscriptions[].id`')
    count: int = Field(description='Anzahl der Einsätze, die in diesem Jahr für dieses Abo zählen')
    amount: str = Field(description='Summe der Einsatzeinheiten dieser Einsätze, Dezimalzahl als String '
                                    'mit zwei Nachkommastellen')


class AssignmentYearOut(Schema):
    year: int = Field(description='Geschäftsjahr (hier gleich Kalenderjahr) des Einsatzes')
    count: int = Field(description='Anzahl der Einsätze im Jahr; jeder Einsatz zählt genau einmal, auch wenn er '
                                   'zu mehreren Abos passt')
    amount: str = Field(description='Summe der Einsatzeinheiten im Jahr, Dezimalzahl als String mit zwei '
                                    'Nachkommastellen; "0.00" ohne Einsätze')
    subscriptions: list[AssignmentSubscriptionOut] = Field(
        description='Aufteilung auf die Abos, nur Abos mit mindestens einem Einsatz im Jahr. Die Summe kann '
                    'grösser sein als count/amount, wenn Mitgliedschaften überlappen.')


class WorkHistoryOut(Schema):
    member_id: int = Field(description='Id des angefragten Mitglieds')
    subscriptions: list[HistorySubscriptionOut] = Field(
        description='Alle Abos des Mitglieds (als Mitglied oder Hauptbezüger), auch beendete und deaktivierte, '
                    'aufsteigend nach start_date, dann id')
    assignment_years: list[AssignmentYearOut] = Field(
        description='Eine Zeile je Jahr vom Jahr des frühesten Abos bis zum aktuellen Jahr, auch ohne Einsätze')


ERRORS = {401: ErrorOut, 404: ErrorOut}
LIST_ERRORS = {401: ErrorOut, 422: ErrorOut}
MAX_IDS = 100
MAX_LIMIT = 500


class BoundedLimitOffsetPagination(LimitOffsetPagination):
    """Wie LimitOffsetPagination, lehnt aber ein zu grosses `limit` mit 422 ab, statt es still zu kürzen."""

    class Input(Schema):
        limit: int = Field(100, ge=1, le=MAX_LIMIT, description='Einträge pro Seite (höchstens 500)')
        offset: int = Field(0, ge=0, description='Anzahl zu überspringender Einträge')


api = NinjaAPI(
    title='GartenBerg API',
    version='1.0.0',
    description='Schreibgeschützte Abfragen zu Anteilscheinen, Abos, Depotänderungen und Rechnungen. '
                'Authentifizierung mit festem Bearer-Token; die Spezifikation selbst ist öffentlich. '
                'Zahlenformat: Beträge der Rechnungen werden unverändert aus der Datenbank als Gleitkommazahl '
                'übernommen; der Wert eines Anteilscheins (`value`) und die Einsatzeinheiten der Arbeitseinsätze '
                '(`amount`) sind Dezimalzahlen in Strings mit zwei Nachkommastellen.',
    docs_url=None,
    openapi_url='/openapi.json',
    auth=BearerAuth(),
    urls_namespace='gartenberg-api',
)


def _valid_ip(value):
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def log_access(view):
    """Protokolliert jeden Aufruf mit Status (auch 401/404/422) und Client-IP, nie das Token."""
    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        start = time.perf_counter()
        response = view(request, *args, **kwargs)
        duration_ms = round((time.perf_counter() - start) * 1000)
        try:
            ApiAccessLog.record(request.method, request.path, response.status_code,
                                _valid_ip(client_ip(request) or ''), duration_ms)
        except Exception:
            # Ein Fehler beim Protokollieren darf die Antwort nicht verhindern
            logger.exception('API-Zugriff konnte nicht protokolliert werden')
        return response
    return wrapper


# 'view' umschliesst die ganze Django-View, also auch Authentifizierung und Validierung
api.add_decorator(log_access, mode='view')
api.add_decorator(never_cache, mode='view')


def _parse_ids(ids):
    """Wandelt `ids=1,2,3` in Ints um; ungültig oder zu viele ergibt 422."""
    try:
        values = [int(part) for part in ids.split(',')]
    except ValueError:
        raise HttpError(422, 'ids muss eine kommagetrennte Liste von Zahlen sein') from None
    if len(values) > MAX_IDS:
        raise HttpError(422, f'ids darf höchstens {MAX_IDS} Einträge enthalten')
    return values


def _filtered(queryset, ids, *conditions, **filters):
    """Wendet `ids`, die gesetzten Filter und Q-Bedingungen (None = nicht gesetzt) an; ohne jede Einschränkung 422."""
    active = {lookup: value for lookup, value in filters.items() if value is not None}
    conditions = [condition for condition in conditions if condition is not None]
    if ids is None and not active and not conditions:
        raise HttpError(422, 'Mindestens ein Filter oder ids ist nötig')
    if ids is not None:
        queryset = queryset.filter(pk__in=_parse_ids(ids))
    return queryset.filter(*conditions, **active).order_by('id')


def _not_before(field, value):
    """Feld leer oder am/nach dem Datum; ohne Datum kein Filter."""
    return None if value is None else Q(**{f'{field}__isnull': True}) | Q(**{f'{field}__gte': value})


def _bills():
    return Bill.objects.select_related('member').prefetch_related('payments', 'items__subscription_part')


def _shares():
    return Share.objects.select_related('member__user', 'share_loan')


def _subscriptions():
    bills = Prefetch('primary_member__bills', queryset=_bills().order_by('bill_date', 'id'))
    return Subscription.objects.select_related('primary_member', 'depot').prefetch_related(
        'parts__type__bundle__category', 'subscriptionmembership_set__member', bills)


OPEN_PART_CHANGE_HELP = (
    'Nur `true` ist erlaubt (`false` ergibt 422). Abos mit offener Änderung der Bestandteile: das Abo hat kein '
    '`cancellation_date`, mindestens einen wegfallenden Bestandteil (`cancellation_date` gesetzt, '
    '`deactivation_date` leer) und mindestens einen neuen Bestandteil (`activation_date`, `cancellation_date` und '
    '`deactivation_date` alle leer). Berücksichtigt alle Bestandteile unabhängig von Kategorie und Typ; die Antwort '
    'enthält alle `parts` des Abos.')

NOT_ACTIVATED_HELP = (
    'Nur `true` ist erlaubt (`false` ergibt 422). Noch nicht aktivierte Abos: `activation_date`, `cancellation_date` '
    'und `deactivation_date` sind alle leer, unabhängig vom Erfassungsdatum. Die Antwort enthält wie immer alle '
    '`parts`, `primary_member`, `depot` und `memberships`.')

IDS_HELP = 'Kommagetrennte Ids (höchstens 100); unbekannte Ids werden ausgelassen'


@api.get('/shares', response={200: list[ShareOut], **LIST_ERRORS}, summary='Anteilscheine auflisten')
@paginate(BoundedLimitOffsetPagination)
def list_shares(request, ids: Annotated[str | None, Query(description=IDS_HELP)] = None,
                cancelled_since: Annotated[datetime.date | None, Query(description='Gekündigt am oder nach diesem Datum (YYYY-MM-DD)')] = None,
                not_paid_back_before: Annotated[datetime.date | None, Query(description='Rückzahlungsdatum leer oder am/nach diesem Datum (YYYY-MM-DD)')] = None,
                member_id: Annotated[int | None, Query(description='Nur Anteilscheine dieses Mitglieds (auch gekündigte und zurückbezahlte)')] = None):
    return _filtered(_shares(), ids, _not_before('payback_date', not_paid_back_before),
                     cancelled_date__gte=cancelled_since, member_id=member_id)


@api.get('/shares/{id}', response={200: ShareOut, **ERRORS}, summary='Daten eines Anteilscheins')
def get_share(request, id: int):
    return get_object_or_404(_shares(), pk=id)


@api.get('/subscriptions', response={200: list[SubscriptionOut], **LIST_ERRORS}, summary='Abos auflisten')
@paginate(BoundedLimitOffsetPagination)
def list_subscriptions(request, ids: Annotated[str | None, Query(description=IDS_HELP)] = None,
                       cancelled_since: Annotated[datetime.date | None, Query(description='Gekündigt am oder nach diesem Datum (YYYY-MM-DD)')] = None,
                       created_since: Annotated[datetime.date | None, Query(description='Erstellt am oder nach diesem Datum (YYYY-MM-DD)')] = None,
                       not_deactivated_before: Annotated[datetime.date | None, Query(description='Deaktivierungsdatum leer oder am/nach diesem Datum (YYYY-MM-DD)')] = None,
                       part_type_name_contains: Annotated[str | None, Query(min_length=1, description='Mindestens ein Bestandteil, dessen Typname diesen Text enthält (ohne Gross-/Kleinschreibung)')] = None,
                       part_bundle_name_contains: Annotated[str | None, Query(min_length=1, description='Mindestens ein Bestandteil, dessen Typ zu einem Abo-Paket gehört, dessen Name diesen Text enthält (ohne Gross-/Kleinschreibung)')] = None,
                       open_part_change: Annotated[bool | None, Query(description=OPEN_PART_CHANGE_HELP)] = None,
                       not_activated: Annotated[bool | None, Query(description=NOT_ACTIVATED_HELP)] = None,
                       member_id: Annotated[int | None, Query(description='Abos, in denen das Mitglied Hauptbezüger ist oder eine Mitgliedschaft hat (auch beendete und noch nicht aktivierte)')] = None):
    of_member = None if member_id is None else Q(pk__in=Subscription.objects.filter(
        Q(primary_member_id=member_id) | Q(subscriptionmembership__member_id=member_id)).values('pk'))
    with_part = None if part_type_name_contains is None else Q(pk__in=SubscriptionPart.objects.filter(
        type__name__icontains=part_type_name_contains).values('subscription'))
    with_bundle = None if part_bundle_name_contains is None else Q(pk__in=SubscriptionPart.objects.filter(
        type__bundle__long_name__icontains=part_bundle_name_contains).values('subscription'))
    if open_part_change is False:
        raise HttpError(422, 'open_part_change kennt nur den Wert true')
    if not_activated is False:
        raise HttpError(422, 'not_activated kennt nur den Wert true')
    not_active = None if not_activated is None else Q(
        activation_date__isnull=True, cancellation_date__isnull=True, deactivation_date__isnull=True)
    open_change = None if open_part_change is None else Q(cancellation_date__isnull=True) & Q(
        pk__in=SubscriptionPart.objects.filter(cancellation_date__isnull=False, deactivation_date__isnull=True)
        .values('subscription')) & Q(pk__in=SubscriptionPart.objects.filter(
            activation_date__isnull=True, cancellation_date__isnull=True, deactivation_date__isnull=True)
        .values('subscription'))
    return _filtered(_subscriptions(), ids, _not_before('deactivation_date', not_deactivated_before), with_part,
                     with_bundle, of_member, open_change, not_active,
                     cancellation_date__gte=cancelled_since, creation_date__gte=created_since)


@api.get('/subscriptions/{id}', response={200: SubscriptionOut, **ERRORS}, summary='Daten eines Abos')
def get_subscription(request, id: int):
    return get_object_or_404(_subscriptions(), pk=id)


DEPOT_CHANGES_DESCRIPTION = """
Depotänderungen von Abos, ausstehende und bereits angewendete, aufsteigend nach `id`.

Aufgezeichnet wird **ab der Einführung dieser Funktion**; früher angewendete Änderungen sind nicht ermittelbar und
fehlen. Damals bereits ausstehende sind mit `requested_at: null` enthalten.

Um Prozesse zu starten, regelmässig mit `changed_since` abfragen (mit Überlappung, die Auflösung ist ein Tag) und
bereits Verarbeitetes an `id` und `status` erkennen. Nur `status=pending` abzufragen genügt nicht: Sofort wirksame
Änderungen sind nie ausstehend.
"""

CHANGED_SINCE_HELP = ('An oder nach diesem Tag (YYYY-MM-DD, Zeitzone Europe/Zurich) gemeldet, angewendet oder '
                      'zurückgezogen')


def _depot_changes():
    return DepotChange.objects.select_related('old_depot', 'new_depot')


@api.get('/depot-changes', response={200: list[DepotChangeOut], **LIST_ERRORS}, summary='Depotänderungen auflisten',
         description=DEPOT_CHANGES_DESCRIPTION)
@paginate(BoundedLimitOffsetPagination)
def list_depot_changes(request, ids: Annotated[str | None, Query(description=IDS_HELP)] = None,
                       status: Annotated[DepotChangeStatus | None, Query(description='Nur Änderungen in diesem Status')] = None,
                       changed_since: Annotated[datetime.date | None, Query(description=CHANGED_SINCE_HELP)] = None,
                       subscription_id: Annotated[int | None, Query(description='Nur Änderungen dieses Abos')] = None):
    changed = None if changed_since is None else (
        Q(requested_at__date__gte=changed_since) | Q(applied_at__date__gte=changed_since)
        | Q(withdrawn_at__date__gte=changed_since))
    return _filtered(_depot_changes(), ids, DepotChange.STATUS_FILTERS.get(status), changed,
                     subscription_id=subscription_id)


@api.get('/depot-changes/{id}', response={200: DepotChangeOut, **ERRORS}, summary='Daten einer Depotänderung')
def get_depot_change(request, id: int):
    return get_object_or_404(_depot_changes(), pk=id)


@api.get('/bills', response={200: list[BillOut], **LIST_ERRORS}, summary='Rechnungen auflisten')
@paginate(BoundedLimitOffsetPagination)
def list_bills(request, ids: Annotated[str | None, Query(description=IDS_HELP)] = None,
               paid: Annotated[bool | None, Query(description='Nur bezahlte (true) oder offene (false) Rechnungen')] = None,
               member_id: Annotated[int | None, Query(description='Nur Rechnungen dieses Mitglieds')] = None,
               since: Annotated[datetime.date | None, Query(description='Rechnungsdatum am oder nach diesem Datum (YYYY-MM-DD)')] = None,
               until: Annotated[datetime.date | None, Query(description='Rechnungsdatum am oder vor diesem Datum (YYYY-MM-DD)')] = None,
               published: Annotated[bool | None, Query(description='Nur zugestellte (true) oder nicht zugestellte (false) Rechnungen')] = None):
    return _filtered(_bills(), ids, paid=paid, member_id=member_id, bill_date__gte=since, bill_date__lte=until,
                     published=published)


@api.get('/bills/{id}', response={200: BillOut, **ERRORS}, summary='Daten einer Rechnung')
def get_bill(request, id: int):
    return get_object_or_404(_bills(), pk=id)


WORK_HISTORY_DESCRIPTION = """
Alle Abos eines Mitglieds (auch beendete) mit Mitgliedschaften und Bestandteilen sowie die Arbeitseinsätze pro Jahr.
`{id}` ist die Mitglieds-Id (`member.id` eines Anteilscheins).

**So wird gezählt** (wie in juntagrico):

* Ein Einsatz zählt für ein Abo, wenn er einem Mitglied dieses Abos gehört (Haupt- *und* Mitbezüger, auch wenn das
  angefragte Mitglied ihn nicht selbst geleistet hat) und sein Datum im Zeitfenster **dieses Mitglieds auf diesem
  Abo** liegt: `join_date` bis `leave_date`, beide Tage inklusive, leeres `leave_date` = unbegrenzt. Ein Mitglied
  ohne `join_date` (Beitritt ausstehend) zählt nicht.
* Das Datum ist der Zeitpunkt des Einsatzes in der Zeitzone der Installation (Europe/Zurich), nicht UTC.
* Das Jahr ist das Geschäftsjahr dieses Datums; es beginnt am 1. Januar und entspricht dem Kalenderjahr.
* `count` ist die Anzahl Einsätze, `amount` die Summe der Einsatzeinheiten (Dezimalzahl als String).
* Die Jahressumme zählt jeden Einsatz **genau einmal**, auch wenn er wegen überlappender Mitgliedschaften zu mehreren
  Abos passt. Die Aufteilung `subscriptions` je Jahr zeigt den Einsatz bei jedem passenden Abo.
* `assignment_years` enthält jedes Jahr vom Jahr des frühesten Abos bis zum aktuellen Jahr, auch mit `count` 0 und
  `amount` "0.00", damit fehlende Einsätze sichtbar sind. Liegen Einsätze in einem späteren Jahr, reicht die Liste
  bis dorthin. Ohne Abos ist die Liste leer.
* Nicht berücksichtigt: Absenzen und Zuschläge. `required_assignments` am Typ der Bestandteile ist das Soll pro Jahr
  ohne anteilige Berechnung; die Prüfung gegen das Soll ist nicht Teil dieser Antwort.

Mitglieder erscheinen nur mit `id`, `first_name` und `last_name`.
"""

WORK_HISTORY_EXAMPLE = {
    'member_id': 42,
    'subscriptions': [{
        'id': 7, 'start_date': '2021-04-01', 'end_date': '2023-12-31', 'activation_date': '2021-04-01',
        'cancellation_date': '2023-06-15', 'deactivation_date': '2023-12-31',
        'primary_member': {'id': 42, 'first_name': 'Erika', 'last_name': 'Muster'},
        'memberships': [
            {'member': {'id': 42, 'first_name': 'Erika', 'last_name': 'Muster'},
             'join_date': '2021-04-01', 'leave_date': None},
            {'member': {'id': 57, 'first_name': 'Hans', 'last_name': 'Beispiel'},
             'join_date': '2022-01-01', 'leave_date': '2023-03-31'},
        ],
        'parts': [{
            'id': 11,
            'type': {'id': 3, 'name': 'Ganz', 'category': 'Gemüse', 'bundle_name': 'Gemüse Ganz',
                     'required_assignments': 8.0, 'trial_days': 0},
            'activation_date': '2021-04-01', 'cancellation_date': None, 'deactivation_date': '2023-12-31'}],
    }],
    'assignment_years': [
        {'year': 2021, 'count': 0, 'amount': '0.00', 'subscriptions': []},
        {'year': 2022, 'count': 9, 'amount': '9.50', 'subscriptions': [
            {'subscription_id': 7, 'count': 9, 'amount': '9.50'}]},
    ],
}


def _assignment_years(windows, start_year):
    """Zählt die Einsätze je Jahr und Abo; windows = {Abo-Id: {Mitglieds-Id: [(join, leave)]}}."""
    member_ids = {member_id for per_sub in windows.values() for member_id in per_sub}
    joins = [join for per_sub in windows.values() for spans in per_sub.values() for join, _ in spans if join]
    rows = []
    if member_ids and joins:
        # Das Datum wird von der Datenbank in der aktuellen Zeitzone gebildet, genau wie in juntagrico
        rows = Assignment.objects.filter(member_id__in=member_ids, job__time__date__gte=min(joins)) \
            .values_list('id', 'member_id', 'job__time', 'amount')
    per_year = defaultdict(dict)  # Jahr -> {Einsatz-Id: Einheiten}: jeder Einsatz einmal
    per_sub = defaultdict(lambda: defaultdict(list))  # Jahr -> Abo-Id -> [Einheiten]
    for assignment_id, member_id, job_time, amount in rows:
        day = timezone.localtime(job_time).date()
        units = Decimal(str(amount))
        for subscription_id, members in windows.items():
            if any(join and join <= day and (leave is None or day <= leave) for join, leave in members.get(member_id, ())):
                per_year[day.year][assignment_id] = units
                per_sub[day.year][subscription_id].append(units)
    last_year = max([timezone.localdate().year, *per_year])
    return [{
        'year': year,
        'count': len(per_year[year]),
        'amount': _money(sum(per_year[year].values(), Decimal(0))),
        'subscriptions': [{'subscription_id': subscription_id, 'count': len(values), 'amount': _money(sum(values, Decimal(0)))}
                          for subscription_id, values in sorted(per_sub[year].items())],
    } for year in range(start_year, last_year + 1)]


@api.get('/members/{id}', response={200: MemberLoginOut, **ERRORS}, summary='Daten eines Mitglieds',
         description='Name, E-Mail-Adresse und Login-Status eines Mitglieds, unabhängig von Anteilscheinen und Abos. '
                     'Auch deaktivierte Mitglieder werden geliefert. `404` heisst, dass es das Mitglied nicht oder '
                     'nicht mehr gibt; mit einem gelöschten Mitglied ist auch sein Benutzerkonto gelöscht.')
def get_member(request, id: int):
    return get_object_or_404(Member.objects.select_related('user'), pk=id)


@api.get('/members/{id}/work-history', response={200: WorkHistoryOut, **ERRORS},
         summary='Abos und Arbeitseinsätze eines Mitglieds', description=WORK_HISTORY_DESCRIPTION,
         openapi_extra={'responses': {'200': {'content': {'application/json': {'example': WORK_HISTORY_EXAMPLE}}}}})
def get_work_history(request, id: int):
    member = get_object_or_404(Member, pk=id)
    subscriptions = list(Subscription.objects.filter(Q(subscriptionmembership__member=member) | Q(primary_member=member))
                         .distinct().order_by('start_date', 'id').select_related('primary_member')
                         .prefetch_related('parts__type__bundle__category', 'subscriptionmembership_set__member'))
    windows, items, starts = {}, [], []
    for subscription in subscriptions:
        memberships = [{'member': ms.member, 'join_date': ms.join_date, 'leave_date': ms.leave_date}
                       for ms in sorted(subscription.subscriptionmembership_set.all(), key=lambda ms: ms.id)]
        primary = subscription.primary_member
        if primary and all(entry['member'].id != primary.id for entry in memberships):
            memberships.insert(0, {'member': primary,
                                   'join_date': subscription.activation_date or subscription.start_date,
                                   'leave_date': subscription.deactivation_date or subscription.end_date})
        windows[subscription.id] = defaultdict(list)
        for entry in memberships:
            windows[subscription.id][entry['member'].id].append((entry['join_date'], entry['leave_date']))
            starts.append(entry['join_date'])
        starts.append(subscription.start_date)
        items.append({
            'id': subscription.id, 'start_date': subscription.start_date, 'end_date': subscription.end_date,
            'activation_date': subscription.activation_date, 'cancellation_date': subscription.cancellation_date,
            'deactivation_date': subscription.deactivation_date, 'primary_member': primary,
            'memberships': memberships,
            'parts': sorted(subscription.parts.all(), key=lambda part: (part.activation_date or datetime.date.max, part.id)),
        })
    starts = [start for start in starts if start]
    years = _assignment_years(windows, min(starts).year) if starts else []
    return {'member_id': member.id, 'subscriptions': items, 'assignment_years': years}
