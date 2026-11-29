"""FastAPI application entrypoint with Zero-DB boot snapshot and redacted logging."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from heh_api import __version__
from heh_api.api.v1 import api_v1_router
from heh_api.core.config import Settings, get_settings
from heh_api.core.exceptions import register_exception_handlers
from heh_api.core.logging import configure_logging
from heh_api.core.middleware import (
    RateLimitMiddleware,
    RequestContextMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the HEH FastAPI application."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    application = FastAPI(
        title="HEH API",
        version=__version__,
        docs_url="/docs" if resolved_settings.env == "development" else None,
        redoc_url=None,
    )
    application.state.mapping_snapshot = load_mapping_snapshot()

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: resolved_settings

    application.add_middleware(
        RateLimitMiddleware,
        enabled=resolved_settings.is_rate_limit_enabled(),
        max_requests=resolved_settings.rate_limit_requests,
        window_seconds=resolved_settings.rate_limit_window_seconds,
        trusted_proxies=resolved_settings.parsed_trusted_proxies(),
    )
    application.add_middleware(
        RequestSizeLimitMiddleware,
        max_bytes=resolved_settings.max_request_bytes,
    )

    cors_origins = resolved_settings.resolved_cors_origins()
    if cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type", "X-Request-ID"],
            expose_headers=["X-Request-ID"],
        )

    application.add_middleware(
        SecurityHeadersMiddleware,
        enable_hsts=resolved_settings.env in {"staging", "production"},
    )
    application.add_middleware(RequestContextMiddleware)
    register_exception_handlers(application)
    application.include_router(api_v1_router)
    return application


app = create_app()
