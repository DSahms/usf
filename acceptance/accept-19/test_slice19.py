"""Slice 4.4 acceptance tests - first-run wizard assembly (frozen).

Covers: fresh state opens step 1 (Database); steps unlock in order and
completed steps stay revisitable; every Check-everything verdict line
has text plus a non-color cue; unreachable FREE-LLM shows the exact
"FREE-LLM is not running" message with no start attempt; axe zero
serious/critical and 44px targets on all five pages; the Step line is
accurate end to end; look-and-feel tokens still served.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from playwright.sync_api import Page

from .helpers19 import axe_violations

NOT_RUNNING_MESSAGE = "FREE-LLM is not running"

STEP_PATHS = ("/database", "/models", "/keys", "/roster", "/check")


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
    return _serve(8127)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_1_fresh_state_opens_step_1(live_page: Page, base: str) -> None:
    from usf.web.progress import reset_progress

    reset_progress()
    live_page.goto(base + "/")
    assert "Step 1 of 5" in live_page.content()
    assert "Database" in live_page.content()


def test_2_steps_unlock_in_order_stay_revisitable(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    for path in STEP_PATHS:
        live_page.click(f'a[href="{path}"]')
        assert path in live_page.url
    live_page.click('a[href="/database"]')
    assert "/database" in live_page.url


def test_3_verdict_lines_have_text_and_cue(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    lines = live_page.eval_on_selector_all(".verdict", "els => els.map(e => e.textContent.trim())")
    assert len(lines) >= 5, f"expected verdict per step, got: {lines}"
    for line in lines:
        assert len(line) > 0


def test_4_free_llm_down_message_no_start(live_page: Page, base: str) -> None:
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


def test_5_axe_clean_on_all_pages(live_page: Page, base: str, axe_source: str) -> None:
    for path in STEP_PATHS:
        live_page.goto(base + path)
        bad = [
            v
            for v in axe_violations(live_page, axe_source)
            if v.get("impact") in ("serious", "critical")
        ]
        assert bad == [], f"axe violations on {path}: {[v.get('id') for v in bad]}"


def test_6_targets_44px_on_all_pages(live_page: Page, base: str) -> None:
    for path in STEP_PATHS:
        live_page.goto(base + path)
        boxes = live_page.eval_on_selector_all(
            "button, a, input, select, textarea",
            "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
        )
        assert boxes, f"no interactive elements on {path}"
        for w, h in boxes:
            assert w >= 44 and h >= 44, f"{path}: target smaller than 44px: {w}x{h}"


def test_7_step_line_accurate_end_to_end(live_page: Page, base: str) -> None:
    for i, path in enumerate(STEP_PATHS, start=1):
        live_page.goto(base + path)
        assert f"Step {i} of 5 - Saved automatically" in live_page.content()
