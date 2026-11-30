from playwright.sync_api import expect
from pages import HomePage, LoginPage


def test_home_page_loads(page, base_url):
    HomePage(page, base_url).open_home()
    expect(page).to_have_title("Автосервис")


def test_public_navigation_to_services(page, base_url):
    home = HomePage(page, base_url)
    home.open_home()
    home.open_services()
    expect(page).to_have_url(f"{base_url.rstrip('/')}/services/")


def test_base_page_has_viewport_meta(page, base_url):
    HomePage(page, base_url).open_home()
    viewport = page.locator("meta[name='viewport']")
    expect(viewport).to_have_count(1)


def test_signup_page_has_form_fields(page, base_url):
    page.goto(f"{base_url.rstrip('/')}/signup/")
    expect(page.locator("form")).to_be_visible()
    expect(page.locator("input[name='username']")).to_be_visible()
    expect(page.locator("input[name='email']")).to_be_visible()


def test_login_form_fields_receive_focus(page, base_url):
    LoginPage(page, base_url).open("/accounts/login/")
    username = page.locator("input[name='username']")
    username.focus()
    expect(username).to_be_focused()


def test_favicon_is_declared(page, base_url):
    HomePage(page, base_url).open_home()
    expect(page.locator("link[rel~='icon']")).to_have_count(1)


def test_brand_logo_link_returns_to_home(page, base_url):
    page.goto(f"{base_url.rstrip('/')}/services/")
    logo = page.locator("a.logo")
    expect(logo).to_be_visible()
    logo.click()
    expect(page).to_have_url(f"{base_url.rstrip('/')}/")


def test_layout_does_not_overflow_at_mobile_width(page, base_url):
    page.set_viewport_size({"width": 375, "height": 812})
    HomePage(page, base_url).open_home()
    dimensions = page.evaluate("({body: document.body.scrollWidth, viewport: window.innerWidth})")
    assert dimensions["body"] <= dimensions["viewport"]


def test_home_has_no_console_errors_or_404_responses(page, base_url):
    console_errors = []
    page_errors = []
    failed_responses = []
    page.on("console", lambda message: console_errors.append(message.text) if message.type == "error" else None)
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    app_origin = base_url.rstrip("/")
    page.on(
        "response",
        lambda response: (
            failed_responses.append(f"{response.status} {response.url}")
            if response.status >= 400 and response.url.startswith(app_origin)
            else None
        ),
    )

    page.goto(f"{app_origin}/")
    page.wait_for_load_state("load")

    assert not console_errors, f"Console errors: {console_errors}"
    assert not page_errors, f"Unhandled page errors: {page_errors}"
    assert not failed_responses, f"HTTP errors: {failed_responses}"
