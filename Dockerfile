FROM python:3.14
WORKDIR /opt
# Abhängigkeiten vor dem Code, damit eine Codeänderung sie nicht neu installiert
COPY ./requirements.txt /opt/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY ./gartenberg /opt/gartenberg
COPY ./manage.py /opt/manage.py
COPY ./tooling/demo-start.sh /opt/demo-start.sh
RUN chmod +x manage.py demo-start.sh \
	&& ./manage.py collectstatic
EXPOSE 8000
# Migration und Demodaten beim ersten Start (braucht die Datenbank), danach der Entwicklungsserver
CMD ["./demo-start.sh"]
