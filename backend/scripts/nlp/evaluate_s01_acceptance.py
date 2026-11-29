"""Evaluate S01 held-out critical acceptance slice against master-plan thresholds.

Thresholds from HEH_MASTER_PLAN_V2_NLP.txt (S01):
- Zero overlap with the 625-record development corpus and 227 golden queries.
- 100% explicit min_inclusive/max_inclusive coverage on price spans.
- Zero false-positive required (`must`) price filters or NOT->positive filter leaks.
- Price exactness (quantity + direction + inclusiveness + modality) >= 98%.
- Negation scope exactness >= 97%.
- OR-group exactness >= 95%.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from heh_api.domain.search_intent import InputSourceKind, PriceValue
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from scripts.eval_m0_golden import extract_intent_predictions
from scripts.nlp.evaluate import (
    _canonicalize_pred_prices,
    _extract_pred_prices,
    _extract_pred_units,
    _gold_negative_key,
    _gold_or_groups,
    _normalize_price_span,
)
from scripts.nlp.split_by_group import (
    DEFAULT_CORPUS_PATHS,
    DEFAULT_GOLDEN_PATH,
    compute_query_skeleton,
)
from scripts.nlp.validate_annotations import AnnotationRecordV1, validate_annotation_file

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_S01_ACCEPTANCE_PATH = _REPO_ROOT / "data" / "annotations" / "s01-acceptance.jsonl"

PRICE_EXACT_THRESHOLD = 0.98
NEGATION_EXACT_THRESHOLD = 0.97
OR_EXACT_THRESHOLD = 0.95


@dataclass(frozen=True)
class S01AcceptanceReport:
    """Measured S01 acceptance metrics, safety leak counts, and leakage checks."""

    total_records: int
    overlap_text_count: int
    overlap_skeleton_count: int
    overlap_family_count: int
    missing_inclusiveness_count: int
    false_positive_must_price_count: int
    false_positive_not_leak_count: int
    price_exact_hits: int
    price_exact_total: int
    price_exact_rate: float
    negation_exact_hits: int
    negation_total: int
    negation_exact_rate: float
    or_exact_hits: int
    or_total: int
    or_exact_rate: float
    conflict_hits: int
    conflict_total: int
    ood_hits: int
    ood_total: int
    mismatches: tuple[str, ...]
    passed: bool


def _count_dev_overlaps(records: tuple[AnnotationRecordV1, ...]) -> tuple[int, int, int]:
    dev_fams: set[str] = set()
    dev_texts: set[str] = set()
    dev_skels: set[str] = set()
    for path in (*DEFAULT_CORPUS_PATHS, DEFAULT_GOLDEN_PATH):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            if "template_family" in obj:
                dev_fams.add(str(obj["template_family"]))
            q = str(obj.get("query") or obj.get("raw_text") or "")
            dev_texts.add(q.strip().lower())
            dev_skels.add(compute_query_skeleton(q))

    text_hits = sum(1 for r in records if r.query.strip().lower() in dev_texts)
    skel_hits = sum(1 for r in records if compute_query_skeleton(r.query) in dev_skels)
    fam_hits = sum(1 for r in records if r.template_family in dev_fams)
    return text_hits, skel_hits, fam_hits


def evaluate_s01_acceptance(
    dataset_path: Path = DEFAULT_S01_ACCEPTANCE_PATH,
) -> S01AcceptanceReport:
    """Validate independence, inclusiveness completeness, safety leaks, and critical accuracies."""
    validation = validate_annotation_file(dataset_path, fail_fast=False)
    if not validation.valid:
        raise ValueError(f"Invalid S01 acceptance file: {validation.errors}")

    records = tuple(
        AnnotationRecordV1.model_validate_json(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    )
    overlap_text, overlap_skel, overlap_fam = _count_dev_overlaps(records)
    missing_inc = sum(
        1
        for rec in records
        for sp in rec.spans
        if sp.field == "price" and (sp.min_inclusive is None or sp.max_inclusive is None)
    )

    adapter = RuleBasedQueryUnderstandingAdapter()
    builder = TrendyolURLBuilder()
    snapshot = load_mapping_snapshot()

    fp_must_price = 0
    fp_not_leak = 0
    price_hits = 0
    price_total = 0
    neg_hits = 0
    neg_total = 0
    or_hits = 0
    or_total = 0
    conflict_hits = 0
    ood_hits = 0
    mismatches: list[str] = []

    for rec in records:
        source: InputSourceKind = "voice" if rec.input_source == "voice" else "text"
        res = adapter.parse(rec.query, input_source=source)
        resolution = builder.build_resolution(res.intent, snapshot)
        pred = extract_intent_predictions(res, None)

        gold_price_spans = tuple(sp for sp in rec.spans if sp.field == "price")
        gold_prices = {_normalize_price_span(sp) for sp in gold_price_spans}
        has_gold_must_price = any(sp.modality == "must" for sp in gold_price_spans)

        pred_prices = _extract_pred_prices(res, rec.spans)
        pred_prices = _canonicalize_pred_prices(pred_prices, gold_prices, rec.spans)
        pred_has_must_price = any(
            c.field == "price" and isinstance(c.value, PriceValue) and c.required
            for c in res.intent.criteria
        )
        url_query = parse_qs(urlparse(resolution.url).query)
        applied_price_filter = any(f.field == "price" for f in resolution.applied_filters)
        if not has_gold_must_price and (
            pred_has_must_price or applied_price_filter or "prc" in url_query
        ):
            fp_must_price += 1
            mismatches.append(f"{rec.id}: FP must/applied price on '{rec.query}'")

        if rec.has_conflict:
            effective_gold_price: set[Any] = set()
        else:
            effective_gold_price = gold_prices

        price_total += 1
        if pred_prices == effective_gold_price:
            price_hits += 1
        else:
            mismatches.append(f"{rec.id}: price pred={pred_prices} gold={effective_gold_price}")

        # Negation safety & scope check
        _, pred_neg_units = _extract_pred_units(res)
        pred_neg = {
            *(f"brand:{v}" for v in pred["neg_brands"]),
            *(f"color:{v}" for v in pred["neg_colors"]),
            *(f"size:{v}" for v in pred["neg_sizes"]),
            *(f"gender:{v}" for v in pred["neg_genders"]),
            *(f"attribute:{v}" for v in pred["neg_attrs"]),
            *pred_neg_units,
        }
        gold_neg = {_gold_negative_key(sp) for sp in rec.spans if sp.polarity == "negative"}

        pred_pos_units, _ = _extract_pred_units(res)
        pred_pos_keys = {
            *(
                f"{field}:{value}"
                for field, key in (
                    ("brand", "pos_brands"),
                    ("color", "pos_colors"),
                    ("size", "pos_sizes"),
                    ("gender", "pos_genders"),
                    ("attribute", "pos_attrs"),
                )
                for value in pred[key]
            ),
            *(f"unit:{u}" for u in pred_pos_units),
        }
        not_crit_ids = {
            cid
            for grp in res.intent.logic_groups
            if grp.operator == "not"
            for cid in grp.criterion_ids
        }
        applied_ids = {f.criterion_id for f in resolution.applied_filters}
        if (gold_neg & pred_pos_keys) or (not_crit_ids & applied_ids):
            fp_not_leak += 1
            mismatches.append(f"{rec.id}: NOT leak into positive/applied filter on '{rec.query}'")

        if gold_neg or pred_neg:
            neg_total += 1
            if rec.has_conflict:
                # For direct conflict ('Anker ama Anker olmasın'), both positive/neg withheld
                conflict_excluded = any("hem istendi hem dışlandı" in w for w in res.warnings)
                if conflict_excluded or pred_neg == gold_neg:
                    neg_hits += 1
                else:
                    mismatches.append(f"{rec.id}: neg pred={pred_neg} gold={gold_neg}")
            elif pred_neg == gold_neg:
                neg_hits += 1
            else:
                mismatches.append(f"{rec.id}: neg pred={pred_neg} gold={gold_neg}")

        # OR group check across brand, color, size, gender
        gold_or_map: dict[str, set[frozenset[str]]] = {
            "brand": _gold_or_groups(rec.spans, "brand"),
            "color": _gold_or_groups(rec.spans, "color"),
            "size": _gold_or_groups(rec.spans, "size"),
            "gender": _gold_or_groups(rec.spans, "gender"),
        }
        pred_or_map: dict[str, set[frozenset[str]]] = {
            "brand": set(pred["brand_or_groups"]),
            "color": set(pred["color_or_groups"]),
            "size": set(pred["size_or_groups"]),
            "gender": {
                frozenset(c.value)
                for c in res.intent.criteria
                if c.field == "gender" and c.operator == "in" and isinstance(c.value, tuple)
            },
        }
        has_gold_or = any(gold_or_map.values()) or any(pred_or_map.values())
        if has_gold_or:
            or_total += 1
            if gold_or_map == pred_or_map:
                or_hits += 1
            else:
                mismatches.append(f"{rec.id}: OR pred={pred_or_map} gold={gold_or_map}")

        if res.has_conflict == rec.has_conflict:
            conflict_hits += 1
        else:
            mismatches.append(f"{rec.id}: conflict pred={res.has_conflict} gold={rec.has_conflict}")
        if res.is_ood == rec.is_ood:
            ood_hits += 1
        else:
            mismatches.append(f"{rec.id}: ood pred={res.is_ood} gold={rec.is_ood}")

        # Check unsupported price/cross-field OR never slips into applied/must filters
        if rec.intent_type == "ambiguous" and res.confidence_state != "abstain":
            mismatches.append(
                f"{rec.id}: expected abstain on '{rec.query}', got {res.confidence_state}"
            )

    total = len(records)
    price_rate = price_hits / price_total if price_total else 0.0
    neg_rate = neg_hits / neg_total if neg_total else 0.0
    or_rate = or_hits / or_total if or_total else 0.0

    passed = (
        overlap_text == 0
        and overlap_skel == 0
        and overlap_fam == 0
        and missing_inc == 0
        and fp_must_price == 0
        and fp_not_leak == 0
        and price_rate >= PRICE_EXACT_THRESHOLD
        and neg_rate >= NEGATION_EXACT_THRESHOLD
        and or_rate >= OR_EXACT_THRESHOLD
        and conflict_hits == total
        and ood_hits == total
    )
    return S01AcceptanceReport(
        total_records=total,
        overlap_text_count=overlap_text,
        overlap_skeleton_count=overlap_skel,
        overlap_family_count=overlap_fam,
        missing_inclusiveness_count=missing_inc,
        false_positive_must_price_count=fp_must_price,
        false_positive_not_leak_count=fp_not_leak,
        price_exact_hits=price_hits,
        price_exact_total=price_total,
        price_exact_rate=price_rate,
        negation_exact_hits=neg_hits,
        negation_total=neg_total,
        negation_exact_rate=neg_rate,
        or_exact_hits=or_hits,
        or_total=or_total,
        or_exact_rate=or_rate,
        conflict_hits=conflict_hits,
        conflict_total=total,
        ood_hits=ood_hits,
        ood_total=total,
        mismatches=tuple(mismatches),
        passed=passed,
    )


def main() -> int:
    report = evaluate_s01_acceptance()
    summary = {
        "total_records": report.total_records,
        "overlap_text_count": report.overlap_text_count,
        "overlap_skeleton_count": report.overlap_skeleton_count,
        "overlap_family_count": report.overlap_family_count,
        "missing_inclusiveness_count": report.missing_inclusiveness_count,
        "false_positive_must_price_count": report.false_positive_must_price_count,
        "false_positive_not_leak_count": report.false_positive_not_leak_count,
        "price_exact": (
            f"{report.price_exact_hits}/{report.price_exact_total} ({report.price_exact_rate:.4f})"
        ),
        "negation_exact": (
            f"{report.negation_exact_hits}/{report.negation_total}"
            f" ({report.negation_exact_rate:.4f})"
        ),
        "or_exact": f"{report.or_exact_hits}/{report.or_total} ({report.or_exact_rate:.4f})",
        "conflict_acc": f"{report.conflict_hits}/{report.conflict_total}",
        "ood_acc": f"{report.ood_hits}/{report.ood_total}",
        "passed": report.passed,
        "mismatches": list(report.mismatches),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
