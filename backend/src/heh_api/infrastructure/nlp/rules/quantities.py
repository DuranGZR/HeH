"""Keep technical bounds and their feature identity out of monetary constraints."""

import re
from decimal import Decimal
from typing import Literal

from heh_api.domain.search_intent import QuantityValue, SearchCriterionNode
from heh_api.infrastructure.nlp.rules.numbers import UnitMeasurement

_PREFIX = re.compile(r"\b(en\s+az|minimum|en\s+fazla|maksimum|en\s+[çc]ok)\s*$")
_SUFFIX = re.compile(
    r"^\s*(?:(?:ram|ssd|haf[ıi]za|batarya|pil|yenilemesi|yenileme\s+h[ıi]z[ıi])\s*)?"
    r"(?:(?:den|dan|ten|tan)\s*)?"
    r"(?P<comparison>[üu]st[üu](?:nde)?|[üu]zeri(?:nde)?|alt[ıi](?:nda)?|"
    r"az|fazla|a[şs]mas[ıi]n|ge[çc]mesin)\b"
)


def build_quantity_criterion(
    text: str, measurement: UnitMeasurement, *, criterion_id: str, category: str | None
) -> SearchCriterionNode | Literal["ambiguous"] | None:
    prefix = _PREFIX.search(text[: measurement.start])
    suffix = _SUFFIX.match(text[measurement.end :])
    if not prefix and not suffix:
        return None
    operator: Literal["gte", "lte"] = "gte"
    inclusive = True
    start, end = measurement.start, measurement.end
    if prefix:
        start = prefix.start()
        operator = "gte" if prefix.group(1) in {"en az", "minimum"} else "lte"
    if suffix:
        token = suffix.group("comparison")
        suffix_op: Literal["gte", "lte"] = (
            "lte" if re.match(r"alt|az|a[şs]|ge[çc]", token) else "gte"
        )
        if prefix and suffix_op != operator:
            return "ambiguous"
        operator = suffix_op
        inclusive = token in {"aşmasın", "asmasin", "geçmesin", "gecmesin"}
        end += suffix.end()
    after = text[measurement.end : measurement.end + 32]
    before = text[max(0, start - 16) : start]
    role = re.match(r"\s*(ram|ssd|depolama|haf[ıi]za)\b", after)
    if not role:
        role = re.search(r"\b(ram|ssd|depolama|haf[ıi]za)\s*$", before)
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
    if measurement.unit in {"gb", "tb", "mb"} and role:
        feature = "ram" if role.group(1) == "ram" else "storage"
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
        "ram": "RAM",
        "storage": "Depolama",
        "memory_capacity": "Bellek/kapasite",
    }
    amount_label = format(measurement.value.normalize(), "f").replace(".", ",")
    sign = ("≥" if inclusive else ">") if operator == "gte" else ("≤" if inclusive else "<")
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
