"""destination gets its local currency

Revision ID: 0005
Revises: 0004

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0005"
down_revision: Union[str, Sequence[str], None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Optional: rows loaded earlier have no value until the next load.
    op.add_column("destination", sa.Column("currency", sa.String(3), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("destination") as batch_op:
        batch_op.drop_column("currency")
