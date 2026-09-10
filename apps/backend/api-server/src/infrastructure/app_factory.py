from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.infrastructure.config.settings import Settings, get_settings
from src.infrastructure.database.health import verify_database_health
from src.infrastructure.database.session import create_session_factory
from src.infrastructure.logging.configuration import configure_logging
from src.infrastructure.middleware import install_middleware
from src.interfaces.api.internal.v1 import router as internal_api_v1_router
from src.interfaces.api.v1 import router as api_v1_router
from src.modules.common.exceptions import ApiContractViolation, ApiError
from src.modules.common.schemas import ApiErrorBody, ApiErrorEnvelope


def configure_windows_asyncio_policy() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def uvicorn_selector_event_loop_factory() -> asyncio.AbstractEventLoop:
    """Return the loop factory required by psycopg's async driver on Windows."""
    return asyncio.SelectorEventLoop()


def _correlation_id(request: Request) -> UUID:
    value = getattr(request.state, "correlation_id", None)
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return uuid4()


def _error_response(request: Request, error: ApiError) -> JSONResponse:
    envelope = ApiErrorEnvelope(
        error=ApiErrorBody(
            category=error.category,
            retryable=error.retryable,
            correlation_id=_correlation_id(request),
            details=error.details,
        )
    )
    return JSONResponse(
        status_code=error.status_code, content=envelope.model_dump(by_alias=True, mode="json")
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_windows_asyncio_policy()
    active_settings = settings or get_settings()
    development = active_settings.api_server_environment == "development"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        health_check = getattr(app.state, "database_health_check", None)
        if health_check is None:
            health_check = lambda: verify_database_health(active_settings)
        await health_check()
        yield

    app = FastAPI(
        docs_url="/docs" if development else None,
        redoc_url="/redoc" if development else None,
        openapi_url="/openapi.json" if development else None,
        lifespan=lifespan,
    )
    app.dependency_overrides[get_settings] = lambda: active_settings
    app.state.session_factory = create_session_factory(active_settings)
    app.state.api_server_data_dir = (
        Path(active_settings.api_server_data_dir) if active_settings.api_server_data_dir else None
    )
    app.state.workspace_intent_ttl_seconds = active_settings.api_server_workspace_intent_ttl_seconds
    configure_logging()
    install_middleware(app, active_settings)
    app.include_router(api_v1_router)
    app.include_router(internal_api_v1_router)

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        del exc
        return _error_response(request, ApiContractViolation())

    @app.get("/ok", include_in_schema=False)
    async def ok() -> dict[str, object]:
        return {"ok": True, "service": "api-server", "schemaVersion": 1}

    return app
