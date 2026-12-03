"""Versioned scope must survive the API without turning paired alternatives into a cross product."""

import copy
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from scripts.nlp.meaning import from_intent, matches

from heh_api.core.config import Settings
from heh_api.domain.search_intent import SearchExpression, SearchIntentV2
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.main import create_app


def document() -> dict[str, object]:
    return {
        "schema_version": "2.1.0",
        "raw_query": "32 GB RAM olmasın laptop",
        "normalized_query": "32 gb ram olmasın laptop",
        "criteria": [
            {
                "id": "ram",
                "field": "attribute",
                "operator": "eq",
                "display_label": "32 GB RAM",
                "value": {"amount": "32", "unit": "gb", "feature": "ram"},
            },
        ],
        "expression": {
            "operator": "not",
            "children": [{"operator": "criterion", "criterion_id": "ram"}],
        },
    }


def test_recursive_not_preserves_the_typed_quantity_and_roundtrips() -> None:
    intent = SearchIntentV2.model_validate(document())
    assert SearchIntentV2.model_validate_json(intent.model_dump_json()) == intent
    meaning = from_intent(intent)
    assert matches(meaning, {"ram": {"amount": "16", "unit": "gb"}})
    assert not matches(meaning, {"ram": {"amount": Decimal(32), "unit": "gb"}})


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": "2.0.0"},
        {"schema_version": "3.0.0"},
        {"expression": None},
        {"expression": {"operator": "criterion", "criterion_id": "absent"}},
        {"logic_groups": [{"operator": "all_of", "criterion_ids": ["ram"]}]},
        {"criteria": []},
    ],
)
def test_ambiguous_versions_or_references_are_rejected(change: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        SearchIntentV2.model_validate({**document(), **change})


@pytest.mark.parametrize(
    "expression",
    [
        {"operator": "all_of", "children": []},
        {"operator": "not", "children": []},
        {
            "operator": "criterion",
            "criterion_id": "ram",
            "children": [{"operator": "criterion", "criterion_id": "ram"}],
        },
        {
            "operator": "any_of",
            "criterion_id": "ram",
            "children": [{"operator": "criterion", "criterion_id": "ram"}],
        },
    ],
)
def test_invalid_expression_shapes_fail_closed(expression: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        SearchExpression.model_validate(expression)


def test_unreferenced_criteria_soft_negation_and_excessive_trees_are_rejected() -> None:
    data = document()
    criteria = data["criteria"]
    assert isinstance(criteria, list)
    extra = {
        "id": "extra",
        "field": "color",
        "operator": "eq",
        "value": "beyaz",
        "display_label": "Beyaz",
    }
    with pytest.raises(ValidationError, match="every criterion"):
        SearchIntentV2.model_validate({**data, "criteria": [*criteria, extra]})
    soft = copy.deepcopy(criteria)
    soft[0]["required"] = False
    with pytest.raises(ValidationError, match="Soft preferences"):
        SearchIntentV2.model_validate({**data, "criteria": soft})
    node: dict[str, object] = {"operator": "criterion", "criterion_id": "ram"}
    for _ in range(9):
        node = {"operator": "not", "children": [node]}
    with pytest.raises(ValidationError, match="limits"):
        SearchExpression.model_validate(node)
    wide = {
        "operator": "all_of",
        "children": [
            {
                "operator": "all_of",
                "children": [{"operator": "criterion", "criterion_id": "ram"}] * 32,
            }
        ]
        * 4,
    }
    with pytest.raises(ValidationError, match="limits"):
        SearchExpression.model_validate(wide)


@pytest.mark.parametrize("connector", ["veya", "ya da", "yada", "/"])
def test_paired_branches_select_two_products_not_the_cross_product(connector: str) -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse(f"Samsung siyah {connector} Dell beyaz monitör")
        .intent
    )
    assert intent.schema_version == "2.1.0"
    meaning = from_intent(intent)
    products = [
        {"category": "monitor", "brand": brand, "color": color}
        for brand in ("samsung", "dell")
        for color in ("siyah", "beyaz")
    ]
    assert [matches(meaning, product) for product in products] == [True, False, False, True]
    assert not intent.logic_groups
    for c in intent.criteria:
        assert intent.normalized_query[c.span_start : c.span_end] == c.source_span


@pytest.mark.parametrize(
    "query",
    [
        "Siyah Samsung veya beyaz Dell monitör",
        "Samsung siyah veya Dell beyaz veya Lenovo gri monitör",
        "Samsung siyah veya Dell beyaz veya Lenovo gri veya HP kırmızı monitör",
    ],
)
def test_branch_order_and_additional_alternatives_preserve_their_own_colors(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.expression is not None
    meaning = from_intent(intent)
    assert matches(meaning, {"category": "monitor", "brand": "samsung", "color": "siyah"})
    assert not matches(meaning, {"category": "monitor", "brand": "samsung", "color": "beyaz"})


@pytest.mark.parametrize(
    "query",
    [
        "Samsung siyah veya Dell beyaz monitör 120 Hz",
        "Samsung siyah veya Dell beyaz monitör olmasın",
        "Samsung siyah veya Dell beyaz monitör en fazla 10000 TL",
        "Samsung olursa siyah veya Dell olursa beyaz monitör",
        "Samsung siyah veya Dell beyaz monitör için kılıf",
    ],
)
def test_partial_grammar_never_swallows_qualifiers(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.expression is None


@pytest.mark.parametrize(
    "query", ["Samsung siyah veya Dell beyaz monitör", "32 GB RAM olmasın laptop"]
)
def test_api_negotiates_old_clients_and_preserves_new_scope_on_resolve(query: str) -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        old = client.post("/api/v1/search/parse", json={"text": query})
        new = client.post(
            "/api/v1/search/parse", json={"text": query, "intent_schema_version": "2.1.0"}
        )
        assert old.status_code == new.status_code == 200
        legacy = old.json()
        modern = new.json()
        assert legacy["intent"]["schema_version"] == "2.0.0"
        assert legacy["intent"]["intent_type"] == "ambiguous"
        assert legacy["intent"]["expression"] is None
        assert [c["field"] for c in legacy["intent"]["criteria"]] == ["unparsed"]
        assert legacy["confidence_state"] == "abstain"
        assert modern["intent"]["schema_version"] == "2.1.0"
        resolved = client.post("/api/v1/search/resolve", json={"intent": modern["intent"]})
        assert resolved.status_code == 200
        assert resolved.json()["intent"] == modern["intent"]
        for response in (legacy, modern, resolved.json()):
            resolution = response["resolution"]
            assert resolution["guidance"]["state"] == "clarify"
            assert not resolution["applied_filters"]
            assert not resolution["query_only"] or response is legacy
        bad = client.post(
            "/api/v1/search/resolve",
            json={"intent": {**modern["intent"], "schema_version": "2.0.0"}},
        )
        assert bad.status_code == 422


def test_recursive_quantity_does_not_become_a_price_or_keyword_filter() -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        response = client.post("/api/v1/search/resolve", json={"intent": document()})
    assert response.status_code == 200
    resolution = response.json()["resolution"]
    assert resolution["guidance"]["state"] == "clarify"
    assert not resolution["applied_filters"]
    assert resolution["search_text"] == "arama"


@pytest.mark.parametrize(
    "role,feature", [("RAM", "ram"), ("SSD", "storage"), ("depolama", "storage")]
)
@pytest.mark.parametrize("unit", ["GB", "TB", "MB"])
def test_explicit_negative_memory_keeps_role_unit_and_exclusion(
    role: str, feature: str, unit: str
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(f"32 {unit} {role} olmasın laptop").intent
    assert intent.schema_version == "2.1.0"
    meaning = from_intent(intent)
    assert matches(meaning, {"category": "laptop", feature: {"amount": "16", "unit": unit.lower()}})
    assert not matches(
        meaning, {"category": "laptop", feature: {"amount": "32", "unit": unit.lower()}}
    )
    assert all(c.field != "price" for c in intent.criteria)


@pytest.mark.parametrize(
    "query",
    [
        "32 GB RAM olmasın laptop en fazla 15000 TL",
        "En az 32 GB RAM olmasın laptop",
        "32 GB RAM olmasın 1 TB SSD laptop",
        "32 GB RAM olmasın laptop yerine telefon",
        "32 GB hafıza olmasın laptop",
    ],
)
def test_memory_exclusion_does_not_drop_other_conditions_or_guess_ambiguous_roles(
    query: str,
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.expression is None
