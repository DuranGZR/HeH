"""Offline D46 mention inference in normalized-query coordinates; never calls the serving API."""

import argparse
import hashlib
import json
from pathlib import Path

import torch
from safetensors.torch import load_file
from transformers import AutoConfig, AutoModel, AutoTokenizer

from heh_nlp.data import MANIFEST, ROOT, load_splits, target
from heh_nlp.data_collator import LABELS
from heh_nlp.metrics import decode_bio
from heh_nlp.model import MultiTaskModel


@torch.inference_mode()
def infer(model, tokenizer, query, max_length=128):
    if not tokenizer.is_fast:
        raise ValueError("A fast tokenizer is required for source offsets")
    encoded = tokenizer(query, return_offsets_mapping=True, truncation=False)
    if len(encoded["input_ids"]) > max_length:
        raise ValueError("D46 sequence is too long; no silent truncation")
    offsets = encoded.pop("offset_mapping")
    words = {}
    for i, word in enumerate(encoded.word_ids()):
        if word is not None:
            words.setdefault(word, []).append(i)
    inputs = {
        name: torch.tensor([encoded[name]])
        for name in tokenizer.model_input_names
        if name in encoded
    }
    probabilities = model(**inputs)["slots"][0].softmax(-1)
    if not torch.isfinite(probabilities).all():
        raise ValueError("Nonfinite model probabilities")
    ids = probabilities.argmax(-1).tolist()
    tags = [LABELS[ids[p[0]]] for p in words.values()]
    word_offsets = [(offsets[p[0]][0], offsets[p[-1]][1]) for p in words.values()]
    spans, invalid = decode_bio(tags, word_offsets)
    result = []
    for field, start, end in spans:
        scores = [
            float(probabilities[p[0], ids[p[0]]])
            for p in words.values()
            if start <= offsets[p[0]][0] < end
        ]
        result.append(
            {
                "field": field,
                "start": start,
                "end": end,
                "surface": query[start:end],
                "raw_score": min(scores),
            }
        )
    return result, invalid


def load_checkpoint(experiment):
    registry = json.loads((ROOT / "ml/models/registry.json").read_text(encoding="utf-8"))
    metadata = json.loads((experiment / "training-config.json").read_text(encoding="utf-8"))
    entry = next(m for m in registry["models"] if m["id"] == metadata["model"])
    checkpoint = experiment / "model.safetensors"
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != entry["checkpoint_sha256"]:
        raise ValueError("Checkpoint differs from the registered trained artifact")
    _, splits = load_splits()
    categories = sorted({target(r, "category") for r in splits["train"]})
    if (
        metadata["categories"] != categories
        or metadata["slot_labels"] != list(LABELS)
        or metadata["revision"] != entry["revision"]
    ):
        raise ValueError("Checkpoint label/revision metadata mismatch")
    kwargs = {"revision": entry["revision"], "trust_remote_code": False, "local_files_only": True}
    tokenizer = AutoTokenizer.from_pretrained(entry["id"], use_fast=True, **kwargs)
    config = AutoConfig.from_pretrained(entry["id"], **kwargs)
    model = MultiTaskModel(AutoModel.from_config(config, attn_implementation="eager"), categories)
    model.load_state_dict(load_file(checkpoint))
    model.eval()
    torch.set_num_threads(2)
    return model, tokenizer, metadata, entry


def predict(experiment, inputs_path, output):
    if output.exists():
        raise ValueError("Output already exists")
    model, tokenizer, metadata, entry = load_checkpoint(experiment)
    source = json.loads(inputs_path.read_text(encoding="utf-8"))
    manifest_hash = hashlib.sha256(MANIFEST.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if (
        source["manifest_sha256"] != manifest_hash
        or source["coordinate_space"] != "normalized_query"
    ):
        raise ValueError("Input manifest or coordinate space mismatch")
    records = []
    invalid_bio = 0
    for row in source["records"]:
        spans, invalid = infer(model, tokenizer, row["query"], max_length=metadata["max_length"])
        invalid_bio += invalid
        records.append(
            {
                "id": row["id"],
                "batch": {
                    "query": row["query"],
                    "coordinate_space": "normalized_query",
                    "checkpoint_sha256": entry["checkpoint_sha256"],
                    "invalid_bio": invalid,
                    "spans": spans,
                },
            }
        )
    report = {
        "manifest_sha256": manifest_hash,
        "inputs_sha256": hashlib.sha256(inputs_path.read_bytes()).hexdigest(),
        "model": entry["id"],
        "records": records,
        "invalid_bio": invalid_bio,
        "score_scope": "minimum argmax word probability; uncalibrated, not correctness confidence",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = predict(args.experiment, args.inputs, args.output)
    print(json.dumps({"records": len(report["records"]), "invalid_bio": report["invalid_bio"]}))


if __name__ == "__main__":
    main()
