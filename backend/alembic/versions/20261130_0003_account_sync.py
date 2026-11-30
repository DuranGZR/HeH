"""Owner idempotency and bounded deleted-token revocation markers.

Revision ID: 20261130_0003
Revises: 20261125_0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261130_0003"
down_revision: str | Sequence[str] | None = "20261125_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("saved_searches", sa.Column("client_id", sa.Text(), nullable=True))
    op.add_column(
        "saved_searches",
        sa.Column("mapping_version", sa.Text(), nullable=False, server_default="unknown"),
    )
    op.create_unique_constraint(
        "uq_saved_searches_owner_client", "saved_searches", ["user_id", "client_id"]
    )
    op.create_table(
        "revoked_identities",
        sa.Column("subject_sha256", sa.Text(), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_revoked_identities_expiry", "revoked_identities", ["expires_at"])
    op.create_index("ix_saved_searches_retention", "saved_searches", ["created_at"])
    op.create_index(
        "ix_users_pending_deletion",
        "users",
        ["updated_at"],
        postgresql_where=sa.text("deletion_requested_at IS NOT NULL"),
    )

    # No client-facing policies: all account access must pass the private API owner checks.
    for statement in (
        "ALTER TABLE users ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE saved_searches ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE user_preferences ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE privacy_deletion_requests ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE revoked_identities ENABLE ROW LEVEL SECURITY",
    ):
        op.execute(statement)


def downgrade() -> None:
    for statement in (
        "ALTER TABLE users DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE saved_searches DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE user_preferences DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE privacy_deletion_requests DISABLE ROW LEVEL SECURITY",
    ):
        op.execute(statement)
    op.drop_index("ix_users_pending_deletion", table_name="users")
    op.drop_index("ix_saved_searches_retention", table_name="saved_searches")
    op.drop_table("revoked_identities")
    op.drop_constraint("uq_saved_searches_owner_client", "saved_searches", type_="unique")
    op.drop_column("saved_searches", "mapping_version")
    op.drop_column("saved_searches", "client_id")
