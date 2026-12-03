"""Choices narrow scope explicitly; compatibility is not a product brand/model filter."""

import pytest
from fastapi.testclient import TestClient
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError
from scripts.nlp.meaning import MeaningError, from_intent, matches

from heh_api.core.config import Settings
from heh_api.domain.search_intent import SearchIntentV2
from heh_api.domain.search_scope import clarification_options, select_branch
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app


@pytest.mark.parametrize(
    "query",
    [
        "Samsung olursa beyaz, Dell olursa siyah monitör",
        "Samsung ise beyaz, Dell ise siyah monitör",
        "Samsung olmazsa Dell monitör",
        "Samsung siyah veya Dell beyaz monitör",
    ],
)
def test_one_choice_changes_only_one_branch_without_reparsing(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert len(clarification_options(intent)) == 2
    original = intent.model_dump_json()
    selected = select_branch(intent, "branch-1")
    assert selected.intent_type == "product_search"
    assert not selected.expression
    assert selected.raw_query == intent.raw_query
    assert any(c.field == "brand" and c.value == "dell" for c in selected.criteria)
    assert not any(c.value == "samsung" for c in selected.criteria)
    assert intent.model_dump_json() == original
    assert SearchIntentV2.model_validate_json(original) == intent
    with pytest.raises(ValueError):
        select_branch(intent, "branch-3")


def test_conditional_and_ordered_fallback_are_not_silently_declared_plain_or() -> None:
    conditional = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Samsung olursa beyaz, Dell olursa siyah monitör")
        .intent
    )
    assert conditional.intent_type == "ambiguous"
    with pytest.raises(MeaningError, match="user choice"):
        from_intent(conditional)
    assert [r.kind for r in conditional.relations] == ["conditional", "conditional"]
    fallback = RuleBasedQueryUnderstandingAdapter().parse("Samsung olmazsa Dell monitör").intent
    assert fallback.relations[0].kind == "fallback_to"
    assert fallback.intent_type == "ambiguous"
    assert fallback.relations[0].source_id != fallback.relations[0].target_id
    with pytest.raises(ValidationError):
        SearchIntentV2.model_validate({**fallback.model_dump(), "intent_type": "product_search"})


