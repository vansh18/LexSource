"""add nested provision structure

Revision ID: f2b7c41a0d9e
Revises: e8a5f2d719c4
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "f2b7c41a0d9e"
down_revision: Union[str, Sequence[str], None] = "e8a5f2d719c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "legal_provisions",
        sa.Column(
            "structure",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.alter_column("legal_provisions", "structure", server_default=None)


def downgrade() -> None:
    op.drop_column("legal_provisions", "structure")
