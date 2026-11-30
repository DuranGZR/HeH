"""Documented HEH environment values must reach the actual HTTP server."""

from typing import Any

import pytest
import uvicorn

from heh_api import __main__ as entrypoint
from heh_api.core.config import Settings


def test_server_uses_validated_settings_and_one_forwarded_header_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(_env_file=None, api_host="127.0.0.2", api_port=8765, log_level="WARNING")
    monkeypatch.setattr(entrypoint, "get_settings", lambda: settings)
    calls: list[tuple[str, dict[str, Any]]] = []

    def run(app: str, **kwargs: Any) -> None:
        calls.append((app, kwargs))

    monkeypatch.setattr(uvicorn, "run", run)
    entrypoint.main()
    assert calls == [
        (
            "heh_api.main:app",
            {
                "host": "127.0.0.2",
                "port": 8765,
                "log_level": "warning",
                "server_header": False,
                "proxy_headers": False,
                "access_log": False,
            },
        )
    ]
