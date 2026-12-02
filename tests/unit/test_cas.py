"""Slice 6 unit tests — LocalCasStore (filesystem only, no database)."""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from usf.storage.cas import LocalCasStore


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    target = tmp_path / "cas"
    monkeypatch.setenv("USF_CAS_ROOT", str(target))
    return target


@pytest.fixture
def store(root: Path) -> Iterator[LocalCasStore]:
    yield LocalCasStore()


def test_put_returns_sha256_and_lays_out_shard(store: LocalCasStore, root: Path) -> None:
    digest = store.put(b"hello world")
    assert digest == hashlib.sha256(b"hello world").hexdigest()
    assert (root / digest[:2] / digest).read_bytes() == b"hello world"


def test_put_is_idempotent_for_same_content(store: LocalCasStore, root: Path) -> None:
    first = store.put(b"same")
    second = store.put(b"same")
    assert first == second
    assert store.get(first) == b"same"


def test_get_verifies_hash(store: LocalCasStore, root: Path) -> None:
    digest = store.put(b"pristine")
    (root / digest[:2] / digest).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="(?i)(integrity|hash)"):
        store.get(digest)


def test_exists_reports_presence(store: LocalCasStore) -> None:
    digest = store.put(b"here")
    assert store.exists(digest) is True
    assert store.exists("0" * 64) is False


def test_root_from_env_created_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    missing = tmp_path / "not-yet" / "cas"
    monkeypatch.setenv("USF_CAS_ROOT", str(missing))
    created = LocalCasStore()
    assert created.root == missing
    assert missing.is_dir()


def test_explicit_root_used_verbatim(tmp_path: Path) -> None:
    if "USF_CAS_ROOT" in os.environ:
        del os.environ["USF_CAS_ROOT"]
    explicit = tmp_path / "explicit"
    created = LocalCasStore(explicit)
    assert created.root == explicit
    assert explicit.is_dir()


def test_default_root_used_when_env_unset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("USF_CAS_ROOT", raising=False)
    monkeypatch.chdir(tmp_path)
    created = LocalCasStore()
    assert created.root.resolve() == (tmp_path / "cas").resolve()
    assert created.root.is_dir()


def test_list_orphans_returns_empty_with_deferral_note(store: LocalCasStore) -> None:
    store.put(b"blob")
    assert store.list_orphans() == []
