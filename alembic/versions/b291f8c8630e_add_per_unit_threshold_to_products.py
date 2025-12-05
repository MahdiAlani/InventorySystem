"""add_per_unit_threshold_to_products

Revision ID: b291f8c8630e
Revises: fd12ab34cd56
Create Date: 2025-12-04 19:33:05.323504

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b291f8c8630e'
down_revision: Union[str, None] = 'fd12ab34cd56'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add per_unit_threshold column to products table with default False (package-based threshold)
    op.add_column('products', sa.Column('per_unit_threshold', sa.Boolean(), nullable=False, server_default='0'))


def downgrade() -> None:
    # Remove per_unit_threshold column from products table
    op.drop_column('products', 'per_unit_threshold')
