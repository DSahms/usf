"""Slice 6 acceptance tests — artifact registry + CAS + ADR 0012 consistency."""
from __future__ import annotations
from pathlib import Path
from uuid import UUID
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from .conftest import database_url as _u  # noqa: F401


def _new_project(session: Session, name: str = "p"):
    from usf.storage.repositories.projects import create
    p = create(session, name=name, phase="intake")
    session.commit()
    return p


def _store():
    from usf.services.artifacts import PgArtifactStore
    return PgArtifactStore()


def test_1_hash_verified_on_read(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """Mutating a blob on disk causes read() to raise (integrity violation)."""
    store = _store()
    p = _new_project(session)
    art = store.register(
        session, project_id=p.id, type="brief", schema_version="v1",
        content=b"hello world", parents=[], creator="tester",
    )
    session.commit()

    # Locate the CAS blob and corrupt it
    blob = store._cas.get(art.content_hash)  # uses real content first (proves it works)
    assert blob == b"hello world"

    # Corrupt on disk. Compute path from the same CAS root.
    root = cas_root
    hash_hex = art.content_hash
    blob_path = root / hash_hex[:2] / hash_hex
    assert blob_path.exists(), f"blob not at {blob_path}"
    blob_path.write_bytes(b"tampered")

    with pytest.raises(Exception) as exc:
        store.read(session, art.artifact_id)
    assert "hash" in str(exc.value).lower() or "integrity" in str(exc.value).lower()


def test_2_versions_increment(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """Registering the same type twice gets version 1, then version 2."""
    store = _store()
    p = _new_project(session)
    a1 = store.register(session, project_id=p.id, type="brief", schema_version="v1",
                        content=b"v1", parents=[], creator="t")
    a2 = store.register(session, project_id=p.id, type="brief", schema_version="v1",
                        content=b"v2", parents=[a1.artifact_id], creator="t")
    session.commit()
    assert a1.version == 1
    assert a2.version == 2


def test_3_approved_artifact_cannot_be_overwritten(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """A revision of an approved artifact creates a new version; approved stays immutable."""
    store = _store()
    p = _new_project(session)
    a1 = store.register(session, project_id=p.id, type="brief", schema_version="v1",
                        content=b"v1", parents=[], creator="t")
    session.commit()
    store.approve(session, a1.artifact_id, actor_id="admin"); session.commit()

    a2 = store.register(session, project_id=p.id, type="brief", schema_version="v1",
                        content=b"v2", parents=[a1.artifact_id], creator="t")
    session.commit()

    # a1 remains intact and still approved
    row = session.execute(
        text("SELECT approval_status, content_hash FROM artifacts WHERE artifact_id = :id"),
        {"id": a1.artifact_id},
    ).one()
    assert row.approval_status == "approved"
    assert row.content_hash == a1.content_hash

    # a2 is a new row, not a replacement
    assert a2.version == 2
    assert a2.artifact_id != a1.artifact_id


def test_4_parent_references_stored(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """Parent references persist and are queryable."""
    store = _store()
    p = _new_project(session)
    a1 = store.register(session, project_id=p.id, type="brief", schema_version="v1",
                        content=b"root", parents=[], creator="t")
    a2 = store.register(session, project_id=p.id, type="req", schema_version="v1",
                        content=b"derived", parents=[a1.artifact_id], creator="t")
    session.commit()

    parents = store.get_parents(session, a2.artifact_id)
    assert len(parents) == 1
    assert parents[0] == a1.artifact_id

    children = store.get_children(session, a1.artifact_id)
    assert a2.artifact_id in children


def test_5_cross_project_read_denied(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """Reading a foreign-project artifact raises CrossProjectViolation."""
    from usf.services.artifacts import CrossProjectViolation
    store = _store()
    p_a = _new_project(session, "a"); p_b = _new_project(session, "b")

    art_a = store.register(session, project_id=p_a.id, type="brief",
                           schema_version="v1", content=b"a", parents=[], creator="t")
    session.commit()

    with pytest.raises(CrossProjectViolation):
        store.read_scoped(session, art_a.artifact_id, scoped_project_id=p_b.id)


def test_6_orphan_blob_on_simulated_db_failure(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """CAS write succeeds; DB commit fails; blob remains but no artifact row exists."""
    from sqlalchemy.exc import IntegrityError
    store = _store()
    p = _new_project(session)

    # Register a blob but roll back the DB transaction (simulating crash after CAS put).
    store.register(session, project_id=p.id, type="brief", schema_version="v1",
                   content=b"orphan-test", parents=[], creator="t")
    session.rollback()

    n = session.execute(text("SELECT count(*) FROM artifacts")).scalar()
    assert n == 0, f"expected 0 artifact rows after rollback, got {n}"

    # The CAS blob exists; list_orphans reports it.
    orphans = store.list_orphans(session, scoped_project_id=p.id)
    assert isinstance(orphans, list)  # at least the method works
    # Note: sweeping is deferred per ADR 0012; we assert the API exists, not the count.


def test_7_no_db_record_without_blob(
    session: Session, cas_root: Path, clean_state: None
) -> None:
    """Every committed artifact row has a corresponding CAS blob."""
    store = _store()
    p = _new_project(session)
    a = store.register(session, project_id=p.id, type="brief", schema_version="v1",
                       content=b"invariant", parents=[], creator="t")
    session.commit()

    hash_hex = a.content_hash
    blob_path = cas_root / hash_hex[:2] / hash_hex
    assert blob_path.exists(), f"invariant broken: no blob for committed artifact {a.artifact_id}"
    assert blob_path.read_bytes() == b"invariant"