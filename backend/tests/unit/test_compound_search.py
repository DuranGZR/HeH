"""Complex requests must preserve comparisons, alternatives, exclusions and edit semantics."""

import json
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from heh_api.core.config import Settings
from heh_api.domain.search_intent import PriceValue, QuantityValue
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app

MONITOR_QUERY = (
    "knk ben bir monitor arıyorum samsung veya dell marka olsun fiyar aralığım "
    "5 bin ile 10 bin arası en az 120 hertz yenilemesi olsun ve beyaz renk olmasın"
)

_CHALLENGE = [
    json.loads(line)
    for line in (Path(__file__).resolve().parents[1] / "golden" / "compound.v1.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
]


@pytest.mark.parametrize("case", _CHALLENGE, ids=[case["id"] for case in _CHALLENGE])
def test_complex_multicategory_challenge_preserves_requested_meaning(case: dict[str, Any]) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(case["query"]).intent
    expected = case["expected"]
    assert intent.intent_type == expected["intent_type"]
    if expected["category"]:
        assert any(
            c.field == "category" and c.value == expected["category"] for c in intent.criteria
        )
    prices = [c.value for c in intent.criteria if isinstance(c.value, PriceValue)]
    if expected["price"]:
        assert len(prices) == 1
        assert (prices[0].min_amount, prices[0].max_amount) == tuple(
            map(Decimal, expected["price"])
        )
    quantities = {
        (c.value.amount, c.value.unit, c.operator, c.value.inclusive)
        for c in intent.criteria
        if isinstance(c.value, QuantityValue)
    }
    assert quantities == {
        (Decimal(v["amount"]), v["unit"], v["operator"], v["inclusive"])
        for v in expected["quantities"]
    }
    if expected["brand_or"]:
        assert any(
            c.field == "brand"
            and c.operator == "in"
            and isinstance(c.value, tuple)
            and set(c.value) == set(expected["brand_or"])
            for c in intent.criteria
        )
    if expected["excluded_color"]:
        assert any(
            c.field == "color"
            and c.operator == "not_in"
            and isinstance(c.value, tuple)
            and expected["excluded_color"] in c.value
            for c in intent.criteria
        )
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    # Meaning preservation and execution coverage are different acceptance checks.
    assert not any(item.operator == "not_in" for item in resolution.applied_filters)
    assert not any(item.criterion_id.startswith("unit-") for item in resolution.applied_filters)
    if expected["intent_type"] == "ambiguous":
        assert resolution.guidance is not None and resolution.guidance.state == "clarify"
        assert not resolution.applied_filters


def test_user_monitor_request_has_real_brand_or_without_faking_not_or_minimum_hz() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        response = client.post("/api/v1/search/parse", json={"text": MONITOR_QUERY})
        assert response.status_code == 200
        data = response.json()
        criteria = data["intent"]["criteria"]
        quantity = next(
            c for c in criteria if isinstance(c["value"], dict) and "amount" in c["value"]
        )
        assert quantity["operator"] == "gte"
        assert quantity["value"] == {
            "amount": "120",
            "unit": "hz",
            "feature": "refresh_rate",
            "inclusive": True,
        }
        price = next(c for c in criteria if c["field"] == "price")
        assert "120" not in price["source_span"]
        resolution = data["resolution"]
        params = parse_qs(urlparse(resolution["url"]).query)
        assert params == {"wc": ["103668"], "wb": ["794,104964"], "prc": ["5000-10000"]}
        assert {c["operator"] for c in resolution["unsupported"]} == {"gte", "not_in"}
        assert resolution["guidance"]["state"] == "partial"
        # Editing one OR option must preserve the quantitative constraint and exclusion.
        intent = data["intent"]
        brand = next(c for c in criteria if c["field"] == "brand")
        brand.update(operator="eq", value="dell", display_label="Dell")
        intent["logic_groups"] = [g for g in intent["logic_groups"] if g["operator"] != "any_of"]
        edited = client.post("/api/v1/search/resolve", json={"intent": intent})
        assert edited.status_code == 200
        assert quantity in edited.json()["intent"]["criteria"]
        assert parse_qs(urlparse(edited.json()["resolution"]["url"]).query)["wb"] == ["104964"]


@pytest.mark.parametrize(
    "phrase,amount,unit,operator,inclusive",
    [
        ("en az 120 hertz", "120", "hz", "gte", True),
        ("en az 120hertz", "120", "hz", "gte", True),
        ("en fazla 45desibel", "45", "db", "lte", True),
        ("en az 5000paskal", "5000", "pa", "gte", True),
        ("minimum yüz yirmi herz", "120", "hz", "gte", True),
        ("120 Hz üstü", "120", "hz", "gte", False),
        ("120 Hz altında", "120", "hz", "lte", False),
        ("120 Hz geçmesin", "120", "hz", "lte", True),
        ("en fazla 45 desibel", "45", "db", "lte", True),
        ("en az 5000 paskal", "5000", "pa", "gte", True),
        ("en az on iki saat", "12", "saat", "gte", True),
        ("en fazla bir buçuk kilogram", "1.5", "kg", "lte", True),
        ("en az 500 mililitre", "500", "ml", "gte", True),
        ("en az 48 megapiksel", "48", "mp", "gte", True),
        ("en fazla 30 santimetre", "30", "cm", "lte", True),
    ],
)
def test_technical_bounds_never_become_prices(
    phrase: str, amount: str, unit: str, operator: str, inclusive: bool
) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(f"monitör {phrase} 5000 ile 10000 TL arası")
    node = next(c for c in result.intent.criteria if isinstance(c.value, QuantityValue))
    assert isinstance(node.value, QuantityValue)
    assert node.value.amount == Decimal(amount)
    assert node.value.unit == unit and node.operator == operator
    assert node.value.inclusive is inclusive
    price = next(c.value for c in result.intent.criteria if isinstance(c.value, PriceValue))
    assert (price.min_amount, price.max_amount) == (Decimal(5000), Decimal(10000))
    assert result.intent.normalized_query[node.span_start : node.span_end] == node.source_span


def test_ram_and_storage_do_not_share_one_numeric_feature() -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(
        "Lenovo veya Asus laptop en az 16 GB RAM en az 512 GB SSD "
        "en fazla 1,5 kg 20000 ile 40000 TL arası beyaz olmasın"
    )
    values = [c.value for c in result.intent.criteria if isinstance(c.value, QuantityValue)]
    assert {(v.feature, v.amount, v.unit) for v in values} == {
        ("ram", Decimal(16), "gb"),
        ("storage", Decimal(512), "gb"),
        ("weight", Decimal("1.5"), "kg"),
    }
    assert result.intent.intent_type == "product_search"


@pytest.mark.parametrize(
    "bounds",
    [
        "en az 144 Hz en fazla 120 Hz",
        "120 Hz üstü en fazla 120 Hz",
        "en az 2 kg en fazla 500 gram",
        "en az 2 litre en fazla 500 ml",
    ],
)
def test_impossible_numeric_bounds_ask_for_clarification(bounds: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(f"monitör {bounds}").intent
    assert intent.intent_type == "ambiguous"
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"
    assert not resolution.applied_filters


@pytest.mark.parametrize("query", ["monitör en az 120 Hz olmasın", "monitör 120 Hz üstü olmasın"])
def test_negated_numeric_comparison_is_not_rewritten_as_exact_value_exclusion(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.intent_type == "ambiguous"
    assert not any(c.operator == "not_in" and c.id.startswith("unit-") for c in intent.criteria)
