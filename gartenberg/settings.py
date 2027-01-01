"""
Django settings for gartenberg project.
"""

import os
from datetime import timedelta

from juntagrico import defaults
from juntagrico.defaults import richtextfield_config, sanitize_html

from gartenberg.depot_lists import DEPOT_LISTS  # noqa: F401 (von juntagrico aus den Settings gelesen)

# Build paths inside the project like this: os.path.join(BASE_DIR, ...)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# SECURITY WARNING: keep the secret key used in production secret!

SECRET_KEY = os.environ.get('JUNTAGRICO_SECRET_KEY')

DEBUG = os.environ.get("JUNTAGRICO_DEBUG", "False") == "True"

ALLOWED_HOSTS = ['my.gartenberg.ch', 'gartenberg.juntagrico.science', 'localhost', '127.0.0.1', 'juntagrico', 'gartenberg-staging.juntagrico.science']

# Produktion läuft nur über HTTPS: Session- und CSRF-Cookie nur über HTTPS senden.
# Die lokalen Testsysteme (compose*.yml, E2E) laufen über HTTP und setzen JUNTAGRICO_HTTPS_ONLY=False.
# HSTS und die Weiterleitung auf HTTPS setzt der nginx des Hostings.
if not DEBUG and os.environ.get('JUNTAGRICO_HTTPS_ONLY', 'True') == 'True':
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# Djangos Default 'same-origin' schickt bei Cross-Origin-Requests keinen Referer mit. Ohne Referer
# blockieren die OSM-Tile-Server die Kartenkacheln der Depotkarten ("Access blocked") und die
# Statistik (statistics.gartenberg.ch) beantwortet script.js mit 403.
# Siehe https://github.com/juntagrico/juntagrico/issues/958
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'


# Application definition

INSTALLED_APPS = [
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.sites',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'juntagrico.apps.JuntagricoAdminConfig',  # ersetzt django.contrib.admin ab 2.0
    'gartenberg',
    'juntagrico_billing',
    'juntagrico_assignment_request',
    # 'juntagrico_pg',  # SQL-Konsole, nur bei Bedarf aktivieren (siehe docs/betrieb.md)
    'juntagrico',
    'import_export',  # benötigt ab 1.6
    'impersonate',
    'crispy_forms',
    'crispy_bootstrap4',  # benötigt ab 2.0 (crispy-forms 2.x)
    'django_select2',  # benötigt ab 2.0
    'djrichtextfield',  # benötigt ab 2.0
    'adminsortable2',
    'polymorphic',
    'axes',  # Brute-Force-Schutz für das Login


]

ROOT_URLCONF = 'gartenberg.urls'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ.get('JUNTAGRICO_DATABASE_NAME', 'gartenberg'),
        'USER': os.environ.get('JUNTAGRICO_DATABASE_USER'),
        'PASSWORD': os.environ.get('JUNTAGRICO_DATABASE_PASSWORD'),
        'HOST': os.environ.get('JUNTAGRICO_DATABASE_HOST'),
        'PORT': os.environ.get('JUNTAGRICO_DATABASE_PORT'),
    }
}

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'APP_DIRS': True,
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'OPTIONS': {
            'context_processors': [
                'django.contrib.auth.context_processors.auth',
                'django.template.context_processors.debug',
                'django.template.context_processors.i18n',
                'django.template.context_processors.media',
                'django.template.context_processors.static',
                'django.template.context_processors.tz',
                'django.template.context_processors.request',
                'django.contrib.messages.context_processors.messages',
                'juntagrico.context_processors.vocabulary',
            ],
            # Zählt auf den Depotlisten die Zuordnung Abo-Typ → Produktgrösse mit.
            # siehe gartenberg/templatetags/gartenberg/depot_extras.py
            'libraries': {
                'juntagrico.depot_extras': 'gartenberg.templatetags.gartenberg.depot_extras',
            },
        },
    },
]

# Die Doppelbelegung von 'juntagrico.depot_extras' in TEMPLATES ist gewollt (Override).
SILENCED_SYSTEM_CHECKS = ['templates.W003']

