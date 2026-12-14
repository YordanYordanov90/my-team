"""Loopback dashboard for recent run activity."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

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

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()