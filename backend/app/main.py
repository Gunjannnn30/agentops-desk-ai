from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_router, root_router
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.models import entities  # noqa: F401
from app.observability.logging import configure_logging, trace_id_var
from app.services.eval_service import sync_eval_cases_to_db

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger("agentops.api")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    # Safe idempotent table creation fallback for zero-friction SQLite local dev
    # (Production runs Alembic migrations explicitly in start command)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        sync_eval_cases_to_db(db)
    logger.info("agentops_startup_complete", extra={"extra_data": {"env": settings.app_env, "provider": settings.ai_provider}})
    yield
    logger.info("agentops_shutdown")


app = FastAPI(
    title="AgentOps Desk AI API",
    description=(
        "Stateful LangGraph customer support resolution platform with deterministic policy "
        "rules, version-bound human approval, idempotent sandbox actions, and evaluation lab."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-Id", "Authorization"],
)


@app.middleware("http")
async def security_and_trace_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    trace_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:16]
    token = trace_id_var.set(trace_id)

    # Enforce request body size limit
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > settings.max_request_bytes:
        trace_id_var.reset(token)
        return JSONResponse(status_code=413, content={"detail": "Request payload too large."})

    try:
        response = await call_next(request)
    finally:
        trace_id_var.reset(token)

    response.headers["X-Trace-Id"] = trace_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "detail": exc.detail, "trace_id": trace_id_var.get("-")},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation failed",
            "detail": exc.errors(),
            "trace_id": trace_id_var.get("-"),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled_server_error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": "An unexpected error occurred.",
            "trace_id": trace_id_var.get("-"),
        },
    )


app.include_router(root_router)
app.include_router(api_router)
