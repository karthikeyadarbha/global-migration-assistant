"""reports of wrong answers

Revision ID: 0008
Revises: 0007

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "answer_report",
        sa.Column("answer_report_id", sa.Integer(), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("visitor_id", sa.String(length=16), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("shown", sa.Text(), nullable=False),
        sa.Column("suggested", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("answer_report_id", name=op.f("pk_answer_report")),
    )
    # PostgreSQL only: SQLite has no roles. Old entries are removed, never edited.
    if op.get_context().dialect.name == "postgresql":
        op.execute("GRANT SELECT, INSERT, DELETE ON answer_report TO gma_app")
        op.execute(
            "GRANT USAGE, SELECT ON SEQUENCE answer_report_answer_report_id_seq "
            "TO gma_app"
        )
        op.execute("REVOKE UPDATE, TRUNCATE ON answer_report FROM gma_app")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("answer_report")
