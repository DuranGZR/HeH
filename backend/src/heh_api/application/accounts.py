"""Transactional owner isolation, explicit consent, bounded cloud retention and erasure."""

import hashlib
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, cast

import httpx
from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, create_engine, delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from heh_api.core.auth import MAX_ACCESS_TOKEN_SECONDS, IdentityVerifier
from heh_api.core.config import Settings
from heh_api.domain.search_intent import SearchIntentV2
from heh_api.infrastructure.db import to_sqlalchemy_postgres_dsn
from heh_api.infrastructure.models import (
    PrivacyDeletionRequestRow,
    RevokedIdentityRow,
    SavedSearchRow,
    UserPreferenceRow,
    UserRow,
)
from heh_api.schemas.account import AccountProfile, CloudSearch


@dataclass
class AccountServices:
    engine: Engine
    verifier: IdentityVerifier
    admin: httpx.Client
    project_url: str

    def delete_identity(self, subject: str) -> bool:
        try:
            response = self.admin.request(
                "DELETE",
                f"{self.project_url}/auth/v1/admin/users/{uuid.UUID(subject)}",
                json={"should_soft_delete": False},
            )
            if response.status_code in {200, 204}:
                return True
            return response.status_code == 404 and response.json().get("code") == "user_not_found"
        except (httpx.HTTPError, ValueError, AttributeError):
            return False

    def close(self) -> None:
        self.admin.close()
        self.engine.dispose()


def create_account_services(settings: Settings) -> AccountServices | None:
    if not settings.enable_account_sync:
        return None
    if (
        not settings.database_url
        or not settings.supabase_url
        or not settings.supabase_service_role_key
    ):
        raise ValueError("Account configuration missing")
    key = settings.supabase_service_role_key.get_secret_value()
    return AccountServices(
        engine=create_engine(
            to_sqlalchemy_postgres_dsn(settings.database_url.get_secret_value()),
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            connect_args={"connect_timeout": 3, "options": "-c statement_timeout=5000"},
        ),
        verifier=IdentityVerifier(settings.supabase_url),
        admin=httpx.Client(
            timeout=3,
            follow_redirects=False,
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
        ),
        project_url=settings.supabase_url,
    )


def subject_tag(subject: str) -> str:
    return hashlib.sha256(subject.encode()).hexdigest()


def lock_identity(session: Session, subject: str) -> None:
    # Serializes create/write/delete even when a user row has just been erased.
    lock = int.from_bytes(hashlib.sha256(subject.encode()).digest()[:8], "big", signed=True)
    session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock})


@dataclass
class AccountContext:
    services: AccountServices
    session: Session
    user: UserRow

    def active(self) -> None:
        if self.user.deletion_requested_at is not None:
            raise HTTPException(410, "Hesap silme işlemi sürüyor.")

    def preferences(self) -> UserPreferenceRow:
        preference = self.session.get(UserPreferenceRow, self.user.id)
        if preference is None:
            preference = UserPreferenceRow(user_id=self.user.id)
            self.session.add(preference)
            self.session.flush()
        return preference

    def profile(self) -> AccountProfile:
        if self.user.deletion_requested_at is not None:
            return AccountProfile(
                id=self.user.id,
                history_sync_enabled=False,
                theme_preference="system",
                deletion_pending=True,
            )
        preference = self.preferences()
        return AccountProfile(
            id=self.user.id,
            history_sync_enabled=preference.history_sync_enabled,
            theme_preference=cast(Literal["system", "light", "dark"], preference.theme_preference),
            deletion_pending=self.user.deletion_requested_at is not None,
        )

    def history(self) -> list[CloudSearch]:
        self.active()
        rows = self.session.scalars(
            select(SavedSearchRow)
            .where(
                SavedSearchRow.user_id == self.user.id,
                SavedSearchRow.client_id.is_not(None),
            )
            .order_by(SavedSearchRow.created_at.desc(), SavedSearchRow.id)
            .limit(100)
        ).all()
        return [cloud_search(row) for row in rows]


def cloud_search(row: SavedSearchRow) -> CloudSearch:
    return CloudSearch(
        id=row.id,
        client_id=row.client_id or str(row.id),
        intent=SearchIntentV2.model_validate(row.canonical_criteria),
        mapping_version=row.mapping_version,
        parser_version=row.parser_version,
        created_at=row.created_at,
    )


_bearer = HTTPBearer(auto_error=False)


def account_context(
    request: Request,
    response: Response,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Iterator[AccountContext]:
    response.headers["Cache-Control"] = "no-store"
    if credentials is None:
        raise HTTPException(
            401,
            "Oturum gerekli.",
            headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
        )
    services = cast(AccountServices | None, request.app.state.account_services)
    if services is None:
        raise HTTPException(503, "Hesap hizmeti şu anda kullanılamıyor.")
    subject = services.verifier.verify(credentials.credentials)
    try:
        with Session(services.engine) as session:
            now = datetime.now(UTC)
            lock_identity(session, subject)
            session.execute(
                delete(RevokedIdentityRow).where(
                    RevokedIdentityRow.subject_sha256 == subject_tag(subject),
                    RevokedIdentityRow.expires_at <= now,
                )
            )
            if session.get(RevokedIdentityRow, subject_tag(subject)):
                raise HTTPException(401, "Bu oturum kapatıldı.")
            session.execute(
                insert(UserRow)
                .values(id=uuid.uuid4(), auth_provider_sub=subject)
                .on_conflict_do_nothing(index_elements=[UserRow.auth_provider_sub])
            )
            user = session.scalar(select(UserRow).where(UserRow.auth_provider_sub == subject))
            if user is None or user.deleted_at is not None:
                raise HTTPException(401, "Hesap bulunamadı.")
            session.execute(
                delete(SavedSearchRow).where(
                    SavedSearchRow.user_id == user.id,
                    SavedSearchRow.created_at <= now - timedelta(days=30),
                )
            )
            yield AccountContext(services, session, user)
            session.commit()
    except SQLAlchemyError:
        raise HTTPException(503, "Hesap verisine ulaşılamıyor.") from None


AccountDependency = Annotated[AccountContext, Depends(account_context, scope="function")]


def erase_account(context: AccountContext) -> bool:
    session, user = context.session, context.user
    subject, user_id = user.auth_provider_sub, user.id
    user.updated_at = datetime.now(UTC)
    if user.deletion_requested_at is None:
        user.deletion_requested_at = datetime.now(UTC)
        session.add(PrivacyDeletionRequestRow(user_id=user_id, status="pending"))
    session.execute(delete(SavedSearchRow).where(SavedSearchRow.user_id == user_id))
    session.execute(delete(UserPreferenceRow).where(UserPreferenceRow.user_id == user_id))
    session.commit()  # Durable erase/pending state before the external provider call.
    if not context.services.delete_identity(subject):
        return False
    lock_identity(session, subject)
    session.execute(
        insert(RevokedIdentityRow)
        .values(
            subject_sha256=subject_tag(subject),
            expires_at=datetime.now(UTC) + timedelta(seconds=MAX_ACCESS_TOKEN_SECONDS + 20),
        )
        .on_conflict_do_update(
            index_elements=[RevokedIdentityRow.subject_sha256],
            set_={
                "expires_at": datetime.now(UTC) + timedelta(seconds=MAX_ACCESS_TOKEN_SECONDS + 20)
            },
        )
    )
    session.execute(delete(UserRow).where(UserRow.id == user_id))
    session.flush()
    return True
