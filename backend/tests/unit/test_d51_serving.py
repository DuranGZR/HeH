"""D51 contract, integrity, failover and a real tiny CPU graph without training packages."""

import base64
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from heh_api.application.query_understanding import QueryUnderstandingPort
from heh_api.infrastructure.nlp.adapters.onnx import ONNXQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.hybrid.constraint_builder import CandidateBatch, SpanCandidate
from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
from heh_api.services.model_registry import (
    SLOT_LABELS,
    ModelDefinition,
    ModelRegistry,
    VerifiedModel,
    verify_bundle,
)

# Tiny constant-output ONNX graph (opset 17): dynamic [1, sequence, 17] O logits.
_GRAPH = (
    "CAo6qAMKGQoJaW5wdXRfaWRzEgVzaGFwZSIFU2hhcGUKKRIFZGVwdGgiCENvbnN0YW50KhYKBXZhbHVlKgoI"
    "ARAHOgERQgFkoAEECi8KBXNoYXBlCgVkZXB0aBIKc2xvdF9zaGFwZSIGQ29uY2F0KgsKBGF4aXMYAKABAgok"
    "CgpzbG90X3NoYXBlEgVzbG90cyIPQ29uc3RhbnRPZlNoYXBlCjESCGNhdGVnb3J5IghDb25zdGFudCobCgV2YWx1"
    "ZSoPCAEIARABIgQAAAAAQgFjoAEECjASA29vZCIIQ29uc3RhbnQqHwoFdmFsdWUqEwgBCAIQASIIAAAAAAAAAABC"
    "AW+gAQQSDHNlcnZpbmctdGVzdFoeCglpbnB1dF9pZHMSEQoPCAcSCwoCCAEKBRIDc2VxWiMKDmF0dGVudGlvbl9t"
    "YXNrEhEKDwgHEgsKAggBCgUSA3NlcWIeCgVzbG90cxIVChMIARIPCgIIAQoFEgNzZXEKAggRYhoKCGNhdGVnb3J5"
    "Eg4KDAgBEggKAggBCgIIAWIVCgNvb2QSDgoMCAESCAoCCAEKAggCQgQKABAR"
)
_CHECKPOINT = "a" * 64


@pytest.fixture
def bundle(tmp_path: Path) -> tuple[Path, ModelDefinition]:
    graph = base64.b64decode(_GRAPH)
    tokenizer = json.dumps(
        {
            "version": "1.0",
            "truncation": None,
            "padding": None,
            "added_tokens": [],
            "normalizer": None,
            "pre_tokenizer": {"type": "Whitespace"},
            "post_processor": None,
            "decoder": None,
            "model": {"type": "WordLevel", "vocab": {"[UNK]": 0}, "unk_token": "[UNK]"},
        }
    ).encode()
    (tmp_path / "tokenizer").mkdir()
    (tmp_path / "tokenizer/tokenizer.json").write_bytes(tokenizer)
    (tmp_path / "fp32.onnx").write_bytes(graph)
    manifest = {
        "source_checkpoint_sha256": _CHECKPOINT,
        "slot_labels": list(SLOT_LABELS),
        "max_length": 128,
        "categories": ["__unknown__"],
        "input_names": ["input_ids", "attention_mask"],
        "output_names": ["slots", "category", "ood"],
        "models": {
            "fp32": {"file": "fp32.onnx", "sha256": _sha(graph), "bytes": len(graph)},
        },
        "tokenizer_sha256": _sha(tokenizer),
    }
    data = json.dumps(manifest).encode()
    (tmp_path / "manifest.json").write_bytes(data)
    return tmp_path, ModelDefinition("test-fp32", _sha(data), _CHECKPOINT)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FakeRuntime:
    def predict(self, normalized_query: str) -> CandidateBatch:
        return CandidateBatch(
            query=normalized_query,
            coordinate_space="normalized_query",
            checkpoint_sha256=_CHECKPOINT,
            spans=(SpanCandidate(field="material", start=0, end=4, surface="ipek", raw_score=0.99),)
            if normalized_query.startswith("ipek")
            else (),
        )


