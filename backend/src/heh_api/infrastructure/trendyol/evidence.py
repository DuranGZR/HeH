"""D56 runtime proof registry: pinned packaged UI observations, never URL-only assertions."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from importlib import resources
from typing import Any
from urllib.parse import parse_qs, urlparse

from heh_api.domain.mapping import (
    FacetMappingEntry,
    MappingSnapshot,
    ShowcaseCategoryMapping,
    VerifiedFacetRoute,
)
from heh_api.domain.search_intent import normalize_turkish_text
from heh_api.domain.verification import validate_provider_url

EVIDENCE_RESOURCE = "provider_evidence.v3.json"
EVIDENCE_SOURCE = "evidence/W12/browser-observations.json"


class ProviderEvidenceRegistry:
    def __init__(self, raw: bytes) -> None:
        self.sha256 = hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()
        document = json.loads(raw)
        if (
            not isinstance(document, dict)
            or document.get("schema_version") != "1.0"
            or document.get("mobile_acceptance") != "VERIFY_REQUIRED"
        ):
            raise ValueError("Unsupported web evidence schema or mobile acceptance claim")
        self.records: dict[str, dict[str, Any]] = {}
        for record in document["records"]:
            if record["id"] in self.records:
                raise ValueError("Duplicate provider observation id")
            self.records[record["id"]] = record

    def _record(
        self,
        entry: FacetMappingEntry | ShowcaseCategoryMapping | VerifiedFacetRoute,
        category_key: str | None,
    ) -> dict[str, Any]:
        source, _, record_id = entry.evidence_ref.partition("#")
        if entry.evidence_sha256 != self.sha256:
            raise ValueError("Provider evidence reference/hash mismatch")
        record = self.records.get(record_id)
        if (
            record is None
            or source != record.get("source", EVIDENCE_SOURCE)
            or (category_key is not None and record["category"] != category_key)
        ):
            raise ValueError("Provider evidence record/category mismatch")
        observed_at = datetime.fromisoformat(record["observed_at"])
        if (
            observed_at.tzinfo is None
            or entry.verified_at != observed_at
            or observed_at > datetime.now(UTC) + timedelta(minutes=5)
            or entry.expires_at is None
            or entry.expires_at.tzinfo is None
            or not observed_at < entry.expires_at <= observed_at + timedelta(days=7)
            or entry.verified_platforms != ("web",)
        ):
            raise ValueError("Provider proof date/expiry/platform mismatch")
        status = (
            entry.category_status if isinstance(entry, ShowcaseCategoryMapping) else entry.status
        )
        if status != "WEB_VERIFIED_PENDING_MOBILE":
            raise ValueError("Web-only observation cannot grant mobile verification")
        return record

    @staticmethod
    def _selected(record: dict[str, Any], kind: str, value: str) -> bool:
        return any(
            control.get("value") == value and f"-{kind}-" in control.get("id", "")
            for control in record["ui"]["selected"]
        )

    def validate_category(self, category: ShowcaseCategoryMapping) -> None:
        record = self._record(category, category.category_key)
        if not self._selected(record, "WebCategory", category.wc_id) or (
            category.wg_id is not None and not self._selected(record, "WebGender", category.wg_id)
        ):
            raise ValueError("Category/gender mapping lacks selected UI control proof")

    def validate_facet(self, entry: FacetMappingEntry, category_key: str | None) -> None:
        record = self._record(entry, category_key)
        if entry.url_param in {"wb", "vr"}:
            kind = "WebBrand" if entry.url_param == "wb" else "size"
            value = entry.url_value if kind == "WebBrand" else entry.url_value.removeprefix("size|")
            valid = self._selected(record, kind, value)
            valid = valid and any(
                control.get("value") == value
                and normalize_turkish_text(control.get("label", ""))
                == normalize_turkish_text(entry.display_label)
                for control in record["ui"]["selected"]
            )
        elif entry.url_param == "wcl":
            params = parse_qs(urlparse(record["url"]).query)
            valid = entry.url_value in params.get("wcl", []) and any(
                normalize_turkish_text(control.get("label", ""))
                == normalize_turkish_text(entry.display_label)
                for control in record["ui"]["selected"]
            )
        elif entry.url_param == "prc":
            params = parse_qs(urlparse(record["url"]).query)
            prices = {control["label"]: control["value"] for control in record["ui"]["prices"]}
            valid = (
                entry.url_value == "range"
                and f"{prices.get('Minimum fiyat', '')}-{prices.get('Maksimum fiyat') or '*'}"
                in params.get("prc", [])
            )
        else:
            valid = False
        if not valid:
            raise ValueError("Facet mapping lacks matching selected UI control proof")
        if entry.url_param in {"wb", "wcl", "vr"} and normalize_turkish_text(
            entry.canonical_key.replace("_", " ")
        ) != normalize_turkish_text(entry.display_label):
            raise ValueError("Canonical facet key does not match the selected UI label")

    def validate_route(self, route: VerifiedFacetRoute, snapshot: MappingSnapshot) -> None:
        record = self._record(route, route.category_key)
        if route.url != record["url"] or route.url != record["resolved_url"]:
            raise ValueError("SEO route does not match the observed URL")
        category = snapshot.find_category_by_key(route.category_key)
        if category is None:
            raise ValueError("Missing route category")
        expected = {f"c{category.wc_id}"}
        if category.wg_id:
            expected.add(f"g{category.wg_id}")
        for keys, pool, prefix in (
            (route.brand_keys, category.brands, "b"),
            (route.color_keys, category.colors, "r"),
        ):
            for key in keys:
                entry = next((e for e in pool if e.canonical_key == key), None)
                if entry is None:
                    raise ValueError("Route facet is not in the category pool")
                expected.add(f"{prefix}{entry.url_value}")
        if set(urlparse(route.url).path.rsplit("-x-", 1)[-1].split("-")) != expected:
            raise ValueError("Route codes differ from proven category/facet IDs")

    def validate_snapshot(self, snapshot: MappingSnapshot) -> None:
        self.validate_observations(snapshot)
        for route in snapshot.verified_facet_routes:
            if route.status in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"}:
                self.validate_route(route, snapshot)
        for category in snapshot.categories:
            if category.category_status in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"}:
                self.validate_category(category)
            for entry in (*category.brands, *category.colors, *category.sizes):
                if entry.status in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"}:
                    self.validate_facet(entry, category.category_key)
        for entry in (
            *snapshot.global_colors,
            *((snapshot.price_range,) if snapshot.price_range else ()),
        ):
            if entry.status in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"}:
                self.validate_facet(entry, None)

    def validate_observations(self, snapshot: MappingSnapshot) -> None:
        colors = [*snapshot.global_colors, *(c for cat in snapshot.categories for c in cat.colors)]
        price_forms: set[str] = set()
        for record in self.records.values():
            validate_provider_url(record["url"], enforce_allowlisted_params=True)
            validate_provider_url(record["resolved_url"], enforce_allowlisted_params=True)
            parsed = urlparse(record["url"])
            params = parse_qs(parsed.query)
            if "-x-" in parsed.path:
                for part in parsed.path.rsplit("-x-", 1)[-1].split("-"):
                    params[{"b": "wb", "r": "wcl", "g": "wg", "c": "wc"}[part[0]]] = [part[1:]]
            for param, kind in (
                ("wc", "WebCategory"),
                ("wg", "WebGender"),
                ("wb", "WebBrand"),
                ("vr", "size"),
            ):
                for raw_value in params.get(param, []):
                    for value in raw_value.split(","):
                        if not self._selected(record, kind, value.removeprefix("size|")):
                            raise ValueError("Observed URL parameter lacks a selected control")
            for value in params.get("wcl", []):
                if not any(
                    control.get("color_code") == value
                    or (
                        control.get("color_code") is None
                        and any(
                            c.url_value == value
                            and normalize_turkish_text(c.display_label)
                            == normalize_turkish_text(control.get("label", ""))
                            for c in colors
                        )
                    )
                    for control in record["ui"]["selected"]
                ):
                    raise ValueError("Observed color selection does not match")
            if "prc" in params:
                low, high = params["prc"][0].split("-")
                inputs = {item["label"]: item["value"] for item in record["ui"]["prices"]}
                if inputs.get("Minimum fiyat") != low or inputs.get("Maksimum fiyat") != (
                    "" if high == "*" else high
                ):
                    raise ValueError("Observed price inputs differ from URL bounds")
                price_forms.add("open_upper" if high == "*" else "closed")
        if (
            snapshot.price_range
            and snapshot.price_range.status in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"}
            and price_forms != {"closed", "open_upper"}
        ):
            raise ValueError("Price proof requires closed and open-upper UI observations")


def load_provider_evidence() -> ProviderEvidenceRegistry:
    raw = resources.files("heh_api.mappings").joinpath(EVIDENCE_RESOURCE).read_bytes()
    return ProviderEvidenceRegistry(raw)
