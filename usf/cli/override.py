"""Override CLI: record a manual admin override (Slice 13b, admin only)."""

from __future__ import annotations

import hashlib
import sys
import uuid
from datetime import UTC, datetime

import click
import uuid6
from sqlalchemy.orm import Session

from usf.domain.errors import ConfigNotFound
from usf.services import actors
from usf.services.actors import ActorView
from usf.services.event_writer import PgEventWriter
from usf.services.idempotency import get_or_execute, key_hash
from usf.storage.db import session_scope
from usf.storage.models import Event

_OPERATION = "override.recorded"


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


@click.command("override")
@click.option("--project", required=True, help="Project id.")
@click.option("--reason", required=True, help="Reason for the override.")
def override(project: str, reason: str) -> None:
    """Record a manual override for a project."""
    try:
        reason_hash = hashlib.sha256(reason.encode("utf-8")).hexdigest()
        with session_scope() as session:
            actor = _require_actor(
                session, click.get_current_context(), require_role="administrator"
            )
            project_id = uuid.UUID(project)

            def _apply() -> dict[str, object]:
                PgEventWriter(scoped_project_id=project_id).write(
                    session,
                    Event(
                        event_id=uuid6.uuid7(),
                        project_id=project_id,
                        event_type="override.recorded",
                        event_version=1,
                        correlation_id=uuid6.uuid7(),
                        causation_id=None,
                        actor=actor.name,
                        workflow_execution_id=None,
                        config_versions=None,
                        payload={
                            "reason_hash": reason_hash,
                            "reason": reason,
                        },
                        created_at=datetime.now(UTC),
                    ),
                )
                return {"reason_hash": reason_hash}

            get_or_execute(
                session,
                key_hash(project_id, _OPERATION, reason_hash),
                project_id,
                _OPERATION,
                reason_hash,
                _apply,
            )
        click.echo("override recorded")
    except click.ClickException:
        raise
    except Exception as exc:
        click.echo(f"override failed: {exc}", err=True)
        sys.exit(1)
