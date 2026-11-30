"""W14 real PostgreSQL HTTP gate; provider transport is isolated, JWT signatures are real."""

import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from heh_api.application.accounts import subject_tag
from heh_api.core.config import Settings
from heh_api.infrastructure.models import (
    PrivacyDeletionRequestRow,
    RevokedIdentityRow,
    SavedSearchRow,
    UserPreferenceRow,
    UserRow,
)
from heh_api.main import create_app

pytestmark = pytest.mark.integration


@pytest.fixture
def account_api(monkeypatch: pytest.MonkeyPatch) -> Any:
    settings = Settings(
        _env_file=None,
        env="test",
        enable_account_sync=True,
        database_url=os.environ["HEH_DATABASE_URL"],
        supabase_url="https://project.supabase.co",
        supabase_service_role_key=SecretStr("unit-test-server-secret-at-least-32-characters"),
    )
    app = create_app(settings)
    services = app.state.account_services
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    public.update(kid="integration-key", alg="RS256", use="sig")
    monkeypatch.setattr(services.verifier.keys, "fetch_data", lambda: {"keys": [public]})
    state: dict[str, Any] = {"status": 200, "provider_calls": []}

    def provider(request: httpx.Request) -> httpx.Response:
        state["provider_calls"].append(request)
        return httpx.Response(
            state["status"],
            json={"code": "user_not_found"} if state["status"] == 404 else {"safe": True},
        )

    services.admin.close()
    services.admin = httpx.Client(transport=httpx.MockTransport(provider))
    subjects = [str(uuid.uuid4()), str(uuid.uuid4())]
    now = int(datetime.now(UTC).timestamp())
    headers = [
        {
            "Authorization": "Bearer "
            + jwt.encode(
                {
                    "sub": sub,
                    "iss": services.verifier.issuer,
                    "aud": "authenticated",
                    "role": "authenticated",
                    "iat": now,
                    "exp": now + 3600,
                },
                private,
                algorithm="RS256",
                headers={"kid": "integration-key"},
            )
        }
        for sub in subjects
    ]
    with TestClient(app) as client:
        parsed = client.post("/api/v1/search/parse", json={"text": "Mavi siyah erkek mont"}).json()
        payload = {
            "client_id": "shared-client-key",
            "intent": parsed["intent"],
            "mapping_version": parsed["resolution"]["mapping_version"],
            "created_at": datetime.now(UTC).isoformat(),
        }
        yield client, headers, payload, services, subjects, state
        with Session(services.engine) as session:
            session.execute(delete(UserRow).where(UserRow.auth_provider_sub.in_(subjects)))
            session.execute(
                delete(RevokedIdentityRow).where(
                    RevokedIdentityRow.subject_sha256.in_([subject_tag(s) for s in subjects])
                )
            )
            session.commit()


def consent(client: TestClient, headers: dict[str, str]) -> None:
    assert (
        client.patch(
            "/api/v1/account/preferences", json={"history_sync_enabled": True}, headers=headers
        ).status_code
        == 200
    )


def test_owner_isolation_explicit_consent_idempotent_retry_and_export(account_api: Any) -> None:
    client, (alice, bob), payload, services, _, _ = account_api
    assert client.post("/api/v1/history", json=payload, headers=alice).status_code == 403
    consent(client, alice)
    with ThreadPoolExecutor(max_workers=3) as pool:
        replies = list(
            pool.map(
                lambda _: client.post("/api/v1/history", json=payload, headers=alice), range(3)
            )
        )
    assert [r.status_code for r in replies] == [200, 200, 200]
    record_id = replies[0].json()["id"]
    assert all(r.json()["id"] == record_id for r in replies)
    assert client.get("/api/v1/history", headers=bob).json()["items"] == []
    assert client.delete(f"/api/v1/history/{record_id}", headers=bob).status_code == 404
    assert (
        client.post(
            "/api/v1/history", json=payload | {"mapping_version": "different"}, headers=alice
        ).status_code
        == 409
    )
    consent(client, bob)
    other = client.post("/api/v1/history", json=payload, headers=bob)
    assert other.status_code == 200 and other.json()["id"] != record_id
    exported = client.get("/api/v1/account/export", headers=alice)
    assert exported.status_code == 200 and exported.headers["cache-control"] == "no-store"
    assert [r["id"] for r in exported.json()["history"]] == [record_id]
    assert "access_token" not in exported.text and "refresh_token" not in exported.text
    assert (
        client.patch(
            "/api/v1/account/preferences", json={"history_sync_enabled": False}, headers=alice
        ).status_code
        == 200
    )
    assert client.get("/api/v1/history", headers=alice).json()["items"] == []
    assert len(client.get("/api/v1/history", headers=bob).json()["items"]) == 1
    with Session(services.engine) as session:
        assert session.scalar(select(func.count()).select_from(SavedSearchRow)) is not None


