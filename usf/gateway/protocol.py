"""Model gateway protocol (Slice 10a)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class GatewayRequest:
    model: str
    system_prompt: str
    user_prompt: str
    api_key_ref: str
    max_tokens: int


@dataclass(frozen=True)
class GatewayResponse:
    text: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: Decimal | None


@runtime_checkable
class ModelGateway(Protocol):
    def complete(self, request: GatewayRequest) -> GatewayResponse: ...
