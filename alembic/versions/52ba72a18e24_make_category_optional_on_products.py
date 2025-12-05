"""make_category_optional_on_products

Revision ID: 52ba72a18e24
Revises: b291f8c8630e
Create Date: 2025-12-04 21:03:34.255607

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '52ba72a18e24'
down_revision: Union[str, None] = 'b291f8c8630e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
