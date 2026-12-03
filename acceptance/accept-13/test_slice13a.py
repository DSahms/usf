"""Frozen acceptance tests for slice 13a: actors table + intake CLI (Ruling 23)."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from helpers13 import cli, cli_invoke, make_actor, new_name


# ---- actors table ----

def test_actors_table_columns(ns, session):
    cols = {r[0] for r in session.execute(text(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'actors'"
    ))}
    assert cols == {"actor_id", "name", "role", "created_at"}


def test_create_actor(ns, session):
    name = new_name("alice")
    v = ns.actors.create_actor(session, name=name, role="administrator")
    assert v.name == name and v.role == "administrator"
    assert isinstance(v.actor_id, uuid.UUID)


def test_get_actor(ns, session):
    name = new_name("bob")
    ns.actors.create_actor(session, name=name, role="operator")
    assert ns.actors.get_actor(session, name).role == "operator"
    with pytest.raises(ns.errors.ConfigNotFound) as e:
        ns.actors.get_actor(session, new_name("ghost"))
    assert e.value.code == "config_not_found"


def test_duplicate_actor_name_rejected(ns, session):
    name = new_name("dup")
    ns.actors.create_actor(session, name=name, role="operator")
    with pytest.raises(ns.errors.DuplicateName):
        ns.actors.create_actor(session, name=name, role="administrator")


def test_list_actors(ns, session):
    a = new_name("a"); b = new_name("b")
    ns.actors.create_actor(session, name=a, role="operator")
    ns.actors.create_actor(session, name=b, role="administrator")
    names = [x.name for x in ns.actors.list_actors(session)]
    assert a in names and b in names


def test_invalid_role_rejected(ns, session):
    from pydantic import ValidationError
    with pytest.raises((ValidationError, ValueError)):
        ns.actors.create_actor(session, name=new_name("x"), role="superuser")


# ---- CLI: actor resolution ----

def test_intake_unknown_actor_rejected(ns, session):
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", "ghost", "intake", "create",
                                 "--name", new_name("p"), "--brief", "hello"])
    assert r.exit_code != 0
    assert "unknown_actor" in r.output or "UnknownActor" in r.output


def test_intake_operator_actor_allowed(ns, session):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    session.commit()  # CLI runs in its own process/session boundary
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", op, "intake", "create",
                                 "--name", new_name("p"), "--brief", "hello"])
    assert r.exit_code == 0, r.output


# ---- intake create ----

def test_intake_creates_project_artifact_events(ns, session):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    session.commit()
    runner, app = cli()
    name = new_name("proj")
    r = cli_invoke(runner, app, ["--actor", op, "intake", "create",
                                 "--name", name, "--brief", "hello world"])
    assert r.exit_code == 0, r.output
    pid = uuid.UUID(r.output.strip().split("=")[-1].split()[0])

    proj = ns.projects.get(session, pid)
    assert proj is not None and proj.name == name and proj.phase == "intake"

    arts = session.execute(
        text("SELECT artifact_id, type, schema_version, creator FROM artifacts WHERE project_id = :p"),
        {"p": pid},
    ).all()
    assert len(arts) == 1
    assert arts[0][1] == "intake" and arts[0][3] == op

    types = set(session.execute(
        text("SELECT event_type FROM events WHERE project_id = :p"), {"p": pid},
    ).scalars().all())
    assert {"project.created", "artifact.admitted"} <= types


def test_intake_brief_file(ns, session, tmp_path):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    session.commit()
    p = tmp_path / "brief.txt"
    p.write_text("brief from file", encoding="utf-8")
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", op, "intake", "create",
                                 "--name", new_name("p"), "--brief-file", str(p)])
    assert r.exit_code == 0, r.output


def test_intake_missing_brief_and_file_rejected(ns, session):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", op, "intake", "create",
                                 "--name", new_name("p")])
    assert r.exit_code != 0


def test_intake_both_brief_and_file_rejected(ns, session, tmp_path):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    session.commit()
    p = tmp_path / "b.txt"; p.write_text("x", encoding="utf-8")
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", op, "intake", "create",
                                 "--name", new_name("p"),
                                 "--brief", "text", "--brief-file", str(p)])
    assert r.exit_code != 0


# ---- USF_ACTOR env fallback ----

def test_usf_actor_env_used_when_no_flag(ns, session):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["intake", "create",
                                 "--name", new_name("p"), "--brief", "hi"],
                   env={"USF_ACTOR": op})
    assert r.exit_code == 0, r.output