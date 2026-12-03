"""D17 Deterministic Turkish Decimal price, range, and unit-measurement parser."""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from itertools import pairwise
from typing import Literal

from heh_api.domain.search_intent import MAX_PRICE_AMOUNT, PriceValue
from heh_api.infrastructure.nlp.rules.normalize import NormalizationResult, ProtectedSpan
from heh_api.infrastructure.nlp.rules.number_words import WORD_ONES as _WORD_ONES
from heh_api.infrastructure.nlp.rules.number_words import WORD_TENS as _WORD_TENS
from heh_api.infrastructure.nlp.rules.units import UNIT_ALIAS_PATTERN as _UNIT_ALIAS_PATTERN
from heh_api.infrastructure.nlp.rules.units import UNIT_ALIASES as _UNIT_CANONICAL_MAP

ModalityKind = Literal["required", "preferred", "prohibited", "approximate"]

_UNIT_MEASUREMENT_PATTERN = re.compile(
    r"(?<!\w)(\d{1,3}(?:\.\d{3})+,\d+|\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)\s*"
    rf"({_UNIT_ALIAS_PATTERN})\b"
)

_SIZE_EXPLICIT_PATTERN = re.compile(r"(?<!\w)(\d{2}(?:[.,]5)?)\s*(?:numara|no)\b")
_AGE_SIZE_PATTERN = re.compile(r"(?<!\w)\d{1,2}\s*-\s*\d{1,2}\s*ya[şs]\b|\b\d{1,2}\s*ya[şs]\b")
_PERCENT_PATTERN = re.compile(
    r"(?:\by[üu]zde\s+\d+(?:[.,]\d+)?|%\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*%)\b"
)

_SCALE_WORDS = {"yüz": 100, "yuz": 100, "bin": 1000, "milyon": 1000000}

_NUM_REGEX = r"(?:\d{1,3}(?:\.\d{3})+,\d+|\d{1,3}(?:\.\d{3})+|\d+(?:[.,]\d+)?)"
_MULTIPLIER_REGEX = r"(?:\s*(?:bin[ie]?(?:den|de|in|e|i)?|milyon[au]?))"
_NUMBER_WORD_SEQ = (
    r"(?:on|yirmi|otuz|k[ıi]rk|elli|altm[ıi][şs]|yetmi[şs]|seksen|doksan|"
    r"y[üu]z|bir|iki|[üu][çc]|d[öo]rt|be[şs]|alt[ıi]|yedi|sekiz|dokuz)"
    r"(?:\s+(?:on|yirmi|otuz|k[ıi]rk|elli|altm[ıi][şs]|yetmi[şs]|seksen|doksan|"
    r"y[üu]z|bir|iki|[üu][çc]|d[öo]rt|be[şs]|alt[ıi]|yedi|sekiz|dokuz))*"
)
_UNIT_WORD_SEQ = (
    r"(?:on|yirmi|otuz|k[ıi]rk|elli|altm[ıi][şs]|yetmi[şs]|seksen|doksan|"
    r"bin|y[üu]z|bir|iki|[üu][çc]|d[öo]rt|be[şs]|alt[ıi]|yedi|sekiz|dokuz)"
    r"(?:\s+(?:on|yirmi|otuz|k[ıi]rk|elli|altm[ıi][şs]|yetmi[şs]|seksen|doksan|"
    r"bin|y[üu]z|bir|iki|[üu][çc]|d[öo]rt|be[şs]|alt[ıi]|yedi|sekiz|dokuz))*"
)
_PRICE_ATOM_REGEX = (
    rf"(?:{_NUM_REGEX}(?:{_MULTIPLIER_REGEX})?"
    rf"|\b(?:{_NUMBER_WORD_SEQ}\s+)?(?:milyon|bin(?:[ie]?(?:den|de|in|e|i)?)?|y[üu]z)"
    rf"(?:\s+(?!{_NUMBER_WORD_SEQ}\s+(?:bin|milyon)\b){_NUMBER_WORD_SEQ})?)"
)

_NEGATIVE_PRICE_VALUE_PATTERN = re.compile(r"(?:^|\s)-\s*\d+(?:[.,]\d+)?\s*(?:tl|lira)\b")
_NEGATED_RANGE_TAIL = re.compile(
    r"^\s*(?:(?:da|de)\s*)?(?:de[ğg]il(?:dir)?|olmas[ıi]n|istemiyorum|istemem|hari[çc])\b"
)
_CASE_SUFFIX_RE = r"(?:nın|nin|nun|nün|ın|in|un|ün|ye|ya|yi|yı|yu|yü|den|dan|ten|tan|e|a|i|ı|u|ü)"
_HEDGE_LEAD_RE = re.compile(r"\b[şs][öo]yle\s*$")
_HEDGE_TRAIL_RE = re.compile(
    r"^\s*(?:falan|filan|gibi|civar[ıi](?:nda)?|dolaylar[ıi](?:nda)?|yakla[şs][ıi]k|"
    r"b[üu]t[çc]e(?:m(?:\s+var)?|yle|yla)?)\b"
)

