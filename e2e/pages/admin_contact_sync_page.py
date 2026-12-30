import re

from playwright.sync_api import Page, expect


class AdminContactSyncPage:
    """Seite «Kontaktsync» (/manage/contact-sync): blockierte Kontakte bei Brevo."""

    PATH = "/manage/contact-sync"

    def __init__(self, page: Page):
        self.page = page

    def open_via_menu(self):
        """Das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        self.page.goto("/")
        with self.page.expect_navigation(url=f"**{self.PATH}"):
            self.page.locator(".menu-contact-sync:visible").click()
        self.page.wait_for_load_state("networkidle")

    @property
    def not_set_up_hint(self):
        return self.page.locator("#contact-sync-not-set-up")

    @property
    def count(self):
        return self.page.locator("#contact-sync-count")

    @property
    def rows(self):
        return self.page.locator("#filter-table tbody tr[data-contact]")


class AdminBrevoAccountPage:
    """Brevo-Konto in der Datenverwaltung."""

    LIST_PATH = "/admin/gartenberg/brevoaccount/"

    def __init__(self, page: Page):
        self.page = page

    def add(self, account: str, **lists: int):
        """`lists`: Feldname → Nummer der Liste."""
        self.page.goto(f"{self.LIST_PATH}add/")
        self.page.locator("#id_account").select_option(label=account)
        for field, number in lists.items():
            self.page.locator(f"#id_{field}").fill(str(number))
        with self.page.expect_navigation():
            self.page.locator("input[name='_save']").click()
        expect(self.page.locator(".messagelist .success")).to_be_visible()

    def remove(self, account: str):
        """Löscht das Konto, falls es erfasst ist."""
        self.page.goto(self.LIST_PATH)
        link = self.page.locator("#result_list tbody tr th a").filter(has_text=account)
        if link.count() == 0:
            return
        with self.page.expect_navigation():
            link.click()
        with self.page.expect_navigation():
            self.page.locator(".deletelink").click()
        with self.page.expect_navigation():
            self.page.locator("#content form input[type='submit']").click()
        expect(self.page.locator(".messagelist .success")).to_be_visible()


class AdminJobRunPage:
    """Aufgabenläufe in der Datenverwaltung mit den Knöpfen zum Starten."""

    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto("/admin/gartenberg/jobrun/")

    def start(self, job: str, button: str):
        """Startet die Aufgabe; der Server führt sofort zum neuen Lauf, der im Hintergrund weiterläuft."""
        with self.page.expect_navigation(url=re.compile(r"/admin/gartenberg/jobrun/\d+/change/")):
            self.page.locator(f"tr[data-job='{job}']").get_by_role("button", name=button, exact=True).click()

    def field(self, name: str):
        return self.page.locator(f".field-{name} .readonly")

    def wait_until_finished(self, attempts: int = 30):
        """Die Seite aktualisiert sich nicht von selbst, darum neu laden, bis der Lauf zu Ende ist."""
        for _ in range(attempts):
            if self.field("status").inner_text().strip() != "läuft":
                return
            self.page.wait_for_timeout(500)
            self.page.reload()
        raise AssertionError("Der Lauf steht immer noch auf «läuft».")
