"""Safe TrendyolRouteStrategy implementations and URLBuilder security guardrails."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Protocol
from urllib.parse import parse_qs, quote, urlencode, urlparse

from heh_api.domain.mapping import (
    FacetMappingEntry,
    MappingSnapshot,
    ShowcaseCategoryMapping,
    mapping_is_current,
)
from heh_api.domain.search_guidance import build_search_guidance
from heh_api.domain.search_intent import (
    CriterionField,
    LinkFilterItem,
    LinkResolution,
    PriceValue,
    QuantityValue,
    SearchCriterionNode,
    SearchGuidance,
    SearchIntentV2,
    normalize_display_query,
    normalize_turkish_text,
    strip_conversational_fillers,
)
from heh_api.domain.search_scope import clarification_options, conjunction_ids
from heh_api.domain.verification import (
    ALLOWED_FACET_SEGMENT_PATTERN,
    ALLOWED_TRENDYOL_QUERY_PARAMS,
    RouteStrategyKind,
    validate_provider_url,
)
from heh_api.domain.verification import (
    UnsafeUrlConstructionError as UnsafeUrlConstructionError,
)

_SPONSORED_NOTICE = (
    "Doğrulanan ölçütler web kanıtına dayanır; mobil uygulama doğrulaması beklenir ve "
    "Trendyol'daki Sponsorlu alanlar fiyat aralığı dışında kalabilir."
)
_VERIFIED_MAPPING_STATUSES = frozenset({"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"})

_TR_SLUG_MAP = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "İ": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "c",
        "Ğ": "g",
        "I": "i",
        "Ö": "o",
        "Ş": "s",
        "Ü": "u",
        "_": "-",
    }
)


def _to_ascii_slug(raw_key: str) -> str:
    return raw_key.translate(_TR_SLUG_MAP).lower()


class TrendyolRouteStrategy(Protocol):
    """Strategy interface converting verified resolved criteria into a safe Trendyol URL."""

    strategy_kind: RouteStrategyKind

    def build_url(
        self,
        *,
        intent: SearchIntentV2,
        category: ShowcaseCategoryMapping | None,
        brand_entries: list[FacetMappingEntry],
        color_entries: list[FacetMappingEntry],
        size_entries: list[FacetMappingEntry],
        price_value: PriceValue | None,
        include_source_query: bool,
        query_text_override: str | None = None,
        verified_url: str | None = None,
    ) -> str:
        """Build an allowlisted Trendyol HTTPS URL."""
        ...


def format_price_param(price: PriceValue) -> str:
    """Format monetary PriceValue into Trendyol's canonical `prc` integer range token."""
    if (
        not price.min_inclusive
        or not price.max_inclusive
        or any(
            amount is not None and amount != amount.to_integral_value()
            for amount in (price.min_amount, price.max_amount)
        )
    ):
        raise UnsafeUrlConstructionError(
            "Kesin veya ondalıklı fiyat sınırının prc karşılığı doğrulanmadı."
        )
    low_str = str(price.min_amount.quantize(Decimal("1"))) if price.min_amount is not None else "0"
    high_str = str(price.max_amount.quantize(Decimal("1"))) if price.max_amount is not None else "*"
    return f"{low_str}-{high_str}"


def build_safe_query_string(params: list[tuple[str, str]]) -> str:
    """Encode strictly allowlisted query pairs via RFC-safe percent encoding."""
    for key, value in params:
        if key not in ALLOWED_TRENDYOL_QUERY_PARAMS:
            raise UnsafeUrlConstructionError(f"Disallowed query parameter key: '{key}'")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise UnsafeUrlConstructionError("Query parameter contains control characters")
    return urlencode(params, safe="")


