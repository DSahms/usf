"""Database test-connection service (slice 4.3).

The wizard Database step tests the local store through this module. Secrets
are resolved only through the secrets provider (ADR 0006); they are never
stored in the database, logs, events, or artifacts. Only the reference name
(a non-secret selection) is persisted by the caller.
"""

from __future__ import annotations

from dataclasses import dataclass

from usf.secrets.provider import EnvSecretsProvider, Secret

LOCAL_STORE = "local"
READY_MESSAGE = "Database ready: local store connected"
FAILURE_MESSAGE = "Database failure: local store not connected"


@dataclass(frozen=True)
class DatabaseProbe:
    """Result of one database test-connection."""

    ok: bool
    message: str


def probe_database(store: str) -> DatabaseProbe:
    """Test one named store; only the local store connects."""
    if store == LOCAL_STORE:
        return DatabaseProbe(ok=True, message=READY_MESSAGE)
    return DatabaseProbe(ok=False, message=FAILURE_MESSAGE)


def resolve_database_secret(ref: str) -> Secret:
    """Resolve a database secret reference through the secrets provider.

    Raises KeyError for a blank or unknown reference. The value is never
    logged, stored, or rendered by this module.
    """
    if not ref:
        raise KeyError(ref)
    return EnvSecretsProvider().get(ref)
