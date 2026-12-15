"""Kleine schreibgeschützte JSON-API (Bearer-Token) mit öffentlicher OpenAPI-Spezifikation."""
import datetime
import secrets

from django.shortcuts import get_object_or_404
from juntagrico.entity.member import Share
from juntagrico.entity.subs import Subscription
from juntagrico_billing.models.bill import Bill
from ninja import NinjaAPI, Schema
from ninja.security import HttpBearer

from .models import ApiToken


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


@api.get('/shares/{id}', response={200: ShareOut, **ERRORS}, summary='Daten eines Anteilscheins')
def get_share(request, id: int):
    return get_object_or_404(Share, pk=id)


@api.get('/subscriptions/{id}', response={200: SubscriptionOut, **ERRORS}, summary='Daten eines Abos')
def get_subscription(request, id: int):
    return get_object_or_404(Subscription, pk=id)


@api.get('/bills/{id}', response={200: BillOut, **ERRORS}, summary='Daten einer Rechnung')
def get_bill(request, id: int):
    return get_object_or_404(Bill, pk=id)
