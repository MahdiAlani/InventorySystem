"""Add expiration_date back to lots as nullable

Revision ID: fd12ab34cd56
Revises: a1b2c3d4e5f6
Create Date: 2025-10-10 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fd12ab34cd56'
down_revision: Union[str, None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c['name'] for c in inspector.get_columns('lots')]
    if 'expiration_date' not in columns:
        op.add_column('lots', sa.Column('expiration_date', sa.Date(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [c['name'] for c in inspector.get_columns('lots')]
    if 'expiration_date' in columns:
        op.drop_column('lots', 'expiration_date')
