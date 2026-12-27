"""Record bounded review attempts and recoverable publication leases."""

from alembic import op
import sqlalchemy as sa

revision = "002"
down_revision = "001"


def upgrade():
    for table, name, default in (
        ("jobs", "attempts", "1"),
        ("jobs", "updated", "0"),
        ("publications", "updated", "0"),
    ):
        if name not in {
            c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)
        }:
            op.add_column(
                table,
                sa.Column(name, sa.Integer(), nullable=False, server_default=default),
            )


def downgrade():
    op.drop_column("jobs", "attempts")
    for table in ("jobs", "publications"):
        op.drop_column(table, "updated")