class VerifiedFacetPathStrategy:
    """Build only exact observed SEO combinations from verified category/facet IDs."""

    strategy_kind: RouteStrategyKind = "verified_facet_path"

    def build_url(
        self,
        *,
        intent: SearchIntentV2,
        category: ShowcaseCategoryMapping | None,
        brand_entries: list[FacetMappingEntry],
        color_entries: list[FacetMappingEntry],
        size_entries: list[FacetMappingEntry],
        price_value: PriceValue | None,
        include_source_query: bool,
        query_text_override: str | None = None,
        verified_url: str | None = None,
    ) -> str:
        """Assemble a proven single-brand or single-color `-x-` path URL."""
        if category is None or size_entries or include_source_query or price_value is not None:
            raise UnsafeUrlConstructionError("VerifiedFacetPathStrategy preconditions not met")

        cat_slug = _to_ascii_slug(category.category_key)
        if len(brand_entries) > 1 or len(color_entries) > 1 or not (brand_entries or color_entries):
            raise UnsafeUrlConstructionError("Unsupported SEO filter combination")
        codes: list[str] = []
        names: list[str] = []
        for entries, code in ((brand_entries, "b"), (color_entries, "r")):
            for entry in entries:
                if not entry.url_value.isdigit():
                    raise UnsafeUrlConstructionError("Facet IDs must be numeric for -x- route")
                codes.append(f"{code}{entry.url_value}")
                names.append(_to_ascii_slug(entry.canonical_key))
        if category.wg_id is not None:
            codes.append(f"g{category.wg_id}")
        codes.append(f"c{category.wc_id}")
        segment = "-".join(codes)
        prefix = "-".join((*names, cat_slug))

        if not ALLOWED_FACET_SEGMENT_PATTERN.match(segment):
            raise UnsafeUrlConstructionError(f"Unsafe -x- facet segment: '{segment}'")

        safe_slug = quote(f"{prefix}-x-{segment}", safe="-")
        candidate_url = f"https://www.trendyol.com/{safe_slug}"
        if candidate_url != verified_url:
            raise UnsafeUrlConstructionError("Exact SEO combination has no matching observed proof")
        return validate_provider_url(
            candidate_url, self.strategy_kind, enforce_allowlisted_params=True
        )


class CanonicalSearchQueryStrategy:
    """Build canonical `/sr?...` queries supporting OR brands, combined filters, and long-tail q."""

    strategy_kind: RouteStrategyKind = "canonical_search_query"

    def build_url(
        self,
        *,
        intent: SearchIntentV2,
        category: ShowcaseCategoryMapping | None,
        brand_entries: list[FacetMappingEntry],
        color_entries: list[FacetMappingEntry],
        size_entries: list[FacetMappingEntry],
        price_value: PriceValue | None,
        include_source_query: bool,
        query_text_override: str | None = None,
        verified_url: str | None = None,
    ) -> str:
        """Assemble allowlisted `/sr?...` query string preserving source Turkish query text."""
        query_params: list[tuple[str, str]] = []
        if category is not None:
            query_params.append(("wc", category.wc_id))
            if category.wg_id is not None:
                query_params.append(("wg", category.wg_id))

        if include_source_query:
            source_candidate = (
                query_text_override if query_text_override is not None else intent.raw_query
            )
            clean_source = normalize_display_query(source_candidate)
            if clean_source:
                query_params.append(("q", clean_source))
            elif not query_params:
                raise UnsafeUrlConstructionError("Source query text cannot be empty for q fallback")

        if brand_entries:
            unique_brand_vals = list(dict.fromkeys(item.url_value for item in brand_entries))
            query_params.append(("wb", ",".join(unique_brand_vals)))
        if color_entries:
            query_params.append(("wcl", color_entries[0].url_value))
        if size_entries:
            query_params.append(("vr", size_entries[0].url_value))
        if price_value is not None:
            query_params.append(("prc", format_price_param(price_value)))

        encoded = build_safe_query_string(query_params)
        candidate_url = f"https://www.trendyol.com/sr?{encoded}"
        return validate_provider_url(
            candidate_url, self.strategy_kind, enforce_allowlisted_params=True
        )


