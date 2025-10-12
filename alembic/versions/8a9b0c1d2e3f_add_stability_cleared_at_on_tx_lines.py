"""add stability_cleared_at on transaction_lines

Revision ID: 8a9b0c1d2e3f
Revises: f2b1a7c8d9ef
Create Date: 2025-10-10 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8a9b0c1d2e3f'
down_revision: Union[str, None] = 'f2b1a7c8d9ef'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('transaction_lines', sa.Column('stability_cleared_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column('transaction_lines', 'stability_cleared_at')
