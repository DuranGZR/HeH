"""Semantic experiments use local random encoders; concept matches never become constraints."""

import hashlib
import json

import numpy as np
import pytest
import torch
import yaml
from transformers import BertConfig, BertModel, BertTokenizerFast

from heh_nlp import eval_semantic, semantic
from heh_nlp.semantic import (
    encode_texts,
    lexical_match,
    load_catalog,
    masked_mean,
    rank_candidates,
    retrieval_metrics,
    select_cutoff,
)


@pytest.fixture
def tiny_encoder(tmp_path):
    torch.manual_seed(42)
    torch.set_num_threads(2)
    vocab = tmp_path / "vocab.txt"
    vocab.write_text(
        "[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\nkablosuz\nkablolu\nsu\ngeçirmez\n", encoding="utf-8"
    )
    tokenizer = BertTokenizerFast(vocab=str(vocab), do_lower_case=False)
    model = BertModel(
        BertConfig(
            vocab_size=9,
            hidden_size=16,
            intermediate_size=32,
            num_hidden_layers=1,
            num_attention_heads=2,
        )
    )
    return model, tokenizer


@pytest.mark.private_data
def test_catalog_preserves_source_concepts_without_provider_authority(tmp_path):
    document, rows = load_catalog()
    assert len(rows) == 31 and document["provider_filters"] is False
    assert lexical_match("kablolu değil", rows) == "kablolu"
    assert lexical_match("kablosuz", rows) == "kablosuz"
    assert lexical_match("paslanmaz çelik", rows) == "paslanmaz_celik"
    assert lexical_match("parfümlü", rows) is None
    path = tmp_path / "catalog.yaml"
    document["provider_filters"] = True
    path.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="provider"):
        load_catalog(path)
    document["provider_filters"] = False
    document["attributes"][0]["aliases"].append("unreviewed alias")
    path.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="silently"):
        load_catalog(path)


def test_masked_mean_excludes_padding_and_rejects_nonfinite_or_zero():
    hidden = torch.tensor([[[1.0, 0.0], [0.0, 1.0], [99.0, 99.0]]])
    pooled = masked_mean(hidden, torch.tensor([[1, 1, 0]]))
    torch.testing.assert_close(pooled, torch.tensor([[2**-0.5, 2**-0.5]]))
    with pytest.raises(ValueError, match="zero"):
        masked_mean(hidden, torch.zeros(1, 3))
    with pytest.raises(ValueError, match="Nonfinite"):
        masked_mean(torch.full_like(hidden, float("nan")), torch.ones(1, 3))


