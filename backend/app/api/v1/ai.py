import asyncio
import json
from typing import Any, AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.deps import AiUser, CurrentUser, SessionDep
from app.core.errors import ApiError
from app.core.ratelimit import rate_limiter
from app.core.response import ok
from app.models import AiGenerationRecord, Case, CaseVersion, QaRecord
from app.services import ai as ai_service
from app.services.cases import find_case, formal_version, iso, now_utc, parse_sort
from app.services.dicts import load_professions_by_name, load_tags_by_name, version_relations

router = APIRouter(tags=["AI 能力"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def _format_sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _sse_stream(events: AsyncIterator[tuple[str, dict[str, Any]]], on_close=None):
    iterator = events.__aiter__()
    pending: asyncio.Future | None = None
    try:
        while True:
            if pending is None:
                pending = asyncio.ensure_future(iterator.__anext__())
            done, _ = await asyncio.wait({pending}, timeout=15.0)
            if not done:
                yield ": ping\n\n"
                continue
            task = pending
            pending = None
            try:
                event, data = task.result()
            except StopAsyncIteration:
                break
            yield _format_sse(event, data)
    finally:
        if pending is not None and not pending.done():
            pending.cancel()
        if on_close is not None:
            on_close()


class GenerateBody(BaseModel):
    ideological_elements: list[str] | None = None
    profession: list[str] | None = None
    keywords: list[str] | None = None


class AskBody(BaseModel):
    question: str | None = None


@router.post("/ai/generate", summary="AI 案例生成（SSE）")
async def generate(body: GenerateBody, request: Request, user: AiUser, session: SessionDep) -> StreamingResponse:
    if not body.ideological_elements:
        raise ApiError(1001, "请选择思政方向", 200)
    if not body.profession:
        raise ApiError(1001, "请选择适用专业", 200)
    tags = await load_tags_by_name(session)
    professions = await load_professions_by_name(session)
    ideological_names: list[str] = []
    for name in body.ideological_elements:
        tag = tags.get(name)
        if tag is None or not tag.is_active or tag.level != 1:
            raise ApiError(1002, f"思政方向取值非法：{name}", 200)
        if name not in ideological_names:
            ideological_names.append(name)
    profession_names: list[str] = []
    for name in body.profession:
        profession = professions.get(name)
        if profession is None or not profession.is_active:
            raise ApiError(1002, f"专业取值非法：{name}", 200)
        if name not in profession_names:
            profession_names.append(name)
    keywords = [str(item).strip() for item in (body.keywords or []) if str(item).strip()][:10]
    params = {
        "ideological_elements": ideological_names,
        "profession": profession_names,
        "keywords": keywords,
    }
    settings = request.app.state.settings
    per_minute = getattr(settings, "rate_limit_generate_per_minute", 3)
    per_day = getattr(settings, "rate_limit_generate_per_day", 20)
    rate_limiter.check(str(user.id), "generate", per_minute, per_day)
    rate_limiter.acquire_stream(str(user.id))
    session_factory = request.app.state.database.session_factory
    events = ai_service.generate_events(session_factory, settings, user.id, params)
    return StreamingResponse(
        _sse_stream(events, on_close=lambda: rate_limiter.release_stream(str(user.id))),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@router.get("/ai/records", summary="我的生成记录")
async def list_records(
    user: AiUser,
    session: SessionDep,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("created_at",), "created_at,desc")
    statement = select(AiGenerationRecord).where(
        AiGenerationRecord.user_id == user.id, AiGenerationRecord.deleted_at.is_(None)
    )
    for _, descending in pairs:
        statement = statement.order_by(
            AiGenerationRecord.created_at.desc() if descending else AiGenerationRecord.created_at.asc()
        )
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).scalars().all()
    saved_ids = [record.saved_case_id for record in rows if record.saved_case_id is not None]
    code_map: dict[Any, str] = {}
    if saved_ids:
        cases = (await session.execute(select(Case).where(Case.id.in_(saved_ids)))).scalars().all()
        code_map = {case.id: case.case_code for case in cases}
    records = []
    for record in rows:
        params = record.input_params or {}
        evaluation = record.evaluation or {}
        records.append(
            {
                "id": str(record.id),
                "ideological_elements": params.get("ideological_elements") or [],
                "profession": params.get("profession") or [],
                "keywords": params.get("keywords") or [],
                "total_score": evaluation.get("total"),
                "status": "saved" if record.saved_case_id else "generated",
                "case_id": code_map.get(record.saved_case_id) if record.saved_case_id else None,
                "created_at": iso(record.created_at),
            }
        )
    return ok({"records": records, "total": total, "page": page, "size": size})


async def _get_owned_record(session, user, record_id: str) -> AiGenerationRecord:
    try:
        rid = UUID(record_id)
    except ValueError:
        raise ApiError(3000, "生成记录不存在", 404)
    record = await session.get(AiGenerationRecord, rid)
    if record is None or record.deleted_at is not None:
        raise ApiError(3000, "生成记录不存在", 404)
    if record.user_id != user.id:
        raise ApiError(2001, "无权访问他人的生成记录", 403)
    return record


def _record_detail(record: AiGenerationRecord, case_code: str | None) -> dict[str, Any]:
    result_data = record.result_data or {}
    return {
        "id": str(record.id),
        "request": record.input_params or {},
        "result": {"title": result_data.get("title", ""), "content": record.result_content or "", "data": result_data},
        "references": record.references or [],
        "evaluation": record.evaluation or {},
        "status": "saved" if record.saved_case_id else "generated",
        "case_id": case_code,
        "created_at": iso(record.created_at),
    }


@router.get("/ai/records/{record_id}", summary="生成记录详情")
async def record_detail(record_id: str, user: AiUser, session: SessionDep) -> dict[str, Any]:
    record = await _get_owned_record(session, user, record_id)
    case_code = None
    if record.saved_case_id:
        case = await session.get(Case, record.saved_case_id)
        case_code = case.case_code if case else None
    return ok(_record_detail(record, case_code))


@router.delete("/ai/records/{record_id}", summary="删除生成记录")
async def delete_record(record_id: str, user: AiUser, session: SessionDep) -> dict[str, Any]:
    record = await _get_owned_record(session, user, record_id)
    record.deleted_at = now_utc()
    await session.commit()
    return ok(None)


@router.post("/ai/ask/{case_ref}", summary="AI 智能问答（SSE）")
async def ask(case_ref: str, body: AskBody, request: Request, user: CurrentUser, session: SessionDep) -> StreamingResponse:
    question = (body.question or "").strip()
    if not question:
        raise ApiError(1001, "请输入问题", 200)
    if len(question) > 2000:
        raise ApiError(1002, "问题长度不能超过 2000 字", 200)
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在或未发布", 404)
    version = await formal_version(session, case.id)
    if version is None or version.review_status != "published":
        raise ApiError(3000, "案例不存在或未发布", 404)
    relations = await version_relations(session, [version.id])
    rel = relations[version.id]
    context = ai_service.ask_context(version, rel)
    references = ai_service.build_references(version, rel, question)
    settings = request.app.state.settings
    rate_limiter.check(str(user.id), "ask", getattr(settings, "rate_limit_ask_per_minute", 10), None)
    session_factory = request.app.state.database.session_factory
    events = ai_service.ask_events(session_factory, settings, user.id, case.id, context, references, question)
    return StreamingResponse(_sse_stream(events), media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/ai/ask-record/{record_id}", summary="针对生成记录结果的智能问答（SSE）")
async def ask_record(record_id: str, body: AskBody, request: Request, user: CurrentUser, session: SessionDep) -> StreamingResponse:
    question = (body.question or "").strip()
    if not question:
        raise ApiError(1001, "请输入问题", 200)
    if len(question) > 2000:
        raise ApiError(1002, "问题长度不能超过 2000 字", 200)
    record = await _get_owned_record(session, user, record_id)
    data = dict(record.result_data or {})
    if not data.get("background") and record.result_content:
        data["background"] = record.result_content
    if not (data.get("title") or data.get("background")):
        raise ApiError(3000, "生成记录没有可问答的案例内容", 404)
    context = ai_service.generated_context(data, record.input_params or {})
    references = ai_service.references_from_data(data, question)
    settings = request.app.state.settings
    rate_limiter.check(str(user.id), "ask", getattr(settings, "rate_limit_ask_per_minute", 10), None)
    events = ai_service.answer_events(settings, context, references, question)
    return StreamingResponse(_sse_stream(events), media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/users/me/ask-records", summary="我的问答记录")
async def ask_records(
    user: CurrentUser,
    session: SessionDep,
    case_id: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("created_at",), "created_at,desc")
    statement = select(QaRecord).where(QaRecord.user_id == user.id)
    if case_id:
        case = await find_case(session, case_id)
        if case is None:
            return ok({"records": [], "total": 0, "page": page, "size": size})
        statement = statement.where(QaRecord.case_id == case.id)
    if keyword and keyword.strip():
        statement = statement.where(QaRecord.question.ilike(f"%{keyword.strip()}%"))
    for _, descending in pairs:
        statement = statement.order_by(QaRecord.created_at.desc() if descending else QaRecord.created_at.asc())
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).scalars().all()
    case_ids = {record.case_id for record in rows}
    case_info: dict[Any, tuple[str, str]] = {}
    if case_ids:
        cases = (await session.execute(select(Case).where(Case.id.in_(case_ids)))).scalars().all()
        versions = (
            await session.execute(
                select(CaseVersion)
                .where(CaseVersion.case_id.in_(case_ids))
                .order_by(CaseVersion.revision_no.desc())
            )
        ).scalars().all()
        titles: dict[Any, str] = {}
        for version in versions:
            if version.case_id not in titles:
                titles[version.case_id] = version.title or ""
        for case in cases:
            case_info[case.id] = (case.case_code, titles.get(case.id, ""))
    records = []
    for record in rows:
        code, title = case_info.get(record.case_id, ("", ""))
        records.append(
            {
                "id": str(record.id),
                "case_id": code,
                "case_title": title,
                "question": record.question,
                "answer": record.answer,
                "created_at": iso(record.created_at),
            }
        )
    return ok({"records": records, "total": total, "page": page, "size": size})
