"""Oracle checks use hand-written meaning and synthetic records, not parser-generated gold."""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from scripts.nlp.evaluate_meaning import (
    DEFAULT_CASES,
    MeaningCase,
    evaluate,
    fixture_sha256,
    load_cases,
    main,
)
from scripts.nlp.meaning import (
    Atom,
    Expression,
    MeaningError,
    canonical_key,
    from_document,
    from_intent,
    intent_key,
    matches,
)

from heh_api.core.config import Settings
from heh_api.domain.search_intent import (
    ConstraintGroup,
    PriceValue,
    QuantityValue,
    SearchCriterionNode,
    SearchIntentV2,
)
from heh_api.main import create_app


def categorical(field: str, value: str, *, identifier: str = "gold") -> Atom:
    return Atom(
        SearchCriterionNode.model_validate(
            {
                "id": identifier,
                "field": field,
                "operator": "eq",
                "value": value,
                "display_label": value,
            }
        )
    )


def test_normalization_preserves_meaning_without_implementation_ids_or_order() -> None:
    a = categorical("brand", "samsung", identifier="a")
    b = categorical("color", "siyah", identifier="b")
    first = Expression("all_of", (a, b))
    second = Expression("all_of", (b, Expression("all_of", (a, a))))
    assert canonical_key(first) == canonical_key(second)
    renamed = categorical("brand", "samsung", identifier="different")
    assert canonical_key(a) == canonical_key(renamed)


def test_paired_alternatives_do_not_become_a_cartesian_product() -> None:
    samsung = categorical("brand", "samsung")
    dell = categorical("brand", "dell")
    black = categorical("color", "siyah")
    white = categorical("color", "beyaz")
    paired = Expression(
        "any_of",
        (
            Expression("all_of", (samsung, black)),
            Expression("all_of", (dell, white)),
        ),
    )
    flattened = Expression(
        "all_of",
        (
            Expression("any_of", (samsung, dell)),
            Expression("any_of", (black, white)),
        ),
    )
    products = [
        {"brand": brand, "color": color}
        for brand in ("samsung", "dell")
        for color in ("siyah", "beyaz")
    ]
    assert canonical_key(paired) != canonical_key(flattened)
    assert [matches(paired, row) for row in products] == [True, False, False, True]
    assert all(matches(flattened, row) for row in products)


@pytest.mark.parametrize("inclusive,expected", [(False, [True, False]), (True, [True, True])])
def test_money_boundaries_are_decimal_and_include_exclude_exactly(
    inclusive: bool,
    expected: list[bool],
) -> None:
    node = Atom(
        SearchCriterionNode(
            id="price",
            field="price",
            operator="lte",
            display_label="budget",
            value=PriceValue(max_amount=Decimal("10000"), max_inclusive=inclusive),
        )
    )
    assert [matches(node, {"price": value}) for value in ("9999.99", "10000")] == expected


def test_inclusive_flags_and_ram_roles_are_part_of_the_semantic_key() -> None:
    def amount(feature: str, inclusive: bool) -> Atom:
        return Atom(
            SearchCriterionNode(
                id="q",
                field="attribute",
                operator="gte",
                display_label="measurement",
                value=QuantityValue(
                    amount=Decimal(16), unit="gb", feature=feature, inclusive=inclusive
                ),
            )
        )

    ram = amount("ram", False)
    assert canonical_key(ram) != canonical_key(amount("ram", True))
    assert canonical_key(ram) != canonical_key(amount("storage", False))
    assert not matches(ram, {"ram": {"amount": "16", "unit": "gb"}})
    assert matches(ram, {"ram": {"amount": "32", "unit": "gb"}})
    excluded = Expression(
        "not",
        (
            Atom(
                SearchCriterionNode(
                    id="q",
                    field="attribute",
                    operator="eq",
                    display_label="32GB RAM",
                    value=QuantityValue(amount=Decimal(32), unit="gb", feature="ram"),
                )
            ),
        ),
    )
    assert not matches(excluded, {"ram": {"amount": "32", "unit": "gb"}})
    assert matches(excluded, {"ram": {"amount": "16", "unit": "gb"}})
    with pytest.raises(MeaningError, match="Mixed units"):
        matches(ram, {"ram": {"amount": "1", "unit": "tb"}})


