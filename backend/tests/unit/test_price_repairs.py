"""A correction changes one monetary bound, never whichever number happens to be last."""

import copy
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError
from scripts.nlp.meaning import from_intent, matches

from heh_api.core.config import Settings
from heh_api.domain.search_intent import PriceValue, SearchIntentV2
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.main import create_app


@pytest.mark.parametrize(
    "query,operator,inclusive",
    [
        ("En fazla 10000 TL, pardon 12000 TL laptop", "lte", True),
        ("10000 TL altı, pardon 12000 TL laptop", "lte", False),
        ("En az 10000 TL, pardon 12000 TL laptop", "gte", True),
        ("10000 TL üstü, pardon 12000 TL laptop", "gte", False),
        ("En fazla on bin lira, pardon on iki bin lira laptop", "lte", True),
        ("En fazla 10.000 TL, demek istedim 12.000 TL laptop", "lte", True),
        ("En fazla 1.000,50 TL, pardon 1.200,75 TL laptop", "lte", True),
    ],
)
def test_repair_inherits_comparison_direction_and_decimal_boundaries(
    query: str, operator: str, inclusive: bool
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.intent_type == "product_search"
    assert len(intent.replacements) == 1
    event = intent.replacements[0]
    price = next(c for c in intent.criteria if c.field == "price")
    assert isinstance(price.value, PriceValue)
    expected = Decimal("1200.75") if "1.200,75" in query else Decimal(12000)
    assert price.operator == operator
    assert (price.value.max_amount if operator == "lte" else price.value.min_amount) == expected
    assert (
        price.value.max_inclusive if operator == "lte" else price.value.min_inclusive
    ) is inclusive
    assert event.previous.id not in {c.id for c in intent.criteria}
    assert all(c.field != "unparsed" for c in intent.criteria)
    assert SearchIntentV2.model_validate_json(intent.model_dump_json()) == intent
    meaning = from_intent(intent)
    assert matches(meaning, {"category": "laptop", "price": str(expected)}) is inclusive
    near = expected - Decimal("0.01") if operator == "lte" else expected + Decimal("0.01")
    assert matches(meaning, {"category": "laptop", "price": str(near)})


def test_spoken_budget_keeps_its_preference_modality() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Laptop için bütçem on bin, pardon on iki bin lira")
        .intent
    )
    assert len(intent.replacements) == 1
    price = next(c for c in intent.criteria if c.field == "price")
    assert isinstance(price.value, PriceValue) and price.value.max_amount == Decimal(12000)
    assert not price.required and price.modality == "should"
    assert intent.replacements[0].previous.modality == "should"


@pytest.mark.parametrize(
    "query",
    [
        "En fazla 10000 TL, pardon 16 GB RAM laptop",
        "En fazla 10000 TL, pardon 12000 laptop",
        "En fazla 10000 TL, pardon en az 12000 TL laptop",
        "5000 ile 10000 TL arası, pardon 12000 TL laptop",
        "10000 TL altı, pardon 0 TL laptop",
        "En fazla 10000 TL, pardon -12000 TL laptop",
        "En fazla 10000 TL, pardon 12000 TL olmasın laptop",
        "En fazla 10000 TL, pardon 12000 TL değil laptop",
        "En fazla 10000 TL, pardon 12000 TL olmayan laptop",
        "En fazla 10000 TL, pardon 12000 TL dışında laptop",
        "En fazla 10000 TL, pardon 12000 TL istenmiyor laptop",
        "En fazla 10000 TL, pardon 12000 TL pardon 15000 TL laptop",
        "En fazla 10000 TL, pardon 12000 TL ve 20000 TL laptop",
        "En fazla 10000 TL RAM 16 GB, pardon 12000 TL laptop",
        "En fazla 10000 TL yok 12000 TL laptop",
        "En fazla 10000 TL daha doğrusu 12000 TL laptop",
    ],
)
def test_unresolved_or_invalid_corrections_remain_blocked(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert not intent.replacements
    assert intent.intent_type == "ambiguous"


@given(
    old=st.integers(min_value=1, max_value=100000), new=st.integers(min_value=1, max_value=100000)
)
def test_repair_never_intersects_old_and_new_budgets(old: int, new: int) -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse(f"En fazla {old} TL, pardon {new} TL laptop")
        .intent
    )
    prices = [c for c in intent.criteria if c.field == "price"]
    assert len(prices) == len(intent.replacements) == 1
    assert isinstance(prices[0].value, PriceValue)
    assert prices[0].value.max_amount == new
    assert isinstance(intent.replacements[0].previous.value, PriceValue)
    assert intent.replacements[0].previous.value.max_amount == old


def test_other_measurements_negations_and_entities_survive_repair() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Samsung olmasın siyah laptop en fazla 10000 TL, pardon 12000 TL 16 GB RAM")
        .intent
    )
    assert len(intent.replacements) == 1
    assert any(
        c.field == "brand" and c.operator == "not_in" and c.value == ("samsung",)
        for c in intent.criteria
    )
    assert any(c.field == "color" and c.value == "siyah" for c in intent.criteria)
    assert any(c.unit == "GB" and c.field == "attribute" for c in intent.criteria)


def test_api_keeps_raw_text_and_trace_but_never_searches_for_the_retracted_budget() -> None:
    query = "En fazla 10000 TL, pardon 12000 TL laptop"
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        parsed = client.post("/api/v1/search/parse", json={"text": query}).json()
        resolved = client.post("/api/v1/search/resolve", json={"intent": parsed["intent"]})
    assert resolved.status_code == 200
    assert parsed["intent"]["raw_query"] == query
    assert parsed["intent"]["schema_version"] == "2.0.0"
    assert resolved.json()["intent"] == parsed["intent"]
    for response in (parsed, resolved.json()):
        resolution = response["resolution"]
        assert resolution["guidance"]["state"] != "clarify"
        params = parse_qs(urlparse(resolution["url"]).query)
        assert "10000" not in str(params)
        assert "pardon" not in str(params)
        for price in (c for c in resolution["applied_filters"] if c["field"] == "price"):
            assert "12000" in price["url_value"]


@pytest.mark.parametrize(
    "kind", ["missing_target", "active_previous", "span", "marker", "field", "modality"]
)
def test_bad_trace_cannot_enter_history_or_resolve(kind: str) -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("En fazla 10000 TL, pardon 12000 TL laptop")
        .intent
    )
    data = copy.deepcopy(intent.model_dump(mode="json"))
    event = data["replacements"][0]
    if kind == "missing_target":
        event["replacement_id"] = "absent"
    elif kind == "active_previous":
        event["previous"]["id"] = "price-1"
    elif kind == "span":
        event["previous"]["span_end"] = 999
    elif kind == "marker":
        event["marker_start"] += 1
    elif kind == "field":
        event["replacement_id"] = "cat-1"
    else:
        event["previous"]["modality"] = "should"
    with pytest.raises(ValidationError):
        SearchIntentV2.model_validate(data)
