"""Resolve one adjacent, explicitly monetary correction without changing query coordinates."""

import re
from dataclasses import dataclass, replace

from heh_api.domain.search_intent import (
    CriterionReplacement,
    PriceValue,
    QuantityValue,
    SearchCriterionNode,
)
from heh_api.infrastructure.nlp.rules.entities import (
    AliasDictionaryV1,
    EntityExtractionResult,
    EntityMention,
    extract_entities_and_category,
    load_alias_dictionary,
)
from heh_api.infrastructure.nlp.rules.normalize import NormalizationResult
from heh_api.infrastructure.nlp.rules.number_words import WORD_ONES, WORD_TENS
from heh_api.infrastructure.nlp.rules.numbers import PriceExtractionResult, extract_price_and_units

_MARKER = re.compile(r"\b(?:pardon|demek\s+istedim)\b")
_MONEY = re.compile(r"^(?P<amount>.+?)\s*(?:tl|lira)$")
_NEGATED_REPLACEMENT = re.compile(
    r"^[\s,]*(?:(?:de|da)\s+)?(?:olma\w*|olama\w*|de[ğg]il\w*|istem\w*|istenmiyor|"
    r"hari[çc]\w*|d[ıi][şs]\w*|i[çc]erme\w*|yerine|yok)\b"
)
_NUMBER_WORDS = set(WORD_ONES) | set(WORD_TENS) | {"sıfır", "sifir", "yüz", "yuz", "bin", "milyon"}


@dataclass(frozen=True)
class RepairedPrice:
    numbers: PriceExtractionResult
    event: CriterionReplacement


@dataclass(frozen=True)
class RepairedSlot:
    norm: NormalizationResult
    numbers: PriceExtractionResult
    entities: EntityExtractionResult
    previous: SearchCriterionNode
    new_field: str
    new_value: str | QuantityValue
    new_start: int
    new_end: int
    marker: str
    marker_start: int
    marker_end: int