WSGI_APPLICATION = 'gartenberg.wsgi.application'


LANGUAGE_CODE = 'de'
TIME_ZONE = 'Europe/Zurich'

# The default site is example.com out-of-the-box
SITE_ID = 1

# This is used by Django, for example if you reset the password
DEFAULT_FROM_EMAIL = 'info@gartenberg.ch'
# This is used by Django, for example in the subject of the password reset mail.
# It changes the example.com from site id 1 to this domain
# -> funktioniert leider nicht (siehe https://github.com/juntagrico/juntagrico/issues/418)
DEFAULT_FROM_DOMAIN = 'gartenberg.ch'

# If you set this to False, Django will make some optimizations so as not
# to load the internationalization machinery.
USE_I18N = True

# If you set this to False, Django will not format dates, numbers and
# calendars according to the current locale.
USE_L10N = True

DATE_INPUT_FORMATS = ['%d.%m.%Y', ]

AUTHENTICATION_BACKENDS = (
    'axes.backends.AxesStandaloneBackend',  # muss zuerst stehen
    'juntagrico.util.auth.AuthenticateWithEmail',
    'django.contrib.auth.backends.ModelBackend'
)


MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',  # nosniff, Referrer-Policy, COOP
    'whitenoise.middleware.WhiteNoiseMiddleware', # Serve static files
    'django.middleware.common.CommonMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',  # X-Frame-Options: DENY gegen Clickjacking
    'django.contrib.sites.middleware.CurrentSiteMiddleware',
    'impersonate.middleware.ImpersonateMiddleware',
    'juntagrico.middleware.RequirePasswordChangeMiddleware',  # nach Login mit zu schwachem Passwort
    'gartenberg.middleware.EmailAuditMiddleware',
    'axes.middleware.AxesMiddleware',  # muss zuletzt stehen
]

"""
     Brute-Force-Schutz (django-axes)
     Nach 5 fehlgeschlagenen Logins wird die IP für 30 Minuten gesperrt (Login und Admin-Login).
     Sperren aufheben: im Admin unter «Axes» → «Access attempts» löschen oder
     `manage.py axes_reset_ip <ip>` bzw. `manage.py axes_reset`.
"""
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=30)
# Pro IP statt pro Benutzername: verhindert auch das Durchprobieren vieler Konten, und Dritte können
# ein fremdes Konto nicht durch absichtliche Fehlversuche sperren.
AXES_LOCKOUT_PARAMETERS = ['ip_address']
# Letzter X-Forwarded-For-Eintrag (vom nginx gesetzt), siehe gartenberg/auth.py
AXES_CLIENT_IP_CALLABLE = 'gartenberg.auth.client_ip'
AXES_RESET_ON_SUCCESS = True
# Erfolgreiche Logins nicht protokollieren (Datensparsamkeit), Fehlversuche werden weiterhin gespeichert
AXES_DISABLE_ACCESS_LOG = True
AXES_LOCKOUT_TEMPLATE = 'gartenberg/lockout.html'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

EMAIL_HOST = os.environ.get('JUNTAGRICO_EMAIL_HOST')
EMAIL_HOST_USER = os.environ.get('JUNTAGRICO_EMAIL_USER')
EMAIL_HOST_PASSWORD = os.environ.get('JUNTAGRICO_EMAIL_PASSWORD')
EMAIL_PORT = int(os.environ.get('JUNTAGRICO_EMAIL_PORT', '25'))
EMAIL_USE_TLS = os.environ.get('JUNTAGRICO_EMAIL_TLS', 'False') == 'True'
EMAIL_USE_SSL = os.environ.get('JUNTAGRICO_EMAIL_SSL', 'False') == 'True'

# juntagrico 2.0 bringt ein eigenes Mail-Backend (ersetzt DEFAULT_MAILER); unser Backend erweitert es um
# das Protokoll für beobachtete Adressen
EMAIL_BACKEND = 'gartenberg.mail_backend.WatchedEmailBackend'

