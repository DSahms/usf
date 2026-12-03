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


def _ollama_first_model() -> str | None:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            data = json.load(r)
            models = data.get("models", [])
            if models:
                return models[0].get("name")
    except Exception:
        return None
    return None


def detect_provider() -> tuple[str, str, str]:
    for env_key, provider, model in [
        ("OPENAI_API_KEY", "openai", "gpt-4o-mini"),
        ("ANTHROPIC_API_KEY", "anthropic", "claude-3-5-haiku-20241022"),
        ("GEMINI_API_KEY", "gemini", "gemini/gemini-1.5-flash"),
        ("GOOGLE_API_KEY", "gemini", "gemini/gemini-1.5-flash"),
        ("GROQ_API_KEY", "groq", "groq/llama-3.1-8b-instant"),
    ]:
        val = os.environ.get(env_key, "").strip()
        if val:
            return provider, model, val
    ollama_model = _ollama_first_model()
    if ollama_model:
        return "ollama", f"ollama/{ollama_model}", "ollama"
    return "", "", ""


def main() -> int:
    provider, model, api_key = detect_provider()
    if not provider:
        print(
            json.dumps(
                {
                    "status": "no_provider",
                    "reason": "No API key found and Ollama not reachable on localhost:11434",
                    "checked": [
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
        resp = completion(
            model=model,
            messages=[
                {"role": "system", "content": "Reply with exactly: ok"},
                {"role": "user", "content": "ping"},
            ],
            max_tokens=20,
            api_key=api_key,
        )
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
