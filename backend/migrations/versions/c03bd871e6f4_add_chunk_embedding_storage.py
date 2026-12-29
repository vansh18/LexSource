"""add local embedding storage to legal chunks

Revision ID: c03bd871e6f4
Revises: a42bc9f58d13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c03bd871e6f4"
down_revision: Union[str, Sequence[str], None] = "a42bc9f58d13"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "legal_chunks",
        sa.Column("embedding", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "legal_chunks", sa.Column("embedding_model", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "legal_chunks", sa.Column("embedding_dimensions", sa.Integer(), nullable=True),
    )
    op.add_column(
        "legal_chunks", sa.Column("embedding_text_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "legal_chunks",
        sa.Column("embedded_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("legal_chunks", "embedded_at")
    op.drop_column("legal_chunks", "embedding_text_hash")
    op.drop_column("legal_chunks", "embedding_dimensions")
    op.drop_column("legal_chunks", "embedding_model")
    op.drop_column("legal_chunks", "embedding")
