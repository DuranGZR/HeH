"""Configuration and Git rules must fail safely before a deployment can start."""

import shutil
import subprocess
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from heh_api.core.config import Settings

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize(
    "origin",
    [
        "null",
        "https://api.example.com/path",
        "https://u:p@api.example.com",
        "https://api.example.com?q=1",
        "https://api.example.com/#x",
        "https://api.example.com:bad",
    ],
)
def test_rejects_non_origin_cors_values(origin: str) -> None:
    with pytest.raises(ValidationError, match="CORS entries"):
        Settings(_env_file=None, cors_allowed_origins=[origin])


@pytest.mark.parametrize("flag", ["enable_ml_reranker", "enable_redirect_telemetry"])
def test_rejects_flags_for_unimplemented_features(flag: str) -> None:
    with pytest.raises(ValidationError, match="not implemented"):
        Settings.model_validate(
            {"env": "production", "secret_key": SecretStr("x" * 32), flag: True}
        )


def test_git_rules_keep_examples_and_exclude_private_runtime_files() -> None:
    private = [
        "backend/.env",
        "frontend/.env.local",
        "infrastructure/.env.staging",
        "frontend/heh_local.db",
        "frontend/heh_local.db-wal",
        "frontend/build.ipa",
        "ml/artifacts/model.onnx",
        "infrastructure/backups/staging.dump",
        "private-database.backup",
        "docs/review.md",
        "data/annotations/rows.jsonl",
        "evidence/private.png",
        "AGENTS.md",
        "frontend/AGENTS.md",
        "HEH_MASTER_PLAN_V2_NLP.txt",
        "frontend/credentials.json",
    ]
    public = [
        "backend/.env.example",
        "frontend/.env.example",
        "infrastructure/.env.staging.example",
    ]
    git = shutil.which("git")
    assert git is not None
    result = subprocess.run(  # noqa: S603 -- resolved Git executable and fixed probe paths
        [git, "check-ignore", "--no-index", "--stdin", "-z"],
        input=("\0".join(private + public) + "\0").encode(),
        capture_output=True,
        cwd=ROOT,
        check=False,
    )
    assert result.returncode == 0
    assert set(result.stdout.decode().rstrip("\0").split("\0")) == set(private)
    assert all((ROOT / path).is_file() for path in public)
