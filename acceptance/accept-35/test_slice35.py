"""Slice 4.14 single-source acceptance tests (frozen, P8).

Covers slice 4.14: web-displayed budget text equals the service value in
usf/services/cost.py (single source, read-only import); seed constants
live in usf/web/fixtures.py; state files honor USF_STATE_DIR (temp folder
in tests, checkout untouched); a plain-words trust note sits at the top
of usf/web/session.py and usf/web/serve.py.

DB note: all tests are DB-free with fakes. State-dir tests use tmp_path
and never touch the checkout. No real endpoint is contacted.

Counts: 10 tests (manifest: accept-35 = 10).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Page

from .helpers35 import TRUST_MARKERS, axe_violations

REPO_ROOT = Path(__file__).resolve().parents[2]

BUDGET_TEXT_MARKERS = ("cell 1000 tokens", "agent 500 tokens")
SEED_IDS = ("zz-artifact-1", "zz-cell-analyst", "zz-agent")


def test_1_budget_text_matches_service_value(client: TestClient) -> None:
    from usf.services import cost as cost_mod

    cell = cost_mod.WEB_DISPLAY_BUDGET_CELL
    agent = cost_mod.WEB_DISPLAY_BUDGET_AGENT
    r = client.get("/invoke")
    assert r.status_code == 200
    assert f"cell {cell.tokens} tokens / {cell.cost_usd} USD" in r.text
    assert f"agent {agent.tokens} tokens / {agent.cost_usd} USD" in r.text


def test_2_costs_page_budget_matches_service(client: TestClient) -> None:
    from usf.services import cost as cost_mod

    cell = cost_mod.WEB_DISPLAY_BUDGET_CELL
    r = client.get("/costs")
    assert r.status_code == 200
    assert f"cell {cell.tokens} tokens / {cell.cost_usd} USD" in r.text


def test_3_fixtures_module_holds_seeds() -> None:
    from usf.web import fixtures as fixtures_mod

    for seed in SEED_IDS:
        found = any(
            seed in str(value)
            for value in vars(fixtures_mod).values()
            if isinstance(value, str)
        )
        assert found, f"seed {seed} not in usf/web/fixtures.py"


def test_4_other_project_id_in_fixtures() -> None:
    from usf.web import fixtures as fixtures_mod

    assert "00000000-0000-0000-0000-000000000002" in vars(fixtures_mod).values()


def test_5_state_dir_honored(isolated_state: Path) -> None:
    import usf.web.progress as progress_mod
    import usf.web.session as session_mod

    progress_mod.save_step(2)
    session_mod.ensure_admin_actor()
    names = sorted(p.name for p in isolated_state.iterdir())
    assert "wizard-state.json" in names, names
    assert "session-actors.json" in names, names


def test_6_checkout_untouched(isolated_state: Path) -> None:
    import hashlib

    import usf.web.progress as progress_mod

    assert progress_mod.STATE_FILE.parent == isolated_state
    web_dir = REPO_ROOT / "usf" / "web"
    checkout_state = web_dir / "wizard-state.json"
    checkout_actors = web_dir / "session-actors.json"
    before_hash = (
        hashlib.sha256(checkout_state.read_bytes()).hexdigest()
        if checkout_state.exists()
        else None
    )
    before_files = set(p.name for p in web_dir.iterdir())
    progress_mod.save_step(3)
    after_files = set(p.name for p in web_dir.iterdir())
    assert after_files == before_files, f"checkout changed: {after_files ^ before_files}"
    if before_hash is not None:
        assert (
            hashlib.sha256(checkout_state.read_bytes()).hexdigest() == before_hash
        )
    _ = checkout_actors


def test_7_trust_note_in_session() -> None:
    text = (REPO_ROOT / "usf" / "web" / "session.py").read_text(encoding="utf-8").lower()
    for marker in TRUST_MARKERS:
        assert marker.lower() in text, f"session.py missing: {marker}"


def test_8_trust_note_in_serve() -> None:
    text = (REPO_ROOT / "usf" / "web" / "serve.py").read_text(encoding="utf-8").lower()
    for marker in TRUST_MARKERS:
        assert marker.lower() in text, f"serve.py missing: {marker}"


def test_9_seed_ids_render_on_pages(client: TestClient) -> None:
    r = client.get("/approvals")
    assert r.status_code == 200
    assert "zz-artifact-1" in r.text
    r = client.get("/invoke")
    assert r.status_code == 200
    assert "zz-cell-analyst" in r.text


def test_10_axe_clean_on_costs(live_page: Page, base: str, axe_source: str) -> None:
    live_page.goto(base + "/costs")
    bad = [
        v
        for v in axe_violations(live_page, axe_source)
        if v.get("impact") in ("serious", "critical")
    ]
    assert bad == [], f"axe violations: {[v.get('id') for v in bad]}"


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
    return _serve(8145)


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
