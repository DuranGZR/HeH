"""D19 Deterministic Boolean (AND/OR), NOT negation scope, and contradiction resolver."""

import re
from dataclasses import dataclass
from itertools import pairwise

from heh_api.domain.search_intent import (
    MAX_CRITERIA_COUNT,
    MAX_LOGIC_GROUPS,
    MAX_QUERY_LENGTH,
    ConfidenceState,
    ConstraintGroup,
    CriterionField,
    CriterionReplacement,
    InputSourceKind,
    QuantityValue,
    SearchCriterionNode,
    SearchIntentV2,
    strip_conversational_fillers,
)
from heh_api.domain.taxonomy import ONTOLOGY_CATALOG_V1
from heh_api.infrastructure.nlp.rules.entities import (
    AliasDictionaryV1,
    CategoryAliasConfig,
    EntityExtractionResult,
    EntityMention,
)
from heh_api.infrastructure.nlp.rules.expressions import (
    accessory_intent,
    excluded_memory_intent,
    fallback_brand_intent,
    paired_brand_color_intent,
)
from heh_api.infrastructure.nlp.rules.normalize import NormalizationResult, ProtectedSpan
from heh_api.infrastructure.nlp.rules.numbers import PriceExtractionResult
from heh_api.infrastructure.nlp.rules.quantities import (
    build_quantity_criterion,
    has_contradictory_quantity_bounds,
)
from heh_api.infrastructure.nlp.rules.repairs import repair_adjacent_price, repair_adjacent_slot

_UNRESOLVED_RELATION = re.compile(
    r"\b(?:olursa|ise|pardon|yerine|yok|daha\s+do[ğg]rusu|demek\s+istedim)\b"
)

_APPLICABLE_SLOTS_BY_CATEGORY: dict[str, tuple[str, ...]] = {
    node.canonical_key: node.applicable_slots
    for node in (
        *ONTOLOGY_CATALOG_V1.showcase_categories,
        *ONTOLOGY_CATALOG_V1.long_tail_categories,
    )
}

_OR_CONNECTOR_PATTERN = re.compile(r"^\s*(?:veya|ya\s+da|yada|/)\s*$")
_LIST_OR_NEG_BRIDGE_PATTERN = re.compile(r"^\s*(?:ve|veya|ya\s+da|yada|hem|,|/)\s*$")
_COMMA_BRIDGE_PATTERN = re.compile(r"^\s*,\s*$")
_HARD_CLAUSE_BREAK_PATTERN = re.compile(r"\b(?:ama|fakat|ancak)\b|[;!?]")
_OPTIONAL_SLOT_NOUN_PREFIX = (
    r"(?:\s+(?:marka(?:s[ıi])?|renk|rengi|beden(?:i)?|model(?:i)?|"
    r"[öo]zelli[ğg]i(?:ni)?|[öo]zellik(?:leri)?|[ıi][şs][ıi](?:k|[ğg][ıi])))?"
)
_POST_NEGATION_PATTERN = re.compile(
    rf"^{_OPTIONAL_SLOT_NOUN_PREFIX}\s*(?:i[çc]in\s+)?(?:(?:da|de)\s+)?(?:kesinlikle\s+)?"
    r"(?:olmas[ıi]n|olmayan|i[çc]ermeyen|hari[çc](?:tir|t[ıi]r)?|d[ıi][şs][ıi]nda(?:ki(?:ler)?)?|"
    r"d[ıi][şs]lans[ıi]n|istemiyorum|istemem|istenmiyor)\b"
)
_PRE_CLAUSE_BREAK_PATTERN = re.compile(r"\b(?:ama|fakat|ancak)\b|[;,.!?]")
_MODIFIER_NEGATION_DEĞIL_PATTERN = re.compile(
    rf"^{_OPTIONAL_SLOT_NOUN_PREFIX}\s*(?:(?:da|de)\s+)?de[ğg]il(?:dir)?\b"
)
_RETRACTION_TAIL = re.compile(r"^\s*(?:demiyorum|demedim|kastetmedim)\b")
_OR_BETWEEN_WITH_MODEL_RE = re.compile(
    r"^(?:\s+[a-z0-9çğıöşü-]{1,20}){0,2}\s+(?:veya|ya\s+da|yada|/)\s*$"
)
_NE_PREFIX = re.compile(r"\bne\s+$")
_NE_BRIDGE = re.compile(r"\s*,?\s*ne\s+")
_UNRESOLVED_SCOPE = re.compile(
    r"\b(?:ne|veya|ya\s+da|yada|hem|istem\w*|olma\w*|değil|hariç|dış\w*|almayan|"
    r"demiyorum|demedim|kastetmedim)\b|/"
)

_ONTOLOGY_UNIT_KEY_MAP: dict[str, str] = {
    "gb": "GB",
    "tb": "TB",
    "mb": "MB",
    "inç": "inc",
    "saat": "saat",
    "mah": "mAh",
    "l": "litre",
    "ml": "ml",
    "kg": "kg",
    "g": "gr",
    "hz": "Hz",
    "w": "W",
    "pa": "Pa",
    "db": "dB",
    "mp": "MP",
    "cm": "cm",
    "mm": "mm",
}

