"""Real asymmetric JWT signatures, pinned authority, safe guest defaults and retention inputs."""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from heh_api.core.auth import IdentityVerifier
from heh_api.core.config import Settings
from heh_api.main import create_app


@pytest.fixture
def signing(monkeypatch: pytest.MonkeyPatch) -> tuple[IdentityVerifier, Any, dict[str, Any]]:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    public.update(kid="unit-key", alg="RS256", use="sig")
    verifier = IdentityVerifier("https://project.supabase.co")
    monkeypatch.setattr(verifier.keys, "fetch_data", lambda: {"keys": [public]})
    now = int(datetime.now(UTC).timestamp())
    claims = {
        "sub": str(uuid.uuid4()),
        "iss": verifier.issuer,
        "aud": "authenticated",
        "role": "authenticated",
        "iat": now,
        "exp": now + 3600,
    }
    return verifier, private, claims


def test_valid_real_rsa_signature_ignores_token_supplied_jku(signing: tuple[Any, ...]) -> None:
    verifier, key, claims = signing
    token = jwt.encode(
        claims, key, algorithm="RS256", headers={"kid": "unit-key", "jku": "https://evil.test/keys"}
    )
    assert verifier.verify(token) == claims["sub"]
    assert verifier.keys.uri == "https://project.supabase.co/auth/v1/.well-known/jwks.json"


@pytest.mark.parametrize(
    "changes",
    [
        {"aud": "other"},
        {"iss": "https://evil.test"},
        {"exp": 1},
        {"iat": 9999999999},
        {"sub": "not-a-uuid"},
        {"role": "service_role"},
        {"role": "anon"},
        {"is_anonymous": True},
        {"iat": 1, "exp": 9999999999},
    ],
)
def test_claim_boundaries(signing: tuple[Any, ...], changes: dict[str, Any]) -> None:
    verifier, key, claims = signing
    with pytest.raises(HTTPException) as failure:
        verifier.verify(
            jwt.encode(claims | changes, key, algorithm="RS256", headers={"kid": "unit-key"})
        )
    assert failure.value.status_code == 401


@pytest.mark.parametrize("missing", ["sub", "iss", "aud", "exp", "iat"])
def test_required_claims(signing: tuple[Any, ...], missing: str) -> None:
    verifier, key, claims = signing
    claims.pop(missing)
    with pytest.raises(HTTPException):
        verifier.verify(jwt.encode(claims, key, algorithm="RS256", headers={"kid": "unit-key"}))


def test_forged_signature_and_symmetric_confusion(signing: tuple[Any, ...]) -> None:
    verifier, _, claims = signing
    for token in [
        jwt.encode(
            claims,
            "unit-test-key-that-is-at-least-32-bytes",
            algorithm="HS256",
            headers={"kid": "unit-key"},
        ),
        "bad",
        "x" * 9000,
    ]:
        with pytest.raises(HTTPException):
            verifier.verify(token)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(HTTPException):
        verifier.verify(jwt.encode(claims, other, algorithm="RS256", headers={"kid": "unit-key"}))


def test_real_ec_signature(monkeypatch: pytest.MonkeyPatch, signing: tuple[Any, ...]) -> None:
    verifier, _, claims = signing
    private = ec.generate_private_key(ec.SECP256R1())
    public = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(private.public_key()))
    public.update(kid="ec-key", alg="ES256", use="sig")
    monkeypatch.setattr(verifier.keys, "fetch_data", lambda: {"keys": [public]})
    assert (
        verifier.verify(jwt.encode(claims, private, algorithm="ES256", headers={"kid": "ec-key"}))
        == claims["sub"]
    )


def test_optional_config_guards_and_guest_remains_open() -> None:
    with pytest.raises(ValidationError, match="Account sync requires"):
        Settings(_env_file=None, enable_account_sync=True)
    with pytest.raises(ValidationError, match="canonical HTTPS"):
        Settings(_env_file=None, supabase_url="https://project.supabase.co@evil.test")
    client = TestClient(create_app(Settings(_env_file=None, env="test")))
    assert client.get("/api/v1/account/status").json() == {"available": False}
    assert client.get("/api/v1/account").status_code == 401
    assert (
        client.post(
            "/api/v1/search/parse",
            json={"text": "siyah mont"},
            headers={"Authorization": "Bearer invalid"},
        ).status_code
        == 200
    )


def test_cloud_input_retention_and_owner_injection() -> None:
    from heh_api.infrastructure.nlp.rules.adapter import RuleBasedQueryUnderstandingAdapter
    from heh_api.schemas.account import CloudSearchInput

    payload = {
        "client_id": "test-1",
        "intent": RuleBasedQueryUnderstandingAdapter()
        .parse("siyah mont")
        .intent.model_dump(mode="json"),
        "mapping_version": "v1",
        "created_at": datetime.now(UTC),
    }
    assert CloudSearchInput.model_validate(payload)
    changes: list[dict[str, Any]] = [
        {"owner_user_id": str(uuid.uuid4())},
        {"created_at": datetime.now(UTC) - timedelta(days=31)},
        {"created_at": datetime.now(UTC) + timedelta(days=1)},
        {"created_at": datetime.now(UTC).replace(tzinfo=None)},
    ]
    for changed in changes:
        with pytest.raises(ValidationError):
            CloudSearchInput.model_validate(payload | changed)


def test_admin_secret_is_hidden() -> None:
    secret = uuid.uuid4().hex + uuid.uuid4().hex
    settings = Settings(_env_file=None, supabase_service_role_key=SecretStr(secret))
    assert secret not in str(settings)


@pytest.mark.parametrize("value", [False, 1, "true", None])
def test_erasure_requires_actual_json_true(value: object) -> None:
    from heh_api.schemas.account import DeleteAccountInput

    with pytest.raises(ValidationError):
        DeleteAccountInput.model_validate({"confirm": value})


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (200, {}, True),
        (204, {}, True),
        (404, {"code": "user_not_found"}, True),
        (404, {}, False),
        (401, {}, False),
        (500, {}, False),
    ],
)
def test_identity_delete_never_treats_an_arbitrary_404_as_erased(
    status: int, body: dict[str, Any], expected: bool
) -> None:
    import httpx

    from heh_api.application.accounts import create_account_services

    services = create_account_services(
        Settings(
            _env_file=None,
            enable_account_sync=True,
            database_url="postgresql://heh:unit@127.0.0.1:59999/heh_test_unreachable",
            supabase_url="https://project.supabase.co",
            supabase_service_role_key=SecretStr(uuid.uuid4().hex),
        )
    )
    assert services is not None
    services.admin.close()
    services.admin = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(status, json=body))
    )
    try:
        assert services.delete_identity(str(uuid.uuid4())) is expected
    finally:
        services.close()


def test_configured_accounts_cannot_make_guest_search_touch_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            enable_account_sync=True,
            database_url="postgresql://heh:unit@127.0.0.1:59999/heh_test_unreachable",
            supabase_url="https://project.supabase.co",
            supabase_service_role_key=SecretStr(uuid.uuid4().hex),
        )
    )

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Guest hot path attempted account I/O")

    monkeypatch.setattr(app.state.account_services.engine, "connect", forbidden)
    monkeypatch.setattr(app.state.account_services.verifier, "verify", forbidden)
    with TestClient(app) as client:
        parsed = client.post("/api/v1/search/parse", json={"text": "siyah mont"})
        assert parsed.status_code == 200
        assert (
            client.post(
                "/api/v1/search/resolve", json={"intent": parsed.json()["intent"]}
            ).status_code
            == 200
        )
