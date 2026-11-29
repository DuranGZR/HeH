"""D49 M0 / review-only M3 pipeline benchmark with an isolated Torch-free ORT worker."""

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from heh_api.infrastructure.nlp.hybrid.confidence import ConfidencePolicy, apply_confidence_policy
from heh_api.infrastructure.nlp.hybrid.constraint_builder import (
    CandidateBatch,
    build_constraint_graph,
)
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from scripts.eval_m0_golden import compute_percentile
from scripts.nlp.d46_hybrid import _ROOT, _sha, _write
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records


class RuntimeClient:
    """Own and close a local runtime process; stderr cannot fill a blocked pipe."""

    def __init__(self, bundle: Path, variant: str) -> None:
        executable = (
            _ROOT / "ml/.venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
        )
        self.worker_pid: int | None = None
        self.log = tempfile.TemporaryFile(mode="w+", encoding="utf-8")  # noqa: SIM115 -- owned by this process context
        self.process = subprocess.Popen(  # noqa: S603 -- fixed module in the project-owned venv; no shell
            [
                str(executable),
                "-m",
                "heh_nlp.onnx_runtime",
                "--bundle",
                str(bundle.resolve()),
                "--variant",
                variant,
                "--parent-pid",
                str(os.getpid()),
            ],
            cwd=_ROOT / "ml",
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            text=True,
            encoding="utf-8",
        )

    def __enter__(self) -> Self:
        ready = self.receive()
        self.worker_pid = int(ready["pid"])
        if not ready.get("ready") or ready["torch_loaded"] or ready["transformers_loaded"]:
            self.close()
            raise ValueError("Runtime is not Torch/Transformers-free")
        return self

    def receive(self) -> dict[str, Any]:
        if self.process.stdout is None:
            raise RuntimeError("Runtime output unavailable")
        line = self.process.stdout.readline()
        if not line:
            self.log.seek(0)
            message = self.log.read()[-3000:]
            self.close()
            raise RuntimeError(f"Runtime terminated: {message}")
        value: dict[str, Any] = json.loads(line)
        return value

    def request(self, request: dict[str, str]) -> dict[str, Any]:
        if self.process.stdin is None:
            raise RuntimeError("Runtime input unavailable")
        # ASCII JSON is independent of Windows child-process stdio code pages.
        self.process.stdin.write(json.dumps(request, ensure_ascii=True) + "\n")
        self.process.stdin.flush()
        response = self.receive()
        if not response.get("ok"):
            raise RuntimeError(f"Runtime inference failed: {response.get('error')}")
        return response

    def close(self) -> None:
        if self.process.stdin is not None and not self.process.stdin.closed:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            if self.worker_pid is not None:
                os.kill(self.worker_pid, signal.SIGTERM)
            self.process.kill()
            self.process.wait(timeout=5)
        if self.process.stdout is not None:
            self.process.stdout.close()
        self.log.close()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


def benchmark(
    mode: str, bundle: Path, variant: str, policy_path: Path, output: Path
) -> dict[str, Any]:
    if output.exists():
        raise ValueError("Benchmark output already exists")
    _, splits = load_split_records()
    adapter = RuleBasedQueryUnderstandingAdapter()
    policy = ConfidencePolicy.model_validate_json(policy_path.read_text(encoding="utf-8"))
    if policy.manifest_sha256 != _sha(DEFAULT_SPLITS_PATH):
        raise ValueError("Policy corpus mismatch")
    if policy.calibration_enabled or any(t is not None for t in policy.thresholds.values()):
        raise ValueError("D49 quantized scores must not inherit approved PyTorch calibration")
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    if manifest["source_checkpoint_sha256"] != policy.checkpoint_sha256:
        raise ValueError("Policy checkpoint lineage mismatch")
    client = RuntimeClient(bundle, variant) if mode == "hybrid" else None
    counts: Counter[str] = Counter()
    reasons: Counter[str] = Counter()

    def run(query: str, source: str, record_counts: bool) -> None:
        baseline = adapter.parse(query, input_source="voice" if source == "voice" else "text")
        if client is None:
            if record_counts:
                counts["checked_records"] += 1
            return
        response = client.request({"query": baseline.intent.normalized_query})["decoded"]
        batch = CandidateBatch.model_validate(
            {
                "query": baseline.intent.normalized_query,
                "coordinate_space": "normalized_query",
                "checkpoint_sha256": manifest["source_checkpoint_sha256"],
                "invalid_bio": response["invalid_bio"],
                "spans": response["candidates"],
            }
        )
        graph = build_constraint_graph(
            query, batch, input_source="voice" if source == "voice" else "text"
        )
        decisions = apply_confidence_policy(graph, policy)
        if graph.rules != baseline:
            raise AssertionError("M3 changed the baseline rule graph")
        if record_counts:
            counts["unchanged_rule_graphs"] += 1
            counts.update(d.action for d in decisions)
            reasons.update(d.reason for d in decisions)

    try:
        if client is not None:
            client.__enter__()
        for rows in splits.values():
            for row in rows:
                run(row.query, row.input_source, True)
        times = []
        for i in range(65):
            row = splits["dev"][i % len(splits["dev"])]
            started = time.perf_counter()
            run(row.query, row.input_source, False)
            if i >= 5:
                times.append((time.perf_counter() - started) * 1000)
        memory = client.request({"op": "stats"}) if client is not None else None
    finally:
        if client is not None:
            client.close()
    values = sorted(times)
    result = {
        "mode": mode,
        "variant": variant if mode == "hybrid" else None,
        "counts": dict(counts),
        "reasons": dict(reasons),
        "cpu_inference_ms": {
            "warmups": 5,
            "samples": len(values),
            "p50": compute_percentile(values, 50),
            "p95": compute_percentile(values, 95),
        },
        "memory_sample": memory,
        "policy_sha256": _sha(policy_path),
        "bundle_manifest_sha256": _sha(bundle / "manifest.json"),
        "manifest_sha256": _sha(DEFAULT_SPLITS_PATH),
        "automatic_constraints": False,
        "scope": (
            "M3 is a review graph; latency includes two rule passes, worker IPC, tokenizer, "
            "ORT and policy; no network/provider"
        ),
        "torch_loaded_in_backend": "torch" in sys.modules,
        "transformers_loaded_in_backend": "transformers" in sys.modules,
    }
    _write(output, result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("rules", "hybrid"), required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--variant", choices=("fp32", "int8", "fp16"), default="fp32")
    parser.add_argument("--policy", type=Path, default=_ROOT / "docs/nlp/confidence-policy.v1.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = benchmark(args.mode, args.bundle, args.variant, args.policy, args.output)
    print(
        json.dumps(
            {
                "mode": args.mode,
                "variant": report["variant"],
                "timings": report["cpu_inference_ms"],
                "counts": report["counts"],
            }
        )
    )


if __name__ == "__main__":
    main()
