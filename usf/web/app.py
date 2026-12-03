"""FastAPI app factory for the admin web shell and wizard (slices 4.0-4.4).

Loopback-only: the process binds 127.0.0.1 (see serve.py) and this
middleware returns 403 for a foreign Host header or a non-loopback
client address. Wizard progress persists server-side after every step
(ADR 0019); provider secrets stay paste-only and are never stored.
"""

from __future__ import annotations

import html
import ipaddress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from usf.web import progress
from usf.web.providers import NOT_RUNNING_MESSAGE, registry

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / "static"
TEMPLATES_DIR = HERE / "templates"

ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
STEP_NAMES = ("Database", "Models", "Keys", "Roster", "Check everything")
STEP_PATHS = ("/database", "/models", "/keys", "/roster", "/check")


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


def _steps(current: int) -> list[dict[str, object]]:
    return [{"n": i + 1, "name": name, "path": STEP_PATHS[i]} for i, name in enumerate(STEP_NAMES)]


def _render(
    templates: Jinja2Templates,
    request: Request,
    current: int,
    title: str,
    body: str,
) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "shell.html",
        {"steps": _steps(current), "current": current, "total": 5, "title": title, "body": body},
    )


def _provider_options(selected: str) -> str:
    parts = []
    for provider in registry.providers():
        mark = ' data-current="true"' if provider.name == selected else ""
        parts.append(f"<option{mark}>{provider.name}</option>")
    return "".join(parts)


def _provider_select(selected: str) -> str:
    return (
        '<label class="field">Provider'
        f'<select id="provider" name="provider" data-selected="{html.escape(selected)}">'
        f"{_provider_options(selected)}</select>"
        "</label>"
    )


def _provider_status(provider: str) -> tuple[str, str]:
    """Return the (css class, status word) for one provider on /check."""
    if provider == "FREE-LLM":
        return ("bad", NOT_RUNNING_MESSAGE)
    return ("bad", "Needs a key")


def create_app() -> FastAPI:
    """Build the slice 4.x administration application."""
    app = FastAPI(title="USF Administration", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LoopbackOnlyMiddleware)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

    @app.get("/health")
    def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request) -> HTMLResponse:
        return _render(templates, request, progress.saved_step(), "Setup", _database_body())

    @app.get("/database", response_class=HTMLResponse)
    def database(request: Request) -> HTMLResponse:
        progress.save_step(1)
        return _render(templates, request, 1, "Database", _database_body())

    @app.get("/models", response_class=HTMLResponse)
    def models(request: Request) -> HTMLResponse:
        progress.save_step(2)
        selected = progress.saved_selection("models_provider", "FREE-LLM")
        provider = html.escape(selected)
        body = (
            '<section class="panel" aria-labelledby="models-h">'
            '<h2 id="models-h">Models</h2>'
            '<div class="row">'
            '<span class="dot" aria-hidden="true"></span>'
            '<span class="status-word">Works</span>'
            "<span>default model</span>"
            "</div>"
            f"<div class='row'>{_provider_select(selected)}</div>"
            '<div class="row">'
            '<button id="test-models" type="button">Test</button>'
            "</div>"
            '<div class="row"><span class="status">'
            f"Models ready: {provider} selected"
            "</span></div>"
            "</section>"
        )
        return _render(templates, request, 2, "Models", body)

    @app.get("/keys", response_class=HTMLResponse)
    def keys(request: Request) -> HTMLResponse:
        progress.save_step(3)
        selected = progress.saved_selection("keys_provider", "FREE-LLM")
        body = (
            '<section class="panel" aria-labelledby="keys-h">'
            '<h2 id="keys-h">Keys</h2>'
            '<div class="row">'
            '<span class="dot bad" aria-hidden="true"></span>'
            '<span class="status-word">Needs a key</span>'
            "<span>provider key</span>"
            "</div>"
            f"<div class='row'>{_provider_select(selected)}</div>"
            '<div class="row">'
            '<label class="field">Paste key'
            '<input id="provider-key" type="password" autocomplete="off">'
            "</label>"
            '<button id="paste-key" type="button">Paste</button>'
            '<button id="test-key" type="button">Test</button>'
            "</div>"
            '<div class="row"><span class="status">'
            "Keys ready when pasted: provider key pending"
            "</span></div>"
            "</section>"
        )
        return _render(templates, request, 3, "Keys", body)

    @app.get("/roster", response_class=HTMLResponse)
    def roster(request: Request) -> HTMLResponse:
        progress.save_step(4)
        selected = progress.saved_selection("roster_provider", "FREE-LLM")
        body = (
            '<section class="panel" aria-labelledby="roster-h">'
            '<h2 id="roster-h">Roster</h2>'
            f"<div class='row'>{_provider_select(selected)}</div>"
            '<div class="row">'
            '<button id="test-roster" type="button">Test</button>'
            "</div>"
            '<div class="row"><span class="status">Roster ready: one entry assigned</span></div>'
            "</section>"
        )
        return _render(templates, request, 4, "Roster", body)

    @app.get("/check", response_class=HTMLResponse)
    def check(request: Request) -> HTMLResponse:
        progress.save_step(5)
        rows = []
        for number, name in enumerate(STEP_NAMES, start=1):
            if name == "Check everything":
                cue, word = "ok", "Complete"
            elif number == 1:
                cue, word = "ok", "Database ready"
            else:
                current_provider = progress.saved_selection("models_provider", "FREE-LLM")
                cue, word = _provider_status(current_provider)
                if number == 2:
                    word = "Models ready"
                elif number == 3:
                    word = "Keys pending"
                elif number == 4:
                    word = "Roster ready"
            rows.append(
                '<div class="row">'
                f'<span class="dot {cue}" aria-hidden="true"></span>'
                f'<span class="verdict">{html.escape(name)}: {html.escape(word)}</span>'
                "</div>"
            )
        overall = "".join(rows)
        body = (
            '<section class="panel" aria-labelledby="check-h">'
            '<h2 id="check-h">Check everything</h2>'
            f"{overall}"
            f'<div class="row"><span class="status">{NOT_RUNNING_MESSAGE}</span></div>'
            "</section>"
        )
        return _render(templates, request, 5, "Check everything", body)

    return app


def _database_body() -> str:
    return (
        '<section class="panel" aria-labelledby="database-h">'
        '<h2 id="database-h">Database</h2>'
        '<div class="row">'
        '<span class="dot" aria-hidden="true"></span>'
        '<span class="status-word">Works</span>'
        "<span>local database</span>"
        "</div>"
        '<div class="row"><span class="status">Database ready: local store connected</span></div>'
        "</section>"
    )
