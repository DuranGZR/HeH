"""Validated environment settings and feature flags for the HEH API."""

import ipaddress
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal, Self
from urllib.parse import urlparse

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

type IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network
_POSTGRES_DSN_PREFIXES = ("postgresql://", "postgresql+psycopg://")


def _parse_string_sequence(raw_value: Any, *, field_name: str) -> list[str]:
    """Parse comma-separated, JSON-array, or Python-list strings cleanly without eval."""
    if isinstance(raw_value, str):
        stripped = raw_value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            try:
                loaded = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{field_name} contains invalid JSON list syntax") from exc
            if not isinstance(loaded, list):
                raise ValueError(f"{field_name} JSON value must be an array")
            return [str(item).strip() for item in loaded if str(item).strip()]
        return [item.strip() for item in stripped.split(",") if item.strip()]
    if isinstance(raw_value, list | tuple):
        return [str(item).strip() for item in raw_value if str(item).strip()]
    raise ValueError(f"{field_name} must be a list or comma-separated string")


def _extract_non_empty_postgres_dsn(raw_value: Any) -> str | None:
    """Validate optional PostgreSQL URLs without reflecting credential substrings on error."""
    if raw_value is None:
        return None
    if isinstance(raw_value, SecretStr):
        candidate = raw_value.get_secret_value().strip()
    elif isinstance(raw_value, str):
        candidate = raw_value.strip()
    else:
        raise ValueError("database_url must be a PostgreSQL connection string")

    if not candidate:
        return None
    if not candidate.startswith(_POSTGRES_DSN_PREFIXES):
        raise ValueError("database_url must start with 'postgresql://' or 'postgresql+psycopg://'")
    parsed = urlparse(candidate)
    if not parsed.hostname:
        raise ValueError("database_url must include a valid PostgreSQL host")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("database_url contains an invalid port") from exc
    return candidate


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="HEH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    env: Literal["development", "test", "staging", "production"] = "development"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    nlp_mode: Literal["rules", "shadow", "hybrid"] = "rules"
    nlp_model_bundle: Path | None = None
    secret_key: SecretStr | None = None
    sentry_dsn: SecretStr | None = None
    database_url: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("HEH_DATABASE_URL", "DATABASE_URL"),
    )
    db_health_timeout_seconds: float = Field(default=1.0, gt=0.1, le=10.0)

    # Runtime & abuse hardening (S10)
    max_request_bytes: int = Field(default=65_536, ge=1024, le=1_048_576)
    rate_limit_enabled: bool | None = None
    rate_limit_requests: int = Field(default=120, ge=1, le=10_000)
    rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)
    trusted_proxies: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # Feature flags (progressive capability gating)
    enable_ml_reranker: bool = False
    enable_account_sync: bool = False
    supabase_url: str | None = None
    supabase_service_role_key: SecretStr | None = None
    enable_redirect_telemetry: bool = False
    cors_allowed_origins: Annotated[list[str] | None, NoDecode] = None

    @field_validator("supabase_url", "supabase_service_role_key", "sentry_dsn", mode="before")
    @classmethod
    def _optional_account_config(cls, value: Any) -> Any:
        return value.strip() or None if isinstance(value, str) else value

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str] | None:
        if value is None or value == "":
            return None
        parsed = _parse_string_sequence(value, field_name="cors_allowed_origins")
        origins = [origin.rstrip("/") for origin in parsed if origin.rstrip("/")]
        if any(origin == "*" for origin in origins):
            raise ValueError("Wildcard '*' is not allowed in cors_allowed_origins")
        for origin in origins:
            try:
                parsed_origin = urlparse(origin)
                if (
                    parsed_origin.scheme not in {"http", "https"}
                    or not parsed_origin.hostname
                    or parsed_origin.username
                    or parsed_origin.password
                    or parsed_origin.path
                    or parsed_origin.query
                    or parsed_origin.fragment
                    or any(c.isspace() for c in origin)
                ):
                    raise ValueError("Invalid origin")
                _ = parsed_origin.port
            except ValueError as exc:
                raise ValueError(
                    "CORS entries must be HTTP(S) origins without paths or credentials"
                ) from exc
        return origins

    @field_validator("trusted_proxies", mode="before")
    @classmethod
    def _parse_trusted_proxies(cls, value: Any) -> list[str]:
        if value is None or value == "":
            return []
        entries = _parse_string_sequence(value, field_name="trusted_proxies")
        normalized: list[str] = []
        for entry in entries:
            if entry == "*":
                raise ValueError("Wildcard '*' is not allowed in trusted_proxies")
            try:
                net = ipaddress.ip_network(entry, strict=False)
            except ValueError as exc:
                raise ValueError("trusted_proxies entries must be valid IPs or CIDRs") from exc
            if net.prefixlen == 0:
                raise ValueError("Catch-all network prefixes (/0) are forbidden in trusted_proxies")
            normalized.append(str(net))
        return normalized

    def is_rate_limit_enabled(self) -> bool:
        """Return active rate-limit toggle (defaults ON outside offline unit-test runs)."""
        if self.rate_limit_enabled is not None:
            return self.rate_limit_enabled
        return self.env != "test"

    def parsed_trusted_proxies(self) -> tuple[IPNetwork, ...]:
        """Return validated IP network objects authorized to supply forwarded client IPs."""
        return tuple(ipaddress.ip_network(entry, strict=False) for entry in self.trusted_proxies)

    def resolved_cors_origins(self) -> list[str]:
        """Return explicit CORS origins, defaulting to local Expo web dev origins in development."""
        if self.cors_allowed_origins is not None:
            return self.cors_allowed_origins
        if self.env in {"development", "test"}:
            return [
                "http://localhost:8081",
                "http://127.0.0.1:8081",
                "http://localhost:19006",
                "http://127.0.0.1:19006",
            ]
        return []

    @field_validator("nlp_mode")
    @classmethod
    def _reject_unimplemented_nlp_modes(cls, value: str) -> str:
        if value == "hybrid":
            raise ValueError(
                "Only rules and shadow modes are approved; hybrid promotion is blocked"
            )
        return value

    @field_validator("nlp_model_bundle", mode="before")
    @classmethod
    def _blank_model_bundle_is_unset(cls, value: Any) -> Any:
        return None if value == "" else value

    @field_validator("database_url", mode="before")
    @classmethod
    def _validate_database_url(cls, value: Any) -> str | None:
        return _extract_non_empty_postgres_dsn(value)

    @model_validator(mode="after")
    def _validate_environment_posture(self) -> Self:
        if self.sentry_dsn is not None:
            parsed = urlparse(self.sentry_dsn.get_secret_value())
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or not parsed.username
                or not parsed.path.strip("/")
                or parsed.password
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError(
                    "sentry_dsn must be a valid HTTPS DSN without password/query/fragment"
                )
        if self.nlp_mode == "shadow" and (
            self.nlp_model_bundle is None or not self.nlp_model_bundle.is_absolute()
        ):
            raise ValueError("Shadow requires an absolute nlp_model_bundle path")
        if self.env in {"staging", "production"}:
            for origin in self.cors_allowed_origins or []:
                if not origin.lower().startswith("https://"):
                    raise ValueError(
                        "Staging and production cors_allowed_origins must use 'https://' origins"
                    )
        if self.supabase_url is not None and not re.fullmatch(
            r"https://[a-z0-9-]+\.supabase\.co", self.supabase_url
        ):
            raise ValueError("supabase_url must be a canonical HTTPS Supabase project URL")
        if self.enable_account_sync and (
            not self.database_url or not self.supabase_url or not self.supabase_service_role_key
        ):
            raise ValueError(
                "Account sync requires database_url, supabase_url and server admin key"
            )
        if (
            self.enable_account_sync
            and self.supabase_service_role_key is not None
            and len(self.supabase_service_role_key.get_secret_value().strip()) < 32
        ):
            raise ValueError("Server admin key is too short")
        if self.enable_ml_reranker or self.enable_redirect_telemetry:
            raise ValueError("ML reranker and redirect telemetry are not implemented")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated application settings."""
    return Settings()
