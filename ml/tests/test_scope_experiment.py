import json

import numpy as np
import pytest

from heh_nlp.scope_experiment import dataset, experiment, load_dataset, probabilities, reliability


def test_explicit_labels_are_not_parser_output_and_families_do_not_cross_splits():
    rows = dataset()
    assert rows == dataset()
    assert len({r["query"] for r in rows}) == len(rows)
    assert {r["label"] for r in rows} == {
        "product",
        "compatibility",
        "conditional",
        "fallback",
        "repair",
    }
    families = {
        split: {r["family"] for r in rows if r["split"] == split}
        for split in ("train", "dev", "eval")
    }
    assert not families["train"] & families["dev"]
    assert not families["train"] & families["eval"]
    assert not families["dev"] & families["eval"]
    assert all(r["review_status"] == "not_independent" for r in rows)


def test_reliability_uses_true_class_probabilities_and_keeps_abstention_visible():
    values = probabilities(np.array([[1000.0, 1000.0], [1000.0, -1000.0]]), 1)
    assert np.allclose(values.sum(axis=1), 1)
    result = reliability(values, np.array([0, 0]))
    assert result["accuracy"] == 1
    assert result["brier"] == pytest.approx(0.25)
    with pytest.raises(ValueError):
        reliability(values, np.array([]))
    with pytest.raises(ValueError):
        probabilities(np.array([[1.0, 2.0]]), 0)
    with pytest.raises(ValueError):
        reliability(np.array([[0.8, 0.8]]), np.array([0]))


def test_actual_experiment_does_not_overwrite_or_claim_runtime_promotion(tmp_path):
    report = experiment(tmp_path / "scope")
    assert report["production_promotion"] is False
    assert report["independent_acceptance"] is False
    assert report["predicate_authority"] is False
    assert len(report["dataset_sha256"]) == 64
    with pytest.raises(FileExistsError):
        experiment(tmp_path / "scope")


def test_review_dataset_loader_refuses_leakage_bad_labels_and_false_review_claims(tmp_path):
    source = tmp_path / "data.jsonl"
    rows = dataset()

    def write(records):
        source.write_text("".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")

    write(rows)
    assert load_dataset(source) == rows
    leaking = [dict(row) for row in rows]
    dev_index = next(i for i, row in enumerate(leaking) if row["split"] == "dev")
    leaking[dev_index]["family"] = rows[0]["family"]
    for changed in (
        leaking,
        [*rows, rows[0]],
        [{**rows[0], "review_status": "independent"}, *rows[1:]],
        [{**rows[0], "label": "unknown"}, *rows[1:]],
    ):
        write(changed)
        with pytest.raises(ValueError):
            load_dataset(source)
