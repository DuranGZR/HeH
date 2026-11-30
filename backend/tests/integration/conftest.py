"""Never inherit the application's normal database for destructive tests."""

import os

import pytest

from tests.db_safety import disposable_database_url


@pytest.fixture(autouse=True)
def select_disposable_database(monkeypatch: pytest.MonkeyPatch) -> None:
    try:
        url = disposable_database_url(os.environ.get("HEH_TEST_DATABASE_URL"))
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)
    monkeypatch.setenv("HEH_DATABASE_URL", url)
    monkeypatch.delenv("DATABASE_URL", raising=False)
