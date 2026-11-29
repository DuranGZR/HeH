"""Untrusted ML spans cannot edit rule predicates, polarity, bounds or logical groups."""

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    CandidateBatch,
    build_constraint_graph,
)
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.normalize import normalize_query_for_m0


def batch(
    query: str, mention: str, field: str = "brand", changes: dict[str, object] | None = None
) -> CandidateBatch:
    start = query.index(mention)
    span = {
        "field": field,
        "surface": mention,
        "start": start,
        "end": start + len(mention),
        "raw_score": 0.999,
        **(changes or {}),
    }
    return CandidateBatch.model_validate(
        {
            "query": query,
            "coordinate_space": "normalized_query",
            "checkpoint_sha256": "a" * 64,
            "spans": [span],
        }
    )


@pytest.mark.parametrize(
    "query",
    [
        "acme kulaklık 3000 altı",
        "acme değil JBL kulaklık",
        "acme veya JBL kulaklık",
        "acme deri mont 3000 ile 5000 arası",
        "3000 altı 5000 üstü acme mont",
        "acme hariç siyah veya mavi kulaklık",
        "hava nasıl acme",
        "acme mont 3000 civarı",
    ],
)
def test_new_mentions_leave_full_rule_graph_unchanged_even_in_unsafe_scope(query: str) -> None:
    normalized = normalize_query_for_m0(query).normalized
    graph = build_constraint_graph(query, batch(normalized, "acme"))
    assert graph.rules == RuleBasedQueryUnderstandingAdapter().parse(query)
    assert graph.review_candidates[0].surface == "acme"
    assert graph.review_candidates[0].raw_score == 0.999
    assert all(c.provenance == "rule" for c in graph.rules.intent.criteria)
    assert not hasattr(graph.review_candidates[0], "polarity")
    assert not hasattr(graph.review_candidates[0], "operator")
    with pytest.raises(FrozenInstanceError):
        graph.checkpoint_sha256 = "b" * 64  # type: ignore[misc]


@pytest.mark.parametrize("field", ["price", "unit", "sorting", "provider"])
def test_ml_cannot_supply_a_numeric_or_provider_field(field: str) -> None:
    with pytest.raises(ValidationError):
        batch("acme kulaklık", "acme", field)


@pytest.mark.parametrize(
    "extra",
    [
        {"polarity": "positive"},
        {"operator": "not_in"},
        {"canonical_value": "44"},
        {"url_param": "wb"},
        {"value": "Nike"},
        {"provenance": "rule"},
        {"raw_score": float("nan")},
        {"start": True},
        {"end": 999},
        {"surface": "nike"},
    ],
)
def test_injected_constraint_properties_and_invalid_coordinates_are_rejected(
    extra: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        batch("acme kulaklık", "acme", changes=extra)


@pytest.mark.parametrize(
    "query,surface,field,reason",
    [
        ("sony kulaklık", "sony", "brand", "covered_by_rule"),
        ("siyah kulaklık", "siyah", "brand", "covered_by_rule"),
        ("3000 altı acme mont", "3000 altı", "model", "numeric_constraint"),
        ("16 gb acme telefon", "16 gb", "attribute", "numeric_constraint"),
        ("acme kulaklık", "cme", "brand", "word_boundary"),
    ],
)
def test_numeric_rule_and_word_boundaries_win(
    query: str, surface: str, field: str, reason: str
) -> None:
    graph = build_constraint_graph(query, batch(query, surface, field))
    assert graph.decisions[0].reason == reason
    assert not graph.review_candidates


def test_raw_offsets_are_never_reinterpreted_as_normalized_offsets() -> None:
    with pytest.raises(ValueError, match="exact normalized query"):
        build_constraint_graph("ACME kulaklık", batch("ACME kulaklık", "ACME"))
    with pytest.raises(ValueError, match="exact normalized query"):
        build_constraint_graph("cey bi el kulaklık", batch("cey bi el kulaklık", "cey bi el"))
    with pytest.raises(ValidationError):
        CandidateBatch.model_validate(
            {**batch("acme kulaklık", "acme").model_dump(), "coordinate_space": "raw_query"}
        )


def test_duplicate_and_overlapping_candidates_are_order_independent() -> None:
    original = batch("acme nova kulaklık", "acme nova")
    other = batch("acme nova kulaklık", "nova", "model").spans[0]
    first = original.model_copy(update={"spans": (*original.spans, other)})
    second = original.model_copy(update={"spans": (other, *original.spans)})
    assert build_constraint_graph(original.query, first) == build_constraint_graph(
        original.query, second
    )
    assert all(
        d.reason == "overlapping_candidates"
        for d in build_constraint_graph(original.query, first).decisions
    )
    duplicate = original.model_copy(update={"spans": original.spans * 2})
    assert not build_constraint_graph(original.query, duplicate).review_candidates


def test_invalid_bio_quarantines_mentions_without_losing_rule_conditions() -> None:
    original = batch("acme kulaklık 3000 altı", "acme")
    invalid = original.model_copy(update={"invalid_bio": 1})
    graph = build_constraint_graph(original.query, invalid)
    assert graph.decisions[0].reason == "invalid_bio" and not graph.review_candidates
    assert graph.rules == RuleBasedQueryUnderstandingAdapter().parse(original.query)
