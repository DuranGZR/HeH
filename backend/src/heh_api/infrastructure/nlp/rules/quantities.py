"""Keep technical bounds and their feature identity out of monetary constraints."""

import re
from decimal import Decimal
from typing import Literal

from heh_api.domain.search_intent import QuantityValue, SearchCriterionNode
from heh_api.infrastructure.nlp.rules.number_words import WORD_ONES, WORD_TENS
from heh_api.infrastructure.nlp.rules.numbers import UnitMeasurement
from heh_api.infrastructure.nlp.rules.units import UNIT_ALIAS_PATTERN

_PREFIX = re.compile(r"\b(en\s+az|minimum|en\s+fazla|maksimum|en\s+[çc]ok)\s*$")
_SUFFIX = re.compile(
    r"^\s*(?:(?:ram|ssd|haf[ıi]za|batarya|pil|yenilemesi|yenileme\s+h[ıi]z[ıi])\s*)?"
    r"(?:(?:den|dan|ten|tan)\s*)?"
    r"(?P<comparison>[üu]st[üu](?:nde)?|[üu]zeri(?:nde)?|alt[ıi](?:nda)?|"
    r"az|fazla|a[şs]mas[ıi]n|ge[çc]mesin|a[şs]mayan|ge[çc]meyen)\b"
)
_ROLE_PATTERNS = {
    "capacity": r"(?:(?:yıkama|taşıma)\s+)?(?:kapasite(?:si|sinde)?|kapasiteli)",
    "weight": r"ağırl(?:ık|ığı|ığında)",
    "diameter": r"çap(?:ı|ında|lı)?",
    "depth": r"derinli(?:k|ği|ğinde)",
    "width": r"genişli(?:k|ği|ğinde)",
    "height": r"yüksekli(?:k|ği|ğinde)",
    "length": r"uzunlu(?:k|ğu|ğunda)",
    "ram": r"ram",
    "storage": r"ssd|depolama|haf[ıi]za",
}
_ROLE_PATTERN = "|".join(f"(?P<{feature}>{pattern})" for feature, pattern in _ROLE_PATTERNS.items())
_ROLE_BEFORE = re.compile(rf"\b(?:{_ROLE_PATTERN})\s*$")
_ROLE_AFTER = re.compile(rf"^\s*(?:{_ROLE_PATTERN})\b")
_NEXT_MEASUREMENT = re.compile(
    rf"^\s*(?:\d|(?:{'|'.join((*WORD_ONES, *WORD_TENS))}|yüz|bin)\b|"
    r"en\s+(?:az|fazla|çok)\b|minimum\b|maksimum\b)"
)
_UNIT_END = re.compile(rf"\b(?:{UNIT_ALIAS_PATTERN})\s*$")
_SUFFIX_ROLE_END = re.compile(r"(?:kapasiteli|ında|ğinde|ğunda)$")
_APPROXIMATE_BEFORE = re.compile(r"\b(?:yaklaşık|aşağı\s+yukarı)\s*$")
_APPROXIMATE_AFTER = re.compile(r"^\s*(?:civarı|civarında|dolaylarında|yaklaşık)\b")
_ROLE_UNITS = {
    "capacity": {"kg", "g", "l", "ml", "gb", "tb", "mb"},
    "weight": {"kg", "g"},
    "diameter": {"cm", "mm", "inç"},
    "depth": {"cm", "mm", "inç"},
    "width": {"cm", "mm", "inç"},
    "height": {"cm", "mm", "inç"},
    "length": {"cm", "mm", "inç"},
    "ram": {"gb", "tb", "mb"},
    "storage": {"gb", "tb", "mb"},
}


