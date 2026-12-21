from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.core.security import decode_access_token
from app.db.session import get_db_session
from app.models import User

SessionDep = Annotated[AsyncSession, Depends(get_db_session)]

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "student": {"auth:self", "case:read", "qa:ask"},
    "teacher": {
        "auth:self",
        "case:read",
        "qa:ask",
        "ai:generate",
        "case:own:write",
        "case:export",
    },
    "admin": {
        "auth:self",
        "case:read",
        "qa:ask",
        "ai:generate",
        "case:own:write",
        "case:export",
        "case:review",
        "case:admin",
        "case:import",
        "admin:manage",
    },
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


def permissions_for(role: str) -> list[str]:
    return sorted(ROLE_PERMISSIONS.get(role, set()))


def _extract_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


async def get_current_user(
    request: Request,
    session: SessionDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    cached = getattr(request.state, "current_user", None)
    if cached is not None:
        return cached
    token = _extract_token(authorization)
    if token is None:
        raise ApiError(2000, "未登录或登录已失效", 401)
    settings = request.app.state.settings
    payload = decode_access_token(token, settings.secret_key.get_secret_value())
    if payload is None:
        raise ApiError(2000, "未登录或登录已失效", 401)
    try:
        user_id = UUID(str(payload.get("sub")))
    except (ValueError, TypeError):
        raise ApiError(2000, "未登录或登录已失效", 401)
    user = await session.get(User, user_id)
    if user is None:
        raise ApiError(2000, "未登录或登录已失效", 401)
    if user.status == "frozen":
        raise ApiError(2002, "账号已被冻结，请联系管理员", 403)
    if payload.get("token_version") != user.token_version or payload.get("role") != user.role:
        raise ApiError(2000, "登录已失效，请重新登录", 401)
    if user.must_change_password:
        prefix = settings.api_v1_prefix
        path = request.url.path
        relative = path[len(prefix):] if path.startswith(prefix) else path
        method = request.method.upper()
        allowed = (
            (relative == "/users/me" and method in ("GET", "PATCH"))
            or (relative == "/users/me/password" and method == "PUT")
            or (relative == "/auth/logout" and method == "POST")
        )
        if not allowed:
            raise ApiError(4000, "请先修改初始密码", 200)
    request.state.current_user = user
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(permission: str) -> Callable[..., Awaitable[User]]:
    async def dependency(user: CurrentUser) -> User:
        if not has_permission(user.role, permission):
            raise ApiError(2001, "无权限执行该操作", 403)
        return user

    return dependency


AdminUser = Annotated[User, Depends(require_permission("admin:manage"))]
Reviewer = Annotated[User, Depends(require_permission("case:review"))]
CaseAdmin = Annotated[User, Depends(require_permission("case:admin"))]
Importer = Annotated[User, Depends(require_permission("case:import"))]
CaseReader = Annotated[User, Depends(require_permission("case:read"))]
CaseWriter = Annotated[User, Depends(require_permission("case:own:write"))]
Exporter = Annotated[User, Depends(require_permission("case:export"))]
AiUser = Annotated[User, Depends(require_permission("ai:generate"))]
