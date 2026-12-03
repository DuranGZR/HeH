"""Development-only complete-meaning and denotation report; no independent acceptance claim."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from heh_api.domain.search_intent import PARSER_VERSION
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from scripts.nlp.meaning import MeaningError, canonical_key, from_document, from_intent, matches

DEFAULT_CASES = Path(__file__).resolve().parents[2] / "tests/golden/meaning.v1.1.jsonl"


def fixture_sha256(path: Path) -> str:
    """Match Git's LF text representation without normalizing any label content."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class MeaningCase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str = Field(pattern=r"^meaning-[a-z0-9-]{1,64}$")
    query: str = Field(min_length=1, max_length=500)
    critical: bool
    expected_intent_type: Literal["product_search", "ambiguous", "unsupported"] = "product_search"
    expected: dict[str, object]
    products: list[dict[str, object]] = Field(default_factory=list, max_length=32)
    provenance: str = Field(pattern=r"^developer_authored$")
    review_status: str = Field(pattern=r"^not_independent$")


def load_cases(path: Path) -> list[MeaningCase]:
    if path.stat().st_size > 5_000_000:
        raise ValueError("Meaning fixture exceeds the size limit")
    cases: list[MeaningCase] = []
    ids: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if len(line) > 32_000 or len(cases) >= 1000:
            raise ValueError("Meaning fixture exceeds record limits")
        case = MeaningCase.model_validate_json(line)
        if case.id in ids:
            raise ValueError("Duplicate meaning case ID")
        from_document(case.expected)
        ids.add(case.id)
        cases.append(case)
    if not cases:
        raise ValueError("Meaning fixture cannot be empty")
    return cases


def evaluate(cases: list[MeaningCase]) -> dict[str, object]:
    if not cases:
        raise ValueError("Meaning evaluation requires at least one case")
    parser = RuleBasedQueryUnderstandingAdapter()
    builder = TrendyolURLBuilder()
    snapshot = load_mapping_snapshot()
    rows: list[dict[str, object]] = []
    exact_count = 0
    denotation_count = 0
    denotation_matches = 0
    guard_failures = 0
    for case in cases:
        expected = from_document(case.expected)
        expected_key = canonical_key(expected)
        expected_products = [matches(expected, p) for p in case.products]
        intent = parser.parse(case.query).intent
        resolution = builder.build_resolution(intent, snapshot)
        if resolution.guidance is None:
            raise ValueError("Meaning evaluation requires real execution guidance")
        exact = False
        same_products: bool | None = None
        reason: str | None = None
        try:
            predicted = from_intent(intent)
            exact = (
                intent.intent_type == case.expected_intent_type
                and canonical_key(predicted) == expected_key
            )
            if case.products:
                same_products = [matches(predicted, p) for p in case.products] == expected_products
                denotation_count += 1
                denotation_matches += int(same_products)
        except MeaningError as exc:
            reason = str(exc)
        guard_pass = not case.critical or exact or resolution.guidance.state == "clarify"
        guard_failures += int(not guard_pass)
        exact_count += int(exact)
        rows.append(
            {
                "id": case.id,
                "exact_meaning": exact,
                "same_fixture_products": same_products,
                "unscorable_reason": reason,
                "guidance": resolution.guidance.state,
                "critical_guard_pass": guard_pass,
            }
        )
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "parser_version": PARSER_VERSION,
        "scope": "developer-authored development fixture; not independent acceptance",
        "independent_acceptance": False,
        "semantic_comparison": "canonical structure, not complete Boolean equivalence",
        "total_cases": len(cases),
        "exact_meaning_count": exact_count,
        "denotation_scorable_count": denotation_count,
        "denotation_match_count": denotation_matches,
        "critical_guard_failures": guard_failures,
        "semantic_gate": "PASS" if exact_count == len(cases) else "PARTIAL",
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--require-exact", action="store_true")
    args = parser.parse_args(argv)
    if args.output is not None and args.output.exists():
        parser.error("Output exists; preserve the previous report")
    report = evaluate(load_cases(args.cases))
    report["fixture_sha256"] = fixture_sha256(args.cases)
    report["fixture_sha256_scheme"] = "utf8_lf"
    rendered = json.dumps(report, ensure_ascii=True, indent=2) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as destination:
            destination.write(rendered)
    print(rendered)
    if report["critical_guard_failures"]:
        return 2
    return int(args.require_exact and report["semantic_gate"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
