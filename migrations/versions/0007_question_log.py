"""question log for the beta

Revision ID: 0007
Revises: 0006

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: Union[str, Sequence[str], None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "question_log",
        sa.Column("question_log_id", sa.Integer(), nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("visitor_id", sa.String(length=16), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.PrimaryKeyConstraint("question_log_id", name=op.f("pk_question_log")),
    )
    # PostgreSQL only: SQLite has no roles. Old entries are removed, never edited.
    if op.get_context().dialect.name == "postgresql":
        op.execute("GRANT SELECT, INSERT, DELETE ON question_log TO gma_app")
        op.execute(
            "GRANT USAGE, SELECT ON SEQUENCE question_log_question_log_id_seq "
            "TO gma_app"
        )
        op.execute("REVOKE UPDATE, TRUNCATE ON question_log FROM gma_app")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("question_log")
