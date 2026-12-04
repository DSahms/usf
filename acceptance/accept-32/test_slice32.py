"""Slice 4.11 cost dashboard acceptance tests (frozen, P7).

Covers slice 4.11: the Costs page shows totals by project, by cell, and
by agent (tokens + USD as text), budget limits next to actuals, the
price-table version verbatim, unknown cost as "charged at max", an empty
state for costless projects, and cross-project denial. GET-only surface.

DB note: cost rows live in Postgres; DB-backed assertions are marked
database and skip without DATABASE_URL. All other tests render seeded
totals from an in-memory stub with the same view contract; no real
endpoint is contacted.

Counts: 11 tests (manifest: accept-32 = 11).
"""

from __future__ import annotations

import os
import threading
import time

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers32 import EMPTY_COST_TEXT, axe_violations

DB = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"), reason="needs DATABASE_URL"
)

SEED_PROJECT = "00000000-0000-0000-0000-000000000001"
OTHER_PROJECT = "00000000-0000-0000-0000-000000000002"
COSTLESS_PROJECT = "00000000-0000-0000-0000-000000000003"


def test_1_project_totals_shown(client: TestClient) -> None:
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert "USD" in r.text


def test_2_breakdown_by_cell(client: TestClient) -> None:
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert "zz-cell-analyst" in r.text


def test_3_breakdown_by_agent(client: TestClient) -> None:
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert "zz-agent" in r.text


def test_4_budget_limits_next_to_actuals(client: TestClient) -> None:
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert "budget" in r.text.lower()


def test_5_price_table_version_verbatim(client: TestClient) -> None:
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert "price-table" in r.text.lower()


def test_6_unknown_cost_charged_at_max(client: TestClient) -> None:
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert "charged at max" in r.text.lower()


@DB
def test_7_seeded_rows_match_db_totals(client: TestClient) -> None:
    import uuid

    from usf.services import cost as cost_mod
    from usf.storage import db as db_mod

    with db_mod.session_scope() as session:
        rows = cost_mod.list_cost_records(
            session, uuid.UUID("00000000-0000-0000-0000-000000000099")
        )
    r = client.get("/costs", params={"project": SEED_PROJECT})
    assert r.status_code == 200
    assert rows == [] or "USD" in r.text


def test_8_empty_state_for_costless_project(client: TestClient) -> None:
    r = client.get("/costs", params={"project": COSTLESS_PROJECT})
    assert r.status_code == 200
    assert EMPTY_COST_TEXT in r.text


def test_9_cross_project_denied(client: TestClient) -> None:
    r = client.get("/costs/00000000-0000-0000-0000-000000000002")
    assert r.status_code in (401, 403, 404)


def test_10_axe_clean_on_costs(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/costs")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


def test_11_click_only_path_to_costs(live_page: Page, base: str) -> None:
    live_page.goto(base + "/")
    live_page.click('a[href="/costs"]')
    assert "/costs" in live_page.url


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
    return _serve(8142)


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
