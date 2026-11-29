"""D44 fixed-budget multitask training. Select on dev only; test after checkpoint selection."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import random
import subprocess
import time
import tomllib
from collections import Counter
from pathlib import Path

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

import numpy as np
import psutil
import torch
from safetensors.torch import load_file, save_file
from transformers import AutoConfig, AutoModel, AutoTokenizer, DataCollatorForTokenClassification

from heh_nlp.data import MANIFEST, ROOT, load_splits, target
from heh_nlp.data_collator import LABELS, encode_record
from heh_nlp.metrics import decode_bio, score
from heh_nlp.model import MultiTaskModel, joint_loss


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def write_json(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def prepare_examples(rows, tokenizer, categories, max_length):
    return [
        {
            "features": encode_record(r, tokenizer, max_length=max_length),
            "category": categories.index(target(r, "category")),
            "ood": int(r["is_ood"]),
        }
        for r in rows
    ]


def batchify(examples, collator, device):
    batch = {k: v.to(device) for k, v in collator([e["features"] for e in examples]).items()}
    labels = batch.pop("labels")
    category = torch.tensor([e["category"] for e in examples], device=device)
    ood = torch.tensor([e["ood"] for e in examples], device=device)
    return batch, labels, category, ood


@torch.inference_mode()
def predict(model, rows, examples, tokenizer, categories, device, batch_size):
    model.eval()
    collator = DataCollatorForTokenClassification(tokenizer)
    predictions = []
    for offset in range(0, len(rows), batch_size):
        chunk = examples[offset : offset + batch_size]
        inputs, _, _, _ = batchify(chunk, collator, device)
        logits = model(**inputs)
        slot_ids = logits["slots"].argmax(-1).cpu().tolist()
        cat_ids = logits["category"].argmax(-1).cpu().tolist()
        ood_ids = logits["ood"].argmax(-1).cpu().tolist()
        for i, row in enumerate(rows[offset : offset + batch_size]):
            # Inference positions come from tokenizer word IDs, never gold entity boundaries.
            encoded = tokenizer(row["query"], return_offsets_mapping=True, truncation=False)
            words = {}
            for j, word in enumerate(encoded.word_ids()):
                if word is not None:
                    words.setdefault(word, []).append(j)
            tags = [LABELS[slot_ids[i][pieces[0]]] for pieces in words.values()]
            offsets = [
                (encoded["offset_mapping"][p[0]][0], encoded["offset_mapping"][p[-1]][1])
                for p in words.values()
            ]
            spans, invalid = decode_bio(tags, offsets)
            predictions.append(
                {
                    "id": row["id"],
                    "category": categories[cat_ids[i]],
                    "ood": "ood" if ood_ids[i] else "in_domain",
                    "spans": spans,
                    "invalid_bio": invalid,
                }
            )
    return predictions


def train(config_path, output, device_name):
    if output.exists():
        raise ValueError("Output already exists; use a new experiment directory")
    config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    for key in ("epochs", "batch_size", "accumulation", "max_length"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"Invalid {key}")
    if not 0 < config["learning_rate"] <= 0.01 or not 0 <= config["weight_decay"] <= 1:
        raise ValueError("Invalid optimizer configuration")
    if device_name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA requested but not available; no silent CPU fallback")
    device = torch.device(device_name)
    torch.set_num_threads(2)
    seed = config["seed"]
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    manifest, splits = load_splits()
    categories = sorted({target(r, "category") for r in splits["train"]})
    registry_path = ROOT / "ml/models/registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    entry = next(m for m in registry["models"] if m["id"] == config["model"])
    kwargs = {"revision": entry["revision"], "trust_remote_code": False}
    tokenizer = AutoTokenizer.from_pretrained(entry["id"], use_fast=True, **kwargs)
    examples = {
        s: prepare_examples(rows, tokenizer, categories, config["max_length"])
        for s, rows in splits.items()
    }
    encoder = AutoModel.from_pretrained(
        entry["id"], use_safetensors=True, attn_implementation="eager", **kwargs
    )
    model = MultiTaskModel(encoder, categories).to(device)
    output.mkdir(parents=True)
    encoder.config.save_pretrained(output / "encoder-config")
    tokenizer.save_pretrained(output / "tokenizer")
    write_json(
        output / "training-config.json",
        {**config, "revision": entry["revision"], "categories": categories, "slot_labels": LABELS},
    )
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=config["learning_rate"], weight_decay=config["weight_decay"]
    )
    amp_dtype = (
        torch.bfloat16
        if device.type == "cuda" and torch.cuda.is_bf16_supported()
        else torch.float16
    )
    scaler = torch.amp.GradScaler(
        "cuda", enabled=device.type == "cuda" and amp_dtype == torch.float16
    )
    weights = {}
    for task, labels in (("category", categories), ("ood", ["in_domain", "ood"])):
        counts = Counter(target(r, task) for r in splits["train"])
        weights[task] = torch.tensor(
            [math.sqrt(len(splits["train"]) / counts[label]) for label in labels], device=device
        )
    collator = DataCollatorForTokenClassification(tokenizer)
    curve = []
    best = -1
    best_epoch = None
    checkpoint = output / "model.safetensors"
    started = time.perf_counter()
    process = psutil.Process()
    peak_rss = process.memory_info().rss
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    for epoch in range(1, config["epochs"] + 1):
        model.train()
        order = torch.randperm(
            len(examples["train"]), generator=torch.Generator().manual_seed(seed + epoch)
        ).tolist()
        batches = [
            order[i : i + config["batch_size"]] for i in range(0, len(order), config["batch_size"])
        ]
        total_loss = 0
        skipped_updates = 0
        optimizer.zero_grad(set_to_none=True)
        for index, ids in enumerate(batches):
            inputs, labels, cat, ood = batchify(
                [examples["train"][i] for i in ids], collator, device
            )
            group_start = index // config["accumulation"] * config["accumulation"]
            group_size = min(config["accumulation"], len(batches) - group_start)
            with torch.autocast(
                device_type=device.type, dtype=amp_dtype, enabled=device.type == "cuda"
            ):
                loss, _ = joint_loss(model(**inputs), labels, cat, ood, weights)
            if not torch.isfinite(loss):
                raise RuntimeError("Nonfinite training loss")
            total_loss += loss.item()
            scaler.scale(loss / group_size).backward()
            if (index + 1) % config["accumulation"] == 0 or index + 1 == len(batches):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), 1.0, error_if_nonfinite=not scaler.is_enabled()
                )
                previous_scale = scaler.get_scale()
                scaler.step(optimizer)
                scaler.update()
                skipped_updates += scaler.get_scale() < previous_scale
                optimizer.zero_grad(set_to_none=True)
            peak_rss = max(peak_rss, process.memory_info().rss)
        predictions = predict(
            model,
            splits["dev"],
            examples["dev"],
            tokenizer,
            categories,
            device,
            config["batch_size"],
        )
        metrics = score(splits["dev"], predictions)
        selection = (
            sum(
                (
                    metrics["slots"]["strict"]["f1"],
                    metrics["category"]["macro_f1"],
                    metrics["ood"]["macro_f1"],
                )
            )
            / 3
        )
        point = {
            "epoch": epoch,
            "train_loss": total_loss / len(batches),
            "skipped_updates": skipped_updates,
            "dev_selection": selection,
            "dev": metrics,
        }
        curve.append(point)
        print(json.dumps({k: v for k, v in point.items() if k != "dev"}), flush=True)
        if selection > best:
            best, best_epoch = selection, epoch
            save_file(
                {k: v.detach().cpu().contiguous() for k, v in model.state_dict().items()},
                checkpoint,
            )
        write_json(output / "curve.json", curve)
    elapsed = time.perf_counter() - started
    del optimizer
    model.load_state_dict(load_file(checkpoint, device=device.type))
    all_predictions = {
        s: predict(model, rows, examples[s], tokenizer, categories, device, config["batch_size"])
        for s, rows in splits.items()
    }
    metrics = {s: score(rows, all_predictions[s]) for s, rows in splits.items()}
    write_json(output / "predictions.json", all_predictions)
    gpu_peak = torch.cuda.max_memory_allocated() if device.type == "cuda" else None
    # Equal CPU conditions for both transformer references; no network/API time included.
    model.to("cpu").eval()
    if device.type == "cuda":
        torch.cuda.empty_cache()
    times = []
    with torch.inference_mode():
        benchmark_rows = [splits["dev"][i % len(splits["dev"])] for i in range(35)]
        for i, row in enumerate(benchmark_rows):
            begin = time.perf_counter()
            inputs = tokenizer(row["query"], return_tensors="pt")
            model(**inputs)
            if i >= 5:
                times.append((time.perf_counter() - begin) * 1000)
    report = {
        "scope": (
            "development_only; test evaluated after dev checkpoint selection; "
            "no production promotion"
        ),
        "model": entry["id"],
        "revision": entry["revision"],
        "config": config,
        "selection": (
            "equal mean of dev strict slot F1, category macro F1, OOD macro F1; "
            "first epoch wins ties"
        ),
        "best_epoch": best_epoch,
        "curve": curve,
        "metrics": metrics,
        "split_counts": {s: len(rows) for s, rows in splits.items()},
        "sources": manifest["source_files"],
        "manifest_sha256": digest(MANIFEST),
        "registry_sha256": digest(registry_path),
        "uv_lock_sha256": digest(ROOT / "ml/uv.lock"),
        "code_sha256": {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))},
        "config_sha256": digest(config_path),
        "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        "checkpoint_bytes": checkpoint.stat().st_size,
        "prediction_sha256": digest(output / "predictions.json"),
        "git_sha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "working_tree_dirty": bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)
        ),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                p: importlib.metadata.version(p)
                for p in ("torch", "transformers", "tokenizers", "safetensors", "psutil")
            },
            "device": str(device),
            "cuda": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0) if device.type == "cuda" else None,
            "deterministic_algorithms": True,
            "cpu_threads": 2,
            "amp_dtype": str(amp_dtype) if device.type == "cuda" else None,
        },
        "training_seconds": elapsed,
        "sampled_training_peak_rss_bytes": peak_rss,
        "gpu_peak_allocated_bytes": gpu_peak,
        "cpu_inference_ms": {
            "warmups": 5,
            "samples": len(times),
            "p50": float(np.percentile(times, 50)),
            "p95": float(np.percentile(times, 95)),
        },
    }
    # Reload from saved config + safetensors and verify a real prediction batch.
    restored_encoder = AutoModel.from_config(
        AutoConfig.from_pretrained(output / "encoder-config"), attn_implementation="eager"
    )
    restored = MultiTaskModel(restored_encoder, categories)
    restored.load_state_dict(load_file(checkpoint))
    expected = predict(
        model, splits["dev"][:8], examples["dev"][:8], tokenizer, categories, torch.device("cpu"), 8
    )
    actual = predict(
        restored,
        splits["dev"][:8],
        examples["dev"][:8],
        tokenizer,
        categories,
        torch.device("cpu"),
        8,
    )
    if expected != actual:
        raise RuntimeError("Checkpoint reload prediction parity failed")
    report["checkpoint_reload_parity"] = True
    write_json(output / "metrics.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    args = parser.parse_args()
    report = train(args.config, args.output, args.device)
    print(
        json.dumps(
            {"best_epoch": report["best_epoch"], "test": report["metrics"]["test"]}, indent=2
        )
    )


if __name__ == "__main__":
    main()
