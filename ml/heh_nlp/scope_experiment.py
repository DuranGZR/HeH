"""Reproducible developer-authored routing experiment, never runtime predicate authority."""

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score, log_loss
from sklearn.pipeline import FeatureUnion, make_pipeline

TEMPLATES = {
    "product": [
        "{brand} {color} {category}",
        "{category} arıyorum {brand} marka olsun",
        "{brand} marka {category} lazım",
        "{category} için bütçem {amount} lira",
        "{amount} TL altı {color} {category}",
        "en az {ram} GB RAM laptop",
        "{color} renkte bir {category} istiyorum",
        "{brand} {category} bakıyorum bütçe {amount}",
        "almak istediğim ürün {category}, marka {brand}",
        "{category} aramasını {color} renkle sınırla",
    ],
    "compatibility": [
        "{model} için {accessory}",
        "{model} ile uyumlu {accessory}",
        "{accessory} arıyorum {model} ile çalışsın",
        "{model} cihazıma {accessory} lazım",
        "{model} uyumlu {accessory} bakıyorum",
        "{model} için bir {accessory} istiyorum",
        "{accessory} {model} ile uyumlu olsun",
        "{model} kullanıyorum ona uygun {accessory}",
        "{model} cihazına uygun {accessory}",
        "{accessory} lazım elimde {model} var",
    ],
    "conditional": [
        "{brand} olursa {color}, {other} olursa {othercolor} {category}",
        "eğer {brand} ise {color}, {other} ise {othercolor} {category}",
        "marka {brand} olursa renk {color} olsun {category}",
        "{category} {brand} ise {color} olsun",
        "{color} istiyorum ama sadece {brand} olursa {category}",
        "{brand} seçersem {color}, {other} seçersem {othercolor} {category}",
        "{category} için {brand} seçilirse {color} olsun",
        "{othercolor} yalnızca {other} olduğunda {category}",
        "{brand} alırsam {color} rengini tercih ederim {category}",
        "{category} markasına bağlı: {brand} için {color}, {other} için {othercolor}",
    ],
    "fallback": [
        "{brand} olmazsa {other} {category}",
        "önce {brand}, yoksa {other} {category}",
        "{brand} bulamazsam {other} {category}",
        "tercihim {brand}, bulunmazsa {other} {category}",
        "{category} önce {brand} sonra {other}",
        "{brand} yoksa {other} marka {category}",
        "ilk seçenek {brand}, ikinci seçenek {other} {category}",
        "{brand} kalmamışsa {other} {category} olabilir",
        "{category} için {brand} öncelikli, alternatif {other}",
        "{other} ancak {brand} bulamazsak {category}",
    ],
    "repair": [
        "{brand}, pardon {other} {category}",
        "{color}, pardon {othercolor} {category}",
        "en fazla {amount} TL, pardon {nextamount} TL {category}",
        "{ram} GB RAM, pardon {nextram} GB RAM laptop",
        "{category} {brand} diyecektim, pardon {other}",
        "marka {brand}, pardon {other} olsun {category}",
        "{brand}, demek istedim {other} {category}",
        "bütçe {amount} değil, {nextamount} lira demek istedim {category}",
        "{color} yerine {othercolor} {category}",
        "{brand} söyledim ama {other} olarak düzelt {category}",
    ],
}


def dataset() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: dict[str, tuple[str, str]] = {}
    devices = [("iPhone 15", "kılıf"), ("MateBook D16", "kılıf"), ("Apple Watch 9", "kordon")]
    for label, templates in TEMPLATES.items():
        for index, template in enumerate(templates):
            split = "train" if index < 6 else "dev" if index < 8 else "eval"
            for variant in range(12):
                brand, other = [
                    ("Samsung", "Dell"),
                    ("Dell", "Lenovo"),
                    ("Lenovo", "HP"),
                    ("HP", "Samsung"),
                ][variant % 4]
                color, othercolor = [("siyah", "beyaz"), ("beyaz", "gri"), ("gri", "siyah")][
                    variant % 3
                ]
                model, accessory = devices[variant % 3]
                query = template.format(
                    brand=brand,
                    other=other,
                    color=color,
                    othercolor=othercolor,
                    category="monitör" if variant % 2 else "laptop",
                    amount=(variant + 1) * 1000,
                    nextamount=(variant + 2) * 1000,
                    ram=[8, 16, 32, 64][variant % 4],
                    nextram=[16, 32, 64, 8][variant % 4],
                    model=model,
                    accessory=accessory,
                )
                family = f"{label}-{index}"
                if query in seen:
                    if seen[query] != (label, family):
                        raise ValueError("Conflicting labels or cross-family duplicate query")
                    continue
                seen[query] = (label, family)
                rows.append(
                    dict(
                        query=query,
                        label=label,
                        family=f"{label}-{index}",
                        split=split,
                        provenance="developer_authored_template",
                        review_status="not_independent",
                    )
                )
    return rows


