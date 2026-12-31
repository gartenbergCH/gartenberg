import io

from playwright.sync_api import Page

from pages.navigation import goto
from pypdf import PdfReader


class AdminListPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        # 2.0 moved the depot list page from /manage/list to /list
        goto(self.page, "/list")

    def generate(self, for_date: str = "2027-01-01"):
        # for_date expects ISO format (YYYY-MM-DD); widget renders as type="date"
        self.page.locator("input[name='for_date']").fill(for_date)
        # juntagrico leitet nach dem Erzeugen mit leerer Location weiter; Chromium folgt dem nicht und zeigt eine leere
        # Seite. Deshalb nur die Antwort abwarten (dann sind die Listen erzeugt) und /list selbst aufrufen.
        with self.page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/list")):
            # crispy Submit renders as <input type="submit">, which has ARIA role "button"
            self.page.get_by_role("button", name="Listen Erzeugen", exact=True).click()
        goto(self.page, "/list")

    def _generated_links(self):
        # In 2.0 generated lists render as download links (/list/<name>) in the
        # depot_lists section; not-yet-generated lists render as plain text.
        return self.page.locator("a[href*='/list/']")

    def was_successful(self) -> bool:
        return self._generated_links().count() > 0

    def download_first_generated_list(self) -> bytes:
        """Klickt auf den ersten Link und liefert den Inhalt; der Server schickt die Liste als Download."""
        with self.page.expect_download() as info:
            self._generated_links().first.click()
        with open(info.value.path(), "rb") as f:
            return f.read()

    def list_text(self, name: str) -> str:
        """Text der erzeugten Liste /list/<name> (PDF), mit der Sitzung der Seite geladen."""
        response = self.page.request.get(f"/list/{name}")
        assert response.ok, f"Liste '{name}' nicht abrufbar: HTTP {response.status}"
        reader = PdfReader(io.BytesIO(response.body()))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
