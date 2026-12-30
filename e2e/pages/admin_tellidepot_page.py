import re

from playwright.sync_api import Page, expect


class AdminTellidepotPage:
    """Seite «Tellidepot» (/manage/depot/telli): Mitglieder mit Chatstatus und offene Austritte."""

    PATH = "/manage/depot/telli"

    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        self.page.goto(self.PATH)
        self.page.wait_for_load_state("networkidle")

    def open_via_menu(self):
        """Über «Depots» > «Tellidepot»; das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        self.page.goto("/")
        self.page.locator("a[href='#depotman']:visible").click()
        with self.page.expect_navigation(url=f"**{self.PATH}"):
            self.page.locator(".menu-tellidepot:visible").click()
        self.page.wait_for_load_state("networkidle")

    def member_row(self, email: str):
        return self.page.locator("#filter-table tbody tr[data-person]").filter(has_text=email)

    def leaving_row(self, email: str):
        return self.page.locator("#tellidepot-to-remove tbody tr").filter(has_text=email)

    def expect_status(self, email: str, status: str):
        expect(self.member_row(email).locator("td[data-status]")).to_have_attribute("data-status", status)

    def confirm(self, row, label: str):
        with self.page.expect_response(
            lambda r: r.url.endswith(self.PATH) and r.request.method == "GET" and r.status == 200
        ):
            row.get_by_role("button", name=label, exact=True).click()
        self.page.wait_for_load_state("networkidle")
        expect(self.page.locator(".messages .alert")).to_contain_text(f"«{label}» vermerkt")


class AdminMemberChangePage:
    """Mitglied im Django-Admin bearbeiten."""

    def __init__(self, page: Page):
        self.page = page

    def set_mobile_phone(self, email: str, number: str):
        self.page.goto(f"/admin/juntagrico/member/?q={email}")
        self.page.locator("#result_list tbody tr th a").first.click()
        self.page.wait_for_url(re.compile(r"/admin/juntagrico/member/\d+/change/"))
        self.page.locator("#id_mobile_phone").fill(number)
        with self.page.expect_navigation():
            self.page.locator("input[name='_continue']").click()
        expect(self.page.locator(".messagelist .success")).to_be_visible()
