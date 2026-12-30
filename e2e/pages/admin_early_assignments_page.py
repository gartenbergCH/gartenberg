from playwright.sync_api import Page


class AdminEarlyAssignmentsPage:
    """Seite «Verfrühte Arbeitseinsätze» (/manage/assignments/early)."""

    PATH = "/manage/assignments/early"

    def __init__(self, page: Page):
        self.page = page

    def open_via_menu(self):
        """Über «Arbeitseinsätze» > «Verfrüht»; das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        self.page.goto("/manage/assignments")
        with self.page.expect_navigation(url=f"**{self.PATH}"):
            self.page.locator(".menu-early-assignments:visible").first.click()
        self.page.wait_for_load_state("networkidle")

    def open_rows(self, email: str, date: str):
        """Offene Einsätze einer Person an einem Tag (TT.MM.JJJJ)."""
        return (self.page.locator("#filter-table tbody tr[data-assignment-id]:has(td[data-status='open'])")
                .filter(has_text=email).filter(has_text=date))

    def row(self, assignment_id: str):
        return self.page.locator(f"#filter-table tbody tr[data-assignment-id='{assignment_id}']")

    def confirm(self, row):
        with self.page.expect_response(
            lambda r: r.url.endswith(self.PATH) and r.request.method == "GET" and r.status == 200
        ):
            row.get_by_role("button", name="Nachtrag bestätigen", exact=True).click()
        self.page.wait_for_load_state("networkidle")
