"""Kennzahlenseiten. Die Zählregeln prüft gartenberg/tests/test_key_figures.py; hier geht es um Bedienung und darum,
dass Chart.js auch nach einem Update richtig zeichnet (Aktualisierung durch Dependabot)."""
from datetime import date, timedelta

from conftest import shot
from pages.admin_key_figures_page import AdminKeyFiguresPage


def _number(text: str) -> float | None:
    return None if text == "–" else float(text.replace("’", "").removesuffix(" CHF").removesuffix("%"))


def _assert_drawn(chart: dict | None, title: str):
    assert chart is not None, f"«{title}»: Chart.js hat kein Diagramm gezeichnet"
    assert chart["type"] == "line" and chart["drawn"], f"«{title}»: Zeichenfläche ist leer"
    assert max(chart["offsets"]) < 0.5, f"«{title}»: Punkte liegen nicht auf ihrem Wert"
    assert len(set(chart["styles"])) == len(chart["series"]), f"«{title}»: Linien sind nicht unterscheidbar"


def test_jahreskennzahlen(admin_page):
    """Jedes Diagramm zeigt die Werte seiner Tabelle, mit richtiger Achse, Legende und Zwischenstand."""
    page = AdminKeyFiguresPage(admin_page)
    page.open_via_menu("Jahreskennzahlen")
    assert page.title() == "Jahreskennzahlen" and page.menu_is_open()
    shot(admin_page, "admin_key_figures_01_yearly")

    assert page.figures().count() >= 12
    for figure in page.figures().all():
        title = figure.locator(".card-title").inner_text()
        years, rows = page.yearly_table(figure)
        chart = page.chart(figure)
        _assert_drawn(chart, title)

        assert years[-1] == str(date.today().year)
        assert chart["labels"] == years, title
        assert {s["label"]: s["values"] for s in chart["series"]} == {
            label: [_number(text) for text in texts] for label, texts in rows.items()}, title
        assert chart["legend"] == (list(rows) if len(rows) > 1 else []), title
        assert chart["axis"]["min"] == 0, title
        if "Prozent" in title:
            assert (chart["axis"]["max"], chart["axis"]["first"], chart["axis"]["last"]) == (100, "0%", "100%")
        # Der Zwischenstand ist ein hohler Punkt, die Linie dorthin gestrichelt
        assert set(chart["lastPointFill"]) == {"#fff"}, title
        for series, dashed in zip(chart["series"], chart["dashed"], strict=True):
            if None not in series["values"][-2:] and len(years) > 1:
                assert dashed == [[len(years) - 2, len(years) - 1]], f"{title}: {series['label']}"

    members = page.figure("Genossenschafter")
    years, rows = page.yearly_table(members)
    assert len(years) > 2 and any(_number(text) for text in rows["Genossenschafter"])
    assert page.tooltip(members, 0) == [f"Genossenschafter: {rows['Genossenschafter'][0]}"]
    assert page.tooltip(members, len(years) - 1) == [f"Genossenschafter: {rows['Genossenschafter'][-1]} (Zwischenstand)"]
    shot(admin_page, "admin_key_figures_02_tooltip")

    page.figure("Aboveränderungen").locator("summary").click()
    assert page.figure("Aboveränderungen").locator("dt:visible").count() == 3
    assert page.problems == []


def test_verlauf(admin_page):
    """Aboverlauf und Anteilscheinverlauf: Schnellwahl und eigener Zeitraum, Diagramm und Tabelle stimmen überein."""
    page = AdminKeyFiguresPage(admin_page)

    def check(resolution: str):
        assert resolution in page.resolution()
        rows = page.history_table()
        chart = page.chart(page.figures())
        _assert_drawn(chart, page.title())
        assert chart["labels"] == [day for day, _ in rows]
        values = [float(value) for _, value in rows]
        assert chart["series"][0]["values"] == values
        assert chart["legend"] == [] and chart["dashed"] == [[]]
        low, high = chart["axis"]["min"], chart["axis"]["max"]
        assert low % 100 == high % 100 == 0 and high - low >= 100
        assert low <= min(values) and max(values) <= high
        assert (chart["axis"]["first"], chart["axis"]["last"]) == (str(low), str(high))
        return rows

    today = date.today()
    for number, entry in enumerate(("Aboverlauf", "Anteilscheinverlauf")):
        page.open_via_menu(entry)
        assert page.title() == entry and page.menu_is_open()
        assert page.active_preset() == "Letzte 30 Tage"
        rows = check("Tageswerte, 30 Werte")
        assert rows[-1][0] == today.strftime("%d.%m.%Y") and float(rows[-1][1]) > 0
        shot(admin_page, f"admin_key_figures_{3 + number * 2:02}_{entry.lower()}")

        page.choose_preset("Gesamter Zeitraum")
        assert page.active_preset() == "Gesamter Zeitraum"
        rows = check("Monatswerte")
        shot(admin_page, f"admin_key_figures_{4 + number * 2:02}_{entry.lower()}_gesamt")

    assert page.tooltip(page.figures(), len(rows) - 1) == [f"Aktive Anteilscheine: {rows[-1][1]}"]
    start = today - timedelta(days=200)
    page.choose_period(start.isoformat(), today.isoformat())
    assert page.active_preset_count() == 0
    check("Wochenwerte")
    assert page.problems == []