_NEGATION_MARKER_GROUP = (
    r"(?:olmas[ıi]n|olmayan|hari[çc](?:tir|t[ıi]r)?|d[ıi][şs][ıi]nda(?:ki(?:ler)?)?|"
    r"d[ıi][şs]lans[ıi]n|istemiyorum|istemem|istenmiyor|de[ğg]il(?:dir)?)"
)
_NEGATION_SUFFIX_RE = rf"(?:\s+(?:de|da))?(?:\s+{_NEGATION_MARKER_GROUP})?"


def _strip_unsupported_negations(intent: SearchIntentV2) -> str:
    """Strip excluded NOT phrases (including ASR/uppercase variants) from fallback `q=` text."""
    original_norm = normalize_turkish_text(intent.normalized_query or intent.raw_query)
    stripped = original_norm
    terms: list[str] = []
    for crit in intent.criteria:
        if crit.operator != "not_in":
            continue
        if crit.source_span:
            terms.append(normalize_turkish_text(crit.source_span))
        raw_values = crit.value if isinstance(crit.value, tuple) else (str(crit.value),)
        for raw_val in raw_values:
            terms.append(normalize_turkish_text(str(raw_val).replace("_", " ")))
        label_root = re.sub(
            rf"\s+{_NEGATION_MARKER_GROUP}.*$",
            "",
            normalize_turkish_text(crit.display_label),
        )
        if label_root:
            terms.append(label_root)

    seen_terms: list[str] = sorted(
        {term.strip() for term in terms if term.strip()}, key=len, reverse=True
    )
    if seen_terms:
        joined_alt = "|".join(re.escape(term) for term in seen_terms)
        # Strip multi-term coordinated exclusions first (e.g. "nike ve puma olmasın")
        # before removing individual negated terms so positive OR elsewhere stays intact.
        stripped = re.sub(
            rf"(?<!\w)(?:{joined_alt})(?:\s*(?:,|ve|veya|ile)\s*(?:{joined_alt}))+"
            rf"(?:\s+(?:de|da))?\s+{_NEGATION_MARKER_GROUP}(?!\w)",
            " ",
            stripped,
        )
        for term in seen_terms:
            stripped = re.sub(
                rf"(?<!\w)(?:ne\s+)?{re.escape(term)}{_NEGATION_SUFFIX_RE}(?!\w)",
                " ",
                stripped,
            )

    # Remove dangling exclusion markers left behind after stripping excluded terms.
    stripped = re.sub(
        r"(?<!\w)(?:ve\s+)?(?:olmas[ıi]n|olmayan|hari[çc](?:tir|t[ıi]r)?|d[ıi][şs][ıi]nda|istemiyorum|istemem|istenmiyor)(?!\w)",
        " ",
        stripped,
    )
    if stripped != original_norm:
        stripped = re.sub(r"^\s*(?:ve|veya|ile|,)+\s*", " ", stripped)
        stripped = re.sub(r"\s*(?:ve|veya|ile|,)+\s*$", " ", stripped)
    return normalize_display_query(stripped)


def _build_clean_source_query(intent: SearchIntentV2) -> str:
    """Price predicates stay in intent/resolution; they are not product keyword terms."""
    base = _strip_unsupported_negations(intent)
    for crit in intent.criteria:
        if (
            crit.field == "price"
            or (isinstance(crit.value, QuantityValue) and crit.operator != "eq")
        ) and crit.source_span:
            for part in crit.source_span.split(" | "):
                norm_span = normalize_turkish_text(part)
                if norm_span:
                    base = re.sub(
                        rf"(?<!\w){re.escape(norm_span)}(?!\w)",
                        " ",
                        normalize_turkish_text(base),
                    )
                    base = normalize_display_query(base)
    base = re.sub(r"\s*[,;]+\s*", " ", base)
    base = re.sub(r"^(?:\s*(?:ama|fakat|ancak|ve|ile)\b)+", " ", base)
    cleaned = strip_conversational_fillers(base)
    return cleaned or normalize_display_query(base)


