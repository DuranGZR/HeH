"""Real tiny ONNX graphs verify dynamic shape, padding, hashing and Torch-free runtime I/O."""

import copy
import json
import shutil
import subprocess
import sys

import numpy as np
import onnx
import pytest
import torch
from transformers import AutoModel, BertTokenizerFast, DistilBertConfig

from heh_nlp import export_onnx
from heh_nlp.benchmark_onnx import TorchReference
from heh_nlp.bio import LABEL2ID
from heh_nlp.model import MultiTaskModel
from heh_nlp.onnx_ablation import parity
from heh_nlp.onnx_runtime import OnnxRuntime


@pytest.fixture(scope="module")
def tiny_bundle(tmp_path_factory):
    torch.manual_seed(42)
    torch.set_num_threads(2)
    folder = tmp_path_factory.mktemp("onnx")
    vocab = folder / "vocab.txt"
    vocab.write_text(
        "[PAD]\n[UNK]\n[CLS]\n[SEP]\n[MASK]\nSony\nsiyah\nkulaklık\n", encoding="utf-8"
    )
    tokenizer = BertTokenizerFast(vocab_file=str(vocab), do_lower_case=False)
    config = DistilBertConfig(
        vocab_size=8, dim=16, hidden_dim=32, n_layers=1, n_heads=2, max_position_embeddings=128
    )
    model = MultiTaskModel(
        AutoModel.from_config(config, attn_implementation="eager"), ["__unknown__", "laptop"]
    ).eval()
    with torch.no_grad():
        model.slots.weight.zero_()
        model.slots.bias.fill_(-10)
        model.slots.bias[LABEL2ID["B-brand"]] = 10
    metadata = {"categories": ["__unknown__", "laptop"], "max_length": 128}
    entry = {"id": "local/test", "revision": "a" * 40, "checkpoint_sha256": "b" * 64}
    with pytest.MonkeyPatch.context() as patcher:
        patcher.setattr(
            export_onnx, "load_checkpoint", lambda *args: (model, tokenizer, metadata, entry)
        )
        manifest = export_onnx.export(folder / "experiment", folder / "bundle")
    return folder / "bundle", model, tokenizer, manifest


def test_real_exports_keep_dynamic_batch_sequence_and_padding(tiny_bundle):
    bundle, model, tokenizer, manifest = tiny_bundle
    fp32 = OnnxRuntime(bundle, "fp32")
    for texts in [["Sony"], ["Sony", "siyah kulaklık Sony"], ["Sony " * 126]]:
        batch = tokenizer(texts, padding=True, return_tensors="pt")
        with torch.inference_mode():
            expected = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"])
        actual = fp32.session.run(
            None, {name: batch[name].numpy() for name in manifest["input_names"]}
        )
        for array, key in zip(actual, ("slots", "category", "ood"), strict=True):
            np.testing.assert_allclose(array, expected[key].numpy(), atol=2e-5, rtol=2e-4)
    _, arrays, _ = OnnxRuntime(bundle, "int8").run("siyah Sony")
    assert all(np.isfinite(array).all() for array in arrays)
    onnx.checker.check_model(str(bundle / "fp16.onnx"))
    with pytest.raises(ValueError, match="no truncation"):
        fp32.run("a " * 127)


def test_runtime_process_has_no_torch_and_transports_unicode_safely(tiny_bundle):
    bundle, _, _, _ = tiny_bundle
    wire = json.dumps({"query": "🙂 İzmir'de siyah Sony"}, ensure_ascii=True) + "\n"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "heh_nlp.onnx_runtime",
            "--bundle",
            str(bundle),
            "--variant",
            "fp32",
        ],
        input=wire,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=True,
    )
    ready, response = [json.loads(line) for line in result.stdout.splitlines()]
    assert not ready["torch_loaded"] and not ready["transformers_loaded"]
    assert response["ok"] and any(c["surface"] == "🙂" for c in response["decoded"]["candidates"])


def test_hashes_label_order_and_paths_fail_closed(tiny_bundle, tmp_path):
    bundle, _, _, _ = tiny_bundle
    target = tmp_path / "tampered"
    shutil.copytree(bundle, target)
    (target / "fp32.onnx").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="hash"):
        OnnxRuntime(target, "fp32")
    descriptor = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    descriptor["models"]["fp32"]["file"] = "../outside.onnx"
    (target / "manifest.json").write_text(json.dumps(descriptor), encoding="utf-8")
    with pytest.raises(ValueError, match="path"):
        OnnxRuntime(target, "fp32")


def test_reference_rejects_another_checkpoint(tiny_bundle, monkeypatch):
    bundle, model, tokenizer, _ = tiny_bundle
    monkeypatch.setattr(
        "heh_nlp.predict.load_checkpoint",
        lambda _: (model, tokenizer, {}, {"checkpoint_sha256": "f" * 64}),
    )
    with pytest.raises(ValueError, match="lineage"):
        TorchReference(bundle, bundle)


def test_parity_counts_exact_queries_and_rejects_view_or_shape_drift():
    decoded = {"spans": [], "category": "x", "ood": "in_domain", "word_labels": [0]}
    reference = [
        {
            "view": view,
            "id": "one",
            "query": "x",
            "decoded": decoded,
            "logits": [[[0.0]], [[0.0]], [[0.0]]],
        }
        for view in ["raw", "normalized"]
    ]
    actual = copy.deepcopy(reference)
    assert parity(reference, actual)["normalized"]["parity_pass"]
    actual[1]["decoded"]["spans"] = [["brand", 0, 1]]
    assert not parity(reference, actual)["normalized"]["parity_pass"]
    actual[1]["query"] = "changed"
    with pytest.raises(ValueError, match="query text"):
        parity(reference, actual)
