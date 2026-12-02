"""Slice 7.5 acceptance tests — walking skeleton + interface freeze.

Amendment Ruling 12:
- Tests 2 and 3: query column is `projects.id`, not `project_id`.
- Test 4: frozen interface check introspects `Contract.__annotations__` for
  SCHEMA_VERSION and CONTRACT_TYPE (bare ClassVar annotations do not appear
  in dir()).
"""
from __future__ import annotations
import subprocess
import sys
from pathlib import Path
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]


def _run_demo(name: str, text_input: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "usf.cli", "demo-echo", "--name", name, "--text", text_input],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )


def test_1_echo_demo_exits_zero(clean_state: None) -> None:
    r = _run_demo("smoke-1", "hello world")
    assert r.returncode == 0, f"exit {r.returncode}: stdout={r.stdout!r} stderr={r.stderr!r}"


def test_2_echo_demo_records_events(session: Session, clean_state: None) -> None:
    r = _run_demo("smoke-2", "hello world")
    assert r.returncode == 0, f"exit {r.returncode}: {r.stderr}"
    row = session.execute(
        text("SELECT id FROM projects WHERE name = :n ORDER BY created_at DESC LIMIT 1"),
        {"n": "smoke-2"},
    ).one()
    pid = row.id
    types = [
        row[0] for row in session.execute(
            text("SELECT event_type FROM events WHERE project_id = :p ORDER BY created_at"),
            {"p": pid},
        ).all()
    ]
    assert "execution.started" in types, f"missing execution.started in {types}"
    assert "demo.echo.completed" in types, f"missing demo.echo.completed in {types}"


def test_3_echo_demo_admits_artifact(session: Session, clean_state: None) -> None:
    r = _run_demo("smoke-3", "the input text")
    assert r.returncode == 0, f"exit {r.returncode}: {r.stderr}"
    row = session.execute(
        text("SELECT id FROM projects WHERE name = :n ORDER BY created_at DESC LIMIT 1"),
        {"n": "smoke-3"},
    ).one()
    pid = row.id
    art = session.execute(
        text("SELECT artifact_id, type FROM artifacts WHERE project_id = :p"),
        {"p": pid},
    ).one()
    assert art.type == "echo"
    from usf.services.artifacts import PgArtifactStore
    store = PgArtifactStore()
    view = store.read(session, art.artifact_id)
    assert view.content == b"the input text"


def test_4_frozen_interfaces_present(session: Session, clean_state: None) -> None:
    """The six frozen interfaces must expose their documented members.
    Removing/renaming any listed member requires ADR 0009 amendment procedure.
    ClassVar annotations on Contract are checked via __annotations__ since
    bare annotations do not appear in dir()."""
    from usf.services.workflow_engine import WorkflowEngine
    from usf.services.event_writer import EventWriter
    from usf.services.artifacts import ArtifactStore
    from usf.contracts.base import Contract
    from usf.executor import Executor
    from usf.settings import Settings

    workflow_methods = {"start", "signal", "query", "cancel", "get_history"}
    assert workflow_methods <= set(dir(WorkflowEngine)), \
        f"WorkflowEngine missing: {workflow_methods - set(dir(WorkflowEngine))}"

    assert "write" in dir(EventWriter), "EventWriter.write missing"

    artifact_methods = {
        "register", "read", "read_scoped", "approve",
        "get_parents", "get_children", "list_orphans",
    }
    assert artifact_methods <= set(dir(ArtifactStore)), \
        f"ArtifactStore missing: {artifact_methods - set(dir(ArtifactStore))}"

    ann = Contract.__annotations__
    assert "SCHEMA_VERSION" in ann, f"Contract missing SCHEMA_VERSION annotation; ann={list(ann)}"
    assert "CONTRACT_TYPE" in ann, f"Contract missing CONTRACT_TYPE annotation; ann={list(ann)}"
    assert "from_previous" in dir(Contract), "Contract.from_previous missing"

    assert "execute" in dir(Executor), "Executor.execute missing"

    assert Settings is not None


def test_5_echo_cell_returns_input_unchanged() -> None:
    from usf.cells.echo import EchoCell
    cell = EchoCell()
    assert cell.invoke(b"abc") == b"abc"
    assert cell.invoke(b"") == b""
    payload = b"line1\nline2\n"
    assert cell.invoke(payload) == payload


def test_6_fake_gateway_deterministic() -> None:
    from usf.gateway.fake import FakeGateway
    gw = FakeGateway()
    r1 = gw.call(messages=[{"role": "user", "content": "hi"}])
    r2 = gw.call(messages=[{"role": "user", "content": "hi"}])
    assert r1.content == r2.content
    assert r1.content == "hi"