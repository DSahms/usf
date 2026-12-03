"""Provider registry with one base_url per provider (slice 4.0).

FREE-LLM is user-run: the app never starts a provider process. Status
words come from endpoint reachability only; secrets are paste-only and
never logged, stored in the database, or committed.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

NOT_RUNNING_MESSAGE = "FREE-LLM is not running"


@dataclass(frozen=True)
class Provider:
    """A single provider entry in the registry."""

    name: str
    base_url: str
    models: tuple[str, ...]


_PROVIDERS: tuple[Provider, ...] = (
    Provider(
        name="FREE-LLM",
        base_url="http://127.0.0.1:4000/v1",
        models=("auto:coding",),
    ),
    Provider(
        name="freeLLMAPI",
        base_url="http://127.0.0.1:31415/v1",
        models=("auto",),
    ),
    Provider(
        name="META",
        base_url="https://api.meta.ai/v1",
        models=("muse-spark-1.3-contributor", "muse-wonder-1.0"),
    ),
)

_DEFAULT = "FREE-LLM"


class _Registry:
    """Read-only view over the frozen provider table."""

    def __init__(self, providers: tuple[Provider, ...], default: str) -> None:
        self._providers = providers
        self._by_name = {p.name: p for p in providers}
        self._default = self._by_name[default]

    def providers(self) -> tuple[Provider, ...]:
        """Return every provider in dropdown order."""
        return self._providers

    def default(self) -> Provider:
        """Return the pre-selected default provider."""
        return self._default

    def get(self, name: str) -> Provider:
        """Return one provider by name; unknown names raise KeyError."""
        return self._by_name[name]


registry = _Registry(_PROVIDERS, _DEFAULT)


def probe(name: str, transport: httpx.BaseTransport | None = None) -> list[str]:
    """Query one provider endpoint and build its category list.

    Categories come from the endpoint response only; nothing is
    hardcoded. A transport may be injected for tests.
    """
    provider = registry.get(name)
    client = httpx.Client(base_url=provider.base_url, transport=transport, timeout=5.0)
    with client:
        response = client.get("/categories")
        response.raise_for_status()
        payload = response.json()
    categories = payload.get("categories", [])
    return [str(item) for item in categories]


def check_text(name: str, reachable: bool) -> str:
    """Return the plain-language status word for one provider."""
    if reachable:
        return "Works"
    if name == "FREE-LLM":
        return NOT_RUNNING_MESSAGE
    return "Needs a key"
