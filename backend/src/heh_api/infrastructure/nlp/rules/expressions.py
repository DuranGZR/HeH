"""Narrow, fully covered branch grammar; unsupported syntax stays in the regular safety path."""

import re

from heh_api.domain.search_intent import (
    MAX_QUERY_LENGTH,
    CriterionRelation,
    InputSourceKind,
    QuantityValue,
    SearchCriterionNode,
    SearchExpression,
    SearchIntentV2,
)
from heh_api.infrastructure.nlp.rules.entities import EntityExtractionResult
from heh_api.infrastructure.nlp.rules.normalize import NormalizationResult
from heh_api.infrastructure.nlp.rules.numbers import PriceExtractionResult

_OR = re.compile(r"\s+(?:veya|ya\s+da|yada)\s+|\s*/\s*")
_IF = re.compile(r"\s+(?:olursa|ise)\s+")
_EXCLUDED_MEMORY = re.compile(r"\s*(ram|ssd|depolama)\s+(?:olmas[ıi]n|istemiyorum|hari[çc])\s+")
_EDGE_FILLER = re.compile(
    r"(?:\s*(?:knk|ben|bana|bir|tane|lütfen|arıyorum|istiyorum|olsun|lazım|gerek)\b|\s*[,!.?])*\s*"
)


def paired_brand_color_intent(
    norm: NormalizationResult,
    entities: EntityExtractionResult,
    input_source: InputSourceKind,
) -> SearchIntentV2 | None:
    """Recognize 2-4 explicit (brand AND color) alternatives followed by one category.

    Every character must belong to a mention, safe edge filler or an OR connector. In particular,
    qualifiers, negation, conditionals, prices and model names cannot disappear in this path.
    """
    text = norm.canonical_for_matching
    mentions = entities.mentions
    if len(text) > MAX_QUERY_LENGTH or len(mentions) not in {5, 7, 9}:
        return None
    category = mentions[-1]
    if (
        entities.category is None
        or category.kind != "category"
        or _EDGE_FILLER.fullmatch(text[category.end :]) is None
        or _EDGE_FILLER.fullmatch(text[: mentions[0].start]) is None
    ):
        return None
    pairs = [mentions[index : index + 2] for index in range(0, len(mentions) - 1, 2)]
    conditional = all(
        left.kind == "brand"
        and right.kind == "color"
        and _IF.fullmatch(text[left.end : right.start])
        for left, right in pairs
    )
    for index, (left, right) in enumerate(pairs):
        if {left.kind, right.kind} != {"brand", "color"}:
            return None
        if not conditional and not text[left.end : right.start].isspace():
            return None
        following = pairs[index + 1][0] if index + 1 < len(pairs) else category
        gap = text[right.end : following.start]
        if index + 1 < len(pairs):
            if (re.fullmatch(r"\s*,\s*", gap) if conditional else _OR.fullmatch(gap)) is None:
                return None
        elif not gap.isspace():
            return None

    criteria = tuple(
        SearchCriterionNode(
            id=f"branch-{index}",
            field="category"
            if mention.kind == "category"
            else "brand"
            if mention.kind == "brand"
            else "color",
            operator="eq",
            value=mention.canonical_key,
            display_label=mention.display_label,
            source_span=mention.raw_span,
            span_start=mention.start,
            span_end=mention.end,
        )
        for index, mention in enumerate(mentions)
    )

    def reference(index: int) -> SearchExpression:
        return SearchExpression(operator="criterion", criterion_id=criteria[index].id)

    return SearchIntentV2(
        schema_version="2.2.0" if conditional else "2.1.0",
        intent_type="ambiguous" if conditional else "product_search",
        relations=tuple(
            CriterionRelation(
                kind="conditional", source_id=f"branch-{i}", target_id=f"branch-{i + 1}"
            )
            for i in range(0, len(criteria) - 1, 2)
        )
        if conditional
        else (),
        raw_query=norm.raw_display,
        normalized_query=text,
        input_source=input_source,
        category_key=entities.category.canonical_key if entities.category.showcase else None,
        criteria=criteria,
        expression=SearchExpression(
            operator="all_of",
            children=(
                reference(len(criteria) - 1),
                SearchExpression(
                    operator="any_of",
                    children=tuple(
                        SearchExpression(
                            operator="all_of", children=(reference(i), reference(i + 1))
                        )
                        for i in range(0, len(criteria) - 1, 2)
                    ),
                ),
            ),
        ),
    )


def fallback_brand_intent(
    norm: NormalizationResult, entities: EntityExtractionResult, input_source: InputSourceKind
) -> SearchIntentV2 | None:
    mentions = entities.mentions
    text = norm.canonical_for_matching
    if len(mentions) != 3 or [m.kind for m in mentions] != ["brand", "brand", "category"]:
        return None
    first, second, category = mentions
    if text[: first.start].strip() or category.end != len(text) or entities.category is None:
        return None
    if (
        re.fullmatch(r"\s+olmazsa\s+", text[first.end : second.start]) is None
        or not text[second.end : category.start].isspace()
    ):
        return None
    criteria = tuple(
        SearchCriterionNode(
            id=f"fallback-{i}",
            field="brand" if i < 2 else "category",
            operator="eq",
            value=m.canonical_key,
            display_label=m.display_label,
            source_span=m.raw_span,
            span_start=m.start,
            span_end=m.end,
        )
        for i, m in enumerate(mentions)
    )
    return SearchIntentV2(
        schema_version="2.2.0",
        intent_type="ambiguous",
        raw_query=norm.raw_display,
        normalized_query=text,
        input_source=input_source,
        category_key=entities.category.canonical_key if entities.category.showcase else None,
        criteria=criteria,
        relations=(
            CriterionRelation(kind="fallback_to", source_id="fallback-0", target_id="fallback-1"),
        ),
        expression=SearchExpression(
            operator="all_of",
            children=(
                SearchExpression(operator="criterion", criterion_id="fallback-2"),
                SearchExpression(
                    operator="any_of",
                    children=tuple(
                        SearchExpression(operator="criterion", criterion_id=f"fallback-{i}")
                        for i in range(2)
                    ),
                ),
            ),
        ),
    )