def _build_criteria_query(intent: SearchIntentV2, items: list[LinkFilterItem]) -> str:
    """Compile positive text projections identically before and after criterion edits."""
    by_id = {node.id: node for node in intent.criteria}
    fragments: list[str] = []
    for item in items:
        node = by_id[item.criterion_id]
        if node.operator != "eq":
            continue
        if isinstance(node.value, QuantityValue):
            fragment = node.source_span or f"{format(node.value.amount, 'f')} {node.value.unit}"
        elif not isinstance(node.value, str):
            continue
        elif node.field == "unparsed" or node.field == "model":
            fragment = node.value
        elif node.field == "attribute" and node.id.startswith("unit-"):
            fragment = node.display_label
            if node.span_end is not None:
                role = re.match(r"\s*(ram|ssd)\b", intent.normalized_query[node.span_end :])
                if role:
                    fragment += f" {role.group(1)}"
        elif node.field == "attribute":
            fragment = node.source_span or node.value.replace("_", " ")
        else:
            fragment = node.display_label
        fragment = strip_conversational_fillers(fragment)
        if fragment and fragment not in fragments:
            fragments.append(fragment)
    return " ".join(fragments)


class TrendyolURLBuilder:
    """Construct verified, expiry-aware Trendyol search URLs from immutable snapshot + AST."""

    def __init__(
        self,
        *,
        facet_strategy: TrendyolRouteStrategy | None = None,
        canonical_strategy: TrendyolRouteStrategy | None = None,
    ) -> None:
        self._facet_strategy = facet_strategy or VerifiedFacetPathStrategy()
        self._canonical_strategy = canonical_strategy or CanonicalSearchQueryStrategy()

    @staticmethod
    def _resolve_single_facet(
        *,
        criterion: SearchCriterionNode,
        field: CriterionField,
        pool: tuple[FacetMappingEntry, ...],
        now: datetime | None,
        applied: list[LinkFilterItem],
        query_only: list[LinkFilterItem],
        collector: list[FacetMappingEntry],
        verified_reason: str,
    ) -> bool:
        key = normalize_turkish_text(str(criterion.value))
        match = next((item for item in pool if item.canonical_key == key), None)
        if match is None:
            return False

        if not mapping_is_current(match, now=now):
            query_only.append(
                LinkFilterItem(
                    criterion_id=criterion.id,
                    field=field,
                    label=criterion.display_label,
                    operator=criterion.operator,
                    status="UNKNOWN",
                    reason="Filtre doğrulaması kapalı veya tarih aralığı dışında; metinle arandı.",
                )
            )
            return True

        if match.status not in _VERIFIED_MAPPING_STATUSES:
            query_only.append(
                LinkFilterItem(
                    criterion_id=criterion.id,
                    field=field,
                    label=criterion.display_label,
                    operator=criterion.operator,
                    status="UNKNOWN" if match.status == "UNKNOWN" else "QUERY_ONLY",
                    reason="Doğrulanmış parametre yok; q arama metniyle aktarılır.",
                )
            )
            return True

        collector.append(match)
        applied.append(
            LinkFilterItem(
                criterion_id=criterion.id,
                field=field,
                label=criterion.display_label,
                operator=criterion.operator,
                status=match.status,
                url_param=match.url_param,
                url_value=match.url_value,
                reason=verified_reason,
                evidence_ref=match.evidence_ref,
            )
        )
        return True

    def build_resolution(
        self,
        intent: SearchIntentV2,
        snapshot: MappingSnapshot,
        *,
        now: datetime | None = None,
        rebuild_query_from_criteria: bool = False,
    ) -> LinkResolution:
        """Resolve an AST into an honest LinkResolution honoring proof and expiry gates."""
        compatible_ids = {r.target_id for r in intent.relations if r.kind == "compatible_with"}
        if (
            intent.expression is not None
            and intent.intent_type == "product_search"
            and conjunction_ids(intent.expression) is not None
        ):
            lowered = intent.model_dump()
            lowered.update(expression=None, schema_version="2.0.0", relations=())
            intent = SearchIntentV2.model_validate(lowered)
        if intent.expression is not None:
            # No verified provider compiler for recursive scope; never flatten it into filters/q.
            return LinkResolution(
                url="https://www.trendyol.com/sr?q=arama",
                route_strategy="canonical_search_query",
                mapping_version=snapshot.version,
                unsupported=tuple(
                    LinkFilterItem(
                        criterion_id=c.id,
                        field=c.field,
                        label=c.display_label,
                        operator=c.operator,
                        status="UNSUPPORTED",
                        reason="İç içe koşullar bu sağlayıcıya anlamı korunarak aktarılamıyor.",
                    )
                    for c in intent.criteria
                ),
                warning_level="critical",
                verification_notice=_SPONSORED_NOTICE,
                guidance=SearchGuidance(
                    state="clarify",
                    code="ambiguous_conditions",
                    summary="Koşullar korundu; bu arama henüz mağaza linkinde uygulanamıyor.",
                    question="Şimdilik hangi seçeneği arayalım?"
                    if clarification_options(intent)
                    else "Aramanı tek bir seçenek grubuyla yeniden ifade eder misin?",
                    criterion_ids=tuple(c.id for c in intent.criteria),
                    options=clarification_options(intent),
                ),
                search_text="arama",
            )
        active_categories = [
            c for c in intent.criteria if c.field == "category" and c.operator != "not_in"
        ]
        requested_category_key = (
            str(active_categories[0].value)
            if active_categories and isinstance(active_categories[0].value, str)
            else intent.category_key
        )
        raw_category = (
            snapshot.find_category_by_key(requested_category_key) if active_categories else None
        )
        category_expired = raw_category is not None and not mapping_is_current(
            raw_category, now=now
        )
        category_verified = (
            raw_category is not None and raw_category.category_status in _VERIFIED_MAPPING_STATUSES
        )
        category = raw_category if (not category_expired and category_verified) else None
        ambiguous = intent.intent_type in {"ambiguous", "unsupported"} or len(active_categories) > 1
        if len(active_categories) > 1 and intent.intent_type == "product_search":
            intent = intent.model_copy(update={"intent_type": "ambiguous"})
        if ambiguous:
            category = None
        blocked_ids: set[str] = set()
        for field in ("brand", "color", "size", "gender", "price"):
            positives = [c for c in intent.criteria if c.field == field and c.operator != "not_in"]
            if len(positives) > 1:
                # Separate predicates mean AND; provider OR must be a single `in` predicate.
                blocked_ids.update(c.id for c in positives)
        for group in intent.logic_groups:
            if group.operator == "any_of" and len(group.criterion_ids) > 1:
                blocked_ids.update(group.criterion_ids)

        applied: list[LinkFilterItem] = []
        query_only: list[LinkFilterItem] = []
        unsupported: list[LinkFilterItem] = []

        brand_entries: list[FacetMappingEntry] = []
        color_entries: list[FacetMappingEntry] = []
        size_entries: list[FacetMappingEntry] = []
        price_value: PriceValue | None = None
        verified_timestamps: list[datetime] = []

        for criterion in intent.criteria:
            if criterion.operator == "not_in":
                unsupported.append(
                    LinkFilterItem(
                        criterion_id=criterion.id,
                        field=criterion.field,
                        label=criterion.display_label,
                        operator=criterion.operator,
                        status="UNSUPPORTED",
                        reason="Bu sağlayıcı için doğrulanmış negatif dışlama filtresi yok.",
                    )
                )
                continue

            if criterion.id in blocked_ids:
                unsupported.append(
                    LinkFilterItem(
                        criterion_id=criterion.id,
                        field=criterion.field,
                        label=criterion.display_label,
                        operator=criterion.operator,
                        status="UNSUPPORTED",
                        reason="Bu mantık grubu Trendyol filtresine anlamı korunarak çevrilemiyor.",
                    )
                )
                continue
            if ambiguous:
                if criterion.field == "price" or isinstance(criterion.value, QuantityValue):
                    unsupported.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field=criterion.field,
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNSUPPORTED",
                            reason="Belirsiz sorguda sayısal koşul uygulanmadı.",
                        )
                    )
                    continue
                query_only.append(
                    LinkFilterItem(
                        criterion_id=criterion.id,
                        field=criterion.field,
                        label=criterion.display_label,
                        operator=criterion.operator,
                        status="QUERY_ONLY",
                        reason="Belirsiz sorgu; kesin filtre yerine metinle arandı.",
                    )
                )
                continue

            if isinstance(criterion.value, QuantityValue):
                exact = criterion.operator == "eq"
                (query_only if exact else unsupported).append(
                    LinkFilterItem(
                        criterion_id=criterion.id,
                        field=criterion.field,
                        label=criterion.display_label,
                        operator=criterion.operator,
                        status="QUERY_ONLY" if exact else "UNSUPPORTED",
                        reason=(
                            "Ölçü arama metnine eklendi; kesin özellik filtresi değildir."
                            if exact
                            else "Sayısal koşul anlaşıldı; karşılaştırma filtresi doğrulanmadı."
                        ),
                    )
                )
                continue

            if criterion.field == "category":
                if category is not None:
                    if category.verified_at is not None:
                        verified_timestamps.append(category.verified_at)
                    applied.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="category",
                            label=category.display_name,
                            operator="eq",
                            status=category.category_status,
                            url_param="wc",
                            url_value=category.wc_id,
                            reason="Vitrin kategori kimliği web gözlemi ile doğrulandı.",
                            evidence_ref=category.evidence_ref,
                        )
                    )
                else:
                    query_only.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="category",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNKNOWN" if category_expired else "QUERY_ONLY",
                            reason=(
                                "Kategori doğrulama süresi doldu; metinle aranır."
                                if category_expired
                                else "Uzun kuyruk kategori; sabit kategori ID uydurulmadı."
                            ),
                        )
                    )
                continue

            if criterion.field == "price" and isinstance(criterion.value, PriceValue):
                proof = snapshot.price_range
                if not criterion.required or criterion.modality != "must":
                    unsupported.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="price",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNSUPPORTED",
                            reason="Yaklaşık fiyat tercihi kesin fiyat filtresine dönüştürülmedi.",
                        )
                    )
                    continue
                try:
                    price_param = format_price_param(criterion.value)
                except UnsafeUrlConstructionError:
                    unsupported.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="price",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNSUPPORTED",
                            reason=(
                                "Hariç veya ondalıklı sınır aynen uygulanamıyor; "
                                "fiyat filtresi eklenmedi."
                            ),
                        )
                    )
                    continue
                if (
                    proof is None
                    or proof.status not in _VERIFIED_MAPPING_STATUSES
                    or not mapping_is_current(proof, now=now)
                ):
                    unsupported.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="price",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNSUPPORTED",
                            reason=(
                                "Fiyat parametresinin güncel doğrulama kanıtı yok; uygulanmadı."
                            ),
                        )
                    )
                    continue
                if price_value is not None:
                    unsupported.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="price",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNSUPPORTED",
                            reason="Ek fiyat koşulu uygulanamadı; tek sınır destekleniyor.",
                        )
                    )
                    continue
                price_value = criterion.value
                applied.append(
                    LinkFilterItem(
                        criterion_id=criterion.id,
                        field="price",
                        label=criterion.display_label,
                        operator=criterion.operator,
                        status=proof.status,
                        url_param="prc",
                        url_value=price_param,
                        reason="Fiyat aralığı Trendyol prc parametresine bağlandı.",
                        evidence_ref=proof.evidence_ref,
                    )
                )
                continue

            if criterion.field == "brand":
                if category_expired:
                    query_only.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="brand",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNKNOWN",
                            reason="Kategori doğrulama süresi dolduğu için marka metne aktarıldı.",
                        )
                    )
                    continue
                if category is not None:
                    raw_requested = (
                        list(criterion.value)
                        if isinstance(criterion.value, tuple)
                        else [str(criterion.value)]
                    )
                    requested: list[str] = []
                    for item in raw_requested:
                        norm_item = normalize_turkish_text(item)
                        if norm_item and norm_item not in requested:
                            requested.append(norm_item)
                    matched_brands = [
                        entry
                        for req in requested
                        for entry in category.brands
                        if entry.canonical_key == req
                    ]
                    has_expired_brand = any(
                        not mapping_is_current(entry, now=now) for entry in matched_brands
                    )
                    all_verified_brand = (
                        len(matched_brands) == len(requested)
                        and bool(matched_brands)
                        and not has_expired_brand
                        and all(
                            entry.status in _VERIFIED_MAPPING_STATUSES for entry in matched_brands
                        )
                    )
                    if all_verified_brand:
                        brand_entries.extend(matched_brands)
                        for bm in matched_brands:
                            if bm.verified_at is not None:
                                verified_timestamps.append(bm.verified_at)
                        combined_status = (
                            "WEB_VERIFIED_PENDING_MOBILE"
                            if any(
                                bm.status == "WEB_VERIFIED_PENDING_MOBILE" for bm in matched_brands
                            )
                            else matched_brands[0].status
                        )
                        unique_url_vals = list(
                            dict.fromkeys(item.url_value for item in matched_brands)
                        )
                        applied.append(
                            LinkFilterItem(
                                criterion_id=criterion.id,
                                field="brand",
                                label=criterion.display_label,
                                operator=criterion.operator,
                                status=combined_status,
                                url_param="wb",
                                url_value=",".join(unique_url_vals),
                                reason="Marka kimliği web gözlemiyle eşlendi.",
                                evidence_ref=matched_brands[0].evidence_ref,
                            )
                        )
                        continue
                    if has_expired_brand:
                        query_only.append(
                            LinkFilterItem(
                                criterion_id=criterion.id,
                                field="brand",
                                label=criterion.display_label,
                                operator=criterion.operator,
                                status="UNKNOWN",
                                reason="Marka doğrulama süresi doldu; metinle aranır.",
                            )
                        )
                        continue

            if criterion.field == "color":
                if category_expired:
                    query_only.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="color",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNKNOWN",
                            reason="Kategori doğrulama süresi dolduğu için renk metne aktarıldı.",
                        )
                    )
                    continue
                if (
                    category is not None
                    and not color_entries
                    and criterion.operator != "in"
                    and self._resolve_single_facet(
                        criterion=criterion,
                        field="color",
                        pool=category.colors,
                        now=now,
                        applied=applied,
                        query_only=query_only,
                        collector=color_entries,
                        verified_reason="Renk kodu wcl parametresiyle doğrulandı.",
                    )
                ):
                    if color_entries and color_entries[-1].verified_at is not None:
                        verified_timestamps.append(color_entries[-1].verified_at)
                    continue

            if criterion.field == "size":
                if category_expired:
                    query_only.append(
                        LinkFilterItem(
                            criterion_id=criterion.id,
                            field="size",
                            label=criterion.display_label,
                            operator=criterion.operator,
                            status="UNKNOWN",
                            reason="Kategori doğrulama süresi dolduğu için beden metne aktarıldı.",
                        )
                    )
                    continue
                if (
                    category is not None
                    and not size_entries
                    and criterion.operator != "in"
                    and self._resolve_single_facet(
                        criterion=criterion,
                        field="size",
                        pool=category.sizes,
                        now=now,
                        applied=applied,
                        query_only=query_only,
                        collector=size_entries,
                        verified_reason="Beden parametresi vr kodu ile doğrulandı.",
                    )
                ):
                    if size_entries and size_entries[-1].verified_at is not None:
                        verified_timestamps.append(size_entries[-1].verified_at)
                    continue

            query_only.append(
                LinkFilterItem(
                    criterion_id=criterion.id,
                    field=criterion.field,
                    label=criterion.display_label,
                    operator=criterion.operator,
                    status="QUERY_ONLY",
                    reason=(
                        "Uyumluluk hedefi metinle aranır; "
                        "uyumluluk garantisi veya doğrulanmış filtre değildir."
                    )
                    if criterion.id in compatible_ids
                    else "Doğrulanmış parametre yok; q arama metniyle aktarılır.",
                )
            )

        # A text query cannot be relied on to execute an unverified disjunction.
        retained_text: list[LinkFilterItem] = []
        for text_item in query_only:
            if text_item.operator == "in" and not ambiguous:
                unsupported.append(
                    text_item.model_copy(
                        update={
                            "status": "UNSUPPORTED",
                            "reason": "VEYA filtresi doğrulanmadı; metne aktarılmadı.",
                        }
                    )
                )
            else:
                retained_text.append(text_item)
        query_only = retained_text

        include_source_query = bool(category is None or query_only or not applied)
        query_text_override: str | None = None
        if include_source_query:
            if not ambiguous and (
                rebuild_query_from_criteria or any(c.source_span for c in intent.criteria)
            ):
                query_text_override = _build_criteria_query(intent, query_only)
            elif (
                any(c.operator == "not_in" for c in intent.criteria)
                or any(
                    c.field == "price" or isinstance(c.value, QuantityValue)
                    for c in intent.criteria
                )
                or strip_conversational_fillers(intent.normalized_query)
                != normalize_turkish_text(intent.normalized_query)
            ):
                # Strip excluded NOT phrases, already-applied prc= price spans, and spoken filler
                # from fallback `q=` so Trendyol returns real products instead of 0-match sentences.
                query_text_override = _build_clean_source_query(intent)

            if query_text_override is not None and not query_text_override and category is None:
                query_text_override = "arama"

        verified_route = next(
            (
                route
                for route in snapshot.verified_facet_routes
                if category is not None
                and route.category_key == category.category_key
                and route.brand_keys == tuple(entry.canonical_key for entry in brand_entries)
                and route.color_keys == tuple(entry.canonical_key for entry in color_entries)
                and route.status in _VERIFIED_MAPPING_STATUSES
                and mapping_is_current(route, now=now)
            ),
            None,
        )
        can_use_facet_path = (
            category is not None
            and not include_source_query
            and price_value is None
            and not size_entries
            and verified_route is not None
        )

        strategy = self._facet_strategy if can_use_facet_path else self._canonical_strategy
        resolved_url = strategy.build_url(
            intent=intent,
            category=category,
            brand_entries=brand_entries,
            color_entries=color_entries,
            size_entries=size_entries,
            price_value=price_value,
            include_source_query=include_source_query,
            query_text_override=query_text_override,
            verified_url=verified_route.url if can_use_facet_path and verified_route else None,
        )

        warning_level = "none"
        if unsupported or query_only:
            warning_level = "partial"
        if not applied and unsupported:
            warning_level = "critical"

        query_values = parse_qs(urlparse(resolved_url).query).get("q", [])
        return LinkResolution(
            provider="trendyol",
            url=resolved_url,
            route_strategy=strategy.strategy_kind,
            mapping_version=snapshot.version,
            applied_filters=tuple(applied),
            query_only=tuple(query_only),
            unsupported=tuple(unsupported),
            warning_level=warning_level,
            verification_notice=_SPONSORED_NOTICE,
            verified_at=max(verified_timestamps) if verified_timestamps else None,
            guidance=build_search_guidance(intent, applied, query_only, unsupported),
            search_text=query_values[0] if query_values else None,
        )
