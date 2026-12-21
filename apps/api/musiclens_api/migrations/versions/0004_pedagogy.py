"""pedagogy: insight feedback and listening scripts"""

import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'insight_feedback',
        sa.Column('project_id', sa.String(length=36), nullable=False),
        sa.Column('insight_id', sa.String(length=40), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=True),
        sa.Column('title', sa.String(length=200), nullable=True),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('updated_at', sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('project_id', 'insight_id'),
    )
    op.create_table(
        'listening_scripts',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('project_id', sa.String(length=36), nullable=False),
        sa.Column('run_id', sa.String(length=36), nullable=True),
        sa.Column('revision', sa.Integer(), nullable=True),
        sa.Column('fingerprint', sa.String(length=64), nullable=False),
        sa.Column('schema_version', sa.String(length=8), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('focus', sa.String(length=40), nullable=False),
        sa.Column('style', sa.String(length=20), nullable=False),
        sa.Column('level', sa.String(length=20), nullable=False),
        sa.Column('density', sa.String(length=20), nullable=False),
        sa.Column('generator', sa.String(length=20), nullable=False),
        sa.Column('author', sa.String(length=20), nullable=False),
        sa.Column('config', sa.JSON(), nullable=False),
        sa.Column('cues', sa.JSON(), nullable=False),
        sa.Column('limitations', sa.JSON(), nullable=False),
        sa.Column('state', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.String(length=40), nullable=False),
        sa.Column('updated_at', sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('listening_scripts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_listening_scripts_project_id'), ['project_id'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('listening_scripts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_listening_scripts_project_id'))
    op.drop_table('listening_scripts')
    op.drop_table('insight_feedback')
