from playwright.sync_api import Page, expect


class BasePage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url.rstrip("/")

    def open(self, path="/"):
        return self.page.goto(f"{self.base_url}{path}")


class HomePage(BasePage):
    def open_home(self):
        self.open("/")
        expect(self.page.locator("body")).to_be_visible()

    def open_services(self):
        self.page.get_by_role("link", name="Услуги").click()


class LoginPage(BasePage):
    def login(self, username: str, password: str):
        self.open("/accounts/login/")
        self.page.locator("input[name='username']").fill(username)
        self.page.locator("input[name='password']").fill(password)
        self.page.locator("button[type='submit'], input[type='submit']").first.click()
