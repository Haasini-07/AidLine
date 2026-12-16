"""repair persistence schema on pre-existing demo databases

Revision ID: 7b91f0d2a6e1
Revises: 48c535961d2d
Create Date: 2026-09-26
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '7b91f0d2a6e1'
down_revision: Union[str, Sequence[str], None] = '48c535961d2d'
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
    # Earlier hackathon builds already had some of these tables. The initial
    # Alembic migration intentionally used CREATE TABLE IF NOT EXISTS, which
    # cannot add columns to an existing SQLite table. Repair those schemas in
    # place so persistence upgrades do not break /api/access-constraints and,
    # by extension, the whole Control/Responder UI.
    if 'access_constraints' in sa.inspect(op.get_bind()).get_table_names():
        _add('access_constraints', sa.Column('area', sa.String(), nullable=True))
        _add('access_constraints', sa.Column('note', sa.Text(), nullable=True))
        _add('access_constraints', sa.Column('reported_by', sa.String(), nullable=True))
        _add('access_constraints', sa.Column('evidence_id', sa.String(), nullable=True))
        _add('access_constraints', sa.Column('latitude', sa.Float(), nullable=True))
        _add('access_constraints', sa.Column('longitude', sa.Float(), nullable=True))
        _add('access_constraints', sa.Column('evidence_state', sa.String(), nullable=True))
        _add('access_constraints', sa.Column('verification_note', sa.Text(), nullable=True))
        _add('access_constraints', sa.Column('verified_by', sa.String(), nullable=True))
        _add('access_constraints', sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True))
        _add('access_constraints', sa.Column('created_at', sa.DateTime(timezone=True), nullable=True))
        op.execute("UPDATE access_constraints SET area = COALESCE(area, ''), note = COALESCE(note, ''), reported_by = COALESCE(reported_by, 'Field report'), evidence_state = COALESCE(evidence_state, 'FIELD_REPORTED'), verification_note = COALESCE(verification_note, '')")

    if 'evidence' in sa.inspect(op.get_bind()).get_table_names():
        _add('evidence', sa.Column('verification_state', sa.String(), nullable=True))
        _add('evidence', sa.Column('sha256', sa.String(), nullable=True))
        _add('evidence', sa.Column('original_filename', sa.String(), nullable=True))
        _add('evidence', sa.Column('stored_filename', sa.String(), nullable=True))
        _add('evidence', sa.Column('mime_type', sa.String(), nullable=True))
        _add('evidence', sa.Column('size_bytes', sa.Integer(), nullable=True))
        _add('evidence', sa.Column('latitude', sa.Float(), nullable=True))
        _add('evidence', sa.Column('longitude', sa.Float(), nullable=True))
        _add('evidence', sa.Column('captured_at', sa.DateTime(timezone=True), nullable=True))
        _add('evidence', sa.Column('created_at', sa.DateTime(timezone=True), nullable=True))
        op.execute("UPDATE evidence SET verification_state = COALESCE(verification_state, 'UNVERIFIED')")

    if 'bridge_messages' in sa.inspect(op.get_bind()).get_table_names():
        _add('bridge_messages', sa.Column('sender_id', sa.String(), nullable=True))
        _add('bridge_messages', sa.Column('created_at', sa.DateTime(timezone=True), nullable=True))
        op.execute("UPDATE bridge_messages SET sender_id = COALESCE(sender_id, sender_role, 'UNKNOWN')")


def downgrade() -> None:
    # Repair migration is intentionally non-destructive on downgrade: dropping
    # recovered columns could destroy data from older hackathon builds.
    pass
