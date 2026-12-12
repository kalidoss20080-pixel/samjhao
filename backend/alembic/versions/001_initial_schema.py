"""Initial SAMJHAO schema

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-12
"""
from alembic import op
from sqlalchemy import inspect

from app.database import Base
import app.models  # noqa: F401

revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing = set(inspector.get_table_names())
    # Create any missing tables idempotently so both fresh Postgres and existing DBs succeed
    tables_to_create = [t for name, t in Base.metadata.tables.items() if name not in existing]
    if tables_to_create:
        Base.metadata.create_all(bind=bind, tables=tables_to_create)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
