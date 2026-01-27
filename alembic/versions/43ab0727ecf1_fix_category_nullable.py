"""fix_category_nullable

Revision ID: 43ab0727ecf1
Revises: 52ba72a18e24
Create Date: 2026-01-26 20:57:55.457199

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '43ab0727ecf1'
down_revision: Union[str, None] = '52ba72a18e24'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Make category_id nullable in products table
    with op.batch_alter_table('products', schema=None) as batch_op:
        batch_op.alter_column('category_id',
                              existing_type=sa.INTEGER(),
                              nullable=True)


def downgrade() -> None:
    # Revert category_id to NOT NULL
    with op.batch_alter_table('products', schema=None) as batch_op:
        batch_op.alter_column('category_id',
                              existing_type=sa.INTEGER(),
                              nullable=False)
