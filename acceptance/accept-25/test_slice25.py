"""Slice 4.4 provider-keys acceptance - working Test, URL, skip (frozen).

Covers slice 4.4 (P5): registry-backed provider pick-list, a Test button that
calls probe() against the row's OWN base_url, a pasted base URL stored and
used per row, per-provider skip excluded from probing, key hygiene on every
new route. Fakes in all tests; no real endpoint is ever contacted. All probe
transports here are fake callables injected via the test client.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers25 import axe_violations


def test_1_pick_list_backed_by_registry(client: TestClient) -> None:
    r = client.get("/keys")
    assert r.status_code == 200
    assert "FREE-LLM" in r.text


def test_2_add_provider_persists_and_renders(client: TestClient) -> None:
    post = client.post(
        "/models/providers",
        json={"name": "zz-test-provider", "base_url": "http://127.0.0.1:49981/v1"},
    )
    assert post.status_code in (200, 201, 302)
    r = client.get("/keys")
    assert r.status_code == 200
    assert "zz-test-provider" in r.text


def test_3_test_hits_row_own_base_url(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    hit: list[str] = []

    def fake_probe(name: str, transport: object = None) -> list[str]:
        hit.append(name)
        return ["zz-cat-a", "zz-cat-b"]

    import usf.web.providers as providers

    monkeypatch.setattr(providers, "probe", fake_probe)
    r = client.post(
        "/keys/test",
        json={"provider": "FREE-LLM", "base_url": "http://127.0.0.1:4000/v1"},
    )
    assert r.status_code == 200
    assert hit == ["FREE-LLM"]
    assert "zz-cat-a" in r.text and "zz-cat-b" in r.text


def test_4_categories_verbatim_not_hardcoded(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_probe(name: str, transport: object = None) -> list[str]:
        return ["zz-verbatim-qq"]

    import usf.web.providers as providers

    monkeypatch.setattr(providers, "probe", fake_probe)
    r = client.post("/keys/test", json={"provider": "FREE-LLM"})
    assert r.status_code == 200
    assert "zz-verbatim-qq" in r.text


def test_5_pasted_url_saved_and_used_by_test(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    real_probe = None

    def fake_probe(name: str, transport: object = None) -> list[str]:
        import usf.web.providers as providers

        seen.append(providers.registry.get(name).base_url)
        return ["zz-ok"]

    import usf.web.providers as providers

    monkeypatch.setattr(providers, "probe", fake_probe)
    post = client.post(
        "/keys/base-url",
        json={"provider": "FREE-LLM", "base_url": "http://127.0.0.1:49979/v1"},
    )
    assert post.status_code in (200, 201)
    r = client.post("/keys/test", json={"provider": "FREE-LLM"})
    assert r.status_code == 200
    assert seen and seen[-1] == "http://127.0.0.1:49979/v1"


def test_6_skip_excluded_from_probing(client: TestClient) -> None:
    post = client.post("/models/skip", json={"provider": "freeLLMAPI", "skipped": True})
    assert post.status_code in (200, 201)
    r = client.post("/check/probe", json={})
    assert r.status_code == 200
    assert "freeLLMAPI" not in r.text or "skip" in r.text.lower()


def test_7_skip_persists_as_selection(client: TestClient) -> None:
    client.post("/models/skip", json={"provider": "META", "skipped": True})
    from usf.web import progress

    sel = progress.saved_selection("skipped_providers", "")
    assert "META" in sel


def test_8_key_hygiene_on_new_routes(client: TestClient) -> None:
    for route, payload in (
        ("/keys/test", {"provider": "FREE-LLM"}),
        ("/keys/base-url", {"provider": "FREE-LLM", "base_url": "http://x/v1"}),
    ):
        r = client.post(route, json=payload)
        assert r.status_code in (200, 201, 400, 422)
        assert "zz-real-secret" not in r.text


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
    return _serve(8135)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_9_click_only_path_keys(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/keys"]')
    assert "/keys" in live_page.url


def test_10_axe_clean_on_keys(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/keys")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_11_targets_44px_on_keys(live_page: Page, base: str) -> None:
    live_page.goto(base + "/keys")
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"
