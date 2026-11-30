"""D52 public contract: honest execution identity, span origin and edit-only resolution."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from heh_api.api.v1.search import get_query_understanding_adapter
from heh_api.core.config import Settings
from heh_api.domain.search_intent import PARSER_VERSION
from heh_api.infrastructure.nlp.adapters.onnx import ONNXQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.hybrid.constraint_builder import CandidateBatch, SpanCandidate
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.main import create_app
from heh_api.schemas.search import SearchParseResponse
from heh_api.services.model_registry import D50_FP32, ModelRegistry

_QUERY = "İPEK xyz nike veya adidas siyah olmayan gömlek 2000 tl altında"


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(env="test")))


def test_default_rules_version_and_span_provenance(client: TestClient) -> None:
    response = client.post("/api/v1/search/parse", json={"text": _QUERY})
    assert response.status_code == 200
    data = response.json()
    assert data["parser_version"] == PARSER_VERSION
    assert data["onnx_model_version"] is None
    assert data["nlp_mode"] == "rules"
    assert data["intent"]["schema_version"] == "2.0.0"
    assert data["intent"]["span_coordinate_space"] == "normalized_query"
    spans = [c for c in data["intent"]["criteria"] if c["span_start"] is not None]
    assert spans
    for criterion in spans:
        assert criterion["provenance"] == "rule"
        assert (
            data["intent"]["normalized_query"][criterion["span_start"] : criterion["span_end"]]
            == criterion["source_span"]
        )
    # Older payloads remain readable; the new field has a backwards-compatible null default.
    del data["onnx_model_version"]
    assert SearchParseResponse.model_validate(data).onnx_model_version is None


def test_successful_candidate_model_reports_version_without_filter_authority(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    baseline = client.post("/api/v1/search/parse", json={"text": _QUERY}).json()
    registry = ModelRegistry(Path("not-read-by-fake-runtime"))

    class FakeRuntime:
        def predict(self, normalized_query: str) -> CandidateBatch:
            start = normalized_query.index("xyz")
            return CandidateBatch(
                query=normalized_query,
                coordinate_space="normalized_query",
                checkpoint_sha256=D50_FP32.checkpoint_sha256,
                spans=(
                    SpanCandidate(
                        field="attribute", start=start, end=start + 3, surface="xyz", raw_score=0.99
                    ),
                ),
            )

    monkeypatch.setattr(registry, "load", lambda: FakeRuntime())
    adapter = ONNXQueryUnderstandingAdapter(registry, mode="hybrid")
    client.app.dependency_overrides[get_query_understanding_adapter] = lambda: adapter  # type: ignore[attr-defined]
    response = client.post("/api/v1/search/parse", json={"text": _QUERY})
    assert response.status_code == 200
    data = response.json()
    assert data["onnx_model_version"] == D50_FP32.version
    assert data["parser_version"] == PARSER_VERSION
    assert data["intent"] == baseline["intent"]
    assert data["resolution"] == baseline["resolution"]
    assert data["warnings"] == baseline["warnings"]
    assert "graph" not in data and "raw_score" not in response.text
    assert all(c["provenance"] == "rule" for c in data["intent"]["criteria"])


@pytest.mark.parametrize("failure", ["missing", "inference"])
def test_api_fallback_does_not_claim_successful_model(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    baseline = client.post("/api/v1/search/parse", json={"text": _QUERY}).json()
    registry = ModelRegistry(tmp_path / "missing")
    if failure == "inference":

        class BrokenRuntime:
            def predict(self, normalized_query: str) -> CandidateBatch:
                raise RuntimeError("private artifact path and query")

        monkeypatch.setattr(registry, "load", lambda: BrokenRuntime())
    adapter = ONNXQueryUnderstandingAdapter(registry, mode="onnx")
    client.app.dependency_overrides[get_query_understanding_adapter] = lambda: adapter  # type: ignore[attr-defined]
    response = client.post("/api/v1/search/parse", json={"text": _QUERY})
    assert response.status_code == 200
    data = response.json()
    assert data["onnx_model_version"] is None
    assert data["intent"] == baseline["intent"]
    assert data["resolution"] == baseline["resolution"]
    assert "private artifact" not in response.text


def test_edited_provenance_survives_resolve_without_any_nlp(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    parsed = client.post("/api/v1/search/parse", json={"text": _QUERY}).json()
    intent = parsed["intent"]
    price = next(c for c in intent["criteria"] if c["field"] == "price")
    price.update(
        value={
            "min_amount": "1500",
            "max_amount": "2500",
            "currency": "TRY",
            "min_inclusive": True,
            "max_inclusive": True,
        },
        operator="between",
        display_label="1500–2500 TL",
        provenance="user_edit",
        source_span=None,
        span_start=None,
        span_end=None,
    )

    def forbidden() -> None:
        pytest.fail("edit-only resolve must not request an NLP adapter")

    client.app.dependency_overrides[get_query_understanding_adapter] = forbidden  # type: ignore[attr-defined]
    monkeypatch.setattr(RuleBasedQueryUnderstandingAdapter, "parse", forbidden)
    response = client.post("/api/v1/search/resolve", json={"intent": intent})
    assert response.status_code == 200
    resolved = response.json()
    assert resolved["intent"] == intent
    assert "parser_version" not in resolved and "onnx_model_version" not in resolved
    assert any(c["operator"] == "not_in" for c in resolved["intent"]["criteria"])
    assert any(g["operator"] == "any_of" for g in resolved["intent"]["logic_groups"])


@pytest.mark.parametrize(
    "body",
    [
        {"text": " "},
        {"text": "a" * 501},
        {"text": "mont", "onnx_model_version": "forged"},
        {"text": "mont", "nlp_mode": "hybrid"},
        {"text": "mont", "provenance": "ml_candidate"},
    ],
)
def test_parse_contract_rejects_invalid_input_or_forged_metadata(
    client: TestClient, body: dict[str, Any]
) -> None:
    response = client.post("/api/v1/search/parse", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("bad_provenance", ["onnx", "trusted", None])
def test_resolve_rejects_invalid_provenance(client: TestClient, bad_provenance: Any) -> None:
    intent = client.post("/api/v1/search/parse", json={"text": "siyah mont"}).json()["intent"]
    intent["criteria"][0]["provenance"] = bad_provenance
    response = client.post("/api/v1/search/resolve", json={"intent": intent})
    assert response.status_code == 422


def test_resolve_does_not_accept_model_execution_claims(client: TestClient) -> None:
    intent = client.post("/api/v1/search/parse", json={"text": "mont"}).json()["intent"]
    response = client.post(
        "/api/v1/search/resolve", json={"intent": intent, "onnx_model_version": D50_FP32.version}
    )
    assert response.status_code == 422
