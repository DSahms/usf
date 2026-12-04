"""LiteLLM-backed gateway adapter (Slice 10a, Ruling 16)."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from usf.domain.errors import GatewayError, LiveDisabled, MissingApiKey
from usf.gateway.protocol import GatewayRequest, GatewayResponse

#: Environment variable consulted when a call carries no explicit base_url
#: (slice 4.0: absent base_url falls back to the environment).
BASE_URL_ENV_VAR = "FREE_LLM_BASE_URL"


class LiteLLMGateway:
    """Adapter over a LiteLLM-style ``completion`` function.

    Reads API keys from env vars directly (Ruling 16); ``usf.secrets``
    wiring is deferred to the executor slice.
    """

    def __init__(
        self,
        completion_fn: Callable[..., Any] | None = None,
        api_key_resolver: Callable[[str], str] | None = None,
    ) -> None:
        self._completion_fn = completion_fn
        self._api_key_resolver = api_key_resolver

    def complete(
        self, request: GatewayRequest, base_url: str | None = None
    ) -> GatewayResponse:
        fn = self._completion_fn
        if fn is None:
            if os.environ.get("USF_LIVE_SMOKE") != "1":
                raise LiveDisabled(
                    "live provider calls require USF_LIVE_SMOKE=1",
                    context={"model": request.model},
                )
            from litellm import completion

            fn = completion
        if self._api_key_resolver is not None:
            key = self._api_key_resolver(request.api_key_ref)
        else:
            key = os.environ.get(request.api_key_ref, "")
        if not key:
            raise MissingApiKey(
                "no API key for ref",
                context={},
            )
        resolved_base_url = base_url or os.environ.get(BASE_URL_ENV_VAR, "")
        resp = fn(
            model=request.model,
            messages=[
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
            max_tokens=request.max_tokens,
            api_key=key,
            base_url=resolved_base_url,
        )
        try:
            text = resp["choices"][0]["message"]["content"]
            prompt_tokens = resp["usage"]["prompt_tokens"]
            completion_tokens = resp["usage"]["completion_tokens"]
        except (KeyError, IndexError, TypeError) as exc:
            raise GatewayError(
                f"malformed provider response for model: {request.model}",
                context={"model": request.model},
            ) from exc
        return GatewayResponse(
            text=text,
            model=request.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=None,
        )
