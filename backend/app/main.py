"""FastAPI application factory."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.v1 import auth, tasks, uploads, users, ws
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.services import storage


configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("app.startup", env=settings.app_env)
    try:
        storage.ensure_buckets()
    except Exception as exc:  # don't crash on infra blip — log and continue
        logger.warning("storage.bootstrap_failed", error=str(exc))
    yield
    logger.info("app.shutdown")


app = FastAPI(
    title="MPaaS — Media Processing as a Service",
    description=(
        "Real-time distributed task orchestrator for media processing. "
        "Upload → enqueue → process (Celery + RabbitMQ) → notify (WebSocket)."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

# ---- Middleware ----
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- Prometheus instrumentation (HTTP latency, status codes) ----
Instrumentator(
    should_group_status_codes=True,
    should_ignore_untemplated=True,
).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


# ---- Routers ----
prefix = settings.api_v1_prefix
app.include_router(auth.router, prefix=prefix)
app.include_router(uploads.router, prefix=prefix)
app.include_router(tasks.router, prefix=prefix)
app.include_router(users.router, prefix=prefix)
app.include_router(ws.router, prefix=prefix)


# ---- System endpoints ----
@app.get("/health", tags=["system"], include_in_schema=False)
async def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "version": app.version})


@app.get("/", tags=["system"], include_in_schema=False)
async def root() -> JSONResponse:
    return JSONResponse(
        {
            "name": app.title,
            "version": app.version,
            "docs": "/docs",
            "health": "/health",
            "metrics": "/metrics",
        }
    )
