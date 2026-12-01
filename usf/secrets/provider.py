"""Secrets provider interface and environment-backed implementation.

Implements ADR 0006. Secret values are never stored in the database, logs,
events, or artifacts; ``Secret`` redacts itself in ``repr`` and ``str``.
"""

from __future__ import annotations

import os
from typing import Protocol


class Secret:
    """A secret value that redacts itself when rendered as text."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        """Return the underlying secret value."""
        return self._value

    def __repr__(self) -> str:
        return "<redacted>"

    def __str__(self) -> str:
        return "<redacted>"


class SecretsProvider(Protocol):
    """Source of secrets, looked up by reference."""

    def get(self, ref: str) -> Secret:
        """Return the secret for ``ref``."""
        ...


class EnvSecretsProvider:
    """Read secrets from environment variables (``get(ref)`` reads ``os.environ[ref]``)."""

    def get(self, ref: str) -> Secret:
        try:
            value = os.environ[ref]
        except KeyError:
            raise KeyError(ref) from None
        return Secret(value)
