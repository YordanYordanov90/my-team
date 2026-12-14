"""Loopback dashboard for recent run activity."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from core.dashboard_activity import build_activity_feed, normalize_activity_query
from core.dashboard_agents import (
    build_agent_detail,
    build_agent_list,
    normalize_agent_detail_query,
)
from core.dashboard_tasks import (
    build_task_detail,
    build_task_list,
    normalize_task_list_query,
)
from core.dashboard_usage import build_usage_report, normalize_usage_report_query
from core.dashboard_view import build_dashboard_view, build_overview
from settings import (
    DEFAULT_CONFIG_PATH,
    ROOT_DIR,
    DashboardSettings,
    EnvSettings,
    load_dashboard_settings,
)
from storage import Storage

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def _forbidden() -> HTMLResponse:
    return HTMLResponse("Forbidden", status_code=403)


def _host_allowed(request: Request) -> bool:
    host = request.headers.get("host", "").split(":")[0]
    return host in ALLOWED_HOSTS


def create_app(
    database_path: Path | None = None,
    *,
    dashboard_settings: DashboardSettings | None = None,
    config_path: Path | None = None,
    agents_dir: Path | None = None,
) -> FastAPI:
    if database_path is None:
        db_path = ROOT_DIR / EnvSettings().database_path
    else:
        db_path = database_path
    if dashboard_settings is None:
        dashboard_settings = load_dashboard_settings(
            config_path=config_path or DEFAULT_CONFIG_PATH,
            agents_dir=agents_dir,
        )
    storage = Storage(db_path)
    app = FastAPI()

    def _load_runs() -> tuple[list, bool]:
        runs: list = []
        unavailable = False
        if db_path.is_file():
            try:
                runs = build_dashboard_view(
                    storage,
                    workspace_id=dashboard_settings.workspace_id,
                )
            except sqlite3.Error:
                unavailable = True
        return runs, unavailable

    def _load_overview():
        if not db_path.is_file():
            return build_overview(
                None,
                dashboard_settings,
                storage_available=True,
            )
        try:
            return build_overview(
                storage,
                dashboard_settings,
                storage_available=True,
            )
        except sqlite3.Error:
            return build_overview(
                None,
                dashboard_settings,
                storage_available=False,
            )

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        if not _host_allowed(request):
            return _forbidden()
        runs, unavailable = _load_runs()
        response = TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={"runs": runs, "unavailable": unavailable},
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/overview")
    async def overview(request: Request) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        payload = _load_overview()
        response = JSONResponse(payload.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    def _load_tasks(query_params):
        normalized = normalize_task_list_query(
            dashboard_settings,
            limit=query_params.get("limit", 20),
            offset=query_params.get("offset", 0),
            search=query_params.get("q"),
            lead=query_params.get("lead"),
            contributor=query_params.get("contributor"),
            source=query_params.get("source"),
            status=query_params.get("status"),
            date_from=query_params.get("from"),
            date_to=query_params.get("to"),
        )
        if normalized is None:
            return None
        if not db_path.is_file():
            return build_task_list(
                None,
                dashboard_settings,
                normalized,
                storage_available=True,
            )
        try:
            return build_task_list(
                storage,
                dashboard_settings,
                normalized,
                storage_available=True,
            )
        except sqlite3.Error:
            return build_task_list(
                None,
                dashboard_settings,
                normalized,
                storage_available=False,
            )

    @app.get("/api/tasks")
    async def tasks(request: Request) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        raw = request.query_params
        try:
            limit = int(raw.get("limit", "20"))
            offset = int(raw.get("offset", "0"))
        except ValueError:
            return JSONResponse({"detail": "Invalid pagination"}, status_code=400)
        query_params = {
            "limit": limit,
            "offset": offset,
            "q": raw.get("q"),
            "lead": raw.get("lead"),
            "contributor": raw.get("contributor"),
            "source": raw.get("source"),
            "status": raw.get("status"),
            "from": raw.get("from"),
            "to": raw.get("to"),
        }
        payload = _load_tasks(query_params)
        if payload is None:
            return JSONResponse({"detail": "Invalid query"}, status_code=400)
        response = JSONResponse(payload.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    def _load_task_detail(task_id: str):
        if not db_path.is_file():
            return "missing"
        try:
            detail = build_task_detail(
                storage,
                dashboard_settings,
                task_id,
                storage_available=True,
            )
        except sqlite3.Error:
            return "unavailable"
        return detail

    def _load_activity(query_params: dict):
        try:
            limit = int(query_params.get("limit", "50"))
            offset = int(query_params.get("offset", "0"))
        except ValueError:
            return None
        normalized = normalize_activity_query(
            dashboard_settings,
            limit=limit,
            offset=offset,
            agent=query_params.get("agent"),
            task=query_params.get("task"),
            kind=query_params.get("type"),
        )
        if normalized is None:
            return "invalid"
        if not db_path.is_file():
            return build_activity_feed(
                None,
                dashboard_settings,
                normalized,
                storage_available=True,
            )
        try:
            return build_activity_feed(
                storage,
                dashboard_settings,
                normalized,
                storage_available=True,
            )
        except sqlite3.Error:
            return build_activity_feed(
                None,
                dashboard_settings,
                normalized,
                storage_available=False,
            )

    @app.get("/api/activity")
    async def activity(request: Request) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        raw = request.query_params
        payload = _load_activity(
            {
                "limit": raw.get("limit", "50"),
                "offset": raw.get("offset", "0"),
                "agent": raw.get("agent"),
                "task": raw.get("task"),
                "type": raw.get("type"),
            }
        )
        if payload == "invalid" or payload is None:
            return JSONResponse({"detail": "Invalid query"}, status_code=400)
        response = JSONResponse(payload.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    def _load_agents():
        if not db_path.is_file():
            return build_agent_list(
                None,
                dashboard_settings,
                storage_available=True,
            )
        try:
            return build_agent_list(
                storage,
                dashboard_settings,
                storage_available=True,
            )
        except sqlite3.Error:
            return build_agent_list(
                None,
                dashboard_settings,
                storage_available=False,
            )

    def _load_usage(query_params: dict):
        normalized = normalize_usage_report_query(
            date_from=query_params.get("from"),
            date_to=query_params.get("to"),
        )
        if normalized is None:
            return None
        if not db_path.is_file():
            return build_usage_report(
                None,
                dashboard_settings,
                normalized,
                storage_available=True,
            )
        try:
            return build_usage_report(
                storage,
                dashboard_settings,
                normalized,
                storage_available=True,
            )
        except sqlite3.Error:
            return build_usage_report(
                None,
                dashboard_settings,
                normalized,
                storage_available=False,
            )

    @app.get("/api/usage")
    async def usage_report(request: Request) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        raw = request.query_params
        payload = _load_usage(
            {
                "from": raw.get("from"),
                "to": raw.get("to"),
            }
        )
        if payload is None:
            return JSONResponse({"detail": "Invalid query"}, status_code=400)
        response = JSONResponse(payload.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/agents")
    async def agents_list(request: Request) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        payload = _load_agents()
        response = JSONResponse(payload.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    def _load_agent_detail(agent_id: str, query_params: dict):
        try:
            led_limit = int(query_params.get("led_limit", "20"))
            led_offset = int(query_params.get("led_offset", "0"))
            contribution_limit = int(query_params.get("contribution_limit", "20"))
            contribution_offset = int(query_params.get("contribution_offset", "0"))
        except ValueError:
            return "invalid"
        normalized = normalize_agent_detail_query(
            led_limit=led_limit,
            led_offset=led_offset,
            contribution_limit=contribution_limit,
            contribution_offset=contribution_offset,
        )
        if normalized is None:
            return "invalid"
        if not db_path.is_file():
            detail = build_agent_detail(
                None,
                dashboard_settings,
                agent_id,
                normalized,
                storage_available=True,
            )
        else:
            try:
                detail = build_agent_detail(
                    storage,
                    dashboard_settings,
                    agent_id,
                    normalized,
                    storage_available=True,
                )
            except sqlite3.Error:
                detail = build_agent_detail(
                    None,
                    dashboard_settings,
                    agent_id,
                    normalized,
                    storage_available=False,
                )
        return detail

    @app.get("/api/agents/{agent_id}")
    async def agent_detail(request: Request, agent_id: str) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        if not agent_id.strip():
            return JSONResponse({"detail": "Not found"}, status_code=404)
        raw = request.query_params
        result = _load_agent_detail(
            agent_id.strip(),
            {
                "led_limit": raw.get("led_limit", "20"),
                "led_offset": raw.get("led_offset", "0"),
                "contribution_limit": raw.get("contribution_limit", "20"),
                "contribution_offset": raw.get("contribution_offset", "0"),
            },
        )
        if result == "invalid":
            return JSONResponse({"detail": "Invalid query"}, status_code=400)
        if result is None:
            return JSONResponse({"detail": "Not found"}, status_code=404)
        response = JSONResponse(result.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/tasks/{task_id}")
    async def task_detail(request: Request, task_id: str) -> JSONResponse:
        if not _host_allowed(request):
            return JSONResponse({"detail": "Forbidden"}, status_code=403)
        if not task_id.strip():
            return JSONResponse({"detail": "Not found"}, status_code=404)
        result = _load_task_detail(task_id.strip())
        if result == "missing":
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if result == "unavailable":
            return JSONResponse(
                {"detail": "Storage unavailable"},
                status_code=503,
            )
        if result is None:
            return JSONResponse({"detail": "Not found"}, status_code=404)
        response = JSONResponse(result.model_dump(mode="json"))
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()