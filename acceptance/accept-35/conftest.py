"""Fixtures for slice 4.14 single-source acceptance (frozen)."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, Page, sync_playwright

VENDOR_AXE = Path(__file__).resolve().parent / "vendor" / "axe.min.js"


@pytest.fixture()
def isolated_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    """Point USF_STATE_DIR at a temp folder; checkout stays untouched."""
    state_dir = tmp_path / "usf-state"
    state_dir.mkdir()
    monkeypatch.setenv("USF_STATE_DIR", str(state_dir))
    for module in ("usf.web.progress", "usf.web.session", "usf.web.app"):
        sys.modules.pop(module, None)
    yield state_dir
    for module in ("usf.web.progress", "usf.web.session", "usf.web.app"):
        sys.modules.pop(module, None)
    assert os.environ.get("USF_STATE_DIR") == str(state_dir)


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
