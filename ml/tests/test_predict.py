"""Offline inference uses tokenizer offsets without labels or gold spans."""

from types import SimpleNamespace

import pytest
import torch
from transformers import BertTokenizerFast

from heh_nlp.data_collator import LABEL2ID, LABELS
from heh_nlp.predict import infer


def test_unlabelled_inference_returns_source_mentions_and_raw_probabilities(tmp_path):
    vocab = tmp_path / "vocab.txt"
    vocab.write_text("[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\nacme\nnova\n##x\n", encoding="utf-8")
    tokenizer = BertTokenizerFast(vocab_file=str(vocab), do_lower_case=False)

    class FixedModel:
        def __call__(self, **inputs):
            logits = torch.full((1, inputs["input_ids"].shape[1], len(LABELS)), -20.0)
            logits[:, :, 0] = 0
            logits[0, 1, LABEL2ID["B-brand"]] = 20
            logits[0, 2, LABEL2ID["B-model"]] = 20
            return {"slots": logits}

    spans, invalid = infer(FixedModel(), tokenizer, "acme novax")
    assert [(s["field"], s["surface"], s["start"], s["end"]) for s in spans] == [
        ("brand", "acme", 0, 4),
        ("model", "novax", 5, 10),
    ]
    assert invalid == 0 and all(0 <= s["raw_score"] <= 1 for s in spans)
    with pytest.raises(ValueError, match="truncation"):
        infer(FixedModel(), tokenizer, "acme novax", max_length=2)
    with pytest.raises(ValueError, match="fast tokenizer"):
        infer(FixedModel(), SimpleNamespace(is_fast=False), "acme")

    class NonfiniteModel:
        def __call__(self, **inputs):
            return {
                "slots": torch.full((1, inputs["input_ids"].shape[1], len(LABELS)), float("nan"))
            }

    with pytest.raises(ValueError, match="Nonfinite"):
        infer(NonfiniteModel(), tokenizer, "acme")
