"""Regression tests for S01 critical Turkish NLP rules (inclusiveness, modality, NOT/OR, ASR)."""

from decimal import Decimal

import pytest

from heh_api.domain.search_intent import PriceValue, QuantityValue
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter


@pytest.mark.parametrize(
    ("query", "exp_min", "exp_max", "exp_min_inc", "exp_max_inc", "exp_req"),
    [
        ("3000 altı erkek mont", Decimal("0"), Decimal("3000"), True, False, True),
        ("2500 geçmesin siyah mont", Decimal("0"), Decimal("2500"), True, True, True),
        ("4000 aşmasın bluetooth kulaklık", Decimal("0"), Decimal("4000"), True, True, True),
        (
            "40 binin üstüne çıkmasın laptop",
            Decimal("0"),
            Decimal("40000"),
            True,
            True,
            True,
        ),
        ("2000 üstü oyuncu koltuğu", Decimal("2000"), None, False, True, True),
        ("en az 1000 TL koşu tişörtü", Decimal("1000"), None, True, True, True),
        ("en fazla 3000 TL erkek mont", Decimal("0"), Decimal("3000"), True, True, True),
        (
            "en az 2000 TL en çok 4000 TL erkek mont",
            Decimal("2000"),
            Decimal("4000"),
            True,
            True,
            True,
        ),
        (
            "en az 2500 TL en fazla 4500 TL siyah mont",
            Decimal("2500"),
            Decimal("4500"),
            True,
            True,
            True,
        ),
        (
            "minimum 15 bin maksimum 25 bin arası laptop",
            Decimal("15000"),
            Decimal("25000"),
            True,
            True,
            True,
        ),
        (
            "20 binden yukarı 35 bin TL altında laptop",
            Decimal("20000"),
            Decimal("35000"),
            False,
            False,
            True,
        ),
        (
            "1500 TL ile 3000 TL arası bluetooth kulaklık",
            Decimal("1500"),
            Decimal("3000"),
            True,
            True,
            True,
        ),
        (
            "16 GB RAM 3 bin civarı Asus laptop",
            Decimal("2400"),
            Decimal("3600"),
            True,
            True,
            False,
        ),
        (
            "bin beş yüz gibi beyaz termos",
            Decimal("1200"),
            Decimal("1800"),
            True,
            True,
            False,
        ),
        (
            "beş bin altı bin arası oyuncu koltuğu",
            Decimal("5000"),
            Decimal("6000"),
            True,
            True,
            False,
        ),
        (
            "on iki on üç bin gibi tablet",
            Decimal("12000"),
            Decimal("13000"),
            True,
            True,
            False,
        ),
        (
            "yedi sekiz bin arası akıllı saat",
            Decimal("7000"),
            Decimal("8000"),
            True,
            True,
            False,
        ),
        ("bütçem 4000 TL erkek mont", Decimal("0"), Decimal("4000"), True, True, False),
        ("25.000 tl bütçe HP laptop", Decimal("0"), Decimal("25000"), True, True, False),
    ],
)
def test_price_bounds_inclusiveness_and_modality_rules(
    query: str,
    exp_min: Decimal | None,
    exp_max: Decimal | None,
    exp_min_inc: bool,
    exp_max_inc: bool,
    exp_req: bool,
) -> None:
    """Verify exact bounds, boundary inclusiveness, and must/should modality decisions."""
    res = RuleBasedQueryUnderstandingAdapter().parse(query)
    assert res.has_conflict is False
    price_crit = next(c for c in res.intent.criteria if c.field == "price")
    assert price_crit.required is exp_req
    assert price_crit.modality == ("must" if exp_req else "should")
    assert isinstance(price_crit.value, PriceValue)
    assert price_crit.value.min_amount == exp_min
    assert price_crit.value.max_amount == exp_max
    assert price_crit.value.min_inclusive is exp_min_inc
    assert price_crit.value.max_inclusive is exp_max_inc


def test_contradictory_min_max_price_triggers_conflict_without_price_filter() -> None:
    """Reject 'en az 25000 TL en fazla 15000 TL' rather than silently taking 25000 as ceiling."""
    res = RuleBasedQueryUnderstandingAdapter().parse("en az 25000 TL en fazla 15000 TL Asus laptop")
    assert res.has_conflict is True
    assert res.confidence_state == "abstain"
    assert not any(c.field == "price" for c in res.intent.criteria)

    or_price = RuleBasedQueryUnderstandingAdapter().parse(
        "3500 altı veya 5000 arası siyah Puma spor ayakkabı"
    )
    assert or_price.has_ambiguity is True
    assert or_price.confidence_state == "abstain"
    assert not any(c.field == "price" for c in or_price.intent.criteria)


