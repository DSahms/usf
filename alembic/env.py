"""Alembic environment. URL comes from the environment (.env.local); the
placeholder in alembic.ini is never used at runtime."""

from __future__ import annotations

import os
from logging.config import fileConfig
from pathlib import Path

from sqlalchemy import engine_from_config, pool

from alembic import context
from usf.settings import load_env_local

load_env_local()

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL must be set (load .env.local first)")
config.set_main_option("sqlalchemy.url", DATABASE_URL)

from usf.storage.models import Base  # noqa: E402

target_metadata = Base.metadata


def _validate_target_url() -> None:
    configured = config.get_main_option("sqlalchemy.url") or ""
    if not configured.startswith("postgresql+psycopg://"):
        raise RuntimeError("alembic target URL must use postgresql+psycopg://")


def run_migrations_offline() -> None:
    _validate_target_url()
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    _validate_target_url()
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
