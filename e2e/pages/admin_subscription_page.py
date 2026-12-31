import re

from playwright.sync_api import Page, expect

from pages.navigation import goto, navigation


class AdminMemberPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/manage/member/active")

    def member_row_count(self) -> int:
        return self.page.locator("#filter-table tbody tr").count()

    def contains_member(self, name: str) -> bool:
        return self.page.locator("#filter-table tbody").get_by_text(name).count() > 0

    def has_admin_edit_links(self) -> bool:
        return self.page.locator("#filter-table a[href*='/admin/juntagrico/member/']").count() > 0


class AdminSubscriptionRecentPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/manage/subscription/recent")

    def change_row_count(self) -> int:
        return self.page.locator("#filter-table tbody tr").count()

    def has_change_type(self, change_type: str) -> bool:
        return self.page.locator("#filter-table tbody").get_by_text(change_type).count() > 0

    def tbody_text(self) -> str:
        return self.page.locator("#filter-table tbody").inner_text()


class AdminSubscriptionPendingPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/manage/subscription/pending")

    def pending_row_count(self) -> int:
        return self.page.locator("#filter-table tbody tr").count()

    def tbody_text(self) -> str:
        return self.page.locator("#filter-table tbody").inner_text()


class AdminSubscriptionChangePage:
    """Abo im Django-Admin bearbeiten (/admin/juntagrico/subscription/<id>/change/)."""

    def __init__(self, page: Page):
        self.page = page

    def open_for_member(self, last_name: str):
        goto(self.page, f"/admin/juntagrico/subscription/?q={last_name}")
        # Django hängt ?_changelist_filters=... an, deshalb Regex statt Glob
        with navigation(self.page, re.compile(r"/admin/juntagrico/subscription/\d+/change/")):
            self.page.locator("#result_list tbody tr th a").first.click()

    def set_depot(self, name: str):
        # Autocomplete-Feld: enthält nur die gewählte Option, die übrigen lädt die Suche nach
        self.page.locator(".field-depot .select2-selection--single").click()
        self.page.locator(".select2-search__field").fill(name)
        option = self.page.locator(".select2-results__option:not(.loading-results):not(.select2-results__message)")
        expect(option).to_have_count(1, timeout=10000)
        expect(option).to_contain_text(name)
        option.click()
        self.save_and_continue()

    def add_absence(self, start: str, end: str):
        """Absenz (Abo-Unterbruch) über das Inline "Absenzen" erfassen; Datum im Format TT.MM.JJJJ."""
        group = self.page.locator("#absences-group")
        group.locator(".add-row a").click()
        # die neue Zeile ist die letzte; die leere Vorlage (__prefix__) ausklammern
        group.locator("input[name$='-start_date']:not([name*='__prefix__'])").last.fill(start)
        group.locator("input[name$='-end_date']:not([name*='__prefix__'])").last.fill(end)
        self.save_and_continue()

    def remove_absences(self):
        boxes = self.page.locator("#absences-group input[name$='-DELETE']")
        for i in range(boxes.count()):
            boxes.nth(i).check()
        self.save_and_continue()

    def save_and_continue(self):
        with navigation(self.page):
            self.page.locator("input[name='_continue']").click()

    def errors(self) -> list:
        return self.page.locator(".errornote, .errorlist").all_text_contents()

    def was_saved(self) -> bool:
        return self.page.locator(".messagelist .success").count() > 0
