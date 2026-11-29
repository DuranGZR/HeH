"""Load the development corpus with checked source hashes and disjoint split membership."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data/manifests/splits-v1.json"
TASKS = ("category", "intent", "ood")


def load_splits(manifest_path: Path = MANIFEST) -> tuple[dict, dict[str, list[dict]]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    repo = manifest_path.resolve().parents[2]
    if manifest.get("membership_lock_sha256") is not None:
        lock_bytes = (
            (repo / "data/manifests/split-membership-v1.json").read_bytes().replace(b"\r\n", b"\n")
        )
        if hashlib.sha256(lock_bytes).hexdigest() != manifest["membership_lock_sha256"]:
            raise ValueError("Membership lock hash mismatch")
        if json.loads(lock_bytes) != manifest["splits"]:
            raise ValueError("Split membership changed")
    records: dict[str, dict] = {}
    for source in manifest["source_files"]:
        path = (repo / source["path"]).resolve()
        if not path.is_relative_to(repo):
            raise ValueError("Dataset source must remain inside the repository")
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != source["sha256"]:
            raise ValueError(f"Dataset hash mismatch: {source['path']}")
        for line in raw.decode("utf-8").splitlines():
            record = json.loads(line)
            if record["id"] in records or not isinstance(record["query"], str):
                raise ValueError("Duplicate ID or invalid query in corpus")
            records[record["id"]] = record
    splits: dict[str, list[dict]] = {}
    used: set[str] = set()
    families: set[str] = set()
    for name in ("train", "dev", "test"):
        ids = manifest["splits"][name]
        if len(set(ids)) != len(ids) or used.intersection(ids):
            raise ValueError("Split ID overlap")
        selected = [records[rid] for rid in ids]
        group = {row["template_family"] for row in selected}
        if families.intersection(group):
            raise ValueError("Template family overlap")
        used.update(ids)
        families.update(group)
        splits[name] = selected
    if used != set(records):
        raise ValueError("Split does not cover the source corpus exactly")
    return manifest, splits


def target(record: dict, task: str) -> str:
    if task == "category":
        return record["category_key"] or "__unknown__"
    if task == "intent":
        return record["intent_type"]
    if task == "ood":
        return "ood" if record["is_ood"] else "in_domain"
    raise ValueError(f"Unknown task: {task}")
