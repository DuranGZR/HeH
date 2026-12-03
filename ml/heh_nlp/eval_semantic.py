"""D47 frozen multilingual concept retrieval with dev-only cutoff and explicit abstention."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import re
import time
from pathlib import Path

import numpy as np
import psutil
import torch
from huggingface_hub import try_to_load_from_cache
from transformers import AutoModel, AutoTokenizer

from heh_nlp.data import MANIFEST, ROOT, load_splits
from heh_nlp.semantic import (
    CATALOG,
    encode_texts,
    lexical_match,
    load_catalog,
    match_metrics,
    rank_candidates,
    retrieval_metrics,
    select_cutoff,
)

REGISTRY = ROOT / "ml/models/semantic-registry.json"
CHALLENGE = ROOT / "data/annotations/d47-semantic-challenge.jsonl"


def sha(path, canonical=False):
    if canonical:
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def examples(splits, keys, challenge_path=CHALLENGE):
    rows = []
    for split, records in splits.items():
        for record in records:
            for span in record["spans"]:
                expected = (
                    span["canonical_value"] if span["field"] in {"attribute", "material"} else None
                )
                rows.append(
                    {
                        "id": f"{record['id']}:{span['span_id']}",
                        "split": split,
                        "text": span["surface"],
                        "expected": expected,
                        "polarity": span["polarity"],
                        "origin": "corpus",
                        "field": span["field"],
                    }
                )
    for line in challenge_path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row["split"] not in {"dev", "test"} or row["provenance"] != "synthetic_curated":
            raise ValueError("Challenge must be explicit curated dev/test data")
        rows.append({**row, "origin": "challenge", "field": "challenge"})
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate semantic evaluation IDs")
    if any(r["expected"] is not None and r["expected"] not in keys for r in rows):
        raise ValueError("Gold target is not in the closed concept catalog")
    return rows


def evaluate(output, offline=False):
    if output.exists():
        raise ValueError("Output already exists; preserve the previous experiment")
    catalog_document, catalog = load_catalog()
    keys = [r["key"] for r in catalog]
    _, splits = load_splits()
    rows = examples(splits, keys)
    lexical = [lexical_match(r["text"], catalog) for r in rows]
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if (
        not re.fullmatch(r"[0-9a-f]{40}", registry["revision"])
        or registry["pooling"] != "attention_mask_mean"
        or registry["normalize_embeddings"] is not True
    ):
        raise ValueError("An immutable mean-pooling embedding source is required")
    torch.set_num_threads(2)
    started = time.perf_counter()
    kwargs = {
        "revision": registry["revision"],
        "trust_remote_code": False,
        "local_files_only": offline,
    }
    tokenizer = AutoTokenizer.from_pretrained(registry["id"], use_fast=True, **kwargs)
    model = AutoModel.from_pretrained(
        registry["id"], use_safetensors=True, attn_implementation="eager", **kwargs
    ).eval()
    model.requires_grad_(False)
    load_seconds = time.perf_counter() - started
    started = time.perf_counter()
    index = encode_texts(model, tokenizer, [f"{r['label']}. {r['description']}" for r in catalog])
    catalog_seconds = time.perf_counter() - started
    unique = list(dict.fromkeys(r["text"] for r in rows))
    started = time.perf_counter()
    unique_vectors = encode_texts(model, tokenizer, unique)
    vector_by_text = dict(zip(unique, unique_vectors, strict=True))
    vectors = np.stack([vector_by_text[r["text"]] for r in rows])
    ranks, scores = rank_candidates(vectors, index)
    elapsed = time.perf_counter() - started
    dev = [i for i, r in enumerate(rows) if r["split"] == "dev" and lexical[i] is None]
    selected = select_cutoff([rows[i] for i in dev], ranks[dev], scores[dev], keys)
    cutoff = selected["cutoff"]
    semantic = [
        keys[int(ranks[i, 0])] if scores[i, 0] >= cutoff else None for i in range(len(rows))
    ]
    combined = [lexical[i] or semantic[i] for i in range(len(rows))]
    metrics = {}
    for split in splits:
        metrics[split] = {}
        groups = {
            "all": [i for i, r in enumerate(rows) if r["split"] == split],
            "corpus": [
                i for i, r in enumerate(rows) if r["split"] == split and r["origin"] == "corpus"
            ],
            "challenge": [
                i for i, r in enumerate(rows) if r["split"] == split and r["origin"] == "challenge"
            ],
            "alias_misses": [
                i for i, r in enumerate(rows) if r["split"] == split and lexical[i] is None
            ],
            "negated_mentions": [
                i for i, r in enumerate(rows) if r["split"] == split and r["polarity"] == "negative"
            ],
        }
        for group, ids in groups.items():
            subset = [rows[i] for i in ids]
            metrics[split][group] = {
                "embedding": retrieval_metrics(subset, ranks[ids], scores[ids], keys, cutoff),
                "alias": match_metrics(subset, [lexical[i] for i in ids]),
                "alias_first": match_metrics(subset, [combined[i] for i in ids]),
            }
    # No query cache in the latency measurement; fixed encoder + index, CPU FP32.
    dev_rows = [r for r in rows if r["split"] == "dev"]
    times = []
    for i in range(65):
        text = dev_rows[i % len(dev_rows)]["text"]
        started = time.perf_counter()
        vector = encode_texts(model, tokenizer, [text])
        rank_candidates(vector, index)
        if i >= 5:
            times.append((time.perf_counter() - started) * 1000)
    assets = {}
    for filename in ["model.safetensors", "config.json", "tokenizer.json", "tokenizer_config.json"]:
        cached = try_to_load_from_cache(registry["id"], filename, revision=registry["revision"])
        if not isinstance(cached, str):
            raise ValueError(f"Missing source asset: {filename}")
        assets[filename] = sha(Path(cached))
    output.mkdir(parents=True)
    np.save(output / "catalog-embeddings.npy", index, allow_pickle=False)
    np.save(output / "query-embeddings.npy", vectors, allow_pickle=False)
    predictions = [
        {
            "id": row["id"],
            "split": row["split"],
            "origin": row["origin"],
            "expected": row["expected"],
            "polarity": row["polarity"],
            "top_k": [
                {"key": keys[int(j)], "cosine": float(s)}
                for j, s in zip(ranks[i], scores[i], strict=True)
            ],
            "alias": lexical[i],
            "semantic": semantic[i],
            "alias_first": combined[i],
        }
        for i, row in enumerate(rows)
    ]
    (output / "predictions.json").write_text(
        json.dumps(predictions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    report = {
        "scope": (
            "development, gold-span-conditioned concept retrieval; not end-to-end extraction, "
            "confidence calibration or provider capability"
        ),
        "model": registry,
        "model_assets_sha256": assets,
        "catalog_version": catalog_document["version"],
        "catalog_declared_source": catalog_document["source"],
        "concepts": len(keys),
        "embedding_dimensions": int(index.shape[1]),
        "encoder_parameters": sum(p.numel() for p in model.parameters()),
        "counts": {
            "rows": len(rows),
            "unique_texts": len(unique),
            "corpus_queries": sum(map(len, splits.values())),
        },
        "sources_sha256": {
            p.relative_to(ROOT).as_posix(): sha(p, True)
            for p in [
                CATALOG,
                CHALLENGE,
                MANIFEST,
                REGISTRY,
                ROOT / catalog_document["resolved_source"],
                ROOT / "ml/uv.lock",
            ]
        },
        "code_sha256": {
            p.name: sha(p, True)
            for p in [
                Path(__file__),
                Path(__file__).with_name("semantic.py"),
                Path(__file__).with_name("data.py"),
            ]
        },
        "selection_scope": (
            "dev alias misses only, including curated dev challenge; "
            "test never used to choose cutoff"
        ),
        "selection_policy": (
            "precision >=0.95, negative FPR <=0.05, accepts >=5; "
            "maximize recall, ties lower cutoff; otherwise disable"
        ),
        "selected": selected,
        "dev_cutoff_sweep": [
            {
                "cutoff": cutoff,
                **retrieval_metrics([rows[i] for i in dev], ranks[dev], scores[dev], keys, cutoff),
            }
            for cutoff in (0.0, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.000001)
        ],
        "metrics": metrics,
        "false_matches": [
            {
                "id": p["id"],
                "split": p["split"],
                "origin": p["origin"],
                "expected": p["expected"],
                "predicted": p["semantic"],
                "cosine": p["top_k"][0]["cosine"],
            }
            for p in predictions
            if p["semantic"] is not None and p["semantic"] != p["expected"]
        ],
        "unsafe_dev_top1_examples": sorted(
            [
                {"id": p["id"], "origin": p["origin"], **p["top_k"][0]}
                for p in predictions
                if p["split"] == "dev" and p["expected"] is None and p["alias"] is None
            ],
            key=lambda p: (-p["cosine"], p["id"]),
        )[:20],
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_threads": 2,
            "device": "cpu",
            "dtype": "float32",
            "packages": {
                p: importlib.metadata.version(p)
                for p in ["torch", "transformers", "numpy", "pyyaml"]
            },
        },
        "load_seconds": load_seconds,
        "catalog_encode_seconds": catalog_seconds,
        "unique_query_encode_and_rank_seconds": elapsed,
        "sampled_rss_bytes": psutil.Process().memory_info().rss,
        "cpu_inference_ms": {
            "warmups": 5,
            "samples": len(times),
            "p50": float(np.percentile(times, 50)),
            "p95": float(np.percentile(times, 95)),
        },
        "artifact_sha256": {p.name: sha(p) for p in sorted(output.iterdir())},
        "provider_filters": False,
        "production_promotion": False,
    }
    (output / "metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    report = evaluate(args.output, args.offline)
    print(
        json.dumps(
            {
                "selected": report["selected"],
                "test_alias_misses": report["metrics"]["test"]["alias_misses"],
                "cpu_inference_ms": report["cpu_inference_ms"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
