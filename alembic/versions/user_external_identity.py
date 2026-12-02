"""Bind a user account to a stable external identity.

D8: a verified ``{iss, sub}`` pair has to resolve to exactly one local account,
and the only key an identity provider guarantees to be stable is the subject.
The binding therefore lives on ``user`` as ``(issuer, external_subject)``.

Both columns are nullable on purpose. Password-only accounts - the bootstrap
admin above all - keep them NULL and stay unbound, so this migration changes no
existing row and grants nobody access they did not already have. The uniqueness
constraint is partial for the same reason: unbound rows must never collide, and
two accounts that authenticate with passwords alone must remain possible.

Revision ID: user_external_identity
Revises: backend_security_state_tables
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "user_external_identity"
down_revision: Union[str, Sequence[str], None] = "backend_security_state_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_SUBJECT_BOUND = sa.text("external_subject IS NOT NULL")


def _user_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if "user" not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns("user")}


def _user_indexes() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if "user" not in inspector.get_table_names():
        return set()
    return {index["name"] for index in inspector.get_indexes("user")}


def upgrade() -> None:
    # Idempotent by design: ``SQLModel.metadata.create_all`` can run before
    # Alembic adopts an install (the legacy-database path), and it creates these
    # columns from the model. Adding them a second time would abort the chain.
    columns = _user_columns()
    if "issuer" not in columns:
        op.add_column("user", sa.Column("issuer", sa.String(), nullable=True))
    if "external_subject" not in columns:
        op.add_column("user", sa.Column("external_subject", sa.String(), nullable=True))

    indexes = _user_indexes()
    if "ix_user_issuer" not in indexes:
        op.create_index("ix_user_issuer", "user", ["issuer"], unique=False)
    if "ux_user_external_identity" not in indexes:
        op.create_index(
            "ux_user_external_identity",
            "user",
            ["issuer", "external_subject"],
            unique=True,
            postgresql_where=_SUBJECT_BOUND,
            sqlite_where=_SUBJECT_BOUND,
        )


def downgrade() -> None:
    indexes = _user_indexes()
    if "ux_user_external_identity" in indexes:
        op.drop_index("ux_user_external_identity", table_name="user")
    if "ix_user_issuer" in indexes:
        op.drop_index("ix_user_issuer", table_name="user")

    columns = _user_columns()
    if "external_subject" in columns:
        op.drop_column("user", "external_subject")
    if "issuer" in columns:
        op.drop_column("user", "issuer")
