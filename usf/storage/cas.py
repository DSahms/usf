"""Local content-addressed store for artifact blobs (Slice 6, ADR 0012)."""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from typing import Protocol


class CasStore(Protocol):
    """Content-addressed blob store keyed by SHA-256 hex."""

    def put(self, data: bytes) -> str: ...
    def get(self, hash_hex: str) -> bytes: ...
    def exists(self, hash_hex: str) -> bool: ...
    def list_orphans(self) -> list[str]: ...


class LocalCasStore(CasStore):
    """Filesystem CAS rooted at ``USF_CAS_ROOT`` (default ``./cas``).

    Layout: ``root / hash_hex[:2] / hash_hex``. Writes are atomic
    (temp file in the target directory, then rename).
    """

    def __init__(self, root: Path | None = None) -> None:
        if root is None:
            env_root = os.environ.get("USF_CAS_ROOT")
            resolved = Path(env_root) if env_root else Path("./cas")
        else:
            resolved = root
        resolved.mkdir(parents=True, exist_ok=True)
        self.root = resolved

    def _path(self, hash_hex: str) -> Path:
        return self.root / hash_hex[:2] / hash_hex

    def put(self, data: bytes) -> str:
        """Write ``data`` atomically and return its SHA-256 hex digest."""
        hash_hex = hashlib.sha256(data).hexdigest()
        target = self._path(hash_hex)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            return hash_hex
        fd, tmp_name = tempfile.mkstemp(dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as tmp:
                tmp.write(data)
            Path(tmp_name).replace(target)
        except BaseException:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        return hash_hex

    def get(self, hash_hex: str) -> bytes:
        """Read the blob and verify its hash; raise ValueError on mismatch."""
        data = self._path(hash_hex).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != hash_hex:
            raise ValueError(
                f"integrity check failed: content hash mismatch "
                f"(expected {hash_hex}, got {actual})"
            )
        return data

    def exists(self, hash_hex: str) -> bool:
        """Return True when the blob for ``hash_hex`` is on disk."""
        return self._path(hash_hex).is_file()

    def list_orphans(self) -> list[str]:
        """Return stored hashes with no artifact row; sweep deferred (ADR 0012)."""
        # Orphan sweep is a future background job; Slice 6 reports only.
        return []
