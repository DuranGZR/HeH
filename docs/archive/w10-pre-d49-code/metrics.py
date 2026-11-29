"""Comparable offline candidate metrics; no polarity or provider semantics."""

import unicodedata
from collections import Counter

from sklearn.metrics import accuracy_score, classification_report, f1_score

from heh_nlp.data import target
from heh_nlp.data_collator import SLOT_FIELDS


def decode_bio(tags, word_offsets):
    """Decode word-level BIO, treating an orphan I as a new entity explicitly."""
    spans = []
    current = None
    invalid = 0
    for tag, (start, end) in zip(tags, word_offsets, strict=True):
        if tag == "O":
            if current:
                spans.append(current)
                current = None
            continue
        prefix, field = tag.split("-", 1)
        if prefix not in ("B", "I") or field not in SLOT_FIELDS:
            raise ValueError("Invalid BIO label")
        if prefix == "I" and (current is None or current[0] != field):
            invalid += 1
        if prefix == "I" and current and current[0] == field:
            current = (field, current[1], end)
        else:
            if current:
                spans.append(current)
            current = (field, start, end)
    if current:
        spans.append(current)
    return spans, invalid


def entity_counts(expected, predicted):
    gold, pred = set(map(tuple, expected)), set(map(tuple, predicted))
    return {"tp": len(gold & pred), "fp": len(pred - gold), "fn": len(gold - pred)}


def prf(counts):
    tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
    return {
        **dict(counts),
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
    }


def candidate_key(field, surface):
    text = unicodedata.normalize("NFC", surface).replace("İ", "i").replace("I", "ı").lower()
    return field, " ".join(text.split())


def score(rows, predictions):
    if [r["id"] for r in rows] != [p["id"] for p in predictions]:
        raise ValueError("Prediction IDs/order do not match evaluation split")
    result = {}
    for task in ("category", "ood"):
        truth = [target(r, task) for r in rows]
        pred = [p[task] for p in predictions]
        result[task] = {
            "accuracy": accuracy_score(truth, pred),
            "macro_f1": f1_score(truth, pred, average="macro", zero_division=0),
            "per_class": classification_report(truth, pred, output_dict=True, zero_division=0),
        }
    if not all("spans" in p for p in predictions):
        return result
    strict = Counter(tp=0, fp=0, fn=0)
    candidates = Counter(tp=0, fp=0, fn=0)
    per_field = {f: Counter(tp=0, fp=0, fn=0) for f in SLOT_FIELDS}
    exact = 0
    for row, prediction in zip(rows, predictions, strict=True):
        gold = [
            (s["field"], s["start"], s["end"]) for s in row["spans"] if s["field"] in SLOT_FIELDS
        ]
        pred = prediction["spans"]
        strict.update(entity_counts(gold, pred))
        exact += set(gold) == set(map(tuple, pred))
        for field, counts in per_field.items():
            counts.update(
                entity_counts(
                    [s for s in gold if s[0] == field], [s for s in pred if s[0] == field]
                )
            )
        gold_keys = [candidate_key(f, row["query"][s:e]) for f, s, e in gold]
        pred_keys = prediction.get("candidate_keys")
        if pred_keys is None:
            pred_keys = [candidate_key(f, row["query"][s:e]) for f, s, e in pred]
        candidates.update(entity_counts(gold_keys, pred_keys))
    result["slots"] = {
        "strict": prf(strict),
        "candidate_surface": prf(candidates),
        "exact_query_rate": exact / len(rows),
        "per_field": {f: prf(c) for f, c in per_field.items()},
    }
    return result
