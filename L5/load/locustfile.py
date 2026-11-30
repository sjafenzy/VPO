"""Locust profile for Django pages and session-protected JSON."""

import os
import re

from locust import HttpUser, between, task
from locust.exception import StopUser

USERNAME = os.getenv("LOAD_TEST_USERNAME", "client1")
PASSWORD = os.getenv("LOAD_TEST_PASSWORD", "StrongPass123")


class AutoServiceUser(HttpUser):
    wait_time = between(1, 3)

    def validate_orders_response(self, response):
        if response.status_code != 200:
            response.failure(
                f"Expected HTTP 200, got {response.status_code}"
            )
            return False

        content_type = response.headers.get("Content-Type", "").lower()
        if "application/json" not in content_type:
            response.failure("Response is not JSON")
            return False

        try:
            payload = response.json()
        except ValueError:
            response.failure("Response contains invalid JSON")
            return False

        if not isinstance(payload, dict):
            response.failure("JSON root must be an object")
            return False

        if not isinstance(payload.get("orders"), list):
            response.failure("JSON does not contain orders array")
            return False

        response.success()
        return True

    def on_start(self):
        login_page = self.client.get(
            "/accounts/login/",
            name="GET login form",
        )

        token_match = re.search(
            r'name="csrfmiddlewaretoken" value="([^"]+)',
            login_page.text,
        )

        if login_page.status_code != 200 or not token_match:
            raise StopUser("Could not obtain login form or CSRF token")

        with self.client.post(
            "/accounts/login/",
            data={
                "username": USERNAME,
                "password": PASSWORD,
                "csrfmiddlewaretoken": token_match.group(1),
            },
            headers={"Referer": self.host + "/accounts/login/"},
            name="POST login",
            catch_response=True,
        ) as response:
            if (
                response.status_code >= 400
                or "/accounts/login/" in response.url
            ):
                response.failure(
                    "Login failed; check LOAD_TEST_USERNAME and "
                    "LOAD_TEST_PASSWORD"
                )
                raise StopUser("User was not authenticated")

            response.success()

        with self.client.get(
            "/api/private/orders/",
            name="AUTH CHECK private orders",
            catch_response=True,
        ) as response:
            if not self.validate_orders_response(response):
                raise StopUser(
                    "Authenticated private orders check failed"
                )

    @task(5)
    def home(self):
        self.client.get("/", name="GET home")

    @task(4)
    def services(self):
        self.client.get("/services/", name="GET services")

    @task(2)
    def reviews(self):
        self.client.get("/reviews/", name="GET reviews")

    @task(2)
    def faq(self):
        self.client.get("/faq/", name="GET FAQ")

    @task(1)
    def private_orders_json(self):
        with self.client.get(
            "/api/private/orders/",
            name="GET private orders JSON",
            catch_response=True,
        ) as response:
            self.validate_orders_response(response)
