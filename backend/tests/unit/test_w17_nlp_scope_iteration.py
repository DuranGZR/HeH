"""Developer-authored scope regressions; expected meanings are not parser-generated labels."""

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from scripts.nlp.meaning import from_intent, matches

from heh_api.core.config import Settings
from heh_api.domain.search_scope import select_branch
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app


@pytest.mark.parametrize(
    "query,field,excluded",
    [
        ("Ne Samsung ne Dell monitör", "brand", {"samsung", "dell"}),
        ("Monitör arıyorum ne Samsung ne Dell", "brand", {"samsung", "dell"}),
        ("Ne Samsung, ne Dell ne Lenovo monitör", "brand", {"samsung", "dell", "lenovo"}),
        ("Ne siyah ne beyaz monitör", "color", {"siyah", "beyaz"}),
        ("Ne iPhone 13 ne iPhone 15 telefon", "model", {"iphone 13", "iphone 15"}),
        ("Ne Sony WH-1000XM5 ne Sony WF-1000XM5 kulaklık", "model", {"wh-1000xm5", "wf-1000xm5"}),
    ],
)
def test_neither_list_keeps_every_exclusion_without_keyword_debris(
    query: str, field: str, excluded: set[str]
) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    criteria = [c for c in intent.criteria if c.field == field]
    assert criteria and all(c.operator == "not_in" for c in criteria)
    assert {value for c in criteria for value in c.value} == excluded
    if field == "model":
        assert not any(c.field == "brand" and c.operator == "not_in" for c in intent.criteria)
    assert not any(c.field == "unparsed" for c in intent.criteria)
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert all(c.operator != "not_in" for c in resolution.applied_filters)
    assert not any(value in (resolution.search_text or "") for value in excluded)
    assert "ne" not in (resolution.search_text or "").split()
    assert "wb" not in parse_qs(urlparse(resolution.url).query)
    assert len([c for c in resolution.unsupported if c.field == field]) == len(excluded)


def test_neither_scope_does_not_exclude_the_positive_clause() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Ne Samsung ne Dell ama Lenovo monitör olsun")
        .intent
    )
    brands = {(c.operator, c.value) for c in intent.criteria if c.field == "brand"}
    assert brands == {
        ("not_in", ("samsung",)),
        ("not_in", ("dell",)),
        ("eq", "lenovo"),
    }


def test_excluding_two_models_does_not_remove_the_positive_manufacturer() -> None:
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("Ne Sony WH-1000XM5 ne Sony WF-1000XM5 ama Sony kulaklık")
        .intent
    )
    assert {(c.operator, c.value) for c in intent.criteria if c.field == "brand"} == {
        ("eq", "sony")
    }
    assert len([c for c in intent.criteria if c.field == "model" and c.operator == "not_in"]) == 2


@pytest.mark.parametrize(
    "query",
    [
        "Ne bilinmeyenmarka ne Samsung monitör",
        "Ne Samsung ne Dell demiyorum monitör",
        "Samsung ne Dell monitör",
        "Ne Samsung ne Dell ne bilinmeyenmarka monitör",
    ],
)
def test_unresolved_neither_scope_requires_clarification(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"
    assert not resolution.applied_filters


@pytest.mark.parametrize(
    "query",
    [
        "Samsung siyah veya Dell beyaz monitör istiyorum",
        "Siyah Samsung ya da beyaz Dell monitör arıyorum",
        "Bana bir Samsung siyah veya Dell beyaz monitör lazım",
        "Samsung siyah / Dell beyaz monitör olsun",
    ],
)
def test_paired_alternatives_accept_filler_but_keep_the_pairs(query: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.expression is not None
    meaning = from_intent(intent)
    products = [
        {"category": "monitor", "brand": brand, "color": color}
        for brand in ("samsung", "dell")
        for color in ("siyah", "beyaz")
    ]
    assert [matches(meaning, product) for product in products] == [True, False, False, True]
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"
    assert len(resolution.guidance.options) == 2
    assert not resolution.applied_filters
    selected = select_branch(intent, "branch-0")
    assert {c.value for c in selected.criteria if c.field in {"brand", "color"}} == {
        "samsung",
        "siyah",
    }


@pytest.mark.parametrize(
    "extra",
    ["beyaz olmasın", "en az 120 Hz", "en fazla 10000 TL", "için", "demiyorum"],
)
def test_pair_grammar_never_consumes_an_extra_predicate(extra: str) -> None:
    query = f"Samsung siyah veya Dell beyaz monitör istiyorum {extra}"
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    assert intent.expression is None
    resolution = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert resolution.guidance is not None and resolution.guidance.state == "clarify"


def test_paired_filler_survives_api_negotiation_selection_and_undo() -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        request = {"text": "Samsung siyah veya Dell beyaz monitör istiyorum"}
        legacy = client.post("/api/v1/search/parse", json=request).json()
        assert not legacy["resolution"]["applied_filters"]
        assert legacy["resolution"]["guidance"]["state"] == "clarify"
        original = client.post(
            "/api/v1/search/parse", json={**request, "intent_schema_version": "2.2.0"}
        ).json()
        assert len(original["resolution"]["guidance"]["options"]) == 2
        selected = client.post(
            "/api/v1/search/resolve", json={"intent": original["intent"], "choice_id": "branch-1"}
        )
        assert selected.status_code == 200
        assert not any(c["value"] == "samsung" for c in selected.json()["intent"]["criteria"])
        undo = client.post("/api/v1/search/resolve", json={"intent": original["intent"]})
        assert undo.status_code == 200
        assert undo.json()["intent"] == original["intent"]


def test_neither_voice_intent_stays_excluded_after_resolve_and_preserves_source_spans() -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        response = client.post(
            "/api/v1/search/parse",
            json={"text": "Ne Samsung ne Dell, 10000 TL altı monitör", "input_source": "voice"},
        )
        assert response.status_code == 200
        original = response.json()
        intent = original["intent"]
        assert intent["input_source"] == "voice"
        for criterion in intent["criteria"]:
            if criterion["field"] == "brand":
                assert criterion["operator"] == "not_in"
                assert (
                    intent["normalized_query"][criterion["span_start"] : criterion["span_end"]]
                    == criterion["source_span"]
                )
        resolved = client.post("/api/v1/search/resolve", json={"intent": intent})
        assert resolved.status_code == 200
        for result in (original, resolved.json()):
            resolution = result["resolution"]
            assert not any(c["field"] == "brand" for c in resolution["applied_filters"])
            assert not {"ne", "samsung", "dell"}.intersection(
                (resolution["search_text"] or "").split()
            )
