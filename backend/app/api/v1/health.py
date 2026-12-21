"""健康检查接口。"""

from typing import Literal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from app.core.response import ok
from app.services import ai_engine

router = APIRouter()


class HealthResponse(BaseModel):
    """健康检查响应。"""

    status: Literal["ok"] = Field(description="服务状态", examples=["ok"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    tags=["系统"],
    summary="检查服务健康状态",
    description="检查业务后端进程是否正常响应，不检查 PostgreSQL 或 MaxKB。",
    response_description="服务正常响应",
)
async def health_check() -> HealthResponse:
    """返回业务后端的存活状态。"""
    return HealthResponse(status="ok")


@router.get("/health/llm", tags=["系统"], summary="查看大模型配置状态")
async def llm_status(request: Request) -> dict:
    settings = request.app.state.settings
    configured = ai_engine.llm_configured(settings)
    return ok(
        {
            "provider": settings.llm_provider,
            "configured": configured,
            "mode": "llm" if configured else "builtin",
            "model": (settings.llm_model or "deepseek-chat") if configured else None,
            "base_url": str(settings.llm_base_url) if configured else None,
        }
    )
