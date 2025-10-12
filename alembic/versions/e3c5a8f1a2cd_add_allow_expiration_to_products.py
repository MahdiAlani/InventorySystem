"""Add allow_expiration flag to products

Revision ID: e3c5a8f1a2cd
Revises: 0f7d9c2a3b1a
Create Date: 2025-09-28 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e3c5a8f1a2cd'
down_revision: Union[str, None] = '0f7d9c2a3b1a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'products',
        sa.Column('allow_expiration', sa.Boolean(), nullable=False, server_default=sa.text('1')),
    )
    # Drop server_default for subsequent inserts
    with op.batch_alter_table('products') as batch_op:
        batch_op.alter_column('allow_expiration', server_default=None)


def downgrade() -> None:
    with op.batch_alter_table('products') as batch_op:
        batch_op.drop_column('allow_expiration')
