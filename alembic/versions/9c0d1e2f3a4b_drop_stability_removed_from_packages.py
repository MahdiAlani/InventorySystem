"""drop stability_removed from packages

Revision ID: 9c0d1e2f3a4b
Revises: 7f1a2b3c4d5e
Create Date: 2025-10-10 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9c0d1e2f3a4b'
down_revision: Union[str, None] = '7f1a2b3c4d5e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Remove deprecated column introduced and later abandoned
    with op.batch_alter_table('packages') as batch_op:
        batch_op.drop_column('stability_removed')


def downgrade() -> None:
    # Recreate the column with the same default to allow downgrade
    with op.batch_alter_table('packages') as batch_op:
        batch_op.add_column(sa.Column('stability_removed', sa.Boolean(), nullable=False, server_default=sa.text('0')))
