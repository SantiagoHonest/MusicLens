"""research laboratory: sessions, investigations and hypotheses"""

import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def _json(name: str) -> sa.Column:
    return sa.Column(name, sa.JSON(), nullable=False)


def upgrade() -> None:
    op.create_table(
        'research_sessions',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('project_id', sa.String(length=36), nullable=True),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('learning_goal', sa.Text(), nullable=False),
        _json('expected'), _json('context'), _json('questions'), _json('perspectives'), _json('plan'),
        _json('conclusions'), _json('observations'), _json('links'),
        sa.Column('author', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.String(length=40), nullable=False),
        sa.Column('updated_at', sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_research_sessions_project_id', 'research_sessions', ['project_id'])
    op.create_table(
        'investigations',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('project_id', sa.String(length=36), nullable=False),
        sa.Column('session_id', sa.String(length=36), nullable=True),
        sa.Column('hypothesis_id', sa.String(length=36), nullable=True),
        sa.Column('analyzer', sa.String(length=40), nullable=False),
        _json('params'),
        sa.Column('origin', sa.String(length=20), nullable=False),
        sa.Column('purpose', sa.Text(), nullable=False),
        _json('context_refs'),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('job_id', sa.String(length=36), nullable=True),
        sa.Column('run_id', sa.String(length=36), nullable=True),
        sa.Column('version', sa.String(length=20), nullable=True),
        _json('summary'),
        sa.Column('supersedes', sa.String(length=36), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['session_id'], ['research_sessions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_investigations_project_id', 'investigations', ['project_id'])
    op.create_index('ix_investigations_session_id', 'investigations', ['session_id'])
    op.create_index('ix_investigations_hypothesis_id', 'investigations', ['hypothesis_id'])
    op.create_table(
        'hypotheses',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('session_id', sa.String(length=36), nullable=True),
        sa.Column('project_id', sa.String(length=36), nullable=True),
        sa.Column('question', sa.Text(), nullable=False),
        sa.Column('claim', sa.Text(), nullable=False),
        sa.Column('start', sa.Float(), nullable=True),
        sa.Column('end', sa.Float(), nullable=True),
        _json('entities'), _json('context_refs'), _json('supporting'), _json('contradicting'), _json('pending'),
        _json('alternatives'), _json('limitations'), _json('validations'), _json('observations'),
        sa.Column('status', sa.String(length=20), nullable=False),
        _json('history'),
        sa.Column('author', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.String(length=40), nullable=False),
        sa.Column('updated_at', sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['research_sessions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_hypotheses_session_id', 'hypotheses', ['session_id'])
    op.create_index('ix_hypotheses_project_id', 'hypotheses', ['project_id'])


def downgrade() -> None:
    op.drop_table('hypotheses')
    op.drop_table('investigations')
    op.drop_table('research_sessions')