def test_missing_values_cannot_pass_not_or_hide_in_a_boolean_branch() -> None:
    negative = Expression("not", (categorical("color", "beyaz"),))
    with pytest.raises(MeaningError, match="missing color"):
        matches(negative, {})
    either = Expression("any_of", (categorical("brand", "samsung"), negative))
    with pytest.raises(MeaningError, match="missing color"):
        matches(either, {"brand": "samsung"})


def test_current_not_groups_do_not_double_negate_the_criterion() -> None:
    criterion = SearchCriterionNode(
        id="exclude",
        field="brand",
        operator="not_in",
        value=("nike",),
        display_label="not Nike",
    )
    intent = SearchIntentV2(
        raw_query="Nike olmasın",
        normalized_query="nike olmasın",
        criteria=(criterion,),
        logic_groups=(ConstraintGroup(operator="not", criterion_ids=("exclude",)),),
    )
    node = from_intent(intent)
    assert not matches(node, {"brand": "nike"})
    assert matches(node, {"brand": "adidas"})
    assert canonical_key(node) == canonical_key(Expression("not", (categorical("brand", "nike"),)))


def test_intent_decision_is_not_discarded_when_fields_are_equal() -> None:
    intent = SearchIntentV2(
        raw_query="Samsung",
        normalized_query="samsung",
        criteria=(categorical("brand", "samsung").criterion,),
    )
    assert intent_key(intent) != intent_key(intent.model_copy(update={"intent_type": "ambiguous"}))


def test_soft_preference_does_not_filter_but_is_not_erased_from_comparison() -> None:
    preferred = Atom(
        SearchCriterionNode(
            id="budget",
            field="price",
            operator="lte",
            display_label="preferred budget",
            value=PriceValue(max_amount=Decimal(5000)),
            required=False,
            modality="should",
        )
    )
    assert matches(preferred, {"price": "9000"})
    assert canonical_key(preferred) != canonical_key(
        Atom(preferred.criterion.model_copy(update={"required": True, "modality": "must"}))
    )
    with pytest.raises(MeaningError, match="Soft preferences"):
        matches(Expression("not", (preferred,)), {"price": "9000"})


def test_documents_and_recursion_are_validated_before_evaluation() -> None:
    base: object = {
        "criterion": {"field": "brand", "operator": "eq", "value": "dell", "display_label": "Dell"}
    }
    assert matches(from_document(base), {"brand": "dell"})
    for _ in range(9):
        base = {"not": base}
    with pytest.raises(MeaningError, match="limits"):
        from_document(base)
    with pytest.raises(MeaningError, match="exactly one"):
        from_document({"not": {}, "all_of": []})
    with pytest.raises(MeaningError, match="NOT requires"):
        canonical_key(Expression("not", ()))
    with pytest.raises(MeaningError, match="limits"):
        canonical_key(Expression("all_of", (categorical("brand", "dell"),) * 256))


def test_overlapping_flat_or_groups_are_not_guessed() -> None:
    criteria = tuple(
        categorical("brand", value, identifier=value).criterion for value in ("a", "b", "c")
    )
    intent = SearchIntentV2(
        raw_query="brands",
        normalized_query="brands",
        criteria=criteria,
        logic_groups=(
            ConstraintGroup(operator="any_of", criterion_ids=("a", "b")),
            ConstraintGroup(operator="any_of", criterion_ids=("b", "c")),
        ),
    )
    with pytest.raises(MeaningError, match="Overlapping"):
        from_intent(intent)


def test_label_revision_is_explicit_and_preserves_the_original_fixture() -> None:
    previous = DEFAULT_CASES.with_name("meaning.v1.jsonl")
    old = load_cases(previous)
    current = load_cases(DEFAULT_CASES)
    assert len(old) == len(current) == 12
    assert [a.id for a, b in zip(old, current, strict=True) if a != b] == ["meaning-budget"]
    ledger = json.loads(
        DEFAULT_CASES.with_name("meaning.v1.1.review.json").read_text(encoding="utf-8")
    )
    assert ledger["checksum_scheme"] == "utf8_lf"
    assert ledger["previous_sha256"] == fixture_sha256(previous)
    assert ledger["new_sha256"] == fixture_sha256(DEFAULT_CASES)
    assert all(case.review_status == "not_independent" for case in current)


