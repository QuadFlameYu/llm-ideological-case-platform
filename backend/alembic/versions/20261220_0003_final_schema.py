"""rebuild final schema

Revision ID: 20261220_0003
Revises: 20261117_0002
Create Date: 2026-12-20
"""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import text

revision: str = "20261220_0003"
down_revision: str | Sequence[str] | None = "20261117_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_TABLES = (
    "ai_records",
    "ask_records",
    "favorites",
    "cases",
    "audit_logs",
    "tags",
    "professions",
    "users",
)


def upgrade() -> None:
    bind = op.get_bind()
    for table in OLD_TABLES:
        op.execute(text(f'DROP TABLE IF EXISTS "{table}" CASCADE'))
    from app.db.base import Base
    from app.models import entities

    _ = entities
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    from app.db.base import Base
    from app.models import entities

    _ = entities
    Base.metadata.drop_all(bind=bind)
