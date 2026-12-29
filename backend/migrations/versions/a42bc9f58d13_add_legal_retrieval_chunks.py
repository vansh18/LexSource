"""add provision-linked legal retrieval chunks

Revision ID: a42bc9f58d13
Revises: f2b7c41a0d9e
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a42bc9f58d13"
down_revision: Union[str, Sequence[str], None] = "f2b7c41a0d9e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "legal_chunks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provision_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("citation_label", sa.String(length=255), nullable=False),
        sa.Column("source_spans", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["provision_id"],
            ["legal_provisions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "provision_id", "chunk_index", name="uq_legal_chunk_provision_index",
        ),
    )
    op.create_index(
        "ix_legal_chunks_document_version_id",
        "legal_chunks",
        ["document_version_id"],
    )
    op.create_index(
        "ix_legal_chunks_provision_id", "legal_chunks", ["provision_id"],
    )
    op.create_index(
        "ix_legal_chunks_version_provision",
        "legal_chunks",
        ["document_version_id", "provision_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_legal_chunks_version_provision", table_name="legal_chunks")
    op.drop_index("ix_legal_chunks_provision_id", table_name="legal_chunks")
    op.drop_index("ix_legal_chunks_document_version_id", table_name="legal_chunks")
    op.drop_table("legal_chunks")
