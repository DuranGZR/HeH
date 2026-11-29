"""Validate and prepare D43 token datasets with pinned real tokenizers; never train a model."""

import argparse
import hashlib
import importlib.metadata
import json
import re
from collections import Counter
from pathlib import Path

from transformers import AutoTokenizer

from heh_nlp.data import MANIFEST, ROOT, load_splits
from heh_nlp.data_collator import IGNORE_INDEX, LABEL2ID, LABELS, AlignmentError, encode_record

REGISTRY = ROOT / "ml/models/registry.json"


def prepare(
    output: Path,
    *,
    model_id: str | None = None,
    max_length: int = 128,
    local_files_only: bool = False,
) -> dict:
    if output.exists():
        raise ValueError("Output directory already exists; use a new preparation directory")
    _, splits = load_splits()
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    models = [m for m in registry["models"] if model_id is None or m["id"] == model_id]
    if not models:
        raise ValueError("Model is not in the checked registry")
    for model in models:
        if not re.fullmatch(r"[0-9a-f]{40}", model["revision"]):
            raise ValueError("An immutable model commit revision is required")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", model["id"]):
            raise ValueError("Invalid registry model ID")
    output.mkdir(parents=True)
    reports = []
    datasets = {}
    for model in models:
        tokenizer = AutoTokenizer.from_pretrained(
            model["id"],
            revision=model["revision"],
            use_fast=True,
            trust_remote_code=False,
            local_files_only=local_files_only,
        )
        directory = model["id"].replace("/", "--")
        token_dir = output / directory / "tokenizer"
        tokenizer.save_pretrained(token_dir)
        failures = []
        prepared = {}
        stats = {}
        for split, rows in splits.items():
            encoded_rows = []
            counts = Counter()
            lengths = []
            unknown_tokens = 0
            for record in rows:
                try:
                    features = encode_record(record, tokenizer, max_length=max_length)
                except AlignmentError as exc:
                    failures.append({"id": record["id"], "error": str(exc)})
                    continue
                lengths.append(len(features["input_ids"]))
                counts.update(features["labels"])
                unknown_tokens += features["input_ids"].count(tokenizer.unk_token_id)
                encoded_rows.append({"id": record["id"], "features": features})
            prepared[split] = encoded_rows
            stats[split] = {
                "records": len(rows),
                "aligned": len(encoded_rows),
                "max_tokens": max(lengths, default=0),
                "masked_tokens": counts[IGNORE_INDEX],
                "unknown_tokens": unknown_tokens,
                "supervised_labels": {label: counts[i] for i, label in enumerate(LABELS)},
            }
        datasets[directory] = prepared
        reports.append(
            {
                "id": model["id"],
                "revision": model["revision"],
                "tokenizer_class": type(tokenizer).__name__,
                "tokenizer_files_sha256": {
                    p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in sorted(token_dir.iterdir())
                    if p.is_file()
                },
                "splits": stats,
                "failures": failures,
            }
        )
    passed = all(not model["failures"] for model in reports)
    report = {
        "passed": passed,
        "scope": "alignment only; not NLP accuracy or model training",
        "max_length": max_length,
        "label2id": LABEL2ID,
        "ignore_index": IGNORE_INDEX,
        "manifest_sha256": hashlib.sha256(
            MANIFEST.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "registry_sha256": hashlib.sha256(
            REGISTRY.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "uv_lock_sha256": hashlib.sha256(
            (ROOT / "ml/uv.lock").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "code_sha256": {
            p.name: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in (
                Path(__file__),
                Path(__file__).with_name("data_collator.py"),
                Path(__file__).with_name("data.py"),
            )
        },
        "packages": {p: importlib.metadata.version(p) for p in ("transformers", "tokenizers")},
        "models": reports,
    }
    if passed:
        for directory, prepared in datasets.items():
            for split, rows in prepared.items():
                raw = (
                    "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows)
                    + "\n"
                )
                path = output / directory / f"{split}.jsonl"
                path.write_text(raw, encoding="utf-8", newline="\n")
        report["dataset_files_sha256"] = {
            p.relative_to(output).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(output.glob("*/*.jsonl"))
        }
    (output / "alignment-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-length", type=int, default=128)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    report = prepare(
        args.output, model_id=args.model, max_length=args.max_length, local_files_only=args.offline
    )
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "models": [
                    {
                        "id": m["id"],
                        "aligned": {name: s["aligned"] for name, s in m["splits"].items()},
                        "failures": m["failures"][:10],
                        "failure_count": len(m["failures"]),
                    }
                    for m in report["models"]
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
