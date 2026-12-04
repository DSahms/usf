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
    """Registry over the frozen provider table plus wizard additions.

    The three P2 providers, their order, defaults, and base URLs are frozen
    (accept-17/20/22). The P5 wizard may add providers and override base URLs
    per Ruling 49; additions sort after the frozen table and never mutate it.
    """

    def __init__(self, providers: tuple[Provider, ...], default: str) -> None:
        self._providers = providers
        self._by_name = {p.name: p for p in providers}
        self._default = self._by_name[default]
        self._extra: dict[str, Provider] = {}
        self._url_overrides: dict[str, str] = {}

    def providers(self) -> tuple[Provider, ...]:
        """Return every provider in dropdown order (frozen first)."""
        added = tuple(self._extra[name] for name in sorted(self._extra))
        return self._providers + added

    def default(self) -> Provider:
        """Return the pre-selected default provider."""
        return self._default

    def get(self, name: str) -> Provider:
        """Return one provider by name; unknown names raise KeyError."""
        if name in self._extra:
            entry = self._extra[name]
            url = self._url_overrides.get(name, entry.base_url)
            return Provider(name=entry.name, base_url=url, models=entry.models)
        known = self._by_name[name]
        url = self._url_overrides.get(name, known.base_url)
        if url == known.base_url:
            return known
        return Provider(name=known.name, base_url=url, models=known.models)

    def add(self, name: str, base_url: str) -> Provider:
        """Register one wizard-added provider entry (slice 4.4)."""
        entry = Provider(name=name, base_url=base_url, models=())
        self._extra[name] = entry
        return entry

    def set_base_url(self, name: str, base_url: str) -> Provider:
        """Record a pasted base URL for one provider (slice 4.4)."""
        self.get(name)
        self._url_overrides[name] = base_url
        return self.get(name)


def restore_extra_providers(saved: dict[str, str]) -> None:
    """Re-apply persisted wizard provider additions (idempotent)."""
    for name, base_url in saved.items():
        if not name or not base_url:
            continue
        try:
            if name in registry._by_name or name in registry._extra:
                registry.set_base_url(name, base_url)
            else:
                registry.add(name, base_url)
        except KeyError:
            continue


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


def list_models(name: str, transport: httpx.BaseTransport | None = None) -> list[str]:
    """Return the model list for one provider.

    Queries the provider list endpoint first; falls back to the registry
    models when unreachable (slice 4.5 static fallback). Never hardcoded.
    """
    provider = registry.get(name)
    try:
        client = httpx.Client(base_url=provider.base_url, transport=transport, timeout=5.0)
        with client:
            response = client.get("/models")
            response.raise_for_status()
            payload = response.json()
        raw = payload.get("models", payload.get("data", []))
        items = []
        if isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict):
                    label = item.get("id", item.get("name", ""))
                    items.append(str(label))
                else:
                    items.append(str(item))
        if items:
            return items
    except Exception:
        pass
    return list(provider.models)


def check_text(name: str, reachable: bool) -> str:
    """Return the plain-language status word for one provider."""
    if reachable:
        return "Works"
    if name == "FREE-LLM":
        return NOT_RUNNING_MESSAGE
    return "Needs a key"
