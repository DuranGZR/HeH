"""D45 compare locked development splits; never promotes a model to production."""

import argparse
import hashlib
import json
import pickle
from pathlib import Path

import numpy as np

from heh_nlp.data import MANIFEST, ROOT, load_splits
from heh_nlp.data_collator import SLOT_FIELDS
from heh_nlp.metrics import candidate_key, score


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def misses(rows, baseline, candidate):
    if not ([r["id"] for r in rows] == [r["id"] for r in baseline] == [r["id"] for r in candidate]):
        raise ValueError("Candidate IDs do not match split")
    missed = recovered = introduced = 0
    details = []
    for row, rules, ml in zip(rows, baseline, candidate, strict=True):
        gold = {
            candidate_key(s["field"], row["query"][s["start"] : s["end"]])
            for s in row["spans"]
            if s["field"] in SLOT_FIELDS
        }
        known = {tuple(key) for key in rules["candidate_keys"]}
        proposed = {candidate_key(f, row["query"][s:e]) for f, s, e in ml["spans"]}
        missing = gold - known
        recovered_here = proposed & missing
        new_false = proposed - gold - known
        missed += len(missing)
        recovered += len(recovered_here)
        introduced += len(new_false)
        if missing or new_false:
            details.append(
                {
                    "id": row["id"],
                    "m0_missed": sorted(missing),
                    "recovered": sorted(recovered_here),
                    "new_false_candidates": sorted(new_false),
                }
            )
    return {
        "m0_missed_candidates": missed,
        "recovered_by_ml": recovered,
        "recovery_recall": recovered / missed if missed else None,
        "new_false_candidates_vs_m0": introduced,
        "details": details,
    }


def compare(m0_path, m1_directory, m2_directories, output):
    if output.exists():
        raise ValueError("Comparison output already exists")
    _, splits = load_splits()
    manifest_hash = hashlib.sha256(MANIFEST.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    m0 = read_json(m0_path)
    m1 = read_json(m1_directory / "metrics.json")
    if m0["manifest_sha256"] != manifest_hash or m1["manifest_sha256"] != manifest_hash:
        raise ValueError("M0/M1 corpus provenance differs")
    artifact = (m1_directory / "model.pkl").read_bytes()
    if hashlib.sha256(artifact).hexdigest() != m1["artifact_sha256"]:
        raise ValueError("M1 checkpoint hash mismatch")
    # This is our own local M1 artifact, never an arbitrary downloaded pickle.
    linear = pickle.loads(artifact)
    predictions = {"M0": m0["predictions"], "M1": {}}
    costs = {
        "M0": {
            "cpu_inference_ms": {
                "p50": float(np.percentile(m0["inference_ms_samples"], 50)),
                "p95": float(np.percentile(m0["inference_ms_samples"], 95)),
            }
        },
        "M1": {
            "artifact_bytes": m1["artifact_bytes"],
            "training_seconds": m1["training_wall_seconds"],
            "inference_ms_historical": m1["inference_ms"],
            "memory_scope": m1["memory_limit"],
        },
    }
    for split, rows in splits.items():
        matrix = linear["vectorizer"].transform([r["query"] for r in rows])
        categories = linear["classifiers"]["category"].predict(matrix)
        ood = linear["classifiers"]["ood"].predict(matrix)
        predictions["M1"][split] = [
            {"id": r["id"], "category": str(c), "ood": str(o)}
            for r, c, o in zip(rows, categories, ood, strict=True)
        ]
    source_hashes = {
        str(m0_path): hashlib.sha256(m0_path.read_bytes()).hexdigest(),
        str(m1_directory / "metrics.json"): hashlib.sha256(
            (m1_directory / "metrics.json").read_bytes()
        ).hexdigest(),
    }
    for directory in m2_directories:
        report = read_json(directory / "metrics.json")
        if len(report["curve"]) != report["config"]["epochs"]:
            raise ValueError("Incomplete transformer training budget")
        if report["manifest_sha256"] != manifest_hash or not report["checkpoint_reload_parity"]:
            raise ValueError("Transformer provenance or checkpoint reload check failed")
        checkpoint = directory / "model.safetensors"
        if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != report["checkpoint_sha256"]:
            raise ValueError("Transformer checkpoint hash mismatch")
        pred_path = directory / "predictions.json"
        if (
            hashlib.sha256(pred_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            != report["prediction_sha256"]
        ):
            raise ValueError("Transformer prediction hash mismatch")
        name = report["model"]
        if name in predictions:
            raise ValueError("Duplicate model in comparison")
        predictions[name] = read_json(pred_path)
        costs[name] = {
            k: report[k]
            for k in (
                "checkpoint_bytes",
                "training_seconds",
                "sampled_training_peak_rss_bytes",
                "gpu_peak_allocated_bytes",
                "cpu_inference_ms",
                "best_epoch",
                "checkpoint_sha256",
            )
        }
        source_hashes[str(directory / "metrics.json")] = hashlib.sha256(
            (directory / "metrics.json").read_bytes()
        ).hexdigest()
    expected_models = {m["id"] for m in read_json(ROOT / "ml/models/registry.json")["models"]}
    if set(predictions) - {"M0", "M1"} != expected_models:
        raise ValueError("Gate C requires both registered transformer experiments")
    results = {
        name: {split: score(rows, preds[split]) for split, rows in splits.items()}
        for name, preds in predictions.items()
    }
    for metrics in results["M0"].values():
        metrics["slots"] = {"candidate_surface": metrics["slots"]["candidate_surface"]}
    recovery = {
        name: {s: misses(splits[s], predictions["M0"][s], pred[s]) for s in ("dev", "test")}
        for name, pred in predictions.items()
        if name not in ("M0", "M1")
    }
    errors = {
        name: {
            s: [
                r["id"]
                for r, p in zip(splits[s], pred[s], strict=True)
                if (r["category_key"] or "__unknown__") != p["category"]
                or ("ood" if r["is_ood"] else "in_domain") != p["ood"]
            ]
            for s in ("dev", "test")
        }
        for name, pred in predictions.items()
    }
    result = {
        "scope": (
            "development only; all 625 queries have been seen in development; "
            "no independent acceptance"
        ),
        "manifest_sha256": manifest_hash,
        "source_reports_sha256": source_hashes,
        "models": results,
        "costs": costs,
        "candidate_recovery": recovery,
        "category_or_ood_error_ids": errors,
        "gate_c": "OFFLINE_EXPERIMENTS_COMPLETE",
        "production_promotion": False,
        "limits": [
            "M1 has no slot head",
            "M0 candidate surfaces use normalized text; no raw-span or canonical AST equivalence",
            "M1 historical timing uses three heads; others have different task coverage",
            "one seed; 5 OOD test queries; sampled RSS is not an OS peak",
            "checkpoint selection uses dev only; test was not used for hyperparameter selection",
            "real device/STT/provider and independent acceptance remain open",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m0", type=Path, required=True)
    parser.add_argument("--m1", type=Path, required=True)
    parser.add_argument("--m2", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.m0, args.m1, args.m2, args.output)
    print(json.dumps({"gate_c": result["gate_c"], "production_promotion": False}))


if __name__ == "__main__":
    main()
