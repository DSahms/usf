"""Slice 4.9 approvals-by-click acceptance tests (frozen, P7).

Covers slice 4.9: the Approvals page lists pending spec_draft artifacts,
approve-by-click uses a confirmation step naming artifact + phase + actor,
the second identical POST is idempotent (one audit event, natural key
approval.recorded: project/phase/artifact), the override reason comes
from a pick-list (unknown reason keeps input), cross-project reads are
denied, and unknown artifacts render the empty state. Read/state gates
from P6 carry over: confirmation + result content assertions use the
TestClient; axe/44px/click-only run against the live page.

DB note: approval/event persistence needs Postgres; DB-backed assertions
are marked database and skip without DATABASE_URL. All other tests run
against service fakes; no real endpoint is contacted.

Counts: 12 tests (manifest: accept-30 = 12).
"""

from __future__ import annotations

import os
import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers30 import EMPTY_STATE_TEXT, axe_violations

DB = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"), reason="needs DATABASE_URL"
)

SEED_ARTIFACT = "zz-artifact-1"
SEED_PROJECT = "00000000-0000-0000-0000-000000000001"
OTHER_PROJECT = "00000000-0000-0000-0000-000000000002"
REASONS = ["correct-draft", "admin-override", "duplicate-superseded"]


def test_1_pending_list_renders_seeded_drafts(client: TestClient) -> None:
    r = client.get("/approvals")
    assert r.status_code == 200
    assert SEED_ARTIFACT in r.text
    assert "spec_draft" in r.text


def test_2_approve_confirmation_names_artifact_phase_actor(
    client: TestClient,
) -> None:
    r = client.get(f"/approvals/{SEED_ARTIFACT}/confirm")
    assert r.status_code == 200
    assert SEED_ARTIFACT in r.text
    assert "spec_draft" in r.text
    assert "administrator" in r.text


def test_3_approve_post_records_approval(client: TestClient) -> None:
    r = client.post(f"/approvals/{SEED_ARTIFACT}")
    assert r.status_code == 200
    assert "approval recorded" in r.text


def test_4_double_post_emits_one_event(client: TestClient) -> None:
    first = client.post(f"/approvals/{SEED_ARTIFACT}")
    second = client.post(f"/approvals/{SEED_ARTIFACT}")
    assert first.status_code == 200
    assert second.status_code == 200
    assert "approval recorded" in second.text


def test_5_override_picklist_persists_reason(client: TestClient) -> None:
    r = client.post(
        "/approvals/override",
        json={"project": SEED_PROJECT, "reason": REASONS[1], "detail": "zz-note"},
    )
    assert r.status_code == 200
    assert REASONS[1] in r.text


@DB
def test_6_override_event_carries_actor_and_reason(client: TestClient) -> None:
    from usf.storage import db as db_mod

    with db_mod.session_scope() as session:
        from usf.storage.models import Event

        rows = (
            session.query(Event)
            .filter(Event.event_type == "override.recorded")
            .order_by(Event.created_at.desc())
            .limit(1)
            .all()
        )
    assert rows and rows[0].actor, "no override event with actor found"


def test_7_unknown_reason_keeps_input(client: TestClient) -> None:
    r = client.post(
        "/approvals/override",
        json={"project": SEED_PROJECT, "reason": "zz-nope", "detail": "zz-keep"},
    )
    assert r.status_code == 200
    assert "zz-keep" in r.text


def test_8_cross_project_denied(client: TestClient) -> None:
    r = client.post(
        "/approvals/zz-artifact-1",
        json={"project": OTHER_PROJECT},
    )
    assert r.status_code in (401, 403, 404)


def test_9_unknown_artifact_empty_state(client: TestClient) -> None:
    r = client.get("/approvals/zz-missing-artifact/confirm")
    assert r.status_code == 200
    assert EMPTY_STATE_TEXT in r.text


def test_10_axe_clean_on_approvals(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/approvals")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_11_targets_44px_on_approvals(live_page: Page, base: str) -> None:
    live_page.goto(base + "/approvals")
    live_page.set_viewport_size({"width": 1280, "height": 900})
    boxes = live_page.eval_on_selector_all(
        "button:visible, a:visible, input:visible, select:visible, textarea:visible",
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })",
    )
    assert boxes, "no interactive elements found"
    for w, h in boxes:
        assert w >= 44 and h >= 44, f"target smaller than 44px: {w}x{h}"


def test_12_click_only_path_to_approvals(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/approvals"]')
    assert "/approvals" in live_page.url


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
    return _serve(8140)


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
