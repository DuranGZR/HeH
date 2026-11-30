"""S10 security, privacy, abuse-hardening, and staging configuration tests."""

import logging
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from heh_api.core.config import Settings
from heh_api.core.logging import JsonRedactingFormatter
from heh_api.core.middleware import (
    RateLimitMiddleware,
    RequestSizeLimitMiddleware,
    SlidingWindowRateLimiter,
)
from heh_api.main import create_app

_REPO_ROOT = Path(__file__).resolve().parents[3]


class _FakeClock:
    def __init__(self, initial: float = 100.0) -> None:
        self.now = initial

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


async def _collect_asgi_response(
    app: Any,
    *,
    method: str = "POST",
    path: str = "/api/v1/search/parse",
    headers: list[tuple[bytes, bytes]] | None = None,
    client: tuple[str, int] = ("127.0.0.1", 50000),
    chunks: tuple[bytes, ...] = (b"",),
) -> tuple[int, dict[str, str], bytes]:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers or [],
        "client": client,
        "scheme": "http",
        "server": ("testserver", 80),
    }
    chunk_iter = iter(chunks)
    status_code = 0
    response_headers: dict[str, str] = {}
    body_parts: list[bytes] = []

    async def receive() -> dict[str, Any]:
        try:
            body = next(chunk_iter)
            return {"type": "http.request", "body": body, "more_body": True}
        except StopIteration:
            return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = int(message["status"])
            for raw_k, raw_v in message.get("headers", []):
                response_headers[bytes(raw_k).decode("latin-1").lower()] = bytes(raw_v).decode(
                    "latin-1"
                )
        elif message["type"] == "http.response.body":
            body_parts.append(bytes(message.get("body", b"")))

    await app(scope, receive, send)
    return status_code, response_headers, b"".join(body_parts)


