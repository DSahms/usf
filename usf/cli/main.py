"""Click CLI entry point."""

from __future__ import annotations

import logging
import os
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version

import click

from usf.cli.demo import demo_echo
from usf.correlation import bind, new_correlation_id
from usf.logging import configure_logging
from usf.settings import load_env_local

load_env_local()

logger = logging.getLogger("usf.cli")


def get_version() -> str:
    """Return the installed usf package version."""
    try:
        return _pkg_version("usf")
    except PackageNotFoundError:
        return "0.0.0"


@click.group()
@click.version_option(version=get_version(), prog_name="usf")
def app() -> None:
    """Unified Software Factory CLI."""
    configure_logging(os.environ.get("LOG_LEVEL", "INFO"))
    # Process-lifetime binding: the CLI is a short-lived process, so the
    # binding is entered once and kept alive on the click context (never
    # reset) until process exit. A bare `bind(...).__enter__()` would be
    # garbage-collected immediately, resetting the correlation ID.
    binding = bind(new_correlation_id())
    binding.__enter__()
    click.get_current_context().obj = binding


@app.command()
def version() -> None:
    """Print the usf version."""
    current_version = get_version()
    click.echo(current_version)
    logger.info("usf version %s", current_version)


app.add_command(demo_echo)