@pytest.mark.parametrize("mode", ["rules", "onnx", "hybrid", "shadow"])
def test_modes_preserve_m0_and_keep_candidates_unbound(
    bundle: tuple[Path, ModelDefinition], mode: Any
) -> None:
    root, definition = bundle
    calls: list[VerifiedModel] = []

    def factory(model: VerifiedModel) -> FakeRuntime:
        calls.append(model)
        return FakeRuntime()

    adapter = ONNXQueryUnderstandingAdapter(
        ModelRegistry(root, definition=definition, runtime_factory=factory), mode=mode
    )
    port: QueryUnderstandingPort = adapter
    for query in ("ipek gömlek", "nike veya adidas siyah olmayan 1500 tl altında ayakkabı"):
        result = adapter.analyze(query, input_source="voice")
        assert result.rules == RuleBasedQueryUnderstandingAdapter().parse(
            query, input_source="voice"
        )
        assert result.fallback_reason is None
        assert (result.graph is None) == (mode == "rules")
        assert result.onnx_model_version == (None if mode == "rules" else definition.version)
        assert port.parse(query) == RuleBasedQueryUnderstandingAdapter().parse(query)
    assert len(calls) == (0 if mode == "rules" else 1)


@pytest.mark.parametrize("filename", ["fp32.onnx", "tokenizer/tokenizer.json", "manifest.json"])
@pytest.mark.parametrize("operation", ["missing", "corrupt"])
def test_integrity_failure_falls_back_before_runtime_load(
    bundle: tuple[Path, ModelDefinition], filename: str, operation: str
) -> None:
    root, definition = bundle
    path = root / filename
    if operation == "missing":
        path.unlink()
    else:
        path.write_bytes(path.read_bytes() + b"corrupt")
    calls: list[VerifiedModel] = []

    def factory(model: VerifiedModel) -> FakeRuntime:
        calls.append(model)
        return FakeRuntime()

    registry = ModelRegistry(root, definition=definition, runtime_factory=factory)
    adapter = ONNXQueryUnderstandingAdapter(registry, mode="onnx")
    for _ in range(2):
        result = adapter.analyze("siyah olmayan mont 2000 tl altında")
        assert result.fallback_reason == "model_unavailable"
        assert result.onnx_model_version is None
        assert result.graph is None
        assert result.rules == RuleBasedQueryUnderstandingAdapter().parse(
            "siyah olmayan mont 2000 tl altında"
        )
    assert not calls


@pytest.mark.parametrize("failure", ["native_load", "predict", "wrong_checkpoint", "wrong_query"])
def test_runtime_failure_does_not_expose_query_or_exception(
    bundle: tuple[Path, ModelDefinition], failure: str, caplog: pytest.LogCaptureFixture
) -> None:
    root, definition = bundle

    class BrokenRuntime:
        def predict(self, normalized_query: str) -> CandidateBatch:
            if failure == "predict":
                raise RuntimeError("private query/credential")
            return (
                FakeRuntime()
                .predict(normalized_query)
                .model_copy(
                    update={"checkpoint_sha256": "b" * 64}
                    if failure == "wrong_checkpoint"
                    else {"query": "başka sorgu"}
                )
            )

    def factory(model: VerifiedModel) -> BrokenRuntime:
        if failure == "native_load":
            raise ImportError("private file path")
        return BrokenRuntime()

    adapter = ONNXQueryUnderstandingAdapter(
        ModelRegistry(root, definition=definition, runtime_factory=factory), mode="shadow"
    )
    result = adapter.analyze("ipek gömlek")
    assert result.fallback_reason == (
        "model_unavailable" if failure == "native_load" else "inference_error"
    )
    assert result.graph is None
    assert result.onnx_model_version is None
    assert result.rules == RuleBasedQueryUnderstandingAdapter().parse("ipek gömlek")
    assert not caplog.records


def test_registry_rejects_unapproved_manifest_and_escaping_paths(
    bundle: tuple[Path, ModelDefinition],
) -> None:
    root, definition = bundle
    with pytest.raises(ValueError, match="hash"):
        verify_bundle(root)
    manifest = json.loads((root / "manifest.json").read_bytes())
    manifest["models"]["fp32"]["file"] = "../outside.onnx"
    (root.parent / "outside.onnx").write_bytes((root / "fp32.onnx").read_bytes())
    data = json.dumps(manifest).encode()
    (root / "manifest.json").write_bytes(data)
    with pytest.raises(ValueError, match="path"):
        verify_bundle(root, ModelDefinition("test", _sha(data), definition.checkpoint_sha256))


