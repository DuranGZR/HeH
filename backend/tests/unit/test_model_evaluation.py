"""Model evaluation must measure predictions, with case-normalized reference values."""

import pytest
from scripts.nlp.evaluate import _gold_negative_key, evaluate_records
from scripts.nlp.validate_annotations import AnnotationRecordV1, AnnotationSpanV1

from heh_api.domain.search_intent import normalize_turkish_text


def test_model_recall_is_measured_instead_of_assuming_empty_predictions() -> None:
    query = "iPhone 15 telefon"
    span = AnnotationSpanV1(
        span_id="model_1",
        field="model",
        canonical_value="iPhone 15",
        surface="iPhone 15",
        start=0,
        end=9,
    )
    record = AnnotationRecordV1(
        id="model_eval_1",
        query=query,
        provenance="synthetic_curated",
        source_id="unit_test",
        template_family="model_evaluation",
        spans=(span,),
    )
    measured = evaluate_records("unit", [record], client=None)
    assert measured.model_recall == measured.model_precision == measured.model_f1 == 1.0
    extra = record.model_copy(update={"query": "iPhone 15 veya iPhone 13 telefon"})
    extra_measured = evaluate_records("unit", [extra], client=None)
    assert extra_measured.model_recall == 1.0
    assert extra_measured.model_precision == 0.5
    assert extra_measured.model_f1 == pytest.approx(2 / 3)
    missing = record.model_copy(update={"query": "bilinmeyen ürün"})
    assert evaluate_records("unit", [missing], client=None).model_recall == 0.0
    negative = span.model_copy(update={"polarity": "negative", "modality": "must_not"})
    assert _gold_negative_key(negative) == f"model:{normalize_turkish_text('iPhone 15')}"
