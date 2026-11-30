"""Explicit opt-in cloud history; never accepts owner IDs or provider URLs."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, field_validator

from heh_api.domain.search_intent import SearchIntentV2


class PreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    history_sync_enabled: StrictBool
    theme_preference: Literal["system", "light", "dark"] = "system"


class AccountProfile(BaseModel):
    id: uuid.UUID
    history_sync_enabled: bool
    theme_preference: Literal["system", "light", "dark"]
    deletion_pending: bool


class CloudSearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    client_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    intent: SearchIntentV2
    mapping_version: str = Field(min_length=1, max_length=64)
    parser_version: str = Field(default="unknown", min_length=1, max_length=32)
    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def retention_window(cls, value: datetime) -> datetime:
        now = datetime.now(UTC)
        if not now - timedelta(days=30) < value <= now + timedelta(seconds=10):
            raise ValueError("Search is outside the retention window")
        return value


class CloudSearch(BaseModel):
    id: uuid.UUID
    client_id: str
    intent: SearchIntentV2
    mapping_version: str
    parser_version: str
    created_at: datetime


class HistoryResponse(BaseModel):
    items: list[CloudSearch]


class DeleteAccountInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]

    @field_validator("confirm", mode="before")
    @classmethod
    def explicit_confirmation(cls, value: object) -> object:
        if value is not True:
            raise ValueError("Explicit boolean confirmation is required")
        return value


class DeletionReceipt(BaseModel):
    status: Literal["pending", "completed"]


class AccountExport(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    account: AccountProfile
    history: list[CloudSearch]
