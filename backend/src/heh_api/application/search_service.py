"""Zero-DB hot-path application service for 1-RTT M0 search parse and edit-only resolve."""

from dataclasses import replace
from datetime import datetime

from heh_api.application.query_understanding import QueryUnderstandingPort
from heh_api.core.feature_flags import NLPFeatureFlags
from heh_api.domain.mapping import MappingSnapshot, mapping_is_current
from heh_api.domain.search_intent import SearchCriterionNode, SearchIntentV2
from heh_api.domain.search_scope import enrich_relations, select_branch
from heh_api.domain.verification import MappingVersionConflictError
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
    if request.intent_schema_version == "2.2.0":
        logic_result = replace(logic_result, intent=enrich_relations(logic_result.intent))
    if logic_result.intent.expression is not None and (
        request.intent_schema_version == "2.0.0"
        or (
            logic_result.intent.schema_version == "2.2.0"
            and request.intent_schema_version == "2.1.0"
        )
    ):
        original = logic_result.intent
        legacy = SearchIntentV2(
            raw_query=original.raw_query,
            normalized_query=original.normalized_query,
            input_source=original.input_source,
            intent_type="ambiguous",
            criteria=(
                SearchCriterionNode(
                    id="unparsed-expression",
                    field="unparsed",
                    operator="eq",
                    value=original.normalized_query,
                    display_label=original.raw_query[:120],
                    confidence=0,
                ),
            ),
        )
        logic_result = replace(
            logic_result,
            intent=legacy,
            confidence_state="abstain",
            has_ambiguity=True,
            warnings=(
                *logic_result.warnings,
                "Bu koşullar için güncel istemci gerekir; aramanı netleştir.",
            ),
        )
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
    if request.choice_id is not None:
        request = request.model_copy(
            update={"intent": select_branch(request.intent, request.choice_id), "choice_id": None}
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
        cat_expired = not mapping_is_current(cat, now=now)
        cat_verified = cat.category_status in _VERIFIED_MAPPING_STATUSES
        cat_active = not cat_expired and cat_verified
        active_brands = [
            b
            for b in cat.brands
            if b.status in _VERIFIED_MAPPING_STATUSES and mapping_is_current(b, now=now)
        ]
        active_colors = [
            c
            for c in cat.colors
            if c.status in _VERIFIED_MAPPING_STATUSES and mapping_is_current(c, now=now)
        ]
        active_sizes = [
            s
            for s in cat.sizes
            if s.status in _VERIFIED_MAPPING_STATUSES and mapping_is_current(s, now=now)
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
