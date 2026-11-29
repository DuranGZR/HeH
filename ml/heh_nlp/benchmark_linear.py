"""D49 isolated benchmark of our own hashed M1 checkpoint; no transformer import."""

import argparse
import hashlib
import json
import pickle
import time
from pathlib import Path

import numpy as np
import psutil

from heh_nlp.data import MANIFEST, load_splits


def benchmark(experiment, output):
    if output.exists():
        raise ValueError("Output already exists")
    report = json.loads((experiment / "metrics.json").read_text(encoding="utf-8"))
    raw = (experiment / "model.pkl").read_bytes()
    manifest_hash = hashlib.sha256(MANIFEST.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if report["manifest_sha256"] != manifest_hash:
        raise ValueError("M1 corpus manifest mismatch")
    if hashlib.sha256(raw).hexdigest() != report["artifact_sha256"]:
        raise ValueError("M1 checkpoint hash mismatch")
    # Only our own locally trained, hash-checked artifact is accepted here.
    model = pickle.loads(raw)
    _, splits = load_splits()

    def predict(query):
        matrix = model["vectorizer"].transform([query])
        return {task: str(clf.predict(matrix)[0]) for task, clf in model["classifiers"].items()}

    predictions = {
        s: [{"id": row["id"], **predict(row["query"])} for row in rows]
        for s, rows in splits.items()
    }
    timings = []
    for i in range(65):
        started = time.perf_counter()
        predict(splits["dev"][i % len(splits["dev"])]["query"])
        if i >= 5:
            timings.append((time.perf_counter() - started) * 1000)
    result = {
        "manifest_sha256": manifest_hash,
        "predictions": predictions,
        "checkpoint_sha256": report["artifact_sha256"],
        "checkpoint_bytes": len(raw),
        "cpu_inference_ms": {
            "warmups": 5,
            "samples": 60,
            "p50": float(np.percentile(timings, 50)),
            "p95": float(np.percentile(timings, 95)),
        },
        "sampled_rss_bytes": psutil.Process().memory_info().rss,
        "scope": "M1 TF-IDF plus category/intent/OOD; no slot head",
    }
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = benchmark(args.experiment, args.output)
    print(
        json.dumps(
            {"cpu_inference_ms": report["cpu_inference_ms"], "rss": report["sampled_rss_bytes"]}
        )
    )


if __name__ == "__main__":
    main()
