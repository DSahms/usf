"""Manual live-model smoke run (ADR 0017). NOT part of CI.

Usage: python scripts/live_smoke.py
Success: exit 0, JSON record on stdout.
Failure: exit 1, JSON with reason on stdout.

Cost note: uses the cheapest model per detected provider. One call, ~20 tokens.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from datetime import UTC, datetime

# Cheapest current small chat model per provider, verified against the
# installed litellm 1.111.1 model registry (get_llm_provider resolves each).
MODELS = {
    "anthropic": "anthropic/claude-haiku-5-5",
    "openai": "gpt-5-nano",
    "gemini": "gemini/gemini-2.5-flash-lite",
    "groq": "groq/openai/gpt-oss-20b",
    "local": "openai/auto",
}


def _ollama_first_model() -> str | None:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            data = json.load(r)
            models = data.get("models", [])
            if models:
                name = models[0].get("name")
                return name if isinstance(name, str) else None
    except Exception:
        return None
    return None


def detect_provider() -> tuple[str, str, str, str | None]:
    """Return (provider, model, api_key, api_base). Empty provider means none.

    A set OPENAI_API_BASE means a local OpenAI-compatible proxy is the
    endpoint; label it "local" so the report distinguishes it from OpenAI.
    """
    proxy_base = os.environ.get("OPENAI_API_BASE", "").strip()
    proxy_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if proxy_base and proxy_key:
        return "local", MODELS["local"], proxy_key, proxy_base
    for env_key, provider in [
        ("OPENAI_API_KEY", "openai"),
        ("ANTHROPIC_API_KEY", "anthropic"),
        ("GEMINI_API_KEY", "gemini"),
        ("GOOGLE_API_KEY", "gemini"),
        ("GROQ_API_KEY", "groq"),
    ]:
        val = os.environ.get(env_key, "").strip()
        if val:
            return provider, MODELS[provider], val, None
    ollama_model = _ollama_first_model()
    if ollama_model:
        return "ollama", f"ollama/{ollama_model}", "ollama", None
    return "", "", "", None


def main() -> int:
    provider, model, api_key, api_base = detect_provider()
    if not provider:
        print(
            json.dumps(
                {
                    "status": "no_provider",
                    "reason": "No API key found and Ollama not reachable on localhost:11434",
                    "checked": [
                        "OPENAI_API_BASE (+OPENAI_API_KEY = local proxy)",
                        "OPENAI_API_KEY",
                        "ANTHROPIC_API_KEY",
                        "GEMINI_API_KEY",
                        "GOOGLE_API_KEY",
                        "GROQ_API_KEY",
                        "ollama",
                    ],
                }
            )
        )
        return 1

    from litellm import completion

    started = time.time()
    try:
        kwargs: dict[str, object] = {
            "model": model,
            "messages": [
                {"role": "system", "content": "Reply with exactly: ok"},
                {"role": "user", "content": "ping"},
            ],
            "max_tokens": 20,
            "api_key": api_key,
        }
        if api_base:
            # litellm appends /chat/completions itself; pass the bare base.
            base = api_base.strip().rstrip("/")
            if base.endswith("/chat/completions"):
                base = base[: -len("/chat/completions")]
            kwargs["api_base"] = base
        resp = completion(**kwargs)
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "call_failed",
                    "provider": provider,
                    "model": model,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
        )
        return 1

    duration_ms = int((time.time() - started) * 1000)
    try:
        text = resp["choices"][0]["message"]["content"]
        pt = resp["usage"]["prompt_tokens"]
        ct = resp["usage"]["completion_tokens"]
    except (KeyError, IndexError, TypeError) as exc:
        print(
            json.dumps(
                {
                    "status": "malformed",
                    "provider": provider,
                    "model": model,
                    "error": f"unexpected response shape: {exc}",
                }
            )
        )
        return 1

    print(
        json.dumps(
            {
                "status": "ok",
                "provider": provider,
                "model": model,
                "text": text[:80],
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "duration_ms": duration_ms,
                "timestamp": datetime.now(UTC).isoformat(),
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
