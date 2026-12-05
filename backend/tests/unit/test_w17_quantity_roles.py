"""Explicit physical roles must survive parsing, source spans and provider resolution."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from scripts.nlp.meaning import from_intent, matches

from heh_api.core.config import Settings
from heh_api.domain.search_intent import PriceValue, QuantityValue
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app


@pytest.mark.parametrize(
    "query,feature,amount,unit,operator,inclusive",
    [
        ("En az 9 kilo kapasiteli çamaşır makinesi", "capacity", "9", "kg", "gte", True),
        ("Yıkama kapasitesi en az 9 kg çamaşır makinesi", "capacity", "9", "kg", "gte", True),
        ("Kapasitesi 9 kg çamaşır makinesi", "capacity", "9", "kg", "eq", True),
        ("Ağırlığı en fazla 2 kg laptop", "weight", "2", "kg", "lte", True),
        ("Derinliği 60 santimi geçmeyen çamaşır makinesi", "depth", "60", "cm", "lte", True),
        ("Derinliği en fazla 60 cm çamaşır makinesi", "depth", "60", "cm", "lte", True),
        ("En fazla derinliği 60 cm çamaşır makinesi", "depth", "60", "cm", "lte", True),
        ("En fazla 60 cm derinliğinde çamaşır makinesi", "depth", "60", "cm", "lte", True),
        ("Çapı 28 cm olan tava", "diameter", "28", "cm", "eq", True),
        ("28 santim çapında tava", "diameter", "28", "cm", "eq", True),
        ("En az 28 cm çapında tava", "diameter", "28", "cm", "gte", True),
        ("Genişliği 60 cm altında monitör", "width", "60", "cm", "lte", False),
        ("Yüksekliği 400 mm monitör", "height", "400", "mm", "eq", True),
        ("Uzunluğu en fazla 2 cm kablo", "length", "2", "cm", "lte", True),
    ],
)
def test_explicit_quantity_role_and_source_are_preserved(
    query: str, feature: str, amount: str, unit: str, operator: str, inclusive: bool
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    quantities = [c for c in intent.criteria if isinstance(c.value, QuantityValue)]
    assert len(quantities) == 1
    node = quantities[0]
    assert isinstance(node.value, QuantityValue)
    assert (node.value.feature, node.value.amount, node.value.unit) == (
        feature,
        Decimal(amount),
        unit,
    )
    assert (node.operator, node.value.inclusive) == (operator, inclusive)
    assert intent.normalized_query[node.span_start : node.span_end] == node.source_span
    assert not any(c.field == "price" for c in intent.criteria)
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    projected = resolution.query_only if operator == "eq" else resolution.unsupported
    assert any(c.criterion_id == node.id for c in projected)
    assert not any(c.criterion_id == node.id for c in resolution.applied_filters)


def test_capacity_and_product_weight_have_separate_bounds() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("En az 9 kg kapasiteli en fazla 5 kg ağırlığında çamaşır makinesi")
        .intent
    )
    assert intent.intent_type == "product_search"
    assert {
        (c.value.feature, c.operator) for c in intent.criteria if isinstance(c.value, QuantityValue)
    } == {("capacity", "gte"), ("weight", "lte")}


@pytest.mark.parametrize(
    "query",
    [
        "Derinliği en az 60 cm derinliği en fazla 500 mm monitör",
        "Çapı 28 cm çapı en fazla 270 mm tava",
        "En az 9 kg kapasiteli en fazla 8000 gram kapasiteli çamaşır makinesi",
    ],
)
def test_bounds_on_the_same_physical_role_detect_real_contradictions(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"
    assert not resolution.applied_filters


@pytest.mark.parametrize(
    "query",
    [
        "Çapı en az 16 GB laptop",
        "Derinliği 3 kg monitör",
        "En az 9 kg kapasiteli olmasın çamaşır makinesi",
        "Çapı 28 cm genişliğinde tava",
        "Çapı 28 cm civarı tava",
        "Yaklaşık çapı 28 cm tava",
    ],
)
def test_invalid_or_negated_role_does_not_become_a_positive_constraint(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"
    assert not resolution.applied_filters


def test_exact_diameter_means_diameter_and_not_depth() -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse("Çapı 28 cm olan tava").intent
    quantity = next(c for c in intent.criteria if isinstance(c.value, QuantityValue))
    quantity_only = intent.model_copy(update={"criteria": (quantity,), "logic_groups": ()})
    meaning = from_intent(quantity_only)
    assert matches(meaning, {"diameter": {"amount": 28, "unit": "cm"}})
    assert not matches(meaning, {"diameter": {"amount": 24, "unit": "cm"}})
    for edit in (False, True):
        resolution = TrendyolURLBuilder().build_resolution(
            intent, load_mapping_snapshot(), rebuild_query_from_criteria=edit
        )
        assert "28 cm" in (resolution.search_text or "")
        assert "çapı" in (resolution.search_text or "")
        assert any(c.criterion_id == quantity.id for c in resolution.query_only)
        assert not resolution.applied_filters


def test_adjacent_spoken_dimension_does_not_attach_to_the_previous_number() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Monitör genişliği 60 cm yüksekliği kırk cm")
        .intent
    )
    assert intent.intent_type == "product_search"
    assert {
        (c.value.feature, c.value.amount)
        for c in intent.criteria
        if isinstance(c.value, QuantityValue)
    } == {("width", Decimal(60)), ("height", Decimal(40))}


def test_quantity_roles_roundtrip_without_becoming_price_or_provider_filters() -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        result = client.post(
            "/api/v1/search/parse",
            json={"text": "Monitör genişliği en fazla 60 cm yüksekliği 40 cm 5000 TL geçmesin"},
        )
        assert result.status_code == 200
        original = result.json()
        edited = client.post("/api/v1/search/resolve", json={"intent": original["intent"]})
        assert edited.status_code == 200
        assert edited.json()["intent"] == original["intent"]
        parsed = RuleBasedQueryUnderstandingAdapter().parse(original["intent"]["raw_query"]).intent
        assert {c.value.feature for c in parsed.criteria if isinstance(c.value, QuantityValue)} == {
            "width",
            "height",
        }
        price = next(c.value for c in parsed.criteria if isinstance(c.value, PriceValue))
        assert price.max_amount == Decimal(5000)
        assert all(
            c["field"] != "attribute" for c in edited.json()["resolution"]["applied_filters"]
        )
