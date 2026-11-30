"""Pure ASGI middlewares: request correlation, security headers, size caps, and rate limiting."""

import ipaddress
import json
import logging
import math
import re
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from heh_api.core.config import IPNetwork
from heh_api.core.logging import reset_request_id, set_request_id
from heh_api.schemas.errors import build_error_payload

_LOGGER = logging.getLogger(__name__)
_SAFE_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_EXEMPT_RATE_LIMIT_PATHS = frozenset({"/api/v1/health/live"})


class _PayloadTooLargeError(Exception):
    """Internal control-flow signal raised when streaming request body exceeds max_bytes."""


def resolve_safe_request_id(raw_header: bytes | None) -> str:
    """Accept clean caller request IDs or mint a fresh UUID hex string."""
    if raw_header is not None:
        decoded = raw_header.decode("ascii", errors="ignore").strip()
        if _SAFE_REQUEST_ID_PATTERN.match(decoded):
            return decoded
    return uuid.uuid4().hex


def _get_header(scope: Scope, target_name: bytes) -> bytes | None:
    target = target_name.lower()
    for key, value in scope.get("headers", []):
        if key.lower() == target:
            return bytes(value)
    return None


def _parse_ip(raw: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(raw.strip())
    except ValueError:
        return None


def _is_trusted_proxy(raw_ip: str, trusted_proxies: tuple[IPNetwork, ...]) -> bool:
    if not trusted_proxies:
        return False
    parsed = _parse_ip(raw_ip)
    if parsed is None:
        return False
    return any(parsed in net for net in trusted_proxies)


def resolve_client_ip(scope: Scope, trusted_proxies: tuple[IPNetwork, ...]) -> str:
    """Resolve client IP without trusting spoofable X-Forwarded-For headers from untrusted peers."""
    client = scope.get("client")
    peer_host = str(client[0]).strip() if client and len(client) >= 1 and client[0] else ""
    if not peer_host:
        return "unknown"

    if _is_trusted_proxy(peer_host, trusted_proxies):
        xff_raw = _get_header(scope, b"x-forwarded-for")
        if xff_raw is not None:
            hops = [
                hop.strip()
                for hop in xff_raw.decode("latin-1", errors="ignore").split(",")
                if hop.strip()
            ]
            # Walk right-to-left skipping configured trusted proxies to isolate true client peer
            for hop in reversed(hops):
                hop_ip = _parse_ip(hop)
                if hop_ip is None:
                    continue
                if not any(hop_ip in net for net in trusted_proxies):
                    return str(hop_ip)
        xri_raw = _get_header(scope, b"x-real-ip")
        if xri_raw is not None:
            xri_ip = _parse_ip(xri_raw.decode("latin-1", errors="ignore"))
            if xri_ip is not None:
                return str(xri_ip)
    return peer_host


def _resolve_scope_request_id(scope: Scope) -> str:
    state = scope.get("state")
    if isinstance(state, dict):
        bound = state.get("request_id")
        if isinstance(bound, str) and bound:
            return bound
    return resolve_safe_request_id(_get_header(scope, b"x-request-id"))


async def _send_json_error(
    send: Send,
    *,
    status_code: int,
    request_id: str,
    code: str,
    message: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    body = json.dumps(
        build_error_payload(request_id=request_id, code=code, message=message),
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json; charset=utf-8"),
        (b"content-length", str(len(body)).encode("ascii")),
        (b"x-request-id", request_id.encode("ascii")),
        (b"cache-control", b"no-store"),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    await send({"type": "http.response.start", "status": status_code, "headers": headers})
    await send({"type": "http.response.body", "body": body, "more_body": False})


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window limiter with bounded client tracking."""

    def __init__(
        self,
        *,
        max_requests: int,
        window_seconds: int,
        max_clients: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_requests = max_requests
        self._window_seconds = float(window_seconds)
        self._max_clients = max_clients
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str) -> tuple[bool, int, int]:
        """Return `(allowed, remaining, retry_after_seconds)` for the caller key."""
        now = self._clock()
        cutoff = now - self._window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self._max_clients:
                    self._evict_stale(cutoff)
                bucket = deque()
                self._buckets[key] = bucket
            else:
                # Re-insert for O(1) dict LRU order so stale inactive clients evict first
                self._buckets[key] = self._buckets.pop(key)

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                oldest = bucket[0]
                retry_after = max(1, math.ceil(self._window_seconds - (now - oldest)))
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, self._max_requests - len(bucket))
            reset_after = max(1, math.ceil(self._window_seconds))
            return True, remaining, reset_after

    def _evict_stale(self, cutoff: float) -> None:
        stale_keys = [
            client_key
            for client_key, entries in self._buckets.items()
            if not entries or entries[-1] <= cutoff
        ]
        for client_key in stale_keys:
            del self._buckets[client_key]
        while len(self._buckets) >= self._max_clients:
            oldest_key = next(iter(self._buckets))
            del self._buckets[oldest_key]


def security_headers(*, enable_hsts: bool) -> dict[str, str]:
    headers = {
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
        "referrer-policy": "no-referrer",
        "permissions-policy": "microphone=(), camera=(), geolocation=()",
        "cache-control": "no-store",
    }
    if enable_hsts:
        headers["strict-transport-security"] = "max-age=31536000; includeSubDomains"
    return headers


class SecurityHeadersMiddleware:
    """Attach baseline hardening response headers to all HTTP responses."""

    def __init__(self, app: ASGIApp, *, enable_hsts: bool = False) -> None:
        self.app = app
        self._enable_hsts = enable_hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                present = {key.lower() for key, _ in raw_headers}
                for name, value in security_headers(enable_hsts=self._enable_hsts).items():
                    if name.encode("ascii") not in present:
                        raw_headers.append((name.encode("ascii"), value.encode("ascii")))
                message["headers"] = raw_headers
            await send(message)

        await self.app(scope, receive, send_with_security_headers)


class RequestSizeLimitMiddleware:
    """Enforce a strict maximum byte limit across both Content-Length and streamed bodies."""

    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self.app = app
        self._max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = _resolve_scope_request_id(scope)
        content_length_raw = _get_header(scope, b"content-length")
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw.decode("ascii").strip())
            except (UnicodeDecodeError, ValueError):
                await _send_json_error(
                    send,
                    status_code=400,
                    request_id=request_id,
                    code="INVALID_CONTENT_LENGTH",
                    message="Geçersiz Content-Length başlığı.",
                )
                return
            if content_length < 0:
                await _send_json_error(
                    send,
                    status_code=400,
                    request_id=request_id,
                    code="INVALID_CONTENT_LENGTH",
                    message="Geçersiz Content-Length başlığı.",
                )
                return
            if content_length > self._max_bytes:
                await _send_json_error(
                    send,
                    status_code=413,
                    request_id=request_id,
                    code="PAYLOAD_TOO_LARGE",
                    message="İstek gövdesi izin verilen boyut sınırını aşıyor.",
                )
                return

        bytes_seen = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal bytes_seen
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                bytes_seen += len(chunk) if isinstance(chunk, bytes | bytearray) else 0
                if bytes_seen > self._max_bytes:
                    raise _PayloadTooLargeError()
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _PayloadTooLargeError:
            if not response_started:
                await _send_json_error(
                    send,
                    status_code=413,
                    request_id=request_id,
                    code="PAYLOAD_TOO_LARGE",
                    message="İstek gövdesi izin verilen boyut sınırını aşıyor.",
                )


class RateLimitMiddleware:
    """Enforce per-client sliding-window request rate limits with trusted-proxy IP resolution."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        enabled: bool,
        max_requests: int,
        window_seconds: int,
        trusted_proxies: tuple[IPNetwork, ...] = (),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.app = app
        self._enabled = enabled
        self._max_requests = max_requests
        self._trusted_proxies = trusted_proxies
        self._limiter = SlidingWindowRateLimiter(
            max_requests=max_requests,
            window_seconds=window_seconds,
            clock=clock,
        )

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._enabled or scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method", "GET")).upper()
        path = str(scope.get("path", "/"))
        if method == "OPTIONS" or path in _EXEMPT_RATE_LIMIT_PATHS:
            await self.app(scope, receive, send)
            return

        client_ip = resolve_client_ip(scope, self._trusted_proxies)
        allowed, remaining, retry_or_reset = self._limiter.check(client_ip)
        request_id = _resolve_scope_request_id(scope)

        if not allowed:
            await _send_json_error(
                send,
                status_code=429,
                request_id=request_id,
                code="RATE_LIMIT_EXCEEDED",
                message="Çok fazla istek gönderildi; lütfen kısa süre sonra tekrar dene.",
                extra_headers=[
                    (b"retry-after", str(retry_or_reset).encode("ascii")),
                    (b"x-ratelimit-limit", str(self._max_requests).encode("ascii")),
                    (b"x-ratelimit-remaining", b"0"),
                ],
            )
            return

        async def send_with_rate_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                raw_headers.extend(
                    [
                        (b"x-ratelimit-limit", str(self._max_requests).encode("ascii")),
                        (b"x-ratelimit-remaining", str(remaining).encode("ascii")),
                        (b"x-ratelimit-reset", str(retry_or_reset).encode("ascii")),
                    ]
                )
                message["headers"] = raw_headers
            await send(message)

        await self.app(scope, receive, send_with_rate_headers)


class RequestContextMiddleware:
    """Correlate HTTP requests with `X-Request-ID` across 200, 413, 422, 429, and 500 responses."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Bind `request_id` for HTTP scopes and emit path-only redacted timing logs."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        header_value: bytes | None = None
        for key, value in scope.get("headers", []):
            if key.lower() == b"x-request-id":
                header_value = value
                break

        request_id = resolve_safe_request_id(header_value)
        state = scope.setdefault("state", {})
        if isinstance(state, dict):
            state["request_id"] = request_id
        token = set_request_id(request_id)
        started_at = time.perf_counter()
        status_code = 500
        method = str(scope.get("method", "GET"))

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                filtered = [(k, v) for k, v in raw_headers if k.lower() != b"x-request-id"]
                filtered.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = filtered
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
            route = getattr(scope.get("route"), "path", None)
            path = route if isinstance(route, str) else "[unmatched]"
            _LOGGER.info(
                "http_request_completed",
                extra={
                    "event": "http_request_completed",
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                },
            )
            reset_request_id(token)