def probabilities(scores: np.ndarray, temperature: float) -> np.ndarray:
    if (
        not np.isfinite(temperature)
        or temperature <= 0
        or scores.ndim != 2
        or not len(scores)
        or scores.shape[1] < 2
        or not np.isfinite(scores).all()
    ):
        raise ValueError("Finite scores and a positive temperature required")
    values = scores / temperature
    values = values - values.max(axis=1, keepdims=True)
    exp = np.exp(values)
    return exp / exp.sum(axis=1, keepdims=True)


def load_dataset(path: Path) -> list[dict[str, str]]:
    if path.stat().st_size > 5_000_000:
        raise ValueError("Dataset exceeds size limit")
    rows = []
    seen: set[str] = set()
    families: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if len(rows) >= 1000:
            raise ValueError("Dataset exceeds record limit")
        row = json.loads(line)
        if (
            not isinstance(row, dict)
            or set(row) != {"query", "label", "family", "split", "provenance", "review_status"}
            or not all(isinstance(value, str) for value in row.values())
        ):
            raise ValueError("Invalid dataset record")
        if (
            not 1 <= len(row["query"].strip()) <= 500
            or row["label"] not in TEMPLATES
            or row["split"] not in {"train", "dev", "eval"}
            or not row["family"].strip()
            or len(row["family"]) > 80
            or row["review_status"] not in {"not_independent", "reviewed_not_blind"}
            or row["provenance"] not in {"developer_authored_template", "human_reviewed"}
        ):
            raise ValueError("Invalid dataset labels or provenance")
        if (
            row["query"] in seen
            or row["family"] in families
            and families[row["family"]] != row["split"]
        ):
            raise ValueError("Duplicate query or cross-split family leakage")
        seen.add(row["query"])
        families[row["family"]] = row["split"]
        rows.append(row)
    if any(
        {row["label"] for row in rows if row["split"] == split} != set(TEMPLATES)
        for split in ("train", "dev", "eval")
    ):
        raise ValueError("Every split needs all explicit routing labels")
    return rows


def reliability(prob: np.ndarray, targets: np.ndarray) -> dict[str, float]:
    if len(prob) != len(targets) or not len(targets):
        raise ValueError("Aligned nonempty probability/target arrays required")
    if (
        prob.ndim != 2
        or targets.ndim != 1
        or targets.dtype.kind not in {"i", "u"}
        or not np.isfinite(prob).all()
        or np.any(prob < 0)
        or np.any(prob > 1)
        or not np.allclose(prob.sum(axis=1), 1)
        or np.any(targets < 0)
        or np.any(targets >= prob.shape[1])
    ):
        raise ValueError("Valid class probabilities and integer targets required")
    confidence = prob.max(axis=1)
    correct = prob.argmax(axis=1) == targets
    ece = 0.0
    for lower, upper in zip(np.linspace(0, 1, 11)[:-1], np.linspace(0, 1, 11)[1:], strict=True):
        mask = (confidence > lower) & (confidence <= upper)
        if mask.any():
            ece += float(mask.mean() * abs(correct[mask].mean() - confidence[mask].mean()))
    one_hot = np.eye(prob.shape[1])[targets]
    return {
        "accuracy": float(correct.mean()),
        "ece": ece,
        "brier": float(((prob - one_hot) ** 2).sum(axis=1).mean()),
    }


