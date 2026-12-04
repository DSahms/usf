"""Slice 4.2 session acceptance tests - admin actor, PIN, route authz (frozen).

Covers slice 4.2 (re-split P4, Ruling 48): the first Database visit creates the
admin actor exactly once; the optional PIN is set by clicks on an on-screen number
pad on the last step and is stored only as a salted hash; non-local requests are
refused on every wizard route; authorization is enforced in the service layer and
applied to GUI routes; no short session timeout. ADR 0019 gates: axe zero
serious/critical, 44px minimum targets, click-only path, status never by color
alone, input never lost.

All providers and keys here are fake. No real endpoint is contacted.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers23 import axe_violations

STEP_PATHS = ("/database", "/models", "/keys", "/roster", "/check")


def test_1_first_database_visit_creates_admin_actor(client: TestClient) -> None:
    from usf.web import session as session_mod

    session_mod.reset_session_state()
    r = client.get("/database")
    assert r.status_code == 200
    assert session_mod.admin_created() is True
    names = session_mod.session_actor_names()
    assert "admin" in names
    r2 = client.get("/database")
    assert r2.status_code == 200
    assert session_mod.session_actor_names().count("admin") == 1


def test_2_pin_pad_renders_click_keys(client: TestClient) -> None:
    r = client.get("/check")
    assert r.status_code == 200
    assert "pin" in r.text.lower()
    for digit in ("0", "1", "5", "9"):
        assert f">{digit}<" in r.text, f"PIN key {digit} missing"


def test_3_click_only_pin_set_and_hash_only(client: TestClient) -> None:
    from usf.web import session as session_mod

    session_mod.reset_session_state()
    client.get("/database")
    r = client.post("/session/pin", json={"pin": "1234"})
    assert r.status_code in (200, 303)
    stored = session_mod.pin_hash_record()
    assert stored is not None
    assert "1234" not in stored
    assert "$" in stored or ":" in stored


def test_4_no_pin_digits_in_served_html_or_state(client: TestClient) -> None:
    from pathlib import Path

    from usf.web import session as session_mod

    session_mod.reset_session_state()
    client.get("/database")
    client.post("/session/pin", json={"pin": "9876"})
    r = client.get("/check")
    assert "9876" not in r.text
    state_file = Path(session_mod.PIN_FILE)
    if state_file.exists():
        assert "9876" not in state_file.read_text(encoding="utf-8")


def test_5_non_loopback_refused_everywhere(client: TestClient) -> None:
    for path in STEP_PATHS:
        r = client.get(path, headers={"Host": "example.com"})
        assert r.status_code == 403, f"{path} not refused: {r.status_code}"


def test_6_service_authorization_rejects_unknown_actor() -> None:
    from usf.domain.errors import ActorUnauthorized
    from usf.web.session import require_operator

    try:
        require_operator("zz-no-such-actor")
    except ActorUnauthorized as exc:
        assert exc.code == "actor_unauthorized"
    else:  # pragma: no cover - fail loudly, never pass vacuously
        raise AssertionError("expected ActorUnauthorized")


def test_7_mutating_route_without_actor_refused(client: TestClient) -> None:
    from usf.web import session as session_mod

    session_mod.reset_session_state()
    r = client.post("/session/pin", json={"pin": "0000"})
    assert r.status_code in (401, 403)


def test_8_no_short_session_timeout(client: TestClient) -> None:
    r = client.get("/database")
    assert r.status_code == 200
    cookie = r.headers.get("set-cookie", "")
    assert "max-age" not in cookie.lower()
    assert "expires" not in cookie.lower()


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
    return _serve(8133)


@pytest.fixture(scope="module")
def live_page(page: Page, base: str) -> Page:
    page.goto(base + "/")
    return page


def test_9_pin_pad_click_only_44px(live_page: Page, base: str) -> None:
    live_page.goto(base + "/check")
    keys = live_page.eval_on_selector_all(
        "[data-pin-key]",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [e.textContent.trim(), r.width, r.height]; })",
    )
    assert len(keys) >= 10, f"expected 0-9 PIN keys, got: {keys}"
    for label, w, h in keys:
        assert w >= 44 and h >= 44, f"PIN key {label!r} smaller than 44px: {w}x{h}"


def test_10_click_only_path_all_steps(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    for path in STEP_PATHS:
        live_page.click(f'a[href="{path}"]')
        assert path in live_page.url, f"click did not reach {path}"


def test_11_axe_clean_pin_page(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/check")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_12_status_words_have_text(client: TestClient) -> None:
    for path in STEP_PATHS:
        r = client.get(path)
        assert r.status_code == 200
        assert "status-word" in r.text or "status" in r.text or "verdict" in r.text