def build_quantity_criterion(
    text: str, measurement: UnitMeasurement, *, criterion_id: str, category: str | None
) -> SearchCriterionNode | Literal["ambiguous"] | None:
    before_role = _ROLE_BEFORE.search(text[: measurement.start])
    prefix = _PREFIX.search(text[: before_role.start() if before_role else measurement.start])
    if before_role is None and prefix is not None:
        before_role = _ROLE_BEFORE.search(text[: prefix.start()])
    if (
        before_role
        and _UNIT_END.search(text[: before_role.start()])
        and (
            before_role.lastgroup in {"ram", "storage"}
            or _SUFFIX_ROLE_END.search(before_role.group().strip())
        )
    ):
        before_role = None
    after_role = _ROLE_AFTER.match(text[measurement.end :])
    if (
        after_role
        and after_role.lastgroup not in {"ram", "storage"}
        and not _SUFFIX_ROLE_END.search(after_role.group().strip())
        and _NEXT_MEASUREMENT.match(text[measurement.end + after_role.end() :])
    ):
        after_role = None
    suffix_start = measurement.end + (after_role.end() if after_role else 0)
    suffix = _SUFFIX.match(text[suffix_start:])
    roles = {m.lastgroup for m in (before_role, after_role) if m is not None}
    if len(roles) > 1:
        return "ambiguous"
    explicit_role = next(iter(roles), None)
    if explicit_role and measurement.unit not in _ROLE_UNITS[explicit_role]:
        return "ambiguous"
    exact_physical = explicit_role is not None and measurement.unit not in {"gb", "tb", "mb"}
    if not prefix and not suffix and not exact_physical:
        return None
    operator: Literal["gte", "lte", "eq"] = "eq" if not prefix and not suffix else "gte"
    inclusive = True
    start, end = measurement.start, measurement.end
    if prefix:
        start = prefix.start()
        operator = "gte" if prefix.group(1) in {"en az", "minimum"} else "lte"
    if before_role:
        start = min(start, before_role.start())
    if after_role:
        end = suffix_start
    if suffix:
        token = suffix.group("comparison")
        suffix_op: Literal["gte", "lte"] = (
            "lte" if re.match(r"alt|az|a[şs]|ge[çc]", token) else "gte"
        )
        if prefix and suffix_op != operator:
            return "ambiguous"
        operator = suffix_op
        inclusive = token in {
            "aşmasın",
            "asmasin",
            "geçmesin",
            "gecmesin",
            "aşmayan",
            "asmayan",
            "geçmeyen",
            "gecmeyen",
        }
        end = suffix_start + suffix.end()
    if exact_physical and (
        _APPROXIMATE_BEFORE.search(text[:start]) or _APPROXIMATE_AFTER.match(text[end:])
    ):
        return "ambiguous"
    after = text[measurement.end : measurement.end + 32]
    features = {
        "hz": "refresh_rate" if category == "monitor" or "yenile" in after else "frequency",
        "kg": "weight",
        "g": "weight",
        "mah": "battery_capacity",
        "db": "noise" if category == "robot_supurge" or "gürültü" in text else "sound_level",
        "pa": "suction_pressure" if category == "robot_supurge" else "pressure",
        "w": "power",
        "saat": "duration",
        "mp": "resolution",
        "l": "capacity",
        "ml": "capacity",
        "inç": "screen_size"
        if category in {"monitor", "laptop", "tablet", "cep_telefonu"}
        else "length",
        "cm": "length",
        "mm": "length",
    }
    feature = features.get(measurement.unit, "memory_capacity")
    if explicit_role:
        feature = explicit_role
        if feature == "capacity" and measurement.unit in {"gb", "tb", "mb"}:
            feature = "memory_capacity"
    value = QuantityValue.model_validate(
        {
            "amount": measurement.value,
            "unit": measurement.unit,
            "feature": feature,
            "inclusive": inclusive,
        }
    )
    labels = {
        "refresh_rate": "Yenileme hızı",
        "frequency": "Frekans",
        "weight": "Ağırlık",
        "battery_capacity": "Batarya",
        "noise": "Gürültü",
        "sound_level": "Ses seviyesi",
        "pressure": "Basınç",
        "suction_pressure": "Emiş gücü",
        "power": "Güç",
        "duration": "Süre",
        "resolution": "Çözünürlük",
        "capacity": "Kapasite",
        "screen_size": "Ekran",
        "length": "Uzunluk",
        "diameter": "Çap",
        "depth": "Derinlik",
        "width": "Genişlik",
        "height": "Yükseklik",
        "ram": "RAM",
        "storage": "Depolama",
        "memory_capacity": "Bellek/kapasite",
    }
    amount_label = format(measurement.value.normalize(), "f").replace(".", ",")
    if operator == "eq":
        sign = "="
    elif operator == "gte":
        sign = "≥" if inclusive else ">"
    else:
        sign = "≤" if inclusive else "<"
    return SearchCriterionNode(
        id=criterion_id,
        field="attribute",
        operator=operator,
        value=value,
        display_label=f"{labels[feature]}: {sign} {amount_label} {measurement.unit}",
        source_span=text[start:end],
        span_start=start,
        span_end=end,
        unit=measurement.unit,
    )


def has_contradictory_quantity_bounds(criteria: list[SearchCriterionNode]) -> bool:
    bounds: dict[tuple[str, str], tuple[Decimal | None, bool, Decimal | None, bool]] = {}
    conversions = {"kg": ("g", 1000), "l": ("ml", 1000), "cm": ("mm", 10)}
    for node in criteria:
        value = node.value
        if not isinstance(value, QuantityValue) or not node.required:
            continue
        unit, factor = conversions.get(value.unit, (value.unit, 1))
        amount = value.amount * factor
        key = (value.feature, unit)
        lower, lower_inc, upper, upper_inc = bounds.get(key, (None, True, None, True))
        if node.operator in {"gte", "eq"}:
            if lower is None or amount > lower:
                lower, lower_inc = amount, value.inclusive
            elif amount == lower:
                lower_inc = lower_inc and value.inclusive
        if node.operator in {"lte", "eq"}:
            if upper is None or amount < upper:
                upper, upper_inc = amount, value.inclusive
            elif amount == upper:
                upper_inc = upper_inc and value.inclusive
        if (
            lower is not None
            and upper is not None
            and (lower > upper or (lower == upper and not (lower_inc and upper_inc)))
        ):
            return True
        bounds[key] = lower, lower_inc, upper, upper_inc
    return False