def repair_adjacent_slot(
    norm: NormalizationResult,
    numbers: PriceExtractionResult,
    entities: EntityExtractionResult,
    dictionary: AliasDictionaryV1 | None = None,
) -> RepairedSlot | None:
    text = norm.canonical_for_matching
    markers = list(_MARKER.finditer(text))
    if len(markers) != 1 or re.search(r"\b(?:veya|ya\s+da|yada|hem|yok|yerine|olursa|ise)\b", text):
        return None
    marker = markers[0]
    mentions = [
        *entities.mentions,
        *(
            EntityMention(
                kind="model",
                canonical_key=p.text,
                display_label=p.text,
                start=p.start,
                end=p.end,
                raw_span=p.text,
            )
            for p in norm.protected_spans
        ),
    ]
    supported = {"brand", "color", "model", "size", "gender"}
    nouns = {
        "brand": {"marka", "markası"},
        "color": {"renk", "rengi"},
        "model": {"model", "modeli"},
        "size": {"beden", "bedeni", "numara"},
    }
    before = [
        m
        for m in mentions
        if m.kind in supported
        and m.end <= marker.start()
        and text[m.end : marker.start()].strip(" ,") in {"", *nouns.get(m.kind, set())}
    ]
    after = [
        m
        for m in mentions
        if m.kind in supported
        and m.start >= marker.end()
        and not text[marker.end() : m.start].strip(" ,")
    ]
    if any(m.kind == "size" for m in after) and not any(m.kind == "size" for m in before):
        for entry in (dictionary or load_alias_dictionary()).clothing_sizes:
            for alias in entry.aliases:
                found = re.search(
                    rf"(?<!\w){re.escape(alias)}(?:\s+beden)?\s*,?\s*$", text[: marker.start()]
                )
                if found:
                    before.append(
                        EntityMention(
                            kind="size",
                            canonical_key=entry.canonical_key,
                            display_label=entry.display_label,
                            start=found.start(),
                            end=found.start() + len(alias),
                            raw_span=alias,
                        )
                    )
    old: EntityMention | None = None
    new: EntityMention | None = None
    for left in before:
        for right in after:
            if left.kind == right.kind:
                if old is not None:
                    return None
                old, new = left, right
    previous: SearchCriterionNode
    value: str | QuantityValue
    if old is not None and new is not None:
        if _NEGATED_REPLACEMENT.match(text[new.end :]):
            return None
        field = old.kind
        previous = SearchCriterionNode.model_validate(
            dict(
                id="retracted-1",
                field=field,
                operator="eq",
                value=old.canonical_key,
                display_label=old.display_label,
                source_span=old.raw_span,
                span_start=old.start,
                span_end=old.end,
            )
        )
        value = new.canonical_key
        start, end = new.start, new.end
        old_start = old.start
    else:
        old_measurements = [
            m
            for m in numbers.measurements
            if m.end <= marker.start()
            and re.fullmatch(r"\s*(ram|ssd|depolama)\s*,?\s*", text[m.end : marker.start()])
        ]
        new_measurements = [
            m
            for m in numbers.measurements
            if m.start >= marker.end() and not text[marker.end() : m.start].strip(" ,")
        ]
        if len(old_measurements) != 1 or len(new_measurements) != 1:
            return None
        left_m, right_m = old_measurements[0], new_measurements[0]
        old_role = re.match(r"\s*(ram|ssd|depolama)\b", text[left_m.end :])
        new_role = re.match(r"\s*(ram|ssd|depolama)\b", text[right_m.end :])
        if (
            not old_role
            or not new_role
            or old_role[1] != new_role[1]
            or left_m.unit not in {"gb", "tb", "mb"}
            or right_m.unit not in {"gb", "tb", "mb"}
        ):
            return None
        if re.search(r"\b(?:az|fazla|minimum|maksimum)\s*$", text[: left_m.start]):
            return None
        start, end = right_m.start, right_m.end + new_role.end()
        if _NEGATED_REPLACEMENT.match(text[end:]):
            return None
        feature = "ram" if old_role[1] == "ram" else "storage"
        value = QuantityValue.model_validate(
            dict(amount=right_m.value, unit=right_m.unit, feature=feature)
        )
        old_start, old_end = left_m.start, left_m.end + old_role.end()
        previous = SearchCriterionNode(
            id="retracted-1",
            field="attribute",
            operator="eq",
            value=QuantityValue.model_validate(
                dict(amount=left_m.value, unit=left_m.unit, feature=feature)
            ),
            display_label=text[old_start:old_end],
            source_span=text[old_start:old_end],
            span_start=old_start,
            span_end=old_end,
        )
        field = "attribute"
        numbers = replace(
            numbers, measurements=tuple(m for m in numbers.measurements if m != left_m)
        )
    cover = (old_start, marker.end())
    norm = replace(
        norm,
        protected_spans=tuple(
            p for p in norm.protected_spans if not (cover[0] <= p.start and p.end <= cover[1])
        ),
    )
    numbers = replace(
        numbers,
        consumed_spans=(*numbers.consumed_spans, cover),
        entity_consumed_spans=(*numbers.entity_consumed_spans, cover),
    )
    entities = extract_entities_and_category(
        norm, consumed_spans=numbers.entity_consumed_spans, dictionary=dictionary
    )
    return RepairedSlot(
        norm,
        numbers,
        entities,
        previous,
        field,
        value,
        start,
        end,
        marker.group(),
        marker.start(),
        marker.end(),
    )


def _fragment(norm: NormalizationResult, start: int, end: int) -> PriceExtractionResult:
    return extract_price_and_units(
        replace(
            norm,
            canonical_for_matching=norm.canonical_for_matching[start:end],
            protected_spans=tuple(
                replace(span, start=span.start - start, end=span.end - start)
                for span in norm.protected_spans
                if start <= span.start and span.end <= end
            ),
        )
    )


