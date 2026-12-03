"""Validate manually reviewed alpha corrections; emit aggregate triage, never raw queries."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from heh_api.domain.search_intent import CriterionField
from scripts.nlp.validate_annotations import detect_pii_violations


class AlphaReviewRecord(BaseModel):
    """Human-authored expected meaning; parser output is never a ground-truth label."""

    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    id: str = Field(pattern=r"^alpha-[a-z0-9-]{1,48}$")
    source: Literal["synthetic_curated", "consented_user_correction"]
    consent_ref: str | None = Field(default=None, pattern=r"^consent-[a-f0-9]{16}$")
    pii_reviewed: bool
    query: str = Field(min_length=1, max_length=500)
    expected_meaning: str = Field(min_length=1, max_length=1000)
    issue_type: Literal[
        "price", "negation", "or", "entity", "unparsed", "provider", "ui_grouping", "asr"
    ]
    field: CriterionField
    severity: Literal["P0", "P1", "P2"]

    @model_validator(mode="after")
    def validate_review(self) -> Self:
        if not self.pii_reviewed:
            raise ValueError("Manual privacy review is required")
        if self.source == "consented_user_correction" and self.consent_ref is None:
            raise ValueError("User corrections require a separate recorded consent reference")
        if self.source == "synthetic_curated" and self.consent_ref is not None:
            raise ValueError("Synthetic examples must not claim participant consent")
        if not self.query.strip() or not self.expected_meaning.strip():
            raise ValueError("Query and human expected meaning must not be blank")
        if detect_pii_violations(self.query) or detect_pii_violations(self.expected_meaning):
            raise ValueError("Potential personal data must be removed before review ingestion")
        return self


def load_reviews(path: Path) -> list[AlphaReviewRecord]:
    if path.stat().st_size > 5_000_000:
        raise ValueError("Review file exceeds the manual ingestion limit")
    records: list[AlphaReviewRecord] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        if len(line) > 16_000:
            raise ValueError(f"Review line {line_number} exceeds the record limit")
        try:
            record = AlphaReviewRecord.model_validate_json(line)
        except ValidationError:
            raise ValueError(f"Invalid alpha review on line {line_number}") from None
        if record.id in seen:
            raise ValueError(f"Duplicate alpha review on line {line_number}")
        seen.add(record.id)
        records.append(record)
    return records


def summarize(records: list[AlphaReviewRecord]) -> dict[str, object]:
    users = sum(r.source == "consented_user_correction" for r in records)
    return {
        "schema_version": "1.0.0",
        "records": len(records),
        "consented_user_corrections": users,
        "synthetic_records": len(records) - users,
        "issue_counts": dict(sorted(Counter(r.issue_type for r in records).items())),
        "field_counts": dict(sorted(Counter(r.field for r in records).items())),
        "severity_counts": dict(sorted(Counter(r.severity for r in records).items())),
        "pilot_acceptance": "VERIFY_REQUIRED",
        "drift_assessment": "NOT_EVALUATED",
        "training_data_modified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = summarize(load_reviews(args.input))
        if args.output:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(result, indent=2) + "\n")
    except (OSError, ValueError):
        parser.exit(
            1, "Alpha review rejected; check local consent/privacy/format and output path.\n"
        )
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
