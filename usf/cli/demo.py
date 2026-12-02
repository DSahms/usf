"""Demo-echo walking-skeleton command (Slice 7.5).

Exercises the full stack end to end in one CLI transaction: create project,
start workflow, run EchoCell, register artifact, emit completion event.
"""

from __future__ import annotations

import sys
import uuid
from datetime import UTC, datetime

import click
import uuid6

from usf.cells.echo import EchoCell
from usf.correlation import bind, new_correlation_id
from usf.services.artifacts import PgArtifactStore
from usf.services.event_writer import PgEventWriter
from usf.services.workflow_engine import PgWorkflowEngine
from usf.storage.db import session_scope
from usf.storage.models import Event
from usf.storage.repositories.projects import create as create_project


@click.command("demo-echo")
@click.option("--name", required=True, help="Project name for the demo run.")
@click.option("--text", required=True, help="Input text echoed through the stack.")
def demo_echo(name: str, text: str) -> None:
    """Run the echo walking skeleton and print the resulting artifact id."""
    try:
        cid = new_correlation_id()
        with bind(cid), session_scope() as session:
            proj = create_project(session, name=name, phase="intake")
            snap = PgWorkflowEngine().start(session, proj.id)
            output = EchoCell().invoke(text.encode("utf-8"))
            art = PgArtifactStore().register(
                session,
                project_id=proj.id,
                type="echo",
                schema_version="v1",
                content=output,
                parents=[],
                creator="cli",
            )
            PgEventWriter(scoped_project_id=proj.id).write(
                session,
                Event(
                    event_id=uuid6.uuid7(),
                    project_id=proj.id,
                    event_type="demo.echo.completed",
                    event_version=1,
                    correlation_id=uuid.UUID(cid),
                    causation_id=None,
                    actor="cli",
                    workflow_execution_id=snap.execution_id,
                    config_versions=None,
                    payload={"artifact_id": str(art.artifact_id)},
                    created_at=datetime.now(UTC),
                ),
            )
        click.echo(f"OK artifact_id={art.artifact_id}")
    except Exception as exc:
        click.echo(f"demo-echo failed: {exc}", err=True)
        sys.exit(1)
