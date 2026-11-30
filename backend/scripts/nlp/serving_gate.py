"""D55 repeatable local TCP/ONNX gate; never promotes a model or collects user data."""

import argparse
import hashlib
import json
import socket
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Thread
from time import monotonic, perf_counter, sleep
from typing import Any

import httpx
import uvicorn
from fastapi import FastAPI

from heh_api.core.config import Settings
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app
from heh_api.services.model_registry import D50_FP32
from scripts.eval_m0_golden import DEFAULT_GOLDEN_PATH, compute_percentile, evaluate_golden
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _latency(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "p50_ms": round(compute_percentile(ordered, 50), 2),
        "p95_ms": round(compute_percentile(ordered, 95), 2),
        "max_ms": round(max(ordered), 2),
    }


@contextmanager
def _server(app: FastAPI) -> Iterator[str]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        started = monotonic()
        thread.start()
        worker = None
        try:
            while not server.started:
                if not thread.is_alive() or monotonic() - started > 20:
                    raise RuntimeError("Local gate server failed to start")
                sleep(0.01)
            worker = app.state.query_understanding_adapter._worker._process
            if worker is None or not app.state.nlp_flags.shadow_enabled:
                raise RuntimeError("The approved ONNX worker did not become ready")
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            if thread.is_alive():
                raise RuntimeError("Local server did not stop")
            if worker is not None:
                worker.wait(timeout=3)


def run_gate(bundle: Path) -> dict[str, Any]:
    _, splits = load_split_records()
    records = [record for group in splits.values() for record in group]
    golden = evaluate_golden(benchmark_http=False)
    app = create_app(
        Settings(env="test", log_level="INFO", nlp_mode="shadow", nlp_model_bundle=bundle)
    )
    rules = RuleBasedQueryUnderstandingAdapter()
    builder = TrendyolURLBuilder()
    timings: list[float] = []
    with _server(app) as base_url, httpx.Client(base_url=base_url, timeout=3) as client:
        for record in records:
            started = perf_counter()
            response = client.post(
                "/api/v1/search/parse",
                json={"text": record.query, "input_source": record.input_source},
            )
            timings.append((perf_counter() - started) * 1000)
            response.raise_for_status()
            result = response.json()
            expected = rules.parse(record.query, input_source=record.input_source)
            resolution = builder.build_resolution(expected.intent, app.state.mapping_snapshot)
            if (
                result["intent"] != expected.intent.model_dump(mode="json")
                or result["resolution"] != resolution.model_dump(mode="json")
                or result["warnings"] != list(expected.warnings)
                or result["confidence_state"] != expected.confidence_state
                or result["onnx_model_version"] != D50_FP32.version
            ):
                raise RuntimeError("Serving output differs from the locked M0/model contract")

        def burst(index: int) -> tuple[float, bool]:
            started = perf_counter()
            response = client.post(
                "/api/v1/search/parse", json={"text": records[index % len(records)].query}
            )
            elapsed = (perf_counter() - started) * 1000
            response.raise_for_status()
            return elapsed, response.json()["onnx_model_version"] == D50_FP32.version

        with ThreadPoolExecutor(max_workers=8) as executor:
            concurrent = list(executor.map(burst, range(64)))
        if not app.state.nlp_flags.shadow_enabled:
            raise RuntimeError("Burst disabled the model; inspect failover before acceptance")
        app.state.nlp_flags.disable()
        started = perf_counter()
        fallback = client.post("/api/v1/search/parse", json={"text": "siyah olmayan mont"})
        rollback_ms = (perf_counter() - started) * 1000
        fallback.raise_for_status()
        if (
            fallback.json()["nlp_mode"] != "rules"
            or fallback.json()["onnx_model_version"] is not None
            or client.get("/api/v1/health/ready").json()["nlp_mode"] != "rules"
        ):
            raise RuntimeError("Live rules rollback did not take effect")
    metrics = app.state.nlp_metrics.snapshot()
    compared = sum(success for _, success in concurrent)
    if (
        metrics["outcomes"]["compared"] != len(records) + compared
        or metrics["outcomes"]["busy"] != len(concurrent) - compared
        or metrics["outcomes"]["disabled"] != 1
    ):
        raise RuntimeError("Aggregate observations disagree with HTTP outcomes")
    sequential_latency = _latency(timings)
    burst_latency = _latency([elapsed for elapsed, _ in concurrent])
    passed = (
        golden.passed
        and sequential_latency["p95_ms"] <= 350
        and burst_latency["p95_ms"] <= 350
        and rollback_ms <= 350
    )
    return {
        "date": datetime.now(UTC).date().isoformat(),
        "scope": "local Windows/Linux CPU TCP gate; development data; no independent acceptance",
        "software_gate": "PASS" if passed else "FAIL",
        "decision": "RULES_ONLY",
        "default_mode": "rules",
        "hybrid_promotion": "NOT_APPROVED",
        "model_version": D50_FP32.version,
        "manifest_sha256": D50_FP32.manifest_sha256,
        "split_manifest_sha256": _sha(DEFAULT_SPLITS_PATH),
        "golden_sha256": _sha(DEFAULT_GOLDEN_PATH),
        "harness_sha256": _sha(Path(__file__)),
        "golden": {
            "queries": golden.total_queries,
            "gate_passed": golden.passed,
            "critical_price_f1": golden.price_f1,
            "negation_exact_accuracy": golden.negation_accuracy,
            "zero_negation_filter_leak": golden.zero_negation_leak,
            "overall_field_f1": golden.overall_field_f1,
        },
        "sequential": {
            "requests": len(records),
            "m0_contract_matches": len(records),
            **sequential_latency,
        },
        "burst": {"requests": 64, "clients": 8, "compared": compared, **burst_latency},
        "rollback_ms": round(rollback_ms, 2),
        "aggregate_metrics": metrics,
        "cleanup": "PASS",
        "remote_ci": "NOT_RUN",
        "independent_nlp_acceptance": "VERIFY_REQUIRED",
        "physical_device_acceptance": "VERIFY_REQUIRED",
        "release_gate": "BLOCKED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; preserve previous evidence and choose a new path")
    report = run_gate(args.bundle.resolve())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["software_gate"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
