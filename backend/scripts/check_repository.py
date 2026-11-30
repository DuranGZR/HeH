"""Guard the Git publication boundary; never remove files or rewrite repository history."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ("backend/.env.example", "frontend/.env.example", "infrastructure/.env.staging.example")


def private_path(path: str) -> bool:
    parts = Path(path).parts
    name = parts[-1]
    return (
        parts[0] in {"docs", "data", "evidence", "security-evidence"}
        or name == "AGENTS.md"
        or name.startswith("HEH_MASTER_PLAN")
        or (name.startswith(".env") and not name.endswith(".example"))
        or name.endswith(
            (
                ".dump",
                ".backup",
                ".apk",
                ".aab",
                ".ipa",
                ".sqlite",
                ".sqlite3",
                ".jks",
                ".keystore",
                ".p12",
                ".p8",
                ".mobileprovision",
            )
        )
        or name == "credentials.json"
    )


def check() -> dict[str, int | str]:
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("Git is required to verify the publication boundary")
    output = subprocess.check_output(  # noqa: S603 -- fixed Git arguments, no shell
        [git, "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    )
    paths = set(output.decode("utf-8").strip("\0").split("\0"))
    invalid = [path for path in paths if path and private_path(path)]
    if invalid:
        raise ValueError("Private paths are publishable: " + ", ".join(sorted(invalid)))
    if any(path not in paths or not (ROOT / path).is_file() for path in EXAMPLES):
        raise ValueError("All three public env examples must be present and versionable")
    return {
        "publication_boundary": "PASS",
        "publishable_files": len(paths),
        "env_examples": len(EXAMPLES),
    }


if __name__ == "__main__":
    print(check())
