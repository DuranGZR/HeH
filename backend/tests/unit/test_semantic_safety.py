"""User-visible audit regressions: meaning must survive parsing, resolution and evaluation."""

from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from scripts.nlp.evaluate import evaluate_records
from scripts.nlp.validate_annotations import AnnotationRecordV1, AnnotationSpanV1

from heh_api.core.config import Settings
from heh_api.domain.search_intent import PriceValue, SearchCriterionNode
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app


@pytest.mark.parametrize("marker", ["istemem", "istemiyorum", "istenmiyor", "olmasın", "hariç"])
def test_excluded_nike_never_becomes_a_positive_filter(marker: str) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(f"Nike {marker} spor ayakkabı")
    resolution = TrendyolURLBuilder().build_resolution(result.intent, load_mapping_snapshot())
    assert any(c.value == ("nike",) and c.operator == "not_in" for c in result.intent.criteria)
    assert "wb" not in parse_qs(urlparse(resolution.url).query)
    assert "nike" not in resolution.url.lower()
    assert resolution.unsupported


def test_million_is_scaled_and_unspecified_gender_is_never_invented() -> None:
    adapter = RuleBasedQueryUnderstandingAdapter()
    result = adapter.parse("1 milyon geçmesin laptop")
    price = next(c.value for c in result.intent.criteria if c.field == "price")
    assert isinstance(price, PriceValue) and price.max_amount == Decimal("1000000")
    coat = adapter.parse("Nike mont")
    assert next(c.value for c in coat.intent.criteria if c.field == "category") == "mont"
    resolution = TrendyolURLBuilder().build_resolution(coat.intent, load_mapping_snapshot())
    assert "wg" not in parse_qs(urlparse(resolution.url).query)


@pytest.mark.parametrize(
    "query",
    [
        "3000 altı erkek mont",
        "3000,50 TL altı erkek mont",
        "3000 civarı erkek mont",
    ],
)
def test_unrepresentable_or_soft_price_is_never_claimed_as_an_exact_filter(query: str) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(query)
    resolution = TrendyolURLBuilder().build_resolution(result.intent, load_mapping_snapshot())
    assert "prc" not in parse_qs(urlparse(resolution.url).query)
    assert not any(f.field == "price" for f in resolution.applied_filters)
    assert any(f.field == "price" for f in (*resolution.query_only, *resolution.unsupported))


def test_inclusive_integer_price_still_uses_verified_prc() -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse("en fazla 3000 TL erkek mont")
    resolution = TrendyolURLBuilder().build_resolution(result.intent, load_mapping_snapshot())
    assert parse_qs(urlparse(resolution.url).query)["prc"] == ["0-3000"]


def test_unknown_feature_remains_visible_and_survives_edit_without_restoring_deleted_price() -> (
    None
):
    client = TestClient(create_app(Settings(env="test")))
    parsed = client.post(
        "/api/v1/search/parse", json={"text": "rüzgar kesen erkek mont en fazla 4000 TL"}
    ).json()
    intent = parsed["intent"]
    assert any(
        c["field"] == "unparsed" and "rüzgar kesen" in c["value"] for c in intent["criteria"]
    )
    assert parsed["confidence_state"] != "high"
    intent["criteria"] = [c for c in intent["criteria"] if c["field"] != "price"]
    resolved = client.post("/api/v1/search/resolve", json={"intent": intent}).json()
    query = parse_qs(urlparse(resolved["resolution"]["url"]).query)
    assert "rüzgar kesen" in query["q"][0]
    assert "4000" not in resolved["resolution"]["url"]
    assert any("çözümlenemedi" in warning for warning in resolved["warnings"])


def test_and_brands_and_cross_category_or_are_not_silently_changed_into_filters() -> None:
    adapter = RuleBasedQueryUnderstandingAdapter()
    builder = TrendyolURLBuilder()
    snapshot = load_mapping_snapshot()
    conjunctive = builder.build_resolution(
        adapter.parse("Sony ve JBL bluetooth kulaklık").intent, snapshot
    )
    assert "wb" not in parse_qs(urlparse(conjunctive.url).query)
    assert len([f for f in conjunctive.unsupported if f.field == "brand"]) == 2
    mixed = adapter.parse("Sony kulaklık veya Samsung telefon")
    resolution = builder.build_resolution(mixed.intent, snapshot)
    assert mixed.confidence_state == "abstain"
    assert not resolution.applied_filters
    assert "telefon" in parse_qs(urlparse(resolution.url).query)["q"][0]