# PickleSerializer wird ab juntagrico 2.0 / Django 5 nicht mehr unterstützt
# -> Standard-Serializer (JSON) wird verwendet

# The white list only applies if the application is executed in debug mode and
# prevents mails from being sent to other adresses
WHITELIST_EMAILS = ['info@gartenberg.ch', 'gartenberg-test@uhlme.ch']

STATIC_ROOT = os.path.join(BASE_DIR, 'static')
STATIC_URL = '/static/'

# Impersonate nur für Mitglieder der Gruppe «impersonators» (Gruppe ohne Berechtigungen anlegen)
# und nur gegenüber Konten ohne Rechte (keine Admins/Mitarbeiter, keine Koordinator:innen).
allow_impersonate = defaults.allow_group('impersonators')

IMPERSONATE = {
    'REDIRECT_URL': '/my/profile',
    # Ohne Wirkung, solange CUSTOM_ALLOW gesetzt ist (dann entscheidet allein die Gruppe). Bleibt als Absicherung:
    # fiele CUSTOM_ALLOW weg, könnte sonst jeder Staff-Benutzer andere Benutzer imitieren.
    'REQUIRE_SUPERUSER': True,
    'CUSTOM_ALLOW': 'gartenberg.settings.allow_impersonate',
    'CUSTOM_USER_QUERYSET': 'juntagrico.defaults.unprivileged_only',
}

LOGIN_REDIRECT_URL = "/"

# Wer sich mit einem Passwort anmeldet, das diese Regeln verletzt, muss es sofort ändern
AUTH_PASSWORD_VALIDATORS = defaults.password_validators

"""
    File & Storage Settings
"""
ADMIN_MEDIA_PREFIX = STATIC_URL + 'admin/'

MEDIA_ROOT = 'media'

"""
     Crispy Settings
"""
CRISPY_ALLOWED_TEMPLATE_PACKS = 'bootstrap4'  # ab crispy-forms 2.x nötig
CRISPY_TEMPLATE_PACK = 'bootstrap4'

"""
     Rich-Text-Editor (djrichtextfield, ab 2.0)
     Lädt das lokale TinyMCE für die Mail-/Admin-Textfelder.
"""
DJRICHTEXTFIELD_CONFIG = richtextfield_config(LANGUAGE_CODE, **{
    # Mails der Prozesse und ihre Vorlagen. Links bleiben, wie sie eingegeben sind: In einer Mail wären relative defekt
    'gartenberg.process_mail': {'height': 350, 'relative_urls': False, 'remove_script_host': False},
})
# Lässt genau das durch, was die Werkzeugleiste bietet
DJRICHTEXTFIELD_CONFIG['sanitizer_profiles']['gartenberg.process_mail'] = sanitize_html

"""
     juntagrico Settings
"""
ORGANISATION_NAME = "GartenBerg"
ORGANISATION_LONG_NAME = "GartenBerg"
ORGANISATION_ADDRESS = {"name": "Genossenschaft GartenBerg",
                        "street": "Girixweg",
                        "number": "40",
                        "zip": "5000",
                        "city": "Aarau",
                        "extra": "c/o Patrick Uhlmann"}
ORGANISATION_BANK_CONNECTION = {"PC": "",
                                "IBAN": "CH02 8080 8004 4102 8510 0",
                                "BIC": "",
                                "NAME": "Genossenschaft GartenBerg c/o Patrick Uhlmann, Girixweg 40, CH-5000 Aarau",
                                "ESR": ""}
SHARE_PRICE = "750"

