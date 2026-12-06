"""Fixtures for slice 4.13 web-split acceptance (frozen)."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page, sync_playwright

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
VENDOR_AXE = Path(__file__).resolve().parent / "vendor" / "axe.min.js"


@pytest.fixture(scope="session")
def client() -> TestClient:
    import usf.storage.db as dbmod
    from usf.web.app import create_app

    real_maker = dbmod.get_sessionmaker

    def boom() -> object:
        raise ConnectionError("zz-golden-no-store")

    dbmod.get_sessionmaker = boom  # type: ignore[method-assign]
    try:
        yield TestClient(create_app(), base_url="http://127.0.0.1")
    finally:
        dbmod.get_sessionmaker = real_maker


@pytest.fixture(scope="session")
def golden() -> dict[str, str]:
    bodies: dict[str, str] = {}
    for path in sorted(GOLDEN_DIR.glob("*.html")):
        bodies[path.stem.replace("__", "/")] = path.read_text(encoding="utf-8")
    return bodies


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
