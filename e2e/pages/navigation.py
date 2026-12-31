"""Seitenwechsel: warten, bis die Seite bedienbar ist.

Nicht `wait_for_load_state("networkidle")` verwenden: Es kostet jedes Mal mindestens 0,5 s und sagt nichts darüber aus,
ob die Seite bereit ist. Nach einem Klick kann es zudem noch die alte Seite meinen.
"""
from contextlib import contextmanager

from playwright.sync_api import Page, Response

# juntagrico richtet Tabellen, Zahlenfelder und Klick-Handler in $(function () {...}) ein. jQuery führt diese Funktionen
# per setTimeout aus, also möglicherweise erst nach dem load-Ereignis. Sie laufen in der Reihenfolge der Anmeldung; eine
# zuletzt angemeldete Funktion kommt deshalb nach allen anderen. Die Datenverwaltung hat ein eigenes jQuery.
_PAGE_SCRIPTS_DONE = """() => Promise.all(
    [window.jQuery, window.django && window.django.jQuery]
        .filter(Boolean)
        .map(jQuery => new Promise(resolve => jQuery(() => resolve())))
).then(() => true)"""


def goto(page: Page, url: str) -> Response | None:
    """Seite aufrufen und warten, bis ihre Skripte gelaufen sind."""
    response = page.goto(url)
    page.evaluate(_PAGE_SCRIPTS_DONE)
    return response


@contextmanager
def navigation(page: Page, url=None):
    """Um eine Aktion legen, die die Seite wechselt (Link, Formular), und auf die neue Seite warten.

    Weiterleitungen (POST → 302 → GET) zählen als ein Seitenwechsel; `url` ist die Adresse, auf der er endet.
    """
    with page.expect_navigation(url=url) as info:
        yield
    response = info.value
    assert response is None or response.ok, f"{response.url}: HTTP {response.status}"
    page.evaluate(_PAGE_SCRIPTS_DONE)


def arrived(page: Page, url) -> None:
    """Warten, bis eine früher ausgelöste Navigation auf `url` angekommen ist (Schritte der Anmeldung)."""
    page.wait_for_url(url)
    page.evaluate(_PAGE_SCRIPTS_DONE)
