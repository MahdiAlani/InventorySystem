"""Add packages_only flag to products

Revision ID: 0f7d9c2a3b1a
Revises: be22e63d3d5e
Create Date: 2025-08-12 05:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0f7d9c2a3b1a'
down_revision: Union[str, None] = 'be22e63d3d5e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'products',
        sa.Column('packages_only', sa.Boolean(), nullable=False, server_default=sa.text('0')),
    )
    # Drop the server_default so future inserts rely on ORM default
    with op.batch_alter_table('products') as batch_op:
        batch_op.alter_column('packages_only', server_default=None)


def downgrade() -> None:
    with op.batch_alter_table('products') as batch_op:
        batch_op.drop_column('packages_only')



