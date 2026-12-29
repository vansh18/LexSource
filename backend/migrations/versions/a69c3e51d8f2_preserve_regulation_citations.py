"""allow regulation provision labels

Revision ID: a69c3e51d8f2
Revises: f518af62d230
"""
from typing import Sequence, Union

from alembic import op


revision: str = "a69c3e51d8f2"
down_revision: Union[str, Sequence[str], None] = "f518af62d230"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("ck_legal_provision_type", "legal_provisions", type_="check")
    op.create_check_constraint(
        "ck_legal_provision_type",
        "legal_provisions",
        "provision_type IN ('CHAPTER', 'SECTION', 'RULE', 'REGULATION', "
        "'SUBSECTION', 'CLAUSE', 'SUB_CLAUSE', 'PROVISO', 'EXPLANATION', "
        "'SCHEDULE', 'PARAGRAPH')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_legal_provision_type", "legal_provisions", type_="check")
    op.create_check_constraint(
        "ck_legal_provision_type",
        "legal_provisions",
        "provision_type IN ('CHAPTER', 'SECTION', 'RULE', 'SUBSECTION', "
        "'CLAUSE', 'SUB_CLAUSE', 'PROVISO', 'EXPLANATION', 'SCHEDULE', "
        "'PARAGRAPH')",
    )