@pytest.mark.parametrize("number", ["9" * 40, "9" * 450, "3000.1234"])
def test_numeric_edge_inputs_do_not_crash_the_api(number: str) -> None:
    client = TestClient(create_app(Settings(env="test")), raise_server_exceptions=False)
    assert client.post(
        "/api/v1/search/parse", json={"text": f"{number} TL altı laptop"}
    ).status_code in {200, 422}


def test_price_contract_rejects_unbounded_and_nonfinite_values() -> None:
    for value in ("NaN", "Infinity", "1e100", "-1", "1.001"):
        with pytest.raises(ValidationError):
            PriceValue(max_amount=Decimal(value))


def test_asr_offsets_explicitly_reference_normalized_text() -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse("cey bi el kulaklık").intent
    assert intent.span_coordinate_space == "normalized_query"
    for criterion in intent.criteria:
        if criterion.span_start is not None and criterion.span_end is not None:
            assert (
                intent.normalized_query[criterion.span_start : criterion.span_end]
                == criterion.source_span
            )


def test_negation_evaluation_uses_gold_not_only_parser_polarity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wrong = RuleBasedQueryUnderstandingAdapter().parse("Nike spor ayakkabı")
    monkeypatch.setattr(RuleBasedQueryUnderstandingAdapter, "parse", lambda *args, **kwargs: wrong)
    record = AnnotationRecordV1(
        id="audit_neg",
        query="Nike istemem spor ayakkabı",
        provenance="synthetic_curated",
        source_id="audit",
        template_family="audit_neg",
        category_key="spor_ayakkabi",
        is_showcase=True,
        spans=(
            AnnotationSpanV1(
                span_id="n1",
                field="brand",
                canonical_value="nike",
                surface="Nike",
                start=0,
                end=4,
                polarity="negative",
                modality="must_not",
            ),
        ),
    )
    assert evaluate_records("audit", [record]).zero_negation_leak is False


def test_price_evaluation_distinguishes_strict_from_inclusive_gold() -> None:
    record = AnnotationRecordV1(
        id="audit_price",
        query="3000 altı laptop",
        provenance="synthetic_curated",
        source_id="audit",
        template_family="audit_price",
        spans=(
            AnnotationSpanV1(
                span_id="p1",
                field="price",
                canonical_value="0..3000",
                surface="3000 altı",
                start=0,
                end=9,
                min_inclusive=True,
                max_inclusive=True,
            ),
        ),
    )
    assert evaluate_records("audit", [record]).price_f1 == 0.0


def test_expired_price_proof_never_applies_prc() -> None:
    from datetime import UTC, datetime

    result = RuleBasedQueryUnderstandingAdapter().parse("en fazla 3000 TL laptop")
    resolution = TrendyolURLBuilder().build_resolution(
        result.intent,
        load_mapping_snapshot(),
        now=datetime(2027, 1, 1, tzinfo=UTC),
    )
    assert not resolution.applied_filters
    assert any(f.field == "price" and f.status == "UNKNOWN" for f in resolution.query_only)


@pytest.mark.parametrize("mode", ["shadow", "hybrid"])
def test_unimplemented_modes_cannot_be_reported_as_active(mode: str) -> None:
    with pytest.raises(ValidationError, match="Only rules mode"):
        Settings.model_validate({"nlp_mode": mode})


def test_malformed_logic_group_ids_return_422_instead_of_500() -> None:
    client = TestClient(create_app(Settings(env="test")), raise_server_exceptions=False)
    intent = RuleBasedQueryUnderstandingAdapter().parse("laptop").intent.model_dump(mode="json")
    intent["logic_groups"] = [{"operator": "all_of", "criterion_ids": [["cat-1"]]}]
    assert client.post("/api/v1/search/resolve", json={"intent": intent}).status_code == 422


def test_snapshot_checksum_rejects_tampering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "bad.json").write_text("{}", encoding="utf-8")
    (tmp_path / "bad.json.sha256").write_text("0" * 64, encoding="ascii")
    monkeypatch.setattr(
        "heh_api.infrastructure.snapshot_loader.resources.files", lambda package: tmp_path
    )
    with pytest.raises(ValueError, match="checksum mismatch"):
        load_mapping_snapshot("bad.json")


