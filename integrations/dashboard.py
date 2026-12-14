"""Loopback dashboard for recent run activity."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from core.dashboard_view import build_dashboard_view
from settings import load_settings
from storage import Storage

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def create_app(database_path: Path | None = None) -> FastAPI:
    if database_path is None:
        settings = load_settings()
        db_path = settings.database_path
    else:
        db_path = database_path
    storage = Storage(db_path)
    app = FastAPI()

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        host = request.headers.get("host", "").split(":")[0]
        if host not in ALLOWED_HOSTS:
            return HTMLResponse("Forbidden", status_code=403)
        if db_path.is_file():
            storage.initialize()
            runs = build_dashboard_view(storage)
        else:
            runs = []
        response = TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={"runs": runs},
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    return app


def main() -> None:
    import uvicorn

    settings = load_settings()
    app = create_app(settings.database_path)
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")


if __name__ == "__main__":
    main()