def test_concurrent_load_constructs_one_session(bundle: tuple[Path, ModelDefinition]) -> None:
    root, definition = bundle
    calls: list[VerifiedModel] = []

    def factory(model: VerifiedModel) -> FakeRuntime:
        calls.append(model)
        return FakeRuntime()

    registry = ModelRegistry(root, definition=definition, runtime_factory=factory)
    with ThreadPoolExecutor(max_workers=8) as executor:
        sessions = list(executor.map(lambda _: registry.load(), range(16)))
    assert len(calls) == 1
    assert all(session is sessions[0] for session in sessions)


def test_real_cpu_graph_unicode_dynamic_length_and_no_truncation(
    bundle: tuple[Path, ModelDefinition],
) -> None:
    pytest.importorskip("onnxruntime")
    pytest.importorskip("tokenizers")
    root, definition = bundle
    runtime = ModelRegistry(root, definition=definition).load()
    for query in ("ipek", "İPEK 👟 sarı", "bir iki üç dört beş"):
        batch = runtime.predict(query)
        assert batch.query == query
        assert not batch.spans
    with pytest.raises(ValueError, match="truncation"):
        runtime.predict("a " * 129)
    with pytest.raises(ValueError):
        runtime.predict("a" * 501)


def test_api_and_serving_imports_never_import_training_frameworks() -> None:
    code = """
import importlib.abc
import sys
class BlockTraining(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'torch', 'transformers', 'heh_nlp'}:
            raise AssertionError('Training package import forbidden')
sys.meta_path.insert(0, BlockTraining())
from heh_api.main import app
from heh_api.infrastructure.nlp.adapters.onnx import ONNXQueryUnderstandingAdapter
from heh_api.infrastructure.nlp.adapters.onnx_runtime import OnnxCandidateRuntime
assert not {'torch', 'transformers', 'heh_nlp'} & sys.modules.keys()
assert 'onnxruntime' not in sys.modules
"""
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("bad_output", ["shape", "nan", "inf"])
def test_invalid_native_outputs_are_rejected(
    bundle: tuple[Path, ModelDefinition], bad_output: str
) -> None:
    np = pytest.importorskip("numpy")
    pytest.importorskip("onnxruntime")
    pytest.importorskip("tokenizers")
    from heh_api.infrastructure.nlp.adapters.onnx_runtime import OnnxCandidateRuntime

    root, definition = bundle
    runtime = OnnxCandidateRuntime(verify_bundle(root, definition))

    class BadSession:
        def run(self, _: Any, inputs: Any) -> list[Any]:
            slots = np.zeros((1, 1, 17), dtype=np.float32)
            if bad_output == "shape":
                slots = np.zeros((1, 1, 16), dtype=np.float32)
            else:
                slots[0, 0, 0] = float(bad_output)
            return [slots, np.zeros((1, 1)), np.zeros((1, 2))]

    runtime._session = BadSession()
    with pytest.raises(ValueError, match="output"):
        runtime.predict("ipek")


def test_bio_word_offsets_and_orphan_mentions_are_preserved(
    bundle: tuple[Path, ModelDefinition],
) -> None:
    np = pytest.importorskip("numpy")
    pytest.importorskip("onnxruntime")
    pytest.importorskip("tokenizers")
    from heh_api.infrastructure.nlp.adapters.onnx_runtime import OnnxCandidateRuntime

    root, definition = bundle
    runtime = OnnxCandidateRuntime(verify_bundle(root, definition))

    class BioSession:
        def run(self, _: Any, inputs: Any) -> list[Any]:
            slots = np.zeros((1, 4, 17), dtype=np.float32)
            for index, tag in enumerate(("I-material", "I-material", "O", "B-color")):
                slots[0, index, SLOT_LABELS.index(tag)] = 3
            return [slots, np.zeros((1, 1)), np.zeros((1, 2))]

    runtime._session = BioSession()
    query = "İPEK 👟 veya sarı"
    batch = runtime.predict(query)
    assert batch.invalid_bio == 1
    assert [(span.field, span.surface) for span in batch.spans] == [
        ("material", "İPEK 👟"),
        ("color", "sarı"),
    ]
    assert all(query[span.start : span.end] == span.surface for span in batch.spans)
    assert all(0 < span.raw_score < 1 for span in batch.spans)
