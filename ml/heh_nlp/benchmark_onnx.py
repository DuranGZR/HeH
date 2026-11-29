"""Isolated D49 worker: compare identical single-query workloads in separate processes."""

import argparse
import hashlib
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import psutil
from tokenizers import Tokenizer

from heh_nlp.data import MANIFEST, load_splits
from heh_nlp.onnx_runtime import OnnxRuntime, decode_outputs, encode_query, file_sha


class TorchReference:
    def __init__(self, experiment, bundle):
        from heh_nlp.predict import load_checkpoint

        self.model, _, _, entry = load_checkpoint(experiment)
        self.manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
        if entry["checkpoint_sha256"] != self.manifest["source_checkpoint_sha256"]:
            raise ValueError("Torch reference and ONNX checkpoint lineage differ")
        self.tokenizer = Tokenizer.from_file(str(bundle / "tokenizer/tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()

    def run(self, query):
        import torch

        encoding = encode_query(self.tokenizer, query, self.manifest["max_length"])
        inputs = {
            "input_ids": torch.tensor([encoding.ids]),
            "attention_mask": torch.tensor([encoding.attention_mask]),
        }
        with torch.inference_mode():
            logits = self.model(**inputs)
        outputs = [logits[name].cpu().numpy() for name in ("slots", "category", "ood")]
        return (
            encoding,
            outputs,
            decode_outputs(encoding, outputs, self.manifest["categories"], query),
        )


def benchmark(bundle, engine, experiment, normalized_path, output):
    if output.exists():
        raise ValueError("Benchmark output already exists")
    _, splits = load_splits()
    started = time.perf_counter()
    runtime = (
        TorchReference(experiment, bundle) if engine == "torch" else OnnxRuntime(bundle, engine)
    )
    startup = time.perf_counter() - started
    normalized = json.loads(normalized_path.read_text(encoding="utf-8"))
    if (
        normalized["manifest_sha256"]
        != hashlib.sha256(MANIFEST.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    ):
        raise ValueError("Normalized corpus manifest mismatch")
    by_id = {row["id"]: row["query"] for row in normalized["records"]}
    if len(by_id) != len(normalized["records"]) or set(by_id) != {
        r["id"] for rows in splits.values() for r in rows
    }:
        raise ValueError("Normalized input ID coverage mismatch")
    records = []
    process = psutil.Process()
    baseline_rss = process.memory_info().rss
    sampled_peak = baseline_rss
    for view in ("raw", "normalized"):
        for split, rows in splits.items():
            for row in rows:
                query = row["query"] if view == "raw" else by_id[row["id"]]
                _, outputs, decoded = runtime.run(query)
                records.append(
                    {
                        "id": row["id"],
                        "split": split,
                        "view": view,
                        "query": query,
                        "decoded": decoded,
                        "logits": [v.tolist() for v in outputs],
                    }
                )
                sampled_peak = max(sampled_peak, process.memory_info().rss)
    timings = {}
    for view in ("raw", "normalized"):
        samples = []
        for i in range(65):
            row = splits["dev"][i % len(splits["dev"])]
            query = row["query"] if view == "raw" else by_id[row["id"]]
            started = time.perf_counter()
            runtime.run(query)
            if i >= 5:
                samples.append((time.perf_counter() - started) * 1000)
        timings[view] = {
            "warmups": 5,
            "samples": len(samples),
            "p50": float(np.percentile(samples, 50)),
            "p95": float(np.percentile(samples, 95)),
        }
    memory = process.memory_info()
    report = {
        "engine": engine,
        "status": "complete",
        "startup_seconds": startup,
        "rss_after_load_bytes": baseline_rss,
        "sampled_peak_rss_bytes": sampled_peak,
        "os_peak_working_set_bytes": getattr(memory, "peak_wset", None),
        "timings": timings,
        "torch_loaded": "torch" in sys.modules,
        "transformers_loaded": "transformers" in sys.modules,
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_threads": 2,
        },
        "normalized_inputs_sha256": file_sha(normalized_path),
        "bundle_manifest_sha256": file_sha(bundle / "manifest.json"),
        "records": records,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--engine", choices=("torch", "fp32", "int8", "fp16"), required=True)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--normalized", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = benchmark(args.bundle, args.engine, args.experiment, args.normalized, args.output)
    print(
        json.dumps(
            {
                "engine": args.engine,
                "timings": report["timings"],
                "rss": report["sampled_peak_rss_bytes"],
                "torch_loaded": report["torch_loaded"],
            }
        )
    )


if __name__ == "__main__":
    main()
