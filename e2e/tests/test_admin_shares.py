from datetime import date, timedelta

from conftest import shot
from pages.admin_shares_page import (
    BORROWED, MEMBERSHIP_YEARS, AdminMembershipPage, AdminShareChangePage, AdminShareListPage,
)


def test_borrowed_flag_in_share_lists(admin_page):
    """«Ausgeliehen» im Admin setzen, danach beide Listen nach der Spalte sortieren und filtern."""
    active = AdminShareListPage(admin_page, "/manage/share", BORROWED)
    canceled = AdminShareListPage(admin_page, "/manage/share/canceled", BORROWED)

    active.navigate()
    active_ids = list(active.values_by_id())
    canceled.navigate()
    already_canceled = next(iter(canceled.values_by_id()))
    # Die Testdaten enthalten nur einen gekündigten Anteilschein: für die Filterprüfung einen zweiten kündigen
    borrowed, to_cancel = [i for i in active_ids if i != already_canceled][:2]

    form = AdminShareChangePage(admin_page)
    for share_id in (borrowed, already_canceled):
        form.open(share_id)
        assert not form.borrowed_checkbox().is_checked()
        form.borrowed_checkbox().check()
        shot(admin_page, f"admin_shares_01_borrowed_{share_id}")
        form.save()
        assert form.borrowed_checkbox().is_checked(), "Flag nach dem Speichern nicht gesetzt"
    form.open(to_cancel)
    form.set_cancelled("01.06.2026", "31.12.2026")
    form.save()

    for name, page, expected in (("active", active, {borrowed, already_canceled}),
                                 ("canceled", canceled, {already_canceled})):
        page.navigate()
        values = page.values_by_id()
        assert {i for i, value in values.items() if value == "ja"} == expected
        assert "nein" in values.values(), "ohne nicht ausgeliehene Zeile prüft der Filter nichts"

        page.sort("ascending")
        assert list(page.values_by_id().values()) == sorted(values.values())
        page.sort("descending")
        assert list(page.values_by_id().values()) == sorted(values.values(), reverse=True)
        shot(admin_page, f"admin_shares_02_{name}_sorted")

        page.filter("ja")
        assert set(page.values_by_id()) == expected
        shot(admin_page, f"admin_shares_03_{name}_filtered")


def test_membership_years_in_share_list(admin_page):
    """«Mitgliedschaftsjahre» folgt dem Datum der Mitgliedschaft und sortiert als Zahl, auch mit leeren Zellen."""
    membership = AdminMembershipPage(admin_page)
    # 10.2 nach 9.5: als Text sortiert wäre die Reihenfolge umgekehrt
    for member, years in (("Boro Sadler", 9.5), ("Deepak Olvirsson", 10.2), ("Isabella Sundberg", None)):
        start = "" if years is None else f"{date.today() - timedelta(days=round(years * 365.25)):%d.%m.%Y}"
        membership.set_activation(member, start)
        shot(admin_page, f"admin_shares_04_membership_{member.split()[0].lower()}")

    shares = AdminShareListPage(admin_page, "/manage/share", MEMBERSHIP_YEARS)
    shares.navigate()
    values = shares.values_by_id()
    assert set(values.values()) == {"", "9.5", "10.2"}

    ascending = sorted(values.values(), key=lambda value: float(value or 0))
    shares.sort("ascending")
    assert list(shares.values_by_id().values()) == ascending
    shot(admin_page, "admin_shares_05_years_sorted")
    shares.sort("descending")
    assert list(shares.values_by_id().values()) == ascending[::-1]

    shares.filter("10.2")
    assert shares.values_by_id() == {i: value for i, value in values.items() if value == "10.2"}
    shot(admin_page, "admin_shares_06_years_filtered")
