"""Startup loader for the immutable in-memory Trendyol mapping snapshot (Zero-DB)."""

import hashlib
import re
from importlib import resources

from fastapi import HTTPException, Request

from heh_api.domain.mapping import MappingSnapshot
from heh_api.infrastructure.trendyol.evidence import load_provider_evidence

_DEFAULT_SNAPSHOT_FILE = "trendyol_showcase.v1.json"


def load_mapping_snapshot(filename: str = _DEFAULT_SNAPSHOT_FILE) -> MappingSnapshot:
    """Load and validate the immutable provider mapping snapshot from package JSON."""
    if not re.fullmatch(r"[a-zA-Z0-9_.-]+\.json", filename) or ".." in filename:
        raise ValueError("Mapping resource must be a package JSON basename")
    resource = resources.files("heh_api.mappings").joinpath(filename)
    raw_bytes = resource.read_bytes()
    expected = (
        resources.files("heh_api.mappings").joinpath(f"{filename}.sha256").read_text().strip()
    )
    if hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest() != expected:
        raise ValueError("Mapping snapshot checksum mismatch")
    snapshot = MappingSnapshot.model_validate_json(raw_bytes)
    load_provider_evidence().validate_snapshot(snapshot)
    return snapshot


def get_mapping_snapshot(request: Request) -> MappingSnapshot:
    """Return the preloaded immutable mapping snapshot stored on app state."""
    snapshot = getattr(request.app.state, "mapping_snapshot", None)
    if not isinstance(snapshot, MappingSnapshot):
        raise HTTPException(
            status_code=503,
            detail="Mapping snapshot is not initialized on application state",
        )
    return snapshot
