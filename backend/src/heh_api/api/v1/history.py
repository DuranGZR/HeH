"""Protected opt-in history. Client IDs are idempotency keys scoped to the JWT owner."""

import uuid

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func, select

from heh_api.application.accounts import AccountDependency, cloud_search
from heh_api.infrastructure.models import SavedSearchRow
from heh_api.schemas.account import CloudSearch, CloudSearchInput, HistoryResponse
from heh_api.schemas.errors import ACCOUNT_ERROR_RESPONSES

router = APIRouter(
    prefix="/history",
    tags=["account history"],
    responses=ACCOUNT_ERROR_RESPONSES,
)


@router.get("", response_model=HistoryResponse)
def list_history(context: AccountDependency) -> HistoryResponse:
    return HistoryResponse(items=context.history())


@router.post("", response_model=CloudSearch)
def save_history(payload: CloudSearchInput, context: AccountDependency) -> CloudSearch:
    context.active()
    if not context.preferences().history_sync_enabled:
        raise HTTPException(403, "Önce bulut geçmişine açıkça izin ver.")
    session = context.session
    old = session.scalar(
        select(SavedSearchRow).where(
            SavedSearchRow.user_id == context.user.id, SavedSearchRow.client_id == payload.client_id
        )
    )
    canonical = payload.intent.model_dump(mode="json")
    if old:
        if (
            old.canonical_criteria != canonical
            or old.mapping_version != payload.mapping_version
            or old.parser_version != payload.parser_version
            or old.created_at != payload.created_at
        ):
            raise HTTPException(409, "Bu kayıt anahtarı farklı içerikle kullanılmış.")
        return cloud_search(old)
    count = (
        session.scalar(
            select(func.count())
            .select_from(SavedSearchRow)
            .where(SavedSearchRow.user_id == context.user.id)
        )
        or 0
    )
    if count >= 100:
        raise HTTPException(409, "Bulut geçmişi sınırına ulaşıldı; önce kayıt sil.")
    row = SavedSearchRow(
        user_id=context.user.id,
        client_id=payload.client_id,
        query_text=payload.intent.raw_query,
        canonical_criteria=canonical,
        schema_version=payload.intent.schema_version,
        parser_version=payload.parser_version,
        mapping_version=payload.mapping_version,
        created_at=payload.created_at,
    )
    session.add(row)
    session.flush()
    return cloud_search(row)


@router.delete("/{search_id}", status_code=204)
def delete_history(search_id: uuid.UUID, context: AccountDependency) -> Response:
    context.active()
    row = context.session.scalar(
        select(SavedSearchRow).where(
            SavedSearchRow.user_id == context.user.id, SavedSearchRow.id == search_id
        )
    )
    if row is None:
        raise HTTPException(404, "Kayıt bulunamadı.")
    context.session.delete(row)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
