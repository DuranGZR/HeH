"""W12 repeatable proof/coverage gate. A web/software PASS never grants mobile acceptance."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from heh_api.application.search_service import list_provider_capabilities
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.infrastructure.snapshot_loader import load_mapping_snapshot
from heh_api.infrastructure.trendyol.evidence import (
    EVIDENCE_RESOURCE,
    EVIDENCE_SOURCE,
    load_provider_evidence,
)
from heh_api.infrastructure.trendyol.url_builder import TrendyolURLBuilder
from scripts.nlp.split_by_group import DEFAULT_SPLITS_PATH, load_split_records

_ROOT = Path(__file__).resolve().parents[2]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def verify_provider_gate() -> dict[str, Any]:
    snapshot = load_mapping_snapshot()
    registry = load_provider_evidence()
    registry.validate_snapshot(snapshot)
    root_hash = _sha(_ROOT / EVIDENCE_SOURCE)
    if root_hash != registry.sha256:
        raise ValueError("Repository and packaged provider observations differ")
    scenario_counts = Counter(record["category"] for record in registry.records.values())
    if any(scenario_counts[cat.category_key] < 3 for cat in snapshot.categories):
        raise ValueError("Each showcase category needs at least three live web observations")
    now = datetime.now(UTC)
    capabilities = list_provider_capabilities(snapshot, now=now)
    active_categories = sum(
        c.status == "WEB_VERIFIED_PENDING_MOBILE" for c in capabilities.showcase_categories
    )
    adapter = RuleBasedQueryUnderstandingAdapter()
    builder = TrendyolURLBuilder()
    _, splits = load_split_records()
    totals: Counter[str] = Counter()
    fields: dict[str, Counter[str]] = defaultdict(Counter)
    for records in splits.values():
        for record in records:
            intent = adapter.parse(record.query, input_source=record.input_source).intent
            before = intent.model_dump(mode="json")
            result = builder.build_resolution(intent, snapshot, now=now)
            buckets = {
                "applied_web": result.applied_filters,
                "query_only": result.query_only,
                "unsupported": result.unsupported,
            }
            ids = [item.criterion_id for items in buckets.values() for item in items]
            if len(set(ids)) != len(ids) or set(ids) != {c.id for c in intent.criteria}:
                raise ValueError("Criteria must be classified exactly once")
            for bucket, items in buckets.items():
                totals[bucket] += len(items)
                for item in items:
                    fields[item.field][bucket] += 1
                    if bucket == "applied_web" and item.status != "WEB_VERIFIED_PENDING_MOBILE":
                        raise ValueError("Current web-only proof cannot claim mobile verification")
            if intent.model_dump(mode="json") != before:
                raise ValueError("Provider routing changed the intent")
            if not any(
                c.field == "category"
                and c.operator != "not_in"
                and isinstance(c.value, str)
                and snapshot.find_category_by_key(c.value) is not None
                for c in intent.criteria
            ):
                if (
                    result.route_strategy != "canonical_search_query"
                    or {"wc", "wg", "wb", "wcl", "vr"} & parse_qs(urlparse(result.url).query).keys()
                ):
                    raise ValueError("Long-tail/OOD routing invented a facet category")
                totals["long_tail_or_uncategorized_queries"] += 1
            totals["partial_queries"] += bool(result.query_only or result.unsupported)
            totals[result.route_strategy] += 1
            totals["queries"] += 1
    return {
        "as_of": now.isoformat(),
        "scope": "W12 software integrity and development coverage; "
        "live browser evidence is web-only",
        "software_gate": "PASS",
        "web_proof": "CURRENT"
        if active_categories == len(snapshot.categories)
        else "STALE_OR_DISABLED",
        "mapping_version": snapshot.version,
        "evidence_sha256": root_hash,
        "packaged_evidence": f"backend/src/heh_api/mappings/{EVIDENCE_RESOURCE}",
        "split_manifest_sha256": _sha(DEFAULT_SPLITS_PATH),
        "showcase_categories": len(snapshot.categories),
        "active_web_categories": active_categories,
        "observed_web_scenarios": len(registry.records),
        "exact_seo_route_proofs": len(snapshot.verified_facet_routes),
        "totals": dict(sorted(totals.items())),
        "by_field": {key: dict(sorted(value.items())) for key, value in sorted(fields.items())},
        "labels_changed": False,
        "physical_device_acceptance": "VERIFY_REQUIRED",
        "provider_app_gate": "VERIFY_REQUIRED",
        "release_gate": "BLOCKED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Output exists; preserve earlier evidence and choose a new path")
    report = verify_provider_gate()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
