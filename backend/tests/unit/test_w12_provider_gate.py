"""W12 evidence integrity, exact route authority, semantic preservation and URL boundary tests."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from heh_api.application.search_service import list_provider_capabilities
from heh_api.domain.mapping import FacetMappingEntry
from heh_api.domain.verification import UnsafeUrlConstructionError, validate_provider_url
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.evidence import (
    EVIDENCE_RESOURCE,
    ProviderEvidenceRegistry,
    load_provider_evidence,
)
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder, build_safe_query_string

_URL_CASES = json.loads(
    (Path(__file__).resolve().parents[3] / "tests/fixtures/provider-url-cases.v1.json").read_text(
        encoding="utf-8"
    )
)


def test_verified_entries_require_explicit_evidence_hash() -> None:
    entry = load_mapping_snapshot().categories[0].brands[0].model_dump()
    del entry["evidence_sha256"]
    with pytest.raises(ValidationError, match="SHA256"):
        FacetMappingEntry.model_validate(entry)


@pytest.mark.parametrize("key,value", [("schema_version", "2.0"), ("mobile_acceptance", "PASS")])
def test_web_bundle_cannot_silently_claim_mobile_acceptance(key: str, value: str) -> None:
    raw = resources.files("heh_api.mappings").joinpath(EVIDENCE_RESOURCE).read_bytes()
    document = json.loads(raw)
    document[key] = value
    with pytest.raises(ValueError, match="schema or mobile"):
        ProviderEvidenceRegistry(json.dumps(document).encode())


def test_packaged_browser_evidence_hash_is_bound_to_every_mapping() -> None:
    snapshot = load_mapping_snapshot()
    registry = load_provider_evidence()
    registry.validate_snapshot(snapshot)
    assert len(registry.records) >= 15
    assert len(snapshot.categories) == 6
    assert len(snapshot.verified_facet_routes) == 6
    for category in snapshot.categories:
        assert category.evidence_sha256 == registry.sha256
        assert category.category_status == "WEB_VERIFIED_PENDING_MOBILE"
        assert category.verified_platforms == ("web",)
    raw = resources.files("heh_api.mappings").joinpath(EVIDENCE_RESOURCE).read_bytes()
    assert hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == registry.sha256


@pytest.mark.parametrize(
    "change", ["hash", "record", "category", "timestamp", "mobile", "brand_id"]
)
def test_registry_rejects_unbound_or_mismatched_proof(change: str) -> None:
    snapshot = load_mapping_snapshot()
    registry = load_provider_evidence()
    category = snapshot.categories[0]
    if change == "brand_id":
        forged = category.brands[0].model_copy(update={"url_value": "999999"})
        with pytest.raises(ValueError, match="selected UI"):
            registry.validate_facet(forged, category.category_key)
        return
    changes: dict[str, dict[str, Any]] = {
        "hash": {"evidence_sha256": "0" * 64},
        "record": {"evidence_ref": "evidence/W12/browser-observations.json#missing"},
        "category": {"category_key": "laptop"},
        "timestamp": {"verified_at": datetime(2026, 11, 1, tzinfo=UTC)},
        "mobile": {"category_status": "FILTER_VERIFIED", "verified_platforms": ("web", "mobile")},
    }
    with pytest.raises(ValueError):
        registry.validate_category(category.model_copy(update=changes[change]))


@pytest.mark.parametrize("state", ["disabled", "future", "expired"])
def test_inactive_category_downgrades_capabilities_and_url_to_unknown(state: str) -> None:
    snapshot = load_mapping_snapshot()
    now = datetime.now(UTC)
    changes: dict[str, dict[str, Any]] = {
        "disabled": {"enabled": False},
        "future": {"verified_at": now + timedelta(days=1)},
        "expired": {"expires_at": now - timedelta(seconds=1)},
    }
    categories = tuple(
        c.model_copy(update=changes[state]) if c.category_key == "erkek_mont" else c
        for c in snapshot.categories
    )
    snapshot = snapshot.model_copy(update={"categories": categories})
    result = TrendyolURLBuilder().build_resolution(
        RuleBasedQueryUnderstandingAdapter().parse("siyah erkek mont").intent, snapshot, now=now
    )
    assert not any(c.field == "category" for c in result.applied_filters)
    assert any(c.field == "category" and c.status == "UNKNOWN" for c in result.query_only)
    assert "wc" not in parse_qs(urlparse(result.url).query)
    capability = next(
        c
        for c in list_provider_capabilities(snapshot, now=now).showcase_categories
        if c.category_key == "erkek_mont"
    )
    assert capability.status == "UNKNOWN" and not capability.supports_color


def test_disabled_price_and_brand_do_not_create_provider_filters() -> None:
    snapshot = load_mapping_snapshot()
    assert snapshot.price_range is not None
    categories = tuple(
        category.model_copy(
            update={
                "brands": tuple(b.model_copy(update={"enabled": False}) for b in category.brands)
            }
        )
        for category in snapshot.categories
    )
    snapshot = snapshot.model_copy(
        update={
            "categories": categories,
            "price_range": snapshot.price_range.model_copy(update={"enabled": False}),
        }
    )
    result = TrendyolURLBuilder().build_resolution(
        RuleBasedQueryUnderstandingAdapter().parse("Sony kulaklık en fazla 6000 tl").intent,
        snapshot,
    )
    assert not {"wb", "prc"} & parse_qs(urlparse(result.url).query).keys()
    assert not any(c.field in {"brand", "price"} for c in result.applied_filters)


def test_exact_observed_combined_route_is_used_and_can_be_disabled() -> None:
    snapshot = load_mapping_snapshot()
    intent = RuleBasedQueryUnderstandingAdapter().parse("Mavi siyah erkek mont").intent
    result = TrendyolURLBuilder().build_resolution(intent, snapshot)
    assert result.url == "https://www.trendyol.com/mavi-siyah-erkek-mont-x-b43-r14-g2-c118"
    assert result.route_strategy == "verified_facet_path"
    snapshot = snapshot.model_copy(
        update={
            "verified_facet_routes": tuple(
                r.model_copy(update={"enabled": False}) for r in snapshot.verified_facet_routes
            )
        }
    )
    fallback = TrendyolURLBuilder().build_resolution(intent, snapshot)
    assert fallback.route_strategy == "canonical_search_query"
    assert parse_qs(urlparse(fallback.url).query) == {
        "wc": ["118"],
        "wg": ["2"],
        "wb": ["43"],
        "wcl": ["14"],
    }


def test_unobserved_seo_combination_uses_proven_canonical_params() -> None:
    snapshot = load_mapping_snapshot()
    intent = RuleBasedQueryUnderstandingAdapter().parse("JBL bluetooth kulaklık").intent
    result = TrendyolURLBuilder().build_resolution(intent, snapshot)
    assert result.route_strategy == "canonical_search_query"
    assert parse_qs(urlparse(result.url).query)["wb"] == ["102285"]


def test_duplicate_mapping_keys_or_wrong_pool_parameter_are_rejected() -> None:
    snapshot = load_mapping_snapshot().model_dump(mode="json")
    snapshot["categories"][0]["brands"].append(snapshot["categories"][0]["brands"][0])
    with pytest.raises(ValidationError, match="Duplicate brand"):
        type(load_mapping_snapshot()).model_validate(snapshot)
    entry = load_mapping_snapshot().categories[0].model_dump(mode="json")
    entry["colors"][0]["url_param"] = "wb"
    with pytest.raises(ValidationError, match="Wrong provider parameter"):
        type(load_mapping_snapshot().categories[0]).model_validate(entry)


@pytest.mark.parametrize("malformed", ["no_facet", "hidden_query"])
def test_seo_registry_cannot_hide_unrequested_query_filters(malformed: str) -> None:
    route = load_mapping_snapshot().verified_facet_routes[0]
    value = route.model_dump(mode="json")
    if malformed == "no_facet":
        value.update(brand_keys=[], color_keys=[])
    else:
        value["url"] += "?prc=0-3000"
    with pytest.raises(ValidationError, match="must not hide"):
        type(route).model_validate(value)


def test_provider_ids_are_ascii_and_expiry_requires_timezone() -> None:
    snapshot = load_mapping_snapshot()
    category = snapshot.categories[0]
    value = category.model_dump(mode="json")
    value["wc_id"] = "1٣"
    with pytest.raises(ValidationError):
        type(category).model_validate(value)
    with pytest.raises(UnsafeUrlConstructionError):
        validate_provider_url(
            "https://www.trendyol.com/sr?wc=1%D9%A3", enforce_allowlisted_params=True
        )
    with pytest.raises(ValueError, match="expiry"):
        load_provider_evidence().validate_category(
            category.model_copy(update={"expires_at": datetime(2026, 12, 7)})
        )


@pytest.mark.parametrize(
    "query, forbidden",
    [
        ("Sony ve JBL bluetooth kulaklık", "wb"),
        ("Nike olmasın spor ayakkabı", "wb"),
        ("3000 tl altı erkek mont", "prc"),
        ("bütçem 4000 tl erkek mont", "prc"),
        ("3000,50 tl altı laptop", "prc"),
    ],
)
def test_no_silent_and_not_or_numeric_reinterpretation(query: str, forbidden: str) -> None:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    original = intent.model_dump(mode="json")
    result = TrendyolURLBuilder().build_resolution(intent, load_mapping_snapshot())
    assert forbidden not in parse_qs(urlparse(result.url).query)
    assert result.query_only or result.unsupported
    assert intent.model_dump(mode="json") == original


def test_or_and_long_tail_price_are_preserved_without_inventing_category_ids() -> None:
    snapshot = load_mapping_snapshot()
    builder = TrendyolURLBuilder()
    result = builder.build_resolution(
        RuleBasedQueryUnderstandingAdapter().parse("Sony veya JBL bluetooth kulaklık").intent,
        snapshot,
    )
    assert set(parse_qs(urlparse(result.url).query)["wb"][0].split(",")) == {"795", "102285"}
    result = builder.build_resolution(
        RuleBasedQueryUnderstandingAdapter().parse("en fazla 1500 tl sırt çantası").intent, snapshot
    )
    params = parse_qs(urlparse(result.url).query)
    assert params["prc"] == ["0-1500"] and "q" in params
    assert not {"wc", "wg", "wb", "wcl", "vr"} & params.keys()


@pytest.mark.parametrize(
    "url",
    [
        "https://www.trendyol.com:443/sr?q=mont",
        "https://www.trendyol.com./sr?q=mont",
        "https://www.trendyol.com/account",
        "https://www.trendyol.com/sr?q=mont#",
        "https://www.trendyol.com/sr?q=%0aHeader",
        "https://www.trendyol.com/sr?q=mont&q=laptop",
        "https://www.trendyol.com/sr?wb=44&wb=160",
        "https://www.trendyol.com/sr?wc=118%26redirect%3Devil",
        "https://www.trendyol.com/sr?prc=1000-4000.5",
        "https://www.trendyol.com/sony-x-b795-c108626-x-b1",
        "https://www.trendyol.com/sr\\evil?q=mont",
    ],
)
def test_external_url_parser_differentials_are_rejected(url: str) -> None:
    with pytest.raises(UnsafeUrlConstructionError):
        validate_provider_url(url, enforce_allowlisted_params=True)


@pytest.mark.parametrize("case", _URL_CASES, ids=[case["id"] for case in _URL_CASES])
def test_shared_mobile_backend_url_contract(case: dict[str, Any]) -> None:
    if case["valid"]:
        assert validate_provider_url(case["url"], enforce_allowlisted_params=True) == case["url"]
    else:
        with pytest.raises(UnsafeUrlConstructionError):
            validate_provider_url(case["url"], enforce_allowlisted_params=True)


@given(st.text(alphabet=st.characters(blacklist_categories=("Cc", "Cs")), min_size=1, max_size=100))
@settings(max_examples=120, deadline=None)
def test_query_encoding_fuzzer_roundtrips_and_is_deterministic(query: str) -> None:
    params = [("wc", "118"), ("q", query), ("wb", "43")]
    encoded = build_safe_query_string(params)
    assert build_safe_query_string(params) == encoded
    url = "https://www.trendyol.com/sr?" + encoded
    assert validate_provider_url(url, enforce_allowlisted_params=True) == url
    assert parse_qs(urlparse(url).query)["q"] == [query]
