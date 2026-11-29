"""D43: raw Unicode character spans to first-subword BIO supervision."""

import unicodedata
from collections.abc import Mapping, Sequence
from itertools import pairwise

from transformers import PreTrainedTokenizerFast

IGNORE_INDEX = -100
SLOT_FIELDS = ("category", "brand", "color", "size", "gender", "material", "attribute", "model")
RULE_FIELDS = frozenset({"price", "unit"})
LABELS = ("O", *(f"{prefix}-{field}" for field in SLOT_FIELDS for prefix in ("B", "I")))
LABEL2ID = {label: index for index, label in enumerate(LABELS)}


class AlignmentError(ValueError):
    """An example cannot be supervised without changing or losing an annotated boundary."""


def align_spans(
    text: str,
    spans: Sequence[Mapping],
    offsets: Sequence[tuple[int, int]],
    word_ids: Sequence[int | None],
    special_tokens_mask: Sequence[int],
) -> list[int]:
    """Label each word's first piece; reject ambiguous boundaries instead of guessing."""
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > 500
        or unicodedata.normalize("NFC", text) != text
    ):
        raise AlignmentError("Query must be nonempty NFC text of at most 500 codepoints")
    if not (len(offsets) == len(word_ids) == len(special_tokens_mask)):
        raise AlignmentError("Tokenizer metadata lengths disagree")

    validated = []
    for span in spans:
        if not isinstance(span, Mapping):
            raise AlignmentError("Annotation span must be a mapping")
        field = span.get("field")
        if field not in (*SLOT_FIELDS, *RULE_FIELDS):
            raise AlignmentError(f"Unknown annotation field: {field}")
        start, end = span.get("start"), span.get("end")
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(text)
            or text[start:end] != span.get("surface")
        ):
            raise AlignmentError("Annotation offsets/surface do not match the original query")
        validated.append(span)
    ordered = []
    previous_end = 0
    for span in sorted(validated, key=lambda item: item["start"]):
        if span["start"] < previous_end:
            raise AlignmentError("Overlapping annotation spans")
        previous_end = span["end"]
        if span["field"] in SLOT_FIELDS:
            ordered.append(span)

    words: dict[int, list[int]] = {}
    last_word = -1
    for i, ((start, end), word, special) in enumerate(
        zip(offsets, word_ids, special_tokens_mask, strict=True)
    ):
        if special not in (0, 1):
            raise AlignmentError("Invalid special token mask")
        if special:
            if word is not None or (start, end) != (0, 0):
                raise AlignmentError("Special token has text coordinates")
            continue
        if (
            type(word) is not int
            or word < 0
            or word < last_word
            or type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= len(text)
        ):
            raise AlignmentError("Invalid token offsets or word IDs")
        words.setdefault(word, []).append(i)
        last_word = word

    labels = [IGNORE_INDEX] * len(offsets)
    seen: set[int] = set()
    previous_word_end = 0
    for pieces in words.values():
        start = offsets[pieces[0]][0]
        end = offsets[pieces[-1]][1]
        if start < previous_word_end or any(
            offsets[b][0] < offsets[a][1] for a, b in pairwise(pieces)
        ):
            raise AlignmentError("Tokenizer returned overlapping or reordered word pieces")
        previous_word_end = end
        matches = [
            j for j, span in enumerate(ordered) if start < span["end"] and end > span["start"]
        ]
        if not matches:
            labels[pieces[0]] = LABEL2ID["O"]
            continue
        if len(matches) != 1:
            raise AlignmentError("A tokenizer word crosses two entity spans")
        owner = matches[0]
        span = ordered[owner]
        if start < span["start"] or end > span["end"]:
            raise AlignmentError("Entity boundary cuts through a tokenizer word")
        prefix = "I" if owner in seen else "B"
        labels[pieces[0]] = LABEL2ID[f"{prefix}-{span['field']}"]
        seen.add(owner)
    if len(seen) != len(ordered):
        raise AlignmentError("An annotated entity has no supervised token")
    return labels


def encode_record(
    record: Mapping, tokenizer: PreTrainedTokenizerFast, *, max_length: int = 128
) -> dict[str, list[int]]:
    """Return only model input columns and labels; never normalize or truncate the query."""
    if not tokenizer.is_fast:
        raise AlignmentError("A fast tokenizer with original-text offsets is required")
    if type(max_length) is not int or not 2 <= max_length <= tokenizer.model_max_length:
        raise AlignmentError("Invalid max_length for this tokenizer")
    text = record["query"]
    if not isinstance(text, str):
        raise AlignmentError("Query must be a string")
    encoded = tokenizer(
        text,
        add_special_tokens=True,
        truncation=False,
        return_offsets_mapping=True,
        return_special_tokens_mask=True,
    )
    if len(encoded["input_ids"]) > max_length:
        raise AlignmentError(f"Sequence exceeds max_length={max_length}; no truncation is allowed")
    try:
        labels = align_spans(
            text,
            record["spans"],
            encoded["offset_mapping"],
            encoded.word_ids(),
            encoded["special_tokens_mask"],
        )
    except AlignmentError as exc:
        raise AlignmentError(f"{record.get('id', '<query>')}: {exc}") from exc
    features = {
        name: list(encoded[name]) for name in tokenizer.model_input_names if name in encoded
    }
    features["labels"] = labels
    return features
