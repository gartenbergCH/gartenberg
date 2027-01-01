import base64
import email
import email.policy
import os
import quopri
import re
import time
import uuid
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import pytest
import requests
from playwright.sync_api import Browser, BrowserContext, Page, Playwright
from pages.navigation import arrived, goto, navigation
from pages.password_page import PasswordPage

_SCREENSHOT_DIR = Path("/e2e/screenshots")


def shot(page, name: str) -> None:
    _SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(_SCREENSHOT_DIR / f"{name}.png"), full_page=True)

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000")
MAILHOG_URL = os.environ.get("MAILHOG_URL", "http://localhost:8025")

_COOKIE_CONSENT_COOKIE = {
    "name": "cookieconsent_status",
    "value": "dismiss",
    "domain": urlparse(BASE_URL).hostname,
    "path": "/",
}

_STATISTICS_URL = "https://statistics.gartenberg.ch/**"


def new_context(browser: Browser) -> BrowserContext:
    """Browser-Kontext für alle Tests: Cookie-Banner bestätigt, Statistik-Skript durch ein leeres ersetzt.

    Sonst hängt jeder Seitenaufruf vom produktiven Statistik-Server ab (Timeouts, Konsolenfehler), und die Testläufe
    landen in seiner Statistik. Neue Fremdressourcen hier ebenfalls abfangen; eigene Kontexte immer mit dieser Funktion
    erstellen.
    """
    context = browser.new_context(base_url=BASE_URL)
    context.add_cookies([_COOKIE_CONSENT_COOKIE])
    context.route(_STATISTICS_URL, lambda route: route.fulfill(content_type="text/javascript", body=""))
    return context


ADMIN_EMAIL = "test@test.ch"
ADMIN_PASSWORD = "e2e-karotten-passwort"  # muss den Passwortregeln genügen, sonst erzwingt der Login eine Änderung

# Unique per test-run so re-using an old container doesn't cause "email already exists" errors
MEMBER_EMAIL = f"e2e.{uuid.uuid4().hex[:8]}@gartenberg-e2e.local"
MEMBER_FIRST = "E2E"
MEMBER_LAST = "Testperson"

# Passwort des Test-Mitglieds nach der erzwungenen Änderung (wird im member_context-Fixture gesetzt)
MEMBER_CREDENTIALS: dict = {}
MEMBER_PASSWORD = "erstes-passwort-e2e"


def _decode_body(part: dict) -> str:
    body = part.get("Body", "")
    headers = part.get("Headers", {})
    encoding = headers.get("Content-Transfer-Encoding", [""])[0].lower().strip()
    if encoding == "base64":
        return base64.b64decode(body).decode("utf-8", errors="replace")
    if encoding == "quoted-printable":
        return quopri.decodestring(body.encode()).decode("utf-8", errors="replace")
    return body


def wait_for_email(recipient: str, timeout: int = 60) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = requests.get(f"{MAILHOG_URL}/api/v2/messages", timeout=5)
        resp.raise_for_status()
        for msg in resp.json().get("items", []):
            if any(recipient.lower() in to.lower() for to in msg["Raw"]["To"]):
                # MIME can be null when the email is not multipart
                mime = msg.get("MIME") or {}
                parts = mime.get("Parts") or []
                for part in parts:
                    ct = (part.get("Headers") or {}).get("Content-Type", [""])[0]
                    if "text/plain" in ct:
                        return _decode_body(part)
                if parts:
                    return _decode_body(parts[0])
                # Fallback: plain-text email, body is in Content.Body
                content = msg.get("Content") or {}
                return content.get("Body", "")
        time.sleep(2)
    raise TimeoutError(f"No email for {recipient} found within {timeout}s")


