"""Hash-verified CPU runtime: tokenizers + NumPy + ORT, without Torch or Transformers."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from heh_nlp.bio import LABELS, decode_bio


def file_sha(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def encode_query(tokenizer, query, max_length):
    if not isinstance(query, str) or not query.strip() or len(query) > 500:
        raise ValueError("Query must be nonempty text of at most 500 codepoints")
    encoding = tokenizer.encode(query)
    if len(encoding.ids) > max_length:
        raise ValueError("Sequence exceeds runtime limit; no truncation allowed")
    return encoding


def decode_outputs(encoding, outputs, categories, query):
    slots, category, ood = (np.asarray(value, dtype=np.float32) for value in outputs)
    if not all(np.isfinite(value).all() for value in (slots, category, ood)):
        raise ValueError("Nonfinite runtime logits")
    ids = slots[0].argmax(-1).tolist()
    words = {}
    for i, word in enumerate(encoding.word_ids):
        if word is not None:
            words.setdefault(word, []).append(i)
    tags = [LABELS[ids[p[0]]] for p in words.values()]
    offsets = [(encoding.offsets[p[0]][0], encoding.offsets[p[-1]][1]) for p in words.values()]
    spans, invalid = decode_bio(tags, offsets)
    shifted = slots[0] - slots[0].max(-1, keepdims=True)
    probabilities = np.exp(shifted)
    probabilities /= probabilities.sum(-1, keepdims=True)
    candidates = [
        {
            "field": field,
            "start": start,
            "end": end,
            "surface": query[start:end],
            "raw_score": min(
                float(probabilities[p[0], ids[p[0]]])
                for p in words.values()
                if start <= encoding.offsets[p[0]][0] < end
            ),
        }
        for field, start, end in spans
    ]
    return {
        "category": categories[int(category[0].argmax())],
        "ood": "ood" if ood[0].argmax() else "in_domain",
        "spans": spans,
        "invalid_bio": invalid,
        "word_labels": [ids[p[0]] for p in words.values()],
        "candidates": candidates,
    }


class OnnxRuntime:
    def __init__(self, bundle, variant):
        import onnxruntime as ort

        self.manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
        entry = self.manifest["models"][variant]
        model_path = (bundle / entry["file"]).resolve()
        tokenizer_path = bundle / "tokenizer/tokenizer.json"
        if (
            not model_path.is_relative_to(bundle.resolve())
            or file_sha(model_path) != entry["sha256"]
            or file_sha(tokenizer_path) != self.manifest["tokenizer_sha256"]
        ):
            raise ValueError("Runtime model/tokenizer hash or path mismatch")
        if self.manifest["slot_labels"] != list(LABELS):
            raise ValueError("Runtime label order mismatch")
        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        self.session = ort.InferenceSession(
            str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        if [v.name for v in self.session.get_inputs()] != self.manifest["input_names"] or [
            v.name for v in self.session.get_outputs()
        ] != self.manifest["output_names"]:
            raise ValueError("Runtime graph I/O contract mismatch")

    def run(self, query):
        encoding = encode_query(self.tokenizer, query, self.manifest["max_length"])
        inputs = {
            "input_ids": np.array([encoding.ids], dtype=np.int64),
            "attention_mask": np.array([encoding.attention_mask], dtype=np.int64),
        }
        outputs = self.session.run(None, inputs)
        decoded = decode_outputs(encoding, outputs, self.manifest["categories"], query)
        return encoding, outputs, decoded


def main():
    import os

    import psutil

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--variant", choices=("fp32", "int8", "fp16"), required=True)
    parser.add_argument("--parent-pid", type=int)
    args = parser.parse_args()
    runtime = OnnxRuntime(args.bundle, args.variant)
    print(
        json.dumps(
            {
                "ready": True,
                "pid": os.getpid(),
                "torch_loaded": "torch" in sys.modules,
                "transformers_loaded": "transformers" in sys.modules,
            }
        ),
        flush=True,
    )
    for line in sys.stdin:
        request = json.loads(line)
        try:
            if request.get("op") == "stats":
                process = psutil.Process()
                if args.parent_pid is None:
                    raise ValueError("stats requires an explicit benchmark parent PID")
                print(
                    json.dumps(
                        {
                            "ok": True,
                            "runtime_rss_bytes": process.memory_info().rss,
                            "parent_rss_bytes": psutil.Process(args.parent_pid).memory_info().rss,
                        }
                    ),
                    flush=True,
                )
                continue
            _, _, result = runtime.run(request["query"])
            print(json.dumps({"ok": True, "decoded": result}, ensure_ascii=True), flush=True)
        except (ValueError, RuntimeError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}), flush=True)


if __name__ == "__main__":
    main()
