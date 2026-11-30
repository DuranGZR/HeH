"""D76 isolated local TCP load test; bounded synthetic inputs, no external target or user data."""

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path
from typing import Any

import httpx
import psutil

from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.services.model_registry import D50_FP32
from scripts.eval_m0_golden import compute_percentile

QUERIES = (
    "3000 altı siyah erkek mont",
    "sony veya jbl kablosuz kulaklık",
    "siyah olmayan mont",
    "2500 ile 3500 arası ayakkabı",
    "en az 1000 en fazla 5000 lira laptop",
    "mavi bulaşık makinesi",
    "hem sony hem jbl kulaklık",
    "telefon istemiyorum kulaklık arıyorum",
)


def summarize(samples: list[float]) -> dict[str, float | int]:
    if not samples:
        raise ValueError("At least one measurement is required")
    ordered = sorted(samples)
    return {
        "samples": len(samples),
        "p50_ms": round(compute_percentile(ordered, 50), 3),
        "p95_ms": round(compute_percentile(ordered, 95), 3),
        "p99_ms": round(compute_percentile(ordered, 99), 3),
        "max_ms": round(max(samples), 3),
    }


def measure(bundle: Path | None, requests: int = 64) -> dict[str, Any]:
    if not 16 <= requests <= 1000:
        raise ValueError("Request count must be between 16 and 1000")
    rules = RuleBasedQueryUnderstandingAdapter()
    expected = {q: rules.parse(q).intent.model_dump(mode="json") for q in QUERIES}
    env = {k: v for k, v in os.environ.items() if not k.startswith("HEH_") and k != "DATABASE_URL"}
    with socket.socket() as port_socket:
        port_socket.bind(("127.0.0.1", 0))
        port = port_socket.getsockname()[1]
    env.update(
        {
            "HEH_ENV": "test",
            "HEH_API_HOST": "127.0.0.1",
            "HEH_API_PORT": str(port),
            "HEH_LOG_LEVEL": "ERROR",
            "HEH_NLP_MODE": "shadow" if bundle else "rules",
            "HEH_ENABLE_ACCOUNT_SYNC": "false",
            "HEH_SENTRY_DSN": "",
        }
    )
    if bundle:
        env["HEH_NLP_MODEL_BUNDLE"] = str(bundle.resolve())
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="heh-w16-server-") as directory:
        # No .env exists in this owned cwd; normal developer/provider settings cannot leak in.
        process = subprocess.Popen(
            [sys.executable, "-m", "heh_api"],
            cwd=directory,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        owner = psutil.Process(process.pid)
        report: dict[str, Any] = {}
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=3) as client:
                deadline = time.monotonic() + 25
                while True:
                    try:
                        ready = client.get("/api/v1/health/ready").json()
                        if ready["status"] == "ok":
                            break
                    except (httpx.HTTPError, ValueError):
                        pass
                    if process.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("Isolated API did not become ready")
                    time.sleep(0.025)
                expected_mode = "shadow" if bundle else "rules"
                if ready["nlp_mode"] != expected_mode or ready["db_status"] != "not_configured":
                    raise RuntimeError("Unexpected serving mode or database dependency")
                startup_ms = (time.perf_counter() - started) * 1000

                def parse(index: int) -> tuple[float, dict[str, Any]]:
                    query = QUERIES[index % len(QUERIES)]
                    before = time.perf_counter()
                    response = client.post("/api/v1/search/parse", json={"text": query})
                    elapsed = (time.perf_counter() - before) * 1000
                    response.raise_for_status()
                    body = response.json()
                    if body["intent"] != expected[query]:
                        raise RuntimeError("Load changed the locked rule intent")
                    return elapsed, body

                first_ms, first = parse(0)
                if bundle and first["onnx_model_version"] != D50_FP32.version:
                    raise RuntimeError("First request did not execute the approved model")
                peak_rss = 0
                cpu_seconds = 0.0
                levels: list[dict[str, Any]] = []
                for clients in (1, 4, 8):
                    processes = [owner, *owner.children(recursive=True)]
                    cpu_before = sum(sum(p.cpu_times()[:2]) for p in processes)
                    wall_start = time.perf_counter()
                    with ThreadPoolExecutor(max_workers=clients) as pool:
                        parsed = list(pool.map(parse, range(requests)))

                        def resolve(intent: dict[str, Any]) -> float:
                            before = time.perf_counter()
                            response = client.post(
                                "/api/v1/search/resolve",
                                json={"intent": intent},
                            )
                            elapsed = (time.perf_counter() - before) * 1000
                            response.raise_for_status()
                            if response.json()["intent"] != intent:
                                raise RuntimeError("Resolve changed the saved intent")
                            return elapsed

                        resolved = list(pool.map(resolve, [body["intent"] for _, body in parsed]))
                    elapsed_wall = time.perf_counter() - wall_start
                    cpu_after = sum(sum(p.cpu_times()[:2]) for p in processes if p.is_running())
                    rss = sum(p.memory_info().rss for p in processes if p.is_running())
                    peak_rss = max(peak_rss, rss)
                    cpu_seconds += max(0, cpu_after - cpu_before)
                    levels.append(
                        {
                            "clients": clients,
                            "parse": summarize([ms for ms, _ in parsed]),
                            "resolve": summarize(resolved),
                            "wall_seconds": round(elapsed_wall, 3),
                            "requests_per_second": round(2 * requests / elapsed_wall, 2),
                            "cpu_seconds": round(max(0, cpu_after - cpu_before), 3),
                            "sampled_rss_bytes": rss,
                            "model_comparisons": sum(
                                body["onnx_model_version"] is not None for _, body in parsed
                            ),
                        }
                    )
                if client.get("/api/v1/health/ready").json()["nlp_mode"] != expected_mode:
                    raise RuntimeError("Normal load unexpectedly disabled the model")
                failover: dict[str, Any] = {"scope": "rules_only"}
                if bundle:
                    workers = [
                        p
                        for p in owner.children(recursive=True)
                        if "heh_api.services.shadow_worker" in p.cmdline() and not p.children()
                    ]
                    if len(workers) != 1:
                        raise RuntimeError("Expected one isolated model worker")
                    workers[0].suspend()
                    fail_ms, fallback = parse(0)
                    if (
                        fallback["nlp_mode"] != "rules"
                        or fallback["onnx_model_version"] is not None
                    ):
                        raise RuntimeError("Suspended model failed to fall back within the request")
                    _, alive_workers = psutil.wait_procs(workers, timeout=3)
                    if alive_workers:
                        raise RuntimeError("Timed-out model worker survived fallback")
                    failover = {
                        "model_suspended_timeout_to_rules": "PASS",
                        "response_ms": round(fail_ms, 3),
                    }
                parse_budget = 350 if bundle else 200
                passed = all(
                    level["parse"]["p95_ms"] <= parse_budget and level["resolve"]["p95_ms"] <= 80
                    for level in levels
                )
                report = {
                    "scope": "LOCAL_TCP_SINGLE_API_PROCESS_AND_OPTIONAL_MODEL_WORKER",
                    "mode": expected_mode,
                    "startup_and_prewarm_ms": round(startup_ms, 3),
                    "first_parse_ms": round(first_ms, 3),
                    "levels": levels,
                    "cpu_seconds": round(cpu_seconds, 3),
                    "sampled_peak_rss_bytes": peak_rss,
                    "p95_budgets_ms": {"parse": parse_budget, "resolve": 80},
                    "software_gate": "PASS" if passed else "FAIL",
                    "failover": failover,
                    "rule_intent_equivalence": "PASS",
                    "remote_capacity_cost_and_devices": "VERIFY_REQUIRED",
                }
        finally:
            children = owner.children(recursive=True) if owner.is_running() else []
            for child in children:
                with suppress(psutil.NoSuchProcess):
                    child.kill()
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
            _, alive = psutil.wait_procs(children, timeout=3)
            if alive:
                raise RuntimeError("A measured model worker did not stop")
    report["cleanup"] = "PASS"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; choose a new report to preserve prior measurements")
    report = measure(args.bundle)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0 if report["software_gate"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
