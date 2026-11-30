"""Sweep expired cloud data and retry requested erasures. Schedule at least every five minutes."""

import argparse
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from heh_api.application.accounts import (
    AccountContext,
    AccountServices,
    create_account_services,
    erase_account,
    lock_identity,
)
from heh_api.core.config import get_settings
from heh_api.infrastructure.models import RevokedIdentityRow, SavedSearchRow, UserRow


def maintain_accounts(services: AccountServices) -> dict[str, int]:
    now = datetime.now(UTC)
    with Session(services.engine) as session:
        session.execute(
            delete(SavedSearchRow).where(SavedSearchRow.created_at <= now - timedelta(days=30))
        )
        session.execute(delete(RevokedIdentityRow).where(RevokedIdentityRow.expires_at <= now))
        pending = list(
            session.scalars(
                select(UserRow.auth_provider_sub)
                .where(UserRow.deletion_requested_at.is_not(None))
                .order_by(UserRow.updated_at, UserRow.id)
                .limit(10)
            )
        )
        session.commit()
    completed = 0
    for subject in pending:
        with Session(services.engine) as session:
            lock_identity(session, subject)
            user = session.scalar(select(UserRow).where(UserRow.auth_provider_sub == subject))
            if user is not None and user.deletion_requested_at is not None:
                completed += erase_account(AccountContext(services, session, user))
                session.commit()
    return {"pending_examined": len(pending), "deletions_completed": completed}


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    services = create_account_services(get_settings())
    if services is None:
        raise SystemExit("Account service is disabled; configure it before running maintenance")
    try:
        print(maintain_accounts(services))
    except Exception:
        logging.getLogger(__name__).error("Account maintenance failed; no request data logged")
        return 1
    finally:
        services.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
