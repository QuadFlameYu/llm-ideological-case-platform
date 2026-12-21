from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


def add_audit(
    session: AsyncSession,
    *,
    operator_id: UUID | None,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    detail: Any = None,
    ip_address: str | None = None,
) -> AuditLog:
    log = AuditLog(
        operator_id=operator_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
        ip_address=ip_address,
    )
    session.add(log)
    return log
