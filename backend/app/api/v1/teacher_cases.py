from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, File, Request, UploadFile
from sqlalchemy import func, select

from app.core.deps import CaseWriter, SessionDep
from app.core.errors import ApiError
from app.core.response import ok
from app.core.validators import REVIEW_STATUSES
from app.models import Case, CaseReview, CaseVersion, User
from app.services import parse as parse_service
from app.services.cases import (
    create_draft,
    delete_case,
    editing_version,
    find_case,
    formal_version,
    iso,
    parse_sort,
    review_info,
    revise_case,
    submit_case,
    update_draft,
)

router = APIRouter(tags=["案例生产"])


def _parse_record_id(payload: dict[str, Any]) -> UUID | None:
    raw = payload.get("record_id") or payload.get("from_record_id")
    if not raw:
        return None
    try:
        return UUID(str(raw))
    except ValueError:
        raise ApiError(1002, "record_id 格式非法", 200)


def _owner_check(case: Case, user: User) -> None:
    if user.role != "admin" and case.created_by != user.id:
        raise ApiError(2001, "无权操作他人的案例", 403)


@router.post("/cases", summary="新建案例草稿")
async def create_case(body: dict[str, Any], user: CaseWriter, session: SessionDep) -> dict[str, Any]:
    record_id = _parse_record_id(body)
    case, version = await create_draft(session, user, body, record_id=record_id)
    await session.commit()
    return ok({"id": case.case_code, "review_status": version.review_status, "created_at": iso(version.created_at)})


@router.patch("/cases/{case_ref}", summary="编辑案例")
async def patch_case(case_ref: str, body: dict[str, Any], user: CaseWriter, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    _owner_check(case, user)
    data = await update_draft(session, case, user, body)
    await session.commit()
    return ok(data)


@router.delete("/cases/{case_ref}", summary="删除案例")
async def remove_case(case_ref: str, user: CaseWriter, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    _owner_check(case, user)
    await delete_case(session, user, case)
    return ok(None)


@router.post("/cases/{case_ref}/submit", summary="提交审核")
async def submit(case_ref: str, request: Request, user: CaseWriter, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    _owner_check(case, user)
    data = await submit_case(session, request.app.state.settings, user, case)
    return ok(data)


@router.post("/cases/parse", summary="上传原文并抽取预填")
async def parse_upload(request: Request, user: CaseWriter, session: SessionDep, file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    text = parse_service.extract_text(file.filename or "", data)
    fields = await parse_service.extract_candidate_fields(request.app.state.settings, text)
    return ok(fields)


@router.post("/cases/{case_ref}/revise", summary="发起修订")
async def revise(case_ref: str, user: CaseWriter, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    _owner_check(case, user)
    data = await revise_case(session, user, case)
    return ok(data)


@router.get("/users/me/cases", summary="我的案例列表")
async def my_cases(
    user: CaseWriter,
    session: SessionDep,
    review_status: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("updated_at", "publish_date", "created_at"), "updated_at,desc")
    if review_status and review_status not in REVIEW_STATUSES:
        raise ApiError(1002, "review_status 取值非法", 200)
    statement = (
        select(Case, CaseVersion)
        .join(CaseVersion, CaseVersion.case_id == Case.id)
        .where(Case.created_by == user.id)
    )
    if review_status:
        statement = statement.where(CaseVersion.review_status == review_status)
    for field, descending in pairs:
        if field == "publish_date":
            order = CaseVersion.publish_date.desc() if descending else CaseVersion.publish_date.asc()
            statement = statement.order_by(order.nulls_last())
        elif field == "created_at":
            column = CaseVersion.created_at
            statement = statement.order_by(column.desc() if descending else column.asc())
        else:
            column = CaseVersion.updated_at
            statement = statement.order_by(column.desc() if descending else column.asc())
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).all()
    case_ids = [case.id for case, _ in rows]
    reviews_by_key: dict[tuple[Any, int], CaseReview] = {}
    if case_ids:
        reviews = (
            await session.execute(
                select(CaseReview)
                .where(CaseReview.case_id.in_(case_ids))
                .order_by(CaseReview.revision_no.desc(), CaseReview.created_at.desc())
            )
        ).scalars().all()
        for review in reviews:
            key = (review.case_id, review.revision_no)
            if key not in reviews_by_key:
                reviews_by_key[key] = review
    records = []
    for case, version in rows:
        review = reviews_by_key.get((case.id, version.revision_no))
        records.append(
            {
                "id": case.case_code,
                "title": version.title or "",
                "category": version.category or "",
                "review_status": version.review_status,
                "revision_no": version.revision_no,
                "updated_at": iso(version.updated_at),
                "latest_opinion": review.opinion if review else None,
                "source": version.source or "",
                "source_type": case.source_type,
            }
        )
    return ok({"records": records, "total": total, "page": page, "size": size})


@router.get("/cases/{case_ref}/review", summary="查看审核结果与意见")
async def case_review_info(case_ref: str, user: CaseWriter, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    if user.role != "admin" and case.created_by != user.id:
        raise ApiError(2001, "无权查看该案例的审核记录", 403)
    return ok(await review_info(session, case))
