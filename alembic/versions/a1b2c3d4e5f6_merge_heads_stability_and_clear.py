"""merge heads stability and clear

Revision ID: a1b2c3d4e5f6
Revises: 9c0d1e2f3a4b, 8a9b0c1d2e3f
Create Date: 2025-10-10 00:35:00.000000

"""
from typing import Sequence, Union

# This is a merge migration; it doesn't apply schema changes. It just unifies branches.

# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = ('9c0d1e2f3a4b', '8a9b0c1d2e3f')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
