"""Equivalent Turkish surface forms must preserve meaning, spans, and exclusion safety."""

import unicodedata
from typing import Any

import pytest

from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter


def meaning(query: str) -> list[tuple[str, str, str]]:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    rows = []
    for node in intent.criteria:
        if node.span_start is not None and node.span_end is not None:
            assert intent.normalized_query[node.span_start : node.span_end] == node.source_span
        value: Any = node.model_dump(mode="json")["value"]
        rows.append((node.field, node.operator, str(value)))
    return sorted(rows)


@pytest.mark.parametrize(
    "query",
    [
        "en fazla 3000 TL siyah erkek mont",
        "Sony veya JBL bluetooth kulaklık",
        "Nike olmasın spor ayakkabı",
        "iPhone 15 Pro beyaz cep telefonu",
    ],
)
@pytest.mark.parametrize("variation", ["turkish_upper", "nfd", "whitespace", "filler"])
def test_surface_variation_preserves_the_same_criteria(query: str, variation: str) -> None:
    variants = {
        "turkish_upper": query.translate(str.maketrans("iı", "İI")).upper(),
        "nfd": unicodedata.normalize("NFD", query),
        "whitespace": "  " + "\t\n".join(query.split()) + "  ",
        "filler": f"bana bir tane {query} lütfen",
    }
    assert meaning(variants[variation]) == meaning(query)


@pytest.mark.parametrize("amount", ["3.000 TL", "üç bin lira", "3000 TL"])
def test_equivalent_currency_spellings_preserve_inclusive_bound(amount: str) -> None:
    assert meaning(f"en fazla {amount} erkek mont") == meaning("en fazla 3000 TL erkek mont")


def test_and_ordering_preserves_values_without_changing_negation_scope() -> None:
    assert meaning("en fazla 3000 TL siyah erkek mont") == meaning(
        "siyah erkek mont en fazla 3000 TL"
    )
    assert meaning("Nike olmasın ama Adidas olsun spor ayakkabı") == meaning(
        "Adidas olsun spor ayakkabı ama Nike olmasın"
    )
