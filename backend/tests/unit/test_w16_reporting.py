"""Use the actual Sentry envelope pipeline with an isolated in-memory transport."""

import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sentry_sdk.transport import Transport

from heh_api.core.config import Settings
from heh_api.core.error_reporting import private_event
from heh_api.main import create_app


def test_scrubber_drops_request_scopes_and_exception_text() -> None:
    marker = "private-user-query-and-access-token"
    event: Any = {
        "exception": {
            "values": [
                {
                    "type": "RuntimeError",
                    "value": marker,
                    "stacktrace": {"frames": [{"vars": {"token": marker}}]},
                }
            ]
        },
        "request": {"url": marker, "headers": {"Authorization": marker}},
        "user": {"email": marker},
        "contexts": {"private": marker},
        "breadcrumbs": [{"message": marker}],
        "extra": {"token": marker, "request_id": uuid.uuid4().hex},
        "tags": {"nlp_mode": "shadow", "email": marker},
    }
    cleaned = private_event(event, {})
    assert cleaned and marker not in json.dumps(cleaned)
    assert cleaned["tags"]["nlp_mode"] == "shadow"
    assert "stacktrace" not in json.dumps(cleaned)
    assert private_event({}, {}) is None


def test_real_exception_sends_one_sanitized_envelope_and_preserves_500(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    envelopes = []

    class RecordingTransport(Transport):
        def capture_envelope(self, envelope: Any) -> None:
            envelopes.append(envelope)

    from sentry_sdk import Client

    import heh_api.core.error_reporting as reporting

    original = Client
    monkeypatch.setattr(
        reporting, "Client", lambda **kwargs: original(**kwargs, transport=RecordingTransport)
    )
    app = create_app(
        Settings(_env_file=None, env="test", sentry_dsn=SecretStr("https://unit@example.invalid/1"))
    )
    marker = "private-query-and-password"

    @app.get("/test-alert")
    def broken() -> None:
        raise RuntimeError(marker)

    request_id = uuid.uuid4().hex
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get(
            "/test-alert", headers={"X-Request-ID": request_id, "Authorization": marker}
        )
        assert response.status_code == 500
        assert response.headers["x-request-id"] == request_id
    assert len(envelopes) == 1
    event = envelopes[0].get_event()
    assert event["extra"] == {"request_id": request_id}
    assert event["fingerprint"][0] == "heh-api"
    assert marker not in json.dumps(event)


@pytest.mark.parametrize(
    "dsn",
    [
        "http://unit@example.invalid/1",
        "https://unit:password@example.invalid/1",
        "https://example.invalid/1",
    ],
)
def test_reporting_configuration_fails_closed(dsn: str) -> None:
    with pytest.raises(ValidationError, match="HTTPS DSN"):
        Settings(_env_file=None, sentry_dsn=SecretStr(dsn))


def test_no_dsn_means_no_external_reporter() -> None:
    assert create_app(Settings(_env_file=None, env="test")).state.error_reporter is None
