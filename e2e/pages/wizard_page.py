from playwright.sync_api import Page

from pages.navigation import arrived, goto, navigation


class SignupWizardPage:
    """Anmelde- und Abo-Wizard.

    Nur in einem anonymen Kontext verwenden, nie mit admin_page oder member_page: /my/signup/ meldet
    angemeldete Benutzer ab. Die Seite lädt fehlerfrei, erst der nächste Test mit dieser Sitzung scheitert.

    Welche Schritte erscheinen, entscheidet juntagrico zur Laufzeit. Den Schritt "Extras" gibt es nur mit
    einem Zusatzabo-Typ, die Testdaten enthalten keinen.
    """

    def __init__(self, page: Page):
        self.page = page

    def fill_personal_data(self, email: str, last_name: str = "WizardTest"):
        goto(self.page, "/my/signup/")
        self.page.get_by_label("Nachname").fill(last_name)
        self.page.get_by_label("Vorname").fill("E2E")
        self.page.get_by_label("Strasse/Nr.").fill("Teststrasse 1")
        self.page.get_by_label("PLZ").fill("5000")
        self.page.get_by_label("Ort").fill("Aarau")
        self.page.get_by_label("Telefonnummer").fill("079 000 00 00")
        self.page.get_by_label("E-Mail-Adresse").fill(email)
        self.page.get_by_label("Geburtstag").fill("01.01.1990")
        self.page.locator("input[name='agb']").check(force=True)
        # Submit by stable crispy-forms id, not the button label: juntagrico relabeled
        # this button ("Anmelden" -> "Weiter" in 2.0.8); the id "submit-id-submit" is constant.
        with navigation(self.page):
            self.page.locator("#submit-id-submit").click()

    def select_first_subscription_type(self):
        arrived(self.page, "**/subscription/create/parts/")
        self.page.locator(".btn-increment").first.click()
        self.page.get_by_role("button", name="Weiter").click()

    def select_trial_subscription_type(self):
        """Setzt die Anzahl des ersten Probe-Abo-Typs auf 1 (Karte mit Badge "Probe")."""
        arrived(self.page, "**/subscription/create/parts/")
        card = self.page.locator(".sub-type-container").filter(
            has=self.page.locator(".badge", has_text="Probe")
        ).first
        card.locator(".btn-increment").click()
        self.page.get_by_role("button", name="Weiter").click()

    def select_first_depot(self):
        arrived(self.page, "**/subscription/create/depot/")
        # index=0 works here: the depot field has no blank option (not null=True)
        self.page.locator("select[name='depot']").select_option(index=0)
        self.page.get_by_role("button", name="Weiter").click()
        arrived(self.page, "**/subscription/create/start/")

    def fill_start_date(self, start_date: str = "01.01.2027"):
        self.page.locator("input[name='start_date']").fill(start_date)
        with navigation(self.page, "**/subscription/create/comembers/"):
            self.page.get_by_role("button", name="Weiter").click()

    def add_co_member(self, first_name: str, last_name: str, email: str):
        self.page.locator("input[name='first_name']").fill(first_name)
        self.page.locator("input[name='last_name']").fill(last_name)
        self.page.locator("input[name='email']").fill(email)
        with navigation(self.page):
            self.page.locator("#submit-id-submit").click()

    def finish_co_members(self):
        # "?next": ohne Mitbezüger/innen "Ohne … fortfahren", mit ihnen "Fertig"
        self.page.locator("a[href='?next']").first.click()

    def confirm_membership(self):
        arrived(self.page, "**/subscription/create/membership/")
        self.page.locator("input[name='membership']").check(force=True)
        self.page.locator("#submit-id-submit").click()

    def order_shares(self, amount: int):
        arrived(self.page, "**/subscription/create/shares/")
        for _ in range(amount):
            self.page.locator(".btn-increment").first.click()
        self.page.get_by_role("button", name="Weiter").click()

    def wait_for_summary(self):
        arrived(self.page, "**/subscription/create/summary/")

    def place_order(self):
        with navigation(self.page, "**/signup/welcome**"):
            self.page.get_by_role("button", name="Verbindlich bestellen").click()

    def is_on_start_date_step(self) -> bool:
        return "/subscription/create/start/" in self.page.url

    def abort(self):
        goto(self.page, "/subscription/create/cancel/")