def test_fixture_hash_is_portable_but_remains_sensitive_to_label_changes(tmp_path: Path) -> None:
    lf = tmp_path / "lf.jsonl"
    crlf = tmp_path / "crlf.jsonl"
    lf.write_bytes(b"siyah\nbeyaz\n")
    crlf.write_bytes(b"siyah\r\nbeyaz\r\n")
    assert (
        fixture_sha256(lf) == fixture_sha256(crlf) == hashlib.sha256(b"siyah\nbeyaz\n").hexdigest()
    )
    crlf.write_bytes(b"siyah\r\nkirmizi\r\n")
    assert fixture_sha256(lf) != fixture_sha256(crlf)


def report_case(*, critical: bool) -> MeaningCase:
    # A deliberately mismatched reference checks that the report exposes failures.
    return MeaningCase(
        id="meaning-report",
        query="Beyaz mont",
        critical=critical,
        expected={
            "criterion": {
                "field": "color",
                "operator": "eq",
                "value": "siyah",
                "display_label": "Siyah",
            }
        },
        provenance="developer_authored",
        review_status="not_independent",
    )


@pytest.mark.parametrize("critical,expected_exit", [(True, 2), (False, 1)])
def test_cli_reports_semantic_gaps_and_refuses_to_overwrite_evidence(
    tmp_path: Path,
    critical: bool,
    expected_exit: int,
) -> None:
    source = tmp_path / "cases.jsonl"
    source.write_text(report_case(critical=critical).model_dump_json() + "\n", encoding="utf-8")
    output = tmp_path / "report.json"
    args = ["--cases", str(source), "--output", str(output), "--require-exact"]
    assert main(args) == expected_exit
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["semantic_gate"] == "PARTIAL"
    assert data["independent_acceptance"] is False
    assert data["exact_meaning_count"] == 0
    original = output.read_bytes()
    with pytest.raises(SystemExit):
        main(args)
    assert output.read_bytes() == original


def test_bad_reference_fixtures_cannot_silently_shrink_the_denominator() -> None:
    case = report_case(critical=False).model_copy(update={"products": [{"price": "100"}]})
    with pytest.raises(MeaningError, match="missing color"):
        evaluate([case])
    with pytest.raises(ValueError, match="at least one"):
        evaluate([])

    preferred = {
        "not": {
            "criterion": {
                "field": "color",
                "operator": "eq",
                "value": "siyah",
                "display_label": "Siyah",
                "required": False,
            }
        }
    }
    invalid = report_case(critical=False).model_copy(update={"expected": preferred})
    with pytest.raises(MeaningError, match="Soft preferences"):
        evaluate([invalid])


def test_scalar_unit_metadata_cannot_disappear_from_meaning() -> None:
    plain = categorical("size", "42")
    eu = Atom(plain.criterion.model_copy(update={"unit": "EU"}))
    us = Atom(plain.criterion.model_copy(update={"unit": "US"}))
    assert canonical_key(eu) != canonical_key(us)
    with pytest.raises(MeaningError, match="typed denotation policy"):
        matches(eu, {"size": "42"})


def test_challenge_fixture_keeps_critical_queries_safe_without_claiming_acceptance() -> None:
    report = evaluate(load_cases(DEFAULT_CASES))
    assert report["critical_guard_failures"] == 0
    assert report["independent_acceptance"] is False


@pytest.mark.parametrize(
    "query",
    [
        "Samsung olursa beyaz, Dell olursa siyah monitör",
        "Laptop için bütçem on bin, pardon on iki bin",
        "Siyah yerine beyaz mont",
        "Dell ise siyah monitör",
    ],
)
def test_unresolved_relations_must_not_become_a_partial_keyword_search(query: str) -> None:
    with TestClient(create_app(Settings(_env_file=None, env="test"))) as client:
        response = client.post("/api/v1/search/parse", json={"text": query})
        assert response.status_code == 200
        data = response.json()
        assert data["intent"]["raw_query"] == query
        assert data["intent"]["intent_type"] == "ambiguous"
        assert data["resolution"]["guidance"]["state"] == "clarify"
        assert not data["resolution"]["applied_filters"]
        resolved = client.post("/api/v1/search/resolve", json={"intent": data["intent"]})
    assert resolved.status_code == 200
    assert resolved.json()["resolution"]["guidance"]["state"] == "clarify"