def wait_for_message(recipient: str, timeout: int = 60) -> email.message.EmailMessage:
    """Die ganze Mail statt nur ihres Texts, etwa um Formatierung und Anhänge zu prüfen."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = requests.get(f"{MAILHOG_URL}/api/v2/messages", timeout=5)
        resp.raise_for_status()
        for msg in resp.json().get("items", []):
            if any(recipient.lower() in to.lower() for to in msg["Raw"]["To"]):
                return email.message_from_string(msg["Raw"]["Data"], policy=email.policy.default)
        time.sleep(0.5)
    raise TimeoutError(f"No email for {recipient} found within {timeout}s")


def extract_password(email_body: str) -> str:
    match = re.search(r"Passwort:\s*(\S+)", email_body)
    if not match:
        raise ValueError(f"No password found in email body:\n{email_body[:600]}")
    return match.group(1)


def replace_generated_password(page: Page, generated: str) -> None:
    """Das zugeschickte Passwort ist kürzer als verlangt; nach dem ersten Login ist nur die Änderung möglich."""
    arrived(page, "**/my/password")
    shot(page, "password_00_must_change")
    pwd = PasswordPage(page)
    pwd.change_password(generated, MEMBER_PASSWORD)
    assert pwd.is_changed_successfully(), "Das zugeschickte Passwort sollte sich ändern lassen"


def extract_confirm_path(email_body: str) -> str:
    match = re.search(r"(https?://[^\s]*confirm[^\s]*)", email_body)
    if not match:
        raise ValueError(f"No confirmation URL found in email body:\n{email_body[:600]}")
    url = match.group(1).rstrip(".")
    for prefix in [BASE_URL, "http://juntagrico:8000", "http://localhost:8000", "http://testserver"]:
        if url.startswith(prefix):
            return url[len(prefix):]
    return urlparse(url).path


@pytest.fixture(scope="session")
def admin_context(playwright: Playwright) -> BrowserContext:
    browser = playwright.chromium.launch(headless=True)
    context = new_context(browser)
    page = context.new_page()
    goto(page, "/accounts/login/")
    page.locator("#username").fill(ADMIN_EMAIL)
    page.locator("#password").fill(ADMIN_PASSWORD)
    with navigation(page, lambda url: "/accounts/login/" not in url):  # "**/" träfe auch die Login-Seite
        page.get_by_role("button", name="Anmelden").click()
    page.close()
    yield context
    context.close()
    browser.close()


@pytest.fixture(scope="session")
def member_context(playwright: Playwright) -> BrowserContext:
    """Goes through the full signup wizard and returns a logged-in browser context."""
    browser = playwright.chromium.launch(headless=True)
    context = new_context(browser)
    page = context.new_page()

    requests.delete(f"{MAILHOG_URL}/api/v1/messages", timeout=5)

    # Step 1: Personal data
    goto(page, "/my/signup/")
    page.get_by_label("Nachname").fill(MEMBER_LAST)
    page.get_by_label("Vorname").fill(MEMBER_FIRST)
    page.get_by_label("Strasse/Nr.").fill("Teststrasse 42")
    page.get_by_label("PLZ").fill("5000")
    page.get_by_label("Ort").fill("Aarau")
    page.get_by_label("Telefonnummer").fill("079 123 99 00")
    page.get_by_label("E-Mail-Adresse").fill(MEMBER_EMAIL)
    page.get_by_label("Geburtstag").fill("15.06.1990")
    # Bootstrap 4 custom checkbox: input is visually hidden (opacity: 0);
    # force=True bypasses actionability checks and directly dispatches the click
    page.locator("input[name='agb']").check(force=True)
    # Submit by stable crispy-forms id, not the button label: juntagrico relabeled
    # this button ("Anmelden" -> "Weiter" in 2.0.8); the id "submit-id-submit" is constant.
    with navigation(page):
        page.locator("#submit-id-submit").click()

    # If form validation failed, the page stays on /my/signup/ — fail with a clear message
    if "/my/signup/" in page.url:
        errors = page.locator(".alert-danger, .invalid-feedback, .errorlist").all_text_contents()
        raise AssertionError(f"Signup form validation failed. URL: {page.url}\nErrors: {errors}")

    # Step 2: Subscription type
    # bootstrap-input-spinner hides the number input and shows +/- buttons;
    # click the + button once to set the first type's quantity from 0 to 1
    arrived(page, "**/subscription/create/parts/")
    page.locator(".btn-increment").first.click()
    page.get_by_role("button", name="Weiter").click()

    # Step 3: Depot
    arrived(page, "**/subscription/create/depot/")
    page.locator("select[name='depot']").select_option(index=0)
    page.get_by_role("button", name="Weiter").click()

    # Step 4: Start date
    arrived(page, "**/subscription/create/start/")
    page.locator("input[name='start_date']").fill("01.01.2027")
    page.get_by_role("button", name="Weiter").click()

    # Step 5: Co-members — skip
    # 2.0 dropped the "Überspringen" link; continuing without co-members is the
    # "?next" link (rendered when no co-member has been added yet)
    arrived(page, "**/subscription/create/comembers/")
    page.locator("a[href='?next']").first.click()

    # Step 5b: Beitrittserklärung (seit juntagrico 2.1) — für reguläre Abo-Typen
    # wie 'Normales Abo' Pflicht. Checkbox ist wie 'agb' visuell versteckt.
    arrived(page, "**/subscription/create/membership/")
    page.locator("input[name='membership']").check(force=True)
    page.locator("#submit-id-submit").click()

    # Step 6: Shares — in 2.0 the spinner is no longer pre-set to the subscription's
    # required amount (initial = REQUIRED_SHARES = 0), but ShareOrderForm.clean()
    # still requires >= the subscription's shares (testdata subtype 'Normales Abo'
    # needs 2). Increment the of_member spinner to 2 before continuing.
    arrived(page, "**/subscription/create/shares/")
    for _ in range(2):
        page.locator(".btn-increment").first.click()
    page.get_by_role("button", name="Weiter").click()

    # Step 7: Summary — confirm
    arrived(page, "**/subscription/create/summary/")
    with navigation(page, "**/signup/welcome**"):
        page.get_by_role("button", name="Verbindlich bestellen").click()

    # Retrieve auto-generated password and confirmation link from welcome email
    email_body = wait_for_email(MEMBER_EMAIL)
    password = extract_password(email_body)
    confirm_path = extract_confirm_path(email_body)

    goto(page, confirm_path)
    arrived(page, "**/")

    # Login
    goto(page, "/accounts/login/")
    page.locator("#username").fill(MEMBER_EMAIL)
    page.locator("#password").fill(password)
    with navigation(page, lambda url: "/accounts/login/" not in url):  # "**/" träfe auch die Login-Seite
        page.get_by_role("button", name="Anmelden").click()
    replace_generated_password(page, password)
    MEMBER_CREDENTIALS["password"] = MEMBER_PASSWORD
    page.close()

    yield context
    context.close()
    browser.close()


@pytest.fixture
def admin_page(admin_context: BrowserContext) -> Page:
    page = admin_context.new_page()
    yield page
    page.close()


@pytest.fixture
def member_page(member_context: BrowserContext) -> Page:
    page = member_context.new_page()
    yield page
    page.close()


def pytest_collection_modifyitems(config, items):
    """Nur den Teil E2E_SHARD («2/4») ausführen; `tooling/docker.sh e2e` startet jeden Teil in einem eigenen Stack.

    Aufgeteilt wird nach Dateien: Tests derselben Datei dürfen aufeinander aufbauen, Tests verschiedener Dateien nicht.
    """
    shard, count = (int(part) for part in os.environ.get("E2E_SHARD", "1/1").split("/"))
    files = Counter(item.path for item in items)
    load = [0] * count
    shard_of = {}
    for path, tests in sorted(files.items(), key=lambda entry: (-entry[1], entry[0])):
        target = load.index(min(load))
        shard_of[path] = target
        load[target] += tests
    config.hook.pytest_deselected(items=[item for item in items if shard_of[item.path] != shard - 1])
    items[:] = [item for item in items if shard_of[item.path] == shard - 1]


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        for fixture_name in ("member_page", "admin_page"):
            page = item.funcargs.get(fixture_name)
            if page is not None:
                try:
                    if not page.is_closed():
                        _SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
                        safe_name = item.nodeid.replace("/", "_").replace("::", "__")
                        page.screenshot(
                            path=str(_SCREENSHOT_DIR / f"FAILED__{safe_name}.png"),
                            full_page=True,
                        )
                except Exception:
                    pass
