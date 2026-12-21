from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import func, or_, select

from app.api.v1.auth import user_public
from app.core.deps import AdminUser, SessionDep
from app.core.errors import ApiError
from app.core.response import ok
from app.core.security import generate_temp_password, hash_password
from app.core.validators import validate_password
from app.models import AuditLog, User
from app.services.audit import add_audit
from app.services.cases import iso, now_utc, parse_sort

router = APIRouter(tags=["账号与权限"])


class CreateUserBody(BaseModel):
    username: str | None = None
    nickname: str | None = None
    password: str | None = None
    role: str | None = "student"


class PatchUserBody(BaseModel):
    role: str | None = None
    status: str | None = None


@router.get("/users", summary="管理员查询用户列表")
async def list_users(
    user: AdminUser,
    session: SessionDep,
    page: int = 1,
    size: int = 10,
    keyword: str | None = None,
    role: str | None = None,
    status: str | None = None,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("created_at", "username"), "created_at,desc")
    statement = select(User)
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        statement = statement.where(or_(User.username.ilike(like), User.nickname.ilike(like)))
    if role:
        if role not in ("student", "teacher", "admin"):
            raise ApiError(1002, "role 取值非法", 200)
        statement = statement.where(User.role == role)
    if status:
        if status not in ("active", "frozen"):
            raise ApiError(1002, "status 取值非法", 200)
        statement = statement.where(User.status == status)
    for field, descending in pairs:
        column = User.created_at if field == "created_at" else User.username
        statement = statement.order_by(column.desc() if descending else column.asc())
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).scalars().all()
    records = [
        {
            "id": str(item.id),
            "username": item.username,
            "nickname": item.nickname,
            "role": item.role,
            "status": item.status,
            "created_at": iso(item.created_at),
        }
        for item in rows
    ]
    return ok({"records": records, "total": total, "page": page, "size": size})


@router.post("/users", summary="管理员创建账号")
async def create_user(body: CreateUserBody, request: Request, user: AdminUser, session: SessionDep) -> dict[str, Any]:
    username = (body.username or "").strip()
    if not username:
        raise ApiError(1001, "请填写登录名", 200)
    if len(username) > 64 or len(username) < 2:
        raise ApiError(1002, "登录名长度应为 2-64 个字符", 200)
    if not body.password:
        raise ApiError(1001, "请填写初始密码", 200)
    validate_password(body.password)
    role = body.role or "student"
    if role not in ("student", "teacher", "admin"):
        raise ApiError(1002, "role 取值非法", 200)
    existing = (await session.execute(select(User).where(User.username == username))).scalar_one_or_none()
    if existing is not None:
        raise ApiError(4003, "用户名已存在", 200)
    nickname = (body.nickname or username).strip()[:64]
    created = User(
        username=username,
        nickname=nickname,
        password_hash=hash_password(body.password),
        role=role,
        status="active",
    )
    session.add(created)
    await session.flush()
    client_ip = request.client.host if request.client else None
    add_audit(
        session,
        operator_id=user.id,
        action="user_create",
        target_type="user",
        target_id=str(created.id),
        detail={"username": username, "role": role},
        ip_address=client_ip,
    )
    await session.commit()
    return ok(user_public(created))


