"""baseline schema + append-only audit triggers

Revision ID: 0001
Revises:
"""
from alembic import op

from app import models  # noqa: F401
from app.database import Base
from app.db_setup import install_audit_triggers

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # Baseline snapshot. Every later schema change must be its own `alembic revision --autogenerate`.
    Base.metadata.create_all(bind=bind)
    install_audit_triggers(bind)


def downgrade() -> None:
    raise RuntimeError("Baseline migration cannot be downgraded (audit_log is append-only)")
