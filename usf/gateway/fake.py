"""Deterministic fake model gateway for the walking skeleton (Slice 7.5).

NOT frozen. Test and demo support only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ModelResponse:
    content: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0
    provider_ref: str = "fake"


class FakeGateway:
    """Deterministic echo gateway for the walking skeleton.
    Returns the last message's content unchanged. This is intentionally
    trivial: the walking skeleton proves the wiring, not the intelligence."""

    def call(self, messages: list[dict[str, Any]]) -> ModelResponse:
        last_user = next(
            (m["content"] for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        return ModelResponse(content=last_user)
