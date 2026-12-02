"""Domain error hierarchy (CONVENTIONS.md)."""

from __future__ import annotations

from typing import Any


class USFError(Exception):
    """Base error. Tests assert on ``code``, never on ``message``."""

    code = "usf_error"

    def __init__(self, message: str = "", context: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.context: dict[str, Any] = dict(context) if context else {}


class InvalidTransition(USFError):
    """Known transition id that is not valid from the current phase."""

    code = "invalid_transition"


class UnknownTransition(USFError):
    """Transition id absent from the loaded transition table."""

    code = "unknown_transition"


class ContractDefinitionError(USFError):
    """Contract subclass violates the schema-versioning invariants."""

    code = "contract_definition_invalid"


class ConcurrencyUnsupported(USFError):
    """Requested concurrency exceeds the serialized Foundation model (ADR 0015)."""

    code = "concurrency_unsupported"


class DuplicateName(USFError):
    """A registry entry with the same name already exists."""

    code = "duplicate_name"


class ConfigNotFound(USFError):
    """No registry entry (or version) matches the requested name."""

    code = "config_not_found"
