"""Export normalized model inputs and audit D46 hybrid graphs without enabling ML serving."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    CandidateBatch,
    build_constraint_graph,
)
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records

_ROOT = Path(__file__).resolve().parents[3]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _write(path: Path, value: dict[str, Any]) -> None:
    if path.exists():
        raise ValueError("Output already exists; use a new audit path")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def export(output: Path) -> None:
    _, splits = load_split_records()
    _write(
        output,
        {
            "manifest_sha256": _sha(DEFAULT_SPLITS_PATH),
            "coordinate_space": "normalized_query",
            "records": [
                {
                    "id": row.id,
                    "split": split,
                    "query": RuleBasedQueryUnderstandingAdapter()
                    .parse(row.query, input_source=row.input_source)
                    .intent.normalized_query,
                }
                for split, rows in splits.items()
                for row in rows
            ],
        },
    )


def evaluate(predictions_path: Path, output: Path) -> dict[str, Any]:
    _, splits = load_split_records()
    source = json.loads(predictions_path.read_text(encoding="utf-8"))
    if source["manifest_sha256"] != _sha(DEFAULT_SPLITS_PATH):
        raise ValueError("Candidate corpus manifest differs")
    batches = {row["id"]: CandidateBatch.model_validate(row["batch"]) for row in source["records"]}
    ids = {r.id for rows in splits.values() for r in rows}
    if len(batches) != len(source["records"]) or set(batches) != ids:
        raise ValueError("Candidate IDs must cover every corpus record exactly once")
    registry = json.loads((_ROOT / "ml/models/registry.json").read_text(encoding="utf-8"))
    hashes = {m["checkpoint_sha256"] for m in registry["models"]}
    counts: Counter[str] = Counter()
    details = []
    adapter = RuleBasedQueryUnderstandingAdapter()
    for split, rows in splits.items():
        for row in rows:
            batch = batches[row.id]
            if batch.checkpoint_sha256 not in hashes:
                raise ValueError("Unregistered candidate checkpoint")
            baseline = adapter.parse(row.query, input_source=row.input_source)
            graph = build_constraint_graph(row.query, batch, input_source=row.input_source)
            if graph.rules != baseline:
                raise AssertionError(f"Rule graph changed: {row.id}")
            counts["checked_records"] += 1
            counts["unchanged_rule_graphs"] += 1
            counts.update(d.reason for d in graph.decisions)
            details.append(
                {
                    "id": row.id,
                    "split": split,
                    "review_candidates": len(graph.review_candidates),
                    "reasons": [d.reason for d in graph.decisions],
                }
            )
    report = {
        "passed": True,
        "scope": (
            "immutable rule constraints plus unbound review mentions; "
            "no active ML predicates or API serving"
        ),
        "manifest_sha256": _sha(DEFAULT_SPLITS_PATH),
        "prediction_file_sha256": _sha(predictions_path),
        "checkpoint_sha256": sorted({b.checkpoint_sha256 for b in batches.values()}),
        "parser_version": adapter.parser_version,
        "rule_sources_sha256": {
            p.relative_to(_ROOT).as_posix(): _sha(p)
            for p in sorted(
                [
                    *(_ROOT / "backend/src/heh_api/infrastructure/nlp/rules").glob("*"),
                    *(_ROOT / "backend/src/heh_api/data/ontology").glob("*"),
                    _ROOT / "backend/src/heh_api/domain/search_intent.py",
                    _ROOT / "backend/src/heh_api/domain/taxonomy.py",
                ]
            )
            if p.is_file()
        },
        "code_sha256": {
            p.relative_to(_ROOT).as_posix(): _sha(p)
            for p in [
                Path(__file__),
                _ROOT / "backend/src/heh_api/infrastructure/nlp/hybrid/constraint_builder.py",
                _ROOT / "ml/heh_nlp/predict.py",
            ]
        },
        "counts": dict(counts),
        "records": details,
        "limits": [
            "review candidate correctness is not measured by this safety audit",
            "uncalibrated score is not a UI confidence percentage",
            "D48/D49 and W11 serving remain open",
        ],
    }
    _write(output, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export_parser = commands.add_parser("export")
    export_parser.add_argument("--output", type=Path, required=True)
    audit_parser = commands.add_parser("evaluate")
    audit_parser.add_argument("--predictions", type=Path, required=True)
    audit_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "export":
        export(args.output)
        print("Exported normalized D46 inputs")
    else:
        report = evaluate(args.predictions, args.output)
        print(json.dumps({"passed": report["passed"], "counts": report["counts"]}))


if __name__ == "__main__":
    main()
