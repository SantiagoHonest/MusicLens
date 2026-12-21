"""studio: derived results, findings, presentations, experiments and learning sessions"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _project_fk() -> sa.Column:
    return sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)


def upgrade() -> None:
    op.create_table(
        "derived_results",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("run_id", sa.String(36), sa.ForeignKey("analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analyzer", sa.String(40), nullable=False),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_derived_results_run_id", "derived_results", ["run_id"])
    op.create_table(
        "findings",
        sa.Column("id", sa.String(36), primary_key=True),
        _project_fk(),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("dimension", sa.String(40)),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("concept", sa.String(200)),
        sa.Column("application", sa.Text()),
        sa.Column("start", sa.Float()),
        sa.Column("end", sa.Float()),
        sa.Column("elements", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.String(10)),
        sa.Column("limitations", sa.JSON(), nullable=False),
        sa.Column("visualization", sa.String(40)),
        sa.Column("presentation_id", sa.String(36)),
        sa.Column("experiment_id", sa.String(36)),
        sa.Column("learning_session_id", sa.String(36)),
        sa.Column("author", sa.String(20), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_findings_project_id", "findings", ["project_id"])
    op.create_table(
        "presentations",
        sa.Column("id", sa.String(36), primary_key=True),
        _project_fk(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("author", sa.String(20), nullable=False),
        sa.Column("saved", sa.Boolean(), nullable=False),
        sa.Column("presented_at", sa.String(40)),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_presentations_project_id", "presentations", ["project_id"])
    op.create_table(
        "experiments",
        sa.Column("id", sa.String(36), primary_key=True),
        _project_fk(),
        sa.Column("type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("saved", sa.Boolean(), nullable=False),
        sa.Column("author", sa.String(20), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_experiments_project_id", "experiments", ["project_id"])
    op.create_table(
        "learning_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        _project_fk(),
        sa.Column("path_id", sa.String(40)),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("steps", sa.JSON(), nullable=False),
        sa.Column("current", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("summary", sa.Text()),
        sa.Column("author", sa.String(20), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("updated_at", sa.String(40), nullable=False),
    )
    op.create_index("ix_learning_sessions_project_id", "learning_sessions", ["project_id"])


def downgrade() -> None:
    for table in ("learning_sessions", "experiments", "presentations", "findings", "derived_results"):
        op.drop_table(table)
