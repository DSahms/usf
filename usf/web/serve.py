"""Serve the slice 4.1 admin web shell on loopback only."""

from __future__ import annotations

import uvicorn

from usf.web.app import create_app

HOST = "127.0.0.1"
PORT = 8000


def main() -> None:
    """Run uvicorn bound to 127.0.0.1 only."""
    uvicorn.run(create_app(), host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
