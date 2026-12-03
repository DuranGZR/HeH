"""D47 concept retrieval only: no polarity decisions, provider IDs or active constraints."""

import hashlib
import re
import unicodedata

import numpy as np
import torch
import yaml

from heh_nlp.data import ROOT

CATALOG = ROOT / "data/ontology/attributes.v1.yaml"


def fold(text):
    return " ".join(
        unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower().split()
    )


def load_catalog(path=CATALOG):
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    if document["version"] != "1.0.0" or document["provider_filters"] is not False:
        raise ValueError("Catalog must be versioned and must not declare provider filters")
    source = (ROOT / document["source"]).resolve()
    expected_hash = document["source_sha256"]
    if not source.is_relative_to(ROOT) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise ValueError("Invalid catalog source path or hash")
    if hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected_hash:
        # Historical experiments must use their reviewed input, not newly added runtime aliases.
        source = (ROOT / "data/ontology/source-snapshots" / f"{expected_hash}.yaml").resolve()
    if (
        not source.is_relative_to(ROOT)
        or not source.is_file()
        or hashlib.sha256(source.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected_hash
    ):
        raise ValueError("Source aliases changed; review the semantic catalog explicitly")
    document = {**document, "resolved_source": source.relative_to(ROOT).as_posix()}
    aliases = yaml.safe_load(source.read_text(encoding="utf-8"))["attributes"]
    expected = {a["canonical_key"]: a for a in aliases}
    rows = document["attributes"]
    if len({r["key"] for r in rows}) != len(rows) or {r["key"] for r in rows} != set(expected):
        raise ValueError("Catalog keys must cover the source concepts exactly once")
    for row in rows:
        if set(row) != {"key", "field", "label", "description", "aliases"} or row["field"] not in {
            "attribute",
            "material",
        }:
            raise ValueError(
                "Only concept metadata is allowed; provider/polarity mapping is forbidden"
            )
        if (
            row["label"] != expected[row["key"]]["display_label"]
            or row["aliases"] != expected[row["key"]]["aliases"]
        ):
            raise ValueError("Source labels and aliases must not be silently rewritten")
        if (
            not isinstance(row["description"], str)
            or not row["description"].strip()
            or len(row["description"]) > 300
        ):
            raise ValueError("A short explicit concept definition is required")
    return document, rows


def lexical_match(text, catalog):
    folded = fold(text)
    matches = [
        (len(alias), row["key"])
        for row in catalog
        for alias in row["aliases"]
        if re.search(rf"(?<!\w){re.escape(fold(alias))}(?!\w)", folded)
    ]
    return sorted(matches, key=lambda item: (-item[0], item[1]))[0][1] if matches else None


def masked_mean(hidden, attention_mask):
    mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
    pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
    if not torch.isfinite(pooled).all() or (pooled.norm(dim=1) == 0).any():
        raise ValueError("Nonfinite or zero sentence embedding")
    return torch.nn.functional.normalize(pooled, dim=1)


@torch.inference_mode()
def encode_texts(model, tokenizer, texts, batch_size=16, max_length=128):
    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("batch_size must be positive")
    if not texts or any(not isinstance(t, str) or not t.strip() or len(t) > 500 for t in texts):
        raise ValueError("Embedding texts must be nonempty strings of at most 500 codepoints")
    model.eval()
    embeddings = []
    for start in range(0, len(texts), batch_size):
        encoded = tokenizer(
            texts[start : start + batch_size], padding=True, truncation=False, return_tensors="pt"
        )
        if encoded["input_ids"].shape[1] > max_length:
            raise ValueError("Embedding input too long; silent truncation is forbidden")
        vectors = masked_mean(model(**encoded).last_hidden_state, encoded["attention_mask"])
        embeddings.append(vectors.cpu().numpy())
    return np.concatenate(embeddings)


def rank_candidates(queries, index, k=5):
    if (
        queries.ndim != 2
        or index.ndim != 2
        or queries.shape[1] != index.shape[1]
        or not 1 <= k <= len(index)
    ):
        raise ValueError("Invalid embedding dimensions or top-k")
    if not np.isfinite(queries).all() or not np.isfinite(index).all():
        raise ValueError("Nonfinite embeddings")
    if not np.allclose(np.linalg.norm(queries, axis=1), 1, atol=1e-4) or not np.allclose(
        np.linalg.norm(index, axis=1), 1, atol=1e-4
    ):
        raise ValueError("Cosine retrieval requires unit-normalized embeddings")
    scores = np.clip(queries @ index.T, -1, 1)
    order = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    return order, np.take_along_axis(scores, order, axis=1)


def match_metrics(rows, predictions):
    if len(rows) != len(predictions):
        raise ValueError("Predictions do not cover the evaluation rows")
    positives = [i for i, row in enumerate(rows) if row["expected"] is not None]
    accepted = [i for i, pred in enumerate(predictions) if pred is not None]
    correct = sum(predictions[i] == rows[i]["expected"] for i in accepted)
    negatives = len(rows) - len(positives)
    false_positive = sum(rows[i]["expected"] is None for i in accepted)
    return {
        "n": len(rows),
        "positives": len(positives),
        "negatives": negatives,
        "accepted": len(accepted),
        "correct": correct,
        "wrong_match": len(accepted) - correct,
        "precision": correct / len(accepted) if accepted else None,
        "recall": correct / len(positives) if positives else None,
        "false_semantic_matches": false_positive,
        "negative_false_match_rate": false_positive / negatives if negatives else None,
        "abstentions": len(rows) - len(accepted),
    }


def retrieval_metrics(rows, ranks, scores, keys, cutoff):
    if len(rows) != len(ranks) or scores.shape != ranks.shape:
        raise ValueError("Retrieval rows and scores differ")
    predictions = [
        keys[int(ranks[i, 0])] if s >= cutoff else None for i, s in enumerate(scores[:, 0])
    ]
    result = match_metrics(rows, predictions)
    result["recall_at_k"] = {
        str(k): sum(
            row["expected"] in [keys[int(j)] for j in ranks[i, :k]]
            for i, row in enumerate(rows)
            if row["expected"] is not None
        )
        / result["positives"]
        if result["positives"]
        else None
        for k in (1, 3, 5)
    }
    return result


def select_cutoff(rows, ranks, scores, keys):
    """Dev-only: >=95% precision, <=5% negative FPR, >=5 accepts; otherwise disable."""
    if not len(rows):
        return {"cutoff": 1.000001, "enabled": False, "dev": None}
    options = sorted({float(s) for s in scores[:, 0]})
    eligible = []
    for cutoff in options:
        metrics = retrieval_metrics(rows, ranks, scores, keys, cutoff)
        if (
            metrics["accepted"] >= 5
            and metrics["precision"] >= 0.95
            and (metrics["negative_false_match_rate"] or 0) <= 0.05
        ):
            eligible.append((metrics["recall"] or 0, -cutoff, cutoff, metrics))
    if not eligible:
        return {
            "cutoff": 1.000001,
            "enabled": False,
            "dev": retrieval_metrics(rows, ranks, scores, keys, 1.000001),
        }
    _, _, cutoff, metrics = max(eligible, key=lambda item: item[:2])
    return {"cutoff": cutoff, "enabled": True, "dev": metrics}
