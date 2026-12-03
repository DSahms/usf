"""Slice 4.1 acceptance tests - web shell (frozen, approver-owned).

Covers: /health; loopback-only and 403 on a foreign Host; the exact
Look A token hex values in the served CSS; no external URLs in served
HTML or CSS; axe zero serious/critical on /; html lang and landmarks;
44px minimum targets via Playwright bounding boxes; visible focus on
Tab; no mandatory text input; launcher uses 127.0.0.1; the 5 step
names and the Step line.
"""
from __future__ import annotations

import re

from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers16 import STEP_NAMES, TOKENS, axe_violations


def test_1_health_returns_ok(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_2_foreign_host_returns_403(client: TestClient) -> None:
    r = client.get("/", headers={"host": "evil.example"})
    assert r.status_code == 403


def test_3_token_hex_values_in_served_css(home_html: str) -> None:
    for name, value in TOKENS.items():
        assert name + ": " + value in home_html, f"missing token {name}={value}"


def test_4_no_external_urls_in_html_or_css(home_html: str, client: TestClient) -> None:
    for m in re.finditer(r'https?://[^"\'\s<>]+', home_html):
        raise AssertionError(f"external URL in HTML: {m.group(0)}")
    css = client.get("/static/htmx.min.js")
    assert css.status_code == 200
    assert "http://" not in css.text


def test_5_steps_and_step_line(home_html: str) -> None:
    for name in STEP_NAMES:
        assert name in home_html, f"missing step name {name}"
    assert "Step 1 of 5 - Saved automatically" in home_html


def test_6_html_lang_and_landmarks(home_html: str) -> None:
    assert re.search(r'<html[^>]*lang="en"', home_html)
    for tag in ("<nav", "<main", "<h1"):
        assert tag in home_html, f"missing landmark {tag}"


def test_7_launcher_uses_loopback() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parents[2] / "scripts" / "start_usf.cmd").read_text()
    assert "127.0.0.1" in text
    assert "usf.web.serve" in text


def _serve_and_visit(page: Page, path: str = "/") -> None:
    import threading
    import time

    import uvicorn
    from usf.web.app import create_app

    config = uvicorn.Config(create_app(), host="127.0.0.1", port=8123, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        try:
            import httpx

            httpx.get("http://127.0.0.1:8123/health", timeout=1.0)
            break
        except Exception:
            time.sleep(0.1)
    page.goto("http://127.0.0.1:8123" + path)


import pytest


@pytest.fixture(scope="module")
def live_page(page: Page) -> Page:
    _serve_and_visit(page)
    return page


def test_8_interactive_targets_at_least_44px(live_page: Page) -> None:
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_9_focus_visible_on_tab(live_page: Page) -> None:
    live_page.keyboard.press("Tab")
    outline = live_page.evaluate(
        "() => { const e = document.activeElement; const s = getComputedStyle(e);"
        " return s.outlineStyle + '|' + s.outlineWidth; }"
    )
    assert outline != "none|0px", f"no visible focus: {outline}"


def test_10_no_mandatory_text_input(live_page: Page) -> None:
    required = live_page.eval_on_selector_all(
        "input[required], textarea[required]", "els => els.length"
    )
    assert required == 0
    typed = live_page.eval_on_selector_all(
        "input[type=text], input[type=password], input:not([type]), textarea",
        "els => els.length",
    )
    assert typed == 0, "page has text input fields"


def test_11_axe_no_serious_or_critical(live_page: Page, axe_source: str) -> None:
    bad = [v for v in axe_violations(live_page, axe_source) if v.get("impact") in ("serious", "critical")]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_12_htmx_served_locally(client: TestClient) -> None:
    r = client.get("/static/htmx.min.js")
    assert r.status_code == 200
    assert "htmx" in r.text[:200].lower()
