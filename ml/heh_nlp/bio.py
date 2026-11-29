"""Shared label contract and BIO decoding; no model/framework dependency."""

IGNORE_INDEX = -100
SLOT_FIELDS = ("category", "brand", "color", "size", "gender", "material", "attribute", "model")
LABELS = ("O", *(f"{prefix}-{field}" for field in SLOT_FIELDS for prefix in ("B", "I")))
LABEL2ID = {label: index for index, label in enumerate(LABELS)}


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
