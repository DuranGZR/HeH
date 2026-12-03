"""Hybrid search combines verified facets with faithful positive keyword projections."""

import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from heh_api.core.config import Settings
from heh_api.domain.search_intent import LinkResolution
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from heh_api.main import create_app


def resolve(query: str, edited: bool = False) -> LinkResolution:
    intent = RuleBasedQueryUnderstandingAdapter().parse(query).intent
    return TrendyolURLBuilder().build_resolution(
        intent, load_mapping_snapshot(), rebuild_query_from_criteria=edited
    )


@pytest.mark.parametrize(
    "query",
    [
        "Samsung veya Dell monitör IPS USB-C en az 120 Hz 5000 ile 10000 TL arası beyaz olmasın",
        "Sony bluetooth kulaklık ANC mikrofonlu en fazla 4000 TL",
        "Lenovo laptop FreeDOS en az 16 GB RAM en az 512 GB SSD en fazla 30000 TL",
        "iPhone 15 Pro siyah telefon en fazla 45000 TL",
        "rüzgar kesen siyah erkek mont en fazla 4000 TL deri olmasın",
    ],
)
def test_initial_parse_and_unchanged_edit_use_identical_keyword_policy(query: str) -> None:
    initial, edited = resolve(query), resolve(query, edited=True)
    assert initial.url == edited.url


def test_monitor_hybrid_query_carries_features_without_inventing_comparison_support() -> None:
    result = resolve(
        "Samsung veya Dell monitör IPS USB-C en az 120 Hz 5000 ile 10000 TL arası beyaz olmasın"
    )
    params = parse_qs(urlparse(result.url).query)
    assert params["wc"] == ["103668"] and params["wb"] == ["794,104964"]
    assert params["prc"] == ["5000-10000"]
    q = params["q"][0].lower()
    assert "ips" in q and "usb-c" in q
    assert not any(term in q for term in ["samsung", "dell", "veya", "5000", "120", "beyaz"])
    assert result.search_text == params["q"][0]
    assert {item.operator for item in result.unsupported} == {"gte", "not_in"}


@pytest.mark.parametrize("token", ["USB-C", "TYPE-C", "HDMI", "DisplayPort", "DISPLAY PORT"])
def test_negative_interfaces_are_recognized_and_never_become_positive_keywords(token: str) -> None:
    result = resolve(f"Samsung monitör IPS {token} olmasın en fazla 10000 TL")
    assert result.guidance is not None and result.guidance.state == "partial"
    assert any(c.field == "attribute" and c.operator == "not_in" for c in result.unsupported)
    assert token.lower() not in (result.search_text or "").lower()
    assert "ips" in (result.search_text or "").lower()


def test_unverified_or_is_not_converted_to_an_and_keyword_search() -> None:
    result = resolve("Philips veya Xiaomi airfryer en az 6 litre en fazla 7000 TL")
    q = parse_qs(urlparse(result.url).query)["q"][0].lower()
    assert "airfryer" in q
    assert not any(term in q for term in ["philips", "xiaomi", "veya", "6 litre"])
    assert any(item.field == "brand" and item.operator == "in" for item in result.unsupported)


def test_search_preview_cannot_disagree_with_the_actual_url() -> None:
    data = resolve("Lenovo laptop FreeDOS").model_dump()
    data["search_text"] = "different query"
    with pytest.raises(ValidationError, match="search_text"):
        LinkResolution.model_validate(data)


def test_interface_negation_is_preserved_when_a_positive_feature_is_removed() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        parsed = client.post(
            "/api/v1/search/parse",
            json={"text": "Samsung monitör IPS USB-C olmasın en fazla 10000 TL"},
        ).json()
        assert parsed["resolution"]["search_text"].lower() == "ips"
        intent = parsed["intent"]
        intent["criteria"] = [c for c in intent["criteria"] if c["value"] != "ips"]
        active = {c["id"] for c in intent["criteria"]}
        intent["logic_groups"] = [
            {**g, "criterion_ids": [cid for cid in g["criterion_ids"] if cid in active]}
            for g in intent["logic_groups"]
            if any(cid in active for cid in g["criterion_ids"])
        ]
        response = client.post("/api/v1/search/resolve", json={"intent": intent})
        assert response.status_code == 200
        result = response.json()["resolution"]
        assert result["search_text"] is None and "q=" not in result["url"]
        assert any(c["operator"] == "not_in" for c in result["unsupported"])


def test_technical_bounds_alone_request_a_product_instead_of_a_misleading_keyword_link() -> None:
    result = resolve("en az 120 Hz")
    assert result.guidance is not None and result.guidance.state == "clarify"
    assert result.guidance.code == "unknown_product"


def test_an_unsupported_brand_disjunction_alone_does_not_open_a_generic_search() -> None:
    result = resolve("Samsung veya Dell")
    assert result.guidance is not None and result.guidance.state == "clarify"
    assert result.guidance.code == "unknown_product"
    assert not result.applied_filters and not result.query_only


def test_exact_memory_keywords_retain_ram_and_storage_roles() -> None:
    result = resolve("Lenovo laptop FreeDOS 16 GB RAM 512 GB SSD en fazla 30000 TL")
    assert "16 gb ram" in (result.search_text or "")
    assert "512 gb ssd" in (result.search_text or "")
    assert (
        result.url
        == resolve("Lenovo laptop FreeDOS 16 GB RAM 512 GB SSD en fazla 30000 TL", edited=True).url
    )


def test_all_72_complex_requests_keep_their_link_and_receipt_after_unchanged_edit() -> None:
    fixture = Path(__file__).resolve().parents[1] / "golden" / "compound.v1.jsonl"
    adapter, builder, snapshot = (
        RuleBasedQueryUnderstandingAdapter(),
        TrendyolURLBuilder(),
        load_mapping_snapshot(),
    )
    for line in fixture.read_text(encoding="utf-8").splitlines():
        case = json.loads(line)
        intent = adapter.parse(case["query"]).intent
        initial = builder.build_resolution(intent, snapshot)
        edited = builder.build_resolution(intent, snapshot, rebuild_query_from_criteria=True)
        assert initial.url == edited.url, case["id"]
        assert initial.search_text == edited.search_text, case["id"]
        values = parse_qs(urlparse(initial.url).query).get("q", [])
        assert values == ([initial.search_text] if initial.search_text else []), case["id"]
