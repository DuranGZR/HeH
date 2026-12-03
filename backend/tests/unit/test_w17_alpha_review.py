"""Manual alpha intake must not manufacture consent, labels, or private query logs."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from scripts.nlp.alpha_review import AlphaReviewRecord, load_reviews, summarize


def example() -> dict[str, object]:
    return {
        "id": "alpha-ui-price",
        "source": "synthetic_curated",
        "pii_reviewed": True,
        "query": "3000 TL altında siyah mont, deri olmasın",
        "expected_meaning": "A positive exclusive price bound and a separate leather exclusion.",
        "issue_type": "ui_grouping",
        "field": "price",
        "severity": "P1",
    }


def test_user_correction_requires_recorded_consent_and_manual_review() -> None:
    data = {**example(), "source": "consented_user_correction"}
    with pytest.raises(ValidationError):
        AlphaReviewRecord.model_validate(data)
    accepted = AlphaReviewRecord.model_validate({**data, "consent_ref": "consent-0123456789abcdef"})
    assert summarize([accepted])["consented_user_corrections"] == 1
    for unsafe in (False, "true", 1):
        with pytest.raises(ValidationError):
            AlphaReviewRecord.model_validate({**example(), "pii_reviewed": unsafe})


@pytest.mark.parametrize("field", ["query", "expected_meaning"])
def test_personal_data_is_rejected_in_query_and_human_expectation(field: str) -> None:
    with pytest.raises(ValidationError):
        AlphaReviewRecord.model_validate({**example(), field: "contact@example.test"})


def test_rejection_does_not_echo_input_and_duplicates_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "review.jsonl"
    path.write_text(json.dumps({**example(), "query": "contact@example.test"}), encoding="utf-8")
    with pytest.raises(ValueError, match="line 1") as caught:
        load_reviews(path)
    assert "contact@" not in str(caught.value)
    line = json.dumps(example())
    path.write_text(line + "\n" + line, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        load_reviews(path)


def test_summary_has_no_raw_queries_and_empty_input_is_not_pilot_acceptance(tmp_path: Path) -> None:
    path = tmp_path / "review.jsonl"
    path.write_text("", encoding="utf-8")
    result = summarize(load_reviews(path))
    assert result["records"] == 0 and result["pilot_acceptance"] == "VERIFY_REQUIRED"
    result = summarize([AlphaReviewRecord.model_validate(example())])
    assert result["issue_counts"] == {"ui_grouping": 1}
    assert "query" not in json.dumps(result) and "expected_meaning" not in json.dumps(result)
    assert result["training_data_modified"] is False
