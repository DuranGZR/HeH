"""D49 parity and quality report; runtime parity never implies product filter acceptance."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from heh_nlp.data import MANIFEST, load_splits
from heh_nlp.metrics import entity_counts, score
from heh_nlp.onnx_runtime import file_sha


def parity(reference, candidate):
    def identity(row):
        return row["view"], row["id"]

    if [identity(r) for r in reference] != [identity(r) for r in candidate]:
        raise ValueError("Parity inputs must have identical IDs, order and coordinate view")
    result = {}
    for view in ("raw", "normalized"):
        pairs = [(a, b) for a, b in zip(reference, candidate, strict=True) if a["view"] == view]
        if not pairs:
            raise ValueError("Both coordinate views are required")
        counts = Counter()
        words = word_equal = 0
        max_error = {key: 0.0 for key in ["slots", "category", "ood"]}
        span_counts = Counter(tp=0, fp=0, fn=0)
        changed = []
        for expected, actual in pairs:
            if expected["query"] != actual["query"]:
                raise ValueError("Parity query text changed")
            a, b = expected["decoded"], actual["decoded"]
            for key in ("spans", "category", "ood"):
                counts[key] += a[key] == b[key]
            if a["spans"] != b["spans"]:
                changed.append(expected["id"])
            if len(a["word_labels"]) != len(b["word_labels"]):
                raise ValueError("Word alignment changed")
            words += len(a["word_labels"])
            word_equal += sum(
                x == y for x, y in zip(a["word_labels"], b["word_labels"], strict=True)
            )
            span_counts.update(entity_counts(a["spans"], b["spans"]))
            for key, x, y in zip(max_error, expected["logits"], actual["logits"], strict=True):
                x, y = np.asarray(x), np.asarray(y)
                if x.shape != y.shape or not np.isfinite(y).all():
                    raise ValueError("Runtime output shape or finite check failed")
                max_error[key] = max(max_error[key], float(np.max(np.abs(x - y))))
        agreement = {key: counts[key] / len(pairs) for key in ("spans", "category", "ood")}
        result[view] = {
            "n": len(pairs),
            "agreement": agreement,
            "word_label_agreement": word_equal / words,
            "span_counts": dict(span_counts),
            "max_absolute_logit_error": max_error,
            "changed_span_ids": changed,
            "parity_pass": all(value >= 0.995 for value in agreement.values()),
        }
    return result


def summarize(bundle, directory, m0_path, m1_path, output):
    if output.exists():
        raise ValueError("Ablation output already exists")
    _, splits = load_splits()
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    reference = json.loads((directory / "d49-torch.json").read_text(encoding="utf-8"))
    reports = {
        variant: json.loads((directory / f"d49-{variant}.json").read_text(encoding="utf-8"))
        for variant in ("fp32", "int8", "fp16")
    }
    for name, report in {"torch": reference, **reports}.items():
        if report["bundle_manifest_sha256"] != file_sha(bundle / "manifest.json"):
            raise ValueError("Runtime bundle changed during comparison")
        if report["normalized_inputs_sha256"] != reference["normalized_inputs_sha256"]:
            raise ValueError("Normalized runtime corpus differs")
        if name != "torch" and (report["torch_loaded"] or report["transformers_loaded"]):
            raise ValueError("ONNX worker imported a training framework")
    m0 = json.loads(m0_path.read_text(encoding="utf-8"))
    m1 = json.loads(m1_path.read_text(encoding="utf-8"))
    if m1["manifest_sha256"] != m0["manifest_sha256"]:
        raise ValueError("M1 corpus differs")
    if (
        m0["manifest_sha256"]
        != hashlib.sha256(MANIFEST.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    ):
        raise ValueError("M0 corpus differs")
    quality = {
        "M0": {s: score(rows, m0["predictions"][s]) for s, rows in splits.items()},
        "M1": {s: score(rows, m1["predictions"][s]) for s, rows in splits.items()},
    }
    for value in quality["M0"].values():
        value["slots"] = {"candidate_surface": value["slots"]["candidate_surface"]}
    for name, report in {
        "M2_torch": reference,
        **{f"M2_{k}": v for k, v in reports.items()},
    }.items():
        raw = {
            r["id"]: {"id": r["id"], **r["decoded"]}
            for r in report["records"]
            if r["view"] == "raw"
        }
        quality[name] = {s: score(rows, [raw[r["id"]] for r in rows]) for s, rows in splits.items()}
    results = {}
    for variant, report in reports.items():
        descriptor = manifest["models"][variant]
        if file_sha(bundle / descriptor["file"]) != descriptor["sha256"]:
            raise ValueError("ONNX model hash mismatch")
        measured = parity(reference["records"], report["records"])
        results[variant] = {
            "parity": measured,
            "timings": report["timings"],
            "sampled_peak_rss_bytes": report["sampled_peak_rss_bytes"],
            "rss_after_load_bytes": report["rss_after_load_bytes"],
            "os_peak_working_set_bytes": report["os_peak_working_set_bytes"],
            "startup_seconds": report["startup_seconds"],
            "artifact": descriptor,
            "runtime_candidate": all(v["parity_pass"] for v in measured.values())
            and all(t["p95"] <= 50 for t in report["timings"].values()),
        }
    pipeline_m0 = json.loads((directory / "d49-m0-pipeline.json").read_text(encoding="utf-8"))
    pipelines = {"M0": pipeline_m0}
    for variant in reports:
        pipeline = json.loads((directory / f"d49-m3-{variant}.json").read_text(encoding="utf-8"))
        if pipeline["bundle_manifest_sha256"] != file_sha(bundle / "manifest.json") or pipeline[
            "counts"
        ]["unchanged_rule_graphs"] != sum(map(len, splits.values())):
            raise ValueError("M3 provenance or rule graph invariant failed")
        if (
            pipeline["automatic_constraints"]
            or pipeline["torch_loaded_in_backend"]
            or pipeline["transformers_loaded_in_backend"]
        ):
            raise ValueError("M3 unexpectedly enabled a filter or training framework")
        pipelines[f"M3_{variant}"] = pipeline
        quality[f"M3_{variant}"] = quality["M0"]
    result = {
        "scope": (
            "development raw gold metrics and normalized runtime parity; no independent acceptance"
        ),
        "runtime_gate": {
            "minimum_query_span_category_ood_agreement": 0.995,
            "cpu_p95_budget_ms": 50,
        },
        "variants": results,
        "quality": quality,
        "pipelines": pipelines,
        "m3_quality_scope": (
            "active hard graphs equal M0 on every record; "
            "pending review mentions are not active predicates"
        ),
        "torch": {
            k: reference[k]
            for k in [
                "timings",
                "sampled_peak_rss_bytes",
                "rss_after_load_bytes",
                "os_peak_working_set_bytes",
                "startup_seconds",
            ]
        },
        "m1": {k: m1[k] for k in ["cpu_inference_ms", "sampled_rss_bytes", "checkpoint_bytes"]},
        "source_checkpoint_sha256": manifest["source_checkpoint_sha256"],
        "environment": reference["environment"],
        "normalized_inputs_sha256": reference["normalized_inputs_sha256"],
        "code_sha256": {
            name: file_sha(Path(__file__).with_name(name))
            for name in (
                "export_onnx.py",
                "onnx_runtime.py",
                "benchmark_onnx.py",
                "benchmark_linear.py",
                "onnx_ablation.py",
                "bio.py",
            )
        },
        "bundle_manifest_sha256": file_sha(bundle / "manifest.json"),
        "input_reports_sha256": {
            str(path): file_sha(path)
            for path in [
                m0_path,
                m1_path,
                directory / "d49-torch.json",
                *[directory / f"d49-{name}.json" for name in reports],
                directory / "d49-m0-pipeline.json",
                *[directory / f"d49-m3-{name}.json" for name in reports],
            ]
        },
        "automatic_filter_promotion": False,
        "limits": [
            "M1 has no slot head",
            "M0 uses conservative router policy and normalized candidate surfaces",
            "M3 review graph has no approved new active predicates after D48",
            "allocator/process RSS are not model-only or mobile RAM",
            "FP16/INT8 scores require independent calibration before serving",
        ],
    }
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--m0", type=Path, required=True)
    parser.add_argument("--m1", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = summarize(args.bundle, args.directory, args.m0, args.m1, args.output)
    print(
        json.dumps(
            {
                k: {
                    "runtime_candidate": v["runtime_candidate"],
                    "agreement": {view: p["agreement"] for view, p in v["parity"].items()},
                }
                for k, v in report["variants"].items()
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