_MIN_MAX_EXPLICIT_PAIR_PATTERN = re.compile(
    rf"\bminimum\s+(?P<low>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?\s+"
    rf"maksimum\s+(?P<high>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?(?:\s+aras[ıi](?:nda)?)?"
)
_SPOKEN_SHARED_MULT_RANGE_PATTERN = re.compile(
    rf"\b(?P<seq>{_NUMBER_WORD_SEQ})\s+(?P<mult>bin[ie]?(?:den|de|in|e|i)?|milyon[au]?)"
    rf"(?:\s*(?:tl|lira))?(?P<tail>\s*(?:aras[ıi](?:nda)?|civar[ıi](?:nda)?|gibi|dolaylar[ıi](?:nda)?)(?:\s+(?:falan|filan))?)\b"
)
_APPROX_DUAL_RANGE_PATTERN = re.compile(
    rf"(?P<low>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?\s+"
    rf"(?P<high>(?!\s*(?:bin|milyon|y[üu]z)\b){_PRICE_ATOM_REGEX})"
    rf"(?:\s*(?:tl|lira))?\s+(?P<tail>civar[ıi](?:nda)?|gibi|dolaylar[ıi](?:nda)?)(?:\s+(?:falan|filan))?\b"
)
_RANGE_PRICE_PATTERN = re.compile(
    rf"(?:"
    rf"(?P<low1>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?\s*(?:-|ile)\s*"
    rf"(?P<high1>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?(?:\s+aras[ıi](?:nda)?)?(?:\s*(?:tl|lira))?"
    rf"|(?P<low2>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?(?:\s+(?:den|dan|ten|tan))\s+"
    rf"(?P<high2>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?(?:\s+(?:e|a|ye|ya))?\s*kadar\b"
    rf"|(?P<low3>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?\s+"
    rf"(?P<high3>(?!\s*(?:bin|milyon|y[üu]z)\b){_PRICE_ATOM_REGEX})\s+aras[ıi](?:nda)?(?:\s*(?:tl|lira))?"
    rf")"
)
_DUAL_NEG_LOWER_PATTERN = re.compile(
    rf"({_PRICE_ATOM_REGEX})\s*(?:tl|lira)?(?:\s*{_CASE_SUFFIX_RE})?\s*"
    rf"(?:alt[ıi](?:nda)?(?:\s+(?:da|de))?\s*(?:olmas[ıi]n|olmayan|istemiyorum|de[ğg]il)"
    rf"|(?:(?:den|dan|ten|tan)\s*)?az\s*(?:da|de)?\s*(?:olmas[ıi]n|olmayan|istemiyorum|de[ğg]il))\b"
)
_DUAL_NEG_UPPER_PATTERN = re.compile(
    rf"({_PRICE_ATOM_REGEX})\s*(?:tl|lira)?(?:\s*{_CASE_SUFFIX_RE})?\s*"
    rf"(?:(?:[üu]st[üu](?:n[üu]|ne|nde)?|[üu]zeri(?:ne|nde)?|(?:(?:den|dan|ten|tan)\s*)?(?:fazla|y[üu]ksek|pahal[ıi]))"
    rf"\s*(?:(?:da|de)\s*)?(?:olmas[ıi]n|[çc][ıi]kmas[ıi]n|ge[çc]mesin|olmayan|istemiyorum|de[ğg]il))\b"
)
_UPPER_PRICE_PATTERN = re.compile(
    rf"(?:"
    rf"(?P<val1>{_PRICE_ATOM_REGEX})\s*(?:tl|lira)?(?:\s*{_CASE_SUFFIX_RE})?\s*"
    rf"(?P<op1>alt[ıi](?:na|nda)?|(?:(?:den|dan|ten|tan)\s*)?ucuz|(?:(?:den|dan|ten|tan)\s*)?az|"
    rf"(?:(?:den|dan|ten|tan)\s*)?d[üu][şs][üu]k|ge[çc]mesin|ge[çc]meyen|a[şs]mas[ıi]n|"
    rf"[üu]st[üu]ne\s+[çc][ıi]kmas[ıi]n|[üu]zerine\s+[çc][ıi]kmas[ıi]n|kadar|"
    rf"en\s+(?:fazla|[çc]ok|cok)(?!\s*(?:{_NUM_REGEX}|{_NUMBER_WORD_SEQ}|bin|y[üu]z|milyon)\b))\b"
    rf"|en\s+(?P<op2>fazla|[çc]ok|cok)\s+(?P<val2>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?"
    rf"|(?:maksimum|max)\s+(?P<val3>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?"
    rf"|b[üu]t[çc]e(?:m)?\s+(?P<val4>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?"
    rf"|(?P<val5>{_PRICE_ATOM_REGEX})\s*(?:tl|lira)?\s*b[üu]t[çc]e(?:yle|yla|m(?:\s+var)?)?\b"
    rf")"
)
_LOWER_PRICE_PATTERN = re.compile(
    rf"(?:"
    rf"(?P<val1>{_PRICE_ATOM_REGEX})\s*(?:tl|lira)?(?:\s*{_CASE_SUFFIX_RE})?\s*"
    rf"(?P<op1>[üu]st[üu](?:nde)?|[üu]zeri(?:nde)?|(?:(?:den|dan|ten|tan)\s*)?yukar[ıi]|"
    rf"(?:(?:den|dan|ten|tan)\s*)?y[üu]ksek|(?:(?:den|dan|ten|tan)\s*)?pahal[ıi]|"
    rf"(?:(?:den|dan|ten|tan)\s*)?fazla)(?!\s*(?:olmas[ıi]n|[çc][ıi]kmas[ıi]n|ge[çc]mesin|olmayan|istemiyorum|de[ğg]il))\b"
    rf"|en\s+az\s+(?P<val2>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?"
    rf"|minimum\s+(?P<val3>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?"
    rf")"
)
_WORD_UNIT_MEASUREMENT_PATTERN = re.compile(
    rf"(?<!\w)(?P<num>(?:{_UNIT_WORD_SEQ}(?:\s+bu[çc]uk)?|\d+(?:[.,]\d+)?\s+bu[çc]uk))\s+"
    rf"(?P<unit>{_UNIT_ALIAS_PATTERN})\b"
)

