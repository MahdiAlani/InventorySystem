"""add package tracking fields

Revision ID: c09a7be85d02
Revises: 43ab0727ecf1
Create Date: 2026-01-27 01:53:11.007637

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c09a7be85d02'
down_revision: Union[str, None] = '43ab0727ecf1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Use batch mode for SQLite - add columns and indexes only
    # Foreign key will be enforced at the model level
    with op.batch_alter_table('packages', schema=None) as batch_op:
        batch_op.add_column(sa.Column('last_modified_at', sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column('last_modified_by_tx_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('last_modified_reason', sa.String(length=200), nullable=True))
        batch_op.create_index(batch_op.f('ix_packages_last_modified_at'), ['last_modified_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_packages_last_modified_by_tx_id'), ['last_modified_by_tx_id'], unique=False)


def downgrade() -> None:
    # Use batch mode for SQLite
    with op.batch_alter_table('packages', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_packages_last_modified_by_tx_id'))
        batch_op.drop_index(batch_op.f('ix_packages_last_modified_at'))
        batch_op.drop_column('last_modified_reason')
        batch_op.drop_column('last_modified_by_tx_id')
        batch_op.drop_column('last_modified_at')
    op.drop_column('packages', 'last_modified_reason')
    op.drop_column('packages', 'last_modified_by_tx_id')
    op.drop_column('packages', 'last_modified_at')
