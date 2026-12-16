"""Kleine schreibgeschützte JSON-API (Bearer-Token) mit öffentlicher OpenAPI-Spezifikation."""
import datetime
import functools
import ipaddress
import logging
import secrets
import time
from typing import Annotated

from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from juntagrico.entity.member import Share
from juntagrico.entity.subs import Subscription, SubscriptionPart
from juntagrico_billing.models.bill import Bill
from ninja import Field, NinjaAPI, Query, Schema
from ninja.errors import HttpError
from ninja.pagination import LimitOffsetPagination, paginate
from ninja.security import HttpBearer

from .auth import client_ip
from .models import ApiAccessLog, ApiToken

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


class DepotOut(Schema):
    id: int
    name: str


class ShareOut(Schema):
    id: int
    paid_date: datetime.date | None = None
    cancelled_date: datetime.date | None = None
    termination_date: datetime.date | None = None
    payback_date: datetime.date | None = None
    notes: str = ''
    member: MemberOut


class PartTypeOut(Schema):
    id: int
    name: str
    category: str = Field(description='Name der Abo-Kategorie, leer ohne Kategorie')

    @staticmethod
    def resolve_category(obj):
        category = obj.bundle.category
        return category.name if category else ''


class PartOut(Schema):
    type: PartTypeOut
    activation_date: datetime.date | None = None
    cancellation_date: datetime.date | None = None
    deactivation_date: datetime.date | None = None


class BillOut(Schema):
    id: int
    date: datetime.date = Field(alias='bill_date')
    paid: bool
    amount: float
    member_id: int
    published: bool = Field(description='Dem Mitglied zugestellt')
    open_amount: float = Field(description='Rechnungsbetrag abzüglich der Zahlungen')
    member: MemberOut

    @staticmethod
    def resolve_open_amount(obj):
        # Aus dem Prefetch summieren; gerundet, damit keine Gleitkomma-Reste erscheinen
        return round(obj.amount - sum(payment.amount for payment in obj.payments.all()), 2)


class SubscriptionOut(Schema):
    id: int
    activation_date: datetime.date | None = None
    cancellation_date: datetime.date | None = None
    deactivation_date: datetime.date | None = None
    end_date: datetime.date | None = None
    creation_date: datetime.date | None = None
    start_date: datetime.date
    depot: DepotOut
    notes: str = ''
    primary_member: MemberDetailOut | None = None
    parts: list[PartOut]
    bills: list[BillOut]

    @staticmethod
    def resolve_parts(obj):
        # Aus dem Prefetch sortieren, damit keine weitere Abfrage entsteht
        return sorted(obj.parts.all(), key=lambda part: (part.activation_date or datetime.date.max, part.id))

    @staticmethod
    def resolve_bills(obj):
        return list(obj.primary_member.bills.all()) if obj.primary_member else []


class ErrorOut(Schema):
    detail: str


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
    description='Schreibgeschützte Abfragen zu Anteilscheinen, Abos und Rechnungen. '
                'Authentifizierung mit festem Bearer-Token; die Spezifikation selbst ist öffentlich. '
                'Beträge werden unverändert aus der Datenbank (Gleitkommazahl) übernommen.',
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
    return Bill.objects.select_related('member').prefetch_related('payments')


def _shares():
    return Share.objects.select_related('member')


def _subscriptions():
    bills = Prefetch('primary_member__bills', queryset=_bills().order_by('bill_date', 'id'))
    return Subscription.objects.select_related('primary_member', 'depot').prefetch_related(
        'parts__type__bundle__category', bills)


IDS_HELP = 'Kommagetrennte Ids (höchstens 100); unbekannte Ids werden ausgelassen'


@api.get('/shares', response={200: list[ShareOut], **LIST_ERRORS}, summary='Anteilscheine auflisten')
@paginate(BoundedLimitOffsetPagination)
def list_shares(request, ids: Annotated[str | None, Query(description=IDS_HELP)] = None,
                cancelled_since: Annotated[datetime.date | None, Query(description='Gekündigt am oder nach diesem Datum (YYYY-MM-DD)')] = None,
                not_paid_back_before: Annotated[datetime.date | None, Query(description='Rückzahlungsdatum leer oder am/nach diesem Datum (YYYY-MM-DD)')] = None):
    return _filtered(_shares(), ids, _not_before('payback_date', not_paid_back_before),
                     cancelled_date__gte=cancelled_since)


@api.get('/shares/{id}', response={200: ShareOut, **ERRORS}, summary='Daten eines Anteilscheins')
def get_share(request, id: int):
    return get_object_or_404(_shares(), pk=id)


@api.get('/subscriptions', response={200: list[SubscriptionOut], **LIST_ERRORS}, summary='Abos auflisten')
@paginate(BoundedLimitOffsetPagination)
def list_subscriptions(request, ids: Annotated[str | None, Query(description=IDS_HELP)] = None,
                       cancelled_since: Annotated[datetime.date | None, Query(description='Gekündigt am oder nach diesem Datum (YYYY-MM-DD)')] = None,
                       created_since: Annotated[datetime.date | None, Query(description='Erstellt am oder nach diesem Datum (YYYY-MM-DD)')] = None,
                       not_deactivated_before: Annotated[datetime.date | None, Query(description='Deaktivierungsdatum leer oder am/nach diesem Datum (YYYY-MM-DD)')] = None,
                       part_type_name_contains: Annotated[str | None, Query(min_length=1, description='Mindestens ein Bestandteil, dessen Typname diesen Text enthält (ohne Gross-/Kleinschreibung)')] = None):
    with_part = None if part_type_name_contains is None else Q(pk__in=SubscriptionPart.objects.filter(
        type__name__icontains=part_type_name_contains).values('subscription'))
    return _filtered(_subscriptions(), ids, _not_before('deactivation_date', not_deactivated_before), with_part,
                     cancellation_date__gte=cancelled_since, creation_date__gte=created_since)


@api.get('/subscriptions/{id}', response={200: SubscriptionOut, **ERRORS}, summary='Daten eines Abos')
def get_subscription(request, id: int):
    return get_object_or_404(_subscriptions(), pk=id)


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
