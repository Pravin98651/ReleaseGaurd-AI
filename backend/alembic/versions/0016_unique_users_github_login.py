"""Add unique index ix_users_github_login on users.github_login."""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0016_unique_users_github_login"
down_revision: str | None = "0015_gemini_35_default"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.create_index(
            "ix_users_github_login",
            ["github_login"],
            unique=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_index("ix_users_github_login")
