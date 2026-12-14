"""Loopback dashboard for recent run activity."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from core.dashboard_view import build_dashboard_view
from settings import ROOT_DIR, EnvSettings
from storage import Storage

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def create_app(database_path: Path | None = None) -> FastAPI:
    if database_path is None:
        db_path = ROOT_DIR / EnvSettings().database_path
    else:
        db_path = database_path
    storage = Storage(db_path)
    app = FastAPI()

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        host = request.headers.get("host", "").split(":")[0]
        if host not in ALLOWED_HOSTS:
            return HTMLResponse("Forbidden", status_code=403)
        runs = []
        unavailable = False
        if db_path.is_file():
            try:
                runs = build_dashboard_view(storage)
            except sqlite3.Error:
                unavailable = True
        response = TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={"runs": runs, "unavailable": unavailable},
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


def main() -> None:
    import uvicorn

    uvicorn.run(create_app(), host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()