def repair_adjacent_price(
    norm: NormalizationResult, numbers: PriceExtractionResult
) -> RepairedPrice | None:
    """Inherit the previous bound/modality only for one explicit replacement money amount.

    Corrections to units, models, ranges, comparison direction or multiple repairs stay unresolved.
    The whole correction span is consumed so the retracted amount cannot leak into q=.
    """
    text = norm.canonical_for_matching
    markers = list(_MARKER.finditer(text))
    if len(markers) != 1:
        return None
    marker = markers[0]
    left = _fragment(norm, 0, marker.start())
    right = _fragment(norm, marker.end(), len(text))
    if (
        left.price is None
        or right.price is None
        or left.operator not in {"lte", "gte"}
        or right.operator != "lte"
        or not left.source_span
        or not right.source_span
        or left.is_ambiguous
        or right.is_ambiguous
        or left.conflict_message
        or right.conflict_message
        or left.modality == "prohibited"
        or right.modality == "prohibited"
    ):
        return None
    money = _MONEY.fullmatch(right.source_span)
    if money is None or any(
        token not in _NUMBER_WORDS and re.fullmatch(r"\d+(?:[.,]\d+)*", token) is None
        for token in money.group("amount").split()
    ):
        return None
    old_start = text[: marker.start()].rfind(left.source_span)
    old_end = old_start + len(left.source_span)
    new_start = text[marker.end() :].find(right.source_span) + marker.end()
    new_end = new_start + len(right.source_span)
    if (
        old_start < 0
        or new_start < marker.end()
        or text[old_end : marker.start()].strip(" ,")
        or text[marker.end() : new_start].strip(" ,")
        or new_end - old_start > 160
    ):
        return None
    tail = _fragment(norm, new_end, len(text))
    if tail.price is not None or tail.is_ambiguous or _NEGATED_REPLACEMENT.match(text[new_end:]):
        return None
    # A second price after the new amount is not a single adjacent correction.
    for start, end in right.consumed_spans:
        absolute = (start + marker.end(), end + marker.end())
        if absolute[0] >= new_start and absolute[1] <= new_end:
            continue
        if any(m.start <= start and end <= m.end for m in right.measurements):
            continue
        return None
    amount = right.price.max_amount
    if amount is None:
        return None
    try:
        price = PriceValue(
            min_amount=left.price.min_amount if left.operator == "lte" else amount,
            max_amount=amount if left.operator == "lte" else None,
            min_inclusive=left.price.min_inclusive,
            max_inclusive=left.price.max_inclusive,
        )
    except ValueError:
        return None
    old = SearchCriterionNode(
        id="price-retracted-1",
        field="price",
        operator=left.operator,
        value=left.price,
        display_label=left.display_label or left.source_span,
        required=left.modality != "approximate",
        modality="should" if left.modality == "approximate" else "must",
        unit="TRY",
        source_span=left.source_span,
        span_start=old_start,
        span_end=old_end,
    )
    sign = (
        ("≤" if price.max_inclusive else "<")
        if left.operator == "lte"
        else ("≥" if price.min_inclusive else ">")
    )
    label = f"{sign} {format(amount, 'f').replace('.', ',')} TL"
    if left.modality == "approximate":
        label = f"~{label}"
    span = (old_start, new_end)
    return RepairedPrice(
        numbers=replace(
            numbers,
            price=price,
            operator=left.operator,
            strict_upper=left.strict_upper,
            strict_lower=left.strict_lower,
            modality=left.modality,
            display_label=label,
            source_span=text[old_start:new_end],
            consumed_spans=(*numbers.consumed_spans, span),
            entity_consumed_spans=(*numbers.entity_consumed_spans, span),
            conflict_message=None,
            warning=None,
            is_ambiguous=False,
        ),
        event=CriterionReplacement(
            previous=old,
            replacement_id="price-1",
            marker=marker.group(0),
            marker_start=marker.start(),
            marker_end=marker.end(),
        ),
    )
