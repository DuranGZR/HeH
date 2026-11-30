"""Comparison uses real tiny M1 models and synthetic transformer report fixtures."""

import hashlib
import json
import pickle

import pytest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from heh_nlp import compare


def test_candidate_recovery_counts_new_false_candidates_and_checks_ids():
    rows = [{"id": "a", "query": "Sony JBL", "spans": [{"field": "brand", "start": 0, "end": 4}]}]
    baseline = [{"id": "a", "candidate_keys": []}]
    candidate = [{"id": "a", "spans": [("brand", 0, 4), ("model", 5, 8)]}]
    result = compare.misses(rows, baseline, candidate)
    assert result["m0_missed_candidates"] == result["recovered_by_ml"] == 1
    assert result["new_false_candidates_vs_m0"] == 1
    candidate[0]["id"] = "other"
    with pytest.raises(ValueError, match="IDs"):
        compare.misses(rows, baseline, candidate)


def test_full_comparison_validates_artifacts_and_never_promotes(tmp_path, monkeypatch):
    rows = [
        {
            "id": "a",
            "query": "Sony",
            "category_key": "laptop",
            "is_ood": False,
            "spans": [{"field": "brand", "start": 0, "end": 4}],
        }
    ]
    splits = {s: rows for s in ("train", "dev", "test")}
    monkeypatch.setattr(compare, "load_splits", lambda: ({}, splits))
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(compare, "MANIFEST", manifest)
    manifest_hash = hashlib.sha256(
        compare.MANIFEST.read_bytes().replace(b"\r\n", b"\n")
    ).hexdigest()

    def write(path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    predictions = {
        s: [
            {
                "id": "a",
                "category": "laptop",
                "ood": "in_domain",
                "spans": [("brand", 0, 4)],
                "candidate_keys": [["brand", "sony"]],
            }
        ]
        for s in splits
    }
    m0 = tmp_path / "m0.json"
    write(
        m0,
        {
            "manifest_sha256": manifest_hash,
            "predictions": predictions,
            "inference_ms_samples": [1, 2],
        },
    )
    m1 = tmp_path / "m1"
    m1.mkdir()
    vectorizer = TfidfVectorizer(analyzer="char")
    matrix = vectorizer.fit_transform(["Sony", "JBL"])
    classifiers = {
        "category": LogisticRegression().fit(matrix, ["laptop", "__unknown__"]),
        "ood": LogisticRegression().fit(matrix, ["in_domain", "ood"]),
    }
    raw = pickle.dumps({"vectorizer": vectorizer, "classifiers": classifiers})
    (m1 / "model.pkl").write_bytes(raw)
    write(
        m1 / "metrics.json",
        {
            "manifest_sha256": manifest_hash,
            "artifact_sha256": hashlib.sha256(raw).hexdigest(),
            "artifact_bytes": len(raw),
            "training_wall_seconds": 1,
            "inference_ms": {},
            "memory_limit": "test",
        },
    )
    directories = []
    registry = compare.read_json(compare.ROOT / "ml/models/registry.json")
    for i, model in enumerate(registry["models"]):
        directory = tmp_path / f"model{i}"
        directory.mkdir()
        directories.append(directory)
        (directory / "model.safetensors").write_bytes(b"synthetic hash validation fixture")
        write(directory / "predictions.json", predictions)
        report = {
            "model": model["id"],
            "manifest_sha256": manifest_hash,
            "checkpoint_reload_parity": True,
            "curve": [{}],
            "config": {"epochs": 1},
            "checkpoint_sha256": hashlib.sha256(
                (directory / "model.safetensors").read_bytes()
            ).hexdigest(),
            "prediction_sha256": hashlib.sha256(
                (directory / "predictions.json").read_bytes()
            ).hexdigest(),
        }
        report.update(
            {
                k: 1
                for k in (
                    "checkpoint_bytes",
                    "training_seconds",
                    "sampled_training_peak_rss_bytes",
                    "gpu_peak_allocated_bytes",
                    "cpu_inference_ms",
                    "best_epoch",
                )
            }
        )
        write(directory / "metrics.json", report)
    result = compare.compare(m0, m1, directories, tmp_path / "comparison.json")
    assert result["gate_c"] == "OFFLINE_EXPERIMENTS_COMPLETE"
    assert result["production_promotion"] is False
    assert set(result["models"]) == {"M0", "M1", *[m["id"] for m in registry["models"]]}
    with pytest.raises(ValueError, match="both registered"):
        compare.compare(m0, m1, directories[:1], tmp_path / "incomplete.json")
    (directories[0] / "model.safetensors").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="checkpoint hash"):
        compare.compare(m0, m1, directories, tmp_path / "corrupt.json")
