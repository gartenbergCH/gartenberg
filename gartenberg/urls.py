"""gartenberg URL Configuration

The `urlpatterns` list routes URLs to views.
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  url(r'^$', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  url(r'^$', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.conf.urls import url, include
    2. Add a URL to urlpatterns:  url(r'^blog/', include('blog.urls'))
"""
from django.urls import include, re_path, path
from django.contrib import admin
from django.views.generic import RedirectView

from gartenberg.api import api
from gartenberg.catch_up import CatchUpView
from gartenberg.early_assignments import ConfirmEarlyAssignmentView, EarlyAssignmentsView
from gartenberg.key_figures.views import ShareHistoryView, SubscriptionHistoryView, YearlyKeyFiguresView
from gartenberg.views import (
    ActiveSharesView, CanceledSharesView, ContactSyncView, JobParticipantsView, SubscriptionExportView, TellidepotConfirmView,
    TellidepotView, email_count_recipients, email_write,
)
from gartenberg.year_comparison import YearComparisonView

urlpatterns = [
    re_path(r'^admin/', admin.site.urls),
    # Schreibgeschützte JSON-API (Bearer-Token), OpenAPI unter /api/openapi.json
    path('api/', api.urls),
    # GartenBerg-eigene Seiten vor dem juntagrico-Catch-all (r'^')
    # «manage-assignments» im Namen klappt in juntagrico das Untermenü «Arbeitseinsätze» auf
    path('manage/assignments/participants', JobParticipantsView.as_view(), name='manage-assignments-participants'),
    # Frühere Adresse der Teilnehmerliste, für Lesezeichen
    path('einsatzliste/', RedirectView.as_view(pattern_name='manage-assignments-participants', query_string=True)),
    path('manage/assignments/catch-up', CatchUpView.as_view(), name='manage-assignments-catch-up'),
    path('manage/assignments/year-comparison', YearComparisonView.as_view(), name='manage-assignments-year-comparison'),
    path('manage/assignments/early', EarlyAssignmentsView.as_view(), name='manage-assignments-early'),
    path('manage/assignments/early/<int:pk>/confirm', ConfirmEarlyAssignmentView.as_view(),
         name='manage-assignments-early-confirm'),
    # «manage-depot» im Namen klappt in juntagrico das Untermenü «Depots» auf
    path('manage/depot/telli', TellidepotView.as_view(), name='manage-depot-telli'),
    path('manage/depot/telli/confirm', TellidepotConfirmView.as_view(), name='manage-depot-telli-confirm'),
    # Blockierte Kontakte bei Brevo
    path('manage/contact-sync', ContactSyncView.as_view(), name='contact-sync'),
    # CSV-Export der Abo-Übersicht
    path('manage/subscription/export', SubscriptionExportView.as_view(), name='gartenberg-subscription-export'),
    # Anteilschein-Listen mit Spalte «Ausgeliehen»; überschreiben juntagrico
    path('manage/share', ActiveSharesView.as_view(), name='manage-share'),
    path('manage/share/canceled', CanceledSharesView.as_view(), name='manage-share-canceled'),
    # Rundmail mit Empfängerauswahl nach Abokategorie; überschreibt juntagrico
    path('email/write/', email_write, name='email-write'),
    path('email/write/recipients/count', email_count_recipients, name='gartenberg-email-count-recipients'),
    # Kennzahlen; «key-figures» im Namen klappt das Untermenü auf
    path('manage/key-figures/yearly', YearlyKeyFiguresView.as_view(), name='key-figures-yearly'),
    path('manage/key-figures/subscriptions', SubscriptionHistoryView.as_view(), name='key-figures-subscriptions'),
    path('manage/key-figures/shares', ShareHistoryView.as_view(), name='key-figures-shares'),
    # Begleitete Prozesse, nur mit ausdrücklich zugewiesener Berechtigung
    path('', include('gartenberg.processes.urls')),
    re_path(r'^', include('juntagrico.urls')),
    re_path(r'^impersonate/', include('impersonate.urls')),
    re_path(r'', include('juntagrico_assignment_request.urls')),
    path('', include('juntagrico_billing.urls')),
    # SQL-Konsole, nur bei Bedarf aktivieren (siehe docs/betrieb.md)
    # path('', include('juntagrico_pg.urls')),
]
