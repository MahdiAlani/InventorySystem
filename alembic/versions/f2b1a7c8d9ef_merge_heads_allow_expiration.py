"""Merge heads: add allow_expiration path with stability branch

Revision ID: f2b1a7c8d9ef
Revises: d1f4b2f3add4, e3c5a8f1a2cd
Create Date: 2025-09-28 12:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f2b1a7c8d9ef'
down_revision: Union[str, None] = ('d1f4b2f3add4', 'e3c5a8f1a2cd')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # No-op merge migration
    pass


def downgrade() -> None:
    # No-op
    pass
