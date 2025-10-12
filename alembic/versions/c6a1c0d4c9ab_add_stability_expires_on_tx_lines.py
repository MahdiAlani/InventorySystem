"""add stability_expires_on tx lines (no-op placeholder)

Revision ID: c6a1c0d4c9ab
Revises: be22e63d3d5e
Create Date: 2025-09-25 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c6a1c0d4c9ab'
down_revision: Union[str, None] = 'be22e63d3d5e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
	# No-op placeholder to restore migration chain
	pass


def downgrade() -> None:
	# No-op
	pass

