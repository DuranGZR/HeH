"""Reject normal database URLs before any migration connection is possible."""

import pytest

from tests.db_safety import disposable_database_url
from tests.integration.test_migration import _alembic_config


@pytest.mark.parametrize(
    "raw",
    [
        None,
        "",
        "postgresql://u:p@localhost/heh",
        "postgresql://u:p@localhost/heh_staging",
        "sqlite:///heh_test_local",
        "postgresql://u:p@localhost/",
    ],
)
def test_rejects_missing_or_application_databases(raw: str | None) -> None:
    with pytest.raises(ValueError, match="HEH_TEST_DATABASE_URL"):
        disposable_database_url(raw)


def test_accepts_explicit_disposable_database() -> None:
    assert disposable_database_url("postgresql://u:p@localhost/heh_test_local") == (
        "postgresql+psycopg://u:p@localhost/heh_test_local"
    )


def test_alembic_config_preserves_percent_encoded_passwords() -> None:
    url = "postgresql+psycopg://heh:p%40ss@127.0.0.1/heh_test_local"
    assert _alembic_config(url).get_main_option("sqlalchemy.url") == url
