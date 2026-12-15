"""Kleine schreibgeschützte JSON-API (Bearer-Token) mit öffentlicher OpenAPI-Spezifikation."""
import datetime
import functools
import ipaddress
import logging
import secrets

from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from juntagrico.entity.member import Share
from juntagrico.entity.subs import Subscription
from juntagrico_billing.models.bill import Bill
from ninja import NinjaAPI, Schema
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


class ShareOut(Schema):
    id: int
    paid_date: datetime.date | None = None
    cancelled_date: datetime.date | None = None
    termination_date: datetime.date | None = None
    payback_date: datetime.date | None = None


class SubscriptionOut(Schema):
    id: int
    activation_date: datetime.date | None = None
    cancellation_date: datetime.date | None = None
    deactivation_date: datetime.date | None = None


class ErrorOut(Schema):
    detail: str


ERRORS = {401: ErrorOut, 404: ErrorOut}


class BillOut(Schema):
    id: int
    paid: bool
    amount: float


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
        response = view(request, *args, **kwargs)
        try:
            ApiAccessLog.record(request.method, request.path, response.status_code, _valid_ip(client_ip(request) or ''))
        except Exception:
            # Ein Fehler beim Protokollieren darf die Antwort nicht verhindern
            logger.exception('API-Zugriff konnte nicht protokolliert werden')
        return response
    return wrapper


# 'view' umschliesst die ganze Django-View, also auch Authentifizierung und Validierung
api.add_decorator(log_access, mode='view')
api.add_decorator(never_cache, mode='view')


@api.get('/shares/{id}', response={200: ShareOut, **ERRORS}, summary='Daten eines Anteilscheins')
def get_share(request, id: int):
    return get_object_or_404(Share, pk=id)


@api.get('/subscriptions/{id}', response={200: SubscriptionOut, **ERRORS}, summary='Daten eines Abos')
def get_subscription(request, id: int):
    return get_object_or_404(Subscription, pk=id)


@api.get('/bills/{id}', response={200: BillOut, **ERRORS}, summary='Daten einer Rechnung')
def get_bill(request, id: int):
    return get_object_or_404(Bill, pk=id)
