"""Intake CLI: create a project, start its workflow, admit the brief (Slice 13a)."""

from __future__ import annotations

import sys
from datetime import UTC, datetime

import click
import uuid6
from sqlalchemy.orm import Session

from usf.domain.errors import ConfigNotFound
from usf.services import actors
from usf.services.actors import ActorView
from usf.services.artifacts import PgArtifactStore
from usf.services.event_writer import PgEventWriter
from usf.services.workflow_engine import PgWorkflowEngine
from usf.storage.db import session_scope
from usf.storage.models import Event
from usf.storage.repositories.projects import create as create_project


def _require_actor(
    session: Session, ctx: click.Context, *, require_role: str | None = None
) -> ActorView:
    name = (ctx.obj or {}).get("actor_name")
    if name is None:
        raise click.ClickException("actor required")
    try:
        view = actors.get_actor(session, name)
    except ConfigNotFound as exc:
        raise click.ClickException(f"unknown_actor: {name}") from exc
    if require_role is not None and view.role != require_role:
        raise click.ClickException(
            f"actor_unauthorized: {name} has role {view.role}, requires {require_role}"
        )
    return view


@click.group("intake")
def intake() -> None:
    """Intake commands."""


@intake.command("create")
@click.option("--name", required=True, help="Project name for the intake.")
@click.option("--brief", default=None, help="Brief text.")
@click.option(
    "--brief-file",
    default=None,
    type=click.Path(exists=True),
    help="Path to a file holding the brief text.",
)
def create(name: str, brief: str | None, brief_file: str | None) -> None:
    """Create a project from a brief and print its project id."""
    if brief is not None and brief_file is None:
        text = brief
    elif brief is None and brief_file is not None:
        with open(brief_file, encoding="utf-8") as handle:
            text = handle.read()
    else:
        raise click.ClickException("exactly one of --brief or --brief-file is required")
    try:
        with session_scope() as session:
            actor = _require_actor(session, click.get_current_context())
            proj = create_project(session, name=name, phase="intake")
            PgWorkflowEngine().start(session, proj.id)
            PgArtifactStore().register(
                session,
                project_id=proj.id,
                type="intake",
                schema_version="1.0.0",
                content=text.encode("utf-8"),
                parents=[],
                creator=actor.name,
            )
            writer = PgEventWriter(scoped_project_id=proj.id)
            now = datetime.now(UTC)
            writer.write(
                session,
                Event(
                    event_id=uuid6.uuid7(),
                    project_id=proj.id,
                    event_type="project.created",
                    event_version=1,
                    correlation_id=uuid6.uuid7(),
                    causation_id=None,
                    actor=actor.name,
                    workflow_execution_id=None,
                    config_versions=None,
                    payload={"project_id": str(proj.id), "name": name},
                    created_at=now,
                ),
            )
            writer.write(
                session,
                Event(
                    event_id=uuid6.uuid7(),
                    project_id=proj.id,
                    event_type="artifact.admitted",
                    event_version=1,
                    correlation_id=uuid6.uuid7(),
                    causation_id=None,
                    actor=actor.name,
                    workflow_execution_id=None,
                    config_versions=None,
                    payload={"project_id": str(proj.id), "type": "intake"},
                    created_at=now,
                ),
            )
            project_id = proj.id
        click.echo(f"project_id={project_id}")
    except click.ClickException:
        raise
    except Exception as exc:
        click.echo(f"intake create failed: {exc}", err=True)
        sys.exit(1)
