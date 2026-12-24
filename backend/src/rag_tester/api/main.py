"""The web app: API and page."""

import os
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from rag_tester.api.routes import make_config, make_router
from rag_tester.store.repo import Repo, StorageGone
from rag_tester.store.reports import load_reports

GIGABYTE = 1_000_000_000
READING = frozenset({"GET", "HEAD", "OPTIONS"})


class Settings(BaseModel):
    """Folders the app works with. The project and data are read-only."""

    project: Path
    project_name: str
    data: Path | None = None
    storage: Path
    page: Path
    reports: Path | None = None
    needed_bytes: int = 9 * GIGABYTE

    @property
    def database(self) -> Path:
        return self.storage / "database" / "tester.db"

    @classmethod
    def from_env(cls) -> "Settings":
        project = Path(os.environ["TESTER_PROJECT"])
        data = os.environ.get("TESTER_DATA")
        reports = os.environ.get("TESTER_REPORTS")
        return cls(
            project=project,
            project_name=os.environ.get("TESTER_PROJECT_NAME") or project.name,
            data=Path(data) if data else None,
            storage=Path(os.environ["TESTER_STORAGE"]),
            page=Path(os.environ["TESTER_PAGE"]),
            reports=Path(reports) if reports else None,
        )


def create_app(settings: Settings) -> FastAPI:
    repo = Repo.open(settings.database)
    if settings.reports is not None:
        load_reports(settings.reports, repo, make_config(settings, "work"))
    app = FastAPI(title="Ragvex", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def refuse_other_websites(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Other pages open in the same browser must not be able to start anything."""
        origin = request.headers.get("origin")
        own = f"http://{request.headers.get('host')}"
        if request.method not in READING and origin is not None and origin != own:
            return JSONResponse({"detail": "Request from another website."}, status_code=403)
        return await call_next(request)

    @app.exception_handler(StorageGone)
    async def explain_missing_storage(_request: Request, error: Exception) -> Response:
        return JSONResponse({"detail": str(error)}, status_code=503)

    # Added last, so it runs first: a foreign host name never counts as our own.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    app.include_router(make_router(settings, repo), prefix="/api")

    assets = settings.page / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets))

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404)
        return FileResponse(settings.page / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def from_env() -> FastAPI:
    """Entry point for uvicorn --factory."""
    return create_app(Settings.from_env())
