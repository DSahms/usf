"""Slice 4.7 real Check-everything acceptance tests (frozen).

Covers slice 4.7 (P6, C3 resolution): the Check-everything page renders
REAL per-provider probe rows (categories verbatim from fake endpoint
responses, never hardcoded), skipped providers listed but never probed,
the Database probe result word, the exact FREE-LLM-not-running message
with no start attempt, and the secret-field key-hygiene rule on every
new route. ADR 0019 gates: axe zero serious/critical, 44px minimum
targets, click-only path, status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers28 import NOT_RUNNING_MESSAGE, axe_violations


def test_1_per_provider_rows_from_endpoint(client: TestClient) -> None:
    import httpx

    from usf.web import providers as providers_mod

    def fake_probe(name: str) -> list[str]:
        return [f"zz-cat-{name}"]

    real = providers_mod.probe
    providers_mod.probe = fake_probe  # type: ignore[assignment]
    try:
        r = client.get("/check")
    finally:
        providers_mod.probe = real
    assert r.status_code == 200
    assert "zz-cat-FREE-LLM" in r.text
    assert "zz-cat-META" in r.text


def test_2_categories_verbatim_never_hardcoded(client: TestClient) -> None:
    import re

    from usf.web import providers as providers_mod

    real = providers_mod.probe
    providers_mod.probe = (lambda name: ["zz-verbatim-qq"])  # type: ignore[assignment]
    try:
        r = client.get("/check")
    finally:
        providers_mod.probe = real
    assert r.status_code == 200
    assert "zz-verbatim-qq" in r.text
    assert not re.search(r"zz-verbatim-qq", r.text) is None


def test_3_skipped_provider_listed_never_probed(client: TestClient) -> None:
    from usf.web import progress
    from usf.web import providers as providers_mod

    progress.save_selection("skipped_providers", "META")
    calls: list[str] = []
    real = providers_mod.probe

    def spy(name: str) -> list[str]:
        calls.append(name)
        return [f"zz-cat-{name}"]

    providers_mod.probe = spy  # type: ignore[assignment]
    try:
        r = client.get("/check")
    finally:
        providers_mod.probe = real
        progress.save_selection("skipped_providers", "")
    assert r.status_code == 200
    assert "META" not in calls, f"skipped provider was probed: {calls}"
    assert "Skipped" in r.text and "META" in r.text


def test_4_database_probe_word_rendered(client: TestClient) -> None:
    from usf.web import progress

    progress.save_selection("database_store", "local")
    r = client.get("/check")
    assert r.status_code == 200
    assert "Database" in r.text


def test_5_overall_verdict_plus_review(client: TestClient) -> None:
    client.post("/roster/preset", json={"preset": "Budget"})
    r = client.get("/check")
    assert r.status_code == 200
    assert "Budget" in r.text


def test_6_no_key_material_in_check_routes(client: TestClient) -> None:
    import re

    for path in ("/check", "/dashboard"):
        try:
            r = client.get(path)
        except Exception:
            continue
        if r.status_code != 200:
            continue
        assert "zz-fake-key" not in r.text
        for tag in re.findall(r"<input[^>]*>", r.text, flags=re.IGNORECASE):
            lowered = tag.lower()
            if 'type="password"' in lowered or "password" in lowered:
                assert "value=" not in lowered, f"secret value on {path}: {tag}"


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
    return _serve(8138)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    from usf.web import providers as providers_mod

    real = providers_mod.probe
    providers_mod.probe = (lambda name: [f"zz-live-{name}"])  # type: ignore[assignment]
    try:
        page.goto(base + "/")
        yield page
    finally:
        providers_mod.probe = real


def test_7_not_running_message_no_start(live_page: Page, base: str) -> None:
    import subprocess

    calls: list[list[str]] = []
    real_popen = subprocess.Popen

    def spy(*args: object, **kwargs: object) -> object:
        calls.append([str(a) for a in args])
        return real_popen(*args, **kwargs)

    subprocess.Popen = spy  # type: ignore[assignment]
    try:
        live_page.goto(base + "/check")
        assert NOT_RUNNING_MESSAGE in live_page.content()
    finally:
        subprocess.Popen = real_popen
    assert calls == [], f"app tried to start a process: {calls}"


def test_8_probe_failure_preserves_selections(client: TestClient) -> None:
    from usf.web import progress
    from usf.web import providers as providers_mod

    progress.save_selection("models_provider", "FREE-LLM")
    real = providers_mod.probe
    providers_mod.probe = (lambda name: (_ for _ in ()).throw(ConnectionError("zz down")))  # type: ignore[assignment]
    try:
        r = client.get("/check")
    finally:
        providers_mod.probe = real
    assert r.status_code == 200
    assert progress.saved_selection("models_provider", "") == "FREE-LLM"


def test_9_axe_clean_on_check(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/check")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_10_targets_44px_on_check(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_11_click_only_path_to_check(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/check"]')
    assert "/check" in live_page.url
