"""Uniform HTTP error envelope schemas for the HEH API."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ApiErrorDetail(BaseModel):
    """Single structured validation or domain error detail."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    field: str | None = None
    reason: str = Field(min_length=1, max_length=240)
    code: str | None = None


class ApiErrorBody(BaseModel):
    """Consistent error body carrying traceability request_id."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=320)
    request_id: str = Field(min_length=1, max_length=64)
    details: tuple[ApiErrorDetail, ...] = ()


class ApiErrorResponse(BaseModel):
    """Top-level error envelope returned for 4xx/5xx responses."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: ApiErrorBody


ACCOUNT_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status: {"model": ApiErrorResponse, "description": description}
    for status, description in (
        (401, "Unauthorized"),
        (403, "Forbidden"),
        (404, "Not Found"),
        (409, "Conflict"),
        (410, "Gone"),
        (422, "Unprocessable Content"),
        (503, "Service Unavailable"),
    )
}


def build_error_payload(
    *,
    request_id: str,
    code: str,
    message: str,
    details: tuple[ApiErrorDetail, ...] = (),
) -> dict[str, Any]:
    """Serialize a uniform `ApiErrorResponse` envelope dictionary."""
    envelope = ApiErrorResponse(
        error=ApiErrorBody(
            code=code,
            message=message,
            request_id=request_id,
            details=details,
        )
    )
    return envelope.model_dump(mode="json")
