from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.core.deps import CurrentUser, SessionDep
from app.core.errors import ApiError
from app.core.response import ok
from app.core.security import create_access_token, hash_password, verify_password
from app.core.validators import validate_password
from app.models import User
from app.services.audit import add_audit
from app.services.cases import iso, now_utc

router = APIRouter(tags=["账号与权限"])


def user_public(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "username": user.username,
        "nickname": user.nickname,
        "role": user.role,
        "status": user.status,
        "must_change_password": user.must_change_password,
        "created_at": iso(user.created_at),
    }


class LoginBody(BaseModel):
    username: str | None = None
    password: str | None = None


class PasswordBody(BaseModel):
    old_password: str | None = None
    new_password: str | None = None


@router.post("/auth/login", summary="登录")
async def login(body: LoginBody, request: Request, session: SessionDep) -> dict[str, Any]:
    if not body.username or not body.password:
        raise ApiError(1001, "请输入用户名和密码", 200)
    settings = request.app.state.settings
    username = body.username.strip()
    user = (await session.execute(select(User).where(User.username == username))).scalar_one_or_none()
    client_ip = request.client.host if request.client else None
    now = now_utc()
    if user is None:
        add_audit(
            session,
            operator_id=None,
            action="login_failed",
            target_type="user",
            target_id=username,
            detail={"reason": "user_not_found"},
            ip_address=client_ip,
        )
        await session.commit()
        raise ApiError(2000, "用户名或密码错误", 401)
    if user.locked_until is not None and user.locked_until > now:
        raise ApiError(7001, "登录失败次数过多，请稍后重试", 429)
    if not verify_password(body.password, user.password_hash):
        user.failed_login_count += 1
        count = user.failed_login_count
        if count >= 5:
            user.locked_until = now + timedelta(minutes=10)
            user.failed_login_count = 0
        add_audit(
            session,
            operator_id=None,
            action="login_failed",
            target_type="user",
            target_id=user.username,
            detail={"reason": "bad_password", "count": count},
            ip_address=client_ip,
        )
        await session.commit()
        raise ApiError(2000, "用户名或密码错误", 401)
    if user.status == "frozen":
        raise ApiError(2002, "账号已被冻结，请联系管理员", 403)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    await session.commit()
    token = create_access_token(
        str(user.id),
        user.role,
        user.token_version,
        settings.access_token_expire_minutes,
        settings.secret_key.get_secret_value(),
    )
    return ok(
        {
            "token": token,
            "expires_in": settings.access_token_expire_minutes * 60,
            "user": user_public(user),
        }
    )


@router.post("/auth/logout", summary="退出登录")
async def logout(request: Request, user: CurrentUser, session: SessionDep) -> dict[str, Any]:
    client_ip = request.client.host if request.client else None
    add_audit(session, operator_id=user.id, action="logout", target_type="user", target_id=str(user.id), ip_address=client_ip)
    await session.commit()
    return ok(None)


@router.get("/users/me", summary="获取本人信息")
async def get_me(user: CurrentUser) -> dict[str, Any]:
    return ok(user_public(user))


@router.patch("/users/me", summary="修改本人信息")
async def update_me(body: dict[str, Any], user: CurrentUser, session: SessionDep) -> dict[str, Any]:
    allowed = {"nickname"}
    extra = [key for key in body if key not in allowed]
    if extra:
        raise ApiError(4000, "不允许修改字段：" + "、".join(extra), 200)
    nickname = body.get("nickname")
    if nickname is None or not isinstance(nickname, str) or not nickname.strip() or len(nickname.strip()) > 64:
        raise ApiError(1002, "昵称长度应为 1-64 个字符", 200)
    user.nickname = nickname.strip()
    user.updated_at = now_utc()
    await session.commit()
    return ok(user_public(user))


@router.put("/users/me/password", summary="修改本人密码")
async def change_password(body: PasswordBody, request: Request, user: CurrentUser, session: SessionDep) -> dict[str, Any]:
    if not body.old_password or not body.new_password:
        raise ApiError(1001, "请填写原密码与新密码", 200)
    validate_password(body.new_password)
    if not verify_password(body.old_password, user.password_hash):
        raise ApiError(4002, "原密码不正确", 200)
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.token_version += 1
    user.updated_at = now_utc()
    client_ip = request.client.host if request.client else None
    add_audit(session, operator_id=user.id, action="password_change", target_type="user", target_id=str(user.id), ip_address=client_ip)
    await session.commit()
    return ok(None)
