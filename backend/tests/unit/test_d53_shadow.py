"""D53: real process deadlines, bounded admission, kill switch and PII-free shadow results."""

import json
import logging
import subprocess
import sys
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from time import monotonic
from typing import Any

import psutil
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from heh_api.core.config import Settings
from heh_api.core.feature_flags import NLPFeatureFlags
from heh_api.core.logging import JsonRedactingFormatter
from heh_api.infrastructure.nlp.adapters.shadow import ShadowQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.main import create_app
from heh_api.services.model_registry import D50_FP32
from heh_api.services.shadow_process import ShadowFailure, ShadowProcess


@pytest.fixture
def worker_factory(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[str], ShadowProcess]]:
    popen = subprocess.Popen
    processes: list[subprocess.Popen[str]] = []
    workers: list[ShadowProcess] = []

    def create(action: str) -> ShadowProcess:
        code = (
            "import sys,json,time\nprint('{\"ready\":true}',flush=True)\n"
            "for line in sys.stdin:\n " + action + "\n"
        )

        def spawn(args: Any, **kwargs: Any) -> subprocess.Popen[str]:
            process = popen([sys.executable, "-u", "-c", code], **kwargs)
            processes.append(process)
            return process

        monkeypatch.setattr(subprocess, "Popen", spawn)
        worker = ShadowProcess(Path("unused-by-fake-process"))
        workers.append(worker)
        assert worker.start()
        return worker

    yield create
    for worker in workers:
        worker.close()
    for process in processes:
        assert process.wait(timeout=3) is not None


def _success() -> str:
    result = dict(
        model_version=D50_FP32.version, candidate_count=3, review_count=1, covered_count=2
    )
    return f"print({json.dumps(json.dumps(result))},flush=True)"


def test_process_returns_only_bounded_comparison_counts(
    worker_factory: Callable[[str], ShadowProcess],
) -> None:
    worker = worker_factory(_success())
    result = worker.compare("İPEK sarı gömlek", "voice")
    assert result.model_version == D50_FP32.version
    assert result.model_dump() == {
        "model_version": D50_FP32.version,
        "candidate_count": 3,
        "review_count": 1,
        "covered_count": 2,
    }


def test_timeout_kills_process_and_never_requeues_or_restarts(
    worker_factory: Callable[[str], ShadowProcess],
) -> None:
    worker = worker_factory("time.sleep(10)")
    process = worker._process
    assert process is not None
    descendants = psutil.Process(process.pid).children(recursive=True)
    started = monotonic()
    with pytest.raises(ShadowFailure, match="timeout"):
        worker.compare("private query", "text")
    assert monotonic() - started < 0.35
    assert process.wait(timeout=2) is not None
    _, alive = psutil.wait_procs(descendants, timeout=2)
    assert not alive
    assert not worker.start()
    with pytest.raises(ShadowFailure, match="unavailable"):
        worker.compare("second query", "text")


def test_busy_model_never_queues_another_user_query(
    worker_factory: Callable[[str], ShadowProcess],
) -> None:
    worker = worker_factory(_success())
    worker._lock.acquire()
    try:
        started = monotonic()
        with pytest.raises(ShadowFailure, match="busy"):
            worker.compare("must not be queued", "text")
        assert monotonic() - started < 0.05
    finally:
        worker._lock.release()
    assert worker.compare("only admitted request", "text").candidate_count == 3


@pytest.mark.parametrize(
    "action",
    [
        "sys.exit(1)",
        "print('bad JSON',flush=True)",
        'print(\'{"query":"secret"}\',flush=True)',
        'print(\'{"model_version":"unapproved","candidate_count":0,'
        '"review_count":0,"covered_count":0}\',flush=True)',
    ],
)
def test_crashed_or_malformed_worker_fails_closed(
    worker_factory: Callable[[str], ShadowProcess], action: str
) -> None:
    worker = worker_factory(action)
    with pytest.raises(ShadowFailure):
        worker.compare("private query", "text")


def test_kill_switch_cancels_inflight_and_subsequent_calls_skip_model(
    worker_factory: Callable[[str], ShadowProcess], monkeypatch: pytest.MonkeyPatch
) -> None:
    worker = worker_factory("time.sleep(10)")
    flags = NLPFeatureFlags(shadow_enabled=True, stop_shadow=worker.close)
    adapter = ShadowQueryUnderstandingAdapter(worker, flags)
    waiting = Event()
    original_get = worker._messages.get

    def wait_for_result(*args: Any, **kwargs: Any) -> Any:
        waiting.set()
        return original_get(*args, **kwargs)

    monkeypatch.setattr(worker._messages, "get", wait_for_result)
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(adapter.analyze, "siyah olmayan mont 2000 tl altında")
        assert waiting.wait(timeout=1)
        flags.disable()
        result = future.result(timeout=1)
    assert result.onnx_model_version is None
    assert flags.mode == "rules"
    assert adapter.analyze("laptop").rules == RuleBasedQueryUnderstandingAdapter().parse("laptop")


