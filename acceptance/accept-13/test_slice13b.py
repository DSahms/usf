"""Frozen acceptance tests for slice 13b: approval + override CLI (Ruling 23)."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from helpers13 import cli, cli_invoke, make_actor, new_name


def _project_with_spec_draft(ns, session):
    """Create project, workflow execution, intake artifact, and spec_draft artifact."""
    proj = ns.projects.create(session, name=new_name("proj"), phase="spec_draft")
    snap = ns.wf.PgWorkflowEngine().start(session, proj.id)
    # Move execution to spec_draft directly (bypass signals; we're testing CLI not FSM)
    session.execute(
        text("UPDATE workflow_executions SET current_phase = 'spec_draft' WHERE execution_id = :e"),
        {"e": snap.execution_id},
    )
    inp = ns.Artifacts().register(
        session, project_id=proj.id, type="intake", schema_version="1.0.0",
        content=b"brief", parents=[], creator="approver",
    )
    draft = ns.Artifacts().register(
        session, project_id=proj.id, type="spec_draft", schema_version="1.0.0",
        content=b'{"draft":true}', parents=[inp.artifact_id], creator="approver",
    )
    session.flush()
    return proj, snap, draft


def test_approve_requires_admin_role(ns, session):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", op, "approve", "draft",
                                 "--project", str(proj.id),
                                 "--artifact-id", str(draft.artifact_id)])
    assert r.exit_code != 0
    assert "actor_unauthorized" in r.output or "ActorUnauthorized" in r.output


def test_approve_admin_creates_event_and_transitions(ns, session):
    admin = new_name("admin")
    make_actor(ns, session, admin, "administrator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", admin, "approve", "draft",
                                 "--project", str(proj.id),
                                 "--artifact-id", str(draft.artifact_id)])
    assert r.exit_code == 0, r.output

    types = set(session.execute(
        text("SELECT event_type FROM events WHERE project_id = :p"), {"p": proj.id},
    ).scalars().all())
    assert "approval.recorded" in types
    assert "workflow.transitioned" in types

    phase = session.execute(
        text("SELECT current_phase FROM workflow_executions WHERE execution_id = :e"),
        {"e": snap.execution_id},
    ).scalar_one()
    assert phase == "specification_approval"

    appr = session.execute(
        text("SELECT approval_status FROM artifacts WHERE artifact_id = :a"),
        {"a": draft.artifact_id},
    ).scalar_one()
    assert appr == "approved"


def test_approve_wrong_phase_rejected(ns, session):
    admin = new_name("admin")
    make_actor(ns, session, admin, "administrator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    # Push workflow to terminal phase
    session.execute(
        text("UPDATE workflow_executions SET current_phase = 'specification_approval' WHERE execution_id = :e"),
        {"e": snap.execution_id},
    )
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", admin, "approve", "draft",
                                 "--project", str(proj.id),
                                 "--artifact-id", str(draft.artifact_id)])
    assert r.exit_code != 0


def test_approve_wrong_project_artifact_rejected(ns, session):
    admin = new_name("admin")
    make_actor(ns, session, admin, "administrator")
    proj1, snap1, draft1 = _project_with_spec_draft(ns, session)
    proj2, snap2, _ = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", admin, "approve", "draft",
                                 "--project", str(proj2.id),
                                 "--artifact-id", str(draft1.artifact_id)])
    assert r.exit_code != 0


def test_override_requires_admin_role(ns, session):
    op = new_name("op")
    make_actor(ns, session, op, "operator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", op, "override",
                                 "--project", str(proj.id),
                                 "--reason", "manual override for test"])
    assert r.exit_code != 0
    assert "actor_unauthorized" in r.output or "ActorUnauthorized" in r.output


def test_override_admin_creates_event(ns, session):
    admin = new_name("admin")
    make_actor(ns, session, admin, "administrator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    r = cli_invoke(runner, app, ["--actor", admin, "override",
                                 "--project", str(proj.id),
                                 "--reason", "manual override for test"])
    assert r.exit_code == 0, r.output
    types = set(session.execute(
        text("SELECT event_type FROM events WHERE project_id = :p"), {"p": proj.id},
    ).scalars().all())
    assert "override.recorded" in types


def test_override_idempotent_on_same_reason(ns, session):
    admin = new_name("admin")
    make_actor(ns, session, admin, "administrator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    args = ["--actor", admin, "override", "--project", str(proj.id),
            "--reason", "same reason twice"]
    r1 = cli_invoke(runner, app, args)
    r2 = cli_invoke(runner, app, args)
    assert r1.exit_code == 0 and r2.exit_code == 0
    n = session.execute(
        text("SELECT count(*) FROM events WHERE project_id = :p AND event_type = 'override.recorded'"),
        {"p": proj.id},
    ).scalar_one()
    assert n == 1


def test_approval_idempotent_on_retry(ns, session):
    admin = new_name("admin")
    make_actor(ns, session, admin, "administrator")
    proj, snap, draft = _project_with_spec_draft(ns, session)
    session.commit()
    runner, app = cli()
    args = ["--actor", admin, "approve", "draft", "--project", str(proj.id),
            "--artifact-id", str(draft.artifact_id)]
    r1 = cli_invoke(runner, app, args)
    r2 = cli_invoke(runner, app, args)
    assert r1.exit_code == 0 and r2.exit_code == 0
    n = session.execute(
        text("SELECT count(*) FROM events WHERE project_id = :p AND event_type = 'approval.recorded'"),
        {"p": proj.id},
    ).scalar_one()
    assert n == 1