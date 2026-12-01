"""Structured JSON logging to stderr. Implements CONVENTIONS.md Logging."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

from usf.correlation import current


class _JsonFormatter(logging.Formatter):
    """Render a log record as a single JSON object line."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "correlation_id": current(),
            "project_id": None,
            "event_id": None,
        }
        return json.dumps(payload)


def configure_logging(level: str) -> None:
    """Attach a JSON handler on stderr to the root logger (one root logger)."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if isinstance(getattr(handler, "formatter", None), _JsonFormatter):
            root.removeHandler(handler)
    handler = logging.StreamHandler(stream=sys.stderr)
    handler.setFormatter(_JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level)
