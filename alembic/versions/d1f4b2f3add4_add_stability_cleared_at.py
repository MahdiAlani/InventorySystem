"""Add stability_cleared_at to transaction_lines

Revision ID: d1f4b2f3add4
Revises: c6a1c0d4c9ab
Create Date: 2025-09-21 00:30:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "d1f4b2f3add4"
down_revision: Union[str, None] = "c6a1c0d4c9ab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    with op.batch_alter_table("transaction_lines") as batch_op:
        batch_op.add_column(sa.Column("stability_cleared_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_tx_lines_stability_cleared", ["stability_cleared_at"])

def downgrade() -> None:
    with op.batch_alter_table("transaction_lines") as batch_op:
        try:
            batch_op.drop_index("ix_tx_lines_stability_cleared")
        except Exception:
            pass
        batch_op.drop_column("stability_cleared_at")
