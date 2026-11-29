"""Export frozen M0 category/OOD and dictionary candidates for offline W9 comparison."""

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.entities import extract_entities_and_category
from heh_api.infrastructure.nlp.rules.normalize import normalize_query_for_m0
from heh_api.infrastructure.nlp.rules.numbers import extract_price_and_units
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records

_MATERIALS = {"deri", "pamuk", "celik", "paslanmaz_celik", "kumas", "plastik", "teflon"}
_ROOT = Path(__file__).resolve().parents[3]


def reference(query: str) -> dict[str, Any]:
    """Offsets remain normalized; only field/surface candidates are comparable to raw ML spans."""
    result = RuleBasedQueryUnderstandingAdapter().parse(query)
    norm = normalize_query_for_m0(query)
    numbers = extract_price_and_units(norm)
    entities = extract_entities_and_category(norm, consumed_spans=numbers.entity_consumed_spans)
    keys = [
        [
            "material" if m.kind == "attribute" and m.canonical_key in _MATERIALS else m.kind,
            " ".join(m.raw_span.split()),
        ]
        for m in entities.mentions
    ]
    return {
        "category": result.intent.category_key or "__unknown__",
        "ood": "ood" if result.is_ood else "in_domain",
        "candidate_keys": keys,
        "spans": [],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Output already exists")
    _, splits = load_split_records()
    predictions = {
        name: [{"id": row.id, **reference(row.query)} for row in rows]
        for name, rows in splits.items()
    }
    adapter = RuleBasedQueryUnderstandingAdapter()
    times = []
    for i, row in enumerate(splits["dev"][:35]):
        started = time.perf_counter()
        adapter.parse(row.query)
        if i >= 5:
            times.append((time.perf_counter() - started) * 1000)
    report = {
        "parser_version": adapter.parser_version,
        "manifest_sha256": hashlib.sha256(
            DEFAULT_SPLITS_PATH.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "code_sha256": {
            p.relative_to(_ROOT).as_posix(): hashlib.sha256(
                p.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for p in sorted(
                [
                    Path(__file__),
                    *(_ROOT / "backend/src/heh_api/infrastructure/nlp/rules").glob("*"),
                    *(_ROOT / "backend/src/heh_api/data/ontology").glob("*"),
                ]
            )
            if p.is_file()
        },
        "scope": "candidate surface comparison only; no raw-span or full AST equivalence",
        "predictions": predictions,
        "inference_ms_samples": times,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Exported {sum(map(len, predictions.values()))} M0 references")


if __name__ == "__main__":
    main()
