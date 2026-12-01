"""Slice 2 acceptance tests — SQLAlchemy 2, Alembic, projects table."""
from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .conftest import _alembic, database_url as _unused_db_url_fixture_name  # noqa: F401


def test_1_migration_upgrade_downgrade_upgrade(database_url: str) -> None:
    """Migrations round-trip cleanly: down to base, back up to head."""
    from sqlalchemy import create_engine, inspect as sa_inspect

    # Downgrade to base
    down = _alembic("downgrade", "base", database_url=database_url)
    assert down.returncode == 0, f"downgrade failed:\n{down.stderr}"

    eng = create_engine(database_url, future=True)
    try:
        tables = sa_inspect(eng).get_table_names()
        assert "projects" not in tables, f"projects table still present after downgrade: {tables}"
    finally:
        eng.dispose()

    # Upgrade to head
    up = _alembic("upgrade", "head", database_url=database_url)
    assert up.returncode == 0, f"upgrade failed:\n{up.stderr}"

    eng = create_engine(database_url, future=True)
    try:
        tables = sa_inspect(eng).get_table_names()
        assert "projects" in tables, f"projects table missing after upgrade: {tables}"
    finally:
        eng.dispose()


def test_2_projects_table_shape(engine: Engine) -> None:
    """Columns, types, and nullability match the spec."""
    insp = inspect(engine)
    cols = {c["name"]: c for c in insp.get_columns("projects")}

    assert "id" in cols, "missing column: id"
    assert "name" in cols, "missing column: name"
    assert "created_at" in cols, "missing column: created_at"
    assert "phase" in cols, "missing column: phase"

    assert cols["id"]["nullable"] is False, "id must be NOT NULL"
    assert cols["name"]["nullable"] is False, "name must be NOT NULL"
    assert cols["created_at"]["nullable"] is False, "created_at must be NOT NULL"
    assert cols["phase"]["nullable"] is False, "phase must be NOT NULL"


def test_3_create_returns_row_with_uuid7(
    session: Session, clean_projects: None
) -> None:
    """create() returns a Project with UUIDv7 id, persisted."""
    from usf.storage.repositories.projects import create, get

    project = create(session, name="acme", phase="intake")
    session.commit()

    assert isinstance(project.id, UUID)
    assert project.id.version == 7, f"expected UUIDv7, got version {project.id.version}"
    assert project.name == "acme"
    assert project.phase == "intake"
    assert project.created_at is not None

    session.expire_all()
    reread = get(session, project.id)
    assert reread is not None
    assert reread.id == project.id
    assert reread.name == "acme"
    assert reread.phase == "intake"


def test_4_get_missing_returns_none(
    session: Session, clean_projects: None
) -> None:
    """get() on nonexistent id returns None."""
    from usf.storage.repositories.projects import get

    assert get(session, uuid4()) is None


def test_5_get_different_ids_dont_collide(
    session: Session, clean_projects: None
) -> None:
    """Two projects, two distinct ids, each get() returns the right row."""
    from usf.storage.repositories.projects import create, get

    a = create(session, name="alpha", phase="intake")
    b = create(session, name="beta", phase="analysis")
    session.commit()

    assert a.id != b.id
    assert get(session, a.id).name == "alpha"  # type: ignore[union-attr]
    assert get(session, b.id).name == "beta"  # type: ignore[union-attr]