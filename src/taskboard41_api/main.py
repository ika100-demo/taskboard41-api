"""FastAPI entry point for taskboard41-api."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from . import __version__, tasks
from .db import Database, StorageUnavailable
from .logging_config import configure_logging
from .metrics import MetricsMiddleware
from .tasks import TaskStore
from .tracing import configure_tracing, tracing_enabled

configure_logging(level=os.environ.get("LOG_LEVEL", "INFO"))
if tracing_enabled():
    configure_tracing()

_log = structlog.get_logger(__name__)


class HealthResponse(BaseModel):
    status: str


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        app.state.task_store.ensure_schema()
    except StorageUnavailable:
        _log.warning("schema_deferred")
    yield


def create_app() -> FastAPI:
    """Build an application instance owning its own task store."""
    app = FastAPI(title="taskboard41-api", version=__version__, lifespan=_lifespan)
    app.state.task_store = TaskStore(Database(os.environ.get("DATABASE_URL")))
    app.add_middleware(MetricsMiddleware)
    if tracing_enabled():
        FastAPIInstrumentor.instrument_app(app)
    app.include_router(tasks.router)

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Liveness probe — returns 200 as long as the process is responding."""
        return HealthResponse(status="ok")

    @app.exception_handler(StorageUnavailable)
    async def _storage_unavailable(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "Task storage unavailable"})

    @app.get("/ready", response_model=HealthResponse)
    def ready(request: Request) -> JSONResponse:
        """Readiness probe — 200 when the database answers, else 503."""
        try:
            request.app.state.task_store.ping()
        except StorageUnavailable:
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return JSONResponse(status_code=200, content={"status": "ready"})

    @app.get("/ping")
    def ping() -> dict[str, str]:
        """Simple ping endpoint."""
        return {"pong": "taskboard41-api"}

    @app.get("/metrics")
    def metrics() -> Response:
        """Prometheus scrape endpoint."""
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
