#!/usr/bin/env bash
# Startbefehl des Images (Dockerfile) für `demo` und `e2e`: legt in einer leeren Datenbank Schema, Benutzer
# (DJANGO_SUPERUSER_*) und Demodaten an und startet dann den Entwicklungsserver.
set -euo pipefail

./manage.py migrate --noinput

if ./manage.py shell -c "import sys; from django.contrib.auth.models import User; sys.exit(User.objects.filter(is_superuser=True).exists())"; then
  ./manage.py createsuperuser --noinput
  ./manage.py create_member_for_superusers
  # Impersonate ist auf die Gruppe «impersonators» beschränkt (siehe settings.py)
  ./manage.py shell -c "from django.contrib.auth.models import Group, User; User.objects.get(is_superuser=True).groups.add(Group.objects.get_or_create(name='impersonators')[0])"
  ./manage.py generate_testdata
  # generate_testdata legt das Probe-Abo "Normales Abo (Probe)" nach Migration 0005 an; wie in der
  # Produktion verlangt ein Probe-Abo keine Beitrittserklärung.
  ./manage.py shell -c "from juntagrico.entity.subtypes import SubscriptionType; SubscriptionType.objects.filter(trial_days__gt=0).update(requires_membership=False)"
  # Settings-Singleton, Zahlungstyp und Geschäftsjahr für juntagrico-billing; ohne
  # diese Objekte schlägt die Rechnungsseite der Mitglieder (/jb/user_bills) fehl.
  ./manage.py generate_billing_testdata
  # billing_testdata: Das Upstream-Fixture bringt 8.1% MWST und eine fremde IBAN mit. Beides mit den
  # produktionsnahen Werten von GartenBerg überschreiben (gleiche PKs, loaddata aktualisiert die
  # bestehenden Objekte); das Geschäftsjahr von oben bleibt erhalten.
  # catch_up_testdata: Paket «Einsatz nachholen» für die Seite «Nachholen» (gartenberg/catch_up.py)
  # tellidepot_testdata: Depot «Aarau Telli» für die Seite «Tellidepot» (gartenberg/tellidepot.py)
  ./manage.py loaddata billing_testdata catch_up_testdata tellidepot_testdata
  # Beispielprozess (gartenberg/processes/types/example.py): Mitglieder, zu denen die stündliche Aufgabe einen Prozess
  # startet, und die Gruppe «Prozesse» mit beiden Berechtigungen. Auch der Superuser sieht die Prozesse nur dank ihr.
  ./manage.py shell <<'PYTHON'
from django.contrib.auth.models import Group, Permission, User
from juntagrico.entity.member import Member
from gartenberg.processes.types.example import SENT, WISH

for first_name, mobile_phone, notes in (('Pia', '079 555 01 01', WISH), ('Rolf', '', f'{WISH}, {SENT}')):
    Member.objects.create(
        first_name=first_name, last_name='Beispiel', email=f'{first_name.lower()}.beispiel@example.com',
        addr_street='Hofweg 1', addr_zipcode='5000', addr_location='Aarau', phone='062 555 01 01',
        mobile_phone=mobile_phone, notes=notes, confirmed=True, reachable_by_email=False)
group = Group.objects.create(name='Prozesse')
group.permissions.set(Permission.objects.filter(codename__in=['manage_processes', 'receive_unassigned_processes']))
User.objects.get(is_superuser=True).groups.add(group)
PYTHON
fi

exec ./manage.py runserver 0.0.0.0:8000
