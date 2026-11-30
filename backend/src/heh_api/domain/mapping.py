"""Immutable domain representation of the versioned Trendyol showcase mapping snapshot."""

import re
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, model_validator

from heh_api.domain.verification import (
    ALLOWED_TRENDYOL_QUERY_PARAMS,
    MAX_SHOWCASE_CATEGORIES,
    MIN_SHOWCASE_CATEGORIES,
    TestPlatformKind,
    VerificationStatus,
    is_evidence_expired,
    validate_provider_url,
)


def _validate_mapping_evidence(
    *,
    status: VerificationStatus,
    evidence_ref: str,
    verified_platforms: tuple[TestPlatformKind, ...],
    verified_at: datetime | None,
    evidence_sha256: str | None,
    subject: str,
) -> None:
    if status == "FILTER_VERIFIED" and (
        "web" not in verified_platforms
        or "mobile" not in verified_platforms
        or verified_at is None
        or not evidence_ref.strip()
    ):
        raise ValueError(
            f"FILTER_VERIFIED {subject} requires both web and mobile proof with timestamp"
        )
    if status == "WEB_VERIFIED_PENDING_MOBILE" and (
        "web" not in verified_platforms or not evidence_ref.strip()
    ):
        raise ValueError(
            f"WEB_VERIFIED_PENDING_MOBILE {subject} requires web proof and evidence_ref"
        )
    if status in {"FILTER_VERIFIED", "WEB_VERIFIED_PENDING_MOBILE"} and (
        evidence_sha256 is None or verified_at is None
    ):
        raise ValueError(f"Verified {subject} requires evidence SHA256 and timestamp")


class FacetMappingEntry(BaseModel):
    """Single immutable provider parameter entry backed by repo evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    canonical_key: str = Field(min_length=1, max_length=64)
    display_label: str = Field(min_length=1, max_length=80)
    aliases: tuple[str, ...] = Field(min_length=1)
    url_param: str = Field(min_length=1, max_length=32)
    url_value: str = Field(min_length=1, max_length=128)
    status: VerificationStatus
    evidence_ref: str = Field(min_length=1, max_length=160)
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    enabled: bool = True
    verified_platforms: tuple[TestPlatformKind, ...] = ("web",)
    verified_at: datetime | None = None
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_entry(self) -> "FacetMappingEntry":
        if self.url_param not in ALLOWED_TRENDYOL_QUERY_PARAMS:
            raise ValueError(
                f"Facet param '{self.url_param}' is not in ALLOWED_TRENDYOL_QUERY_PARAMS"
            )
        if self.url_param in {"wb", "wcl"} and not re.fullmatch(r"[1-9][0-9]{0,9}", self.url_value):
            raise ValueError("Brand/color IDs must be bounded positive integers")
        if self.url_param == "vr" and not re.fullmatch(
            r"size\|[a-zA-Z0-9_.-]{1,64}", self.url_value
        ):
            raise ValueError("Size mapping must use the proven size|value format")
        _validate_mapping_evidence(
            status=self.status,
            evidence_ref=self.evidence_ref,
            verified_platforms=self.verified_platforms,
            verified_at=self.verified_at,
            evidence_sha256=self.evidence_sha256,
            subject=f"facet '{self.canonical_key}'",
        )
        return self


class ShowcaseCategoryMapping(BaseModel):
    """Verified showcase category configuration inside the in-memory boot snapshot."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    category_key: str = Field(min_length=1, max_length=64)
    ontology_id: str = Field(min_length=1, max_length=96)
    display_name: str = Field(min_length=1, max_length=80)
    aliases: tuple[str, ...] = Field(min_length=1)
    wc_id: str = Field(pattern=r"^[1-9][0-9]{0,9}$")
    wg_id: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,9}$")
    gender_label: str | None = Field(default=None, max_length=40)
    negative_supported: Literal[False] = False
    category_status: VerificationStatus
    evidence_ref: str = Field(min_length=1, max_length=160)
    evidence_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    enabled: bool = True
    verified_platforms: tuple[TestPlatformKind, ...] = ("web",)
    verified_at: datetime | None = None
    expires_at: datetime | None = None
    brands: tuple[FacetMappingEntry, ...] = ()
    colors: tuple[FacetMappingEntry, ...] = ()
    sizes: tuple[FacetMappingEntry, ...] = ()

    @model_validator(mode="after")
    def _validate_category(self) -> "ShowcaseCategoryMapping":
        _validate_mapping_evidence(
            status=self.category_status,
            evidence_ref=self.evidence_ref,
            verified_platforms=self.verified_platforms,
            verified_at=self.verified_at,
            evidence_sha256=self.evidence_sha256,
            subject=f"category '{self.category_key}'",
        )
        for field, entries in (
            ("brand", self.brands),
            ("color", self.colors),
            ("size", self.sizes),
        ):
            keys = [entry.canonical_key for entry in entries]
            if len(set(keys)) != len(keys):
                raise ValueError(f"Duplicate {field} mapping key")
            expected_param = {"brand": "wb", "color": "wcl", "size": "vr"}[field]
            if any(entry.url_param != expected_param for entry in entries):
                raise ValueError(f"Wrong provider parameter for {field} pool")
        return self


