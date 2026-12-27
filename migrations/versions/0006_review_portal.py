"""rejected status, review comment and access keys for the review portal

Revision ID: 0006
Revises: 0005

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FACT_TABLES = (
    "visa_route",
    "route_requirement",
    "citizenship",
    "role_track",
    "it_domain",
    "money_figure",
    "note",
)
OLD_STATUSES = "status IN ('unverified', 'verified', 'under_review')"
NEW_STATUSES = "status IN ('unverified', 'verified', 'under_review', 'rejected')"


def upgrade() -> None:
    """Upgrade schema."""
    for table in FACT_TABLES:
        # Batch mode, because SQLite cannot alter a constraint in place.
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(sa.Column("review_comment", sa.Text(), nullable=True))
            name = op.f(f"ck_{table}_status_valid")
            batch_op.drop_constraint(name, type_="check")
            batch_op.create_check_constraint(name, NEW_STATUSES)

    op.create_table(
        "access_key",
        sa.Column("access_key_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_by", sa.String(), nullable=False),
        sa.CheckConstraint(
            "role IN ('reviewer', 'tester')", name=op.f("ck_access_key_role_valid")
        ),
        sa.PrimaryKeyConstraint("access_key_id", name=op.f("pk_access_key")),
        sa.UniqueConstraint("key_hash", name=op.f("uq_access_key_key_hash")),
    )
    # PostgreSQL only: SQLite has no roles. Granted here because not every
    # database has default privileges. Keys are revoked, never deleted.
    if op.get_context().dialect.name == "postgresql":
        op.execute("GRANT SELECT, INSERT, UPDATE ON access_key TO gma_app")
        op.execute(
            "GRANT USAGE, SELECT ON SEQUENCE access_key_access_key_id_seq TO gma_app"
        )
        op.execute("REVOKE DELETE, TRUNCATE ON access_key FROM gma_app")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("access_key")
    for table in FACT_TABLES:
        # The old rule does not allow "rejected".
        op.execute(
            f"UPDATE {table} SET status = 'under_review' WHERE status = 'rejected'"
        )
        with op.batch_alter_table(table) as batch_op:
            name = op.f(f"ck_{table}_status_valid")
            batch_op.drop_constraint(name, type_="check")
            batch_op.create_check_constraint(name, OLD_STATUSES)
            batch_op.drop_column("review_comment")
