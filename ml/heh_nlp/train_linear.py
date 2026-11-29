"""W9/D42: fixed-budget char TF-IDF baseline. All existing splits are development data."""

import argparse
import hashlib
import importlib.metadata
import json
import pickle
import platform
import subprocess
import time
import tracemalloc
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score

from heh_nlp.data import MANIFEST, ROOT, TASKS, load_splits, target


def train(manifest_path: Path, output: Path, seed: int = 42) -> dict:
    if output.exists():
        raise ValueError("Output directory already exists; use a new experiment directory")
    manifest, splits = load_splits(manifest_path)
    tracemalloc.start()
    started = time.perf_counter()
    cpu_started = time.process_time()
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(3, 5), sublinear_tf=True)
    matrices = {"train": vectorizer.fit_transform([r["query"] for r in splits["train"]])}
    for name in ("dev", "test"):
        matrices[name] = vectorizer.transform([r["query"] for r in splits[name]])
    classifiers = {}
    metrics = {}
    for task in TASKS:
        model = LogisticRegression(C=4.0, class_weight="balanced", max_iter=1000, random_state=seed)
        model.fit(matrices["train"], [target(r, task) for r in splits["train"]])
        classifiers[task] = model
        metrics[task] = {}
        for name, rows in splits.items():
            truth = [target(r, task) for r in rows]
            predictions = model.predict(matrices[name]).tolist()
            metrics[task][name] = {
                "n": len(rows),
                "accuracy": accuracy_score(truth, predictions),
                "macro_f1": f1_score(truth, predictions, average="macro", zero_division=0),
                "per_class": classification_report(
                    truth, predictions, output_dict=True, zero_division=0
                ),
                "errors": [
                    {"id": r["id"], "expected": y, "predicted": p}
                    for r, y, p in zip(rows, truth, predictions, strict=True)
                    if y != p
                ],
            }
    elapsed = time.perf_counter() - started
    cpu_elapsed = time.process_time() - cpu_started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    timings = []
    for row in splits["dev"]:
        t0 = time.perf_counter()
        matrix = vectorizer.transform([row["query"]])
        for model in classifiers.values():
            model.predict(matrix)
        timings.append((time.perf_counter() - t0) * 1000)
    output.mkdir(parents=True)
    artifact = pickle.dumps({"vectorizer": vectorizer, "classifiers": classifiers})
    (output / "model.pkl").write_bytes(artifact)
    report = {
        "model": "M1-char-tfidf-logistic",
        "seed": seed,
        "evaluation_scope": "development_only; not independent acceptance; no production promotion",
        "split_counts": {name: len(rows) for name, rows in splits.items()},
        "manifest_sha256": hashlib.sha256(
            manifest_path.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "training_code_sha256": {
            path.name: hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for path in (Path(__file__), Path(__file__).with_name("data.py"))
        },
        "uv_lock_sha256": hashlib.sha256(
            (ROOT / "ml/uv.lock").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "sources": manifest["source_files"],
        "git_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "working_tree_dirty": bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
        ),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                p: importlib.metadata.version(p) for p in ("scikit-learn", "numpy", "scipy")
            },
        },
        "training_wall_seconds": elapsed,
        "training_cpu_seconds": cpu_elapsed,
        "python_tracemalloc_peak_bytes": peak,
        "memory_limit": "tracemalloc excludes native allocations; not total process RAM",
        "artifact_bytes": len(artifact),
        "artifact_sha256": hashlib.sha256(artifact).hexdigest(),
        "inference_ms": {
            "p50": float(np.percentile(timings, 50)),
            "p95": float(np.percentile(timings, 95)),
        },
        "metrics": metrics,
    }
    (output / "metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    report = train(args.manifest, args.output, args.seed)
    print(
        json.dumps(
            {
                task: {s: m["macro_f1"] for s, m in report["metrics"][task].items()}
                for task in TASKS
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
