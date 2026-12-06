"""Fixtures for slice 4.12 visible-failures acceptance (frozen)."""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page, sync_playwright

VENDOR_AXE = Path(__file__).resolve().parent / "vendor" / "axe.min.js"


class _RecordHandler(logging.Handler):
    """Capture log records for the injected-failure assertions."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture()
def log_records(monkeypatch: pytest.MonkeyPatch) -> list[logging.LogRecord]:
    handler = _RecordHandler()
    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [handler])
    monkeypatch.setattr(root, "level", logging.DEBUG)
    return handler.records


@pytest.fixture(scope="session")
def client() -> TestClient:
    from usf.web.app import create_app

    return TestClient(create_app(), base_url="http://127.0.0.1")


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
