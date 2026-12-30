"""Ersatz für die Brevo-API im E2E-Stack: Listen und Kontakte lesen, mehr nicht.

Schreibende Anfragen weist er ab. Die Tests nutzen nur die Seite «Kontaktsync» und die Vorschau, beide dürfen nichts ändern.
"""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

API_KEY = "e2e-brevo-key"
LISTS = {11: "Hauptbezüger E2E", 12: "Nebenbezüger E2E", 13: "Ohne Abo E2E", 14: "Interessierte E2E", 99: "Newsletter E2E"}


def contact(pk, first_name, last_name, list_ids, blocked=False):
    return {
        "id": pk, "email": f"{first_name.lower()}@brevo-e2e.local", "listIds": list_ids, "emailBlacklisted": blocked,
        "attributes": {"VORNAME": first_name, "NACHNAME": last_name},
    }


CONTACTS = [
    contact(501, "Berta", "Blockiert", [11, 99], blocked=True),
    contact(502, "Fritz", "Frei", [12]),
    contact(503, "Olga", "Ohneliste", [], blocked=True),
]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        items = {
            "/v3/contacts/lists": ("lists", [{"id": pk, "name": name} for pk, name in LISTS.items()]),
            "/v3/contacts": ("contacts", CONTACTS),
        }.get(url.path)
        if self.headers.get("api-key") != API_KEY:
            self.answer(401, {"code": "unauthorized", "message": "Key not found"})
        elif items is None:
            self.answer(404, {"code": "document_not_found", "message": url.path})
        else:
            query = parse_qs(url.query)
            offset, limit = int(query["offset"][0]), int(query["limit"][0])
            key, entries = items
            self.answer(200, {"count": len(entries), key: entries[offset:offset + limit]})

    def refuse(self):
        self.answer(405, {"code": "method_not_allowed", "message": "Der Stub ist nur lesbar"})

    do_POST = do_PUT = do_DELETE = refuse

    def answer(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("", 8080), Handler).serve_forever()
