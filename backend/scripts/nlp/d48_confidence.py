"""Export independently labelled normalized mentions and replay the frozen D48 review policy."""

import argparse
import json
import re
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from heh_api.infrastructure.nlp.hybrid.confidence import ConfidencePolicy, apply_confidence_policy
from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    CandidateBatch,
    build_constraint_graph,
)
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.normalize import normalize_query_for_m0
from scripts.nlp.d46_hybrid import _ROOT, _sha, _write
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records
from scripts.nlp.validate_annotations import AnnotationRecordV1

_FIELDS = {"category", "brand", "color", "size", "gender", "material", "attribute", "model"}


def anchored_gold(
    record: AnnotationRecordV1, query: str
) -> tuple[set[tuple[str, int, int]], list[str]]:
    """Only human labels with unique literal normalized anchors; never infer labels from M0/ML."""
    gold: set[tuple[str, int, int]] = set()
    problems = []
    for span in record.spans:
        if span.field not in _FIELDS:
            continue
        surface = normalize_query_for_m0(span.surface).canonical_for_matching
        matches = list(re.finditer(rf"(?<!\w){re.escape(surface)}(?!\w)", query)) if surface else []
        if len(matches) != 1:
            problems.append(span.span_id)
        else:
            match = matches[0]
            gold.add((span.field, match.start(), match.end()))
    positions = [(start, end) for _, start, end in gold]
    if any(a < d and b > c for i, (a, b) in enumerate(positions) for c, d in positions[i + 1 :]):
        problems.append("normalized_gold_overlap")
    return gold, problems


def prepare(predictions: Path, output: Path) -> dict[str, Any]:
    _, splits = load_split_records()
    source = json.loads(predictions.read_text(encoding="utf-8"))
    if source["manifest_sha256"] != _sha(DEFAULT_SPLITS_PATH):
        raise ValueError("Prediction manifest mismatch")
    batches = {r["id"]: CandidateBatch.model_validate(r["batch"]) for r in source["records"]}
    if len(batches) != len(source["records"]) or set(batches) != {
        r.id for rows in splits.values() for r in rows
    }:
        raise ValueError("Prediction ID coverage mismatch")
    registry = json.loads((_ROOT / "ml/models/registry.json").read_text(encoding="utf-8"))
    checkpoints = {b.checkpoint_sha256 for b in batches.values()}
    if len(checkpoints) != 1 or not checkpoints <= {
        m["checkpoint_sha256"] for m in registry["models"]
    }:
        raise ValueError("A single registered checkpoint is required")
    rows = []
    excluded = []
    for split, records in splits.items():
        for record in records:
            graph = build_constraint_graph(
                record.query, batches[record.id], input_source=record.input_source
            )
            gold, problems = anchored_gold(record, graph.rules.intent.normalized_query)
            if problems:
                excluded.append({"id": record.id, "split": split, "ambiguous_spans": problems})
            unsafe = (
                graph.rules.has_conflict
                or graph.rules.has_ambiguity
                or graph.rules.is_ood
                or graph.rules.confidence_state == "abstain"
                or any(g.operator != "all_of" for g in graph.rules.intent.logic_groups)
            )
            for i, decision in enumerate(graph.decisions):
                span = decision.candidate
                rows.append(
                    {
                        "id": f"{record.id}:{i}",
                        "record_id": record.id,
                        "split": split,
                        "group": record.template_family,
                        "field": span.field,
                        "raw_score": span.raw_score,
                        "correct": (span.field, span.start, span.end) in gold
                        if not problems
                        else None,
                        "rule_reason": decision.reason,
                        "unsafe_context": unsafe,
                    }
                )
    result = {
        "manifest_sha256": _sha(DEFAULT_SPLITS_PATH),
        "checkpoint_sha256": next(iter(checkpoints)),
        "prediction_sha256": _sha(predictions),
        "code_sha256": {
            p.relative_to(_ROOT).as_posix(): _sha(p)
            for p in [
                Path(__file__),
                _ROOT / "backend/src/heh_api/infrastructure/nlp/hybrid/confidence.py",
                _ROOT / "backend/src/heh_api/infrastructure/nlp/hybrid/constraint_builder.py",
                _ROOT / "backend/src/heh_api/infrastructure/nlp/rules/normalize.py",
                _ROOT / "backend/src/heh_api/data/ontology/aliases.v1.yaml",
            ]
        },
        "label_scope": (
            "human-labelled field + exact unique normalized character span; "
            "not polarity/canonical/provider correctness"
        ),
        "rows": rows,
        "excluded_records": excluded,
    }
    _write(output, result)
    return result


def replay(predictions: Path, policy_path: Path, output: Path) -> dict[str, Any]:
    _, splits = load_split_records()
    policy = ConfidencePolicy.model_validate_json(policy_path.read_text(encoding="utf-8"))
    source = json.loads(predictions.read_text(encoding="utf-8"))
    if (
        policy.manifest_sha256 != _sha(DEFAULT_SPLITS_PATH)
        or source["manifest_sha256"] != policy.manifest_sha256
    ):
        raise ValueError("Policy/prediction corpus mismatch")
    batches = {r["id"]: CandidateBatch.model_validate(r["batch"]) for r in source["records"]}
    if len(batches) != len(source["records"]) or set(batches) != {
        r.id for rows in splits.values() for r in rows
    }:
        raise ValueError("Prediction ID coverage mismatch")
    adapter = RuleBasedQueryUnderstandingAdapter()
    counts: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    records = []
    for split, rows in splits.items():
        for row in rows:
            graph = build_constraint_graph(
                row.query, batches[row.id], input_source=row.input_source
            )
            decisions = apply_confidence_policy(graph, policy)
            if graph.rules != adapter.parse(row.query, input_source=row.input_source):
                raise AssertionError("Confidence policy changed a rule graph")
            counts["unchanged_rule_graphs"] += 1
            counts.update(d.action for d in decisions)
            reasons.update(d.reason for d in decisions)
            records.append(
                {"id": row.id, "split": split, "decisions": [asdict(d) for d in decisions]}
            )
    result = {
        "passed": True,
        "counts": dict(counts),
        "reasons": dict(reasons),
        "policy_sha256": _sha(policy_path),
        "prediction_sha256": _sha(predictions),
        "records": records,
        "automatic_constraints": False,
        "display_confidence_percent": False,
    }
    _write(output, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "replay"))
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        result = prepare(args.predictions, args.output)
        print(
            json.dumps(
                {"rows": len(result["rows"]), "excluded_records": len(result["excluded_records"])}
            )
        )
    else:
        if args.policy is None:
            parser.error("replay requires --policy")
        result = replay(args.predictions, args.policy, args.output)
        print(json.dumps(result["counts"]))


if __name__ == "__main__":
    main()