@pytest.mark.parametrize(
    "query,key,model",
    [
        ("iPhone 15 için kılıf", "telefon_kilifi", "iphone 15"),
        ("Apple iPhone 15 için şeffaf kılıf", "telefon_kilifi", "iphone 15"),
        ("Huawei MateBook D16 için kılıf", "laptop_kilifi", "matebook d16"),
        ("Apple Watch 9 için kordon", "saat_kordonu", "apple watch 9"),
    ],
)
def test_accessory_retains_compatibility_without_inventing_a_manufacturer(
    query: str, key: str, model: str
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.schema_version == "2.2.0"
    assert intent.relations[0].kind == "compatible_with"
    assert not any(c.field == "brand" for c in intent.criteria)
    meaning = from_intent(intent)
    product = {"category": key, "compatible_models": [model], "attribute": ["şeffaf"]}
    assert matches(meaning, product)
    assert not matches(meaning, {**product, "compatible_models": ["wrong-model"]})
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "partial"
    assert not resolution.applied_filters
    assert "wb=" not in resolution.url
    assert not any(c.field == "category" for c in resolution.applied_filters)


@pytest.mark.parametrize(
    "query",
    [
        "iPhone 15 için kılıf ama beyaz olmasın",
        "iPhone 15 için kılıf en fazla 1000 TL",
        "Samsung iPhone 15 için kılıf",
        "Samsung olursa beyaz, Dell olursa siyah monitör en az 120 Hz",
        "Samsung olmazsa Dell monitör beyaz olmasın",
    ],
)
def test_relation_grammar_cannot_swallow_extra_constraints(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert not intent.relations


def test_api_negotiation_choice_roundtrip_and_undo() -> None:
    query = "Samsung olursa beyaz, Dell olursa siyah monitör"
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        for version in ("2.0.0", "2.1.0"):
            old = client.post(
                "/api/v1/search/parse", json={"text": query, "intent_schema_version": version}
            ).json()
            assert old["intent"]["schema_version"] == "2.0.0"
            assert not old["resolution"]["applied_filters"]
        original = client.post(
            "/api/v1/search/parse", json={"text": query, "intent_schema_version": "2.2.0"}
        ).json()
        assert len(original["resolution"]["guidance"]["options"]) == 2
        selected = client.post(
            "/api/v1/search/resolve", json={"intent": original["intent"], "choice_id": "branch-1"}
        )
        assert selected.status_code == 200
        assert selected.json()["resolution"]["guidance"]["state"] != "clarify"
        assert not any(c["value"] == "samsung" for c in selected.json()["intent"]["criteria"])
        undo = client.post("/api/v1/search/resolve", json={"intent": original["intent"]})
        assert undo.json()["intent"] == original["intent"]
        assert undo.json()["resolution"]["guidance"]["state"] == "clarify"
        assert (
            client.post(
                "/api/v1/search/resolve",
                json={"intent": original["intent"], "choice_id": "branch-3"},
            ).status_code
            == 422
        )


@pytest.mark.parametrize(
    "query,field,value",
    [
        ("Samsung, pardon Dell monitör", "brand", "dell"),
        ("Samsung marka, pardon Dell marka monitör", "brand", "dell"),
        ("Siyah, pardon beyaz mont", "color", "beyaz"),
        ("iPhone 13, pardon iPhone 15 telefon", "model", "iphone 15"),
        ("M, pardon L beden mont", "size", "l"),
    ],
)
def test_explicit_same_slot_correction_does_not_keep_the_old_value(
    query: str, field: str, value: str
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert len(intent.replacements) == 1
    assert [c.value for c in intent.criteria if c.field == field] == [value]
    assert all(c.field != "unparsed" for c in intent.criteria)
    assert intent.intent_type == "product_search"


@given(old=st.sampled_from([8, 16, 32, 64]), new=st.sampled_from([8, 16, 32, 64]))
def test_memory_correction_preserves_the_role_and_does_not_become_money(old: int, new: int) -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse(f"{old} GB RAM, pardon {new} GB RAM laptop")
        .intent
    )
    assert len(intent.replacements) == 1
    assert not any(c.field == "price" for c in intent.criteria)
    assert matches(
        from_intent(intent), {"category": "laptop", "ram": {"amount": str(new), "unit": "gb"}}
    )


@pytest.mark.parametrize(
    "query",
    [
        "Samsung, pardon siyah monitör",
        "16 GB RAM, pardon 32 GB SSD laptop",
        "Siyah, pardon beyaz olmasın mont",
        "Samsung veya Dell, pardon LG monitör",
    ],
)
def test_unsafe_slot_scope_stays_unresolved(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert not intent.replacements
    assert intent.intent_type == "ambiguous"


@pytest.mark.parametrize(
    "query",
    ["Huawei MateBook D16 laptop en az 16 GB RAM", "Nike Air Max siyah 42 numara spor ayakkabı"],
)
def test_explicit_role_annotations_do_not_change_the_provider_plan(query: str) -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        legacy = client.post("/api/v1/search/parse", json={"text": query}).json()
        modern = client.post(
            "/api/v1/search/parse", json={"text": query, "intent_schema_version": "2.2.0"}
        ).json()
    assert modern["intent"]["schema_version"] == "2.2.0"
    assert any(r["kind"] == "model_of" for r in modern["intent"]["relations"])
    assert modern["resolution"] == legacy["resolution"]


def test_client_supplied_conflicting_categories_cannot_bypass_clarification() -> None:
    intent = SearchIntentV2.model_validate(
        {
            "raw_query": "laptop monitör",
            "normalized_query": "laptop monitör",
            "criteria": [
                {
                    "id": key,
                    "field": "category",
                    "operator": "eq",
                    "value": key,
                    "display_label": key,
                }
                for key in ("laptop", "monitor")
            ],
        }
    )
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"
    assert not resolution.applied_filters