_OOD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?:\bhava\s+nas[ıi]l|(?<!ak[ıi]ll[ıi]\s)\bsaat\s+ka[çc]|merhaba|selam|naber|nas[ıi]ls[ıi]n|"
        r"dolar\s+ka[çc]|euro\s+ka[çc]|alt[ıi]n\s+fiyat[ıi]?|yemek\s+tarifi|ma[çc]\s+ka[çc]|"
        r"beni\s+mutlu\s+edecek)"
    ),
)


@dataclass(frozen=True)
class LogicAssemblyResult:
    """Complete canonical SearchIntentV2 AST alongside conflict warnings and abstain state."""

    intent: SearchIntentV2
    confidence_state: ConfidenceState
    warnings: tuple[str, ...]
    has_conflict: bool
    is_ood: bool
    has_ambiguity: bool = False


def _neither_scope_spans(
    text: str,
    mentions: list[EntityMention],
    protected_spans: tuple[ProtectedSpan, ...] = (),
) -> tuple[tuple[int, int], ...]:
    """Consume only complete, adjacent `ne X ne Y` lists of recognized mentions."""
    scopes: list[tuple[int, int]] = []
    chain: list[tuple[int, int]] = []
    marker_start = 0
    for mention in sorted(mentions, key=lambda m: (m.start, -m.end)):
        if chain and mention.start < chain[-1][1]:
            continue
        marker = _NE_PREFIX.search(text[: mention.start])
        if marker is None or (
            chain and _NE_BRIDGE.fullmatch(text[chain[-1][1] : mention.start]) is None
        ):
            if len(chain) >= 2:
                scopes.append((marker_start, chain[-1][1]))
            chain = []
        if marker is not None:
            if not chain:
                marker_start = marker.start()
            end = max(
                [mention.end]
                + [
                    p.end
                    for p in protected_spans
                    if p.start <= mention.start < p.end
                    or (
                        mention.kind == "brand"
                        and mention.end < p.start
                        and text[mention.end : p.start].isspace()
                    )
                ]
            )
            chain.append((mention.start, end))
    if len(chain) >= 2:
        scopes.append((marker_start, chain[-1][1]))
    return tuple(scopes)


def _compute_negated_indices(
    text: str,
    mentions: list[EntityMention],
    protected_spans: tuple[ProtectedSpan, ...],
) -> set[int]:
    """Resolve Turkish negation scope transitively (supports 3+ lists & model suffixes)."""
    neither_scopes = _neither_scope_spans(text, mentions, protected_spans)
    negated = {
        idx
        for idx, mention in enumerate(mentions)
        if any(start <= mention.start and mention.end <= end for start, end in neither_scopes)
    }
    # Pass 1: direct post-positive / contrastive negation (also past touching protected model span)
    for idx, mention in enumerate(mentions):
        if _is_negated_directly(text, mention, protected_spans):
            negated.add(idx)

    negated_np_indices: set[int] = {
        idx for idx, mention in enumerate(mentions) if mention.kind == "category" and idx in negated
    }
    # Attributes inside an excluded category share its exclusion, even with overlapping spans.
    for idx, mention in enumerate(mentions):
        if any(
            mentions[cat_idx].start <= mention.start and mention.end <= mentions[cat_idx].end
            for cat_idx in negated_np_indices
        ):
            negated.add(idx)

    # Pass 2: right-to-left transitive propagation across list bridges and negated NP modifiers
    for idx in range(len(mentions) - 1, -1, -1):
        mention = mentions[idx]
        if idx in negated:
            for next_idx in range(idx + 1, len(mentions)):
                later = mentions[next_idx]
                between = text[mention.end : later.start]
                if not between.strip() and next_idx in negated_np_indices:
                    negated_np_indices.add(idx)
                    break
                if between.strip():
                    break
            continue
        for next_idx in range(idx + 1, len(mentions)):
            later = mentions[next_idx]
            between = text[mention.end : later.start]
            if _HARD_CLAUSE_BREAK_PATTERN.search(between):
                break
            if between.strip() == "hem" and not re.search(r"\bhem\s*$", text[: mention.start]):
                break
            directly_excluded_np = not between.strip() and next_idx in negated_np_indices
            if not _LIST_OR_NEG_BRIDGE_PATTERN.match(between) and not directly_excluded_np:
                break
            if next_idx in negated:
                negated.add(idx)
                if directly_excluded_np:
                    negated_np_indices.add(idx)
                break

    return negated


def _is_negated_directly(
    text: str,
    mention: EntityMention,
    protected_spans: tuple[ProtectedSpan, ...] = (),
) -> bool:
    candidate_ends = [mention.end]
    for sp in protected_spans:
        if sp.start <= mention.end <= sp.end and sp.end not in candidate_ends:
            candidate_ends.append(sp.end)
    for end_pos in candidate_ends:
        trailing = text[end_pos:]
        if _POST_NEGATION_PATTERN.match(trailing) or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(
            trailing
        ):
            return True
    return False


def _has_retracted_negation(text: str, mention: EntityMention) -> bool:
    trailing = text[mention.end :]
    marker = _POST_NEGATION_PATTERN.match(trailing) or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(
        trailing
    )
    return bool(marker and _RETRACTION_TAIL.match(trailing[marker.end() :]))


