"""limit uploaded documents to their uploader

Revision ID: f341a6720c9d
Revises: d70c6e31b2a4
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "f341a6720c9d"
down_revision: Union[str, Sequence[str], None] = "d70c6e31b2a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "legal_documents",
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_legal_documents_owner_user_id_users",
        "legal_documents",
        "users",
        ["owner_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_legal_documents_owner_user_id",
        "legal_documents",
        ["owner_user_id"],
        unique=False,
    )

    # Before login existed, uploaded workspace documents had no owner field.
    # Preserve access only when there is exactly one active account to claim them.
    op.execute(
        """UPDATE legal_documents
           SET owner_user_id = (
               SELECT id FROM users WHERE is_active IS TRUE
               ORDER BY created_at ASC LIMIT 1
           )
           WHERE collection_type <> 'OFFICIAL'
             AND (SELECT count(*) FROM users WHERE is_active IS TRUE) = 1"""
    )


def downgrade() -> None:
    op.drop_index("ix_legal_documents_owner_user_id", table_name="legal_documents")
    op.drop_constraint(
        "fk_legal_documents_owner_user_id_users",
        "legal_documents",
        type_="foreignkey",
    )
    op.drop_column("legal_documents", "owner_user_id")
