"""Pytest configuration and offline network/environment isolation guards."""

import socket
from collections.abc import Iterator
from datetime import UTC, datetime, tzinfo
from typing import Any

import pytest

from heh_api.core.config import get_settings
from heh_api.domain import verification

_ALLOWED_LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


@pytest.fixture(autouse=True)
def fixed_mapping_test_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fix the evidence clock; expiry tests can still pass explicit future dates."""

    class EvidenceClock(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> "EvidenceClock":
            return cls(2026, 11, 25, 12, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(verification, "datetime", EvidenceClock)


def _extract_host(address: Any) -> str | None:
    if isinstance(address, tuple) and len(address) >= 1 and isinstance(address[0], str):
        return address[0]
    return None


@pytest.fixture(autouse=True)
def isolate_external_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Block outbound network sockets in unit/offline tests."""
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex

    def guarded_connect(sock: socket.socket, address: Any) -> Any:
        host = _extract_host(address)
        if host is not None and host not in _ALLOWED_LOCAL_HOSTS:
            raise RuntimeError(f"Outbound network access is forbidden in tests: {host}")
        return original_connect(sock, address)

    def guarded_connect_ex(sock: socket.socket, address: Any) -> int:
        host = _extract_host(address)
        if host is not None and host not in _ALLOWED_LOCAL_HOSTS:
            raise RuntimeError(f"Outbound network access is forbidden in tests: {host}")
        return original_connect_ex(sock, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    yield


@pytest.fixture(autouse=True)
def isolate_offline_db_settings(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Prevent local .env DB settings from affecting non-integration unit tests."""
    if request.node.get_closest_marker("integration") is None:
        monkeypatch.setenv("HEH_DATABASE_URL", "")
        monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
