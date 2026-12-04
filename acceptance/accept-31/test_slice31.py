"""Slice 4.10 manual analyst invocation acceptance tests (frozen, P7).

Covers slice 4.10: the Invoke page picks project + cell with defaults,
shows the cost pre-check before any gateway call, over-budget runs are
blocked pre-call (no gateway call recorded, no cost row), fake-gateway
runs render the result artifact (type/version/hash), live runs carry
the manual marker, FREE-LLM-not-running shows the exact message and
never starts a process, cross-project invocation is denied, and unknown
cells render the empty state. Read/state gates from P6 carry over.

DB note: the cost-row assertion runs against the fake block path (no
gateway call, no cost row written, block text rendered); the executor
service path with Postgres is exercised by unit tests, not frozen
acceptance. All tests run against service fakes; no real endpoint is
contacted.

Counts: 12 tests (manifest: accept-31 = 12).
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers31 import EMPTY_STATE_TEXT, NOT_RUNNING_MESSAGE, axe_violations

SEED_PROJECT = "00000000-0000-0000-0000-000000000001"
OTHER_PROJECT = "00000000-0000-0000-0000-000000000002"
SEED_CELL = "zz-cell-analyst"


def test_1_invoke_page_picklists_with_defaults(client: TestClient) -> None:
    r = client.get("/invoke")
    assert r.status_code == 200
    assert SEED_CELL in r.text
    assert "FREE-LLM" in r.text


def test_2_precheck_shows_budgets_before_call(client: TestClient) -> None:
    r = client.get("/invoke", params={"project": SEED_PROJECT, "cell": SEED_CELL})
    assert r.status_code == 200
    assert "budget" in r.text.lower()


def test_3_fake_run_renders_result_artifact(client: TestClient) -> None:
    r = client.post(
        "/invoke", json={"project": SEED_PROJECT, "cell": SEED_CELL}
    )
    assert r.status_code == 200
    assert "artifact" in r.text.lower()


def test_4_over_budget_blocked_pre_call(client: TestClient) -> None:
    calls: list[str] = []
    from usf.gateway import fakes as fakes_mod

    real = fakes_mod.FakeGatewayA.complete
    fakes_mod.FakeGatewayA.complete = (  # type: ignore[method-assign]
        lambda self, req: calls.append("called") or (_ for _ in ()).throw(
            AssertionError("gateway must not be called over budget")
        )
    )
    try:
        r = client.post(
            "/invoke",
            json={"project": SEED_PROJECT, "cell": SEED_CELL, "force_over": "1"},
        )
    finally:
        fakes_mod.FakeGatewayA.complete = real  # type: ignore[method-assign]
    assert r.status_code == 200
    assert calls == [], f"gateway was called over budget: {calls}"
    assert "over budget" in r.text.lower()


def test_5_blocked_run_writes_no_cost_row(client: TestClient) -> None:
    calls: list[str] = []
    from usf.gateway import fakes as fakes_mod

    real = fakes_mod.FakeGatewayA.complete
    fakes_mod.FakeGatewayA.complete = (  # type: ignore[method-assign]
        lambda self, req: calls.append("called")
    )
    try:
        r = client.post(
            "/invoke",
            json={"project": SEED_PROJECT, "cell": SEED_CELL, "force_over": "1"},
        )
    finally:
        fakes_mod.FakeGatewayA.complete = real  # type: ignore[method-assign]
    assert r.status_code == 200
    assert calls == [], f"gateway was called over budget: {calls}"
    assert "no cost row" in r.text.lower()


def test_6_live_run_carries_manual_marker(client: TestClient) -> None:
    r = client.post(
        "/invoke",
        json={"project": SEED_PROJECT, "cell": SEED_CELL, "provider": "LIVE"},
    )
    assert r.status_code == 200
    assert "manual" in r.text.lower()


def test_7_not_running_message_no_start(live_page: Page, base: str) -> None:
    import subprocess

    calls: list[list[str]] = []
    real_popen = subprocess.Popen

    def spy(*args: object, **kwargs: object) -> object:
        calls.append([str(a) for a in args])
        return real_popen(*args, **kwargs)

    subprocess.Popen = spy  # type: ignore[assignment]
    try:
        live_page.goto(base + "/invoke")
        assert NOT_RUNNING_MESSAGE in live_page.content()
    finally:
        subprocess.Popen = real_popen
    assert calls == [], f"app tried to start a process: {calls}"


def test_8_cross_project_denied(client: TestClient) -> None:
    r = client.post(
        "/invoke", json={"project": OTHER_PROJECT, "cell": SEED_CELL}
    )
    assert r.status_code in (401, 403, 404)


def test_9_unknown_cell_empty_state(client: TestClient) -> None:
    r = client.get("/invoke", params={"cell": "zz-missing-cell"})
    assert r.status_code == 200
    assert EMPTY_STATE_TEXT in r.text


def test_10_axe_clean_on_invoke(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/invoke")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_11_targets_44px_on_invoke(live_page: Page, base: str) -> None:
    live_page.goto(base + "/invoke")
    boxes = live_page.eval_on_selector_all(
        "button, a, input, select, textarea",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_12_click_only_path_to_invoke(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/invoke"]')
    assert "/invoke" in live_page.url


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
    return _serve(8141)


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
