"""Slice 7.5 integration test — demo-echo CLI end to end on remote PostgreSQL."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_env_local() -> None:
    path = REPO_ROOT / ".env.local"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    _load_env_local()
    url = os.environ.get("DATABASE_URL")
    assert url, "DATABASE_URL must be set for test_echo_demo"
    eng = create_engine(url, future=True)
    try:
        yield eng
    finally:
        eng.dispose()


def _clean(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM outbox"))
        conn.execute(text("DELETE FROM events"))
        conn.execute(text("DELETE FROM artifact_parents"))
        conn.execute(text("DELETE FROM artifacts"))
        conn.execute(text("DELETE FROM workflow_executions"))
        conn.execute(text("DELETE FROM idempotency_keys"))
        conn.execute(text("DELETE FROM projects"))


def test_demo_echo_end_to_end(engine: Engine, tmp_path: Path) -> None:
    _load_env_local()
    os.environ["USF_CAS_ROOT"] = str(tmp_path / "cas-demo")
    name = f"demo-it-{uuid.uuid4().hex[:8]}"
    _clean(engine)
    r = subprocess.run(
        [sys.executable, "-m", "usf.cli", "demo-echo", "--name", name, "--text", "ping"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, f"exit {r.returncode}: {r.stderr}"
    assert "OK artifact_id=" in r.stdout
    with engine.connect() as conn:
        pid = conn.execute(
            text("SELECT id FROM projects WHERE name = :n"),
            {"n": name},
        ).scalar_one()
        art_type = conn.execute(
            text("SELECT type FROM artifacts WHERE project_id = :p"),
            {"p": pid},
        ).scalar_one()
        assert art_type == "echo"
        types = [
            row[0]
            for row in conn.execute(
                text("SELECT event_type FROM events WHERE project_id = :p"),
                {"p": pid},
            ).all()
        ]
    assert "execution.started" in types
    assert "demo.echo.completed" in types
    _clean(engine)
