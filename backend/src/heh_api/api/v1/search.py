"""Zero-DB search parse, edit-only resolve, and capability endpoints."""

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request

from heh_api.application.query_understanding import QueryUnderstandingPort
from heh_api.application.search_service import (
    list_provider_capabilities,
    parse_search_query,
    resolve_search_intent,
)
from heh_api.core.logging import get_request_id
from heh_api.domain.mapping import MappingSnapshot
from heh_api.infrastructure.snapshot_loader import get_mapping_snapshot
from heh_api.schemas.errors import ApiErrorResponse
from heh_api.schemas.search import (
    ProviderCapabilitiesResponse,
    SearchParseRequest,
    SearchParseResponse,
    SearchResolveRequest,
    SearchResolveResponse,
)

router = APIRouter(prefix="/search", tags=["search"])


def get_query_understanding_adapter(request: Request) -> QueryUnderstandingPort:
    return cast(QueryUnderstandingPort, request.app.state.query_understanding_adapter)


@router.post(
    "/parse",
    response_model=SearchParseResponse,
    responses={
        413: {"model": ApiErrorResponse, "description": "Content Too Large"},
        422: {"model": ApiErrorResponse, "description": "Unprocessable Content"},
        429: {"model": ApiErrorResponse},
        500: {"model": ApiErrorResponse},
        503: {"model": ApiErrorResponse},
    },
)
def post_search_parse(
    payload: SearchParseRequest,
    request: Request,
    snapshot: Annotated[MappingSnapshot, Depends(get_mapping_snapshot)],
    adapter: Annotated[QueryUnderstandingPort, Depends(get_query_understanding_adapter)],
) -> SearchParseResponse:
    """Parse natural Turkish query into SearchIntentV2 AST + initial LinkResolution (1-RTT)."""
    return parse_search_query(
        payload,
        snapshot=snapshot,
        adapter=adapter,
        nlp_flags=request.app.state.nlp_flags,
        request_id=get_request_id(),
    )


@router.post(
    "/resolve",
    response_model=SearchResolveResponse,
    responses={
        409: {"model": ApiErrorResponse},
        413: {"model": ApiErrorResponse, "description": "Content Too Large"},
        422: {"model": ApiErrorResponse, "description": "Unprocessable Content"},
        429: {"model": ApiErrorResponse},
        500: {"model": ApiErrorResponse},
        503: {"model": ApiErrorResponse},
    },
)
def post_search_resolve(
    payload: SearchResolveRequest,
    snapshot: Annotated[MappingSnapshot, Depends(get_mapping_snapshot)],
) -> SearchResolveResponse:
    """Recompute LinkResolution deterministically after user chip edit (no NLP rerun)."""
    return resolve_search_intent(
        payload,
        snapshot=snapshot,
        request_id=get_request_id(),
    )


@router.get(
    "/capabilities",
    response_model=ProviderCapabilitiesResponse,
    responses={
        429: {"model": ApiErrorResponse},
        500: {"model": ApiErrorResponse},
        503: {"model": ApiErrorResponse},
    },
)
def get_search_capabilities(
    snapshot: Annotated[MappingSnapshot, Depends(get_mapping_snapshot)],
) -> ProviderCapabilitiesResponse:
    """Return active showcase category support and mapping version from boot snapshot."""
    return list_provider_capabilities(snapshot)