def test_aggregate_logging_never_contains_query_or_pii(
    worker_factory: Callable[[str], ShadowProcess], caplog: pytest.LogCaptureFixture
) -> None:
    worker = worker_factory(_success())
    flags = NLPFeatureFlags(shadow_enabled=True, stop_shadow=worker.close)
    adapter = ShadowQueryUnderstandingAdapter(worker, flags)
    query = "Duran 05551234567 duran@example.com özel gömlek"
    with caplog.at_level(logging.INFO, logger="heh_api"):
        result = adapter.analyze(query)
    assert result.rules == RuleBasedQueryUnderstandingAdapter().parse(query)
    assert result.onnx_model_version == D50_FP32.version
    records = [r for r in caplog.records if r.getMessage() == "nlp_shadow_result"]
    assert len(records) == 1
    payload = json.loads(JsonRedactingFormatter().format(records[0]))
    assert payload["shadow_outcome"] == "compared" and payload["candidate_count"] == 3
    assert all(
        value not in json.dumps(payload) for value in (query, "Duran", "05551234567", "duran@")
    )
    assert "query" not in records[0].__dict__


def test_api_shadow_preserves_m0_and_live_kill_switch_updates_health(
    worker_factory: Callable[[str], ShadowProcess], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    worker = worker_factory(_success())
    monkeypatch.setattr("heh_api.main.ShadowProcess", lambda _: worker)
    app = create_app(Settings(env="test", nlp_mode="shadow", nlp_model_bundle=tmp_path))
    with TestClient(app) as client:
        query = "nike veya adidas siyah olmayan mont 2000 tl altında"
        response = client.post("/api/v1/search/parse", json={"text": query}).json()
        assert response["nlp_mode"] == "shadow"
        assert response["onnx_model_version"] == D50_FP32.version
        assert response["intent"] == RuleBasedQueryUnderstandingAdapter().parse(
            query
        ).intent.model_dump(mode="json")
        app.state.nlp_flags.disable()
        assert client.get("/api/v1/health/ready").json()["nlp_mode"] == "rules"
        response = client.post("/api/v1/search/parse", json={"text": query}).json()
        assert response["nlp_mode"] == "rules" and response["onnx_model_version"] is None


def test_missing_bundle_disables_shadow_without_blocking_api(tmp_path: Path) -> None:
    app = create_app(Settings(env="test", nlp_mode="shadow", nlp_model_bundle=tmp_path))
    with TestClient(app) as client:
        response = client.post("/api/v1/search/parse", json={"text": "laptop"})
        assert response.status_code == 200
        assert response.json()["nlp_mode"] == "rules"
        assert response.json()["onnx_model_version"] is None


def test_http_timeout_returns_m0_and_disables_shadow(
    worker_factory: Callable[[str], ShadowProcess], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    worker = worker_factory("time.sleep(10)")
    monkeypatch.setattr("heh_api.main.ShadowProcess", lambda _: worker)
    app = create_app(Settings(env="test", nlp_mode="shadow", nlp_model_bundle=tmp_path))
    query = "nike veya adidas siyah olmayan mont 2000 tl altında"
    with TestClient(app) as client:
        started = monotonic()
        response = client.post("/api/v1/search/parse", json={"text": query})
        assert monotonic() - started < 0.35
        assert response.status_code == 200
        data = response.json()
        assert data["nlp_mode"] == "rules" and data["onnx_model_version"] is None
        assert data["intent"] == RuleBasedQueryUnderstandingAdapter().parse(
            query
        ).intent.model_dump(mode="json")


@pytest.mark.parametrize("path", [None, Path("relative/path")])
def test_shadow_requires_explicit_absolute_bundle(path: Path | None) -> None:
    with pytest.raises(ValidationError, match="absolute"):
        Settings(env="test", nlp_mode="shadow", nlp_model_bundle=path)


def test_blank_bundle_is_unset_in_rules_mode() -> None:
    settings = Settings.model_validate({"env": "test", "nlp_model_bundle": ""})
    assert settings.nlp_model_bundle is None