def test_erase_retry_cascade_and_old_token_cannot_recreate_account(account_api: Any) -> None:
    client, (alice, _), payload, services, subjects, state = account_api
    consent(client, alice)
    assert client.post("/api/v1/history", json=payload, headers=alice).status_code == 200
    assert (
        client.post("/api/v1/account/deletion", json={"confirm": False}, headers=alice).status_code
        == 422
    )
    state["status"] = 500
    pending = client.post("/api/v1/account/deletion", json={"confirm": True}, headers=alice)
    assert pending.status_code == 202 and pending.json()["status"] == "pending"
    assert client.get("/api/v1/history", headers=alice).status_code == 410
    assert client.post("/api/v1/history", json=payload, headers=alice).status_code == 410
    profile = client.get("/api/v1/account", headers=alice).json()
    assert profile["deletion_pending"]
    owner_id = uuid.UUID(profile["id"])
    with Session(services.engine) as session:
        assert (
            session.scalar(
                select(func.count())
                .select_from(SavedSearchRow)
                .where(SavedSearchRow.user_id == owner_id)
            )
            == 0
        )
        assert session.get(UserPreferenceRow, owner_id) is None
    state["status"] = 404  # Provider already deleted is a successful retry.
    completed = client.post("/api/v1/account/deletion", json={"confirm": True}, headers=alice)
    assert completed.status_code == 200 and completed.json()["status"] == "completed"
    assert client.get("/api/v1/account", headers=alice).status_code == 401
    with Session(services.engine) as session:
        assert session.get(UserRow, owner_id) is None
        assert (
            session.scalar(
                select(func.count())
                .select_from(PrivacyDeletionRequestRow)
                .where(PrivacyDeletionRequestRow.user_id == owner_id)
            )
            == 0
        )
        marker = session.get(RevokedIdentityRow, subject_tag(subjects[0]))
        assert marker and 0 < (marker.expires_at - datetime.now(UTC)).total_seconds() <= 3620
    assert all(
        r.method == "DELETE" and r.url.path.endswith(subjects[0]) for r in state["provider_calls"]
    )


def test_maintenance_removes_expired_data_and_retries_pending_erasure(account_api: Any) -> None:
    from heh_api.services.account_maintenance import maintain_accounts

    client, (alice, bob), payload, services, subjects, state = account_api
    consent(client, alice)
    saved = client.post("/api/v1/history", json=payload, headers=alice).json()
    with Session(services.engine) as session:
        row = session.get(SavedSearchRow, uuid.UUID(saved["id"]))
        assert row is not None
        row.created_at = datetime.now(UTC) - timedelta(days=31)
        session.add(
            RevokedIdentityRow(
                subject_sha256="a" * 64, expires_at=datetime.now(UTC) - timedelta(seconds=1)
            )
        )
        session.commit()
    state["status"] = 500
    assert (
        client.post("/api/v1/account/deletion", json={"confirm": True}, headers=bob).status_code
        == 202
    )
    state["status"] = 200
    report = maintain_accounts(services)
    assert report["deletions_completed"] == 1
    with Session(services.engine) as session:
        assert session.get(SavedSearchRow, uuid.UUID(saved["id"])) is None
        assert session.get(RevokedIdentityRow, "a" * 64) is None
        assert (
            session.scalar(select(UserRow).where(UserRow.auth_provider_sub == subjects[1])) is None
        )


def test_direct_client_database_role_cannot_bypass_private_api(account_api: Any) -> None:
    client, (alice, _), payload, services, _, _ = account_api
    consent(client, alice)
    assert client.post("/api/v1/history", json=payload, headers=alice).status_code == 200
    with Session(services.engine) as session:
        assert (session.scalar(select(func.count()).select_from(SavedSearchRow)) or 0) > 0
        enabled: list[str] = list(
            session.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND rowsecurity")
            )
            .scalars()
            .all()
        )
        assert {
            "users",
            "saved_searches",
            "user_preferences",
            "privacy_deletion_requests",
            "revoked_identities",
        }.issubset(enabled)
        session.execute(text("CREATE ROLE heh_w14_anon_audit NOLOGIN NOSUPERUSER NOBYPASSRLS"))
        session.execute(text("GRANT USAGE ON SCHEMA public TO heh_w14_anon_audit"))
        session.execute(text("GRANT SELECT ON users, saved_searches TO heh_w14_anon_audit"))
        session.execute(text("SET LOCAL ROLE heh_w14_anon_audit"))
        assert session.scalar(select(func.count()).select_from(UserRow)) == 0
        assert session.scalar(select(func.count()).select_from(SavedSearchRow)) == 0
        session.rollback()  # Also removes this transaction's audit role and grants.
