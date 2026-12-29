"""add pin state to research threads

Revision ID: f518af62d230
Revises: cd394e1f6b30
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "f518af62d230"
down_revision: Union[str, Sequence[str], None] = "cd394e1f6b30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "research_threads",
        sa.Column("is_pinned", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("research_threads", "is_pinned")
