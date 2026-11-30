"""Regression checks for category-contained attributes and honest quality diagnostics."""

import json
from dataclasses import replace
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from heh_api.domain.search_intent import InputSourceKind
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.logic import LogicAssemblyResult
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("kablosuz kulak üstü kulaklık", {"kablosuz", "kulak_ustu"}),
        ("Sony veya Anker kulak üstü ANC kablosuz kulaklık", {"anc", "kablosuz", "kulak_ustu"}),
        ("kulak içi bluetooth kulaklık", {"kulak_ici", "kablosuz"}),
        ("su almayan siyah erkek mont", {"su_gecirmez"}),
    ],
)
def test_explicit_attributes_survive_category_matching(query: str, expected: set[str]) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(query)
    attributes = {
        c.value for c in result.intent.criteria if c.field == "attribute" and c.operator == "eq"
    }
    assert expected <= attributes
    for criterion in result.intent.criteria:
        if criterion.span_start is not None and criterion.span_end is not None:
            assert (
                result.intent.normalized_query[criterion.span_start : criterion.span_end]
                == criterion.source_span
            )


@pytest.mark.parametrize(
    "phrase", ["bluetooth kulaklık", "kulak üstü kulaklık", "kulak içi kulaklık"]
)
@pytest.mark.parametrize("marker", ["istemiyorum", "olmasın", "hariç", "değil"])
def test_excluded_category_never_promotes_its_contained_attribute(phrase: str, marker: str) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(f"{phrase} {marker}")
    assert not any(
        c.field in {"category", "attribute"} and c.operator in {"eq", "in"}
        for c in result.intent.criteria
    )
    assert any(c.field == "attribute" and c.operator == "not_in" for c in result.intent.criteria)
    resolution = TrendyolURLBuilder().build_resolution(result.intent, load_mapping_snapshot())
    assert not resolution.applied_filters
    query = parse_qs(urlparse(resolution.url).query).get("q", [""])[0]
    assert all(c.source_span not in query for c in result.intent.criteria if c.source_span)


def test_attribute_exclusion_does_not_negate_a_later_category_or_clause() -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(
        "kablolu değil kablosuz kulak üstü kulaklık ama beyaz olmasın"
    )
    assert not result.has_conflict
    assert any(c.field == "category" and c.operator == "eq" for c in result.intent.criteria)
    assert any(c.value == ("kablolu",) and c.operator == "not_in" for c in result.intent.criteria)
    assert any(c.value == "kablosuz" and c.operator == "eq" for c in result.intent.criteria)
    assert any(c.value == "kulak_ustu" and c.operator == "eq" for c in result.intent.criteria)
    assert any(c.value == ("beyaz",) and c.operator == "not_in" for c in result.intent.criteria)


def test_unpaired_hem_does_not_erase_a_conflict_or_apply_an_unclear_filter() -> None:
    adapter = RuleBasedQueryUnderstandingAdapter()
    conflict = adapter.parse("kablolu hem kablosuz değil aynı anda kablolu hariç mekanik klavye")
    assert conflict.has_conflict
    assert conflict.confidence_state == "abstain"
    assert not any(c.value == "kablolu" and c.operator == "eq" for c in conflict.intent.criteria)
    malformed = adapter.parse("Sony hem JBL istemiyorum kulaklık")
    assert malformed.confidence_state == "abstain"
    assert (
        not TrendyolURLBuilder()
        .build_resolution(malformed.intent, load_mapping_snapshot())
        .applied_filters
    )
    paired = adapter.parse("hem Sony hem JBL istemiyorum kulaklık")
    assert not any(c.field == "brand" and c.operator != "not_in" for c in paired.intent.criteria)
    assert {c.value for c in paired.intent.criteria if c.field == "brand"} == {("sony",), ("jbl",)}


