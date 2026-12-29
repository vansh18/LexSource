"""add document ingestion metadata

Revision ID: c71c1b4cc96e
Revises: d24f23441523
Create Date: 2026-12-03 18:46:17.446216

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'c71c1b4cc96e'
down_revision: Union[str, Sequence[str], None] = 'd24f23441523'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ingestion_status_enum = postgresql.ENUM(
    'UPLOADED', 'PROCESSING', 'PROCESSED', 'FAILED',
    name='ingestionstatus',
    create_type=False,  # created explicitly in upgrade()
)


def upgrade() -> None:
    """Upgrade schema."""
    # Create the enum type first (this was missing)
    ingestion_status_enum.create(op.get_bind(), checkfirst=True)

    op.add_column('document_versions', sa.Column('original_filename', sa.String(length=255), nullable=False, server_default='unknown'))
    op.add_column('document_versions', sa.Column('content_type', sa.String(length=100), nullable=False, server_default='application/octet-stream'))
    op.add_column('document_versions', sa.Column('file_size_bytes', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('legal_documents', sa.Column('ingestion_status', ingestion_status_enum, nullable=False, server_default='UPLOADED'))

    # Optional: remove the defaults so new rows must be set by your app code
    op.alter_column('document_versions', 'original_filename', server_default=None)
    op.alter_column('document_versions', 'content_type', server_default=None)
    op.alter_column('document_versions', 'file_size_bytes', server_default=None)
    op.alter_column('legal_documents', 'ingestion_status', server_default=None)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('legal_documents', 'ingestion_status')
    op.drop_column('document_versions', 'file_size_bytes')
    op.drop_column('document_versions', 'content_type')
    op.drop_column('document_versions', 'original_filename')

    # Drop the enum type after the column that uses it is gone
    ingestion_status_enum.drop(op.get_bind(), checkfirst=True)