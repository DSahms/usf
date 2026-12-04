"""Operator session state for the admin GUI (slice 4.2).

First-run admin actor creation, click-set PIN stored as a salted hash only,
per-provider skip selections, and service-layer operator authorization.
Server-side files only; never the database for secrets.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import secrets
from pathlib import Path

from usf.domain.errors import ActorUnauthorized

_HERE = Path(__file__).resolve().parent
PIN_FILE = Path(os.environ.get("USF_PIN_FILE", str(_HERE / "pin-hash.json")))
ACTOR_FILE = Path(os.environ.get("USF_ACTOR_FILE", str(_HERE / "session-actors.json")))


def _read_json(path: Path) -> dict[str, object]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: dict[str, object]) -> None:
    path.write_text(json.dumps(data), encoding="utf-8")


def session_actor_names() -> list[str]:
    data = _read_json(ACTOR_FILE)
    actors = data.get("actors")
    return [str(a) for a in actors] if isinstance(actors, list) else []


def admin_created() -> bool:
    return "admin" in session_actor_names()


def ensure_admin_actor() -> None:
    names = session_actor_names()
    if "admin" in names:
        return
    names.append("admin")
    _write_json(ACTOR_FILE, {"actors": names})


def require_operator(actor: str) -> str:
    """Service-layer authorization: only the admin operator passes."""
    if actor != "admin":
        raise ActorUnauthorized(
            "operator authorization required",
            context={},
        )
    return actor


def set_pin(pin: str) -> None:
    if not pin.isdigit() or not 4 <= len(pin) <= 8:
        raise ValueError("PIN must be 4-8 digits")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 100_000).hex()
    _write_json(PIN_FILE, {"salt": salt, "hash": digest})


def pin_hash_record() -> str | None:
    data = _read_json(PIN_FILE)
    salt = data.get("salt")
    digest = data.get("hash")
    if isinstance(salt, str) and isinstance(digest, str):
        return f"{salt}${digest}"
    return None


def reset_session_state() -> None:
    for path in (PIN_FILE, ACTOR_FILE):
        with contextlib.suppress(OSError):
            path.unlink()
