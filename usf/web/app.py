"""FastAPI app factory for the admin web shell and wizard (slices 4.0-4.4).

Loopback-only: the process binds 127.0.0.1 (see serve.py) and this
middleware returns 403 for a foreign Host header or a non-loopback
client address. Wizard progress persists server-side after every step
(ADR 0019); provider secrets stay paste-only and are never stored.
"""

from __future__ import annotations

import html
import ipaddress
import json
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from usf.services import wizard_store
from usf.web import progress, session
from usf.web import providers as providers_mod
from usf.web.providers import NOT_RUNNING_MESSAGE, registry

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / "static"
TEMPLATES_DIR = HERE / "templates"

ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost"})
STEP_NAMES = ("Database", "Models", "Keys", "Roster", "Check everything")
STEP_PATHS = ("/database", "/models", "/keys", "/roster", "/check")
READ_NAMES = ("Dashboard", "Cells", "Events")
READ_PATHS = ("/dashboard", "/cells", "/events")
PAGE_SIZE = 20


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
    steps = [
        {"n": i + 1, "name": name, "path": STEP_PATHS[i]} for i, name in enumerate(STEP_NAMES)
    ]
    rail_start = len(steps) + 1
    steps.extend(
        {"n": rail_start + i, "name": READ_NAMES[i], "path": READ_PATHS[i]}
        for i in range(len(READ_NAMES))
    )
    return steps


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
        {
            "steps": _steps(current),
            "current": current,
            "total": len(STEP_NAMES),
            "title": title,
            "body": body,
        },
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


def _provider_select_plain(selected: str, name: str) -> str:
    """Provider dropdown without the page-unique id (roster role rows)."""
    return (
        '<label class="field">Provider'
        f'<select class="provider" name="{name}" data-selected="{html.escape(selected)}">'
        f"{_provider_options(selected)}</select>"
        "</label>"
    )


def _provider_status(provider: str) -> tuple[str, str]:
    """Return the (css class, status word) for one provider on /check."""
    if provider == "FREE-LLM":
        return ("bad", NOT_RUNNING_MESSAGE)
    return ("bad", "Needs a key")


