"""Synthetic speech transcripts retain model, price and NOT meaning through real APIs."""

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

from heh_api.core.config import Settings
from heh_api.infrastructure.nlp.rules.normalize import normalize_query_for_m0
from heh_api.main import create_app


@pytest.mark.parametrize(
    ("spoken", "canonical"),
    [
        (
            "ayfon on beş pro siyah telefon kırk beş bin lira altı",
            "iPhone 15 Pro siyah telefon 45000 TL altı",
        ),
        ("ayfon on üç değil ayfon on beş beyaz telefon", "iPhone 13 değil iPhone 15 beyaz telefon"),
        (
            "cey bi el veya soni blutut kulaklık üç bin ile beş bin lira arası beyaz olmasın",
            "JBL veya Sony bluetooth kulaklık 3000 ile 5000 TL arası beyaz olmasın",
        ),
        (
            "samsung veya dell monitör en az yüz yirmi hertz "
            "beş bin ile on bin lira arası beyaz olmasın",
            "Samsung veya Dell monitör en az 120 Hz 5000 ile 10000 TL arası beyaz olmasın",
        ),
        (
            "nayk olmasın kırk iki numara siyah spor ayakkabı üç bin lira altı",
            "Nike olmasın 42 numara siyah spor ayakkabı 3000 TL altı",
        ),
    ],
)
def test_synthetic_transcripts_preserve_criteria_and_link_through_parse_and_edit(
    spoken: str, canonical: str
) -> None:
    with TestClient(create_app(Settings(env="test"))) as client:
        results = []
        for text, source in [(spoken, "voice"), (canonical, "text")]:
            response = client.post(
                "/api/v1/search/parse", json={"text": text, "input_source": source}
            )
            assert response.status_code == 200
            data = response.json()
            meaning = sorted(
                (c["field"], c["operator"], str(c["value"]), c["modality"])
                for c in data["intent"]["criteria"]
            )
            results.append((meaning, data["resolution"]["url"]))
            edited = client.post("/api/v1/search/resolve", json={"intent": data["intent"]})
            assert edited.status_code == 200
            assert edited.json()["resolution"]["url"] == data["resolution"]["url"]
            assert data["intent"]["input_source"] == source
        assert results[0] == results[1]
        if "ayfon on beş" in spoken:
            q = parse_qs(urlparse(results[0][1]).query)["q"][0]
            assert "iphone 15" in q.lower()
            assert "on beş" not in q.lower()


@pytest.mark.parametrize(
    "tail",
    [
        "bin lira altı",
        "TL altı",
        "lira üstü",
        "adet telefon",
        "tane telefon",
        "GB hafıza",
        "inç ekran",
        "yüz lira",
        "bin beş yüz TL",
    ],
)
def test_spoken_budget_or_measurement_after_iphone_never_becomes_model(tail: str) -> None:
    result = normalize_query_for_m0(f"ayfon on beş {tail}")
    assert "iphone 15" not in result.canonical_for_matching
    assert "asr_model_iphone_spoken_number" not in result.applied_asr_rules


def test_contextual_model_normalization_keeps_raw_text_and_records_provenance() -> None:
    raw = "ayfon on beş pro max telefon"
    result = normalize_query_for_m0(raw)
    assert result.raw_display == raw
    assert result.canonical_for_matching == "iphone 15 pro max telefon"
    assert "asr_model_iphone_spoken_number" in result.applied_asr_rules
    assert any(s.text == "iphone 15 pro max" for s in result.protected_spans)
    assert (
        normalize_query_for_m0("on beş beyaz telefon").canonical_for_matching
        == "on beş beyaz telefon"
    )


@pytest.mark.parametrize("words", ["on beşin", "on beş nokta iki", "on beş buçuk", "on beş yirmi"])
def test_incomplete_or_fractional_model_numbers_are_not_partially_rewritten(words: str) -> None:
    result = normalize_query_for_m0(f"iphone {words} telefon")
    assert "asr_model_iphone_spoken_number" not in result.applied_asr_rules
