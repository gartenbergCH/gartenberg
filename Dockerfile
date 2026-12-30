FROM python:3.15
WORKDIR /opt
COPY ./gartenberg /opt/gartenberg
COPY ./manage.py /opt/manage.py
COPY ./requirements.txt /opt/requirements.txt

ARG juntagrico_username
ARG juntagrico_email
ARG juntagrico_password
ARG juntagrico_secret_key

RUN pip install --no-cache-dir -r requirements.txt \
	&& chmod +x manage.py \
	&& ./manage.py migrate \
	&& export DJANGO_SUPERUSER_PASSWORD=$juntagrico_password \
	&& ./manage.py createsuperuser --noinput --username $juntagrico_username --email $juntagrico_email \
	&& ./manage.py create_member_for_superusers \
	# Impersonate ist auf die Gruppe «impersonators» beschränkt (siehe settings.py)
	&& ./manage.py shell -c "from django.contrib.auth.models import Group, User; User.objects.get(username='$juntagrico_username').groups.add(Group.objects.get_or_create(name='impersonators')[0])" \
	&& ./manage.py generate_testdata \
	# generate_testdata legt das Probe-Abo "Normales Abo (Probe)" nach Migration 0005 an; wie in der
	# Produktion verlangt ein Probe-Abo keine Beitrittserklärung.
	&& ./manage.py shell -c "from juntagrico.entity.subtypes import SubscriptionType; SubscriptionType.objects.filter(trial_days__gt=0).update(requires_membership=False)" \
	# Settings-Singleton, Zahlungstyp und Geschäftsjahr für juntagrico-billing; ohne
	# diese Objekte schlägt die Rechnungsseite der Mitglieder (/jb/user_bills) fehl.
	&& ./manage.py generate_billing_testdata \
	# Das Upstream-Fixture bringt 8.1% MWST und eine fremde IBAN mit. Beides mit den
	# produktionsnahen Werten von GartenBerg überschreiben (gleiche PKs, loaddata
	# aktualisiert die bestehenden Objekte); das Geschäftsjahr von oben bleibt erhalten.
	&& ./manage.py loaddata billing_testdata \
	# Paket «Einsatz nachholen» für die Seite «Nachholen» (gartenberg/catch_up.py)
	&& ./manage.py loaddata catch_up_testdata \
	# Depot «Aarau Telli» für die Seite «Tellidepot» (gartenberg/tellidepot.py)
	&& ./manage.py loaddata tellidepot_testdata \
	&& ./manage.py collectstatic
ENV JUNTAGRICO_SECRET_KEY $juntagrico_secret_key
EXPOSE 8000
CMD ["./manage.py", "runserver", "0.0.0.0:8000"]
