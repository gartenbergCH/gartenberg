import re

from playwright.sync_api import Page, expect

from pages.navigation import goto, navigation


class AdminTellidepotPage:
    """Seite «Tellidepot» (/manage/depot/telli): Mitglieder mit Chatstatus und offene Austritte."""

    PATH = "/manage/depot/telli"

    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, self.PATH)

    def open_via_menu(self):
        """Über «Depots» > «Tellidepot»; das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        goto(self.page, "/")
        self.page.locator("a[href='#depotman']:visible").click()
        with navigation(self.page, url=f"**{self.PATH}"):
            self.page.locator(".menu-tellidepot:visible").click()

    def member_row(self, email: str):
        return self.page.locator("#filter-table tbody tr[data-person]").filter(has_text=email)

    def leaving_row(self, email: str):
        return self.page.locator("#tellidepot-to-remove tbody tr").filter(has_text=email)

    def expect_status(self, email: str, status: str):
        expect(self.member_row(email).locator("td[data-status]")).to_have_attribute("data-status", status)

    def confirm(self, row, label: str):
        with navigation(self.page, f"**{self.PATH}"):
            row.get_by_role("button", name=label, exact=True).click()
        expect(self.page.locator(".messages .alert")).to_contain_text(f"«{label}» vermerkt")


class AdminMemberChangePage:
    """Mitglied im Django-Admin bearbeiten."""

    def __init__(self, page: Page):
        self.page = page

    def set_mobile_phone(self, email: str, number: str):
        goto(self.page, f"/admin/juntagrico/member/?q={email}")
        with navigation(self.page, re.compile(r"/admin/juntagrico/member/\d+/change/")):
            self.page.locator("#result_list tbody tr th a").first.click()
        self.page.locator("#id_mobile_phone").fill(number)
        with navigation(self.page):
            self.page.locator("input[name='_continue']").click()
        expect(self.page.locator(".messagelist .success")).to_be_visible()