# The business year starts with the calendar year
BUSINESS_YEAR_START = {'day': 1, 'month': 1}
# Subscriptions can be cancelled until September
BUSINESS_YEAR_CANCELATION_MONTH = 9
# Members leave at the end of the year.
MEMBERSHIP_END_MONTH = 12
# Need to cancel until september
MEMBERSHIP_END_NOTICE_PERIOD = 3
# Können Mitglieder sich selber wieder von Jobs abmelden?
ALLOW_JOB_UNSUBSCRIBE = False
# Wieviele Anteilscheine werden bei einer Anmeldung zwingend benötigt (unabhängig von der notwendigen Anzahl für ein Abo)?
REQUIRED_SHARES = 0
# Mitgliedschaft (seit juntagrico 2.1, im Anmeldeprozess der Schritt "Mitglied werden"):
# Die Beitrittserklärung verlangt keinen zusätzlichen Anteilschein und keinen Jahresbeitrag.
# Pflicht ist sie über SubscriptionType.requires_membership, das für
# Probe-Abo-Typen ausgeschaltet ist (Migration 0005). Wo sie nicht Pflicht ist (nur Probe-Abos),
# wird der Schritt gar nicht angezeigt.
MEMBERSHIP = {
    'required_shares': 0,
    'fee': 0,
    'skip_if_optional': True,
}

# Wie ein Abo-Bestandteil (SubscriptionPart) angezeigt wird, z.B. in der Liste der
# pendenten Abo-Änderungen. Der juntagrico-Standard ist nur '{bundle}' (= Name des
# Abo-Pakets), womit alle Mehl-/Kartoffel-/Käse-Bestandteile identisch aussehen.
# Mit '{type}' wird zusätzlich die bestellte Produktgrösse angezeigt,
# z.B. "Mehl Weizenmehl Ruch 1kg" statt nur "Mehl".
SUB_OVERVIEW_FORMAT = {
    'part_format': '{bundle} {type}',
}

# Name des Abo-Pakets, dessen Bestandteile je einen nachzuholenden Arbeitseinsatz bedeuten (siehe gartenberg/catch_up.py)
CATCH_UP_BUNDLE_NAME = 'Einsatz nachholen'

# Name des Depots, dessen WhatsApp-Chat abgeglichen wird (siehe gartenberg/tellidepot.py)
TELLIDEPOT_NAME = 'Aarau Telli'

# Jobarten der Ernteverteilung, deren Besetzung monatlich gemeldet wird (siehe gartenberg/reports/assignments.py), mit ihrem
# angezeigten Namen in der Datenverwaltung, ohne einen solchen mit ihrem Namen
DISTRIBUTION_JOB_TYPES = ('Abpacken', 'Leitung Abpacken', 'Verteilfahrt')

# Kontaktsync mit Brevo (siehe gartenberg/brevo). Auf Staging und im Debug-Modus bleibt die Adresse leer und Brevo damit
# abgeschaltet: Eine kopierte Datenbank samt Schlüssel darf keine echten Kontakte ändern oder löschen.
STAGING = os.environ.get('JUNTAGRICO_STAGING') == '1'
BREVO_API_KEYS = {
    'gartenberg': os.environ.get('BREVO_API_KEY_GARTENBERG', '').strip(),
    'irene': os.environ.get('BREVO_API_KEY_IRENE', '').strip(),
}
BREVO_API_URL = os.environ.get('BREVO_API_URL') or ('' if DEBUG or STAGING else 'https://api.brevo.com/v3')

# Beispielprozess für Demo und E2E-Tests (siehe gartenberg/processes/types/example.py), nicht in der Produktion
EXAMPLE_PROCESS = os.environ.get('JUNTAGRICO_EXAMPLE_PROCESS') == '1'

# Kennzahlen (siehe gartenberg/key_figures): Namen der Abokategorien und der Korbgrössen in der Datenverwaltung, die
# Korbgrössen mit ihrem Ernteanteil. Wird dort ein Name geändert, weist die Seite «Jahreskennzahlen» darauf hin.
VEGETABLE_CATEGORY_NAME = 'Gemüse'
FARM_PRODUCT_CATEGORY_NAME = 'Hofprodukte'
BASKET_SIZES = {'Ganz': '1', 'Halb': '0.5', 'Mini Korb': '0.25'}
# Frühere Preise je Abo-Typ; Schlüssel ist das letzte Jahr, in dem sie galten. Bei jeder Preisänderung die bisherigen
# Preise ergänzen, sonst ändert sich der Aboumsatz vergangener Jahre: juntagrico kennt nur den aktuellen Preis.
FORMER_SUBSCRIPTION_PRICES = {
    2023: {'Ganz': 1400, 'Halb': 900},
}

