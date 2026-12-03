"""Fixtures for slice 4.1 web shell acceptance (frozen)."""
from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
VENDOR_AXE = Path(__file__).resolve().parent / "vendor" / "axe.min.js"


@pytest.fixture(scope="session")
def client() -> TestClient:
    from usf.web.app import create_app

    return TestClient(create_app(), base_url="http://127.0.0.1")


@pytest.fixture(scope="session")
def home_html(client: TestClient) -> str:
    r = client.get("/")
    assert r.status_code == 200
    return str(r.text)


@pytest.fixture(scope="session")
def axe_source() -> str:
    return VENDOR_AXE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def page() -> Iterator[Page]:
    with sync_playwright() as pw:
        browser: Browser = pw.chromium.launch()
        pg = browser.new_page()
        yield pg
        browser.close()
