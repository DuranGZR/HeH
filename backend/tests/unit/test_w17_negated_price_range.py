"""A disjoint excluded price range must never turn into a positive marketplace range."""

from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from heh_api.core.config import Settings
from heh_api.domain.search_intent import PARSER_VERSION, PriceValue
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app


@pytest.mark.parametrize(
    "query",
    [
        "2000-3000 TL arası değil, siyah mont",
        "2000 ile 3000 TL arası olmasın erkek mont",
        "minimum 2000 maksimum 3000 TL arası değil mont",
        "iki üç bin arası hariç mont",
    ],
)
def test_negated_price_range_stays_visible_without_positive_price(query: str) -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(query)
    assert not any(c.field == "price" for c in result.intent.criteria)
    assert result.confidence_state != "high"
    assert any(c.field == "unparsed" for c in result.intent.criteria)
    resolution = TrendyolURLBuilder().build_resolution(result.intent, load_mapping_snapshot())
    assert "prc" not in parse_qs(urlparse(resolution.url).query)
    assert not any(c.field == "price" for c in resolution.applied_filters)


def test_negated_color_after_positive_price_does_not_disable_valid_price() -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse(
        "2000-3000 TL arası kırmızı değil siyah mont"
    )
    price = next(c.value for c in result.intent.criteria if c.field == "price")
    assert isinstance(price, PriceValue)
    assert price.min_amount == Decimal("2000") and price.max_amount == Decimal("3000")
    assert any(c.field == "color" and c.operator == "not_in" for c in result.intent.criteria)


def test_negated_single_bound_and_stronger_positive_bound_remain_exact() -> None:
    result = RuleBasedQueryUnderstandingAdapter().parse("3000 TL altı değil, en az 5000 TL laptop")
    price = next(c.value for c in result.intent.criteria if c.field == "price")
    assert isinstance(price, PriceValue)
    assert price.min_amount == Decimal("5000") and price.min_inclusive
    assert price.max_amount is None


def test_http_parse_does_not_apply_a_negated_range() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        response = client.post(
            "/api/v1/search/parse", json={"text": "2000-3000 TL arası değil, siyah mont"}
        )
    assert response.status_code == 200
    data = response.json()
    assert data["parser_version"] == PARSER_VERSION
    assert data["nlp_mode"] == "rules" and data["onnx_model_version"] is None
    assert data["confidence_state"] != "high"
    assert not any(c["field"] == "price" for c in data["resolution"]["applied_filters"])
    assert any(c["field"] == "unparsed" for c in data["intent"]["criteria"])
