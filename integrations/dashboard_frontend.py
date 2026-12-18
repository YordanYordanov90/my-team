"""Serve the production React build from FastAPI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

ALLOWED_HOSTS = {"127.0.0.1", "localhost"}


def host_allowed(request: Request) -> bool:
    host = request.headers.get("host", "").split(":")[0]
    return host in ALLOWED_HOSTS


def register_frontend_routes(app: FastAPI, dist: Path) -> None:
    index_path = dist / "index.html"

    if not index_path.is_file():

        @app.get("/")
        async def frontend_not_built(request: Request) -> HTMLResponse:
            if not host_allowed(request):
                return HTMLResponse("Forbidden", status_code=403)
            return HTMLResponse(
                "Dashboard UI not built. Run: cd frontend && npm run build",
                status_code=503,
            )

        return

    dist_resolved = dist.resolve()

    async def serve_dashboard(
        request: Request,
        full_path: str,
    ) -> Response:
        if not host_allowed(request):
            return HTMLResponse("Forbidden", status_code=403)
        if full_path.startswith("api/") or full_path == "api":
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if full_path:
            asset = (dist / full_path).resolve()
            try:
                asset.relative_to(dist_resolved)
            except ValueError:
                return JSONResponse({"detail": "Not found"}, status_code=404)
            if asset.is_file():
                return FileResponse(asset)
        response = FileResponse(index_path)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    async def spa_root(request: Request) -> Response:
        return await serve_dashboard(request, "")

    @app.get("/{full_path:path}")
    async def spa_paths(request: Request, full_path: str) -> Response:
        return await serve_dashboard(request, full_path)