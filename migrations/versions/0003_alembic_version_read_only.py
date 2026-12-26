"""alembic_version is read-only for the app role

Revision ID: 0003
Revises: 0002

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # PostgreSQL only: SQLite has no roles.
    if op.get_context().dialect.name == "postgresql":
        op.execute("REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM gma_app")


def downgrade() -> None:
    """Downgrade schema."""
    if op.get_context().dialect.name == "postgresql":
        op.execute("GRANT INSERT, UPDATE, DELETE ON alembic_version TO gma_app")