BUSINESS_REGULATIONS = 'https://gartenberg.ch/wp-content/uploads/2024/06/2024_03_21_betriebsreglement-1.pdf'
DOCUMENTS = [
    # Statt BYLAWS: juntagrico zeigt die Statuten sonst nicht schon im ersten Schritt der Anmeldung
    (('Statuten', 'die Statuten'), 'https://gartenberg.ch/wp-content/uploads/2023/02/statuten.pdf',
     'account-signup membership-signup-accept subscription'),
]
FAQ_DOC = 'https://gartenberg.ch/faq'

CONTACTS = {
    "general": "info@gartenberg.ch"
}
ORGANISATION_WEBSITE = {
    'name': "GartenBerg",
    'url': "https://www.gartenberg.ch"
}
STYLES = {'static': ['gartenberg/css/customize.css']}
SCRIPTS = {'template': 'js/statistics.html'}
FAVICON = '/static/gartenberg/img/gartenbergfavicon.ico'

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage",
    },
}

"""
     juntagrico-billing Settings
"""
# Fügt den Eintrag "Rechnungen" (/jb/user_bills) zum Benutzermenü hinzu, damit Mitglieder ihre
# eigenen Rechnungen einsehen und als PDF herunterladen können. Sichtbar sind dort nur
# veröffentlichte Rechnungen.
# Voraussetzung: In der Admin-UI muss ein juntagrico-billing "Settings"-Objekt mit
# Standard-Zahlungstyp existieren, sonst schlägt die Rechnungsseite fehl.
BILLS_USERMENU = True

# Hier könnten Emails angepasst werden.
#EMAILS = {
#    's_created': 'gartenberg_emails/member/share_created.txt',
#    'd_changed': 'gartenberg_emails/member/depot_changed.txt',
#}

# Logdatei nur verwenden, wenn sie geschrieben werden kann. Das Hosting führt z.B. `migrate`
# in einem temporären Container mit read-only Dateisystem aus; dort wird nur auf die Konsole geloggt.
LOG_FILE = os.getenv('GARTENBERG_LOG_FILE', 'gartenberg.log')
LOG_HANDLERS = ['console']
if (os.access(LOG_FILE, os.W_OK) if os.path.exists(LOG_FILE)
        else os.access(os.path.dirname(os.path.abspath(LOG_FILE)), os.W_OK)):
    LOG_HANDLERS.insert(0, 'file')

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'timestamped': {
            'format': '%(asctime)s %(levelname)s %(name)s %(message)s',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': LOG_FILE,
            'delay': True,
            'maxBytes': 1024*1024*5, # 5 MB
            'backupCount': 5,
            'formatter': 'timestamped',
        },
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'timestamped',
        },
    },
    'loggers': {
        'django': {
            'handlers': LOG_HANDLERS,
            'propagate': True,
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO')
        },
        'juntagrico.mailer': {
            'handlers': LOG_HANDLERS,
            'propagate': True,
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO')
        },
        'gartenberg': {
            'handlers': LOG_HANDLERS,
            'propagate': True,
            'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO')
        },
        # SQL-Konsole, nur bei Bedarf aktivieren (siehe docs/betrieb.md). Protokolliert jedes Statement mit Benutzer
        # (ab juntagrico-pg mit https://github.com/juntagrico/juntagrico-pg/pull/6)
        # 'juntagrico_pg': {
        #     'handlers': LOG_HANDLERS,
        #     'propagate': True,
        #     'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO')
        # },
    },
}

IMPORT_EXPORT_EXPORT_PERMISSION_CODE = 'view'

# Disable automatic depot list generation as this can be done manually since Juntagrico 1.6
DEPOT_LIST_GENERATION_DAYS = []

# DEPOT_LISTS: siehe gartenberg/depot_lists.py (oben importiert)

# Avoid sending emails on the staging environment
if STAGING:
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
