"""Preserve the original reviews table on upgrade."""

from alembic import op
import sqlalchemy as sa

revision = "001"
down_revision = None


def upgrade():
    existing = sa.inspect(op.get_bind()).get_table_names()
    if "reviews" not in existing:
        op.create_table(
            "reviews",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("payload", sa.Text, nullable=False),
        )
    if "repositories" not in existing:
        op.create_table(
            "repositories",
            sa.Column("name", sa.String(200), primary_key=True),
            sa.Column("github_id", sa.String(30), unique=True, nullable=False),
            sa.Column("installation", sa.String(30), nullable=False),
        )
    if "jobs" not in existing:
        op.create_table(
            "jobs",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column(
                "repository",
                sa.String(200),
                sa.ForeignKey("repositories.name"),
                nullable=False,
            ),
            sa.Column("number", sa.Integer, nullable=False),
            sa.Column("sha", sa.String(64), nullable=False),
            sa.Column("status", sa.String(40), nullable=False),
            sa.Column("review_id", sa.String(36), sa.ForeignKey("reviews.id")),
        )
    if "publications" not in existing:
        op.create_table(
            "publications",
            sa.Column(
                "review_id",
                sa.String(36),
                sa.ForeignKey("reviews.id"),
                primary_key=True,
            ),
            sa.Column("status", sa.String(30), nullable=False),
            sa.Column("url", sa.Text),
        )


def downgrade():
    for table in ("publications", "jobs", "repositories"):
        op.drop_table(table)
