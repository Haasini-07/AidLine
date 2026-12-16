"""add persisted Groq vision analysis to evidence

Revision ID: 9f42d181c7a4
Revises: 7b91f0d2a6e1
Create Date: 2026-09-26
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '9f42d181c7a4'
down_revision: Union[str, Sequence[str], None] = '7b91f0d2a6e1'
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {c['name'] for c in insp.get_columns(table)}


def _add(table: str, column: sa.Column) -> None:
    if column.name not in _columns(table):
        op.add_column(table, column)


def upgrade() -> None:
    if 'evidence' not in sa.inspect(op.get_bind()).get_table_names():
        return
    _add('evidence', sa.Column('ai_analysis_state', sa.String(), nullable=True))
    _add('evidence', sa.Column('ai_summary', sa.Text(), nullable=True))
    _add('evidence', sa.Column('ai_issue_type', sa.String(), nullable=True))
    _add('evidence', sa.Column('ai_severity', sa.String(), nullable=True))
    _add('evidence', sa.Column('ai_access_assessment', sa.String(), nullable=True))
    _add('evidence', sa.Column('ai_observations_json', sa.Text(), nullable=True))
    _add('evidence', sa.Column('ai_confidence', sa.Float(), nullable=True))
    _add('evidence', sa.Column('ai_model', sa.String(), nullable=True))
    _add('evidence', sa.Column('ai_analyzed_at', sa.DateTime(timezone=True), nullable=True))
    op.execute("UPDATE evidence SET ai_analysis_state = COALESCE(ai_analysis_state, 'NOT_ANALYZED'), ai_summary = COALESCE(ai_summary, ''), ai_observations_json = COALESCE(ai_observations_json, '[]')")


def downgrade() -> None:
    # Non-destructive for hackathon/demo databases.
    pass
