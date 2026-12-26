"""audit_log is append-only for the app role

Revision ID: 0002
Revises: 0001

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # PostgreSQL only: SQLite has no roles.
    if op.get_context().dialect.name == "postgresql":
        op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON audit_log FROM gma_app")


def downgrade() -> None:
    """Downgrade schema."""
    # TRUNCATE is not restored: gma_app never had it.
    if op.get_context().dialect.name == "postgresql":
        op.execute("GRANT UPDATE, DELETE ON audit_log TO gma_app")
