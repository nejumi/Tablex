"""Preserve the numeric split design without altering existing approved evaluations."""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0004_split_parameters"
down_revision = "0003_agent_transcript_sequences"
branch_labels = None
depends_on = None

TABLES = ("evaluation_candidates", "evaluation_specs")


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for table in TABLES:
        if "split_params_json" not in {c["name"] for c in inspector.get_columns(table)}:
            op.add_column(table, sa.Column("split_params_json", sa.Text(), nullable=False, server_default="{}"))


def downgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "split_params_json")
