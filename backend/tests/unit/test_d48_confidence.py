"""Review gates cannot mutate rule predicates or expose model percentages."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import pytest
from pydantic import ValidationError
from scripts.nlp import d48_confidence
from scripts.nlp.d48_confidence import anchored_gold
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records
from scripts.nlp.validate_annotations import AnnotationRecordV1, AnnotationSpanV1

from heh_api.infrastructure.nlp.hybrid.confidence import (
    ConfidencePolicy,
    apply_confidence_policy,
    calibrated_probability,
)
from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    CandidateBatch,
    HybridConstraintGraph,
    build_constraint_graph,
)
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.normalize import normalize_query_for_m0


def policy(**changes: object) -> ConfidencePolicy:
    return ConfidencePolicy.model_validate(
        {
            "version": "1.0.0",
            "checkpoint_sha256": "a" * 64,
            "manifest_sha256": "b" * 64,
            "coordinate_space": "normalized_query",
            "score_definition": "minimum_argmax_first_wordpiece",
            "coefficient": 1.0,
            "intercept": 0.0,
            "calibration_enabled": True,
            "thresholds": {
                k: 0.8
                for k in [
                    "category",
                    "brand",
                    "color",
                    "size",
                    "gender",
                    "material",
                    "attribute",
                    "model",
                ]
            },
            **changes,
        }
    )


def graph_for(query: str, score: float = 0.99) -> HybridConstraintGraph:
    normalized = RuleBasedQueryUnderstandingAdapter().parse(query).intent.normalized_query
    start = normalized.index("acme")
    batch = CandidateBatch.model_validate(
        {
            "query": normalized,
            "coordinate_space": "normalized_query",
            "checkpoint_sha256": "a" * 64,
            "spans": [
                {
                    "field": "brand",
                    "start": start,
                    "end": start + 4,
                    "surface": "acme",
                    "raw_score": score,
                }
            ],
        }
    )
    return build_constraint_graph(query, batch)


@pytest.mark.parametrize(
    "query",
    [
        "acme değil jbl kulaklık",
        "acme veya jbl kulaklık",
        "3000 altı 5000 üstü acme mont",
        "acme hariç siyah veya mavi kulaklık",
        "en fazla 10000 TL, pardon 12000 TL acme laptop",
    ],
)
def test_high_scores_cannot_bypass_unsafe_rule_scope(query: str) -> None:
    graph = graph_for(query)
    before = graph.rules
    decisions = apply_confidence_policy(graph, policy())
    assert decisions[0].action == "manual_review"
    assert graph.rules == before == RuleBasedQueryUnderstandingAdapter().parse(query)
    assert set(asdict(decisions[0])) == {"field", "start", "end", "action", "reason"}


def test_thresholds_only_select_review_never_active_constraints() -> None:
    assert (
        apply_confidence_policy(graph_for("acme kulaklık"), policy())[0].action == "review_required"
    )
    assert apply_confidence_policy(graph_for("acme kulaklık", 0.1), policy())[0].action == "abstain"
    assert (
        apply_confidence_policy(graph_for("acme kulaklık"), policy(calibration_enabled=False))[
            0
        ].action
        == "manual_review"
    )
    assert (
        apply_confidence_policy(graph_for("acme kulaklık"), policy(checkpoint_sha256="c" * 64))[
            0
        ].reason
        == "calibration_checkpoint_mismatch"
    )


def test_recursive_exclusion_cannot_pass_the_flat_scope_calibration_gate() -> None:
    query = "32 GB RAM olmasın laptop"
    normalized = normalize_query_for_m0(query).canonical_for_matching
    start = normalized.index("ram")
    batch = CandidateBatch.model_validate(
        {
            "query": normalized,
            "coordinate_space": "normalized_query",
            "checkpoint_sha256": "a" * 64,
            "spans": [
                {
                    "field": "attribute",
                    "start": start,
                    "end": start + 3,
                    "surface": "ram",
                    "raw_score": 0.99,
                }
            ],
        }
    )
    graph = build_constraint_graph(query, batch)
    assert graph.rules.intent.expression is not None
    decision = apply_confidence_policy(graph, policy())[0]
    assert decision.action == "manual_review"
    assert decision.reason == "unsafe_rule_scope"


@pytest.mark.parametrize(
    "change",
    [
        {"automatic_constraints": True},
        {"display_confidence_percent": True},
        {"semantic_enabled": True},
        {"coefficient": -1},
        {"intercept": float("nan")},
        {"thresholds": {}},
    ],
)
def test_policy_cannot_enable_automatic_filters_or_unvalidated_scores(
    change: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        policy(**change)


def test_calibration_math_is_finite_at_zero_one_and_rejects_nan() -> None:
    assert calibrated_probability(0.5, 1, 0) == 0.5
    assert 0 < calibrated_probability(0, 1, 0) < calibrated_probability(1, 1, 0) < 1
    with pytest.raises(ValueError):
        calibrated_probability(float("nan"), 1, 0)


@pytest.mark.private_data
def test_prepare_and_replay_preserve_rules_and_refuse_stale_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, splits = load_split_records()
    row = splits["train"][0]
    monkeypatch.setattr(d48_confidence, "load_split_records", lambda: ({}, {"train": [row]}))
    root = Path(__file__).resolve().parents[3]
    registry = json.loads((root / "ml/models/registry.json").read_text(encoding="utf-8"))
    checkpoint = registry["models"][0]["checkpoint_sha256"]
    manifest = hashlib.sha256(DEFAULT_SPLITS_PATH.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    query = RuleBasedQueryUnderstandingAdapter().parse(row.query).intent.normalized_query
    source = {
        "manifest_sha256": manifest,
        "records": [
            {
                "id": row.id,
                "batch": {
                    "query": query,
                    "coordinate_space": "normalized_query",
                    "checkpoint_sha256": checkpoint,
                    "spans": [
                        {
                            "field": "model",
                            "surface": "3000",
                            "start": 0,
                            "end": 4,
                            "raw_score": 1.0,
                        }
                    ],
                },
            }
        ],
    }
    predictions = tmp_path / "predictions.json"
    predictions.write_text(json.dumps(source), encoding="utf-8")
    prepared = d48_confidence.prepare(predictions, tmp_path / "labelled.json")
    assert prepared["rows"][0]["correct"] is False
    artifact = tmp_path / "policy.json"
    artifact.write_text(
        policy(checkpoint_sha256=checkpoint, manifest_sha256=manifest).model_dump_json(),
        encoding="utf-8",
    )
    report = d48_confidence.replay(predictions, artifact, tmp_path / "report.json")
    assert report["counts"] == {"unchanged_rule_graphs": 1, "manual_review": 1}
    assert "raw_score" not in json.dumps(report) and "probability" not in json.dumps(report)
    artifact.write_text(policy(checkpoint_sha256=checkpoint).model_dump_json(), encoding="utf-8")
    with pytest.raises(ValueError, match="corpus mismatch"):
        d48_confidence.replay(predictions, artifact, tmp_path / "stale.json")


def test_gold_anchors_use_human_roles_and_quarantine_ambiguous_positions() -> None:
    span = AnnotationSpanV1(
        span_id="sp_1", field="brand", canonical_value="jbl", surface="cey bi el", start=0, end=9
    )
    record = AnnotationRecordV1(
        id="gold_example",
        query="cey bi el kulaklık",
        source_id="manual",
        template_family="manual",
        provenance="synthetic_curated",
        spans=(span,),
    )
    query = normalize_query_for_m0(record.query).canonical_for_matching
    gold, problems = anchored_gold(record, query)
    assert gold == {("brand", 0, 3)} and not problems
    _, problems = anchored_gold(record, "jbl değil jbl kulaklık")
    assert problems == ["sp_1"]
