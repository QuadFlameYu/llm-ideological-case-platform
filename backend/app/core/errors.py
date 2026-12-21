import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, code: int, message: str, http_status: int = 200, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data


def error_payload(code: int, message: str, data: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


def error_response(
    code: int,
    message: str,
    http_status: int = 200,
    data: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=http_status,
        content=error_payload(code, message, data),
        headers=headers,
    )


def _status_to_code(status_code: int) -> int:
    if status_code == 401:
        return 2000
    if status_code == 403:
        return 2001
    if status_code == 404:
        return 3000
    if status_code == 429:
        return 7001
    if status_code >= 500:
        return 7000
    return 1002


async def handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.code, exc.message, exc.http_status, exc.data)


async def handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else "请求处理失败"
    return error_response(_status_to_code(exc.status_code), message, exc.status_code, headers=exc.headers)


async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    missing = [e for e in errors if e.get("type") == "missing"]
    code = 1001 if missing and len(missing) == len(errors) else 1002
    parts = []
    for err in errors:
        loc = ".".join(str(item) for item in err.get("loc", []) if item != "body")
        parts.append(f"{loc}: {err.get('msg', '格式错误')}")
    return error_response(code, "参数校验失败：" + "; ".join(parts[:3]), 200)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("unhandled error method=%s path=%s", request.method, request.url.path, exc_info=exc)
    return error_response(7000, "服务器内部错误", 500)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(StarletteHTTPException, handle_http_exception)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)
