"""Meaning, query hygiene, and edit stability are distinct product quality requirements."""

from urllib.parse import parse_qs, urlparse

import pytest

from heh_api.domain.search_intent import SearchIntentV2
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder


def parse_and_resolve(query: str) -> tuple[SearchIntentV2, dict[str, list[str]]]:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    result = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    return intent, parse_qs(urlparse(result.url).query)


@pytest.mark.parametrize("hedge", ["civarı", "civarında", "dolaylarında", "yaklaşık"])
def test_hedged_upper_bound_never_becomes_a_hard_filter(hedge: str) -> None:
    intent, params = parse_and_resolve(f"en fazla üç bin lira {hedge} erkek mont")
    price = next(c for c in intent.criteria if c.field == "price")
    assert price.modality == "should" and not price.required
    assert "prc" not in params


@pytest.mark.parametrize(
    ("query", "category", "wc"),
    [
        ("telefon değil Lenovo laptop 25000 TL geçmesin", "laptop", "103108"),
        ("laptop değil Samsung telefon", "cep_telefonu", "103498"),
        ("mont değil laptop", "laptop", "103108"),
    ],
)
def test_one_positive_category_survives_excluded_alternatives(
    query: str, category: str, wc: str
) -> None:
    intent, params = parse_and_resolve(query)
    assert intent.intent_type == "product_search"
    assert intent.category_key == category
    resolved = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert params.get("wc") == [wc] or f"-c{wc}" in resolved.url
    assert any(c.field == "category" and c.operator == "not_in" for c in intent.criteria)


def test_repeated_category_contradiction_does_not_disappear() -> None:
    intent, params = parse_and_resolve("laptop olmasın ama laptop olsun")
    assert intent.intent_type == "ambiguous"
    assert "wc" not in params


@pytest.mark.parametrize("retraction", ["demiyorum", "demedim", "kastetmedim"])
def test_retracted_negation_is_not_a_positive_or_negative_brand_filter(retraction: str) -> None:
    intent, params = parse_and_resolve(f"Nike olmasın {retraction} 42 numara ayakkabı")
    assert intent.intent_type == "ambiguous"
    assert not any(c.field == "brand" for c in intent.criteria)
    assert any(c.field == "unparsed" and "nike" in str(c.value) for c in intent.criteria)
    assert "wb" not in params


@pytest.mark.parametrize(
    "query",
    [
        "bana günlük kullanım için 3000 TL altında siyah bir mont lazım",
        "16GB RAM laptop en az 20000 TL en fazla 30000 TL",
        "en fazla üç bin lira civarı mont",
    ],
)
def test_price_language_is_not_a_product_keyword(query: str) -> None:
    intent, params = parse_and_resolve(query)
    q = params.get("q", [""])[0].lower()
    assert not any(word in q for word in ["3000", "20000", "30000", "üç bin", "civarı"])
    if "16GB" in query:
        assert "16" in q
    result = TrendyolURLBuilder().build_resolution(
        intent, load_mapping_snapshot(), rebuild_query_from_criteria=True
    )
    edited_q = parse_qs(urlparse(result.url).query).get("q", [""])[0].lower()
    assert not any(word in edited_q for word in ["3000", "20000", "30000"])


@pytest.mark.parametrize(
    ("model", "identifier"),
    [
        ("iPhone 15 Pro", "iphone 15 pro"),
        ("Sony WH-1000XM5", "wh-1000xm5"),
        ("Galaxy S24 Ultra", "galaxy s24 ultra"),
        ("Sony WF-1000XM5", "wf-1000xm5"),
        ("Apple AirPods", "airpods"),
    ],
)
def test_model_identifier_survives_edit_resolution(model: str, identifier: str) -> None:
    intent, _ = parse_and_resolve(f"{model} siyah 1000 TL altı")
    assert any(c.field == "model" and identifier == c.value for c in intent.criteria)
    result = TrendyolURLBuilder().build_resolution(
        intent, load_mapping_snapshot(), rebuild_query_from_criteria=True
    )
    q = parse_qs(urlparse(result.url).query).get("q", [""])[0].lower()
    assert identifier in q
    assert all(token in q.split() for token in model.lower().split())


def test_excluded_model_stays_excluded_without_erasing_positive_alternative() -> None:
    intent, params = parse_and_resolve("iPhone 13 olmasın iPhone 15 olsun")
    assert any(c.field == "model" and c.operator == "not_in" for c in intent.criteria)
    assert "iphone 13" not in params.get("q", [""])[0].lower()
    assert "iphone 15" in params.get("q", [""])[0].lower()


def test_models_reuse_boolean_scope_without_excluding_the_entire_brand() -> None:
    intent, _ = parse_and_resolve("iPhone 13 veya iPhone 15 olsun telefon")
    assert any(
        c.field == "model" and c.operator == "in" and c.value == ("iphone 13", "iphone 15")
        for c in intent.criteria
    )
    intent, _ = parse_and_resolve("iPhone 13 ve iPhone 14 olmasın telefon")
    excluded = {v for c in intent.criteria if c.field == "model" for v in c.value}
    assert excluded == {"iphone 13", "iphone 14"}
    assert not any(c.field == "brand" and c.operator == "not_in" for c in intent.criteria)


def test_retracted_model_is_preserved_as_unresolved_text() -> None:
    intent, _ = parse_and_resolve("iPhone 15 olmasın demiyorum telefon")
    assert intent.intent_type == "ambiguous"
    assert not any(c.field == "model" for c in intent.criteria)
    assert any(c.field == "unparsed" and "iphone 15" in str(c.value) for c in intent.criteria)


@pytest.mark.parametrize("token", ["16GB", "144Hz", "1l", "3000TL", "16-gb"])
def test_measurement_and_currency_tokens_are_not_models(token: str) -> None:
    intent, _ = parse_and_resolve(f"{token} laptop")
    assert not any(c.field == "model" for c in intent.criteria)