def accessory_intent(
    norm: NormalizationResult, input_source: InputSourceKind
) -> SearchIntentV2 | None:
    if len(norm.protected_spans) != 1:
        return None
    text = norm.canonical_for_matching
    model = norm.protected_spans[0]
    prefix = text[: model.start].strip()
    if prefix not in {"", "apple", "huawei", "samsung"}:
        return None
    if not re.match(r"^(?:iphone|matebook|macbook|galaxy|apple watch|watch)\b", model.text):
        return None
    expected_brand = (
        "huawei"
        if model.text.startswith("matebook")
        else "samsung"
        if model.text.startswith("galaxy")
        else "apple"
    )
    if prefix and prefix != expected_brand:
        return None
    tail = re.fullmatch(
        r"\s+(?:(?:için|uyumlu|ile uyumlu)\s+)?"
        r"(?:(?P<material>şeffaf|silikon|deri)\s+)?"
        r"(?P<head>(?:telefon\s+)?kılıf[ıi]?|kordon[u]?)",
        text[model.end :],
    )
    if tail is None:
        return None
    watch = bool(re.match(r"^(?:apple watch|watch|galaxy watch)\b", model.text))
    laptop = bool(re.match(r"^(?:matebook|macbook)\b", model.text))
    if ("kordon" in tail["head"]) != watch:
        return None
    key, label = (
        ("saat_kordonu", "Saat kordonu")
        if watch
        else ("laptop_kilifi", "Laptop kılıfı")
        if laptop
        else ("telefon_kilifi", "Telefon kılıfı")
    )
    start = model.end + tail.start("head")
    criteria = [
        SearchCriterionNode(
            id="accessory",
            field="category",
            operator="eq",
            value=key,
            display_label=label,
            source_span=text[start:],
            span_start=start,
            span_end=len(text),
        ),
        SearchCriterionNode(
            id="compatible-model",
            field="model",
            operator="eq",
            value=model.text,
            display_label=f"{text[: model.end]} ile uyumlu",
            source_span=text[: model.end],
            span_start=0,
            span_end=model.end,
        ),
    ]
    if tail["material"]:
        start = model.end + tail.start("material")
        criteria.append(
            SearchCriterionNode(
                id="material",
                field="attribute",
                operator="eq",
                value=tail["material"],
                display_label=tail["material"],
                source_span=tail["material"],
                span_start=start,
                span_end=start + len(tail["material"]),
            )
        )
    return SearchIntentV2(
        schema_version="2.2.0",
        raw_query=norm.raw_display,
        normalized_query=text,
        input_source=input_source,
        criteria=tuple(criteria),
        relations=(
            CriterionRelation(
                kind="compatible_with", source_id="accessory", target_id="compatible-model"
            ),
        ),
        expression=SearchExpression(
            operator="all_of",
            children=tuple(
                SearchExpression(operator="criterion", criterion_id=c.id) for c in criteria
            ),
        ),
    )


def excluded_memory_intent(
    norm: NormalizationResult,
    numbers: PriceExtractionResult,
    entities: EntityExtractionResult,
    input_source: InputSourceKind,
) -> SearchIntentV2 | None:
    """One explicit memory-role exclusion and one category; require complete coverage."""
    text = norm.canonical_for_matching
    if (
        len(text) > MAX_QUERY_LENGTH
        or len(numbers.measurements) != 1
        or len(entities.mentions) != 1
    ):
        return None
    measurement = numbers.measurements[0]
    category = entities.mentions[0]
    if (
        measurement.start != 0
        or measurement.unit not in {"gb", "tb", "mb"}
        or entities.category is None
        or category.kind != "category"
        or category.end != len(text)
    ):
        return None
    role = _EXCLUDED_MEMORY.fullmatch(text[measurement.end : category.start])
    if role is None:
        return None
    return SearchIntentV2(
        schema_version="2.1.0",
        raw_query=norm.raw_display,
        normalized_query=text,
        input_source=input_source,
        category_key=entities.category.canonical_key if entities.category.showcase else None,
        criteria=(
            SearchCriterionNode(
                id="category-1",
                field="category",
                operator="eq",
                value=category.canonical_key,
                display_label=category.display_label,
                source_span=category.raw_span,
                span_start=category.start,
                span_end=category.end,
            ),
            SearchCriterionNode(
                id="quantity-1",
                field="attribute",
                operator="eq",
                value=QuantityValue.model_validate(
                    {
                        "amount": measurement.value,
                        "unit": measurement.unit,
                        "feature": "ram" if role.group(1) == "ram" else "storage",
                    }
                ),
                display_label=f"{role.group(1).upper()}: {measurement.raw_span}",
                source_span=measurement.raw_span,
                span_start=measurement.start,
                span_end=measurement.end,
            ),
        ),
        expression=SearchExpression(
            operator="all_of",
            children=(
                SearchExpression(operator="criterion", criterion_id="category-1"),
                SearchExpression(
                    operator="not",
                    children=(SearchExpression(operator="criterion", criterion_id="quantity-1"),),
                ),
            ),
        ),
    )
