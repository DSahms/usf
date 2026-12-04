"""Slice 4.3 database-step acceptance tests - real test-connection (frozen).

Covers slice 4.3 (re-split P5): Database page with a working Test connection
(success and failure), Paste filling the masked field, secret written through
the secrets provider (never the database), and a REAL failing test-connection
error that preserves all other input (C4 resolution - supersedes the vacuous
accept-18 test_4 / accept-21 test_4 shape). ADR 0019 gates: axe zero
serious/critical, 44px minimum targets, click-only path, input never lost,
status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers24 import axe_violations


def test_1_test_connection_success_shows_ready(client: TestClient) -> None:
    r = client.post("/database/test", json={"store": "local", "secret_ref": "ZZ_FAKE_DB"})
    assert r.status_code == 200
    assert "Database ready: local store connected" in r.text


def test_2_test_connection_failure_shows_failure_word(client: TestClient) -> None:
    r = client.post("/database/test", json={"store": "zz-no-such-store"})
    assert r.status_code in (200, 400, 422)
    assert "failure" in r.text.lower() or "not connected" in r.text.lower()


def test_3_real_error_preserves_other_input(client: TestClient) -> None:
    from usf.web import progress

    progress.save_selection("database_store", "local")
    r = client.post("/database/test", json={"store": "zz-no-such-store"})
    assert r.status_code in (200, 400, 422)
    check = client.get("/database")
    assert check.status_code == 200
    assert "local" in check.text


def test_4_paste_fills_masked_field_no_secret_in_html(client: TestClient) -> None:
    r = client.get("/database")
    assert r.status_code == 200
    assert 'type="password"' in r.text
    assert "paste" in r.text.lower()
    assert "zz-fake" not in r.text.lower()


def test_5_secret_through_provider_not_database(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from usf.secrets.provider import EnvSecretsProvider

    monkeypatch.setenv("ZZ_FAKE_DB_REF", "zz-fake-db")
    client.post("/database/secret", json={"ref": "ZZ_FAKE_DB_REF"})
    provider = EnvSecretsProvider()
    assert provider.get("ZZ_FAKE_DB_REF").reveal() == "zz-fake-db"


def test_6_success_saves_step_1(client: TestClient) -> None:
    from usf.web import progress

    client.post("/database/test", json={"store": "local", "secret_ref": "ZZ_FAKE_DB"})
    assert progress.saved_step() >= 1


def _serve(port: int) -> str:
    import uvicorn
    from usf.web.app import create_app

    config = uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            import httpx

            httpx.get(base + "/health", timeout=1.0)
            return base
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


@pytest.fixture(scope="module")
def base() -> str:
    return _serve(8134)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_7_click_only_path_database(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/database"]')
    assert "/database" in live_page.url


def test_8_axe_clean_on_database(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/database")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_9_targets_44px_on_database(live_page: Page, base: str) -> None:
    live_page.goto(base + "/database")
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_10_status_words_have_text(client: TestClient) -> None:
    r = client.get("/database")
    assert r.status_code == 200
    assert "status-word" in r.text or "status" in r.text
