import shutil
import subprocess
from pathlib import Path

import pytest
from scripts.check_repository import private_path


@pytest.mark.parametrize(
    "path",
    [
        "docs/quality/report.json",
        "data/a.jsonl",
        "evidence/a.png",
        "frontend/.env.production",
        "frontend/AGENTS.md",
        "HEH_MASTER_PLAN_V2_NLP.txt",
        "backup.dump",
        "frontend/credentials.json",
    ],
)
def test_private_paths_cannot_accidentally_reenter_a_commit(path: str) -> None:
    assert private_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "backend/.env.example",
        "frontend/.env.example",
        "infrastructure/.env.staging.example",
        "backend/src/heh_api/main.py",
        "tests/fixtures/provider-url-cases.v1.json",
    ],
)
def test_runtime_sources_examples_and_public_regression_fixtures_remain_publishable(
    path: str,
) -> None:
    assert not private_path(path)


def test_eas_upload_boundary_keeps_mobile_build_inputs_only() -> None:
    root = Path(__file__).resolve().parents[3]
    git = shutil.which("git")
    assert git is not None
    private = [
        "docs/a.md",
        "data/a.jsonl",
        "evidence/a.png",
        "AGENTS.md",
        "backend/src/heh_api/main.py",
        "ml/heh_nlp/train.py",
        "frontend/.env",
        "frontend/credentials.json",
        "frontend/tests/a.test.tsx",
    ]
    public = [
        "frontend/package.json",
        "frontend/pnpm-lock.yaml",
        "frontend/app.config.ts",
        "frontend/plugins/withHehAndroidWidgets.cjs",
        "frontend/widgets/HehQuickSearchWidget.tsx",
        "frontend/scripts/verify-release.cjs",
    ]
    result = subprocess.run(  # noqa: S603 -- fixed Git arguments and harmless path probes
        [
            git,
            "-c",
            f"core.excludesFile={root / '.easignore'}",
            "check-ignore",
            "--no-index",
            "--stdin",
            "-z",
        ],
        input=("\0".join(private + public) + "\0").encode(),
        capture_output=True,
        cwd=root,
        check=False,
    )
    assert set(result.stdout.decode().strip("\0").split("\0")) == set(private)