def _has_or_connector_between(text: str, first: EntityMention, second: EntityMention) -> bool:
    between = text[first.end : second.start]
    if _HARD_CLAUSE_BREAK_PATTERN.search(between):
        return False
    if _OR_CONNECTOR_PATTERN.match(between):
        return True
    return bool(
        first.kind == second.kind
        and first.kind == "brand"
        and not re.search(
            r"\b(?:olmas[ıi]n|olmayan|i[çc]ermeyen|hari[çc]|d[ıi][şs][ıi]nda|de[ğg]il|istemiyorum)\b|[,.]",
            between,
        )
        and _OR_BETWEEN_WITH_MODEL_RE.match(between)
    )


def _chain_terminates_with_or(
    text: str,
    items: list[EntityMention],
    start_idx: int,
) -> bool:
    """Allow comma-separated list members ('Nike, Puma veya Adidas') into a single OR group."""
    cursor = start_idx
    while cursor + 1 < len(items):
        between = text[items[cursor].end : items[cursor + 1].start]
        if _has_or_connector_between(text, items[cursor], items[cursor + 1]):
            return True
        if _COMMA_BRIDGE_PATTERN.match(between):
            cursor += 1
            continue
        return False
    return False


def _field_from_kind(kind: str) -> CriterionField:
    if kind == "model":
        return "model"
    if kind == "category":
        return "category"
    if kind == "brand":
        return "brand"
    if kind == "color":
        return "color"
    if kind == "size":
        return "size"
    if kind == "gender":
        return "gender"
    return "attribute"


