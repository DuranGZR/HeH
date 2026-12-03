"""Guidance describes actual provider coverage and survives the public parse/edit contract."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from heh_api.core.config import Settings
from heh_api.domain.search_intent import SearchGuidance
from heh_api.main import create_app


def test_guidance_question_matches_the_required_user_action() -> None:
    for state, question in [("clarify", None), ("clarify", " "), ("ready", ""), ("partial", "?")]:
        with pytest.raises(ValidationError):
            SearchGuidance.model_validate(
                {
                    "state": state,
                    "code": "ambiguous_conditions",
                    "summary": "Kontrol et.",
                    "question": question,
                }
            )
    assert (
        SearchGuidance(
            state="clarify", code="category_choice", summary="Kontrol et.", question="Hangi ürün?"
        ).question
        == "Hangi ürün?"
    )


def test_ambiguous_categories_ask_one_question_without_claiming_filters() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        data = client.post("/api/v1/search/parse", json={"text": "mont veya laptop"}).json()
    guide = data["resolution"]["guidance"]
    assert guide["state"] == "clarify" and guide["code"] == "category_choice"
    assert "Mont" in guide["question"] and "Laptop" in guide["question"]
    assert not data["resolution"]["applied_filters"]
    assert set(guide["criterion_ids"]) <= {c["id"] for c in data["intent"]["criteria"]}


def test_provider_exclusion_is_partial_not_an_unresolved_language_question() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        data = client.post(
            "/api/v1/search/parse", json={"text": "en fazla 3000 TL erkek mont Nike olmasın"}
        ).json()
        guide = data["resolution"]["guidance"]
        assert guide["state"] == "partial" and guide["question"] is None
        intent = data["intent"]
        intent["criteria"] = [c for c in intent["criteria"] if c["operator"] != "not_in"]
        resolved = client.post("/api/v1/search/resolve", json={"intent": intent})
    assert resolved.status_code == 200
    assert resolved.json()["resolution"]["guidance"]["state"] == "ready"
    assert not resolved.json()["resolution"]["unsupported"]


def test_soft_price_is_retained_without_falsely_claiming_keyword_search() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        data = client.post(
            "/api/v1/search/parse", json={"text": "en fazla üç bin lira civarı mont"}
        ).json()
    resolution = data["resolution"]
    assert any(c["field"] == "price" for c in resolution["unsupported"])
    assert not any(c["field"] == "price" for c in resolution["query_only"])
    assert resolution["guidance"]["state"] == "partial"
    assert "civar" not in resolution["url"]


def test_unknown_product_price_alone_requests_a_product_type() -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        response = client.post("/api/v1/search/parse", json={"text": "en fazla 3000 TL"})
    assert response.status_code == 200
    data = response.json()
    assert data["resolution"]["guidance"]["code"] == "unknown_product"


def test_semantic_golden_revision_preserves_every_other_record() -> None:
    folder = Path(__file__).resolve().parents[1] / "golden"
    old = [json.loads(x) for x in (folder / "seed.jsonl").read_text(encoding="utf-8").splitlines()]
    new = [
        json.loads(x)
        for x in (folder / "seed.semantic-v1.2.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(old) == len(new) == 227
    changes = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
    assert len(changes) == 1
    before, after = changes[0]
    assert before["id"] == after["id"] == "g221"
    assert before["query"] == after["query"] == "Galaxy S24 olmasın beyaz cep telefonu"
    assert before["expected"]["negative_brands"] == ["samsung"]
    assert after["expected"]["negative_brands"] == []
    assert after["expected"]["negative_models"] == ["galaxy s24"]