@pytest.mark.private_data
def test_positive_class_metrics_catch_a_detector_that_always_says_no(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from scripts.nlp import evaluate
    from scripts.nlp.split_by_group import load_split_records

    _, splits = load_split_records()
    records = splits["dev"] + splits["test"]
    adapter = RuleBasedQueryUnderstandingAdapter()

    class NeverDetect:
        def parse(
            self, query: str, *, input_source: InputSourceKind = "text"
        ) -> LogicAssemblyResult:
            return replace(
                adapter.parse(query, input_source=input_source), has_conflict=False, is_ood=False
            )

    monkeypatch.setattr(evaluate, "RuleBasedQueryUnderstandingAdapter", NeverDetect)
    metrics = evaluate.evaluate_records("always_no", records)
    assert metrics.conflict_total > 0 and metrics.ood_total > 0
    assert metrics.conflict_recall == 0.0
    assert metrics.ood_recall == 0.0
    assert metrics.conflict_acc > metrics.conflict_recall
    assert metrics.ood_acc > metrics.ood_recall


@pytest.mark.private_data
def test_attribute_label_review_preserves_queries_and_has_a_complete_ledger() -> None:
    root = Path(__file__).resolve().parents[3]
    ledger = json.loads(
        (root / "docs/quality/nlp-attribute-label-review.json").read_text(encoding="utf-8")
    )
    assert ledger["reviewed_records"] == len(ledger["changes"]) == 50
    reviewed = {item["id"]: item for item in ledger["changes"]}
    from scripts.nlp.split_by_group import DEFAULT_CORPUS_PATHS

    changed_ids = set()
    for source in DEFAULT_CORPUS_PATHS:
        archive = root / "data/annotations/archive/v1.1-pre-attribute-review" / source.name
        before = [json.loads(line) for line in archive.read_text(encoding="utf-8").splitlines()]
        reviewed_snapshot = root / "data/annotations/archive/v1.2-pre-ml-review" / source.name
        after = [
            json.loads(line) for line in reviewed_snapshot.read_text(encoding="utf-8").splitlines()
        ]
        assert len(before) == len(after)
        for old, new in zip(before, after, strict=True):
            assert {k: v for k, v in old.items() if k != "spans"} == {
                k: v for k, v in new.items() if k != "spans"
            }
            if old != new:
                changed_ids.add(new["id"])
                assert reviewed[new["id"]]["before_spans"] == old["spans"]
                assert reviewed[new["id"]]["after_spans"] == new["spans"]
    assert changed_ids == set(reviewed)


@pytest.mark.private_data
def test_pre_ml_label_review_preserves_queries_and_critical_labels() -> None:
    root = Path(__file__).resolve().parents[3]
    ledger = json.loads(
        (root / "docs/quality/pre-ml-label-review.json").read_text(encoding="utf-8")
    )
    assert len(ledger["category_changes"]) == 8
    assert len(ledger["golden_attribute_changes"]) == 26
    reviewed = {change["id"]: change for change in ledger["category_changes"]}
    from scripts.nlp.split_by_group import DEFAULT_CORPUS_PATHS

    seen = set()
    for source in DEFAULT_CORPUS_PATHS:
        previous = root / "data/annotations/archive/v1.2-pre-ml-review" / source.name
        before = [json.loads(line) for line in previous.read_text(encoding="utf-8").splitlines()]
        after = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
        for old, new in zip(before, after, strict=True):
            if old != new:
                seen.add(new["id"])
                assert reviewed[new["id"]]["before"] == old
                assert reviewed[new["id"]]["after"] == new
                assert {k: v for k, v in old.items() if k not in {"category_key", "spans"}} == {
                    k: v for k, v in new.items() if k not in {"category_key", "spans"}
                }
                assert [s for s in new["spans"] if s["field"] != "category"] == old["spans"]
    assert seen == set(reviewed)
    for change in ledger["golden_attribute_changes"]:
        old, new = change["before"], change["after"]
        assert {k: v for k, v in old.items() if k != "expected"} == {
            k: v for k, v in new.items() if k != "expected"
        }
        assert {k: v for k, v in old["expected"].items() if k != "positive_attributes"} == {
            k: v for k, v in new["expected"].items() if k != "positive_attributes"
        }


@pytest.mark.private_data
def test_split_membership_lock_rejects_duplicate_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from scripts.nlp import split_by_group

    locked = json.loads(split_by_group.DEFAULT_MEMBERSHIP_LOCK.read_text(encoding="utf-8"))
    locked["dev"].append(locked["train"][0])
    path = tmp_path / "bad-lock.json"
    path.write_text(json.dumps(locked), encoding="utf-8")
    monkeypatch.setattr(split_by_group, "DEFAULT_MEMBERSHIP_LOCK", path)
    with pytest.raises(ValueError, match="Duplicate ID"):
        split_by_group.build_splits_manifest()