_APPROX_PRICE_PATTERN = re.compile(
    rf"(?:"
    rf"(?P<val1>{_PRICE_ATOM_REGEX})\s*(?:tl|lira)?\s*(?:civar[ıi](?:nda)?|gibi|dolaylar[ıi](?:nda)?|yakla[şs][ıi]k)"
    rf"|yakla[şs][ıi]k\s+(?P<val2>{_PRICE_ATOM_REGEX})(?:\s*(?:tl|lira))?"
    rf")"
)
_BARE_TL_BUDGET_PATTERN = re.compile(
    rf"(?<!y[üu]zde\s)(?<!%\s)(?P<val>{_PRICE_ATOM_REGEX})\s*(?:tl|lira)\b"
)


@dataclass(frozen=True)
class UnitMeasurement:
    """Extracted technical/physical measurement kept strictly out of currency bounds."""

    value: Decimal
    unit: str
    raw_span: str
    start: int
    end: int


@dataclass(frozen=True)
class PriceExtractionResult:
    """Deterministic price parsing output with strict operator semantics and conflict flags."""

    price: PriceValue | None
    operator: Literal["lte", "gte", "between"] | None
    strict_upper: bool
    strict_lower: bool
    modality: ModalityKind
    display_label: str | None
    source_span: str | None
    consumed_spans: tuple[tuple[int, int], ...]
    measurements: tuple[UnitMeasurement, ...]
    entity_consumed_spans: tuple[tuple[int, int], ...] = ()
    conflict_message: str | None = None
    warning: str | None = None
    is_ambiguous: bool = False


def _overlaps_any(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(not (end <= sp_start or start >= sp_end) for sp_start, sp_end in spans)


def _protected_to_tuples(protected: tuple[ProtectedSpan, ...]) -> list[tuple[int, int]]:
    return [(sp.start, sp.end) for sp in protected]


def _parse_numeric_token(raw_num: str) -> Decimal | None:
    cleaned = raw_num.strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cleaned):
        cleaned = cleaned.replace(".", "")
    elif "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not value.is_finite() or value < Decimal("0") or value > MAX_PRICE_AMOUNT:
        return None
    return value


def _segment_turkish_word_numbers(words: list[str]) -> list[tuple[int, int, Decimal]]:
    """Greedily split Turkish number words into `(start_idx, end_idx_excl, value)` spans."""
    chunks: list[tuple[int, int, Decimal]] = []
    idx = 0
    n = len(words)
    while idx < n:
        total = Decimal("0")
        current = Decimal("0")
        # stage: 0=empty, 1=single digit ('yüz' ok), 2=after yüz, 3=after tens, 4=tens+ones
        stage = 0
        seen_bin = False
        seen_milyon = False
        end = idx
        while end < n:
            raw = words[end]
            base = re.sub(r"^(bin).*$", r"\1", raw) if raw.startswith("bin") else raw
            if base in _WORD_ONES:
                if stage in {0, 2, 3}:
                    current += Decimal(_WORD_ONES[base])
                    stage = 4 if stage == 3 else (3 if stage == 2 else 1)
                    end += 1
                    continue
                break
            if base in _WORD_TENS:
                if stage in {0, 2}:
                    current += Decimal(_WORD_TENS[base])
                    stage = 3
                    end += 1
                    continue
                break
            if base in {"yüz", "yuz"}:
                if stage == 0:
                    current = Decimal("100")
                    stage = 2
                    end += 1
                    continue
                if stage == 1 and Decimal("2") <= current <= Decimal("9"):
                    current *= Decimal("100")
                    stage = 2
                    end += 1
                    continue
                break
            if base == "bin":
                if not seen_bin and (stage > 0 or (total == 0 and current == 0)):
                    total += (current if current > 0 else Decimal("1")) * Decimal("1000")
                    current = Decimal("0")
                    stage = 0
                    seen_bin = True
                    end += 1
                    continue
                break
            if base == "milyon":
                if not seen_milyon and not seen_bin and stage > 0:
                    total += current * Decimal("1000000")
                    current = Decimal("0")
                    stage = 0
                    seen_milyon = True
                    end += 1
                    continue
                break
            break
        if end == idx:
            return []
        chunks.append((idx, end, total + current))
        idx = end
    return chunks


