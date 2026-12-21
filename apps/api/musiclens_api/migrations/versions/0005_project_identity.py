"""project identity: descriptive metadata of the work, separate from the technical facts"""

import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'project_identity',
        sa.Column('project_id', sa.String(length=36), nullable=False),
        sa.Column('work_title', sa.String(length=300), nullable=True),
        sa.Column('composer', sa.String(length=300), nullable=True),
        sa.Column('album', sa.String(length=300), nullable=True),
        sa.Column('year', sa.Integer(), nullable=True),
        sa.Column('version', sa.String(length=300), nullable=True),
        sa.Column('authorship', sa.String(length=10), nullable=False),
        sa.Column('external_refs', sa.JSON(), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('import_source', sa.String(length=20), nullable=False),
        sa.Column('capture_integrity', sa.JSON(), nullable=False),
        sa.Column('provenance', sa.JSON(), nullable=False),
        sa.Column('proposals', sa.JSON(), nullable=False),
        sa.Column('updated_at', sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('project_id'),
    )


def downgrade() -> None:
    op.drop_table('project_identity')
