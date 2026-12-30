FROM python:3.14
WORKDIR /opt
COPY ./gartenberg /opt/gartenberg
COPY ./manage.py /opt/manage.py
COPY ./requirements.txt /opt/requirements.txt
COPY ./tooling/demo-start.sh /opt/demo-start.sh

RUN pip install --no-cache-dir -r requirements.txt \
	&& chmod +x manage.py demo-start.sh \
	&& ./manage.py collectstatic
EXPOSE 8000
# Migration und Demodaten beim ersten Start (braucht die Datenbank), danach der Entwicklungsserver
CMD ["./demo-start.sh"]
