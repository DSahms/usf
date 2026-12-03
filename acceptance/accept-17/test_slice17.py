"""Slice 4.0 acceptance tests - provider registry (frozen, approver-owned).

Covers: the provider dropdown lists FREE-LLM, freeLLMAPI, META with
FREE-LLM pre-selected; each provider maps to its own base_url; the Test
button builds the category pick-list from the endpoint response (fake
providers, fake category names, never hardcoded); unreachable FREE-LLM
says plainly "FREE-LLM is not running" with no start attempt; key
fields are masked paste-only with nothing echoed, logged, or stored in
the database; axe zero serious/critical; 44px minimum targets.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers17 import BASE_URLS, NOT_RUNNING_MESSAGE, PROVIDERS, axe_violations

FAKE_CATEGORIES = ["zz-cat-alpha", "zz-cat-beta"]


def test_1_dropdown_lists_three_providers_default_free_llm(client: TestClient) -> None:
    from usf.web.providers import registry

    names = [p.name for p in registry.providers()]
    assert names == list(PROVIDERS)
    assert registry.default().name == "FREE-LLM"


def test_2_each_provider_has_its_own_base_url() -> None:
    from usf.web.providers import registry

    for name, url in BASE_URLS.items():
        assert registry.get(name).base_url == url


def test_3_test_builds_category_list_from_endpoint() -> None:
    import httpx
    from usf.web.providers import probe

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"categories": FAKE_CATEGORIES})

    transport = httpx.MockTransport(handler)
    cats = probe("FREE-LLM", transport=transport)
    assert cats == FAKE_CATEGORIES


def test_4_no_hardcoded_categories_in_source() -> None:
    from pathlib import Path

    web_dir = Path(__file__).resolve().parents[2] / "usf" / "web"
    files = sorted(web_dir.rglob("*.py")) + sorted(web_dir.rglob("*.html"))
    assert files, "no source files found under usf/web"
    for path in files:
        src = path.read_text(encoding="utf-8")
        assert "zz-cat-alpha" not in src, f"hardcoded category in {path.name}"
        assert "zz-cat-beta" not in src, f"hardcoded category in {path.name}"


def test_5_unreachable_free_llm_says_not_running() -> None:
    from usf.web.providers import check_text

    assert NOT_RUNNING_MESSAGE in check_text("FREE-LLM", reachable=False)


def test_6_no_start_attempt_for_missing_free_llm(client: TestClient) -> None:
    import subprocess

    calls: list[list[str]] = []
    real_popen = subprocess.Popen

    def spy(*args: object, **kwargs: object) -> object:
        calls.append([str(a) for a in args])
        return real_popen(*args, **kwargs)

    subprocess.Popen = spy  # type: ignore[assignment]
    try:
        r = client.get("/check")
        assert NOT_RUNNING_MESSAGE in r.text
    finally:
        subprocess.Popen = real_popen
    assert calls == [], f"app tried to start a process: {calls}"


def test_7_key_fields_masked_and_empty(client: TestClient) -> None:
    r = client.get("/keys")
    assert r.status_code == 200
    assert 'type="password"' in r.text
    assert "value=" not in r.text.replace('value=""', "")


def _serve_and_visit(page: Page, path: str = "/models") -> None:
    import uvicorn
    from usf.web.app import create_app

    config = uvicorn.Config(create_app(), host="127.0.0.1", port=8124, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        try:
            import httpx

            httpx.get("http://127.0.0.1:8124/health", timeout=1.0)
            break
        except Exception:
            time.sleep(0.1)
    page.goto("http://127.0.0.1:8124" + path)


@pytest.fixture(scope="module")
def live_page(page: Page) -> Page:
    _serve_and_visit(page)
    return page


def test_8_axe_and_targets_on_models(live_page: Page, axe_source: str) -> None:
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"