def test_compound_spoken_numbers_and_units_do_not_bleed_into_price() -> None:
    """Keep spoken units, compound phone storages, and footwear decimals separate cleanly."""
    adapter = RuleBasedQueryUnderstandingAdapter()

    phone = adapter.parse("iPhone 15 128 GB siyah")
    assert not any(c.field == "price" for c in phone.intent.criteria)
    assert any(
        c.id.startswith("unit-") and c.display_label == "128 gb" for c in phone.intent.criteria
    )

    tablet = adapter.parse("altmış dört cigabayt değil en az yüz yirmi sekiz cigabayt tablet")
    assert any(
        c.id.startswith("unit-not-") and c.operator == "not_in" and c.value == ("64 gb",)
        for c in tablet.intent.criteria
    )
    assert any(
        c.id.startswith("unit-")
        and c.operator == "gte"
        and isinstance(c.value, QuantityValue)
        and c.value.amount == Decimal(128)
        and c.value.unit == "gb"
        for c in tablet.intent.criteria
    )

    phone_batt = adapter.parse("beş bin miliamper samsung telefon")
    assert any(
        c.id.startswith("unit-") and c.display_label == "5000 mah"
        for c in phone_batt.intent.criteria
    )

    shoe = adapter.parse("42.5 değil kırk iki numara siyah nike ayakkabı")
    assert not any(c.field == "price" for c in shoe.intent.criteria)
    assert any(
        c.field == "size" and c.operator == "eq" and c.value == "42" for c in shoe.intent.criteria
    )


def test_negation_or_scope_asr_and_accessory_guards() -> None:
    """Verify slot-noun negation, clean OR confidence, ASR airfryer/XL, and accessory blockers."""
    adapter = RuleBasedQueryUnderstandingAdapter()

    kb = adapter.parse("RGB ışık istemiyorum siyah mekanik klavye 2200 altı")
    assert any(
        c.field == "attribute" and c.operator == "not_in" and c.value == ("rgb",)
        for c in kb.intent.criteria
    )

    yada_res = adapter.parse("blutut kulaklik sony yada jbl gurultu engelleme 3000 alti")
    assert yada_res.confidence_state == "high"
    assert any(
        c.field == "brand" and c.operator == "in" and set(c.value) == {"sony", "jbl"}
        for c in yada_res.intent.criteria
    )

    coat = adapter.parse("iks el beden eyrfrayır beş litre filips siyah")
    assert any(c.field == "size" and c.value == "xl" for c in coat.intent.criteria)
    assert any(c.field == "category" and c.value == "airfryer" for c in coat.intent.criteria)

    acc = adapter.parse("ayfon on beş pro kırılmaz cam ve siyah kılıf üç yüz altı")
    assert acc.intent.category_key is None
    assert not any(c.field == "category" and c.value == "cep_telefonu" for c in acc.intent.criteria)

    lap = adapter.parse("erkek siyah 16 gb asus laptop")
    assert not any(c.field == "gender" for c in lap.intent.criteria)

    broken_neg_np = adapter.parse("taba S beden deri erkek mont istemiyorum siyah olsun")
    assert broken_neg_np.intent.intent_type == "ambiguous"
    assert not any(
        c.field == "color" and c.operator == "eq" and c.value == "kahverengi"
        for c in broken_neg_np.intent.criteria
    )


@pytest.mark.private_data
def test_s01_held_out_acceptance_slice_passes_all_thresholds() -> None:
    """Enforce S01 acceptance slice: 0 overlap, 0 FP must-price/NOT leaks, and target accuracies."""
    from scripts.nlp.evaluate_s01_acceptance import evaluate_s01_acceptance

    report = evaluate_s01_acceptance()
    assert report.overlap_text_count == 0
    assert report.overlap_skeleton_count == 0
    assert report.overlap_family_count == 0
    assert report.missing_inclusiveness_count == 0
    assert report.false_positive_must_price_count == 0
    assert report.false_positive_not_leak_count == 0
    assert report.price_exact_rate >= 0.98
    assert report.negation_exact_rate >= 0.97
    assert report.or_exact_rate >= 0.95
    assert report.passed is True
