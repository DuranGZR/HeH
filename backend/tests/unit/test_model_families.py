"""Family boundaries must preserve size, numeric constraints, brand context and exclusions."""

import pytest

from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder


@pytest.mark.parametrize(
    "name", ["Huawei MateBook D16", "HUAWEI MATEBOOK D16", "huawei matebook d14"]
)
def test_matebook_family_and_identifier_form_one_model(name: str) -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse(f"{name} laptop 16 GB RAM en fazla 25000 TL")
        .intent
    )
    models = [c for c in intent.criteria if c.field == "model"]
    assert len(models) == 1 and models[0].value == name.lower().removeprefix("huawei ")
    assert all(c.field != "unparsed" for c in intent.criteria)
    assert any(c.field == "brand" and c.value == "huawei" for c in intent.criteria)
    assert any(c.field == "attribute" and c.unit == "GB" for c in intent.criteria)
    assert any(c.field == "price" for c in intent.criteria)
    assert (
        intent.normalized_query[models[0].span_start : models[0].span_end] == models[0].source_span
    )


@pytest.mark.parametrize("name", ["Nike Air Max", "NIKE AIR MAX", "nike air max"])
def test_air_max_is_not_split_and_does_not_absorb_shoe_size(name: str) -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter().parse(f"{name} siyah 42 numara spor ayakkabı").intent
    )
    assert [c.value for c in intent.criteria if c.field == "model"] == ["air max"]
    assert any(c.field == "size" and c.value == "42" for c in intent.criteria)
    assert not any(c.field in {"price", "unparsed"} for c in intent.criteria)


@pytest.mark.parametrize(
    "query,brand,model",
    [
        ("Nike Air Max olmasın 42 numara spor ayakkabı", "nike", "air max"),
        ("Huawei MateBook D16 olmasın laptop", "huawei", "matebook d16"),
    ],
)
def test_model_exclusion_does_not_exclude_the_entire_brand(
    query: str, brand: str, model: str
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert any(
        c.field == "model" and c.operator == "not_in" and c.value == (model,)
        for c in intent.criteria
    )
    assert any(
        c.field == "brand" and c.operator == "eq" and c.value == brand for c in intent.criteria
    )
    assert not any(c.field == "brand" and c.operator == "not_in" for c in intent.criteria)
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert not any(c.field == "model" for c in resolution.applied_filters)


def test_unanchored_family_does_not_invent_a_brand_or_model_link() -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse("Air Max 42 numara spor ayakkabı").intent
    assert not any(c.field in {"brand", "model"} for c in intent.criteria)
    assert any(c.field == "unparsed" and "air max" in str(c.value) for c in intent.criteria)


def test_model_and_numeric_protection_survive_budget_replacement() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Huawei MateBook D16 laptop en fazla 10000 TL, pardon 12000 TL 16 GB RAM")
        .intent
    )
    assert len(intent.replacements) == 1
    assert [c.value for c in intent.criteria if c.field == "model"] == ["matebook d16"]
    assert any(c.field == "attribute" and c.unit == "GB" for c in intent.criteria)


@pytest.mark.parametrize("query", ["Nike Air Max için kılıf", "Huawei MateBook D16 için kılıf"])
def test_family_detection_does_not_pretend_an_accessory_is_a_supported_product_route(
    query: str,
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert not any(c.field == "category" for c in resolution.applied_filters)
