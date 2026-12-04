"""Slices 4.7/4.8 acceptance tests - Keys, Roster, Check everything (frozen).

Covers slice 4.7: the Keys page masks the paste-only key field with no
value in served HTML and offers Paste/Test buttons; the Roster page
gives each entry its own provider dropdown defaulted to FREE-LLM; a
field error never clears other input; both steps contribute text
verdict lines. Covers slice 4.8: the Check page renders five text
verdict lines plus an overall verdict, shows the exact FREE-LLM-not-
running message with no start attempt, and is reachable by click. ADR
0019 gates: axe zero serious/critical, 44px minimum targets, click-
only path, status never by color alone.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers21 import NOT_RUNNING_MESSAGE, axe_violations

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
    return _serve(8131)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_1_key_field_masked_no_value(client: TestClient) -> None:
    r = client.get("/keys")
    assert r.status_code == 200
    assert 'type="password"' in r.text
    assert "value=" not in r.text


def test_2_key_page_has_paste_and_test(live_page: Page, base: str) -> None:
    live_page.goto(base + "/keys")
    assert live_page.locator("button#paste-key").count() == 1
    assert live_page.locator("button#test-key").count() == 1


def test_3_roster_dropdowns_default_free_llm(live_page: Page, base: str) -> None:
    live_page.goto(base + "/roster")
    values = live_page.eval_on_selector_all(
        "select#provider", "els => els.map(e => e.value || e.getAttribute('data-selected'))"
    )
    assert values, "no roster dropdown found"
    for value in values:
        assert value == "FREE-LLM", f"roster dropdown not defaulted: {value}"


def test_4_field_error_keeps_other_input(live_page: Page, base: str) -> None:
    live_page.goto(base + "/keys")
    before = live_page.input_value("select#provider")
    live_page.click("button#test-key")
    assert live_page.input_value("select#provider") == before


def test_5_keys_roster_verdict_lines_have_text(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    lines = live_page.eval_on_selector_all(".verdict", "els => els.map(e => e.textContent.trim())")
    for prefix in ("Keys:", "Roster:"):
        matches = [line for line in lines if line.startswith(prefix)]
        assert matches, f"no {prefix} verdict line: {lines}"
        assert all(len(line) > len(prefix) for line in matches)


def test_6_five_verdicts_plus_status(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    lines = live_page.eval_on_selector_all(".verdict", "els => els.map(e => e.textContent.trim())")
    assert len(lines) >= 5, f"expected one verdict per step, got: {lines}"
    assert all(len(line) > 0 for line in lines)
    statuses = live_page.eval_on_selector_all(
        ".status", "els => els.map(e => e.textContent.trim())"
    )
    assert any(len(s) > 0 for s in statuses), "no overall status text found"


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


def test_8_click_only_path_to_check(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    for path in STEP_PATHS:
        live_page.click(f'a[href="{path}"]')
        assert path in live_page.url, f"click did not reach {path}"


def test_9_axe_clean_on_keys_roster_check(live_page: Page, base: str, axe_source: str) -> None:
    for path in ("/keys", "/roster", "/check"):
        live_page.goto(base + path)
        bad = [
            v
            for v in axe_violations(live_page, axe_source)
            if v.get("impact") in ("serious", "critical")
        ]
        assert bad == [], f"axe violations on {path}: {[v.get('id') for v in bad]}"


def test_10_targets_44px_on_three_pages(live_page: Page, base: str) -> None:
    for path in ("/keys", "/roster", "/check"):
        live_page.goto(base + path)
        boxes = live_page.eval_on_selector_all(
            "button, a, input, select, textarea",
            "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
        )
        assert boxes, f"no interactive elements on {path}"
        for w, h in boxes:
            assert w >= 44 and h >= 44, f"{path}: target smaller than 44px: {w}x{h}"


def test_11_no_key_material_in_source(client: TestClient) -> None:
    import re

    for path in STEP_PATHS:
        r = client.get(path)
        assert r.status_code == 200
        assert "zz-fake-key" not in r.text
        # Secret-bearing fields (password inputs) must carry no value;
        # non-secret inputs (e.g. a pasted base URL) may use value=.
        for tag in re.findall(r"<input[^>]*>", r.text, flags=re.IGNORECASE):
            lowered = tag.lower()
            assert "zz-fake-key" not in lowered
            if 'type="password"' in lowered or "password" in lowered:
                assert "value=" not in lowered, f"secret value on {path}: {tag}"