@router.patch("/users/{user_id}", summary="调整角色或冻结账号")
async def patch_user(user_id: str, body: PatchUserBody, request: Request, user: AdminUser, session: SessionDep) -> dict[str, Any]:
    try:
        target_id = UUID(user_id)
    except ValueError:
        raise ApiError(3000, "用户不存在", 404)
    target = await session.get(User, target_id)
    if target is None:
        raise ApiError(3000, "用户不存在", 404)
    client_ip = request.client.host if request.client else None
    if body.role is not None:
        if body.role not in ("student", "teacher"):
            raise ApiError(4000, "role 仅可在 student 与 teacher 之间调整", 200)
        if target.id == user.id:
            raise ApiError(4000, "不能修改自己的角色", 200)
        if target.role == "admin":
            raise ApiError(4000, "不能调整管理员账号的角色", 200)
        if body.role != target.role:
            old_role = target.role
            target.role = body.role
            target.token_version += 1
            add_audit(
                session,
                operator_id=user.id,
                action="role_change",
                target_type="user",
                target_id=str(target.id),
                detail=f"{old_role} -> {body.role}",
                ip_address=client_ip,
            )
    if body.status is not None:
        if body.status not in ("active", "frozen"):
            raise ApiError(4000, "status 取值非法", 200)
        if target.id == user.id:
            raise ApiError(4000, "不能冻结自己的账号", 200)
        if body.status != target.status:
            target.status = body.status
            target.token_version += 1
            action = "freeze" if body.status == "frozen" else "unfreeze"
            add_audit(
                session,
                operator_id=user.id,
                action=action,
                target_type="user",
                target_id=str(target.id),
                detail=f"status -> {body.status}",
                ip_address=client_ip,
            )
    target.updated_at = now_utc()
    await session.commit()
    return ok(user_public(target))


@router.post("/users/{user_id}/reset-password", summary="重置账号密码")
async def reset_password(user_id: str, request: Request, user: AdminUser, session: SessionDep) -> dict[str, Any]:
    try:
        target_id = UUID(user_id)
    except ValueError:
        raise ApiError(3000, "用户不存在", 404)
    target = await session.get(User, target_id)
    if target is None:
        raise ApiError(3000, "用户不存在", 404)
    temporary = generate_temp_password(12)
    target.password_hash = hash_password(temporary)
    target.must_change_password = True
    target.token_version += 1
    target.failed_login_count = 0
    target.locked_until = None
    target.updated_at = now_utc()
    client_ip = request.client.host if request.client else None
    add_audit(
        session,
        operator_id=user.id,
        action="reset_password",
        target_type="user",
        target_id=str(target.id),
        detail={"username": target.username},
        ip_address=client_ip,
    )
    await session.commit()
    return ok({"temporary_password": temporary})


def _date_range(date_from: str | None, date_to: str | None) -> tuple[datetime | None, datetime | None]:
    start = end = None
    if date_from:
        try:
            start = datetime.strptime(date_from, "%Y%m%d").replace(tzinfo=timezone.utc)
        except ValueError:
            raise ApiError(1002, "date_from 格式应为 YYYYMMDD", 200)
    if date_to:
        try:
            end = datetime.strptime(date_to, "%Y%m%d").replace(tzinfo=timezone.utc) + timedelta(days=1)
        except ValueError:
            raise ApiError(1002, "date_to 格式应为 YYYYMMDD", 200)
    return start, end


@router.get("/audit-logs", summary="查询关键操作记录")
async def audit_logs(
    user: AdminUser,
    session: SessionDep,
    operator: str | None = None,
    action: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("created_at",), "created_at,desc")
    statement = select(AuditLog, User.username).outerjoin(User, User.id == AuditLog.operator_id)
    if operator and operator.strip():
        op = operator.strip()
        like = f"%{op}%"
        statement = statement.where(or_(User.username.ilike(like), AuditLog.operator_id.cast(str).ilike(like)))
    if action and action.strip():
        statement = statement.where(AuditLog.action == action.strip())
    start, end = _date_range(date_from, date_to)
    if start is not None:
        statement = statement.where(AuditLog.created_at >= start)
    if end is not None:
        statement = statement.where(AuditLog.created_at < end)
    for _, descending in pairs:
        statement = statement.order_by(AuditLog.created_at.desc() if descending else AuditLog.created_at.asc())
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).all()
    records = [
        {
            "id": str(log.id),
            "operator_name": username or "匿名",
            "action": log.action,
            "target_type": log.target_type,
            "target_id": log.target_id,
            "detail": log.detail,
            "created_at": iso(log.created_at),
        }
        for log, username in rows
    ]
    return ok({"records": records, "total": total, "page": page, "size": size})