def experiment(output: Path, dataset_file: Path | None = None) -> dict:
    if output.exists():
        raise FileExistsError("Preserve previous experiment artifacts")
    rows = load_dataset(dataset_file) if dataset_file is not None else dataset()
    splits = {name: [r for r in rows if r["split"] == name] for name in ("train", "dev", "eval")}
    char_model = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1),
        LogisticRegression(C=4, max_iter=1000, random_state=42),
    )
    mixed_model = make_pipeline(
        FeatureUnion(
            [
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))),
                ("word", TfidfVectorizer(ngram_range=(1, 2))),
            ]
        ),
        LogisticRegression(C=4, class_weight="balanced", max_iter=1000, random_state=42),
    )
    candidates = {"char": char_model, "word_char_balanced": mixed_model}
    candidate_scores = {}
    for name, candidate in candidates.items():
        candidate.fit([r["query"] for r in splits["train"]], [r["label"] for r in splits["train"]])
        candidate_scores[name] = float(
            f1_score(
                [r["label"] for r in splits["dev"]],
                candidate.predict([r["query"] for r in splits["dev"]]),
                average="macro",
            )
        )
    chosen = max(candidate_scores, key=lambda name: candidate_scores[name])
    pipeline = candidates[chosen]
    classes = list(pipeline.classes_)
    dev_targets = np.array([classes.index(r["label"]) for r in splits["dev"]])
    scores = pipeline.decision_function([r["query"] for r in splits["dev"]])
    temperatures = np.linspace(0.5, 3, 26)
    temperature = float(
        min(
            temperatures,
            key=lambda t: log_loss(
                dev_targets, probabilities(scores, float(t)), labels=list(range(len(classes)))
            ),
        )
    )
    eval_targets = np.array([classes.index(r["label"]) for r in splits["eval"]])
    eval_scores = pipeline.decision_function([r["query"] for r in splits["eval"]])
    raw, calibrated = probabilities(eval_scores, 1), probabilities(eval_scores, temperature)
    before, after = reliability(raw, eval_targets), reliability(calibrated, eval_targets)
    threshold = 0.9
    selected = calibrated.max(axis=1) >= threshold
    report = {
        "scope": "coarse relation routing only; developer-authored development experiment",
        "independent_acceptance": False,
        "production_promotion": False,
        "predicate_authority": False,
        "seed": 42,
        "candidate_dev_macro_f1": candidate_scores,
        "selected_candidate": chosen,
        "candidate_selection_on": "dev only; eval never used for selection or calibration",
        "classes": classes,
        "split_counts": {name: len(values) for name, values in splits.items()},
        "split_policy": "family-disjoint; not independent acceptance",
        "dataset_source": "validated supplied JSONL"
        if dataset_file is not None
        else "developer-authored 6/2/2 template families per label",
        "temperature_fit_on": "dev",
        "temperature": temperature,
        "eval_before": before,
        "eval_after": after,
        "threshold": threshold,
        "coverage": float(selected.mean()),
        "selective_accuracy": float(
            (calibrated.argmax(axis=1)[selected] == eval_targets[selected]).mean()
        )
        if selected.any()
        else None,
        "confusion_matrix": confusion_matrix(
            eval_targets, calibrated.argmax(axis=1), labels=list(range(len(classes)))
        ).tolist(),
        "per_class": classification_report(
            eval_targets,
            calibrated.argmax(axis=1),
            labels=list(range(len(classes))),
            target_names=classes,
            output_dict=True,
            zero_division=0,
        ),
        "calibration_improved": after["brier"] < before["brier"] and after["ece"] < before["ece"],
        "packages": {name: importlib.metadata.version(name) for name in ("numpy", "scikit-learn")},
    }
    output.mkdir(parents=True)
    contents = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    (output / "scope.v1.jsonl").write_text(contents, encoding="utf-8", newline="\n")
    report["dataset_sha256"] = hashlib.sha256(contents.encode()).hexdigest()
    report["input_sha256"] = (
        hashlib.sha256(dataset_file.read_bytes()).hexdigest() if dataset_file else None
    )
    report["code_sha256"] = hashlib.sha256(
        Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    ).hexdigest()
    (output / "metrics.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dataset", type=Path)
    args = parser.parse_args()
    report = experiment(args.output, args.dataset)
    print(
        json.dumps(
            {
                key: report[key]
                for key in (
                    "split_counts",
                    "eval_before",
                    "eval_after",
                    "coverage",
                    "production_promotion",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
