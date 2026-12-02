"""Executor stub (Slice 7.5).

Frozen interface placeholder. The real implementation arrives at slice 11a;
this module declares the protocol only — no body.
"""

from __future__ import annotations

from typing import Protocol
from uuid import UUID


class Invocation(Protocol):
    invocation_id: UUID
    project_id: UUID
    cell_id: str
    cell_version: int
    input_artifact_id: UUID


class ExecutionResult(Protocol):
    invocation_id: UUID
    artifact_id: UUID | None
    error: str | None


class Executor(Protocol):
    def execute(self, invocation: Invocation) -> ExecutionResult:
        """Execute one cell invocation and return the result.
        Implementation arrives at slice 11a. This is a stub."""
        ...
