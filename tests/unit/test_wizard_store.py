"""Slice 4.3-4.5 unit tests - database probe, registry overlay, skip storage."""

from __future__ import annotations

import pytest

from usf.services import wizard_store


def test_probe_local_store_ready() -> None:
    probe = wizard_store.probe_database("local")
    assert probe.ok is True
    assert probe.message == "Database ready: local store connected"


def test_probe_unknown_store_failure_word() -> None:
    probe = wizard_store.probe_database("zz-no-such-store")
    assert probe.ok is False
    assert "failure" in probe.message.lower() or "not connected" in probe.message.lower()


def test_probe_failure_carries_no_secret() -> None:
    probe = wizard_store.probe_database("zz-fake-store")
    assert "zz-fake" not in probe.message


def test_resolve_secret_through_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZZ_UNIT_DB_REF", "zz-unit-db-value")
    secret = wizard_store.resolve_database_secret("ZZ_UNIT_DB_REF")
    assert secret.reveal() == "zz-unit-db-value"
    assert "zz-unit-db-value" not in repr(secret)


def test_resolve_secret_missing_raises_key_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ZZ_UNIT_DB_ABSENT", raising=False)
    with pytest.raises(KeyError):
        wizard_store.resolve_database_secret("ZZ_UNIT_DB_ABSENT")


def test_resolve_secret_blank_raises_key_error() -> None:
    with pytest.raises(KeyError):
        wizard_store.resolve_database_secret("")


def _snapshot() -> tuple[dict[str, object], dict[str, str]]:
    from usf.web import providers

    return dict(providers.registry._extra), dict(providers.registry._url_overrides)


def _restore(extra: dict[str, object], overrides: dict[str, str]) -> None:
    from usf.web import providers

    providers.registry._extra.clear()
    providers.registry._extra.update(extra)  # type: ignore[arg-type]
    providers.registry._url_overrides.clear()
    providers.registry._url_overrides.update(overrides)


def test_registry_add_appends_after_frozen() -> None:
    from usf.web import providers

    extra, overrides = _snapshot()
    try:
        providers.registry.add("zz-unit-provider", "http://127.0.0.1:49999/v1")
        names = [p.name for p in providers.registry.providers()]
        assert names[:3] == ["FREE-LLM", "freeLLMAPI", "META"]
        assert names[-1] == "zz-unit-provider"
        assert providers.registry.default().name == "FREE-LLM"
    finally:
        _restore(extra, overrides)


def test_registry_base_url_override_used_by_get() -> None:
    from usf.web import providers

    extra, overrides = _snapshot()
    try:
        providers.registry.set_base_url("FREE-LLM", "http://127.0.0.1:49979/v1")
        assert providers.registry.get("FREE-LLM").base_url == "http://127.0.0.1:49979/v1"
        assert providers.registry.get("META").base_url == "https://api.meta.ai/v1"
    finally:
        _restore(extra, overrides)


def test_registry_unknown_name_raises_key_error() -> None:
    from usf.web import providers

    with pytest.raises(KeyError):
        providers.registry.get("zz-no-such-provider")


def test_restore_extra_providers_roundtrip() -> None:
    from usf.web import providers

    extra, overrides = _snapshot()
    try:
        providers.restore_extra_providers({"zz-unit-saved": "http://127.0.0.1:49998/v1"})
        assert "zz-unit-saved" in [p.name for p in providers.registry.providers()]
        providers.restore_extra_providers({"zz-unit-saved": "http://127.0.0.1:49998/v1"})
        count = [p.name for p in providers.registry.providers()].count("zz-unit-saved")
        assert count == 1
    finally:
        _restore(extra, overrides)


def test_list_models_falls_back_to_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    from usf.web import providers

    def boom(*args: object, **kwargs: object) -> httpx.Client:
        raise ConnectionError("zz unreachable")

    monkeypatch.setattr(httpx, "Client", boom)
    assert providers.list_models("FREE-LLM") == ["auto:coding"]


def test_skip_selection_roundtrip(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from usf.web import progress

    monkeypatch.setattr(progress, "STATE_FILE", tmp_path / "wizard-state.json")
    progress.save_selection("skipped_providers", "freeLLMAPI,META")
    assert progress.saved_selection("skipped_providers", "") == "freeLLMAPI,META"
