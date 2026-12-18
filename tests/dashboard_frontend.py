"""Helpers for dashboard SPA tests."""

from __future__ import annotations

from pathlib import Path

from settings import ROOT_DIR


def frontend_dist_for_tests(tmp_path: Path) -> Path:
    built = ROOT_DIR / "frontend" / "dist" / "index.html"
    if built.is_file():
        return ROOT_DIR / "frontend" / "dist"
    dist = tmp_path / "spa"
    dist.mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text(
        (
            '<!doctype html><html><body>'
            '<div id="root">My Team</div>'
            "</body></html>"
        ),
        encoding="utf-8",
    )
    return dist