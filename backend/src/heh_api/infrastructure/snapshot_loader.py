"""Startup loader for the immutable in-memory Trendyol mapping snapshot (Zero-DB)."""

import hashlib
from importlib import resources

from fastapi import HTTPException, Request

from heh_api.domain.mapping import MappingSnapshot

_DEFAULT_SNAPSHOT_FILE = "trendyol_showcase.v1.json"


def load_mapping_snapshot(filename: str = _DEFAULT_SNAPSHOT_FILE) -> MappingSnapshot:
    """Load and validate the immutable provider mapping snapshot from package JSON."""
    resource = resources.files("heh_api.mappings").joinpath(filename)
    raw_bytes = resource.read_bytes()
    expected = (
        resources.files("heh_api.mappings").joinpath(f"{filename}.sha256").read_text().strip()
    )
    if hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest() != expected:
        raise ValueError("Mapping snapshot checksum mismatch")
    return MappingSnapshot.model_validate_json(raw_bytes)


def get_mapping_snapshot(request: Request) -> MappingSnapshot:
    """Return the preloaded immutable mapping snapshot stored on app state."""
    snapshot = getattr(request.app.state, "mapping_snapshot", None)
    if not isinstance(snapshot, MappingSnapshot):
        raise HTTPException(
            status_code=503,
            detail="Mapping snapshot is not initialized on application state",
        )
    return snapshot
