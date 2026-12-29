"""index legal chunk text for keyword retrieval

Revision ID: d54aa3293c1f
Revises: c03bd871e6f4
"""
from typing import Sequence, Union

from alembic import op

revision: str = "d54aa3293c1f"
down_revision: Union[str, Sequence[str], None] = "c03bd871e6f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_legal_chunks_search_gin ON legal_chunks USING gin "
        "(to_tsvector('simple', coalesce(content, '')))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_legal_chunks_search_gin")