@pytest.mark.parametrize(
    "query",
    [
        "Sony veya siyah kulaklık",
        "ANC veya kablosuz kulaklık",
        "Sony veya bilinmeyenmarka kulaklık",
        "1000-2000 veya 1500-3000 TL laptop",
        "Nike istemezdim spor ayakkabı",
    ],
)
def test_unresolved_boolean_scope_does_not_produce_definite_filters(query: str) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(query)
    assert result.confidence_state == "abstain"
    resolution = TrendyolURLBuilder().build_resolution(result.intent, load_mapping_snapshot())
    assert not resolution.applied_filters


def test_empty_strict_price_interval_is_a_conflict_not_a_crash() -> None:
    client = TestClient(create_app(Settings(env="test")), raise_server_exceptions=False)
    response = client.post("/api/v1/search/parse", json={"text": "0 TL altı laptop"})
    assert response.status_code == 200
    assert response.json()["confidence_state"] == "abstain"
    assert not response.json()["resolution"]["applied_filters"]


def test_missing_expiry_cannot_make_price_evidence_valid_forever() -> None:
    snapshot = load_mapping_snapshot()
    assert snapshot.price_range is not None
    missing_deadline = snapshot.model_copy(
        update={
            "price_range": snapshot.price_range.model_copy(update={"expires_at": None}),
        }
    )
    intent = RuleBasedQueryUnderstandingAdapter().parse("en fazla 3000 TL laptop").intent
    resolution = TrendyolURLBuilder().build_resolution(intent, missing_deadline)
    assert "prc" not in parse_qs(urlparse(resolution.url).query)


def test_forged_criterion_operator_cannot_disagree_with_its_value() -> None:
    with pytest.raises(ValidationError):
        SearchCriterionNode(
            id="p",
            field="price",
            operator="gte",
            value=PriceValue(max_amount=Decimal(3000)),
            display_label="3000+",
        )
    with pytest.raises(ValidationError):
        SearchCriterionNode(
            id="b", field="brand", operator="gte", value="sony", display_label="Sony"
        )
    with pytest.raises(ValidationError):
        SearchCriterionNode(id="b", field="brand", operator="in", value=(), display_label="Marka")


def test_editing_an_approximate_price_clears_the_obsolete_warning() -> None:
    client = TestClient(create_app(Settings(env="test")))
    intent = (
        RuleBasedQueryUnderstandingAdapter()
        .parse("3000 civarı laptop")
        .intent.model_dump(mode="json")
    )
    price = next(c for c in intent["criteria"] if c["field"] == "price")
    price.update(required=True, modality="must", provenance="user_edit")
    response = client.post("/api/v1/search/resolve", json={"intent": intent})
    assert response.status_code == 200
    assert not any("Yaklaşık" in warning for warning in response.json()["warnings"])


def test_conversational_voice_fillers_and_applied_price_stay_clean() -> None:
    """Ensure natural Turkish voice fillers don't pollute `unparsed` or `q=` fallback URLs."""
    adapter = RuleBasedQueryUnderstandingAdapter()
    builder = TrendyolURLBuilder()
    snapshot = load_mapping_snapshot()

    showcase_spoken = adapter.parse(
        "Siyah bir ayakkabı bakmak istiyorum Nike marka olsun bir de en fazla 7000 TL olsun",
        input_source="voice",
    )
    assert not any(c.field == "unparsed" for c in showcase_spoken.intent.criteria)
    showcase_res = builder.build_resolution(showcase_spoken.intent, snapshot)
    showcase_qs = parse_qs(urlparse(showcase_res.url).query)
    assert showcase_qs == {"wc": ["109"], "wb": ["44"], "wcl": ["14"], "prc": ["0-7000"]}

    long_tail_spoken = adapter.parse(
        "Kendime bir tane bot almak istiyorum siyah olsun en fazla 7000 TL olsun",
        input_source="voice",
    )
    unparsed_items = [c for c in long_tail_spoken.intent.criteria if c.field == "unparsed"]
    assert len(unparsed_items) == 1
    assert unparsed_items[0].value == "bot"
    long_tail_res = builder.build_resolution(long_tail_spoken.intent, snapshot)
    long_tail_qs = parse_qs(urlparse(long_tail_res.url).query)
    assert long_tail_qs["prc"] == ["0-7000"]
    assert long_tail_qs["q"] == ["bot siyah"]
