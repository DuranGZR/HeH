"""Pre-release provider fallback must preserve intent after all packaged proof expires."""

from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder


@pytest.mark.parametrize(
    "query",
    [
        "en fazla 3000 TL siyah M erkek mont",
        "Sony veya JBL bluetooth kulaklık en fazla 6000 TL",
        "Nike olmasın spor ayakkabı",
        "3000 TL altında siyah mont, deri olmasın",
        "Lenovo veya Asus laptop 20000-30000 TL",
    ],
)
def test_expiry_fallback_never_drops_or_reclassifies_intent(query: str) -> None:
    snapshot = load_mapping_snapshot()
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    before = intent.model_dump(mode="json")
    assert snapshot.price_range and snapshot.price_range.expires_at
    expiries = [snapshot.price_range.expires_at]
    for category in snapshot.categories:
        if category.expires_at:
            expiries.append(category.expires_at)
        expiries.extend(
            entry.expires_at
            for entry in (*category.brands, *category.colors, *category.sizes)
            if entry.expires_at
        )
    resolution = TrendyolURLBuilder().build_resolution(
        intent, snapshot, now=max(expiries) + timedelta(days=1)
    )
    assert intent.model_dump(mode="json") == before
    assert not resolution.applied_filters
    params = parse_qs(urlparse(resolution.url).query)
    assert not {"wc", "wg", "wb", "wcl", "vr", "prc"} & params.keys()
    classified = [item.criterion_id for item in (*resolution.query_only, *resolution.unsupported)]
    assert len(classified) == len(set(classified)) == len(intent.criteria)
    assert set(classified) == {c.id for c in intent.criteria}
    if "olmasın" in query:
        assert any(c.operator == "not_in" for c in intent.criteria)
        assert not any(item.operator == "not_in" for item in resolution.query_only)
