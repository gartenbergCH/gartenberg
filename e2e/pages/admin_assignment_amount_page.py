import re

from playwright.sync_api import Page

from pages.admin_jobs_page import AdminJobsPage

AMOUNT_ERROR = "Der Wert muss grösser als 0 und höchstens 10 sein."


class AdminJobAssignmentsPage(AdminJobsPage):
    """Zuweisungs-Inline («Einsätze») in der Admin-Maske eines wiederkehrenden Jobs."""

    PREFIX = "assignment_set"

    def __init__(self, page: Page):
        super().__init__(page)

    def first_member_id(self) -> str:
        self.page.goto("/admin/juntagrico/member/")
        self.page.wait_for_load_state("networkidle")
        href = self.page.locator("#result_list tbody tr th a").first.get_attribute("href")
        return href.rstrip("/").split("/")[-2]

    def member_id(self, email: str) -> str:
        self.page.goto(f"/admin/juntagrico/member/?q={email}")
        href = self.page.locator("#result_list tbody tr th a").first.get_attribute("href")
        return re.search(r"/member/(\d+)/change/", href).group(1)

    def save_and_continue(self):
        # initJob.js fragt beim Absenden per window.confirm nach (siehe JobDetailPage.subscribe)
        self.page.evaluate("window.confirm = () => true")
        self.page.get_by_role("button", name="Sichern und weiter bearbeiten").click()
        self.page.wait_for_load_state("networkidle")

    def fill_assignment(self, row: int, member_id: str, amount: str):
        self.page.locator(f"input[name='{self.PREFIX}-{row}-member']").fill(member_id)
        self.page.locator(f"input[name='{self.PREFIX}-{row}-amount']").fill(amount)

    def set_amount(self, row: int, amount: str):
        self.page.locator(f"input[name='{self.PREFIX}-{row}-amount']").fill(amount)

    def amount(self, row: int) -> str:
        return self.page.locator(f"input[name='{self.PREFIX}-{row}-amount']").input_value()

    def amount_errors(self) -> list[str]:
        return [t.strip() for t in self.page.locator(f"#{self.PREFIX}-group .errorlist li").all_inner_texts()]

    def has_error_note(self) -> bool:
        return self.page.locator(".errornote").count() > 0

    def has_success_message(self) -> bool:
        return self.page.locator(".messagelist .success").count() > 0