def test_frozen_catalog_uses_only_a_hash_verified_source_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(semantic, "ROOT", tmp_path)
    aliases = {"attributes": [{"canonical_key": "usb", "display_label": "USB", "aliases": ["usb"]}]}
    original = yaml.safe_dump(aliases).encode()
    expected_hash = hashlib.sha256(original).hexdigest()
    (tmp_path / "aliases.yaml").write_text("attributes: []\n", encoding="utf-8")
    snapshots = tmp_path / "data/ontology/source-snapshots"
    snapshots.mkdir(parents=True)
    snapshot = snapshots / f"{expected_hash}.yaml"
    snapshot.write_bytes(original)
    catalog = tmp_path / "catalog.yaml"
    catalog.write_text(
        yaml.safe_dump(
            {
                "version": "1.0.0",
                "provider_filters": False,
                "source": "aliases.yaml",
                "source_sha256": expected_hash,
                "attributes": [
                    {
                        "key": "usb",
                        "label": "USB",
                        "aliases": ["usb"],
                        "field": "attribute",
                        "description": "USB concept.",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    document, rows = load_catalog(catalog)
    assert len(rows) == 1
    assert document["resolved_source"] == snapshot.relative_to(tmp_path).as_posix()
    snapshot.write_bytes(b"unreviewed change")
    with pytest.raises(ValueError, match="Source aliases changed"):
        load_catalog(catalog)


def test_real_local_embeddings_are_unit_norm_and_padding_invariant(tiny_encoder):
    model, tokenizer = tiny_encoder
    vectors = encode_texts(model, tokenizer, ["kablosuz", "su geçirmez"])
    alone = encode_texts(model, tokenizer, ["kablosuz"])
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-6)
    np.testing.assert_allclose(vectors[0], alone[0], atol=1e-6)
    with pytest.raises(ValueError, match="truncation"):
        encode_texts(model, tokenizer, ["su geçirmez"], max_length=3)
    with pytest.raises(ValueError, match="nonempty"):
        encode_texts(model, tokenizer, [""])


def test_cosine_top_k_has_stable_ties_and_validates_vectors():
    query = np.array([[1.0, 0.0]])
    index = np.array([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0], [-1.0, 0.0], [0.0, -1.0]])
    order, scores = rank_candidates(query, index)
    assert order.tolist() == [[0, 1, 2, 4, 3]]
    assert scores[0, 0] == 1
    with pytest.raises(ValueError, match="unit"):
        rank_candidates(query * 2, index)
    with pytest.raises(ValueError, match="Nonfinite"):
        rank_candidates(query * float("nan"), index)


def test_recall_and_false_matches_use_positive_and_negative_denominators():
    rows = [{"expected": key} for key in ["a", "c", "e", None, None]]
    ranks = np.tile(np.arange(5), (5, 1))
    scores = np.array([[x, 0, 0, 0, 0] for x in [0.95, 0.7, 0.6, 0.85, 0.2]])
    result = retrieval_metrics(rows, ranks, scores, list("abcde"), 0.8)
    assert result["recall_at_k"] == {"1": 1 / 3, "3": 2 / 3, "5": 1}
    assert result["precision"] == 0.5 and result["recall"] == 1 / 3
    assert result["negative_false_match_rate"] == 0.5


def test_dev_cutoff_disables_instead_of_accepting_unsafe_or_tiny_support():
    rows = [{"expected": "a"}] * 5 + [{"expected": None}]
    ranks = np.tile(np.arange(5), (6, 1))
    safe = np.array([[s, 0, 0, 0, 0] for s in [0.9, 0.91, 0.92, 0.93, 0.94, 0.2]])
    chosen = select_cutoff(rows, ranks, safe, list("abcde"))
    assert chosen["enabled"] and chosen["dev"]["precision"] == 1
    unsafe = safe.copy()
    unsafe[-1, 0] = 0.93
    assert not select_cutoff(rows, ranks, unsafe, list("abcde"))["enabled"]
    assert not select_cutoff(rows[:2], ranks[:2], safe[:2], list("abcde"))["enabled"]


@pytest.mark.private_data
def test_full_semantic_experiment_is_frozen_reproducible_and_not_provider_mapping(
    tmp_path, tiny_encoder, monkeypatch
):
    model, tokenizer = tiny_encoder
    before = {k: v.clone() for k, v in model.state_dict().items()}
    monkeypatch.setattr(eval_semantic.AutoModel, "from_pretrained", lambda *a, **kw: model)
    monkeypatch.setattr(eval_semantic.AutoTokenizer, "from_pretrained", lambda *a, **kw: tokenizer)
    asset = tmp_path / "fake-source-asset"
    asset.write_bytes(b"unit test source asset")
    monkeypatch.setattr(eval_semantic, "try_to_load_from_cache", lambda *a, **kw: str(asset))
    record = {
        "id": "fixture",
        "spans": [
            {
                "span_id": "one",
                "field": "attribute",
                "canonical_value": "kablosuz",
                "surface": "kablosuz",
                "polarity": "negative",
            }
        ],
    }
    monkeypatch.setattr(
        eval_semantic,
        "load_splits",
        lambda: ({}, {s: [{**record, "id": s}] for s in ["train", "dev", "test"]}),
    )
    first = eval_semantic.evaluate(tmp_path / "first", offline=True)
    second = eval_semantic.evaluate(tmp_path / "second", offline=True)
    assert first["metrics"] == second["metrics"]
    assert first["selected"] == second["selected"]
    assert first["artifact_sha256"] == second["artifact_sha256"]
    assert first["production_promotion"] is False and first["provider_filters"] is False
    for key, value in model.state_dict().items():
        torch.testing.assert_close(before[key], value, rtol=0, atol=0)
    predictions = json.loads((tmp_path / "first/predictions.json").read_text(encoding="utf-8"))
    assert next(p for p in predictions if p["id"] == "test:one")["polarity"] == "negative"
    with pytest.raises(ValueError, match="already exists"):
        eval_semantic.evaluate(tmp_path / "first")
