"""D49 export of the registered multitask encoder; never changes the serving API."""

import argparse
import gc
import hashlib
import importlib.metadata
import json
from pathlib import Path

import onnx
import torch
from onnxconverter_common import float16
from onnxruntime.quantization import QuantType, quantize_dynamic
from onnxruntime.quantization.shape_inference import quant_pre_process

from heh_nlp.bio import LABELS
from heh_nlp.predict import load_checkpoint


def file_sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


class ExportModel(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, input_ids, attention_mask):
        logits = self.model(input_ids=input_ids, attention_mask=attention_mask)
        return logits["slots"], logits["category"], logits["ood"]


def export_fp32(model, input_ids, attention_mask, path):
    wrapper = ExportModel(model).eval()
    torch.onnx.export(
        wrapper,
        (input_ids, attention_mask),
        str(path),
        input_names=["input_ids", "attention_mask"],
        output_names=["slots", "category", "ood"],
        dynamic_axes={
            "input_ids": {0: "batch", 1: "sequence"},
            "attention_mask": {0: "batch", 1: "sequence"},
            "slots": {0: "batch", 1: "sequence"},
            "category": {0: "batch"},
            "ood": {0: "batch"},
        },
        opset_version=17,
        dynamo=False,
        external_data=False,
    )
    onnx.checker.check_model(str(path))


def convert_models(directory):
    source = directory / "fp32.onnx"
    prepared = directory / "prepared.onnx"
    # ORT symbolic inference cannot resolve this dynamic-axis graph; retain native ONNX inference.
    quant_pre_process(str(source), str(prepared), skip_optimization=True, skip_symbolic_shape=True)
    quantize_dynamic(
        str(prepared),
        str(directory / "int8.onnx"),
        op_types_to_quantize=["MatMul"],
        per_channel=True,
        weight_type=QuantType.QInt8,
        extra_options={"MatMulConstBOnly": True},
    )
    graph = onnx.load(str(source))
    converted = float16.convert_float_to_float16(graph, keep_io_types=True)
    onnx.save(converted, str(directory / "fp16.onnx"))
    del graph, converted
    gc.collect()
    for name in ("int8", "fp16"):
        onnx.checker.check_model(str(directory / f"{name}.onnx"))


def export(experiment, output):
    if output.exists():
        raise ValueError("Output already exists; preserve prior export artifacts")
    model, tokenizer, metadata, entry = load_checkpoint(experiment)
    if model.encoder.config.model_type != "distilbert":
        raise ValueError("D49 export is restricted to the primary DistilBERTurk candidate")
    output.mkdir(parents=True)
    sample = tokenizer(
        ["siyah kulaklık", "sony kablosuz kulaklık 3000 altı"], padding=True, return_tensors="pt"
    )
    export_fp32(model, sample["input_ids"], sample["attention_mask"], output / "fp32.onnx")
    tokenizer.save_pretrained(output / "tokenizer")
    del model
    gc.collect()
    convert_models(output)
    manifest = {
        "source_model": entry["id"],
        "revision": entry["revision"],
        "source_checkpoint_sha256": entry["checkpoint_sha256"],
        "categories": metadata["categories"],
        "slot_labels": list(LABELS),
        "max_length": metadata["max_length"],
        "opset": 17,
        "input_names": ["input_ids", "attention_mask"],
        "output_names": ["slots", "category", "ood"],
        "int8": {
            "method": "dynamic",
            "weight_type": "QInt8",
            "per_channel": True,
            "operators": ["MatMul"],
            "constant_B_only": True,
        },
        "fp16": {"keep_io_types": True, "default_unsupported_operator_block_list": True},
        "models": {
            name: {
                "file": f"{name}.onnx",
                "sha256": file_sha(output / f"{name}.onnx"),
                "bytes": (output / f"{name}.onnx").stat().st_size,
            }
            for name in ("fp32", "int8", "fp16")
        },
        "tokenizer_sha256": file_sha(output / "tokenizer/tokenizer.json"),
        "export_code_sha256": file_sha(Path(__file__)),
        "packages": {
            p: importlib.metadata.version(p)
            for p in ("torch", "transformers", "onnx", "onnxruntime", "onnxconverter-common")
        },
        "scope": "offline export; no parity/latency/quality approval implied",
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = export(args.experiment, args.output)
    print(json.dumps({"source": result["source_model"], "models": result["models"]}, indent=2))


if __name__ == "__main__":
    main()
