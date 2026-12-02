"""Transactional artifact registry over the local CAS (Slice 6, ADR 0012).

The :class:`ArtifactStore` protocol freezes at slice 7.5 (ADR 0009);
:class:`PgArtifactStore` is the reference implementation. Write order is
CAS-first, then a single DB transaction (ADR 0012): the CAS blob is written
before the artifact row is flushed, so a crash between the two leaves an
inert orphan blob, never a DB record without a blob.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy.orm import Session

from usf.domain.errors import USFError
from usf.storage.cas import CasStore, LocalCasStore
from usf.storage.models import Artifact
from usf.storage.repositories import artifacts as artifact_repo


class CrossProjectViolation(USFError):
    """Raised when a scoped read targets another project's artifact."""

    code = "cross_project_denied"


@dataclass
class ArtifactView:
    """Database-side view of one artifact (no blob content)."""

    artifact_id: uuid.UUID
    project_id: uuid.UUID
    type: str
    version: int
    schema_version: str
    content_hash: str
    storage_ref: str
    creator: str
    validation_status: str
    approval_status: str
    created_at: datetime


@dataclass
class ArtifactWithContent(ArtifactView):
    """An artifact together with its verified blob content."""

    content: bytes


class ArtifactStore(Protocol):
    """Versioned artifact registry. Frozen at slice 7.5."""

    def register(
        self,
        session: Session,
        project_id: uuid.UUID,
        type: str,
        schema_version: str,
        content: bytes,
        parents: list[uuid.UUID],
        creator: str,
    ) -> ArtifactView: ...
    def read(self, session: Session, artifact_id: uuid.UUID) -> ArtifactWithContent: ...
    def read_scoped(
        self, session: Session, artifact_id: uuid.UUID, scoped_project_id: uuid.UUID
    ) -> ArtifactWithContent: ...
    def approve(self, session: Session, artifact_id: uuid.UUID, actor_id: str) -> ArtifactView: ...
    def get_parents(self, session: Session, artifact_id: uuid.UUID) -> list[uuid.UUID]: ...
    def get_children(self, session: Session, artifact_id: uuid.UUID) -> list[uuid.UUID]: ...
    def list_orphans(self, session: Session, scoped_project_id: uuid.UUID) -> list[str]: ...


def _view_of(row: Artifact) -> ArtifactView:
    return ArtifactView(
        artifact_id=row.artifact_id,
        project_id=row.project_id,
        type=row.type,
        version=row.version,
        schema_version=row.schema_version,
        content_hash=row.content_hash,
        storage_ref=row.storage_ref,
        creator=row.creator,
        validation_status=row.validation_status,
        approval_status=row.approval_status,
        created_at=row.created_at,
    )


class PgArtifactStore(ArtifactStore):
    """PostgreSQL + local-CAS reference implementation of ArtifactStore."""

    def __init__(self, cas: CasStore | None = None) -> None:
        if cas is not None:
            self._cas = cas
        else:
            self._cas = LocalCasStore()

    def register(
        self,
        session: Session,
        project_id: uuid.UUID,
        type: str,
        schema_version: str,
        content: bytes,
        parents: list[uuid.UUID],
        creator: str,
    ) -> ArtifactView:
        # CAS put FIRST (ADR 0012 write order): a later DB failure leaves an
        # inert orphan blob, never a DB record without a blob. The blob is
        # deliberately NOT deleted when the flush below raises.
        content_hash = self._cas.put(content)
        version = artifact_repo.next_version(session, project_id, type)
        row = artifact_repo.add(
            session,
            project_id=project_id,
            type=type,
            schema_version=schema_version,
            content_hash=content_hash,
            storage_ref=f"{content_hash[:2]}/{content_hash}",
            creator=creator,
            version=version,
        )
        for parent_id in parents:
            artifact_repo.add_parent(session, row.artifact_id, parent_id)
        session.flush()
        return _view_of(row)

    def read(self, session: Session, artifact_id: uuid.UUID) -> ArtifactWithContent:
        row = artifact_repo.get(session, artifact_id)
        if row is None:
            raise ValueError(f"artifact not found: {artifact_id}")
        content = self._cas.get(row.content_hash)
        return ArtifactWithContent(**_view_of(row).__dict__, content=content)

    def read_scoped(
        self, session: Session, artifact_id: uuid.UUID, scoped_project_id: uuid.UUID
    ) -> ArtifactWithContent:
        row = artifact_repo.get(session, artifact_id)
        if row is None:
            raise ValueError(f"artifact not found: {artifact_id}")
        if row.project_id != scoped_project_id:
            raise CrossProjectViolation(
                "artifact belongs to another project",
                context={
                    "artifact_project_id": str(row.project_id),
                    "scoped_project_id": str(scoped_project_id),
                },
            )
        content = self._cas.get(row.content_hash)
        return ArtifactWithContent(**_view_of(row).__dict__, content=content)

    def approve(self, session: Session, artifact_id: uuid.UUID, actor_id: str) -> ArtifactView:
        _ = actor_id
        row = artifact_repo.get(session, artifact_id)
        if row is None:
            raise ValueError(f"artifact not found: {artifact_id}")
        row.approval_status = "approved"
        session.flush()
        return _view_of(row)

    def get_parents(self, session: Session, artifact_id: uuid.UUID) -> list[uuid.UUID]:
        return artifact_repo.get_parents(session, artifact_id)

    def get_children(self, session: Session, artifact_id: uuid.UUID) -> list[uuid.UUID]:
        return artifact_repo.get_children(session, artifact_id)

    def list_orphans(self, session: Session, scoped_project_id: uuid.UUID) -> list[str]:
        referenced = artifact_repo.referenced_hashes(session, scoped_project_id)
        local = self._cas
        if isinstance(local, LocalCasStore):
            found: list[str] = []
            for shard in sorted(local.root.iterdir()):
                if not shard.is_dir() or len(shard.name) != 2:
                    continue
                for blob in sorted(shard.iterdir()):
                    if blob.is_file() and blob.name not in referenced:
                        found.append(blob.name)
            return found
        # Non-local CAS backends report via their own sweep (deferred).
        return local.list_orphans()


# Re-exported so repository callers can import from one place.
__all__ = [
    "ArtifactStore",
    "ArtifactView",
    "ArtifactWithContent",
    "CrossProjectViolation",
    "PgArtifactStore",
]