def _parse_turkish_word_number(words: list[str]) -> Decimal | None:
    if not words:
        return None
    chunks = _segment_turkish_word_numbers(words)
    if len(chunks) != 1 or chunks[0][0] != 0 or chunks[0][1] != len(words):
        return None
    return chunks[0][2]


def _format_try_number(amount: Decimal) -> str:
    fixed = format(amount.normalize(), "f")
    if "." in fixed:
        fixed = fixed.rstrip("0").rstrip(".")
    return fixed.replace(".", ",")


def _parse_price_atom(
    raw_atom: str, *, has_currency_hint: bool = False
) -> tuple[Decimal | None, bool]:
    """Return `(amount, had_explicit_bin_multiplier)` for digit or Turkish word number."""
    cleaned = raw_atom.strip()
    if not cleaned:
        return None, False

    has_bin = bool(re.search(r"\bbin[ie]?(?:den|de|in|e|i)?\b", cleaned))
    digit_match = re.match(rf"^({_NUM_REGEX})(.*)$", cleaned)
    if digit_match:
        base_val = _parse_numeric_token(digit_match.group(1))
        if base_val is None:
            return None, False
        if has_bin:
            base_val *= Decimal("1000")
        elif "milyon" in cleaned:
            base_val *= Decimal("1000000")
        return (base_val if base_val <= MAX_PRICE_AMOUNT else None), has_bin

    word_list = cleaned.split()
    if word_list in (["yüz"], ["yuz"]) and not has_currency_hint:
        return None, False
    word_val = _parse_turkish_word_number(word_list)
    return (word_val if word_val is not None and word_val <= MAX_PRICE_AMOUNT else None), has_bin


def extract_unit_measurements(
    text: str,
    *,
    excluded_spans: list[tuple[int, int]],
) -> tuple[list[UnitMeasurement], list[tuple[int, int]]]:
    """Extract measurements (GB, kg, saat, inç, Hz, mAh, ml) and mark their spans consumed."""
    measurements: list[UnitMeasurement] = []
    consumed = list(excluded_spans)

    for match in _UNIT_MEASUREMENT_PATTERN.finditer(text):
        if _overlaps_any(match.start(), match.end(), consumed):
            continue
        parsed_val = _parse_numeric_token(match.group(1))
        unit_norm = _UNIT_CANONICAL_MAP.get(match.group(2).lower())
        if parsed_val is None or unit_norm is None:
            continue
        measurements.append(
            UnitMeasurement(
                value=parsed_val,
                unit=unit_norm,
                raw_span=match.group(0),
                start=match.start(),
                end=match.end(),
            )
        )
        consumed.append((match.start(), match.end()))

    for match in _WORD_UNIT_MEASUREMENT_PATTERN.finditer(text):
        if _overlaps_any(match.start(), match.end(), consumed):
            continue
        raw_num = match.group("num").strip()
        unit_norm = _UNIT_CANONICAL_MAP.get(match.group("unit").lower())
        if unit_norm is None:
            continue
        # A clothing size following a price cue ("üçbin altı L beden") is not six litres.
        if unit_norm == "l" and re.match(r"\s*beden(?:i)?\b", text[match.end() :]):
            continue
        has_half = False
        if raw_num.endswith("buçuk") or raw_num.endswith("bucuk"):
            has_half = True
            raw_num = re.sub(r"\s+bu[çc]uk$", "", raw_num).strip()
        eff_start = match.start()
        if re.match(r"^\d", raw_num):
            parsed_val = _parse_numeric_token(raw_num)
        else:
            word_matches = list(re.finditer(r"\S+", raw_num))
            chunks = _segment_turkish_word_numbers([wm.group(0) for wm in word_matches])
            if not chunks:
                continue
            last_start_w, _, parsed_val = chunks[-1]
            eff_start = match.start("num") + word_matches[last_start_w].start()
            if _overlaps_any(eff_start, match.end(), consumed):
                continue
        if parsed_val is None:
            continue
        if has_half:
            parsed_val += Decimal("0.5")
        measurements.append(
            UnitMeasurement(
                value=parsed_val,
                unit=unit_norm,
                raw_span=text[eff_start : match.end()],
                start=eff_start,
                end=match.end(),
            )
        )
        consumed.append((eff_start, match.end()))

    measurements.sort(key=lambda m: m.start)
    return measurements, consumed


