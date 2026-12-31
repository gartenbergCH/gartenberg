"""
Runs LAST (filename prefix test_z_) because Juntagrico's change_password view
does not call update_session_auth_hash().  Django therefore invalidates the
member's session on the next request after the password is saved.  Any test
that runs after this one with the shared member_context would find itself
logged out.
"""
from conftest import MEMBER_CREDENTIALS, MEMBER_EMAIL, new_context, shot
from pages.navigation import goto, navigation
from pages.password_page import PasswordPage


def test_change_password(member_page):
    pwd = PasswordPage(member_page)
    pwd.navigate()
    shot(member_page, "password_01_form")

    pwd.change_password(MEMBER_CREDENTIALS["password"], "neues-passwort-e2e")
    shot(member_page, "password_02_after_change")

    assert pwd.is_changed_successfully(), \
        "Success alert should be shown after changing the password"


def test_login_with_new_password(member_context, playwright):
    """EX-PW01: Neues Passwort funktioniert in einem frischen Browser-Kontext."""
    browser2 = playwright.chromium.launch(headless=True)
    ctx2 = new_context(browser2)
    p2 = ctx2.new_page()
    try:
        goto(p2, "/accounts/login/")
        p2.locator("#username").fill(MEMBER_EMAIL)
        p2.locator("#password").fill("neues-passwort-e2e")
        with navigation(p2, lambda url: "/accounts/login/" not in url):  # "**/" träfe auch die Login-Seite
            p2.get_by_role("button", name="Anmelden").click()
        shot(p2, "password_03_new_login")
        assert "login" not in p2.url, \
            "Login mit neuem Passwort sollte erfolgreich sein und nicht auf /login/ bleiben"
    finally:
        p2.close()
        ctx2.close()
        browser2.close()
