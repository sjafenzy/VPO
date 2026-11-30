import os
import pytest
from pathlib import Path

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")
EVIDENCE = Path(__file__).resolve().parents[1] / "reports" / "evidence"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed:
        page = item.funcargs.get("page")
        if page:
            EVIDENCE.mkdir(parents=True, exist_ok=True)
            safe_name = item.name.replace("/", "_").replace(" ", "_")
            page.screenshot(path=str(EVIDENCE / f"{safe_name}.png"), full_page=True)
