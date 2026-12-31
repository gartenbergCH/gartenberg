from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import Page

from pages.navigation import goto, navigation

# Dates in the jobs table are rendered by Django using TIME_ZONE = 'Europe/Zurich'.
# Using the same timezone here avoids off-by-one-day mismatches when the test runner
# is in UTC and a job's UTC time falls on "today UTC" but "tomorrow CET".
_DISPLAY_TZ = ZoneInfo('Europe/Zurich')


class JobsPage:
    def __init__(self, page: Page):
        self.page = page

    def navigate(self):
        goto(self.page, "/my/jobs")

    def future_job_hrefs(self) -> list[str]:
        """Return the hrefs of all future jobs (date > today), earliest first.

        DataTables sorts the table alphabetically by the "D d.m.Y" string, which
        is NOT chronological order — e.g. "Di 01.06.2027" (Tuesday) sorts before
        "Do 07.05.2026" (Thursday) because "Di" < "Do" lexicographically.  Relying
        on the DOM order therefore yields the wrong job when the day-of-week prefix
        differs.  Reading the dates and sorting them here is robust against any
        DataTables sort order.
        """
        today = datetime.now(tz=_DISPLAY_TZ).date()
        found = []
        rows = self.page.locator("#filter-table tbody tr")
        for i in range(rows.count()):
            row = rows.nth(i)
            cell_text = row.locator("td:first-child").inner_text().strip()
            for part in cell_text.split():
                try:
                    row_date = datetime.strptime(part, "%d.%m.%Y").date()
                except ValueError:
                    continue
                if row_date > today:
                    href = row.locator("td:nth-child(2) a").get_attribute("href")
                    if href:
                        found.append((row_date, href))
                break
        # stabil sortiert: bei gleichem Datum bleibt die Reihenfolge der Tabelle erhalten
        return [href for _, href in sorted(found, key=lambda entry: entry[0])]

    def _nearest_future_job_href(self) -> str:
        hrefs = self.future_job_hrefs()
        return hrefs[0] if hrefs else ""

    def first_job_name(self) -> str:
        href = self._nearest_future_job_href()
        return self.page.locator(f"#filter-table a[href='{href}']").inner_text()

    def click_first_job(self):
        href = self._nearest_future_job_href()
        with navigation(self.page, "**/my/jobs/**"):
            self.page.locator(f"#filter-table a[href='{href}']").click()

    def navigate_member_jobs(self):
        goto(self.page, "/my/memberjobs")
        # BusinessYearForm sets self.data['year'] = get_business_year() (e.g. 2026) when
        # no GET param is present, even if 2026 is outside the valid choices (member only
        # has assignments in 2027). An invalid choice makes is_valid() return False and
        # assignments = QuerySet.none() — the table stays empty even though data exists.
        # Fix: always pass the latest available year as an explicit GET parameter.
        year_select = self.page.locator("select[name='year']")
        if year_select.count() > 0:
            options = year_select.evaluate(
                "el => Array.from(el.options).map(o => o.value).filter(v => v)"
            )
            if options:
                goto(self.page, f"/my/memberjobs?year={max(options, key=int)}")

    def job_in_member_list(self, job_name: str) -> bool:
        # has_text sucht ohne Gross-/Kleinschreibung im Linktext (Jobtyp, z. B. "Ernten - Ernten")
        return self.page.locator("#assignments-table tbody a", has_text=job_name).count() > 0


class JobDetailPage:
    def __init__(self, page: Page):
        self.page = page

    def subscribe(self) -> bool:
        """Subscribe to the job. Returns False when the form is unavailable
        (already subscribed, job full, or past) so callers can skip assertions."""
        slots_select = self.page.locator("#job-subscribe-form select[name='slots']")
        if slots_select.count() > 0:
            slots_select.select_option("1")
        confirm_button = self.page.get_by_role("button", name="Bestätigen")
        if confirm_button.count() == 0:
            return False
        # Override window.confirm so initJob.js's confirmation dialog auto-accepts.
        # page.on("dialog") is racy in the sync API: the default (dismiss) can win.
        self.page.evaluate("window.confirm = () => true")
        # Nach der Anmeldung leitet der Server auf dieselbe Adresse zurück
        with navigation(self.page, "**/my/jobs/**"):
            confirm_button.click()
        return True

    def job_title(self) -> str:
        return self.page.locator("h3").first.inner_text()

    def occupied_slots(self) -> int:
        # Status div title attribute: "X von Y gebucht" — absent for infinite-slot jobs
        loc = self.page.locator("[title*='von'][title*='gebucht']")
        if loc.count() == 0:
            return -1  # infinite-slot job; caller should skip slot assertions
        title = loc.first.get_attribute("title") or ""
        try:
            return int(title.split()[0])
        except (ValueError, IndexError):
            return -1
