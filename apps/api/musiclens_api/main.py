"""FastAPI application. Serves the API and, when built, the web interface."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from musiclens_engine.audio import AudioError

from .config import get_settings
from .connect import routes as connect_routes
from .connect.security import ConnectMiddleware
from .database import migrate
from .routes import app as app_routes
from .routes import interactive, jobs, mentor, pedagogy, projects, research, results, studio, workbench
from .security import TOKEN_HEADER, LocalOnlyMiddleware
from .services.library import NotFound
from .services.storage import StorageError, access_token

PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_settings().create_folders()
    migrate()
    access_token()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="MusicLens",
        version="2.0.0",
        lifespan=lifespan,
        docs_url=f"{PREFIX}/docs",
        openapi_url=f"{PREFIX}/openapi.json",
    )
    api = APIRouter(prefix=PREFIX)
    for module in (jobs, projects, results, workbench, mentor, studio, pedagogy, research, interactive, app_routes):
        api.include_router(module.router)

    @api.get("/token", tags=["system"])
    def get_token() -> dict:
        """Readable only by the local interface: other origins are blocked by Host, Origin and CORS."""
        return {"token": access_token()}

    app.include_router(api)
    app.include_router(connect_routes.gateway)
    app.include_router(connect_routes.manage)
    _add_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(get_settings().allowed_origins),
        allow_methods=["*"],
        allow_headers=["content-type", TOKEN_HEADER, "range"],
        expose_headers=["content-disposition", "content-range"],
    )
    app.add_middleware(LocalOnlyMiddleware)
    app.add_middleware(ConnectMiddleware)  # outermost: answers the gateway's own preflights and origins
    _serve_web(app)
    return app


def _add_error_handlers(app: FastAPI) -> None:
    def respond(status: int):
        async def handler(_request: Request, error: Exception) -> JSONResponse:
            return JSONResponse({"detail": str(error)}, status_code=status)

        return handler

    app.add_exception_handler(NotFound, respond(404))
    app.add_exception_handler(StorageError, respond(507))
    app.add_exception_handler(AudioError, respond(422))


def _serve_web(app: FastAPI) -> None:
    """Serve the built interface, falling back to index.html for client-side routes."""
    dist = get_settings().web_dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def web(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(404, "Ruta desconocida.")
        target = (dist / path).resolve()
        if path and target.is_relative_to(dist) and target.is_file():
            return FileResponse(target)
        if not (dist / "index.html").is_file():
            raise HTTPException(404, "La interfaz no está compilada. Ejecuta «make build» o usa «make dev».")
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})


app = create_app()


def run() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="warning", timeout_graceful_shutdown=2)


if __name__ == "__main__":
    run()
