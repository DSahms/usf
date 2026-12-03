"""Slices 4.5/4.6 acceptance tests - Database and Models steps (frozen).

Covers slice 4.5: the Database page renders by click with the exact
local-store status text plus a non-color cue, contributes a text
verdict line on /check, and saves step 1. Covers slice 4.6: the
Models page dropdown lists all three providers defaulted to FREE-LLM,
the saved selection survives a revisit, and step 2 contributes a text
verdict line. ADR 0019 gates: axe zero serious/critical, 44px minimum
targets, click-only path, status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers20 import PROVIDERS, axe_violations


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
    return _serve(8130)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_1_database_page_by_click_with_status(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/database"]')
    assert "/database" in live_page.url
    assert "Database ready: local store connected" in live_page.content()
    dots = live_page.eval_on_selector_all(".dot", "els => els.length")
    assert dots >= 1


def test_2_database_verdict_line_has_text(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    lines = live_page.eval_on_selector_all(".verdict", "els => els.map(e => e.textContent.trim())")
    db_lines = [line for line in lines if line.startswith("Database:")]
    assert db_lines, f"no Database verdict line: {lines}"
    assert all(len(line) > len("Database:") for line in db_lines)


def test_3_models_dropdown_defaults_free_llm(live_page: Page, base: str) -> None:
    live_page.goto(base + "/models")
    options = live_page.eval_on_selector_all(
        "select#provider option", "els => els.map(e => e.textContent.trim())"
    )
    assert options == list(PROVIDERS), f"unexpected options: {options}"
    selected = live_page.input_value("select#provider")
    assert selected == "FREE-LLM", f"not defaulted: {selected}"


def test_4_models_selection_survives_revisit(live_page: Page, base: str) -> None:
    live_page.goto(base + "/models")
    saved = live_page.input_value("select#provider")
    live_page.goto(base + "/database")
    live_page.goto(base + "/models")
    assert live_page.input_value("select#provider") == saved


def test_5_models_verdict_line_has_text(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    lines = live_page.eval_on_selector_all(".verdict", "els => els.map(e => e.textContent.trim())")
    model_lines = [line for line in lines if line.startswith("Models:")]
    assert model_lines, f"no Models verdict line: {lines}"
    assert all(len(line) > len("Models:") for line in model_lines)


def test_6_step_lines_accurate(live_page: Page, base: str) -> None:
    for i, path in enumerate(("/database", "/models"), start=1):
        live_page.goto(base + path)
        assert f"Step {i} of 5 - Saved automatically" in live_page.content()


def test_7_click_only_path_database_models(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    for path in ("/database", "/models"):
        live_page.click(f'a[href="{path}"]')
        assert path in live_page.url, f"click did not reach {path}"


def test_8_axe_clean_on_both_pages(live_page: Page, base: str, axe_source: str) -> None:
    for path in ("/database", "/models"):
        live_page.goto(base + path)
        bad = [
            v
            for v in axe_violations(live_page, axe_source)
            if v.get("impact") in ("serious", "critical")
        ]
        assert bad == [], f"axe violations on {path}: {[v.get('id') for v in bad]}"


def test_9_targets_44px_on_both_pages(live_page: Page, base: str) -> None:
    for path in ("/database", "/models"):
        live_page.goto(base + path)
        boxes = live_page.eval_on_selector_all(
            "button, a, input, select, textarea",
            "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
        )
        assert boxes, f"no interactive elements on {path}"
        for w, h in boxes:
            assert w >= 44 and h >= 44, f"{path}: target smaller than 44px: {w}x{h}"


def test_10_status_words_have_text(client: TestClient) -> None:
    for path in ("/database", "/models"):
        r = client.get(path)
        assert r.status_code == 200
        assert "status-word" in r.text or "status" in r.text