def extract_price_and_units(norm: NormalizationResult) -> PriceExtractionResult:
    """Parse prices, ranges, compound bounds, and non-price unit spans deterministically."""
    text = norm.canonical_for_matching
    if not text:
        return PriceExtractionResult(
            price=None,
            operator=None,
            strict_upper=False,
            strict_lower=False,
            modality="required",
            display_label=None,
            source_span=None,
            consumed_spans=(),
            measurements=(),
        )

    excluded = _protected_to_tuples(norm.protected_spans)
    measurements, consumed = extract_unit_measurements(text, excluded_spans=excluded)
    size_spans: set[tuple[int, int]] = set()

    for size_match in _SIZE_EXPLICIT_PATTERN.finditer(text):
        if not _overlaps_any(size_match.start(), size_match.end(), consumed):
            span = (size_match.start(), size_match.end())
            consumed.append(span)
            size_spans.add(span)

    for age_match in _AGE_SIZE_PATTERN.finditer(text):
        if not _overlaps_any(age_match.start(), age_match.end(), consumed):
            span = (age_match.start(), age_match.end())
            consumed.append(span)
            size_spans.add(span)

    for pct_match in _PERCENT_PATTERN.finditer(text):
        if not _overlaps_any(pct_match.start(), pct_match.end(), consumed):
            consumed.append((pct_match.start(), pct_match.end()))

    non_price_spans = set(consumed)
    min_bound: Decimal | None = None
    max_bound: Decimal | None = None
    strict_lower = False
    strict_upper = False
    modality: ModalityKind = "required"
    matched_texts: list[str] = []
    warning_msg: str | None = None
    conflict_msg: str | None = None

    # A range complement is disjoint; it cannot be represented by one positive price filter.
    for pattern in (
        _RANGE_PRICE_PATTERN,
        _MIN_MAX_EXPLICIT_PAIR_PATTERN,
        _SPOKEN_SHARED_MULT_RANGE_PATTERN,
        _APPROX_DUAL_RANGE_PATTERN,
    ):
        for match in pattern.finditer(text):
            if not _overlaps_any(
                match.start(), match.end(), consumed
            ) and _NEGATED_RANGE_TAIL.match(text[match.end() :]):
                return PriceExtractionResult(
                    price=None,
                    operator=None,
                    strict_upper=False,
                    strict_lower=False,
                    modality="prohibited",
                    display_label=None,
                    source_span=match.group(0),
                    consumed_spans=tuple(consumed),
                    measurements=tuple(measurements),
                    entity_consumed_spans=tuple(sp for sp in consumed if sp not in size_spans),
                    is_ambiguous=True,
                    warning="Olumsuz fiyat aralığı çözümlenemedi; fiyat filtresi uygulanmadı.",
                )

    # Ignore spaced hyphen inside valid bounds like '1500 - 3000 TL' when flagging negative prices
    range_spans = [(m.start(), m.end()) for m in _RANGE_PRICE_PATTERN.finditer(text)]
    for neg_num_match in _NEGATIVE_PRICE_VALUE_PATTERN.finditer(text):
        if _overlaps_any(neg_num_match.start(), neg_num_match.end(), consumed):
            continue
        inside_valid_range = any(
            r_start <= neg_num_match.start() and neg_num_match.end() <= r_end
            for r_start, r_end in range_spans
        )
        if inside_valid_range:
            continue
        return PriceExtractionResult(
            price=None,
            operator=None,
            strict_upper=False,
            strict_lower=False,
            modality=modality,
            display_label=None,
            source_span=neg_num_match.group(0).strip(),
            consumed_spans=tuple(consumed),
            measurements=tuple(measurements),
            entity_consumed_spans=tuple(sp for sp in consumed if sp not in size_spans),
            conflict_message="Negatif fiyat sınırı geçerli değil.",
        )

    # 0. Spoken dual ranges ('üç dört bin arası', 'on iki on üç bin gibi', '30 bin 35 bin civarı')
    # and explicit minimum/maksimum pairs ('minimum 15 bin maksimum 25 bin arası')
    for mm_match in _MIN_MAX_EXPLICIT_PAIR_PATTERN.finditer(text):
        if _overlaps_any(mm_match.start(), mm_match.end(), consumed):
            continue
        has_tl_hint = bool(re.search(r"\b(?:tl|lira)\b", mm_match.group(0)))
        low_val, _ = _parse_price_atom(mm_match.group("low"), has_currency_hint=has_tl_hint)
        high_val, _ = _parse_price_atom(mm_match.group("high"), has_currency_hint=has_tl_hint)
        if low_val is not None and high_val is not None:
            min_bound = low_val if min_bound is None else max(min_bound, low_val)
            max_bound = high_val if max_bound is None else min(max_bound, high_val)
            if min_bound > max_bound:
                conflict_msg = (
                    f"Çelişkili fiyat aralığı: alt sınır ({_format_try_number(min_bound)} TL) "
                    f"üst sınırdan ({_format_try_number(max_bound)} TL) büyük olamaz."
                )
            consumed.append((mm_match.start(), mm_match.end()))
            matched_texts.append(mm_match.group(0))

    for spk_match in _SPOKEN_SHARED_MULT_RANGE_PATTERN.finditer(text):
        if _overlaps_any(spk_match.start(), spk_match.end(), consumed):
            continue
        word_chunks = _segment_turkish_word_numbers(spk_match.group("seq").split())
        if len(word_chunks) != 2:
            continue
        mult = (
            Decimal("1000000") if spk_match.group("mult").startswith("milyon") else Decimal("1000")
        )
        low_val = word_chunks[0][2] * mult
        high_val = word_chunks[1][2] * mult
        tail_low = spk_match.group("tail").lower()
        is_vague = (
            any(w in tail_low for w in ("civar", "gibi", "dolay", "falan", "filan"))
            or (high_val - low_val == Decimal("1000") and low_val <= Decimal("10000"))
            or bool(_HEDGE_LEAD_RE.search(text[: spk_match.start()]))
        )
        min_bound = low_val if min_bound is None else max(min_bound, low_val)
        max_bound = high_val if max_bound is None else min(max_bound, high_val)
        if is_vague:
            modality = "approximate"
        consumed.append((spk_match.start(), spk_match.end()))
        matched_texts.append(spk_match.group(0))

    for app_dual in _APPROX_DUAL_RANGE_PATTERN.finditer(text):
        if _overlaps_any(app_dual.start(), app_dual.end(), consumed):
            continue
        low_raw = app_dual.group("low").strip()
        high_raw = app_dual.group("high").strip()
        if re.match(r"^(?:bin|milyon|y[üu]z)\b", high_raw):
            continue
        if (
            not re.search(r"\d", low_raw)
            and not re.search(r"\d", high_raw)
            and _parse_turkish_word_number(f"{low_raw} {high_raw}".split()) is not None
        ):
            continue
        has_tl_hint = bool(re.search(r"\b(?:tl|lira)\b", app_dual.group(0)))
        low_val, low_bin = _parse_price_atom(low_raw, has_currency_hint=has_tl_hint)
        high_val, high_bin = _parse_price_atom(high_raw, has_currency_hint=has_tl_hint)
        if low_val is not None and high_val is not None:
            if (
                high_bin
                and not low_bin
                and low_val < Decimal("1000")
                and high_val >= Decimal("1000")
            ):
                low_val *= Decimal("1000")
            if low_val > high_val:
                continue
            min_bound = low_val if min_bound is None else max(min_bound, low_val)
            max_bound = high_val if max_bound is None else min(max_bound, high_val)
            modality = "approximate"
            consumed.append((app_dual.start(), app_dual.end()))
            matched_texts.append(app_dual.group(0))

    # 1. Explicit dual range(s) e.g. '1500-3000', '20-30 bin', 'yirmi bin otuz bin arası'
    for range_match in _RANGE_PRICE_PATTERN.finditer(text):
        if _overlaps_any(range_match.start(), range_match.end(), consumed):
            continue
        low_raw = (
            range_match.group("low1") or range_match.group("low2") or range_match.group("low3")
        )
        high_raw = (
            range_match.group("high1") or range_match.group("high2") or range_match.group("high3")
        )
        if low_raw is None or high_raw is None:
            continue
        has_tl_hint = bool(re.search(r"\b(?:tl|lira)\b", range_match.group(0)))
        low_val, low_bin = _parse_price_atom(low_raw, has_currency_hint=has_tl_hint)
        high_val, high_bin = _parse_price_atom(high_raw, has_currency_hint=has_tl_hint)
        if low_val is not None and high_val is not None:
            if (
                high_bin
                and not low_bin
                and low_val < Decimal("1000")
                and high_val >= Decimal("1000")
            ):
                low_val *= Decimal("1000")
            min_bound = low_val if min_bound is None else max(min_bound, low_val)
            max_bound = high_val if max_bound is None else min(max_bound, high_val)
            if min_bound > max_bound:
                conflict_msg = (
                    f"Çelişkili fiyat aralığı: alt sınır ({_format_try_number(min_bound)} TL) "
                    f"üst sınırdan ({_format_try_number(max_bound)} TL) büyük olamaz."
                )
            trailing_range = text[range_match.end() :]
            if _HEDGE_TRAIL_RE.match(trailing_range) or (
                range_match.group("low3") is not None
                and high_val - low_val == Decimal("1000")
                and low_val <= Decimal("10000")
            ):
                modality = "approximate"
            consumed.append((range_match.start(), range_match.end()))
            matched_texts.append(range_match.group(0))

    # 2a. Negative phrasing forming lower bound: '1500 altı da olmasın' => >= 1500
    for neg_lower in _DUAL_NEG_LOWER_PATTERN.finditer(text):
        if _overlaps_any(neg_lower.start(), neg_lower.end(), consumed):
            continue
        val, _ = _parse_price_atom(
            neg_lower.group(1),
            has_currency_hint=bool(re.search(r"\b(?:tl|lira)\b", neg_lower.group(0))),
        )
        if val is not None:
            if min_bound is None or val > min_bound:
                strict_lower = False
            min_bound = val if min_bound is None else max(min_bound, val)
            consumed.append((neg_lower.start(), neg_lower.end()))
            matched_texts.append(neg_lower.group(0))

    # 2b. Negative upper bound phrasing ('3500 den fazla olmasın', '40 binin üstüne çıkmasın')
    for neg_upper in _DUAL_NEG_UPPER_PATTERN.finditer(text):
        if _overlaps_any(neg_upper.start(), neg_upper.end(), consumed):
            continue
        val, _ = _parse_price_atom(
            neg_upper.group(1),
            has_currency_hint=bool(re.search(r"\b(?:tl|lira)\b", neg_upper.group(0))),
        )
        if val is not None:
            if max_bound is None or val < max_bound:
                strict_upper = False
            max_bound = val if max_bound is None else min(max_bound, val)
            consumed.append((neg_upper.start(), neg_upper.end()))
            matched_texts.append(neg_upper.group(0))

    # 3. Upper bounds ('3000 altı', '3 bini geçmesin', '4500 e kadar', '4000 bütçe')
    for upper in _UPPER_PRICE_PATTERN.finditer(text):
        if _overlaps_any(upper.start(), upper.end(), consumed):
            continue
        raw_val = (
            upper.group("val1")
            or upper.group("val2")
            or upper.group("val3")
            or upper.group("val4")
            or upper.group("val5")
        )
        if raw_val is None:
            continue
        val, _ = _parse_price_atom(
            raw_val,
            has_currency_hint=bool(re.search(r"\b(?:tl|lira|b[üu]t[çc]e)", upper.group(0))),
        )
        if val is None:
            continue
        op_token = upper.group("op1") or ""
        new_strict_upper = bool(
            op_token.startswith("alt")
            or re.search(r"\b(?:ucuz|az|d[üu][şs][üu]k|dusuk)\b", op_token)
        )
        is_budget_only = upper.group("val4") is not None or upper.group("val5") is not None
        hedge = _HEDGE_TRAIL_RE.match(text[upper.end() :])
        is_hedged = bool(hedge)
        if max_bound is None or val < max_bound:
            max_bound = val
            strict_upper = new_strict_upper
        elif val == max_bound:
            strict_upper = strict_upper or new_strict_upper
        if is_budget_only or is_hedged:
            modality = "approximate"
        end = upper.end() + (hedge.end() if hedge else 0)
        consumed.append((upper.start(), end))
        matched_texts.append(text[upper.start() : end])

    # 4. Lower bounds ('2000 üstü', 'en az 1500', '1500 den fazla', '20 binden yukarı')
    for lower in _LOWER_PRICE_PATTERN.finditer(text):
        if _overlaps_any(lower.start(), lower.end(), consumed):
            continue
        raw_val = lower.group("val1") or lower.group("val2") or lower.group("val3")
        if raw_val is None:
            continue
        val, _ = _parse_price_atom(
            raw_val,
            has_currency_hint=bool(re.search(r"\b(?:tl|lira)\b", lower.group(0))),
        )
        if val is None:
            continue
        op_token = lower.group("op1") or ""
        new_strict_lower = (
            op_token.startswith("üst")
            or op_token.startswith("ust")
            or op_token.startswith("üzeri")
            or op_token.startswith("uzeri")
            or "yüksek" in op_token
            or "yuksek" in op_token
            or "pahalı" in op_token
            or "pahali" in op_token
            or "fazla" in op_token
            or "yukarı" in op_token
            or "yukari" in op_token
        )
        if min_bound is None or val > min_bound:
            min_bound = val
            strict_lower = new_strict_lower
        elif val == min_bound:
            strict_lower = strict_lower or new_strict_lower
        hedge = _HEDGE_TRAIL_RE.match(text[lower.end() :])
        if hedge:
            modality = "approximate"
        end = lower.end() + (hedge.end() if hedge else 0)
        consumed.append((lower.start(), end))
        matched_texts.append(text[lower.start() : end])

    # 5. Approximate phrases ('3000 civarı', 'yaklaşık 20 bin') when no strict bounds matched
    if min_bound is None and max_bound is None:
        approx = _APPROX_PRICE_PATTERN.search(text)
        if approx and not _overlaps_any(approx.start(), approx.end(), consumed):
            raw_val = approx.group("val1") or approx.group("val2")
            val, _ = _parse_price_atom(raw_val) if raw_val else (None, False)
            if val is not None and val > Decimal("0"):
                min_bound = (val * Decimal("0.8")).quantize(Decimal("1"))
                max_bound = (val * Decimal("1.2")).quantize(Decimal("1"))
                modality = "approximate"
                consumed.append((approx.start(), approx.end()))
                matched_texts.append(approx.group(0))
                warning_msg = "Yaklaşık fiyat ifadesi ±%20 aralığa çevrildi."

    # 6. Fallback bare monetary mention ('15000 TL' without bound/negation/modifier) -> should-cap
    if min_bound is None and max_bound is None:
        for bare in _BARE_TL_BUDGET_PATTERN.finditer(text):
            if _overlaps_any(bare.start(), bare.end(), consumed):
                continue
            if re.search(r"\b(?:taksit|indirim|bor[çc]|kredi|fatura)\b", text):
                continue
            val, _ = _parse_price_atom(bare.group("val"), has_currency_hint=True)
            if val is not None and val > Decimal("0"):
                max_bound = val
                strict_upper = False
                modality = "approximate"
                consumed.append((bare.start(), bare.end()))
                matched_texts.append(bare.group(0))
                break

    entity_consumed = tuple(sp for sp in consumed if sp not in size_spans)
    price_spans = sorted(sp for sp in consumed if sp not in non_price_spans)
    has_price_or = any(
        re.fullmatch(r"\s*(?:veya|ya\s+da|yada|/)\s*", text[left[1] : right[0]])
        for left, right in pairwise(price_spans)
    ) or any(
        re.match(
            rf"^\s*(?:veya|ya\s+da|yada|/)\s*(?:{_PRICE_ATOM_REGEX}|en\s+(?:az|fazla|[çc]ok|cok)|minimum|maksimum)\b",
            text[sp[1] :],
        )
        or re.search(
            rf"(?:{_PRICE_ATOM_REGEX}|tl|lira|alt[ıi](?:nda)?|[üu]st[üu](?:nde)?|ge[çc]mesin|aras[ıi](?:nda)?)\s*(?:veya|ya\s+da|yada|/)\s*$",
            text[: sp[0]],
        )
        for sp in price_spans
    )
    if has_price_or:
        return PriceExtractionResult(
            price=None,
            operator=None,
            strict_upper=False,
            strict_lower=False,
            modality=modality,
            display_label=None,
            source_span=" | ".join(matched_texts),
            consumed_spans=tuple(consumed),
            measurements=tuple(measurements),
            entity_consumed_spans=entity_consumed,
            is_ambiguous=True,
            warning="Fiyat VEYA grubu tek aralığa çevrilemiyor; kesin fiyat uygulanmadı.",
        )
    effective_min = Decimal("0") if min_bound is None and max_bound is not None else min_bound

    if conflict_msg or (
        effective_min is not None
        and max_bound is not None
        and (
            effective_min > max_bound
            or (effective_min == max_bound and (strict_lower or strict_upper))
        )
    ):
        return PriceExtractionResult(
            price=None,
            operator=None,
            strict_upper=strict_upper,
            strict_lower=strict_lower,
            modality=modality,
            display_label=None,
            source_span=" | ".join(matched_texts),
            consumed_spans=tuple(consumed),
            measurements=tuple(measurements),
            entity_consumed_spans=entity_consumed,
            conflict_message=conflict_msg
            or (
                f"Çelişkili fiyat aralığı: alt sınır "
                f"({_format_try_number(min_bound or Decimal(0))} TL) "
                f"üst sınırdan ({_format_try_number(max_bound or Decimal(0))} TL) büyük olamaz."
            ),
        )

    if min_bound is None and max_bound is None:
        return PriceExtractionResult(
            price=None,
            operator=None,
            strict_upper=False,
            strict_lower=False,
            modality=modality,
            display_label=None,
            source_span=None,
            consumed_spans=tuple(consumed),
            measurements=tuple(measurements),
            entity_consumed_spans=entity_consumed,
        )

    if any(
        amount is not None
        and (amount > MAX_PRICE_AMOUNT or amount != amount.quantize(Decimal("0.01")))
        for amount in (effective_min, max_bound)
    ):
        return PriceExtractionResult(
            price=None,
            operator=None,
            strict_upper=False,
            strict_lower=False,
            modality=modality,
            display_label=None,
            source_span=None,
            consumed_spans=tuple(consumed),
            measurements=tuple(measurements),
            entity_consumed_spans=entity_consumed,
            warning="Fiyat 0–1 milyar TL ve en fazla iki ondalık basamak olmalı; uygulanmadı.",
        )
    price_obj = PriceValue(
        min_amount=effective_min,
        max_amount=max_bound,
        min_inclusive=True if min_bound is None else not strict_lower,
        max_inclusive=True if max_bound is None else not strict_upper,
    )
    if effective_min is not None and max_bound is not None:
        op: Literal["lte", "gte", "between"] = "between" if min_bound is not None else "lte"
        label = f"{_format_try_number(effective_min)}-{_format_try_number(max_bound)} TL"
    elif min_bound is not None:
        op = "gte"
        label = f"{_format_try_number(min_bound)}+ TL"
    else:
        raise ValueError("PriceExtractionResult must carry at least one bound")

    if modality == "approximate":
        label = f"~{label}"

    return PriceExtractionResult(
        price=price_obj,
        operator=op,
        strict_upper=strict_upper,
        strict_lower=strict_lower,
        modality=modality,
        display_label=label,
        source_span=" | ".join(matched_texts) if matched_texts else None,
        consumed_spans=tuple(consumed),
        measurements=tuple(measurements),
        entity_consumed_spans=entity_consumed,
        warning=warning_msg,
    )
