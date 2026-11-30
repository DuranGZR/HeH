"""Zero-DB hot-path application service for 1-RTT M0 search parse and edit-only resolve."""

from datetime import datetime

from heh_api.application.query_understanding import QueryUnderstandingPort
from heh_api.core.feature_flags import NLPFeatureFlags
from heh_api.domain.mapping import MappingSnapshot
from heh_api.domain.verification import MappingVersionConflictError, is_evidence_expired
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.schemas.search import (
    CategoryCapabilitySummary,
    ProviderCapabilitiesResponse,
    SearchParseRequest,
    SearchParseResponse,
    SearchResolveRequest,
    SearchResolveResponse,
)

_URL_BUILDER = TrendyolURLBuilder()
_VERIFIED_MAPPING_STATUSES = frozenset({"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"})


def parse_search_query(
    request: SearchParseRequest,
    *,
    snapshot: MappingSnapshot,
    adapter: QueryUnderstandingPort,
    nlp_flags: NLPFeatureFlags,
    request_id: str,
) -> SearchParseResponse:
    """Parse raw Turkish query via deterministic M0 adapter and initial 1-RTT LinkResolution."""
    analysis = adapter.analyze(request.text, input_source=request.input_source)
    logic_result = analysis.rules
    resolution = _URL_BUILDER.build_resolution(logic_result.intent, snapshot)

    return SearchParseResponse(
        request_id=request_id,
        parser_version=adapter.parser_version,
        onnx_model_version=analysis.onnx_model_version,
        nlp_mode=nlp_flags.mode,
        intent=logic_result.intent,
        confidence_state=logic_result.confidence_state,
        warnings=logic_result.warnings,
        resolution=resolution,
    )


def resolve_search_intent(
    request: SearchResolveRequest,
    *,
    snapshot: MappingSnapshot,
    request_id: str,
) -> SearchResolveResponse:
    """Recompute LinkResolution deterministically from edited SearchIntentV2 AST."""
    if request.mapping_version is not None and request.mapping_version != snapshot.version:
        raise MappingVersionConflictError(
            f"İstek mapping sürümü ({request.mapping_version}) güncel sunucu sürümüyle "
            f"({snapshot.version}) eşleşmiyor."
        )
    resolution = _URL_BUILDER.build_resolution(
        request.intent, snapshot, rebuild_query_from_criteria=True
    )
    warnings = [
        f"'{criterion.display_label}' negatif filtresi uygulanamaz."
        for criterion in request.intent.criteria
        if criterion.operator == "not_in"
    ]
    if any(c.field == "unparsed" for c in request.intent.criteria):
        warnings.append("Cümlenin bir bölümü çözümlenemedi; arama metninde korunuyor. Kontrol et.")
    if request.intent.intent_type == "ambiguous":
        warnings.append("Sorgunun kapsamı belirsiz veya çelişkili; yeniden düzenleyip kontrol et.")
    if any(c.field == "price" and c.modality == "should" for c in request.intent.criteria):
        warnings.append("Yaklaşık fiyat tercihi kesin fiyat filtresine dönüştürülmedi.")
    return SearchResolveResponse(
        request_id=request_id,
        intent=request.intent,
        resolution=resolution,
        warnings=tuple(warnings),
    )


def list_provider_capabilities(
    snapshot: MappingSnapshot,
    *,
    now: datetime | None = None,
) -> ProviderCapabilitiesResponse:
    """Return active showcase capabilities from the immutable boot snapshot."""
    summaries = []
    for cat in snapshot.categories:
        cat_expired = is_evidence_expired(cat.expires_at, now=now)
        cat_verified = cat.category_status in _VERIFIED_MAPPING_STATUSES
        cat_active = not cat_expired and cat_verified
        active_brands = [
            b
            for b in cat.brands
            if b.status in _VERIFIED_MAPPING_STATUSES
            and not is_evidence_expired(b.expires_at, now=now)
        ]
        active_colors = [
            c
            for c in cat.colors
            if c.status in _VERIFIED_MAPPING_STATUSES
            and not is_evidence_expired(c.expires_at, now=now)
        ]
        active_sizes = [
            s
            for s in cat.sizes
            if s.status in _VERIFIED_MAPPING_STATUSES
            and not is_evidence_expired(s.expires_at, now=now)
        ]
        summaries.append(
            CategoryCapabilitySummary(
                category_key=cat.category_key,
                display_name=cat.display_name,
                status="UNKNOWN" if cat_expired else cat.category_status,
                supports_brand_or=cat_active and len(active_brands) > 1,
                supports_color=cat_active and len(active_colors) > 0,
                supports_size=cat_active and len(active_sizes) > 0,
                negative_supported=cat.negative_supported,
            )
        )
    return ProviderCapabilitiesResponse(
        provider=snapshot.provider,
        mapping_version=snapshot.version,
        long_tail_policy=snapshot.long_tail_policy,
        showcase_categories=tuple(summaries),
    )
