"""Approval CLI: approve a spec_draft artifact (Slice 13b, admin only)."""

from __future__ import annotations

import sys
import uuid
from datetime import UTC, datetime

import click
import uuid6
from sqlalchemy import select
from sqlalchemy.orm import Session

from usf.domain.errors import ConfigNotFound
from usf.services import actors
from usf.services.actors import ActorView
from usf.services.artifacts import PgArtifactStore
from usf.services.event_writer import PgEventWriter
from usf.services.idempotency import get_or_execute, key_hash
from usf.services.workflow_engine import PgWorkflowEngine
from usf.storage.db import session_scope
from usf.storage.models import Artifact, Event, IdempotencyKey, WorkflowExecution

_OPERATION = "approval.recorded"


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


@click.group("approve")
def approve() -> None:
    """Approval commands."""


@approve.command("draft")
@click.option("--project", required=True, help="Project id.")
@click.option("--artifact-id", required=True, help="Spec-draft artifact id.")
def draft(project: str, artifact_id: str) -> None:
    """Approve a spec_draft artifact and transition to specification_approval."""
    try:
        with session_scope() as session:
            actor = _require_actor(
                session, click.get_current_context(), require_role="administrator"
            )
            project_id = uuid.UUID(project)
            artifact_uuid = uuid.UUID(artifact_id)
            try:
                PgArtifactStore().read_scoped(session, artifact_uuid, project_id)
            except Exception as exc:
                raise click.ClickException(f"artifact not readable: {exc}") from exc
            digest = key_hash(project_id, _OPERATION, f"spec_draft|{artifact_uuid}")
            if session.get(IdempotencyKey, digest) is not None:
                click.echo("approval recorded")
                return
            execution = session.execute(
                select(WorkflowExecution).where(WorkflowExecution.project_id == project_id)
            ).scalar_one_or_none()
            if execution is None:
                raise click.ClickException("no workflow execution for project")
            if execution.current_phase != "spec_draft":
                raise click.ClickException(
                    f"invalid_transition: phase is {execution.current_phase}"
                )
            draft_exists = session.execute(
                select(Artifact.artifact_id)
                .where(
                    Artifact.project_id == project_id,
                    Artifact.type == "spec_draft",
                )
                .limit(1)
            ).scalar_one_or_none()
            if draft_exists is None:
                raise click.ClickException("invalid_transition: no spec_draft artifact")

            def _apply() -> dict[str, object]:
                writer = PgEventWriter(scoped_project_id=project_id)
                writer.write(
                    session,
                    Event(
                        event_id=uuid6.uuid7(),
                        project_id=project_id,
                        event_type="approval.recorded",
                        event_version=1,
                        correlation_id=uuid6.uuid7(),
                        causation_id=None,
                        actor=actor.name,
                        workflow_execution_id=execution.execution_id,
                        config_versions=None,
                        payload={
                            "phase": "spec_draft",
                            "artifact_id": str(artifact_uuid),
                        },
                        created_at=datetime.now(UTC),
                    ),
                )
                PgArtifactStore().approve(session, artifact_uuid, actor.name)
                result = PgWorkflowEngine().signal(
                    execution.execution_id,
                    "spec_draft_to_specification_approval",
                    payload={
                        "actor_role": "administrator",
                        "actor_id": actor.name,
                        "guard_results": {"spec_draft_artifact_exists": True},
                    },
                )
                if not result.ok:
                    raise click.ClickException(f"invalid_transition: {result.reason_code}")
                return {"artifact_id": str(artifact_uuid), "phase": "spec_draft"}

            get_or_execute(
                session, digest, project_id, _OPERATION, f"spec_draft|{artifact_uuid}", _apply
            )
        click.echo("approval recorded")
    except click.ClickException:
        raise
    except Exception as exc:
        click.echo(f"approve draft failed: {exc}", err=True)
        sys.exit(1)
