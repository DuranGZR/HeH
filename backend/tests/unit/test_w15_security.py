"""Privacy regressions across real routing, failures and authentication boundaries."""

import json
import logging
import re
from pathlib import Path

import pytest
import yaml
from fastapi import HTTPException
from fastapi.testclient import TestClient

from heh_api.core.config import Settings
from heh_api.core.logging import JsonRedactingFormatter
from heh_api.main import create_app


def test_request_logs_contain_route_templates_never_client_paths_or_parameters(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(Settings(_env_file=None, env="test"))

    @app.get("/test-records/{record_id}")
    def record(record_id: str) -> dict[str, bool]:
        return {"present": bool(record_id)}

    marker = "private-client-content"
    with TestClient(app) as client, caplog.at_level(logging.INFO, logger="heh_api"):
        assert client.get(f"/missing/{marker}?code={marker}").status_code == 404
        assert client.get(f"/test-records/{marker}?token={marker}").status_code == 200
        assert client.post("/api/v1/search/parse", json={"text": "siyah mont"}).status_code == 200
    records = [r for r in caplog.records if r.getMessage() == "http_request_completed"]
    rendered = [json.loads(JsonRedactingFormatter().format(r)) for r in records]
    assert {r["path"] for r in rendered} == {
        "[unmatched]",
        "/test-records/{record_id}",
        "/search/parse",
    }
    assert marker not in json.dumps(rendered)
    assert "siyah mont" not in json.dumps(rendered)


def test_auth_challenge_and_500_hardening_survive_exception_envelopes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(Settings(_env_file=None, env="staging", rate_limit_enabled=False))

    @app.get("/test-failure")
    def failure() -> None:
        raise RuntimeError("private-query-and-credential")

    @app.get("/test-retry")
    def retry() -> None:
        raise HTTPException(429, "Retry later", headers={"Retry-After": "12"})

    with TestClient(app, raise_server_exceptions=False) as client:
        unauthorized = client.get("/api/v1/account")
        assert unauthorized.status_code == 401
        assert unauthorized.headers["www-authenticate"] == "Bearer"
        assert client.get("/test-retry").headers["retry-after"] == "12"
        with caplog.at_level(logging.INFO, logger="heh_api"):
            failed = client.get("/test-failure")
        assert failed.status_code == 500
        assert failed.headers["cache-control"] == "no-store"
        assert failed.headers["x-content-type-options"] == "nosniff"
        assert "max-age=" in failed.headers["strict-transport-security"]
        assert "private-query-and-credential" not in failed.text
        assert "private-query-and-credential" not in caplog.text


def test_workflows_keep_untrusted_code_away_from_write_tokens_and_deploy_secrets() -> None:
    root = Path(__file__).resolve().parents[3]
    for path in (root / ".github/workflows").glob("*.yml"):
        content = path.read_text(encoding="utf-8")
        # BaseLoader constructs strings/collections only and preserves YAML's `on` key.
        workflow = yaml.load(content, Loader=yaml.BaseLoader)  # noqa: S506
        assert workflow["permissions"] == {"contents": "read"}, path.name
        assert "pull_request_target" not in workflow["on"], path.name
        assert "secrets." not in content, path.name
        for job in workflow["jobs"].values():
            assert "permissions" not in job, path.name
            for step in job.get("steps", []):
                if "uses" in step:
                    assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"]), path.name
                    if step["uses"].startswith("actions/checkout@"):
                        assert step["with"]["persist-credentials"] == "false", path.name
