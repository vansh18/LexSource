"""add login users and request usage logging

Revision ID: d70c6e31b2a4
Revises: a69c3e51d8f2
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "d70c6e31b2a4"
down_revision: Union[str, Sequence[str], None] = "a69c3e51d8f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.add_column("research_threads", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_research_threads_user_id_users", "research_threads", "users", ["user_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_research_threads_user_id", "research_threads", ["user_id"], unique=False)
    op.add_column("research_queries", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_research_queries_user_id_users", "research_queries", "users", ["user_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_research_queries_user_id", "research_queries", ["user_id"], unique=False)
    op.create_table(
        "usage_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("method", sa.String(length=10), nullable=False),
        sa.Column("endpoint", sa.String(length=255), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(length=255), nullable=True),
        sa.Column("succeeded", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_usage_logs_user_id", "usage_logs", ["user_id"], unique=False)
    op.create_index("ix_usage_logs_created_at", "usage_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_usage_logs_created_at", table_name="usage_logs")
    op.drop_index("ix_usage_logs_user_id", table_name="usage_logs")
    op.drop_table("usage_logs")
    op.drop_index("ix_research_queries_user_id", table_name="research_queries")
    op.drop_constraint("fk_research_queries_user_id_users", "research_queries", type_="foreignkey")
    op.drop_column("research_queries", "user_id")
    op.drop_index("ix_research_threads_user_id", table_name="research_threads")
    op.drop_constraint("fk_research_threads_user_id_users", "research_threads", type_="foreignkey")
    op.drop_column("research_threads", "user_id")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
