"""Idempotency helper (ADR 0013). Caller owns transactions (CONVENTIONS.md)."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from usf.storage.models import IdempotencyKey


def key_hash(project_id: uuid.UUID, operation_type: str, natural_key: str) -> str:
    """Return the SHA-256 hex key for a (project, operation, natural key) triple."""
    return hashlib.sha256(f"{project_id}{operation_type}{natural_key}".encode()).hexdigest()


def get_or_execute(
    session: Session,
    key_hash: str,
    project_id: uuid.UUID,
    operation_type: str,
    natural_key: str,
    fn: Callable[[], Any],
) -> Any:
    """Return the persisted result for key_hash, or execute fn once and persist it.

    Flushes only; the caller commits.
    """
    existing = session.get(IdempotencyKey, key_hash)
    if existing is not None:
        return existing.result_json
    result = fn()
    session.add(
        IdempotencyKey(
            key_hash=key_hash,
            project_id=project_id,
            operation_type=operation_type,
            natural_key=natural_key,
            result_json=result,
        )
    )
    session.flush()
    return result
