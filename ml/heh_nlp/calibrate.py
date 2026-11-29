"""D48: dev-group-separated sigmoid calibration, reliability bins and review-only thresholds."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

from heh_nlp.data import MANIFEST, ROOT, load_splits
from heh_nlp.data_collator import SLOT_FIELDS


def partition(group):
    return (
        "fit" if int(hashlib.sha256(f"42:{group}".encode()).hexdigest(), 16) % 2 == 0 else "select"
    )


def probabilities(scores, coefficient, intercept):
    raw = np.asarray(scores, dtype=float)
    if (
        not np.isfinite([coefficient, intercept]).all()
        or coefficient < 0
        or not np.isfinite(raw).all()
        or ((raw < 0) | (raw > 1)).any()
    ):
        raise ValueError("Scores must be finite probabilities")
    clipped = np.clip(raw, 1e-6, 1 - 1e-6)
    value = coefficient * np.log(clipped / (1 - clipped)) + intercept
    return 1 / (1 + np.exp(-np.clip(value, -700, 700)))


def reliability(truth, scores):
    truth, scores = np.asarray(truth), np.asarray(scores, dtype=float)
    if len(truth) != len(scores) or not np.isin(truth, [0, 1]).all():
        raise ValueError("Binary labels and probabilities must align")
    if not np.isfinite(scores).all() or ((scores < 0) | (scores > 1)).any():
        raise ValueError("Invalid reliability scores")
    bins = []
    indices = np.minimum((scores * 10).astype(int), 9)
    ece = 0.0
    for index in range(10):
        mask = indices == index
        count = int(mask.sum())
        confidence = float(scores[mask].mean()) if count else None
        accuracy = float(truth[mask].mean()) if count else None
        if count:
            ece += count / len(scores) * abs(confidence - accuracy)
        bins.append(
            {
                "lower": index / 10,
                "upper": (index + 1) / 10,
                "n": count,
                "mean_score": confidence,
                "accuracy": accuracy,
            }
        )
    return {
        "n": len(scores),
        "correct": int(truth.sum()),
        "accuracy": float(truth.mean()) if len(truth) else None,
        "brier": float(np.mean((scores - truth) ** 2)) if len(scores) else None,
        "ece": ece if len(scores) else None,
        "bins": bins,
    }


def fit_sigmoid(rows):
    labels = np.array([r["correct"] for r in rows], dtype=int)
    positives = int(labels.sum())
    negatives = len(labels) - positives
    if min(positives, negatives) < 10:
        return {
            "enabled": False,
            "reason": "insufficient_fit_class_support",
            "coefficient": 1.0,
            "intercept": 0.0,
            "positives": positives,
            "negatives": negatives,
        }
    raw = np.clip([r["raw_score"] for r in rows], 1e-6, 1 - 1e-6)
    features = np.log(raw / (1 - raw)).reshape(-1, 1)
    model = LogisticRegression(C=1.0, random_state=42, max_iter=1000).fit(features, labels)
    coefficient = float(model.coef_[0, 0])
    if coefficient < 0:
        return {
            "enabled": False,
            "reason": "nonmonotonic_fit",
            "coefficient": 1.0,
            "intercept": 0.0,
            "positives": positives,
            "negatives": negatives,
        }
    return {
        "enabled": True,
        "reason": "fitted_on_dev_fit_only",
        "coefficient": coefficient,
        "intercept": float(model.intercept_[0]),
        "positives": positives,
        "negatives": negatives,
    }


def wilson_lower(correct, total):
    if not total:
        return 0.0
    p, z = correct / total, 1.96
    return (
        p + z * z / (2 * total) - z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    ) / (1 + z * z / total)


def choose_threshold(rows, scores):
    if len(rows) != len(scores):
        raise ValueError("Threshold rows and scores differ")
    choices = []
    for threshold in sorted(set(float(s) for s in scores)):
        accepted = [r for r, score in zip(rows, scores, strict=True) if score >= threshold]
        correct = sum(r["correct"] for r in accepted)
        groups = len({r["group"] for r in accepted})
        lower = wilson_lower(correct, len(accepted))
        if len(accepted) >= 20 and groups >= 5 and correct / len(accepted) >= 0.95 and lower >= 0.8:
            choices.append(
                {
                    "threshold": threshold,
                    "accepted": len(accepted),
                    "correct": correct,
                    "groups": groups,
                    "wilson_lower": lower,
                }
            )
    return (
        max(choices, key=lambda c: (c["accepted"], -c["threshold"]))
        if choices
        else {
            "threshold": None,
            "reason": "insufficient_safe_select_support",
            "available": len(rows),
            "groups": len({r["group"] for r in rows}),
        }
    )


def calibrate(dataset_path, output):
    if output.exists():
        raise ValueError("Output already exists; preserve prior calibration experiments")
    source = json.loads(dataset_path.read_text(encoding="utf-8"))
    manifest_hash = hashlib.sha256(MANIFEST.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if source["manifest_sha256"] != manifest_hash:
        raise ValueError("Calibration corpus mismatch")
    _, splits = load_splits()
    membership = {
        r["id"]: (name, r["template_family"]) for name, records in splits.items() for r in records
    }
    rows = source["rows"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate calibration IDs")
    for row in rows:
        if membership.get(row["record_id"]) != (row["split"], row["group"]):
            raise ValueError("Calibration row split/group differs from the locked corpus")
        if (
            row["split"] not in {"train", "dev", "test"}
            or row["field"] not in SLOT_FIELDS
            or (row["correct"] is not None and type(row["correct"]) is not bool)
        ):
            raise ValueError("Invalid calibration row")
    probabilities([r["raw_score"] for r in rows], 1, 0)
    labelled = [r for r in rows if r["correct"] is not None]
    valid = [r for r in labelled if r["rule_reason"] in {"covered_by_rule", "review_required"}]
    fit = [r for r in valid if r["split"] == "dev" and partition(r["group"]) == "fit"]
    select = [r for r in valid if r["split"] == "dev" and partition(r["group"]) == "select"]
    fit_groups, select_groups = {r["group"] for r in fit}, {r["group"] for r in select}
    if fit_groups & select_groups:
        raise ValueError("Calibration and selection groups overlap")
    fitted = fit_sigmoid(fit)
    coefficient, intercept = fitted["coefficient"], fitted["intercept"]
    raw_select = reliability([r["correct"] for r in select], [r["raw_score"] for r in select])
    calibrated_select = reliability(
        [r["correct"] for r in select],
        probabilities([r["raw_score"] for r in select], coefficient, intercept),
    )
    enabled = bool(
        fitted["enabled"]
        and select
        and calibrated_select["brier"] <= raw_select["brier"]
        and calibrated_select["ece"] <= raw_select["ece"]
    )
    thresholds = {}
    threshold_details = {}
    for field in SLOT_FIELDS:
        eligible = [
            r
            for r in select
            if r["field"] == field
            and r["rule_reason"] == "review_required"
            and not r["unsafe_context"]
        ]
        choice = choose_threshold(
            eligible, probabilities([r["raw_score"] for r in eligible], coefficient, intercept)
        )
        if not enabled:
            choice = {
                **choice,
                "proposed_threshold": choice["threshold"],
                "threshold": None,
                "calibration_gate": "not_approved",
            }
        thresholds[field] = choice["threshold"]
        threshold_details[field] = choice
    policy = {
        "version": "1.0.0",
        "checkpoint_sha256": source["checkpoint_sha256"],
        "manifest_sha256": manifest_hash,
        "coordinate_space": "normalized_query",
        "score_definition": "minimum_argmax_first_wordpiece",
        "coefficient": coefficient,
        "intercept": intercept,
        "calibration_enabled": enabled,
        "thresholds": thresholds,
        "automatic_constraints": False,
        "display_confidence_percent": False,
        "semantic_enabled": False,
    }
    metrics = {}
    for split in ("train", "dev_fit", "dev_select", "test"):
        subset = (
            [r for r in labelled if r["split"] == split]
            if split in {"train", "test"}
            else [
                r
                for r in labelled
                if r["split"] == "dev" and partition(r["group"]) == split.removeprefix("dev_")
            ]
        )
        slices = {
            "all_labelled": subset,
            "structurally_valid": [
                r for r in subset if r["rule_reason"] in {"covered_by_rule", "review_required"}
            ],
            "new_candidates": [r for r in subset if r["rule_reason"] == "review_required"],
        }
        slices.update(
            {f"field:{field}": [r for r in subset if r["field"] == field] for field in SLOT_FIELDS}
        )
        metrics[split] = {
            name: {
                "raw": reliability([r["correct"] for r in ss], [r["raw_score"] for r in ss]),
                "fitted": reliability(
                    [r["correct"] for r in ss],
                    probabilities([r["raw_score"] for r in ss], coefficient, intercept),
                ),
            }
            for name, ss in slices.items()
        }
    report = {
        "scope": source["label_scope"],
        "evaluation_scope": (
            "development only; frozen encoder previously selected on dev; "
            "not independent calibration acceptance"
        ),
        "fit": fitted,
        "calibration_approved_on_select": enabled,
        "partition": {
            "rule": "sha256('42:' + template_family) parity; dev only",
            "fit_groups": sorted(fit_groups),
            "select_groups": sorted(select_groups),
            "fit_rows": len(fit),
            "select_rows": len(select),
        },
        "threshold_policy": (
            "new safe candidates only; >=20 accepts, >=5 template groups, "
            "precision >=0.95, Wilson 95% lower >=0.8"
        ),
        "thresholds": threshold_details,
        "metrics": metrics,
        "excluded_records": source["excluded_records"],
        "labelled_rows": len(labelled),
        "total_rows": len(rows),
        "dataset_sha256": hashlib.sha256(dataset_path.read_bytes()).hexdigest(),
        "preparation_code_sha256": source.get("code_sha256", {}),
        "manifest_sha256": manifest_hash,
        "checkpoint_sha256": source["checkpoint_sha256"],
        "code_sha256": hashlib.sha256(
            Path(__file__).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "uv_lock_sha256": hashlib.sha256(
            (ROOT / "ml/uv.lock").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "packages": {p: importlib.metadata.version(p) for p in ("numpy", "scikit-learn")},
        "policy": policy,
    }
    output.mkdir(parents=True)
    for name, value in (("policy.json", policy), ("metrics.json", report)):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = calibrate(args.dataset, args.output)
    print(
        json.dumps(
            {
                "fit": report["fit"],
                "calibration_approved": report["calibration_approved_on_select"],
                "thresholds": report["thresholds"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