def test_request_size_limit_returns_413_without_logging_payload(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Reject oversized HTTP payloads cleanly with 413 ApiErrorResponse and X-Request-ID."""
    client = TestClient(create_app(Settings(env="test", max_request_bytes=1024)))
    oversized_marker = "gizli-dev-sorgu-tasarimi"
    oversized_text = f"{oversized_marker} " + ("mont " * 300)

    with caplog.at_level(logging.INFO, logger="heh_api"):
        resp = client.post(
            "/api/v1/search/parse",
            headers={"X-Request-ID": "req-413-check"},
            json={"text": oversized_text},
        )

    assert resp.status_code == 413
    assert resp.headers["x-request-id"] == "req-413-check"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["cache-control"] == "no-store"

    err = resp.json()["error"]
    assert err["code"] == "PAYLOAD_TOO_LARGE"
    assert err["request_id"] == "req-413-check"
    assert oversized_marker not in resp.text

    formatter = JsonRedactingFormatter()
    formatted_logs = "\n".join(formatter.format(rec) for rec in caplog.records)
    assert "req-413-check" in formatted_logs
    assert oversized_marker not in formatted_logs


async def test_request_size_limit_blocks_streamed_chunked_bodies_without_content_length() -> None:
    """Enforce max_bytes even when Content-Length header is omitted in chunked transfers."""

    async def echo_body_app(scope: Any, receive: Any, send: Any) -> None:
        del scope
        while True:
            msg = await receive()
            if not msg.get("more_body", False):
                break
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok", "more_body": False})

    limited_app = RequestSizeLimitMiddleware(echo_body_app, max_bytes=32)

    ok_status, _, _ = await _collect_asgi_response(
        limited_app,
        chunks=(b"0123456789", b"abcdefgh"),
    )
    assert ok_status == 200

    status_413, headers_413, body_413 = await _collect_asgi_response(
        limited_app,
        headers=[(b"x-request-id", b"chunk-413")],
        chunks=(b"a" * 20, b"b" * 20),
    )
    assert status_413 == 413
    assert headers_413["x-request-id"] == "chunk-413"
    assert b"PAYLOAD_TOO_LARGE" in body_413

    status_400, _, body_400 = await _collect_asgi_response(
        limited_app,
        headers=[(b"content-length", b"not-a-number")],
    )
    assert status_400 == 400
    assert b"INVALID_CONTENT_LENGTH" in body_400


def test_rate_limiter_enforces_429_and_exempts_liveness_and_preflight() -> None:
    """Enforce 429 + Retry-After + ApiErrorResponse while keeping /health/live unthrottled."""
    app = create_app(
        Settings(
            env="development",
            rate_limit_enabled=True,
            rate_limit_requests=2,
            rate_limit_window_seconds=60,
        )
    )
    client = TestClient(app)

    r1 = client.get("/api/v1/search/capabilities", headers={"X-Request-ID": "rl-1"})
    assert r1.status_code == 200
    assert r1.headers["x-ratelimit-limit"] == "2"
    assert r1.headers["x-ratelimit-remaining"] == "1"

    r2 = client.get("/api/v1/search/capabilities", headers={"X-Request-ID": "rl-2"})
    assert r2.status_code == 200
    assert r2.headers["x-ratelimit-remaining"] == "0"

    r3 = client.post(
        "/api/v1/search/parse",
        headers={"X-Request-ID": "rl-3"},
        json={"text": "siyah erkek mont"},
    )
    assert r3.status_code == 429
    assert r3.headers["x-request-id"] == "rl-3"
    assert int(r3.headers["retry-after"]) >= 1
    assert r3.headers["x-ratelimit-remaining"] == "0"
    assert r3.headers["x-content-type-options"] == "nosniff"
    assert r3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert r3.json()["error"]["request_id"] == "rl-3"

    # Liveness probe and OPTIONS CORS preflight stay unthrottled
    live_resp = client.get("/api/v1/health/live")
    assert live_resp.status_code == 200
    options_resp = client.options(
        "/api/v1/search/parse",
        headers={
            "Origin": "http://localhost:8081",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert options_resp.status_code == 200


def test_sliding_window_rate_limiter_resets_and_bounds_client_memory() -> None:
    """Verify deterministic window reset and LRU/stale eviction under high client cardinality."""
    clock = _FakeClock(initial=1000.0)
    limiter = SlidingWindowRateLimiter(
        max_requests=2, window_seconds=10, max_clients=3, clock=clock
    )

    assert limiter.check("ip-a")[:2] == (True, 1)
    assert limiter.check("ip-a")[:2] == (True, 0)
    allowed, remaining, retry = limiter.check("ip-a")
    assert (allowed, remaining) == (False, 0)
    assert retry == 10

    clock.advance(10.1)
    assert limiter.check("ip-a")[:2] == (True, 1)

    # Eviction handles > max_clients cleanly without errors
    for idx in range(10):
        assert limiter.check(f"flood-{idx}")[0] is True


async def test_rate_limiter_prevents_xff_spoofing_and_honors_trusted_proxies() -> None:
    """Ignore spoofed X-Forwarded-For unless immediate peer matches configured trusted_proxies."""
    import ipaddress

    async def ok_app(scope: Any, receive: Any, send: Any) -> None:
        del scope, receive
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok", "more_body": False})

    clock = _FakeClock(initial=500.0)
    trusted = (ipaddress.ip_network("127.0.0.1/32"), ipaddress.ip_network("10.0.0.0/8"))
    rate_app = RateLimitMiddleware(
        ok_app,
        enabled=True,
        max_requests=1,
        window_seconds=60,
        trusted_proxies=trusted,
        clock=clock,
    )

    # Untrusted peer spoofing X-Forwarded-For still collides under its real TCP peer IP
    st1, _, _ = await _collect_asgi_response(
        rate_app,
        method="GET",
        path="/api/v1/search/capabilities",
        client=("198.51.100.20", 40001),
        headers=[(b"x-forwarded-for", b"203.0.113.10")],
    )
    st2, _, _ = await _collect_asgi_response(
        rate_app,
        method="GET",
        path="/api/v1/search/capabilities",
        client=("198.51.100.20", 40002),
        headers=[(b"x-forwarded-for", b"203.0.113.99")],
    )
    assert st1 == 200
    assert st2 == 429

    # Trusted proxy resolves right-most untrusted client hop cleanly across clients
    tr1, _, _ = await _collect_asgi_response(
        rate_app,
        method="GET",
        path="/api/v1/search/capabilities",
        client=("127.0.0.1", 40003),
        headers=[(b"x-forwarded-for", b"192.0.2.10, 10.2.0.5")],
    )
    tr2, _, _ = await _collect_asgi_response(
        rate_app,
        method="GET",
        path="/api/v1/search/capabilities",
        client=("127.0.0.1", 40004),
        headers=[(b"x-forwarded-for", b"192.0.2.11, 10.2.0.5")],
    )
    tr3_repeat, _, _ = await _collect_asgi_response(
        rate_app,
        method="GET",
        path="/api/v1/search/capabilities",
        client=("127.0.0.1", 40005),
        headers=[(b"x-forwarded-for", b"192.0.2.10, 10.2.0.5")],
    )
    assert tr1 == 200
    assert tr2 == 200
    assert tr3_repeat == 429


def test_validation_422_scrubs_raw_query_and_malformed_json_excerpts() -> None:
    """Verify 422 errors never echo raw user queries, secrets, or malformed JSON fragments."""
    client = TestClient(create_app(Settings(env="test")))
    sensitive = "SECRET_USER_TEXT_ABC123"

    resp_long = client.post(
        "/api/v1/search/parse",
        headers={"X-Request-ID": "val-long-422"},
        json={"text": f"{sensitive} " + ("kırmızı " * 60)},
    )
    assert resp_long.status_code == 422
    assert sensitive not in resp_long.text
    assert resp_long.json()["error"]["code"] == "VALIDATION_ERROR"

    resp_bad_json = client.post(
        "/api/v1/search/parse",
        headers={"Content-Type": "application/json", "X-Request-ID": "val-json-422"},
        content=f'{{"text": "{sensitive}"'.encode(),
    )
    assert resp_bad_json.status_code == 422
    assert sensitive not in resp_bad_json.text


def test_production_and_staging_security_headers_docs_and_config_guards(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Enforce production headers, disabled docs, HTTPS CORS, and strong secret rules."""
    prod_client = TestClient(create_app(Settings(env="production")))
    resp = prod_client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert resp.headers["referrer-policy"] == "no-referrer"
    assert resp.headers["cache-control"] == "no-store"
    assert "max-age=31536000" in resp.headers["strict-transport-security"]

    assert prod_client.get("/docs").status_code == 404
    assert prod_client.get("/redoc").status_code == 404

    with pytest.raises(ValidationError, match="https://"):
        Settings(env="production", cors_allowed_origins=["http://app.heh.example"])

    with pytest.raises(ValidationError, match="https://"):
        Settings(env="staging", cors_allowed_origins=["http://localhost:8081"])

    valid_staging = Settings(env="staging", cors_allowed_origins=["https://staging.heh.example"])
    assert valid_staging.resolved_cors_origins() == ["https://staging.heh.example"]
    assert valid_staging.is_rate_limit_enabled() is True

    with pytest.raises(ValidationError, match="Account sync requires"):
        Settings(env="production", enable_account_sync=True, secret_key=SecretStr("short"))

    # Comma-separated env parsing works via NoDecode without JSON quoting
    monkeypatch.setenv("HEH_TRUSTED_PROXIES", "127.0.0.1, 10.0.0.0/8")
    monkeypatch.setenv("HEH_CORS_ALLOWED_ORIGINS", "https://app.heh.example")
    env_settings = Settings(env="production")
    assert env_settings.trusted_proxies == ["127.0.0.1/32", "10.0.0.0/8"]
    assert env_settings.resolved_cors_origins() == ["https://app.heh.example"]

    with pytest.raises(ValidationError, match="Catch-all"):
        Settings(env="test", trusted_proxies=["0.0.0.0/0"])


def test_container_and_staging_files_enforce_non_root_and_env_hygiene() -> None:
    """Verify Dockerfile, dockerignore, and staging compose follow least-privilege hardening."""
    dockerfile = (_REPO_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    dockerignore = (_REPO_ROOT / "backend" / ".dockerignore").read_text(encoding="utf-8")
    staging_compose = (_REPO_ROOT / "infrastructure" / "docker-compose.staging.yml").read_text(
        encoding="utf-8"
    )

    assert "USER heh" in dockerfile
    assert "HEALTHCHECK" in dockerfile
    assert 'CMD ["python", "-m", "heh_api"]' in dockerfile
    assert ".env" in dockerignore
    assert "read_only: true" in staging_compose
    assert "no-new-privileges:true" in staging_compose
    assert "cap_drop:" in staging_compose
