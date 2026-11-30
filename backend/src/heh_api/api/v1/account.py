"""Optional account preferences, bounded JSON export and retryable erasure."""

from fastapi import APIRouter, Request, Response
from sqlalchemy import delete

from heh_api.application.accounts import AccountDependency, erase_account
from heh_api.infrastructure.models import SavedSearchRow
from heh_api.schemas.account import (
    AccountExport,
    AccountProfile,
    DeleteAccountInput,
    DeletionReceipt,
    PreferencesUpdate,
)
from heh_api.schemas.errors import ACCOUNT_ERROR_RESPONSES

router = APIRouter(
    prefix="/account",
    tags=["account"],
    responses=ACCOUNT_ERROR_RESPONSES,
)


@router.get("/status")
def status(request: Request) -> dict[str, bool]:
    return {"available": request.app.state.account_services is not None}


@router.get("", response_model=AccountProfile)
def profile(context: AccountDependency) -> AccountProfile:
    return context.profile()


@router.patch("/preferences", response_model=AccountProfile)
def preferences(payload: PreferencesUpdate, context: AccountDependency) -> AccountProfile:
    context.active()
    pref = context.preferences()
    pref.history_sync_enabled = payload.history_sync_enabled
    pref.theme_preference = payload.theme_preference
    if not payload.history_sync_enabled:
        context.session.execute(
            delete(SavedSearchRow).where(SavedSearchRow.user_id == context.user.id)
        )
    context.session.flush()
    return context.profile()


@router.get("/export", response_model=AccountExport)
def export(context: AccountDependency, response: Response) -> AccountExport:
    response.headers["Content-Disposition"] = 'attachment; filename="heh-history.json"'
    return AccountExport(account=context.profile(), history=context.history())


@router.post(
    "/deletion",
    response_model=DeletionReceipt,
    responses={
        202: {
            "model": DeletionReceipt,
            "description": "Provider deletion pending; local cloud data blocked and erased",
        }
    },
)
def deletion(
    payload: DeleteAccountInput, context: AccountDependency, response: Response
) -> DeletionReceipt:
    completed = erase_account(context)
    response.status_code = 200 if completed else 202
    return DeletionReceipt(status="completed" if completed else "pending")
