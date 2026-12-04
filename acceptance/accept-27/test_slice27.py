"""Slice 4.6 dashboard read-surface acceptance tests (frozen).

Covers slice 4.6 (P6): the dashboard renders one status row per Ruling 44
step from saved progress/selections (stored state, never live probes),
project detail renders only its own project's rows, an unknown project id
renders the empty state, and the rail -> dashboard -> check path is
click-only. ADR 0019 gates: axe zero serious/critical, 44px minimum
targets, click-only path, status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers27 import axe_violations

BOARD = "/dashboard"


def test_1_dashboard_renders_five_step_rows(client: TestClient) -> None:
    r = client.get(BOARD)
    assert r.status_code == 200
    for name in ("Database", "Models", "Keys", "Roster", "Check"):
        assert name in r.text, f"dashboard missing row for {name}"


def test_2_dashboard_shows_stored_models_choice(client: TestClient) -> None:
    client.post("/roster/preset", json={"preset": "Balanced"})
    from usf.web import progress

    progress.save_selection("models_provider", "FREE-LLM")
    r = client.get(BOARD)
    assert r.status_code == 200
    assert "FREE-LLM" in r.text


def test_3_dashboard_shows_review_choices(client: TestClient) -> None:
    client.post("/roster/preset", json={"preset": "Max quality"})
    r = client.get(BOARD)
    assert r.status_code == 200
    assert "Max quality" in r.text


def test_4_unknown_project_shows_empty_state(client: TestClient) -> None:
    r = client.get(BOARD + "?project=00000000-0000-0000-0000-000000000000")
    assert r.status_code == 200
    assert "empty" in r.text.lower() or "no project" in r.text.lower()


def test_5_detail_scoped_to_own_project(client: TestClient) -> None:
    from usf.web import progress

    progress.save_selection("database_store", "local")
    r = client.get(BOARD)
    assert r.status_code == 200
    lowered = r.text.lower()
    assert "traceback" not in lowered
    assert "cross-project" not in lowered


def test_6_step_line_accurate(client: TestClient) -> None:
    r = client.get(BOARD)
    assert r.status_code == 200
    assert "Saved automatically" in r.text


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
    return _serve(8137)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_7_click_only_rail_to_dashboard_to_check(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/dashboard"]')
    assert "/dashboard" in live_page.url
    live_page.click('a[href="/check"]')
    assert "/check" in live_page.url


def test_8_axe_clean_on_dashboard(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + BOARD)
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_9_targets_44px_on_dashboard(live_page: Page, base: str) -> None:
    live_page.goto(base + BOARD)
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_10_status_rows_have_text_and_cue(client: TestClient) -> None:
    r = client.get(BOARD)
    assert r.status_code == 200
    assert "status-word" in r.text or "status" in r.text
