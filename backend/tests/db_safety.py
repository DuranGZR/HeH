"""Explicit disposable database selection for destructive integration tests."""

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from heh_api.infrastructure.db import to_sqlalchemy_postgres_dsn


def disposable_database_url(raw: str | None) -> str:
    if not raw:
        raise ValueError("Set HEH_TEST_DATABASE_URL to a disposable heh_test_* database")
    try:
        normalized = to_sqlalchemy_postgres_dsn(raw)
        parsed = make_url(normalized)
        if not parsed.host or not (parsed.database or "").startswith("heh_test_"):
            raise ValueError("Not a disposable test database")
    except (ValueError, TypeError, ArgumentError):
        raise ValueError(
            "HEH_TEST_DATABASE_URL must name a disposable heh_test_* database"
        ) from None
    return normalized
