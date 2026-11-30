"""D43 checks run on a real local WordPiece tokenizer without network or model weights."""

import json
from types import SimpleNamespace

import numpy as np
import pytest
from transformers import BertTokenizerFast, DataCollatorForTokenClassification

from heh_nlp import prepare_tokens
from heh_nlp.data_collator import (
    IGNORE_INDEX,
    LABEL2ID,
    LABELS,
    AlignmentError,
    align_spans,
    encode_record,
)


@pytest.fixture
def tokenizer(tmp_path):
    vocab = tmp_path / "vocab.txt"
    vocab.write_text(
        "\n".join(
            [
                "[PAD]",
                "[UNK]",
                "[CLS]",
                "[SEP]",
                "[MASK]",
                "ayakkabı",
                "##yı",
                "Sony",
                "JBL",
                "WH",
                "-",
                "1000",
                "##X",
                "##M",
                "##5",
                "siyah",
                "kulak",
                "üstü",
                "kulaklık",
                "İzmir",
                "'",
                "de",
                "değil",
                "3000",
                "altı",
                "16",
                "GB",
                "mavi",
                "veya",
            ]
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return BertTokenizerFast(
        vocab=str(vocab), do_lower_case=False, strip_accents=False, model_max_length=512
    )


def record(text, *annotations):
    spans = []
    cursor = 0
    for surface, field in annotations:
        start = text.index(surface, cursor)
        end = start + len(surface)
        spans.append({"start": start, "end": end, "surface": surface, "field": field})
        cursor = end
    return {"id": "alignment_example", "query": text, "spans": spans}


def labeled_tokens(features, tokenizer):
    return list(
        zip(
            tokenizer.convert_ids_to_tokens(features["input_ids"]),
            [LABELS[i] if i != IGNORE_INDEX else "MASK" for i in features["labels"]],
            strict=True,
        )
    )


def test_turkish_suffixes_special_tokens_and_multiword_model(tokenizer):
    row = record(
        "ayakkabıyı Sony WH-1000XM5",
        ("ayakkabıyı", "category"),
        ("Sony", "brand"),
        ("WH-1000XM5", "model"),
    )
    features = encode_record(row, tokenizer)
    assert labeled_tokens(features, tokenizer) == [
        ("[CLS]", "MASK"),
        ("ayakkabı", "B-category"),
        ("##yı", "MASK"),
        ("Sony", "B-brand"),
        ("WH", "B-model"),
        ("-", "I-model"),
        ("1000", "I-model"),
        ("##X", "MASK"),
        ("##M", "MASK"),
        ("##5", "MASK"),
        ("[SEP]", "MASK"),
    ]
    assert set(features) == {"input_ids", "token_type_ids", "attention_mask", "labels"}


def test_original_codepoint_offsets_after_emoji_and_turkish_characters(tokenizer):
    row = record("🙂 İzmir'de siyah Sony", ("siyah", "color"), ("Sony", "brand"))
    features = encode_record(row, tokenizer)
    tags = labeled_tokens(features, tokenizer)
    assert ("siyah", "B-color") in tags and ("Sony", "B-brand") in tags
    assert tags[1] == ("[UNK]", "O")
    assert row["query"][row["spans"][0]["start"] : row["spans"][0]["end"]] == "siyah"


@pytest.mark.parametrize(
    "field", ["category", "brand", "color", "size", "gender", "material", "attribute", "model"]
)
def test_every_slot_has_stable_begin_and_inside_labels(tokenizer, field):
    features = encode_record(record("Sony JBL", ("Sony JBL", field)), tokenizer)
    assert features["labels"] == [
        IGNORE_INDEX,
        LABEL2ID[f"B-{field}"],
        LABEL2ID[f"I-{field}"],
        IGNORE_INDEX,
    ]


def test_bio_starts_each_entity_and_polarity_price_units_stay_out_of_labels(tokenizer):
    row = record(
        "Sony değil JBL kulak üstü kulaklık 3000 altı 16 GB",
        ("Sony", "brand"),
        ("JBL", "brand"),
        ("kulak üstü", "attribute"),
        ("kulaklık", "category"),
        ("3000 altı", "price"),
        ("16 GB", "unit"),
    )
    row["spans"][0].update(polarity="negative", modality="must_not")
    tags = labeled_tokens(encode_record(row, tokenizer), tokenizer)
    assert ("Sony", "B-brand") in tags and ("JBL", "B-brand") in tags
    assert ("kulak", "B-attribute") in tags and ("üstü", "I-attribute") in tags
    assert all((surface, "O") in tags for surface in ("değil", "3000", "altı", "16", "GB"))
    assert not any("price" in label or "unit" in label or "not" in label for label in LABELS)


@pytest.mark.parametrize("side", ["left", "right"])
def test_official_dynamic_collator_masks_padding_on_both_sides(tokenizer, side):
    tokenizer.padding_side = side
    features = [
        encode_record(record("Sony", ("Sony", "brand")), tokenizer),
        encode_record(record("siyah Sony", ("siyah", "color"), ("Sony", "brand")), tokenizer),
    ]
    batch = DataCollatorForTokenClassification(tokenizer, return_tensors="np")(features)
    assert batch["labels"].shape == batch["input_ids"].shape
    assert np.all(batch["labels"][batch["attention_mask"] == 0] == IGNORE_INDEX)
    active = batch["labels"][0][batch["attention_mask"][0] != 0].tolist()
    assert active == [IGNORE_INDEX, LABEL2ID["B-brand"], IGNORE_INDEX]


@pytest.mark.parametrize(
    "change, error",
    [
        ({"start": -1}, "offsets"),
        ({"end": 99}, "offsets"),
        ({"start": True}, "offsets"),
        ({"surface": "JBL"}, "offsets"),
        ({"field": "made_up"}, "Unknown annotation"),
    ],
)
def test_invalid_annotations_fail_explicitly(tokenizer, change, error):
    row = record("Sony", ("Sony", "brand"))
    row["spans"][0].update(change)
    with pytest.raises(AlignmentError, match=error):
        encode_record(row, tokenizer)


def test_overlap_partial_word_empty_entity_and_non_nfc_are_rejected(tokenizer):
    overlap = record("Sony", ("Sony", "brand"))
    overlap["spans"].append({"start": 0, "end": 4, "surface": "Sony", "field": "model"})
    with pytest.raises(AlignmentError, match="Overlapping"):
        encode_record(overlap, tokenizer)
    with pytest.raises(AlignmentError, match="boundary cuts"):
        encode_record(record("ayakkabıyı", ("ayakkabı", "category")), tokenizer)
    with pytest.raises(AlignmentError, match="two entity spans"):
        encode_record(record("SonyJBL", ("Sony", "brand"), ("JBL", "brand")), tokenizer)
    with pytest.raises(AlignmentError, match="no supervised token"):
        encode_record(record("Sony JBL", (" ", "brand")), tokenizer)
    with pytest.raises(AlignmentError, match="NFC"):
        encode_record(record("I\u0307zmir"), tokenizer)


def test_overlength_and_slow_tokenizers_never_silently_drop_an_entity(tokenizer):
    row = record("Sony JBL", ("Sony", "brand"), ("JBL", "brand"))
    with pytest.raises(AlignmentError, match="no truncation"):
        encode_record(row, tokenizer, max_length=3)
    with pytest.raises(AlignmentError, match="fast tokenizer"):
        encode_record(row, SimpleNamespace(is_fast=False))
    with pytest.raises(AlignmentError, match="Invalid max_length"):
        encode_record(row, tokenizer, max_length=513)


@pytest.mark.parametrize(
    "offsets, words, special",
    [
        ([(0, 4)], [], [0]),
        ([(0, 4)], [None], [0]),
        ([(0, 4)], [-1], [0]),
        ([(0, 4)], [0], [1]),
        ([(0, 4)], [0], [2]),
        ([(0, 4), (0, 4)], [0, 1], [0, 0]),
    ],
)
def test_bad_tokenizer_metadata_cannot_become_training_labels(offsets, words, special):
    with pytest.raises(AlignmentError):
        align_spans("Sony", [], offsets, words, special)


def test_preparation_is_reproducible_and_failed_examples_produce_no_dataset(
    tokenizer, tmp_path, monkeypatch
):
    registry = tmp_path / "registry.json"
    registry.write_text(
        json.dumps({"models": [{"id": "local/test", "revision": "a" * 40}]}), encoding="utf-8"
    )
    monkeypatch.setattr(prepare_tokens, "REGISTRY", registry)
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(prepare_tokens, "MANIFEST", manifest)
    calls = []

    def load(*args, **kwargs):
        calls.append(kwargs)
        return tokenizer

    monkeypatch.setattr(prepare_tokens.AutoTokenizer, "from_pretrained", load)
    rows = {name: [record("Sony", ("Sony", "brand"))] for name in ("train", "dev", "test")}
    monkeypatch.setattr(prepare_tokens, "load_splits", lambda: ({}, rows))
    first = prepare_tokens.prepare(tmp_path / "first", local_files_only=True)
    second = prepare_tokens.prepare(tmp_path / "second", local_files_only=True)
    assert first["passed"] and first["dataset_files_sha256"] == second["dataset_files_sha256"]
    assert all(
        c["revision"] == "a" * 40 and not c["trust_remote_code"] and c["local_files_only"]
        for c in calls
    )
    with pytest.raises(ValueError, match="already exists"):
        prepare_tokens.prepare(tmp_path / "first")
    rows["test"] = [record("ayakkabıyı", ("ayakkabı", "category"))]
    failed = prepare_tokens.prepare(tmp_path / "failed", local_files_only=True)
    assert not failed["passed"] and failed["models"][0]["failures"]
    assert not list((tmp_path / "failed").glob("*/*.jsonl"))
