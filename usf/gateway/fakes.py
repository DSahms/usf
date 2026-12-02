"""Deterministic fake gateways with different wire shapes (Slice 10a)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from usf.gateway.protocol import GatewayRequest, GatewayResponse


class FakeGatewayA:
    """Fake with an ``output``/``in``-``out`` wire shape; reports a price."""

    def __init__(
        self,
        prompt_tokens: int = 10,
        completion_tokens: int = 20,
        price_usd: Decimal = Decimal("0.01"),
    ) -> None:
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.price_usd = price_usd
        self.calls: int = 0
        self.last_raw: dict[str, Any] | None = None

    def complete(self, request: GatewayRequest) -> GatewayResponse:
        self.calls += 1
        text = "fake-a:" + request.user_prompt
        raw: dict[str, Any] = {
            "output": {"text": text},
            "usage": {"in": self.prompt_tokens, "out": self.completion_tokens},
            "price_usd": str(self.price_usd),
        }
        self.last_raw = raw
        return GatewayResponse(
            text=str(raw["output"]["text"]),
            model=request.model,
            prompt_tokens=int(raw["usage"]["in"]),
            completion_tokens=int(raw["usage"]["out"]),
            cost_usd=Decimal(raw["price_usd"]),
        )


class FakeGatewayB:
    """Fake with an OpenAI-style wire shape; reports no cost."""

    def __init__(self, prompt_tokens: int = 10, completion_tokens: int = 20) -> None:
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.calls: int = 0
        self.last_raw: dict[str, Any] | None = None

    def complete(self, request: GatewayRequest) -> GatewayResponse:
        self.calls += 1
        text = "fake-b:" + request.user_prompt
        raw: dict[str, Any] = {
            "choices": [{"message": {"content": text}}],
            "usage": {
                "prompt_tokens": self.prompt_tokens,
                "completion_tokens": self.completion_tokens,
            },
        }
        self.last_raw = raw
        return GatewayResponse(
            text=str(raw["choices"][0]["message"]["content"]),
            model=request.model,
            prompt_tokens=int(raw["usage"]["prompt_tokens"]),
            completion_tokens=int(raw["usage"]["completion_tokens"]),
            cost_usd=None,
        )
