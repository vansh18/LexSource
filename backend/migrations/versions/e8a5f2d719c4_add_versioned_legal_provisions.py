"""add versioned legal provisions

Revision ID: e8a5f2d719c4
Revises: c71c1b4cc96e
Create Date: 2026-12-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e8a5f2d719c4"
down_revision: Union[str, Sequence[str], None] = "c71c1b4cc96e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "legal_provisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("parent_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("provision_type", sa.String(length=50), nullable=False),
        sa.Column("provision_number", sa.String(length=50), nullable=False),
        sa.Column("chapter_number", sa.String(length=20), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("source_spans", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("parser_warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("block_order", sa.Integer(), nullable=False),
        sa.Column("source_start_offset", sa.Integer(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_omitted", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "provision_type IN ('CHAPTER', 'SECTION', 'RULE', 'SUBSECTION', "
            "'CLAUSE', 'SUB_CLAUSE', 'PROVISO', 'EXPLANATION', 'SCHEDULE', "
            "'PARAGRAPH')",
            name="ck_legal_provision_type",
        ),
        sa.ForeignKeyConstraint(
            ["document_version_id"],
            ["document_versions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["legal_provisions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "document_version_id",
            "provision_type",
            "provision_number",
            name="uq_legal_provision_version_type_number",
        ),
    )
    op.create_index(
        "ix_legal_provisions_document_version_id",
        "legal_provisions",
        ["document_version_id"],
    )
    op.create_index(
        "ix_legal_provisions_parent_id",
        "legal_provisions",
        ["parent_id"],
    )
    op.create_index(
        "ix_legal_provisions_version_sort_order",
        "legal_provisions",
        ["document_version_id", "sort_order"],
    )


def downgrade() -> None:
    op.drop_index("ix_legal_provisions_version_sort_order", table_name="legal_provisions")
    op.drop_index("ix_legal_provisions_parent_id", table_name="legal_provisions")
    op.drop_index("ix_legal_provisions_document_version_id", table_name="legal_provisions")
    op.drop_table("legal_provisions")
