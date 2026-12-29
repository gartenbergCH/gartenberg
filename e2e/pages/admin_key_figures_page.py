from playwright.sync_api import Page

# Liest das gezeichnete Ergebnis aus Chart.js statt der übergebenen Optionen: Unbekannte Optionen ignoriert Chart.js
# stillschweigend, ein Fehler zeigt sich nur an Achse, Punkten, Legende und Linien.
_READ_CHART = """canvas => {
    const chart = window.Chart && Chart.getChart ? Chart.getChart(canvas) : null;
    if (!chart) return null;
    const y = chart.scales.y;
    const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
    const metas = chart.data.datasets.map((_, i) => chart.getDatasetMeta(i));
    return {
        type: chart.config.type,
        labels: chart.data.labels.map(String),
        series: chart.data.datasets.map(d => ({label: d.label, values: d.data})),
        drawn: pixels.some((value, i) => i % 4 === 3 && value > 0),
        axis: {min: y.min, max: y.max, first: y.ticks[0].label, last: y.ticks[y.ticks.length - 1].label},
        legend: chart.legend && chart.legend.options.display ? chart.legend.legendItems.map(item => item.text) : [],
        // Lage jedes Punkts gegenüber der Stelle, an der sein Wert auf der Achse liegt
        offsets: metas.flatMap((meta, i) => meta.data.map((point, j) => {
            const value = chart.data.datasets[i].data[j];
            return value === null ? 0 : Math.abs(point.y - y.getPixelForValue(value));
        })),
        styles: metas.map(meta => meta.dataset.options.borderColor + ' ' + meta.data[0].options.pointStyle),
        dashed: metas.map(meta => meta.dataset.segments.filter(s => s.style && (s.style.borderDash || []).length)
            .map(s => [s.start, s.end])),
        lastPointFill: metas.map(meta => meta.data[meta.data.length - 1].options.backgroundColor),
        height: canvas.clientHeight,
    };
}"""

_POINT_POSITION = """(canvas, index) => {
    const point = Chart.getChart(canvas).getDatasetMeta(0).data[index];
    return {x: point.x, y: point.y};
}"""

_TOOLTIP = """canvas => {
    const tooltip = Chart.getChart(canvas).tooltip;
    return tooltip.opacity > 0 ? tooltip.body.flatMap(item => item.lines) : [];
}"""


class AdminKeyFiguresPage:
    """«Kennzahlen» mit den Seiten «Jahreskennzahlen», «Aboverlauf» und «Anteilscheinverlauf»."""

    def __init__(self, page: Page):
        self.page = page
        self.problems: list[str] = []
        page.on("console", self._on_console)
        page.on("pageerror", lambda error: self.problems.append(str(error)))

    def _on_console(self, message):
        # Diese Meldung betrifft nur den Teststack: Er läuft über HTTP unter einem anderen Namen als localhost
        if message.type in ("error", "warning") and "Cross-Origin-Opener-Policy header has been ignored" not in message.text:
            self.problems.append(message.text)

    def open_via_menu(self, entry: str):
        """Über «Kennzahlen» > Eintrag; das Menü ist doppelt vorhanden, nur eines ist sichtbar."""
        link = self.page.locator(".subadmin-menu a:visible", has_text=entry)
        if not link.count():
            self.page.goto("/")
            self.page.locator("a[href='#keyfigures']:visible").click()
        with self.page.expect_navigation(url="**/manage/key-figures/**"):
            link.first.click()
        self.page.wait_for_load_state("networkidle")

    def menu_is_open(self) -> bool:
        return self.page.locator("#keyfigures.show a:visible").count() == 3

    def title(self) -> str:
        return self.page.locator("h3").first.inner_text().strip()

    def figures(self):
        return self.page.locator(".key-figure")

    def figure(self, title: str):
        """Karte der Jahreskennzahlen mit genau diesem Titel."""
        return self.page.locator(".key-figure", has=self.page.get_by_role("heading", name=title, exact=True))

    @staticmethod
    def chart(figure) -> dict | None:
        """Gezeichnetes Diagramm; None, wenn Chart.js nichts gezeichnet hat."""
        return figure.locator("canvas").evaluate(_READ_CHART)

    @staticmethod
    def yearly_table(figure) -> tuple[list[str], dict[str, list[str]]]:
        """Jahre (ohne Stern) und Texte je Kennzahl."""
        header, *rows = figure.locator("table").evaluate(
            "table => [...table.rows].map(row => [...row.cells].map(cell => cell.textContent.trim()))")
        return [year.rstrip("*") for year in header[1:]], {row[0]: row[1:] for row in rows}

    def history_table(self) -> list[list[str]]:
        """Datum und Wert, älteste zuerst."""
        return self.page.locator(".key-figure-history tbody").evaluate(
            "body => [...body.rows].map(row => [...row.cells].map(cell => cell.textContent.trim()))")[::-1]

    def tooltip(self, figure, index: int) -> list[str]:
        """Zeilen des Tooltips über dem Punkt der ersten Linie."""
        canvas = figure.locator("canvas")
        canvas.scroll_into_view_if_needed()
        canvas.hover(position=canvas.evaluate(_POINT_POSITION, index))
        self.page.wait_for_timeout(100)
        return canvas.evaluate(_TOOLTIP)

    def choose_preset(self, label: str):
        with self.page.expect_navigation():
            self.page.locator("#key-figures-presets a", has_text=label).click()
        self.page.wait_for_load_state("networkidle")

    def active_preset(self) -> str:
        return self.page.locator("#key-figures-presets a.active").inner_text().strip()

    def active_preset_count(self) -> int:
        return self.page.locator("#key-figures-presets a.active").count()

    def choose_period(self, start: str, end: str):
        self.page.locator("#period-start").fill(start)
        self.page.locator("#period-end").fill(end)
        with self.page.expect_navigation():
            self.page.locator("#key-figures-period button[type=submit]").click()
        self.page.wait_for_load_state("networkidle")

    def resolution(self) -> str:
        return self.page.locator("#key-figures-resolution").inner_text()
