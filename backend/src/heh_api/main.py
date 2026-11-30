"""FastAPI application entrypoint with Zero-DB boot snapshot and redacted logging."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from heh_api import __version__
from heh_api.api.v1 import api_v1_router
from heh_api.core.config import Settings, get_settings
from heh_api.core.exceptions import register_exception_handlers
from heh_api.core.feature_flags import NLPFeatureFlags
from heh_api.core.logging import configure_logging
from heh_api.core.middleware import (
    RateLimitMiddleware,
    RequestContextMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)
from heh_api.core.nlp_metrics import NLPMetrics
from heh_api.infrastructure.nlp.adapters.shadow import ShadowQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.services.shadow_process import ShadowProcess


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the HEH FastAPI application."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)
    metrics = NLPMetrics()

    worker = (
        ShadowProcess(resolved_settings.nlp_model_bundle)
        if resolved_settings.nlp_mode == "shadow" and resolved_settings.nlp_model_bundle is not None
        else None
    )
    flags = NLPFeatureFlags(
        shadow_enabled=worker is not None,
        stop_shadow=worker.close if worker is not None else lambda: None,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if worker is not None and not worker.start():
            flags.disable()
            metrics.record("startup_unavailable")
            metrics.flush(force=True)
        try:
            yield
        finally:
            flags.disable()
            metrics.flush(force=True)

    application = FastAPI(
        title="HEH API",
        version=__version__,
        docs_url="/docs" if resolved_settings.env == "development" else None,
        redoc_url=None,
        lifespan=lifespan,
    )
    application.state.mapping_snapshot = load_mapping_snapshot()
    application.state.nlp_flags = flags
    application.state.nlp_metrics = metrics
    application.state.query_understanding_adapter = (
        ShadowQueryUnderstandingAdapter(worker, flags, metrics)
        if worker is not None
        else RuleBasedQueryUnderstandingAdapter()
    )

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
