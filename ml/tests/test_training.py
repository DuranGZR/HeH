"""Offline checks for source integrity, isolated evaluation, and a real baseline fit."""

import hashlib
import json
import pickle

import pytest

from heh_nlp.data import load_splits, target
from heh_nlp.train_linear import train


@pytest.mark.private_data
def test_current_corpus_has_disjoint_grouped_splits() -> None:
    _, splits = load_splits()
    assert {k: len(v) for k, v in splits.items()} == {"train": 437, "dev": 94, "test": 94}
    assert target({"category_key": None}, "category") == "__unknown__"
    with pytest.raises(ValueError, match="Unknown task"):
        target({}, "not_a_task")


def test_training_fits_only_train_and_rejects_changed_sources(tmp_path) -> None:
    sources = tmp_path / "data" / "annotations"
    sources.mkdir(parents=True)
    manifests = tmp_path / "data" / "manifests"
    manifests.mkdir()
    rows = []
    splits = {"train": [], "dev": [], "test": []}
    for split in splits:
        for i, word in enumerate(("mont", "selam")):
            rid = f"{split}-{i}"
            splits[split].append(rid)
            rows.append(
                {
                    "id": rid,
                    "query": f"{word} {split}onlytoken",
                    "template_family": rid,
                    "category_key": "mont" if i == 0 else None,
                    "intent_type": "product_search" if i == 0 else "unsupported",
                    "is_ood": i == 1,
                }
            )
    raw = ("\n".join(json.dumps(r) for r in rows) + "\n").encode()
    (sources / "rows.jsonl").write_bytes(raw)
    manifest = manifests / "split.json"
    manifest.write_text(
        json.dumps(
            {
                "source_files": [
                    {
                        "path": "data/annotations/rows.jsonl",
                        "sha256": hashlib.sha256(raw).hexdigest(),
                    }
                ],
                "splits": splits,
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "experiment"
    result = train(manifest, output)
    model = pickle.loads((output / "model.pkl").read_bytes())  # Only this test's own artifact.
    vocabulary = model["vectorizer"].vocabulary_
    assert "dev" not in vocabulary and "tes" not in vocabulary
    assert "tra" in vocabulary
    assert result["metrics"]["ood"]["test"]["n"] == 2
    with pytest.raises(ValueError, match="already exists"):
        train(manifest, output)
    (sources / "rows.jsonl").write_bytes(raw + b"\n")
    with pytest.raises(ValueError, match="hash mismatch"):
        load_splits(manifest)