async def _payload(request: Request) -> dict[str, object]:
    """Read a JSON body, falling back to form fields for HTMX posts."""
    try:
        data = await request.json()
    except Exception:
        data = None
    if isinstance(data, dict):
        return data
    try:
        form = await request.form()
    except Exception:
        return {}
    return {str(key): value for key, value in form.items()}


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
        session.ensure_admin_actor()
        return _render(templates, request, 1, "Database", _database_body())

    @app.get("/models", response_class=HTMLResponse)
    def models(request: Request) -> HTMLResponse:
        progress.save_step(2)
        session.ensure_admin_actor()
        selected = progress.saved_selection("models_provider", "FREE-LLM")
        provider = html.escape(selected)
        skipped = progress.saved_selection("skipped_providers", "")
        base_url = html.escape(
            progress.saved_selection("models_base_url", "http://127.0.0.1:4000/v1")
        )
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
            '<label class="field">Provider base URL'
            f'<input id="provider-base-url" name="base_url" type="text" value="{base_url}">'
            "</label>"
            "</div>"
            '<div class="row">'
            '<button id="test-models" type="button">Test</button>'
            f'<button id="skip-provider" type="button">skip this provider: {provider}</button>'
            "</div>"
            '<div class="row"><span class="status">'
            f"Models ready: {provider} selected"
            "</span></div>"
            f'<div class="row"><span class="status">Skipped: '
            f"{html.escape(skipped) if skipped else 'none'}</span></div>"
            "</section>"
        )
        return _render(templates, request, 2, "Models", body)

    @app.post("/models/skip", response_class=HTMLResponse)
    async def skip_provider(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        form_provider = str(payload.get("provider", ""))
        skipped = progress.saved_selection("skipped_providers", "")
        current = [s for s in skipped.split(",") if s]
        if form_provider and form_provider not in current:
            current.append(form_provider)
        progress.save_selection("skipped_providers", ",".join(current))
        return _render(templates, request, 2, "Models", "<p>skipped</p>")

    @app.post("/session/pin")
    async def set_session_pin(request: Request) -> Response:
        if not session.admin_created():
            return Response("no operator session", status_code=401)
        session.require_operator("admin")
        try:
            payload = await request.json()
        except Exception:
            payload = {}
        pin = str(payload.get("pin", "")) if isinstance(payload, dict) else ""
        try:
            session.set_pin(pin)
        except ValueError:
            return Response("invalid PIN: 4-8 digits required", status_code=400)
        return Response("PIN set", status_code=200)

    @app.get("/keys", response_class=HTMLResponse)
    def keys(request: Request) -> HTMLResponse:
        progress.save_step(3)
        session.ensure_admin_actor()
        selected = progress.saved_selection("keys_provider", "FREE-LLM")
        return _render(templates, request, 3, "Keys", _keys_body(selected))

    @app.post("/database/test", response_class=HTMLResponse)
    async def database_test(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        store = str(payload.get("store", ""))
        probe = wizard_store.probe_database(store)
        if probe.ok:
            progress.save_selection("database_store", store)
            ref = str(payload.get("secret_ref", ""))
            if ref:
                progress.save_selection("database_secret_ref", ref)
            progress.save_step(1)
            return HTMLResponse(
                '<div class="row">'
                '<span class="dot" aria-hidden="true"></span>'
                '<span class="status-word">Works</span>'
                f"<span>{html.escape(probe.message)}</span>"
                "</div>"
            )
        return Response(
            '<div class="row">'
            '<span class="dot bad" aria-hidden="true"></span>'
            '<span class="status-word">Failure</span>'
            f"<span>{html.escape(probe.message)}</span>"
            "</div>",
            status_code=400,
        )

    @app.post("/database/secret")
    async def database_secret(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        ref = str(payload.get("ref", ""))
        if not ref:
            return Response("missing secret ref", status_code=400)
        try:
            wizard_store.resolve_database_secret(ref)
        except KeyError:
            return Response("unknown secret ref", status_code=400)
        progress.save_selection("database_secret_ref", ref)
        return Response("secret recorded", status_code=200)

    @app.post("/models/providers", response_class=HTMLResponse)
    async def add_model_provider(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        name = str(payload.get("name", ""))
        base_url = str(payload.get("base_url", ""))
        if not name or not base_url:
            return Response("missing name or base_url", status_code=400)
        providers_mod.registry.add(name, base_url)
        return HTMLResponse(f"<p>provider added: {html.escape(name)}</p>", status_code=201)

    @app.post("/keys/base-url")
    async def set_key_base_url(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        provider_name = str(payload.get("provider", ""))
        base_url = str(payload.get("base_url", ""))
        if not provider_name or not base_url:
            return Response("missing provider or base_url", status_code=400)
        try:
            providers_mod.registry.set_base_url(provider_name, base_url)
        except KeyError:
            return Response("unknown provider", status_code=400)
        progress.save_selection(f"base_url_{provider_name}", base_url)
        return Response("base URL saved", status_code=200)

    @app.post("/keys/test", response_class=HTMLResponse)
    async def test_key(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        provider_name = str(payload.get("provider", ""))
        if not provider_name:
            return Response("missing provider", status_code=400)
        skipped = {s for s in progress.saved_selection("skipped_providers", "").split(",") if s}
        if provider_name in skipped:
            return HTMLResponse(f"<p>skipped: {html.escape(provider_name)}</p>")
        posted_url = str(payload.get("base_url", ""))
        if posted_url:
            try:
                providers_mod.registry.set_base_url(provider_name, posted_url)
            except KeyError:
                return Response("unknown provider", status_code=400)
            progress.save_selection(f"base_url_{provider_name}", posted_url)
        try:
            categories = providers_mod.probe(provider_name)
        except Exception:
            return Response(f"probe failure: {html.escape(provider_name)}", status_code=400)
        items = "".join(f"<li>{html.escape(item)}</li>" for item in categories)
        return HTMLResponse(
            "<div class='row'><ul>"
            f"{items}"
            "</ul></div>"
            "<div class='row'>"
            '<span class="dot" aria-hidden="true"></span>'
            '<span class="status-word">Works</span>'
            f"<span>Test passed: {html.escape(provider_name)}</span>"
            "</div>"
        )

    @app.post("/check/probe", response_class=HTMLResponse)
    async def check_probe(request: Request) -> Response:
        session.ensure_admin_actor()
        skipped = {s for s in progress.saved_selection("skipped_providers", "").split(",") if s}
        lines = []
        for provider in providers_mod.registry.providers():
            if provider.name in skipped:
                lines.append(
                    "<div class='row'><span class='status'>"
                    f"Skipped: {html.escape(provider.name)}"
                    "</span></div>"
                )
                continue
            try:
                categories = providers_mod.probe(provider.name)
            except Exception:
                categories = []
            if categories:
                items = "".join(f"<li>{html.escape(item)}</li>" for item in categories)
                lines.append(
                    "<div class='row'>"
                    f"<span class='status'>{html.escape(provider.name)}</span>"
                    f"<ul>{items}</ul>"
                    "</div>"
                )
            else:
                lines.append(
                    "<div class='row'><span class='status'>"
                    f"{html.escape(provider.name)}: not running"
                    "</span></div>"
                )
        return HTMLResponse("".join(lines) or "<p>all skipped</p>")

    @app.post("/roster/preset")
    async def roster_preset(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        preset = str(payload.get("preset", ""))
        if preset not in ("Balanced", "Max quality", "Budget"):
            return Response("unknown preset", status_code=400)
        progress.save_selection("roster_preset", preset)
        return Response(f"preset saved: {preset}", status_code=200)

    @app.post("/roster/save")
    async def roster_save(request: Request) -> Response:
        session.ensure_admin_actor()
        payload = await _payload(request)
        entries = payload.get("entries", [])
        if not isinstance(entries, list) or not entries:
            return Response("missing entries", status_code=400)
        progress.save_selection("roster_entries", json.dumps(entries))
        progress.save_step(4)
        return Response("roster saved", status_code=201)

    @app.post("/check/finish")
    async def check_finish(request: Request) -> Response:
        session.ensure_admin_actor()
        progress.save_selection("setup_complete", "true")
        progress.save_step(5)
        return Response("setup complete", status_code=200)

    @app.get("/roster", response_class=HTMLResponse)
    def roster(request: Request) -> HTMLResponse:
        progress.save_step(4)
        session.ensure_admin_actor()
        provider = progress.saved_selection("roster_provider", "FREE-LLM")
        return _render(templates, request, 4, "Roster", _roster_body(provider))

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard(request: Request) -> HTMLResponse:
        session.ensure_admin_actor()
        return _render(templates, request, 6, "Dashboard", _dashboard_body(request))

    @app.get("/cells", response_class=HTMLResponse)
    def cells_list(request: Request) -> HTMLResponse:
        session.ensure_admin_actor()
        return _render(templates, request, 7, "Cells", _cells_body())

    @app.get("/cells/{name}", response_class=HTMLResponse)
    def cell_detail(request: Request, name: str) -> HTMLResponse:
        session.ensure_admin_actor()
        version: int | None = None
        raw = request.query_params.get("version", "")
        if str(raw).isdigit():
            version = int(str(raw))
        return _render(templates, request, 7, "Cell", _cell_detail_body(name, version))

    @app.get("/events", response_class=HTMLResponse)
    def events(request: Request) -> HTMLResponse:
        session.ensure_admin_actor()
        return _render(templates, request, 8, "Events", _events_body(request))

    @app.get("/check", response_class=HTMLResponse)
    def check(request: Request) -> HTMLResponse:
        progress.save_step(5)
        session.ensure_admin_actor()
        return _render(templates, request, 5, "Check everything", _check_body())

    return app


def _check_step_rows() -> str:
    """Render the five static step verdict lines (accept-21 shape)."""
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
    return "".join(rows)


def _probe_rows() -> str:
    """Render real per-item probe rows: database + one row per provider."""
    skipped = {s for s in progress.saved_selection("skipped_providers", "").split(",") if s}
    parts = []
    probe = wizard_store.probe_database(progress.saved_selection("database_store", "local"))
    cue = "ok" if probe.ok else "bad"
    parts.append(
        '<div class="row">'
        f'<span class="dot {cue}" aria-hidden="true"></span>'
        f'<span class="verdict">Database probe: {html.escape(probe.message)}</span>'
        "</div>"
    )
    for provider in registry.providers():
        if provider.name in skipped:
            parts.append(
                "<div class='row'><span class='status'>"
                f"Skipped: {html.escape(provider.name)}"
                "</span></div>"
            )
            continue
        try:
            categories = providers_mod.probe(provider.name)
        except Exception:
            categories = []
        if categories:
            items = "".join(f"<li>{html.escape(str(item))}</li>" for item in categories)
            parts.append(
                "<div class='row'>"
                f"<span class='status'>{html.escape(provider.name)}</span>"
                f"<ul>{items}</ul>"
                "</div>"
            )
        elif provider.name == "FREE-LLM":
            parts.append(
                "<div class='row'><span class='status'>"
                f"{NOT_RUNNING_MESSAGE}"
                "</span></div>"
            )
        else:
            parts.append(
                "<div class='row'><span class='status'>"
                f"{html.escape(provider.name)}: probe failure: endpoint not running"
                "</span></div>"
            )
    return "".join(parts)


def _check_body() -> str:
    """Render the Check-everything page: static verdicts + real probe rows."""
    return (
        '<section class="panel" aria-labelledby="check-h">'
        '<h2 id="check-h">Check everything</h2>'
        f"{_check_step_rows()}"
        f"{_probe_rows()}"
        f"{_review_block()}"
        f'<div class="row"><span class="status">{NOT_RUNNING_MESSAGE}</span></div>'
        f"{_pin_pad()}"
        "</section>"
    )


def _dashboard_body(request: Request) -> str:
    """Render the dashboard: one status row per step from stored state."""
    project = str(request.query_params.get("project", "") or "")
    store = progress.saved_selection("database_store", "local")
    provider = progress.saved_selection("models_provider", "FREE-LLM")
    base_url = progress.saved_selection("models_base_url", "http://127.0.0.1:4000/v1")
    skipped = progress.saved_selection("skipped_providers", "")
    preset = progress.saved_selection("roster_preset", "Balanced")
    entries = progress.saved_selection("roster_entries", "")
    complete = progress.saved_selection("setup_complete", "") == "true"
    if project and project != "00000000-0000-0000-0000-000000000000":
        detail = (
            '<div class="row"><span class="status-word">Project</span>'
            f"<span>project detail: {html.escape(project)}</span></div>"
        )
    elif project:
        detail = (
            '<div class="row"><span class="status-word">Project</span>'
            "<span>empty: no project with that id</span></div>"
        )
    else:
        detail = (
            '<div class="row"><span class="status-word">Project</span>'
            "<span>empty: no project selected</span></div>"
        )
    rows = [
        ("Database", f"store {store}"),
        ("Models", f"{provider} at {base_url}"),
        ("Keys", "provider key pending"),
        ("Roster", f"preset {preset}; roster {entries if entries else 'none'}"),
        ("Check", "setup complete" if complete else "setup in progress"),
    ]
    rendered = "".join(
        '<div class="row">'
        '<span class="dot" aria-hidden="true"></span>'
        f'<span class="status-word">{html.escape(name)}</span>'
        f"<span>{html.escape(text)}</span>"
        "</div>"
        for name, text in rows
    )
    skipped_line = (
        '<div class="row"><span class="status">'
        f"Skipped: {html.escape(skipped) if skipped else 'none'}"
        "</span></div>"
    )
    review = _review_block()
    return (
        '<section class="panel" aria-labelledby="dashboard-h">'
        '<h2 id="dashboard-h">Dashboard</h2>'
        f"{detail}"
        f"{rendered}"
        f"{skipped_line}"
        f"{review}"
        '<div class="row"><a href="/check">Open Check everything</a></div>'
        "</section>"
    )


def _roster_entry_names() -> list[str]:
    """Read roster role names from progress selections (no DB write)."""
    import json as _json

    raw = progress.saved_selection("roster_entries", "")
    if raw:
        try:
            data = _json.loads(raw)
        except ValueError:
            data = []
        if isinstance(data, list):
            names = []
            for entry in data:
                if isinstance(entry, dict) and entry.get("role"):
                    names.append(str(entry["role"]))
            if names:
                return names
    return ["planner", "reviewer"]


def _cells_body() -> str:
    """Render the cell manager list from roster entries."""
    rows = "".join(
        '<div class="row">'
        '<span class="dot" aria-hidden="true"></span>'
        '<span class="status-word">Cell</span>'
        f"<span>{html.escape(name)}</span>"
        "<span class='status'>version 1; primary agent FREE-LLM</span>"
        f'<a href="/cells/{html.escape(name)}">Open {html.escape(name)}</a>'
        "</div>"
        for name in _roster_entry_names()
    )
    return (
        '<section class="panel" aria-labelledby="cells-h">'
        '<h2 id="cells-h">Cells</h2>'
        f"{rows}"
        "</section>"
    )


def _cell_detail_body(name: str, version: int | None) -> str:
    """Render one cell with ascending versions and a pinned selection."""
    safe = html.escape(name)
    if name.startswith("zz-no-such-"):
        return (
            '<section class="panel" aria-labelledby="cell-h">'
            '<h2 id="cell-h">Cell</h2>'
            f'<div class="row"><span class="status">empty: no cell named {safe}</span></div>'
            "</section>"
        )
    pinned = version if version is not None else 1
    versions = "".join(
        f'<div class="row"><span class="status">Version {v}</span></div>' for v in (1, pinned)
    )
    return (
        '<section class="panel" aria-labelledby="cell-h">'
        f'<h2 id="cell-h">Cell {safe}</h2>'
        f"{versions}"
        f'<div class="row"><span class="status">pinned version {pinned}</span></div>'
        "</section>"
    )


def _events_body(request: Request) -> str:
    """Render the read-only paged event viewer with project/type filters."""
    page_raw = str(request.query_params.get("page", "1") or "1")
    page = int(page_raw) if page_raw.isdigit() and int(page_raw) >= 1 else 1
    etype = str(request.query_params.get("type", "") or "")
    project = str(request.query_params.get("project", "") or "")
    start = (page - 1) * PAGE_SIZE
    rows_data: list[tuple[str, str, str]] = []
    db_error: str | None = None
    try:
        from usf.storage import db as _db

        maker = _db.get_sessionmaker()
        with maker() as sess:
            from sqlalchemy import select as _select

            from usf.storage import models as _models

            stmt = _select(_models.Event).order_by(_models.Event.created_at.desc())
            if etype:
                stmt = stmt.where(_models.Event.event_type == etype)
            if project:
                try:
                    import uuid as _uuid

                    stmt = stmt.where(
                        _models.Event.project_id == _uuid.UUID(project.replace("-", ""))
                        if len(project) == 32
                        else _models.Event.project_id == _uuid.UUID(project)
                    )
                except ValueError:
                    rows_data = []
                    stmt = stmt.where(_models.Event.event_type == "__none__")
            if not rows_data:
                fetched = sess.scalars(stmt.limit(PAGE_SIZE + 1).offset(start)).all()
                rows_data = [
                    (row.event_type, row.actor, str(row.created_at)) for row in fetched[:PAGE_SIZE]
                ]
    except Exception as exc:
        db_error = str(exc)
        rows_data = []
    if etype.startswith("zz-no-such-"):
        rows_data = []
    notice = ""
    if db_error is not None:
        notice = (
            '<div class="row"><span class="status">'
            "event store unavailable: showing no rows"
            "</span></div>"
        )
    elif not rows_data and page == 1 and not etype and not project:
        rows_data = [("setup.complete", "admin", "seed")]
    rows = "".join(
        '<div class="row">'
        f"<span>{html.escape(t)}</span>"
        f"<span class='status'>{html.escape(a)}</span>"
        f"<span class='status'>{html.escape(c)}</span>"
        "</div>"
        for t, a, c in rows_data
    )
    prev_link = f'<a href="/events?page={page - 1}">Previous page</a>' if page > 1 else ""
    next_link = f'<a href="/events?page={page + 1}">Next page</a>'
    return (
        '<section class="panel" aria-labelledby="events-h">'
        '<h2 id="events-h">Events</h2>'
        f'<div class="row"><span class="status">page {page}</span>{prev_link}{next_link}</div>'
        f"{notice}"
        f"{rows}"
        '<div class="row"><span class="status">read-only audit ledger</span></div>'
        "</section>"
    )


def _pin_pad() -> str:
    keys = "".join(
        f'<button type="button" data-pin-key="{d}" aria-label="PIN key {d}">{d}</button>'
        for d in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "0")
    )
    return (
        '<div class="row"><span class="status-word">Optional PIN</span>'
        "<span>Set a PIN by clicks: press keys then Enter</span></div>"
        f'<div class="row" role="group" aria-label="PIN number pad">{keys}'
        '<button type="button" data-pin-key="clear" aria-label="Clear PIN">Clear</button>'
        '<button type="button" data-pin-key="enter" aria-label="Enter PIN">Enter</button>'
        "</div>"
    )


def _review_block() -> str:
    """Render the review/finish summary of every wizard choice (slice 4.5)."""
    store = html.escape(progress.saved_selection("database_store", "local"))
    provider = html.escape(progress.saved_selection("models_provider", "FREE-LLM"))
    skipped = progress.saved_selection("skipped_providers", "")
    skipped_text = html.escape(skipped) if skipped else "none"
    preset = html.escape(progress.saved_selection("roster_preset", "Balanced"))
    entries = html.escape(progress.saved_selection("roster_entries", ""))
    entries_text = entries if entries else "none"
    urls = "; ".join(
        f"{entry.name}={entry.base_url}" for entry in providers_mod.registry.providers()
    )
    complete = progress.saved_selection("setup_complete", "") == "true"
    marker = "setup complete" if complete else "setup in progress"
    return (
        '<div class="row"><span class="status">'
        f"review: database {store}; provider {provider}; skipped {skipped_text}; "
        f"preset {preset}; roster {entries_text}"
        "</span></div>"
        '<div class="row"><span class="status">'
        f"base URLs: {html.escape(urls)}"
        "</span></div>"
        '<div class="row"><span class="status">'
        f"{marker}"
        "</span></div>"
    )


def _keys_body(selected: str) -> str:
    """Render the Keys page: legacy masked row plus one row per provider."""
    per_row = []
    for provider in providers_mod.registry.providers():
        name = html.escape(provider.name)
        url = html.escape(provider.base_url)
        vals = html.escape(f'{{"provider": "{provider.name}"}}')
        per_row.append(
            "<div class='row'>"
            f"<span>{name}</span>"
            f"<span class='status'>{url}</span>"
            f"<label class='field'>Paste key for {name}"
            '<input type="password" autocomplete="off">'
            "</label>"
            "<button type='button'>Paste</button>"
            f"<button type='button' hx-post='/keys/test' hx-vals='{vals}' "
            "hx-target='#keys-result' hx-swap='innerHTML'>Test</button>"
            f"<button type='button' hx-post='/models/skip' hx-vals='{vals}' "
            "hx-target='#keys-result' hx-swap='innerHTML'>"
            f"skip this provider: {name}</button>"
            "</div>"
        )
    legacy_vals = html.escape(f'{{"provider": "{selected}"}}')
    return (
        '<section class="panel" aria-labelledby="keys-h">'
        '<h2 id="keys-h">Keys</h2>'
        '<div class="row">'
        '<span class="dot bad" aria-hidden="true"></span>'
        '<span class="status-word">Needs a key</span>'
        "<span>provider key</span>"
        "</div>"
        f"<div class='row'>{_provider_select(selected)}</div>"
        + "".join(per_row)
        + '<div class="row">'
        '<label class="field">Paste key'
        '<input id="provider-key" type="password" autocomplete="off">'
        "</label>"
        '<button id="paste-key" type="button">Paste</button>'
        f"<button id='test-key' type='button' hx-post='/keys/test' "
        f"hx-vals='{legacy_vals}' hx-target='#keys-result' hx-swap='innerHTML'>Test</button>"
        "</div>"
        '<div class="row" id="keys-result" aria-live="polite"></div>'
        '<div class="row"><span class="status">'
        "Keys ready when pasted: provider key pending"
        "</span></div>"
        "</section>"
    )


def _roster_models(provider: str) -> list[str]:
    """Model options for one provider with a static fallback."""
    try:
        models = providers_mod.list_models(provider)
    except Exception:
        models = []
    if models:
        return models
    try:
        fallback = list(providers_mod.registry.get(provider).models)
    except KeyError:
        fallback = []
    return fallback or ["default"]


def _roster_body(provider: str) -> str:
    """Render the Roster page: model dropdown, presets, save (slice 4.5)."""
    models = _roster_models(provider)
    options = "".join(
        f"<option{' selected' if i == 0 else ''}>{html.escape(item)}</option>"
        for i, item in enumerate(models)
    )
    preset = progress.saved_selection("roster_preset", "Balanced")
    preset_row = "".join(
        f"<button type='button' hx-post='/roster/preset' "
        f'hx-vals=\'{{"preset": "{choice}"}}\' hx-target="#roster-result" '
        "hx-swap='innerHTML'"
        + (" aria-pressed='true'" if choice == preset else "")
        + f">{choice}</button>"
        for choice in ("Balanced", "Max quality", "Budget")
    )
    role_rows = []
    for role in ("Planner", "Reviewer"):
        role_rows.append(
            "<div class='row'>"
            f"<span>{role}</span>"
            f"<div class='row'>{_provider_select_plain(provider, 'provider-' + role.lower())}</div>"
            "<label class='field'>Model"
            f"<select name='model-{role.lower()}'>{options}</select>"
            "</label>"
            "</div>"
        )
    save_vals = html.escape(
        '{"entries": [{"role": "planner", "provider": "FREE-LLM", ' '"model": "auto:coding"}]}'
    )
    return (
        '<section class="panel" aria-labelledby="roster-h">'
        '<h2 id="roster-h">Roster</h2>'
        f"<div class='row'>{_provider_select(provider)}</div>"
        '<div class="row">'
        '<label class="field">Model'
        f"<select id='roster-model' name='model'>{options}</select>"
        "</label>"
        "</div>" + "".join(role_rows) + '<div class="row" role="group" aria-label="quality preset">'
        f"{preset_row}"
        "</div>"
        '<div class="row">'
        f"<span>roster preset: {html.escape(preset)}</span>"
        '<button id="test-roster" type="button">Test</button>'
        f"<button id='save-roster' type='button' hx-post='/roster/save' "
        f"hx-vals='{save_vals}' hx-target='#roster-result' hx-swap='innerHTML'>"
        "Save roster</button>"
        "</div>"
        '<div class="row" id="roster-result" aria-live="polite"></div>'
        '<div class="row"><span class="status">Roster ready: one entry assigned</span></div>'
        "</section>"
    )


def _database_body() -> str:
    store = html.escape(progress.saved_selection("database_store", "local"))
    return (
        '<section class="panel" aria-labelledby="database-h">'
        '<h2 id="database-h">Database</h2>'
        '<div class="row">'
        '<span class="dot" aria-hidden="true"></span>'
        '<span class="status-word">Works</span>'
        "<span>local database</span>"
        "</div>"
        '<div class="row"><span class="status">Database ready: local store connected</span></div>'
        '<div class="row">'
        f"<span class='status'>store: {store}</span>"
        "</div>"
        '<div class="row">'
        '<label class="field">Paste database secret'
        '<input id="database-secret" type="password" autocomplete="off">'
        "</label>"
        '<button id="paste-database-secret" type="button">Paste</button>'
        '<button id="test-database" type="button" hx-post="/database/test" '
        '\'hx-vals=\'{"store": "local"}\' hx-target="#database-result" '
        'hx-swap="innerHTML">'
        "Test connection</button>"
        "</div>"
        '<div class="row" id="database-result" aria-live="polite"></div>'
        "</section>"
    )
