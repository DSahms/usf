"""Slices 4.2/4.3 acceptance tests - wizard progress and selectors (frozen).

Covers ADR 0019: click-only end-to-end path through all five steps,
progress saved after every step and resumed after restart, a field
error never clears other input, status never by color alone
(text plus non-color cue); axe zero serious/critical and 44px targets
on every wizard page; each of steps 2-4 renders the provider dropdown
defaulted to FREE-LLM; key fields masked with nothing stored.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers18 import STEP_PATHS, axe_violations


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
    return _serve(8125)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_1_click_only_path_through_all_steps(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    for path in STEP_PATHS:
        live_page.click(f'a[href="{path}"]')
        assert path in live_page.url, f"click did not reach {path}"


def test_2_progress_saved_after_every_step(live_page: Page, base: str) -> None:
    from usf.web.progress import saved_step

    live_page.goto(base + "/")
    for i, path in enumerate(STEP_PATHS, start=1):
        live_page.click(f'a[href="{path}"]')
        assert saved_step() == i, f"step {i} not saved"


def test_3_restart_resumes_saved_step(live_page: Page) -> None:
    from usf.web.progress import saved_step

    n = saved_step()
    assert n >= 1
    second = _serve(8126)
    live_page.goto(second + "/")
    assert STEP_PATHS[n - 1] in live_page.url or f"Step {n} of 5" in live_page.content()


def test_4_field_error_keeps_other_input(live_page: Page, base: str) -> None:
    live_page.goto(base + "/keys")
    live_page.select_option("select#provider", "META")
    live_page.click("button#test-key")
    assert live_page.input_value("select#provider") == "META"


def test_5_status_has_text_not_color_alone(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    statuses = live_page.eval_on_selector_all(
        ".status", "els => els.map(e => e.textContent.trim())"
    )
    assert statuses, "no status elements found"
    for s in statuses:
        assert len(s) > 0, "status with no text found"
    colors_only = live_page.eval_on_selector_all(
        ".status", "els => els.filter(e => !e.textContent.trim()).length"
    )
    assert colors_only == 0


def test_6_steps_2_to_4_have_provider_dropdown(live_page: Page, base: str) -> None:
    for path in ("/models", "/keys", "/roster"):
        live_page.goto(base + path)
        value = live_page.input_value("select#provider")
        assert value == "FREE-LLM", f"{path} dropdown not defaulted: {value}"


def test_7_key_fields_masked_nothing_stored(client: TestClient) -> None:
    r = client.get("/keys")
    assert 'type="password"' in r.text
    body = r.text.replace('value=""', "")
    assert "value=" not in body
    assert "zz-fake-key" not in r.text


def test_8_step_line_accurate_on_every_page(live_page: Page, base: str) -> None:
    for i, path in enumerate(STEP_PATHS, start=1):
        live_page.goto(base + path)
        assert f"Step {i} of 5 - Saved automatically" in live_page.content()


def test_9_axe_clean_on_all_pages(live_page: Page, base: str, axe_source: str) -> None:
    for path in STEP_PATHS:
        live_page.goto(base + path)
        bad = [
            v
            for v in axe_violations(live_page, axe_source)
            if v.get("impact") in ("serious", "critical")
        ]
        assert bad == [], f"axe violations on {path}: {[v.get('id') for v in bad]}"


def test_10_targets_44px_on_all_pages(live_page: Page, base: str) -> None:
    for path in STEP_PATHS:
        live_page.goto(base + path)
        boxes = live_page.eval_on_selector_all(
            "button, a, input, select, textarea",
            "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
        )
        assert boxes, f"no interactive elements on {path}"
        for w, h in boxes:
            assert w >= 44 and h >= 44, f"{path}: target smaller than 44px: {w}x{h}"
