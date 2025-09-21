"""Add stability_expires_at to transaction_lines

Revision ID: c6a1c0d4c9ab
Revises: 0f7d9c2a3b1a
Create Date: 2025-09-21 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c6a1c0d4c9ab"
down_revision: Union[str, None] = "0f7d9c2a3b1a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("transaction_lines") as batch_op:
        batch_op.add_column(sa.Column("stability_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_index("ix_tx_lines_stability_expires", ["stability_expires_at"])


def downgrade() -> None:
    with op.batch_alter_table("transaction_lines") as batch_op:
        try:
            batch_op.drop_index("ix_tx_lines_stability_expires")
        except Exception:
            pass
        batch_op.drop_column("stability_expires_at")
