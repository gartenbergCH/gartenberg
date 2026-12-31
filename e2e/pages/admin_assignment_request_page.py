from playwright.sync_api import Page

from pages.navigation import goto, navigation


class AdminAssignmentRequestPage:
    """Sicht der/des Einsatzverantwortlichen auf gemeldete Einsätze."""

    def __init__(self, page: Page):
        self.page = page

    def navigate_open_requests(self):
        goto(self.page, "/ar/assignment/list")

    def navigate_archive(self):
        goto(self.page, "/ar/assignment/archive")

    def _data_row(self, description: str):
        """Pro Anfrage rendert die Liste zwei <tr>: die Datenzeile und darunter eine Zeile
        mit der Beschreibung. CSS kennt keinen Vorgänger-Selektor, deshalb per XPath von
        der (eindeutigen) Beschreibung auf die zugehörige Datenzeile zurückgehen."""
        return self.page.locator(
            "xpath=//tr[contains(@class, 'ar-assignment-request-description')]"
            f'[contains(., "{description}")]/preceding-sibling::tr[1]'
        )

    def lists_request(self, description: str) -> bool:
        return self._data_row(description).count() > 0

    def open_response_form(self, description: str):
        link = self._data_row(description).locator("a[href*='/ar/assignment/respond/']")
        link.wait_for(state="visible", timeout=10000)
        with navigation(self.page, "**/ar/assignment/respond/**"):
            link.click()

    def respond(self, response_text: str, decision: str):
        """decision ist die Beschriftung des Submit-Buttons: 'Bestätigen', 'Ablehnen'
        oder 'Nur Antwort senden'."""
        self.page.locator("textarea[name='response']").fill(response_text)
        with navigation(self.page, "**/ar/assignment/list**"):
            self.page.get_by_role("button", name=decision, exact=True).click()

    def status_of(self, description: str) -> str:
        # Spalten: Einsatz vom | Von | Abgesprochen mit | Status
        return self._data_row(description).locator("td").nth(3).inner_text().strip()

    def has_assignment_link(self, description: str) -> bool:
        """Bei einer bestätigten Anfrage verlinkt der Status auf den Einsatz, über den die
        Anrechnung läuft — der Beleg dafür, dass die Anrechnung tatsächlich entstanden ist."""
        return self._data_row(description).locator("td a[href*='/my/jobs/']").count() > 0
