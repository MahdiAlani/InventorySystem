"""add stability_removed to packages

Revision ID: 7f1a2b3c4d5e
Revises: f2b1a7c8d9ef
Create Date: 2025-10-09 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7f1a2b3c4d5e'
down_revision: Union[str, None] = 'f2b1a7c8d9ef'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # SQLite friendly boolean default
    op.add_column('packages', sa.Column('stability_removed', sa.Boolean(), nullable=False, server_default=sa.text('0')))


def downgrade() -> None:
    op.drop_column('packages', 'stability_removed')
