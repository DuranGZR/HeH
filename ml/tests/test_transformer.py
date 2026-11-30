"""Tiny random encoders exercise real optimization and checkpoint loading without downloads."""

import json

import pytest
import torch
from safetensors.torch import load_file, save_file
from transformers import BertConfig, BertModel, DistilBertConfig, DistilBertModel

from heh_nlp.metrics import decode_bio, entity_counts, score
from heh_nlp.model import MultiTaskModel, joint_loss


def test_full_training_selects_on_dev_and_reloads_local_checkpoint(tmp_path, monkeypatch):
    from transformers import BertTokenizerFast

    from heh_nlp import train

    vocab = tmp_path / "vocab.txt"
    vocab.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\nSony\nJBL\n", encoding="utf-8")
    tokenizer = BertTokenizerFast(vocab=str(vocab), do_lower_case=False)
    monkeypatch.setattr(train.AutoTokenizer, "from_pretrained", lambda *a, **kw: tokenizer)
    monkeypatch.setattr(
        train.AutoModel,
        "from_pretrained",
        lambda *a, **kw: BertModel(
            BertConfig(
                vocab_size=7,
                hidden_size=16,
                num_hidden_layers=1,
                num_attention_heads=2,
                intermediate_size=32,
            )
        ),
    )
    rows = [
        {
            "id": "one",
            "query": "Sony",
            "category_key": None,
            "is_ood": True,
            "spans": [{"field": "brand", "surface": "Sony", "start": 0, "end": 4}],
        },
        {
            "id": "two",
            "query": "JBL",
            "category_key": "laptop",
            "is_ood": False,
            "spans": [{"field": "brand", "surface": "JBL", "start": 0, "end": 3}],
        },
    ]
    splits = {"train": rows * 2 + rows[:1], "dev": rows, "test": rows}
    monkeypatch.setattr(train, "load_splits", lambda: ({"source_files": []}, splits))
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(train, "MANIFEST", manifest)
    config = tmp_path / "tiny.toml"
    config.write_text(
        'model="dbmdz/bert-base-turkish-cased"\nseed=42\nepochs=2\nbatch_size=2\naccumulation=2\nlearning_rate=0.001\nweight_decay=0.01\nmax_length=32\n',
        encoding="utf-8",
    )
    output = tmp_path / "experiment"
    report = train.train(config, output, "cpu")
    assert report["checkpoint_reload_parity"] and report["best_epoch"] in (1, 2)
    assert len(report["curve"]) == 2 and report["checkpoint_bytes"] > 0
    assert all(point["skipped_updates"] == 0 for point in report["curve"])
    assert set(report["metrics"]) == {"train", "dev", "test"}
    assert (
        json.loads((output / "predictions.json").read_text(encoding="utf-8"))["test"][0]["id"]
        == "one"
    )
    repeated = train.train(config, tmp_path / "repeated", "cpu")
    assert repeated["checkpoint_sha256"] == report["checkpoint_sha256"]
    assert repeated["metrics"] == report["metrics"]
    with pytest.raises(ValueError, match="already exists"):
        train.train(config, output, "cpu")


@pytest.mark.parametrize("architecture", ["bert", "distilbert"])
def test_real_multitask_optimizer_and_safe_checkpoint(tmp_path, architecture):
    torch.set_num_threads(2)
    torch.manual_seed(42)
    if architecture == "bert":
        encoder = BertModel(
            BertConfig(
                vocab_size=32,
                hidden_size=16,
                num_hidden_layers=1,
                num_attention_heads=2,
                intermediate_size=32,
            )
        )
    else:
        encoder = DistilBertModel(
            DistilBertConfig(vocab_size=32, dim=16, n_layers=1, n_heads=2, hidden_dim=32)
        )
    model = MultiTaskModel(encoder, ["__unknown__", "laptop"])
    inputs = {
        "input_ids": torch.tensor([[2, 8, 9, 3]]),
        "attention_mask": torch.ones(1, 4, dtype=torch.long),
        "token_type_ids": torch.zeros(1, 4, dtype=torch.long),
    }
    labels = torch.tensor([[-100, 1, 2, -100]])
    weights = {"category": torch.ones(2), "ood": torch.ones(2)}
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001)
    before = model.encoder.get_input_embeddings().weight.detach().clone()
    loss, parts = joint_loss(model(**inputs), labels, torch.tensor([1]), torch.tensor([0]), weights)
    assert set(parts) == {"slots", "category", "ood"} and torch.isfinite(loss)
    loss.backward()
    assert all(head.weight.grad is not None for head in (model.slots, model.category, model.ood))
    optimizer.step()
    assert not torch.equal(before, model.encoder.get_input_embeddings().weight)
    model.eval()
    expected = model(**inputs)
    path = tmp_path / "model.safetensors"
    save_file(model.state_dict(), path)
    fresh = MultiTaskModel(type(encoder)(encoder.config), ["__unknown__", "laptop"])
    fresh.load_state_dict(load_file(path))
    fresh.eval()
    for task, logits in expected.items():
        torch.testing.assert_close(logits, fresh(**inputs)[task], rtol=0, atol=0)
    changed = labels.clone()
    # Masked specials must make no contribution to slot loss.
    logits = model(**inputs)
    baseline, _ = joint_loss(logits, changed, torch.tensor([1]), torch.tensor([0]), weights)
    logits["slots"][:, [0, 3], :] += 1000
    masked, _ = joint_loss(logits, changed, torch.tensor([1]), torch.tensor([0]), weights)
    torch.testing.assert_close(baseline, masked)


def test_strict_entity_metrics_penalize_boundary_field_and_orphan_i():
    spans, invalid = decode_bio(
        ["I-brand", "I-brand", "B-brand", "O", "I-model"],
        [(0, 4), (5, 9), (10, 13), (14, 15), (16, 20)],
    )
    assert spans == [("brand", 0, 9), ("brand", 10, 13), ("model", 16, 20)]
    assert invalid == 2
    assert entity_counts([("brand", 0, 9)], [("brand", 0, 4), ("model", 0, 9)]) == {
        "tp": 0,
        "fp": 2,
        "fn": 1,
    }
    with pytest.raises(ValueError):
        decode_bio(["B-unrecognized"], [(0, 1)])


def test_score_is_id_locked_and_separates_candidate_surface_from_offsets():
    rows = [
        {
            "id": "one",
            "query": "Sony JBL",
            "category_key": "laptop",
            "is_ood": False,
            "spans": [{"field": "brand", "start": 0, "end": 4}],
        }
    ]
    predictions = [
        {"id": "one", "category": "laptop", "ood": "in_domain", "spans": [("brand", 0, 4)]}
    ]
    result = score(rows, predictions)
    assert result["slots"]["strict"]["f1"] == result["category"]["accuracy"] == 1
    predictions[0]["spans"] = [("brand", 5, 8)]
    assert score(rows, predictions)["slots"]["strict"]["f1"] == 0
    predictions[0]["candidate_keys"] = [["brand", "sony"]]
    assert score(rows, predictions)["slots"]["candidate_surface"]["f1"] == 1
    assert json.loads(json.dumps(result))["slots"]["exact_query_rate"] == 1
    predictions[0]["id"] = "wrong"
    with pytest.raises(ValueError, match="IDs"):
        score(rows, predictions)
