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
import juntagrico

from gartenberg.views import job_participants, email_write, email_count_recipients, SummaryView

urlpatterns = [
    re_path(r'^admin/', admin.site.urls),
    # GartenBerg-eigene Seiten vor dem juntagrico-Catch-all (r'^')
    path('einsatzliste/', job_participants, name='job-participants'),
    # Rundmail mit Empfängerauswahl nach Abokategorie (UC-005); überschreibt juntagrico
    path('email/write/', email_write, name='email-write'),
    path('email/write/recipients/count', email_count_recipients, name='gartenberg-email-count-recipients'),
    # Zusammenfassung der Anmeldung (UC-001), Backport eines juntagrico-Fixes; überschreibt juntagrico
    path('subscription/create/summary/', SummaryView.as_view(), name='cs-summary'),
    re_path(r'^', include('juntagrico.urls')),
    re_path(r'^impersonate/', include('impersonate.urls')),
    re_path(r'', include('juntagrico_assignment_request.urls')),
    path('', include('juntagrico_billing.urls')),
    # SQL-Konsole, nur bei Bedarf aktivieren (siehe README)
    # path('', include('juntagrico_pg.urls')),
]
