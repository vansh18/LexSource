"""store grounded research query history

Revision ID: b7c92e1846af
Revises: d54aa3293c1f
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "b7c92e1846af"
down_revision: Union[str, Sequence[str], None] = "d54aa3293c1f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "research_queries",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("document_type", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_research_queries_created_at",
        "research_queries",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_research_queries_created_at", table_name="research_queries")
    op.drop_table("research_queries")
