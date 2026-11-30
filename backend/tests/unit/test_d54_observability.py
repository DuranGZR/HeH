"""D54 fixed-cardinality telemetry, PII boundary and artifact-independent rules rollback."""

import ast
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from heh_api.core.config import Settings
from heh_api.core.feature_flags import NLPFeatureFlags
from heh_api.core.logging import JsonRedactingFormatter
from heh_api.core.nlp_metrics import NLPMetrics
from heh_api.infrastructure.nlp.adapters.shadow import ShadowQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.main import create_app
from heh_api.services.model_registry import D50_FP32
from heh_api.services.shadow_process import ShadowFailure, ShadowProcess
from heh_api.services.shadow_worker import ShadowComparison


def _comparison() -> ShadowComparison:
    return ShadowComparison(
        model_version=D50_FP32.version, candidate_count=4, review_count=1, covered_count=2
    )


def test_metrics_are_cumulative_fixed_buckets_and_snapshots_are_independent() -> None:
    metrics = NLPMetrics()
    metrics.record("compared", duration_ms=25, comparison=_comparison())
    metrics.record("timeout", duration_ms=121)
    metrics.record("disabled")
    snapshot = metrics.snapshot()
    assert snapshot["outcomes"]["compared"] == snapshot["outcomes"]["timeout"] == 1
    assert snapshot["duration_ms"] == {
        "count": 2,
        "sum": 146,
        "max": 121,
        "cumulative_buckets_le": {"5": 0, "10": 0, "25": 1, "50": 1, "100": 1, "120": 1, "+Inf": 2},
    }
    assert (snapshot["candidates"], snapshot["review"], snapshot["covered_by_rule"]) == (4, 1, 2)
    snapshot["outcomes"]["compared"] = 999
    snapshot["duration_ms"]["cumulative_buckets_le"]["5"] = 999
    assert metrics.snapshot()["outcomes"]["compared"] == 1
    assert metrics.snapshot()["duration_ms"]["cumulative_buckets_le"]["5"] == 0


def test_concurrent_recording_does_not_lose_counts() -> None:
    metrics = NLPMetrics()
    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda _: metrics.record("busy", duration_ms=1), range(1000)))
    result = metrics.snapshot()
    assert result["outcomes"]["busy"] == result["duration_ms"]["count"] == 1000
    assert len(result["outcomes"]) == len(result["duration_ms"]["cumulative_buckets_le"]) == 7


@pytest.mark.parametrize("duration", [-1, float("nan"), float("inf")])
def test_invalid_durations_are_rejected_without_increment(duration: float) -> None:
    metrics = NLPMetrics()
    with pytest.raises(ValueError):
        metrics.record("busy", duration_ms=duration)
    assert metrics.snapshot()["outcomes"]["busy"] == 0


def test_arbitrary_labels_and_inconsistent_comparisons_are_rejected() -> None:
    metrics = NLPMetrics()
    with pytest.raises(ValueError):
        metrics.record("private query")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        metrics.record("compared")
    with pytest.raises(ValueError):
        metrics.record("timeout", comparison=_comparison())


def test_aggregate_emission_is_bounded_and_contains_only_safe_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    metrics = NLPMetrics()
    with caplog.at_level(logging.INFO, logger="heh_api"):
        for _ in range(63):
            metrics.record("busy", duration_ms=1)
        assert not [r for r in caplog.records if r.getMessage() == "nlp_shadow_metrics"]
        metrics.record("busy", duration_ms=1)
        metrics.flush(force=True)
    records = [r for r in caplog.records if r.getMessage() == "nlp_shadow_metrics"]
    assert len(records) == 1
    payload = json.loads(JsonRedactingFormatter().format(records[0]))["shadow_metrics"]
    assert set(payload) == {
        "process_id",
        "candidate_model_version",
        "parser_version",
        "manifest_sha256",
        "outcomes",
        "duration_ms",
        "candidates",
        "review",
        "covered_by_rule",
    }
    assert payload["outcomes"]["busy"] == 64


@pytest.mark.parametrize("outcome", ["compared", "busy", "timeout", "private email@example.com"])
def test_adapter_records_outcomes_without_query_or_exception(
    outcome: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    worker = ShadowProcess(tmp_path)

    def compare(query: str, source: Any) -> ShadowComparison:
        if outcome == "compared":
            return _comparison()
        raise ShadowFailure(outcome)

    monkeypatch.setattr(worker, "compare", compare)
    flags = NLPFeatureFlags(shadow_enabled=True, stop_shadow=worker.close)
    metrics = NLPMetrics()
    adapter = ShadowQueryUnderstandingAdapter(worker, flags, metrics)
    query = "Duran 05551234567 duran@example.com mont"
    result = adapter.analyze(query)
    assert result.rules == RuleBasedQueryUnderstandingAdapter().parse(query)
    expected = outcome if outcome in {"compared", "busy", "timeout"} else "error"
    assert metrics.snapshot()["outcomes"][expected] == 1
    assert not any(
        value in json.dumps(metrics.snapshot()) for value in ("Duran", "05551234567", "email@")
    )
    flags.disable()
    adapter.analyze(query)
    assert metrics.snapshot()["outcomes"]["disabled"] == 1


def test_rules_rollback_never_constructs_model_worker_even_with_bad_bundle(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        pytest.fail("Rules rollback must not create a model worker")

    monkeypatch.setattr("heh_api.main.ShadowProcess", forbidden)
    app = create_app(Settings(env="test", nlp_mode="rules", nlp_model_bundle=tmp_path / "missing"))
    with TestClient(app) as client:
        response = client.post("/api/v1/search/parse", json={"text": "laptop 2000 tl altında"})
        assert response.status_code == 200
        assert response.json()["nlp_mode"] == "rules"
        assert response.json()["onnx_model_version"] is None
        assert sum(app.state.nlp_metrics.snapshot()["outcomes"].values()) == 0


def test_failed_shadow_start_is_observable_and_falls_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(ShadowProcess, "start", lambda _: False)
    app = create_app(Settings(env="test", nlp_mode="shadow", nlp_model_bundle=tmp_path))
    with caplog.at_level(logging.INFO, logger="heh_api"), TestClient(app) as client:
        assert client.get("/api/v1/health/ready").json()["nlp_mode"] == "rules"
        assert app.state.nlp_metrics.snapshot()["outcomes"]["startup_unavailable"] == 1
    assert any(r.getMessage() == "nlp_shadow_metrics" for r in caplog.records)


def test_serving_source_has_no_training_framework_imports() -> None:
    source = Path(__file__).resolve().parents[2] / "src/heh_api"
    forbidden = {"torch", "transformers", "heh_nlp", "sklearn"}
    for path in source.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert all(alias.name.split(".")[0] not in forbidden for alias in node.names)
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden
