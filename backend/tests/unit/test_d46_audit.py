"""The offline bridge checks query identity, full ID membership and checkpoint provenance."""

import json
from pathlib import Path

import pytest
from scripts.nlp import d46_hybrid
from scripts.nlp.split_by_group import load_split_records


@pytest.mark.private_data
def test_export_and_replay_audit_rejects_missing_ids_and_unknown_checkpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, splits = load_split_records()
    record = next(r for rows in splits.values() for r in rows if r.id == "w7_034")
    monkeypatch.setattr(d46_hybrid, "load_split_records", lambda: ({}, {"train": [record]}))
    inputs = tmp_path / "inputs.json"
    d46_hybrid.export(inputs)
    source = json.loads(inputs.read_text(encoding="utf-8"))
    assert source["records"][0]["query"].startswith("sony , jbl")
    registry = json.loads(
        (d46_hybrid._ROOT / "ml/models/registry.json").read_text(encoding="utf-8")
    )
    payload = {
        "manifest_sha256": source["manifest_sha256"],
        "records": [
            {
                "id": record.id,
                "batch": {
                    "query": source["records"][0]["query"],
                    "coordinate_space": "normalized_query",
                    "checkpoint_sha256": registry["models"][0]["checkpoint_sha256"],
                    "spans": [],
                },
            }
        ],
    }
    predictions = tmp_path / "predictions.json"
    predictions.write_text(json.dumps(payload), encoding="utf-8")
    report = d46_hybrid.evaluate(predictions, tmp_path / "report.json")
    assert report["passed"] and report["counts"]["unchanged_rule_graphs"] == 1
    with pytest.raises(ValueError, match="already exists"):
        d46_hybrid.export(inputs)
    payload["records"][0]["batch"]["checkpoint_sha256"] = "0" * 64
    predictions.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="Unregistered"):
        d46_hybrid.evaluate(predictions, tmp_path / "unknown.json")
    payload["records"] = []
    predictions.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="exactly once"):
        d46_hybrid.evaluate(predictions, tmp_path / "missing.json")
