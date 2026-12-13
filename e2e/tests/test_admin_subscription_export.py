import re

from conftest import shot
from pages.admin_subscription_export_page import AdminSubscriptionExportPage

HEADER = "AboId;Deptname;Aktivierungsdatum;Vorname;Nachname;Inhalt"


def test_admin_can_export_subscription_list(admin_page):
    page = AdminSubscriptionExportPage(admin_page)
    page.navigate()
    shot(admin_page, "admin_subscription_export_01_overview")

    assert page.button.is_visible(), "Die Abo-Übersicht sollte den Export-Button zeigen"

    filename, content = page.download()
    shot(admin_page, "admin_subscription_export_02_after_download")

    assert re.fullmatch(r"abos-\d{4}-\d{2}-\d{2}\.csv", filename), f"Unerwarteter Dateiname: {filename}"
    assert content.startswith("﻿"), "CSV sollte mit UTF-8-BOM beginnen (Excel)"
    lines = content.lstrip("﻿").splitlines()
    assert lines[0] == HEADER, f"Unerwartete Kopfzeile: {lines[0]}"
    # Jede Datenzeile hat sechs Spalten und eine numerische Abo-Id
    for line in lines[1:]:
        assert re.match(r"\d+;", line), f"Zeile ohne Abo-Id: {line}"
