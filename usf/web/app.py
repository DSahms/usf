"""FastAPI app factory for the admin web shell (slice 4.1).

Loopback-only: the process binds 127.0.0.1 (see serve.py) and this
middleware returns 403 for a foreign Host header or a non-loopback
client address. No wizard logic yet.
"""

from __future__ import annotations

import ipaddress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / "static"
TEMPLATES_DIR = HERE / "templates"

ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
STEP_NAMES = ("Database", "Models", "Keys", "Roster", "Check everything")


class LoopbackOnlyMiddleware(BaseHTTPMiddleware):
    """Refuse non-local clients and foreign Host headers with 403."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        host = (request.headers.get("host", "").split(":")[0] or "").lower()
        if host not in ALLOWED_HOSTS:
            return Response("forbidden: foreign host", status_code=403)
        client = request.client
        if client is not None:
            try:
                if not ipaddress.ip_address(client.host).is_loopback:
                    return Response("forbidden: non-local client", status_code=403)
            except ValueError:
                pass
        return await call_next(request)


def create_app() -> FastAPI:
    """Build the slice 4.1 web shell application."""
    app = FastAPI(title="USF Administration", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LoopbackOnlyMiddleware)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    @app.get("/health")
    def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        steps = [{"n": i + 1, "name": name} for i, name in enumerate(STEP_NAMES)]
        return templates.TemplateResponse(
            request,
            "shell.html",
            {"steps": steps, "current": 1, "total": 5},
        )

    return app
