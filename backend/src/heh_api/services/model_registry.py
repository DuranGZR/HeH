"""D51: load only the D50-approved immutable FP32 export, never training checkpoints."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Protocol

from heh_api.infrastructure.nlp.hybrid.constraint_builder import CandidateBatch

SLOT_FIELDS = ("category", "brand", "color", "size", "gender", "material", "attribute", "model")
SLOT_LABELS = ("O", *(f"{prefix}-{field}" for field in SLOT_FIELDS for prefix in ("B", "I")))


@dataclass(frozen=True)
class ModelDefinition:
    version: str
    manifest_sha256: str
    checkpoint_sha256: str


D50_FP32 = ModelDefinition(
    version="distil-d49-fp32",
    manifest_sha256="095e1fcf54d36513d7f4298ffaabeffb7927e829f9b703d4ff8874dec76d7b33",
    checkpoint_sha256="92e366d8a71853e5587d1323da0509e994f549adb7fdb6933c60a0b1567b1b69",
)


@dataclass(frozen=True)
class VerifiedModel:
    definition: ModelDefinition
    model: bytes
    tokenizer: bytes
    category_count: int


class CandidateRuntime(Protocol):
    def predict(self, normalized_query: str) -> CandidateBatch: ...


class ModelUnavailableError(RuntimeError):
    """Safe status only: paths, query text and runtime exception messages stay private."""


def _read_verified(root: Path, relative: str, digest: str, max_bytes: int) -> bytes:
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > max_bytes:
        raise ValueError("Artifact path/size mismatch")
    with path.open("rb") as handle:
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Artifact hash mismatch")
    return data


def verify_bundle(bundle: Path, definition: ModelDefinition = D50_FP32) -> VerifiedModel:
    root = bundle.resolve(strict=True)
    manifest = json.loads(_read_verified(root, "manifest.json", definition.manifest_sha256, 65536))
    if (
        manifest["source_checkpoint_sha256"] != definition.checkpoint_sha256
        or manifest["slot_labels"] != list(SLOT_LABELS)
        or manifest["max_length"] != 128
        or manifest["input_names"] != ["input_ids", "attention_mask"]
        or manifest["output_names"] != ["slots", "category", "ood"]
        or not isinstance(manifest["categories"], list)
        or not manifest["categories"]
    ):
        raise ValueError("Artifact contract mismatch")
    entry = manifest["models"]["fp32"]
    model = _read_verified(root, entry["file"], entry["sha256"], 300_000_000)
    if len(model) != entry["bytes"]:
        raise ValueError("Artifact size mismatch")
    tokenizer = _read_verified(
        root, "tokenizer/tokenizer.json", manifest["tokenizer_sha256"], 10_000_000
    )
    return VerifiedModel(definition, model, tokenizer, len(manifest["categories"]))


def _default_factory(model: VerifiedModel) -> CandidateRuntime:
    from heh_api.infrastructure.nlp.adapters.onnx_runtime import OnnxCandidateRuntime

    return OnnxCandidateRuntime(model)


class ModelRegistry:
    """One verified CPU session per registry; failed loads need an explicit new registry."""

    def __init__(
        self,
        bundle: Path,
        *,
        definition: ModelDefinition = D50_FP32,
        runtime_factory: Callable[[VerifiedModel], CandidateRuntime] = _default_factory,
    ) -> None:
        self.definition = definition
        self._bundle = bundle
        self._factory = runtime_factory
        self._runtime: CandidateRuntime | None = None
        self._failed = False
        self._lock = Lock()

    def load(self) -> CandidateRuntime:
        with self._lock:
            if self._failed:
                raise ModelUnavailableError("model_unavailable")
            if self._runtime is None:
                try:
                    self._runtime = self._factory(verify_bundle(self._bundle, self.definition))
                except Exception:
                    # A broken native runtime must not disable the deterministic product path.
                    self._failed = True
                    raise ModelUnavailableError("model_unavailable") from None
            return self._runtime
