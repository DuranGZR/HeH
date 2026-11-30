"""Offline benchmark keeps the rule graph and rejects unapproved score reuse."""

import json
from pathlib import Path
from typing import Any, Self

import pytest
from scripts.nlp import benchmark as module
from scripts.nlp.d46_hybrid import _ROOT
from scripts.nlp.split_by_group import load_split_records


@pytest.mark.private_data
@pytest.mark.parametrize("mode", ["rules", "hybrid"])
def test_benchmark_preserves_rules_without_loading_ml(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mode: str
) -> None:
    _, splits = load_split_records()
    monkeypatch.setattr(module, "load_split_records", lambda: ({}, {"dev": splits["dev"][:1]}))
    policy_path = _ROOT / "docs/nlp/confidence-policy.v1.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    (tmp_path / "manifest.json").write_text(
        json.dumps({"source_checkpoint_sha256": policy["checkpoint_sha256"]}), encoding="utf-8"
    )
    closed: list[bool] = []

    class FakeRuntime:
        def __init__(self, bundle: Path, variant: str) -> None:
            pass

        def __enter__(self) -> Self:
            return self

        def request(self, request: dict[str, str]) -> dict[str, Any]:
            if request.get("op") == "stats":
                return {"ok": True, "runtime_rss_bytes": 123, "parent_rss_bytes": 456}
            return {"decoded": {"invalid_bio": 0, "candidates": []}}

        def close(self) -> None:
            closed.append(True)

    monkeypatch.setattr(module, "RuntimeClient", FakeRuntime)
    output = tmp_path / "report.json"
    report = module.benchmark(mode, tmp_path, "fp32", policy_path, output)
    key = "checked_records" if mode == "rules" else "unchanged_rule_graphs"
    assert report["counts"] == {key: 1}
    assert report["cpu_inference_ms"]["samples"] == 60
    assert report["automatic_constraints"] is False
    assert report["torch_loaded_in_backend"] is False
    assert bool(closed) == (mode == "hybrid")
    assert json.loads(output.read_text(encoding="utf-8")) == report
    with pytest.raises(ValueError, match="already exists"):
        module.benchmark(mode, tmp_path, "fp32", policy_path, output)


@pytest.mark.private_data
def test_benchmark_rejects_pytorch_calibration(tmp_path: Path) -> None:
    policy = json.loads((_ROOT / "docs/nlp/confidence-policy.v1.json").read_text(encoding="utf-8"))
    policy["calibration_enabled"] = True
    policy_path: Path = tmp_path / "policy.json"
    policy_path.write_text(json.dumps(policy), encoding="utf-8")
    with pytest.raises(ValueError, match="must not inherit"):
        module.benchmark("hybrid", tmp_path, "fp16", policy_path, tmp_path / "out.json")
