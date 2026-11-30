"""Calibration uses dev groups only and keeps sparse/unsafe slices in abstention."""

import hashlib
import json

import numpy as np
import pytest

from heh_nlp import calibrate


def test_reliability_bins_include_endpoints_and_known_brier_ece():
    result = calibrate.reliability([0, 1], [0.0, 1.0])
    assert result["brier"] == result["ece"] == 0
    assert result["bins"][0]["n"] == result["bins"][-1]["n"] == 1
    assert calibrate.reliability([0, 1], [0.5, 0.5])["brier"] == 0.25
    assert calibrate.reliability([], [])["brier"] is None
    with pytest.raises(ValueError):
        calibrate.reliability([0.5], [0.2])
    with pytest.raises(ValueError):
        calibrate.probabilities([float("nan")], 1, 0)


def test_sigmoid_is_monotonic_finite_and_uses_both_classes():
    assert not calibrate.fit_sigmoid([{"correct": True, "raw_score": 0.9}] * 30)["enabled"]
    rows = [{"correct": i >= 20, "raw_score": 0.99 if i >= 20 else 0.8} for i in range(40)]
    fitted = calibrate.fit_sigmoid(rows)
    assert fitted["enabled"] and fitted["coefficient"] >= 0
    values = calibrate.probabilities([0, 0.5, 1], fitted["coefficient"], fitted["intercept"])
    assert 0 < values[0] < values[1] < values[2] < 1


def test_review_threshold_requires_query_group_support_and_accuracy():
    rows = [{"correct": True, "group": f"g{i % 5}"} for i in range(20)]
    assert calibrate.choose_threshold(rows, np.full(20, 0.9))["threshold"] == 0.9
    assert calibrate.choose_threshold(rows[:10], np.full(10, 0.9))["threshold"] is None
    assert (
        calibrate.choose_threshold([{**r, "group": "same"} for r in rows], np.full(20, 0.9))[
            "threshold"
        ]
        is None
    )
    assert (
        calibrate.choose_threshold(
            [{**r, "correct": i >= 5} for i, r in enumerate(rows)], np.full(20, 0.9)
        )["threshold"]
        is None
    )


def test_full_calibration_never_fits_or_selects_on_test(tmp_path, monkeypatch):
    groups = {
        part: next(f"group{i}" for i in range(100) if calibrate.partition(f"group{i}") == part)
        for part in ["fit", "select"]
    }
    records = {s: [] for s in ["train", "dev", "test"]}
    rows = []
    for part in ["fit", "select", "test"]:
        for i in range(40):
            rid = f"{part}{i}"
            split = "test" if part == "test" else "dev"
            group = groups.get(part, "testgroup")
            records[split].append({"id": rid, "template_family": group})
            rows.append(
                {
                    "id": rid,
                    "record_id": rid,
                    "split": split,
                    "group": group,
                    "field": "brand",
                    "raw_score": 0.99 if i >= 20 else 0.8,
                    "correct": i >= 20,
                    "rule_reason": "review_required",
                    "unsafe_context": False,
                }
            )
    monkeypatch.setattr(calibrate, "load_splits", lambda: ({}, records))
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(calibrate, "MANIFEST", manifest)
    source = {
        "manifest_sha256": hashlib.sha256(
            calibrate.MANIFEST.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "checkpoint_sha256": "a" * 64,
        "rows": rows,
        "label_scope": "fixture",
        "excluded_records": [],
    }
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    first = calibrate.calibrate(path, tmp_path / "first")
    for row in rows:
        if row["split"] == "test":
            row["correct"] = not row["correct"]
            row["raw_score"] = 0.3
    path.write_text(json.dumps(source), encoding="utf-8")
    second = calibrate.calibrate(path, tmp_path / "second")
    assert first["fit"] == second["fit"] and first["policy"] == second["policy"]
    assert not set(first["partition"]["fit_groups"]) & set(first["partition"]["select_groups"])
    assert first["metrics"]["test"] != second["metrics"]["test"]
    with pytest.raises(ValueError, match="already exists"):
        calibrate.calibrate(path, tmp_path / "first")
