"""Helpers for slice 13a+13b frozen tests (Ruling 23)."""
from __future__ import annotations

import uuid
from types import SimpleNamespace


def new_name(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def make_actor(ns: SimpleNamespace, session, name: str, role: str = "operator"):
    return ns.actors.create_actor(session, name=name, role=role)


def cli():
    from click.testing import CliRunner
    from usf.cli.main import app
    return CliRunner(), app


def cli_invoke(runner, app, args, env=None):
    return runner.invoke(app, args, env=env or {}, catch_exceptions=False)