def assemble_search_intent_ast(
    *,
    norm: NormalizationResult,
    numbers: PriceExtractionResult,
    entities: EntityExtractionResult,
    input_source: str,
    category_catalog: tuple[CategoryAliasConfig, ...] = (),
    dictionary: AliasDictionaryV1 | None = None,
) -> LogicAssemblyResult:
    """Build deterministic SearchIntentV2 AST enforcing OR/NOT semantics and conflict detection."""
    repaired = repair_adjacent_price(norm, numbers)
    if repaired is not None:
        numbers = repaired.numbers
    slot = repair_adjacent_slot(norm, numbers, entities, dictionary) if repaired is None else None
    if slot is not None:
        norm, numbers, entities = slot.norm, slot.numbers, slot.entities
    source: InputSourceKind = "voice" if input_source == "voice" else "text"
    recursive = None
    if not (numbers.is_ambiguous or numbers.conflict_message or numbers.price):
        recursive = (
            excluded_memory_intent(norm, numbers, entities, source)
            if numbers.measurements
            else paired_brand_color_intent(norm, entities, source)
            or fallback_brand_intent(norm, entities, source)
            or accessory_intent(norm, source)
        )
    if recursive is not None:
        return LogicAssemblyResult(
            intent=recursive,
            confidence_state="abstain"
            if recursive.intent_type == "ambiguous"
            else "review_required",
            warnings=("İlişkili koşullar anlaşıldı; mağaza linkinde uygulanamıyor.",),
            has_conflict=False,
            is_ood=False,
            has_ambiguity=recursive.intent_type == "ambiguous",
        )
    text = norm.canonical_for_matching
    warnings: list[str] = []
    if repaired is not None:
        warnings.append("Bütçe düzeltildi; önceki tutar etkin aramadan çıkarıldı.")
    if slot is not None:
        warnings.append("Ölçüt düzeltildi; önceki değer etkin aramadan çıkarıldı.")
    criteria: list[SearchCriterionNode] = []
    logic_groups: list[ConstraintGroup] = []
    has_conflict = False
    has_ambiguity = numbers.is_ambiguous
    if numbers.warning:
        warnings.append(numbers.warning)

    if numbers.conflict_message:
        has_conflict = True
        warnings.append(numbers.conflict_message)

    # Split non-category mentions into positive vs negated strictly using transitive scope
    positive_by_kind: dict[str, list[EntityMention]] = {
        "model": [],
        "brand": [],
        "color": [],
        "size": [],
        "gender": [],
        "attribute": [],
    }
    negative_by_kind: dict[str, list[EntityMention]] = {
        "model": [],
        "brand": [],
        "color": [],
        "size": [],
        "gender": [],
        "attribute": [],
    }

    model_mentions = [
        EntityMention(
            kind="model",
            canonical_key=span.text,
            display_label=span.text,
            start=span.start,
            end=span.end,
            raw_span=span.text,
        )
        for span in norm.protected_spans
    ]
    neither_scopes = _neither_scope_spans(
        text, list(entities.mentions) + model_mentions, norm.protected_spans
    )
    retracted_models = {m for m in model_mentions if _has_retracted_negation(text, m)}
    model_mentions = [m for m in model_mentions if m not in retracted_models]
    model_negated = _compute_negated_indices(text, model_mentions, ())
    model_negated.update(
        i
        for i, mention in enumerate(model_mentions)
        if any(start <= mention.start and mention.end <= end for start, end in neither_scopes)
    )
    scoped_models = [model_mentions[i] for i in model_negated] + list(retracted_models)
    retracted_mentions = {m for m in entities.mentions if _has_retracted_negation(text, m)}
    suppressed_mentions = retracted_mentions | {
        m
        for m in entities.mentions
        if m.kind in {"brand", "category"}
        and any(
            (span.start <= m.start and m.end <= span.end)
            or (
                m.kind == "brand"
                and m.end < span.start
                and text[m.end : span.start].isspace()
                and any(start <= m.start and span.end <= end for start, end in neither_scopes)
            )
            for span in scoped_models
        )
    }
    if retracted_mentions or retracted_models:
        has_ambiguity = True
        warnings.append("Dışlama geri alınıyor; ilgili koşulu netleştirmeden filtre uygulanmadı.")
    all_mentions = [m for m in entities.mentions if m not in suppressed_mentions]
    non_cat_mentions = [m for m in all_mentions if m.kind != "category"]
    if any(
        _has_or_connector_between(text, left, right)
        and (left.kind != right.kind or left.kind in {"attribute", "category"})
        for left, right in pairwise(all_mentions)
    ):
        has_ambiguity = True
        warnings.append("Bu VEYA grubunun kapsamı desteklenmiyor; kesin filtre uygulanmadı.")
    all_negated = _compute_negated_indices(text, all_mentions, norm.protected_spans)
    negated_mentions = {all_mentions[i] for i in all_negated}
    positive_categories = {
        m.canonical_key for m in all_mentions if m.kind == "category" and m not in negated_mentions
    }
    negative_categories = {
        m.canonical_key for m in all_mentions if m.kind == "category" and m in negated_mentions
    }
    if len(positive_categories) > 1:
        has_ambiguity = True
        warnings.append("Birden fazla ürün kategorisi bulundu; tek bir ürün türü seç.")
    if positive_categories & negative_categories:
        has_conflict = True
        warnings.append("Aynı ürün kategorisi hem istendi hem dışlandı; koşulu netleştir.")
    negated_idx_set = {
        i for i, mention in enumerate(non_cat_mentions) if mention in negated_mentions
    }
    for idx, mention in enumerate(non_cat_mentions):
        if idx in negated_idx_set:
            negative_by_kind[mention.kind].append(mention)
        else:
            positive_by_kind[mention.kind].append(mention)
    for index, mention in enumerate(model_mentions):
        (negative_by_kind if index in model_negated else positive_by_kind)["model"].append(mention)

    # Contradiction detection: same (kind, canonical_key) both positive and negated
    conflicted_pairs: set[tuple[str, str]] = set()
    for kind in ("brand", "color", "size", "gender", "attribute", "model"):
        pos_keys = {m.canonical_key: m.display_label for m in positive_by_kind[kind]}
        neg_keys = {m.canonical_key for m in negative_by_kind[kind]}
        for shared_key in sorted(set(pos_keys).intersection(neg_keys)):
            conflicted_pairs.add((kind, shared_key))
            has_conflict = True
            label = pos_keys[shared_key]
            warnings.append(
                f"Çelişkili ölçüt: '{label}' hem istendi hem dışlandı; güvenlik için uygulanmadı."
            )

    # Category node (skip if negated directly e.g. 'erkek mont olmasın')
    cat_mentions = [m for m in all_mentions if m.kind == "category"]
    cat_mention = next(
        (
            m
            for m in cat_mentions
            if m not in negated_mentions
            and entities.category is not None
            and m.canonical_key == entities.category.canonical_key
        ),
        next(
            (m for m in cat_mentions if m not in negated_mentions), next(iter(cat_mentions), None)
        ),
    )
    cat_is_negated = cat_mention is not None and cat_mention in negated_mentions
    active_category = next(
        (
            c
            for c in (*category_catalog, *((entities.category,) if entities.category else ()))
            if cat_mention is not None and c.canonical_key == cat_mention.canonical_key
        ),
        None,
    )
    if cat_is_negated:
        active_category = None
    if active_category is not None:
        allowed_slots = _APPLICABLE_SLOTS_BY_CATEGORY.get(active_category.canonical_key)
        if allowed_slots is not None and "gender" not in allowed_slots:
            positive_by_kind["gender"] = []
            negative_by_kind["gender"] = []
    if cat_mention is not None and cat_is_negated and entities.category is not None:
        if any(positive_by_kind.values()):
            has_ambiguity = True
            warnings.append(
                "Kategori dışlandıktan sonraki ölçüt kapsamı belirsiz; kesin filtre uygulanmadı."
            )
        criteria.append(
            SearchCriterionNode(
                id="cat-not-1",
                field="category",
                operator="not_in",
                value=(entities.category.canonical_key,),
                display_label=f"{entities.category.display_name} olmasın",
                source_span=cat_mention.raw_span,
                span_start=cat_mention.start,
                span_end=cat_mention.end,
            )
        )
        logic_groups.append(ConstraintGroup(operator="not", criterion_ids=("cat-not-1",)))
        warnings.append(f"'{entities.category.display_name} olmasın' negatif filtresi uygulanamaz.")
    elif cat_mention is not None and active_category is not None:
        criteria.append(
            SearchCriterionNode(
                id="cat-1",
                field="category",
                operator="eq",
                value=active_category.canonical_key,
                display_label=active_category.display_name,
                source_span=cat_mention.raw_span,
                span_start=cat_mention.start,
                span_end=cat_mention.end,
            )
        )

    for extra in (m for m in cat_mentions if m != cat_mention):
        extra_negative = extra in negated_mentions
        extra_id = f"cat-extra-{len(criteria)}"
        criteria.append(
            SearchCriterionNode(
                id=extra_id,
                field="category",
                operator="not_in" if extra_negative else "eq",
                value=(extra.canonical_key,) if extra_negative else extra.canonical_key,
                display_label=f"{extra.display_label} olmasın"
                if extra_negative
                else extra.display_label,
                source_span=extra.raw_span,
                span_start=extra.start,
                span_end=extra.end,
            )
        )
        if extra_negative:
            logic_groups.append(ConstraintGroup(operator="not", criterion_ids=(extra_id,)))
            warnings.append(f"'{extra.display_label} olmasın' negatif filtresi uygulanamaz.")

    # Price node from Decimal parser (skip if contradictory min > max)
    if numbers.price is not None and numbers.operator is not None and numbers.display_label:
        criteria.append(
            SearchCriterionNode(
                id="price-1",
                field="price",
                operator=numbers.operator,
                value=numbers.price,
                display_label=numbers.display_label,
                required=numbers.modality != "approximate",
                modality="should" if numbers.modality == "approximate" else "must",
                unit="TRY",
                source_span=numbers.source_span,
            )
        )

    # Group OR positive brands/colors (`veya` / `ya da` / comma-OR); keep single AND nodes
    all_of_ids: list[str] = []
    if cat_mention is not None and active_category is not None:
        all_of_ids.append("cat-1")
    if numbers.price is not None:
        all_of_ids.append("price-1")

    for kind in ("brand", "color", "gender", "model"):
        clean_positives = [
            m for m in positive_by_kind[kind] if (kind, m.canonical_key) not in conflicted_pairs
        ]
        # Keep the rightmost span when identical entity keys repeat ('Sony, Sony veya JBL')
        deduped_pos: list[EntityMention] = []
        last_index_by_key: dict[str, int] = {}
        for item in clean_positives:
            if item.canonical_key in last_index_by_key:
                prev_pos = last_index_by_key[item.canonical_key]
                deduped_pos.pop(prev_pos)
                last_index_by_key = {m.canonical_key: idx_m for idx_m, m in enumerate(deduped_pos)}
            last_index_by_key[item.canonical_key] = len(deduped_pos)
            deduped_pos.append(item)

        if kind == "gender" and len(deduped_pos) > 1:
            gender_has_or = all(
                _has_or_connector_between(text, deduped_pos[i], deduped_pos[i + 1])
                or _chain_terminates_with_or(text, deduped_pos, i)
                for i in range(len(deduped_pos) - 1)
            )
            if not gender_has_or:
                has_conflict = True
                warnings.append(
                    "Birden fazla farklı cinsiyet seçildi; çelişki nedeniyle uygulanmadı."
                )
                continue

        if (
            kind == "color"
            and len(deduped_pos) > 1
            and re.search(r"\b(?:tek\s+renk|ayn[ıi]\s+renk)\b", text)
            and not all(
                _has_or_connector_between(text, deduped_pos[i], deduped_pos[i + 1])
                or _chain_terminates_with_or(text, deduped_pos, i)
                for i in range(len(deduped_pos) - 1)
            )
        ):
            has_conflict = True
            warnings.append(
                "Tek ürün/renk için birden fazla renk istendi; çelişki nedeniyle uygulanmadı."
            )
            continue

        idx = 0
        group_counter = 1
        while idx < len(deduped_pos):
            cluster = [deduped_pos[idx]]
            while idx + 1 < len(deduped_pos) and (
                _has_or_connector_between(text, deduped_pos[idx], deduped_pos[idx + 1])
                or _chain_terminates_with_or(text, deduped_pos, idx)
            ):
                idx += 1
                cluster.append(deduped_pos[idx])

            if len(cluster) > 1:
                crit_id = f"{kind}-or-{group_counter}"
                group_counter += 1
                criteria.append(
                    SearchCriterionNode(
                        id=crit_id,
                        field=_field_from_kind(kind),
                        operator="in",
                        value=tuple(c.canonical_key for c in cluster),
                        display_label=" veya ".join(c.display_label for c in cluster),
                        modality="must",
                        source_span=text[cluster[0].start : cluster[-1].end],
                        span_start=cluster[0].start,
                        span_end=cluster[-1].end,
                    )
                )
                logic_groups.append(ConstraintGroup(operator="any_of", criterion_ids=(crit_id,)))
                all_of_ids.append(crit_id)
            else:
                single = cluster[0]
                crit_id = f"{kind}-{group_counter}"
                group_counter += 1
                criteria.append(
                    SearchCriterionNode(
                        id=crit_id,
                        field=_field_from_kind(kind),
                        operator="eq",
                        value=single.canonical_key,
                        display_label=single.display_label,
                        source_span=single.raw_span,
                        span_start=single.start,
                        span_end=single.end,
                    )
                )
                all_of_ids.append(crit_id)
            idx += 1

    # Conflicting distinct positive sizes ('M beden ve XL beden') detection
    distinct_pos_sizes: list[EntityMention] = []
    seen_size_keys: set[str] = set()
    for sz in positive_by_kind["size"]:
        if (
            sz.canonical_key not in seen_size_keys
            and ("size", sz.canonical_key) not in conflicted_pairs
        ):
            seen_size_keys.add(sz.canonical_key)
            distinct_pos_sizes.append(sz)

    size_has_or = len(distinct_pos_sizes) > 1 and all(
        _has_or_connector_between(text, distinct_pos_sizes[i], distinct_pos_sizes[i + 1])
        or _chain_terminates_with_or(text, distinct_pos_sizes, i)
        for i in range(len(distinct_pos_sizes) - 1)
    )
    if len(distinct_pos_sizes) > 1 and not size_has_or:
        has_conflict = True
        warnings.append("Birden fazla farklı beden seçildi; hangisini istediğini kontrol et.")
    elif len(distinct_pos_sizes) > 1 and size_has_or:
        criteria.append(
            SearchCriterionNode(
                id="size-or-1",
                field="size",
                operator="in",
                value=tuple(s.canonical_key for s in distinct_pos_sizes),
                display_label=" veya ".join(s.display_label for s in distinct_pos_sizes),
                modality="must",
                source_span=text[distinct_pos_sizes[0].start : distinct_pos_sizes[-1].end],
                span_start=distinct_pos_sizes[0].start,
                span_end=distinct_pos_sizes[-1].end,
            )
        )
        logic_groups.append(ConstraintGroup(operator="any_of", criterion_ids=("size-or-1",)))
        all_of_ids.append("size-or-1")
    elif distinct_pos_sizes:
        sz0 = distinct_pos_sizes[0]
        criteria.append(
            SearchCriterionNode(
                id="size-1",
                field="size",
                operator="eq",
                value=sz0.canonical_key,
                display_label=sz0.display_label,
                source_span=sz0.raw_span,
                span_start=sz0.start,
                span_end=sz0.end,
            )
        )
        all_of_ids.append("size-1")

    # Negated entities (STRICTLY operator='not_in' + ConstraintGroup('not'))
    neg_counter = 1
    for kind in ("brand", "color", "size", "gender", "attribute", "model"):
        seen_neg: set[str] = set()
        for neg_item in negative_by_kind[kind]:
            if (
                kind,
                neg_item.canonical_key,
            ) in conflicted_pairs or neg_item.canonical_key in seen_neg:
                continue
            seen_neg.add(neg_item.canonical_key)
            crit_id = f"{kind}-not-{neg_counter}"
            neg_counter += 1
            source_start = neg_item.start
            for start, end in neither_scopes:
                if start <= neg_item.start and neg_item.end <= end:
                    markers = list(re.finditer(r"\bne\s+", text[start : neg_item.start]))
                    if markers:
                        source_start = start + markers[-1].start()
            criteria.append(
                SearchCriterionNode(
                    id=crit_id,
                    field=_field_from_kind(kind),
                    operator="not_in",
                    value=(neg_item.canonical_key,),
                    display_label=f"{neg_item.display_label} olmasın",
                    source_span=text[source_start : neg_item.end],
                    span_start=source_start,
                    span_end=neg_item.end,
                )
            )
            logic_groups.append(ConstraintGroup(operator="not", criterion_ids=(crit_id,)))
            warnings.append(f"'{neg_item.display_label} olmasın' negatif filtresi uygulanamaz.")

    # Measurements & attributes (deduplicated & preserved transparently as query_only / metadata)
    seen_attrs: set[str] = set()
    attr_counter = 1
    for attr in positive_by_kind["attribute"]:
        if (
            "attribute",
            attr.canonical_key,
        ) in conflicted_pairs or attr.canonical_key in seen_attrs:
            continue
        seen_attrs.add(attr.canonical_key)
        crit_id = f"attr-{attr_counter}"
        attr_counter += 1
        criteria.append(
            SearchCriterionNode(
                id=crit_id,
                field="attribute",
                operator="eq",
                value=attr.canonical_key,
                display_label=attr.display_label,
                source_span=attr.raw_span,
                span_start=attr.start,
                span_end=attr.end,
            )
        )
        all_of_ids.append(crit_id)

    for idx, meas in enumerate(numbers.measurements, start=1):
        fixed_dec = format(meas.value.normalize(), "f")
        if "." in fixed_dec:
            fixed_dec = fixed_dec.rstrip("0").rstrip(".")
        val_str = f"{fixed_dec} {meas.unit}".replace(".", ",")
        trailing_meas = re.sub(
            r"^\s*(?:ram|haf[ıi]za|kapasite|ekran|batarya|pil)\b",
            "",
            text[meas.end :],
        )
        comp_trailing = re.sub(
            r"^\s*(?:[üu]st[üu](?:nde)?|[üu]zeri(?:nde)?|alt[ıi](?:nda)?|az|fazla)\b",
            "",
            trailing_meas,
        )
        has_comp_modifier = comp_trailing != trailing_meas
        meas_negated = bool(
            _POST_NEGATION_PATTERN.match(trailing_meas)
            or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(trailing_meas)
        )
        comp_negated = has_comp_modifier and bool(
            _POST_NEGATION_PATTERN.match(comp_trailing)
            or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(comp_trailing)
        )
        quantity = build_quantity_criterion(
            text,
            meas,
            criterion_id=f"unit-{idx}",
            category=active_category.canonical_key if active_category else None,
        )
        if quantity == "ambiguous":
            has_ambiguity = True
            warnings.append(
                "Sayısal özelliğin rolü, birimi veya karşılaştırması belirsiz; netleştir."
            )
            continue
        if quantity is not None and quantity.span_end is not None:
            tail = text[quantity.span_end :]
            if _POST_NEGATION_PATTERN.match(tail) or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(tail):
                has_ambiguity = True
                warnings.append("Sayısal özelliğin dışlama kapsamı belirsiz; netleştir.")
                continue
        if comp_negated or (meas_negated and quantity is not None):
            has_ambiguity = True
            warnings.append(f"'{val_str}' karşılaştırmalı dışlama çözümlenemedi; uygulanmadı.")
            continue
        if meas_negated:
            crit_id = f"unit-not-{neg_counter}"
            neg_counter += 1
            first_tok = meas.raw_span.split()[0] if meas.raw_span else ""
            canon_unit_val = (
                f"{fixed_dec} {meas.unit}".lower()
                if re.search(r"[a-zçğıöşü]", first_tok)
                else meas.raw_span
            )
            criteria.append(
                SearchCriterionNode(
                    id=crit_id,
                    field="attribute",
                    operator="not_in",
                    value=(canon_unit_val,),
                    display_label=f"{val_str} olmasın",
                    unit=_ONTOLOGY_UNIT_KEY_MAP.get(meas.unit, meas.unit),
                    source_span=meas.raw_span,
                    span_start=meas.start,
                    span_end=meas.end,
                )
            )
            logic_groups.append(ConstraintGroup(operator="not", criterion_ids=(crit_id,)))
            warnings.append(f"'{val_str} olmasın' negatif filtresi uygulanamaz.")
            continue

        if quantity is not None:
            criteria.append(quantity)
            all_of_ids.append(quantity.id)
            continue

        crit_id = f"unit-{idx}"
        criteria.append(
            SearchCriterionNode(
                id=crit_id,
                field="attribute",
                operator="eq",
                value=meas.raw_span,
                display_label=val_str,
                unit=_ONTOLOGY_UNIT_KEY_MAP.get(meas.unit, meas.unit),
                source_span=meas.raw_span,
                span_start=meas.start,
                span_end=meas.end,
            )
        )
        all_of_ids.append(crit_id)

    # Detect non-product OOD phrases or empty signals (never overwrite a conflict to OOD)
    if has_contradictory_quantity_bounds(criteria):
        has_conflict = True
        warnings.append("Sayısal teknik özellik sınırları çelişiyor; koşulları netleştir.")

    is_explicit_ood = any(pat.search(text) for pat in _OOD_PATTERNS)
    is_ood = is_explicit_ood and (
        active_category is None or "beni mutlu edecek" in text or "altın fiyat" in text
    )
    safe_raw_query = (norm.raw_display or "arama")[:MAX_QUERY_LENGTH]
    safe_norm_query = (text or safe_raw_query)[:MAX_QUERY_LENGTH]
    if len(text) > MAX_QUERY_LENGTH:
        has_ambiguity = True
        warnings.append(
            "Normalizasyon sonrası sorgu çok uzun; kısaltmadan kesin filtre uygulanmaz."
        )
    if criteria and not is_ood:
        covered: list[tuple[int, int]] = [
            span
            for span in (*numbers.consumed_spans, *entities.extra_consumed_spans)
            if not any(m.start <= span[0] and span[1] <= m.end for m in retracted_models)
        ] + [(m.start, m.end) for m in all_mentions]
        covered.extend(neither_scopes)
        for crit in criteria:
            if (crit.operator == "in" or isinstance(crit.value, QuantityValue)) and (
                crit.span_start is not None and crit.span_end is not None
            ):
                covered.append((crit.span_start, crit.span_end))
        for mention in all_mentions:
            trailing_neg = text[mention.end :]
            neg_match = _POST_NEGATION_PATTERN.match(
                trailing_neg
            ) or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(trailing_neg)
            if neg_match and mention in negated_mentions:
                covered.append((mention.end, mention.end + neg_match.end()))
        for meas in numbers.measurements:
            trailing_m = re.sub(
                r"^\s*(?:ram|haf[ıi]za|kapasite|ekran|batarya|pil)\b",
                "",
                text[meas.end :],
            )
            offset_m = len(text[meas.end :]) - len(trailing_m)
            neg_m = _POST_NEGATION_PATTERN.match(
                trailing_m
            ) or _MODIFIER_NEGATION_DEĞIL_PATTERN.match(trailing_m)
            if neg_m:
                covered.append((meas.end, meas.end + offset_m + neg_m.end()))
        remainder = list(text)
        for start, end in covered:
            remainder[start:end] = " " * (end - start)
        residual = " ".join("".join(remainder).split()).strip(" ,.;:!?")
        unresolved_relation = bool(_UNRESOLVED_RELATION.search(residual))
        has_unresolved_scope = unresolved_relation or bool(_UNRESOLVED_SCOPE.search(residual))
        cleaned_residual = (
            residual if has_unresolved_scope else strip_conversational_fillers(residual)
        )
        meaningful = re.sub(
            r"\b(?:ve|veya|ya|da|yada|de|ile|ama|fakat|ancak|olsun|olmasın|olmayan|hariç|dışında|"
            r"istemiyorum|istemem|istenmiyor|değil|istiyorum|arıyorum|almak|için|olan|bir|"
            r"şart|lütfen|lazım|gerek|model|modeli|marka|markası|renk|rengi|beden|bedeni|"
            r"ram|pil|ekran|hafıza|kapasite|batarya|ömrü|tl|lira)\b",
            " ",
            cleaned_residual,
        )
        if re.search(r"\w", meaningful):
            if unresolved_relation or _UNRESOLVED_SCOPE.search(cleaned_residual):
                has_ambiguity = True
                warnings.append(
                    "Çözümlenemeyen mantık/dışlama kapsamı var; kesin filtre uygulanmadı."
                )
            criteria.append(
                SearchCriterionNode(
                    id="unparsed-1",
                    field="unparsed",
                    operator="eq",
                    value=cleaned_residual,
                    display_label=cleaned_residual[:120],
                    confidence=0.0,
                )
            )
            all_of_ids.append("unparsed-1")
            warnings.append(
                "Cümlenin bir bölümü çözümlenemedi; arama metninde korunuyor. Kontrol et."
            )
    if (not criteria and not has_conflict and not has_ambiguity) or is_ood:
        is_ood = True
        warnings.append("Ürün arama ölçütü belirgin değil; genel metin araması hazırlanıyor.")
    if not criteria:
        criteria.append(
            SearchCriterionNode(
                id="attr-query-1",
                field="attribute",
                operator="eq",
                value=safe_norm_query,
                display_label=safe_raw_query[:80],
                confidence=0.4,
            )
        )
        all_of_ids.append("attr-query-1")

    max_span_bound = len(safe_norm_query)
    if len(criteria) > MAX_CRITERIA_COUNT:
        has_ambiguity = True
        warnings.append("Çok fazla ölçüt var; sorguyu kısalt. Kesin filtre uygulanmadı.")
    bounded_criteria: list[SearchCriterionNode] = []
    for crit in criteria[:MAX_CRITERIA_COUNT]:
        updates: dict[str, object] = {}
        if len(crit.display_label) > 120:
            updates["display_label"] = crit.display_label[:120]
        if crit.source_span is not None and len(crit.source_span) > 160:
            updates.update(source_span=None, span_start=None, span_end=None)
        if crit.span_end is not None and crit.span_end > max_span_bound:
            updates["span_start"] = None
            updates["span_end"] = None
        bounded_criteria.append(crit.model_copy(update=updates) if updates else crit)

    kept_ids = {crit.id for crit in bounded_criteria}
    filtered_all_of = tuple(cid for cid in all_of_ids if cid in kept_ids)[:32]
    if filtered_all_of:
        logic_groups.insert(0, ConstraintGroup(operator="all_of", criterion_ids=filtered_all_of))

    bounded_groups: list[ConstraintGroup] = []
    for grp in logic_groups[:MAX_LOGIC_GROUPS]:
        valid_group_ids = tuple(dict.fromkeys(cid for cid in grp.criterion_ids if cid in kept_ids))[
            :32
        ]
        if valid_group_ids:
            bounded_groups.append(
                ConstraintGroup(operator=grp.operator, criterion_ids=valid_group_ids)
            )

    replacements = (repaired.event,) if repaired is not None and "price-1" in kept_ids else ()
    if slot is not None:
        target = next(
            (
                c
                for c in bounded_criteria
                if c.field == slot.new_field
                and (
                    c.value == slot.new_value
                    or (
                        isinstance(slot.new_value, QuantityValue) and c.span_start == slot.new_start
                    )
                )
            ),
            None,
        )
        if target is None:
            has_ambiguity = True
            warnings.append("Düzeltme hedefi güvenle bağlanamadı; netleştir.")
        else:
            if isinstance(slot.new_value, QuantityValue):
                updated = target.model_copy(
                    update=dict(
                        value=slot.new_value,
                        source_span=text[slot.new_start : slot.new_end],
                        span_start=slot.new_start,
                        span_end=slot.new_end,
                        unit=slot.new_value.unit,
                    )
                )
                bounded_criteria = [updated if c.id == target.id else c for c in bounded_criteria]
                if has_contradictory_quantity_bounds(bounded_criteria):
                    has_conflict = True
            replacements = (
                CriterionReplacement(
                    previous=slot.previous,
                    replacement_id=target.id,
                    marker=slot.marker,
                    marker_start=slot.marker_start,
                    marker_end=slot.marker_end,
                ),
            )
    confidence_state: ConfidenceState = "review_required"
    if has_conflict or has_ambiguity or is_ood:
        confidence_state = "abstain"
    elif active_category is not None and active_category.showcase and not warnings:
        confidence_state = "high"

    intent = SearchIntentV2(
        intent_type="unsupported"
        if is_ood
        else "ambiguous"
        if has_conflict or has_ambiguity
        else "product_search",
        raw_query=safe_raw_query,
        normalized_query=safe_norm_query,
        locale="tr-TR",
        input_source="voice" if input_source == "voice" else "text",
        category_key=(
            active_category.canonical_key
            if active_category is not None and active_category.showcase and not is_ood
            else None
        ),
        criteria=tuple(bounded_criteria),
        logic_groups=tuple(bounded_groups),
        replacements=replacements,
    )

    return LogicAssemblyResult(
        intent=intent,
        confidence_state=confidence_state,
        warnings=tuple(dict.fromkeys(warnings)),
        has_conflict=has_conflict,
        is_ood=is_ood,
        has_ambiguity=has_ambiguity,
    )
