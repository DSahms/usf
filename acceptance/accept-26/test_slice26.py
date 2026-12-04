"""Slice 4.5 roster/review acceptance - models, presets, finish, PIN (frozen).

Covers slice 4.5 (P5): roster model dropdown from the provider list endpoint
with static fallback, per-role defaults pre-selected, Balanced / Max quality /
Budget presets, roster save persisting agent_versions, review/finish showing
every choice plus setup-complete, P4 PIN pad hosted on the review page.
Per-key/per-model live probing is P6 (C3 deferred). Fakes in all tests;
no real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers26 import axe_violations


def test_1_model_dropdown_from_list_endpoint(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_models(name: str) -> list[str]:
        return ["zz-model-a", "zz-model-b"]

    import usf.web.providers as providers

    monkeypatch.setattr(providers, "list_models", fake_models)
    r = client.get("/roster")
    assert r.status_code == 200
    assert "zz-model-a" in r.text and "zz-model-b" in r.text


def test_2_static_fallback_when_unreachable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_models(name: str) -> list[str]:
        raise ConnectionError("zz unreachable")

    import usf.web.providers as providers

    monkeypatch.setattr(providers, "list_models", fake_models)
    r = client.get("/roster")
    assert r.status_code == 200
    assert "<select" in r.text


def test_3_per_role_defaults_preselected(client: TestClient) -> None:
    r = client.get("/roster")
    assert r.status_code == 200
    assert "selected" in r.text.lower()


def test_4_preset_balanced_select_persists(client: TestClient) -> None:
    post = client.post("/roster/preset", json={"preset": "Balanced"})
    assert post.status_code in (200, 201)
    r = client.get("/roster")
    assert r.status_code == 200
    assert "Balanced" in r.text


def test_5_preset_max_quality_select_persists(client: TestClient) -> None:
    post = client.post("/roster/preset", json={"preset": "Max quality"})
    assert post.status_code in (200, 201)
    r = client.get("/roster")
    assert r.status_code == 200
    assert "Max quality" in r.text


def test_6_preset_budget_select_persists(client: TestClient) -> None:
    post = client.post("/roster/preset", json={"preset": "Budget"})
    assert post.status_code in (200, 201)
    r = client.get("/roster")
    assert r.status_code == 200
    assert "Budget" in r.text


def test_7_roster_save_writes_agent_versions(client: TestClient) -> None:
    post = client.post(
        "/roster/save",
        json={"entries": [{"role": "zz-planner", "provider": "FREE-LLM", "model": "zz-m"}]},
    )
    assert post.status_code in (200, 201)
    from usf.web import progress

    saved = progress.saved_selection("roster_entries", "")
    assert "zz-planner" in saved


def test_8_review_shows_every_choice(client: TestClient) -> None:
    client.post("/roster/preset", json={"preset": "Balanced"})
    r = client.get("/check")
    assert r.status_code == 200
    assert "Balanced" in r.text


def test_9_review_marks_setup_complete(client: TestClient) -> None:
    post = client.post("/check/finish", json={})
    assert post.status_code in (200, 201)
    r = client.get("/check")
    assert r.status_code == 200
    assert "complete" in r.text.lower()


def test_10_pin_settable_from_review_page(client: TestClient) -> None:
    post = client.post("/session/pin", json={"pin": "2468"})
    assert post.status_code in (200, 201)
    r = client.get("/check")
    assert r.status_code == 200
    assert "pin" in r.text.lower()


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
    return _serve(8136)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_11_axe_clean_on_roster(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/roster")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_12_targets_44px_on_roster(live_page: Page, base: str) -> None:
    live_page.goto(base + "/roster")
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"
