"""Unified exception handlers returning scrubbed `ApiErrorResponse` envelopes."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from heh_api.core.logging import (
    redact_sensitive_text,
    reset_request_id,
    set_request_id,
)
from heh_api.core.middleware import resolve_safe_request_id, security_headers
from heh_api.domain.verification import MappingVersionConflictError, UnsafeUrlConstructionError
from heh_api.schemas.errors import ApiErrorDetail, build_error_payload

_LOGGER = logging.getLogger(__name__)
_QUERY_FIELDS = frozenset({"text", "raw_query", "normalized_query"})


def _clamp_safe_text(raw: str, *, max_len: int, fallback: str) -> str:
    cleaned = redact_sensitive_text(raw).strip()
    if not cleaned:
        return fallback
    if len(cleaned) <= max_len:
        return cleaned
    return f"{cleaned[: max_len - 3].rstrip()}..."


def _scrub_validation_reason(err_type: str, field_path: str, raw_msg: str) -> str:
    """Return safe validation error messages without leaking raw JSON or user queries."""
    if err_type == "json_invalid":
        return "Geçersiz JSON gövdesi."
    leaf = field_path.rsplit(".", maxsplit=1)[-1]
    if leaf in _QUERY_FIELDS and err_type not in {"value_error", "missing"}:
        return "Arama metni kurallara uymuyor."
    return _clamp_safe_text(raw_msg, max_len=240, fallback="Invalid field")


def _extract_request_id(request: Request) -> str:
    state_request_id = getattr(getattr(request, "state", None), "request_id", None)
    if isinstance(state_request_id, str) and state_request_id:
        return state_request_id
    raw_header = request.headers.get("x-request-id")
    return resolve_safe_request_id(
        raw_header.encode("ascii", errors="ignore") if raw_header else None
    )


def _error_json_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: tuple[ApiErrorDetail, ...] = (),
    extra_headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = _extract_request_id(request)
    return JSONResponse(
        status_code=status_code,
        content=build_error_payload(
            request_id=request_id,
            code=code,
            message=message,
            details=details,
        ),
        headers={
            **security_headers(enable_hsts=request.app.state.enable_hsts),
            **(extra_headers or {}),
            "X-Request-ID": request_id,
        },
    )


def register_exception_handlers(application: FastAPI) -> None:
    """Attach uniform 4xx/500 exception mappers without reflecting raw query strings."""

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        safe_details: list[ApiErrorDetail] = []
        for err in exc.errors():
            loc_parts = [str(part) for part in err.get("loc", ()) if str(part) != "body"]
            field_path = ".".join(loc_parts) if loc_parts else "body"
            err_type = str(err.get("type", "validation_error"))[:64] or "validation_error"
            safe_details.append(
                ApiErrorDetail(
                    field=_clamp_safe_text(field_path, max_len=80, fallback="body"),
                    reason=_scrub_validation_reason(
                        err_type,
                        field_path,
                        str(err.get("msg", "Invalid field")),
                    ),
                    code=err_type,
                )
            )
        return _error_json_response(
            request=request,
            status_code=422,
            code="VALIDATION_ERROR",
            message="İstek alanlarını kontrol et.",
            details=tuple(safe_details),
        )

    @application.exception_handler(UnsafeUrlConstructionError)
    async def handle_unsafe_url_error(
        request: Request,
        exc: UnsafeUrlConstructionError,
    ) -> JSONResponse:
        return _error_json_response(
            request=request,
            status_code=422,
            code="UNSAFE_URL_PARAMETERS",
            message=_clamp_safe_text(
                str(exc),
                max_len=320,
                fallback="Arama kriterleri güvenli bağlantı kurallarına uymuyor.",
            ),
        )

    @application.exception_handler(MappingVersionConflictError)
    async def handle_mapping_version_conflict(
        request: Request,
        exc: MappingVersionConflictError,
    ) -> JSONResponse:
        del exc
        return _error_json_response(
            request=request,
            status_code=409,
            code="MAPPING_VERSION_CONFLICT",
            message="Filtre sözlüğü güncellendi; lütfen aramayı yeniden çözümle.",
        )

    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return _error_json_response(
            request=request,
            status_code=exc.status_code,
            code=f"HTTP_{exc.status_code}",
            extra_headers={
                name: value
                for name, value in (exc.headers or {}).items()
                if name.lower() in {"www-authenticate", "retry-after"}
            },
            message=_clamp_safe_text(
                str(exc.detail or ""),
                max_len=320,
                fallback="İstek işlenemedi.",
            ),
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        request_id = _extract_request_id(request)
        token = set_request_id(request_id)
        try:
            reporter = request.app.state.error_reporter
            if reporter is not None:
                reporter.capture_event(
                    {
                        "exception": {"values": [{"type": type(exc).__name__}]},
                        "tags": {"nlp_mode": request.app.state.nlp_flags.mode},
                        "extra": {"request_id": request_id},
                    }
                )
            _LOGGER.error(
                "unhandled_exception",
                extra={"event": "unhandled_exception", "error_type": type(exc).__name__},
            )
        finally:
            reset_request_id(token)
        return _error_json_response(
            request=request,
            status_code=500,
            code="INTERNAL_ERROR",
            message="Beklenmeyen bir hata oluştu.",
        )
