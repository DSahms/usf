"""Repository for Artifact and ArtifactParent rows.

Caller owns transactions (CONVENTIONS.md): every function flushes only.
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from usf.storage.models import Artifact, ArtifactParent


def next_version(session: Session, project_id: uuid.UUID, type: str) -> int:
    """Return the next version number for ``(project_id, type)``, starting at 1."""
    current_max = session.execute(
        select(func.max(Artifact.version)).where(
            Artifact.project_id == project_id,
            Artifact.type == type,
        )
    ).scalar()
    return (current_max or 0) + 1


def add(
    session: Session,
    project_id: uuid.UUID,
    type: str,
    schema_version: str,
    content_hash: str,
    storage_ref: str,
    creator: str,
    version: int,
) -> Artifact:
    """Insert an Artifact row and return it (flush only; caller commits)."""
    row = Artifact(
        project_id=project_id,
        type=type,
        version=version,
        schema_version=schema_version,
        content_hash=content_hash,
        storage_ref=storage_ref,
        creator=creator,
        validation_status="pending",
        approval_status="pending",
    )
    session.add(row)
    session.flush()
    return row


def get(session: Session, artifact_id: uuid.UUID) -> Artifact | None:
    """Return the Artifact with the given id, or None when missing."""
    return session.get(Artifact, artifact_id)


def add_parent(session: Session, child_id: uuid.UUID, parent_id: uuid.UUID) -> None:
    """Insert one child -> parent lineage edge (flush only; caller commits)."""
    session.add(ArtifactParent(child_id=child_id, parent_id=parent_id))
    session.flush()


def get_parents(session: Session, artifact_id: uuid.UUID) -> list[uuid.UUID]:
    """Return parent ids for ``artifact_id`` in insertion order."""
    return list(
        session.execute(
            select(ArtifactParent.parent_id).where(ArtifactParent.child_id == artifact_id)
        )
        .scalars()
        .all()
    )


def get_children(session: Session, artifact_id: uuid.UUID) -> list[uuid.UUID]:
    """Return child ids referencing ``artifact_id`` as a parent."""
    return list(
        session.execute(
            select(ArtifactParent.child_id).where(ArtifactParent.parent_id == artifact_id)
        )
        .scalars()
        .all()
    )


def referenced_hashes(session: Session, project_id: uuid.UUID) -> set[str]:
    """Return the content hashes referenced by this project's artifact rows."""
    return set(
        session.execute(select(Artifact.content_hash).where(Artifact.project_id == project_id))
        .scalars()
        .all()
    )