class VerifiedFacetRoute(BaseModel):
    """An exact observed combination; individual facet proofs do not prove SEO routing."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    category_key: str
    brand_keys: tuple[str, ...] = Field(default=(), max_length=1)
    color_keys: tuple[str, ...] = Field(default=(), max_length=1)
    url: str
    status: VerificationStatus
    evidence_ref: str
    evidence_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    enabled: bool = True
    verified_platforms: tuple[TestPlatformKind, ...] = ("web",)
    verified_at: datetime
    expires_at: datetime

    @model_validator(mode="after")
    def validate_route(self) -> "VerifiedFacetRoute":
        if not (self.brand_keys or self.color_keys) or urlparse(self.url).query:
            raise ValueError("SEO route needs a facet and must not hide extra query filters")
        validate_provider_url(self.url, "verified_facet_path", enforce_allowlisted_params=True)
        _validate_mapping_evidence(
            status=self.status,
            evidence_ref=self.evidence_ref,
            verified_platforms=self.verified_platforms,
            verified_at=self.verified_at,
            evidence_sha256=self.evidence_sha256,
            subject="facet route",
        )
        return self


class MappingSnapshot(BaseModel):
    """Immutable in-memory snapshot loaded once at API startup (Zero-DB hot path)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: Literal["trendyol"] = "trendyol"
    version: str = Field(min_length=1, max_length=64)
    long_tail_policy: Literal["prc_plus_q"] = "prc_plus_q"
    categories: tuple[ShowcaseCategoryMapping, ...] = Field(
        min_length=MIN_SHOWCASE_CATEGORIES,
        max_length=MAX_SHOWCASE_CATEGORIES,
    )
    global_colors: tuple[FacetMappingEntry, ...] = ()
    price_range: FacetMappingEntry | None = None
    verified_facet_routes: tuple[VerifiedFacetRoute, ...] = ()

    @model_validator(mode="after")
    def _validate_unique_categories(self) -> "MappingSnapshot":
        if self.price_range is not None and self.price_range.url_param != "prc":
            raise ValueError("price_range proof must refer to prc")
        seen_keys: set[str] = set()
        for category in self.categories:
            if category.category_key in seen_keys:
                raise ValueError(f"Duplicate showcase category key: {category.category_key}")
            seen_keys.add(category.category_key)
        route_keys = [
            (r.category_key, r.brand_keys, r.color_keys) for r in self.verified_facet_routes
        ]
        if len(set(route_keys)) != len(route_keys):
            raise ValueError("Duplicate verified route combination")
        if any(route.category_key not in seen_keys for route in self.verified_facet_routes):
            raise ValueError("Verified route must belong to a showcase category")
        if any(entry.url_param != "wcl" for entry in self.global_colors):
            raise ValueError("Global color mappings must use wcl")
        return self

    def find_category_by_key(self, category_key: str | None) -> ShowcaseCategoryMapping | None:
        """Return matching showcase category by canonical key, or None."""
        if category_key is None:
            return None
        for category in self.categories:
            if category.category_key == category_key:
                return category
        return None


def mapping_is_current(
    entry: FacetMappingEntry | ShowcaseCategoryMapping | VerifiedFacetRoute,
    *,
    now: datetime | None = None,
) -> bool:
    reference = now or datetime.now(UTC)
    reference = reference if reference.tzinfo is not None else reference.replace(tzinfo=UTC)
    verified = entry.verified_at
    if verified is not None and verified.tzinfo is None:
        verified = verified.replace(tzinfo=UTC)
    return (
        entry.enabled
        and verified is not None
        and verified <= reference
        and not is_evidence_expired(entry.expires_at, now=reference)
    )
