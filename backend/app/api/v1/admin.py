import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, File, Form, Request, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.deps import AdminUser, CaseAdmin, Importer, Reviewer, SessionDep
from app.core.errors import ApiError
from app.core.response import ok
from app.core.validators import (
    CATEGORIES,
    REVIEW_STATUSES,
    content_safety_issues,
    missing_fields,
    parse_str_list,
    validate_case_payload,
)
from app.models import (
    Case,
    CaseImportBatch,
    CaseMaxkbDocument,
    CaseVersion,
    IdeologicalTag,
    Profession,
    User,
)
from app.services import export as export_service
from app.services import kb
from app.services.audit import add_audit
from app.services.cases import (
    editing_version,
    find_case,
    formal_version,
    iso,
    next_case_code,
    now_utc,
    offline_case,
    parse_sort,
    review_case,
    update_draft,
)
from app.services.dicts import (
    load_professions_by_name,
    load_tags_by_name,
    resolve_profession_ids,
    resolve_tag_ids,
    set_version_relations,
    version_relations,
)
from app.services.stats import admin_statistics

logger = logging.getLogger(__name__)

router = APIRouter(tags=["管理后台"])


class ReviewBody(BaseModel):
    result: str | None = None
    opinion: str | None = None


class BatchReviewBody(BaseModel):
    ids: list[str] | None = None
    result: str | None = None
    opinion: str | None = None


class OfflineBody(BaseModel):
    reason: str | None = None


def _parse_day(value: str | None, field: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y%m%d").replace(tzinfo=timezone.utc)
    except ValueError:
        raise ApiError(1002, f"{field} 格式应为 YYYYMMDD", 200)


@router.get("/admin/reviews", summary="待审核队列")
async def review_queue(
    user: Reviewer,
    session: SessionDep,
    keyword: str | None = None,
    category: str | None = None,
    submit_from: str | None = None,
    submit_to: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("updated_at",), "updated_at,asc")
    statement = (
        select(CaseVersion, Case, User.username)
        .join(Case, Case.id == CaseVersion.case_id)
        .join(User, User.id == CaseVersion.created_by)
        .where(CaseVersion.review_status == "pending")
    )
    if keyword and keyword.strip():
        statement = statement.where(CaseVersion.title.ilike(f"%{keyword.strip()}%"))
    if category:
        if category not in CATEGORIES:
            raise ApiError(1002, "category 取值非法", 200)
        statement = statement.where(CaseVersion.category == category)
    start = _parse_day(submit_from, "submit_from")
    end = _parse_day(submit_to, "submit_to")
    if start is not None:
        statement = statement.where(CaseVersion.updated_at >= start)
    if end is not None:
        statement = statement.where(CaseVersion.updated_at < end + timedelta(days=1))
    for _, descending in pairs:
        statement = statement.order_by(
            CaseVersion.updated_at.desc() if descending else CaseVersion.updated_at.asc()
        )
    statement = statement.order_by(CaseVersion.updated_at.asc())
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).all()
    case_ids = [case.id for _, case, _ in rows]
    failed_ids: set[Any] = set()
    if case_ids:
        failed_ids = set(
            (
                await session.execute(
                    select(CaseMaxkbDocument.case_id).where(
                        CaseMaxkbDocument.case_id.in_(case_ids),
                        CaseMaxkbDocument.sync_status == "failed",
                    )
                )
            ).scalars().all()
        )
    records = [
        {
            "id": case.case_code,
            "title": version.title or "",
            "category": version.category or "",
            "source": version.source or "",
            "submitter_name": username,
            "sync_status": "failed" if case.id in failed_ids else None,
            "updated_at": iso(version.updated_at),
            "revision_no": version.revision_no,
            "source_type": case.source_type,
        }
        for version, case, username in rows
    ]
    return ok({"records": records, "total": total, "page": page, "size": size})


@router.post("/admin/cases/{case_ref}/review", summary="审核案例")
async def review(case_ref: str, body: ReviewBody, request: Request, user: Reviewer, session: SessionDep) -> dict[str, Any]:
    if not body.result:
        raise ApiError(1001, "缺少审核结果 result", 200)
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    data = await review_case(session, request.app.state.settings, user, case, body.result, body.opinion)
    return ok(data)


@router.post("/admin/reviews/batch", summary="批量审核")
async def batch_review(body: BatchReviewBody, request: Request, user: Reviewer, session: SessionDep) -> dict[str, Any]:
    if not body.ids:
        raise ApiError(1001, "缺少案例编号列表 ids", 200)
    if len(body.ids) > 200:
        raise ApiError(1002, "单次批量审核最多 200 条", 200)
    if not body.result:
        raise ApiError(1001, "缺少审核结果 result", 200)
    if body.result not in ("approved", "needs_supplement", "rejected"):
        raise ApiError(1002, "result 取值非法", 200)
    if body.result in ("needs_supplement", "rejected") and not (body.opinion or "").strip():
        raise ApiError(1001, "请填写审核意见", 200)
    settings = request.app.state.settings
    reviewer_id = user.id

    class _Actor:
        def __init__(self, actor_id):
            self.id = actor_id

    actor = _Actor(reviewer_id)
    results: list[dict[str, Any]] = []
    for ref in body.ids:
        try:
            case = await find_case(session, ref)
            if case is None:
                raise ApiError(3000, "案例不存在", 404)
            data = await review_case(session, settings, actor, case, body.result, body.opinion, commit=True)
            results.append({"id": ref, "code": 0, "message": "ok", "review_status": data["review_status"]})
        except ApiError as exc:
            await session.rollback()
            status = None
            case = await find_case(session, ref)
            if case is not None:
                ev = await editing_version(session, case.id)
                formal = await formal_version(session, case.id)
                status = ev.review_status if ev is not None else (formal.review_status if formal is not None else None)
            results.append({"id": ref, "code": exc.code, "message": exc.message, "review_status": status})
        except Exception:
            logger.exception("批量审核失败 id=%s", ref)
            await session.rollback()
            results.append({"id": ref, "code": 7000, "message": "服务器内部错误", "review_status": None})
    succeeded = sum(1 for item in results if item["code"] == 0)
    return ok({"total": len(body.ids), "succeeded": succeeded, "failed": len(body.ids) - succeeded, "results": results})


def _admin_case_statement(
    keyword: str | None,
    review_status: str | None,
    category: str | None,
    sort: str | None,
):
    pairs = parse_sort(sort, ("publish_date", "updated_at"), "updated_at,desc")
    statement = (
        select(CaseVersion, Case, User.username)
        .join(Case, Case.id == CaseVersion.case_id)
        .outerjoin(User, User.id == CaseVersion.created_by)
    )
    if keyword and keyword.strip():
        statement = statement.where(CaseVersion.title.ilike(f"%{keyword.strip()}%"))
    if review_status:
        if review_status not in REVIEW_STATUSES:
            raise ApiError(1002, "review_status 取值非法", 200)
        statement = statement.where(CaseVersion.review_status == review_status)
    if category:
        if category not in CATEGORIES:
            raise ApiError(1002, "category 取值非法", 200)
        statement = statement.where(CaseVersion.category == category)
    for field, descending in pairs:
        if field == "publish_date":
            order = CaseVersion.publish_date.desc() if descending else CaseVersion.publish_date.asc()
            statement = statement.order_by(order.nulls_last())
        else:
            statement = statement.order_by(
                CaseVersion.updated_at.desc() if descending else CaseVersion.updated_at.asc()
            )
    statement = statement.order_by(CaseVersion.updated_at.desc(), Case.case_code.asc())
    return statement


@router.get("/admin/cases", summary="全部案例查询")
async def admin_cases(
    user: CaseAdmin,
    session: SessionDep,
    keyword: str | None = None,
    review_status: str | None = None,
    category: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    statement = _admin_case_statement(keyword, review_status, category, sort)
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).all()
    records = [
        {
            "id": case.case_code,
            "title": version.title or "",
            "category": version.category or "",
            "review_status": version.review_status,
            "source": version.source or "",
            "submitter_name": username or "",
            "updated_at": iso(version.updated_at),
            "revision_no": version.revision_no,
            "source_type": case.source_type,
        }
        for version, case, username in rows
    ]
    return ok({"records": records, "total": total, "page": page, "size": size})


@router.patch("/admin/cases/{case_ref}", summary="编辑案例（管理员）")
async def admin_patch_case(case_ref: str, body: dict[str, Any], user: CaseAdmin, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    data = await update_draft(session, case, user, body)
    await session.commit()
    return ok(data)


@router.post("/admin/cases/{case_ref}/offline", summary="案例下线")
async def admin_offline(case_ref: str, body: OfflineBody, request: Request, user: CaseAdmin, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    data = await offline_case(session, request.app.state.settings, user, case, body.reason or "")
    return ok(data)


@router.post("/admin/cases/import", summary="语料导入")
async def import_cases(
    request: Request,
    user: Importer,
    session: SessionDep,
    file: UploadFile = File(...),
    dry_run: str = Form("false"),
    origin: str = Form("manual"),
) -> dict[str, Any]:
    if origin not in ("manual", "crawler"):
        raise ApiError(1002, "origin 取值非法", 200)
    content = await file.read()
    filename = file.filename or "import.csv"
    if len(content) > 20 * 1024 * 1024:
        raise ApiError(1002, "文件大小不能超过 20MB", 200)
    if not filename.lower().endswith(".csv"):
        raise ApiError(1002, "仅支持 CSV 文件", 200)
    rows = export_service.decode_csv(content)
    is_dry = str(dry_run).strip().lower() == "true"
    tags = await load_tags_by_name(session)
    professions = await load_professions_by_name(session)
    errors: list[dict[str, Any]] = []
    valid_rows: list[tuple[int, dict[str, Any], list[UUID], list[UUID], dict[str, Any]]] = []
    for line_no, record in rows:
        try:
            raw_payload: dict[str, Any] = {}
            for key in ("title", "category", "source", "source_url", "background", "process", "result", "teaching_value", "version"):
                if record.get(key):
                    raw_payload[key] = record[key]
            if record.get("publish_date"):
                raw_payload["publish_date"] = record["publish_date"]
            if record.get("collect_date"):
                raw_payload["collect_date"] = record["collect_date"]
            if record.get("content") or record.get("document_url"):
                raw_payload["document_url"] = record.get("content") or record.get("document_url")
            raw_payload["keywords"] = parse_str_list(record.get("keywords"), "keywords")
            raw_payload["professional_knowledge"] = parse_str_list(record.get("professional_knowledge"), "professional_knowledge")
            profession_names = parse_str_list(record.get("profession"), "profession")
            tag_names = parse_str_list(record.get("ideological_elements"), "ideological_elements")
            data = validate_case_payload(raw_payload)
            tag_ids = resolve_tag_ids(tag_names, tags)
            profession_ids = resolve_profession_ids(profession_names, professions)
            checks = {
                "title": data.get("title", ""),
                "category": data.get("category"),
                "source": data.get("source", ""),
                "source_url": data.get("source_url", ""),
                "background": data.get("background", ""),
                "process": data.get("process", ""),
                "result": data.get("result", ""),
                "teaching_value": data.get("teaching_value", ""),
                "keywords": data.get("keywords", []),
                "professional_knowledge": data.get("professional_knowledge", []),
                "profession": profession_names,
                "ideological_elements": tag_names,
            }
            missing = missing_fields(checks)
            if missing:
                raise ApiError(4001, "缺少或未达标字段：" + ", ".join(missing), 200)
            issues = content_safety_issues(checks)
            if issues:
                raise ApiError(5000, "内容安全校验未通过：" + "、".join(issues), 200)
            valid_rows.append((line_no, data, tag_ids, profession_ids, checks))
        except ApiError as exc:
            errors.append({"row": line_no, "reason": exc.message})
    total = len(rows)
    if is_dry:
        return ok({"total": total, "succeeded": len(valid_rows), "failed": len(errors), "errors": errors})
    batch = CaseImportBatch(
        operator_id=user.id,
        filename=filename[:255],
        origin=origin,
        total_rows=total,
        success_rows=0,
        failed_rows=0,
    )
    session.add(batch)
    await session.commit()
    await session.refresh(batch)
    settings = request.app.state.settings
    succeeded = 0
    for line_no, data, tag_ids, profession_ids, checks in valid_rows:
        try:
            async with session.begin_nested():
                case = Case(
                    case_code=await next_case_code(session),
                    source_type=origin,
                    import_batch_id=batch.id,
                    created_by=user.id,
                )
                session.add(case)
                await session.flush()
                now = now_utc()
                version = CaseVersion(
                    case_id=case.id,
                    revision_no=1,
                    schema_version=str(data.get("version") or "V1.1"),
                    review_status="pending",
                    collect_date=data.get("collect_date") or date.today(),
                    keywords=data.get("keywords", []),
                    professional_knowledge=data.get("professional_knowledge", []),
                    created_by=user.id,
                    updated_by=user.id,
                    created_at=now,
                    updated_at=now,
                )
                for key in ("title", "source", "source_url", "category", "background", "process", "result", "teaching_value"):
                    if key in data:
                        setattr(version, key, data[key])
                version.document_url = data.get("document_url")
                version.publish_date = data.get("publish_date")
                session.add(version)
                await session.flush()
                await set_version_relations(session, version.id, tag_ids, profession_ids)
                if origin == "crawler":
                    ok_kb, error = await kb.sync_case_document(
                        session, settings, case, version, checks["ideological_elements"], checks["profession"]
                    )
                    if ok_kb:
                        version.review_status = "published"
                        version.published_at = now
                    else:
                        version.review_status = "draft"
                        errors.append({"row": line_no, "reason": f"知识库同步失败，已保留为草稿，可重试（{error}）"})
            succeeded += 1
        except ApiError as exc:
            errors.append({"row": line_no, "reason": exc.message})
        except Exception:
            logger.exception("导入行写入失败 row=%s", line_no)
            errors.append({"row": line_no, "reason": "写入失败"})
    batch.success_rows = succeeded
    batch.failed_rows = total - succeeded
    batch.error_report = errors
    client_ip = request.client.host if request.client else None
    add_audit(
        session,
        operator_id=user.id,
        action="import",
        target_type="case_batch",
        target_id=str(batch.id),
        detail={"filename": batch.filename, "origin": origin, "total": total, "succeeded": succeeded, "failed": total - succeeded},
        ip_address=client_ip,
    )
    await session.commit()
    return ok({"total": total, "succeeded": succeeded, "failed": total - succeeded, "errors": errors})


@router.get("/admin/cases/export", summary="案例批量导出")
async def export_cases(
    request: Request,
    user: CaseAdmin,
    session: SessionDep,
    keyword: str | None = None,
    review_status: str | None = None,
    category: str | None = None,
    sort: str | None = None,
) -> Response:
    statement = _admin_case_statement(keyword, review_status, category, sort)
    rows = (await session.execute(statement)).all()
    relations = await version_relations(session, [version.id for version, _, _ in rows])
    csv_rows = [
        export_service.version_csv_row(case, version, relations[version.id])
        for version, case, _ in rows
    ]
    content = export_service.build_csv(csv_rows)
    client_ip = request.client.host if request.client else None
    add_audit(
        session,
        operator_id=user.id,
        action="export",
        target_type="case",
        target_id="export",
        detail={"count": len(rows), "keyword": keyword, "review_status": review_status, "category": category},
        ip_address=client_ip,
    )
    await session.commit()
    date_text = datetime.now().strftime("%Y%m%d")
    utf8_name = f"案例导出_{date_text}.csv"
    headers = {
        "Content-Disposition": f"attachment; filename=\"cases_export_{date_text}.csv\"; filename*=UTF-8''{quote(utf8_name)}"
    }
    return Response(content=content, media_type="text/csv; charset=utf-8", headers=headers)


def _tag_dict(tag: IdeologicalTag) -> dict[str, Any]:
    return {
        "id": str(tag.id),
        "name": tag.name,
        "level": tag.level,
        "parent_id": str(tag.parent_id) if tag.parent_id else None,
        "is_active": tag.is_active,
        "sort_order": tag.sort_order,
    }


class TagCreateBody(BaseModel):
    name: str | None = None
    level: int | None = None
    parent_id: str | None = None
    sort_order: int = 0


class ProfessionCreateBody(BaseModel):
    name: str | None = None
    sort_order: int = 0


@router.get("/admin/tags", summary="思政标签列表（含停用）")
async def admin_tags(user: AdminUser, session: SessionDep) -> dict[str, Any]:
    rows = (
        await session.execute(
            select(IdeologicalTag).order_by(IdeologicalTag.level, IdeologicalTag.sort_order, IdeologicalTag.name)
        )
    ).scalars().all()
    return ok({"items": [_tag_dict(tag) for tag in rows]})


@router.post("/admin/tags", summary="新增思政标签")
async def create_tag(body: TagCreateBody, user: AdminUser, session: SessionDep) -> dict[str, Any]:
    name = (body.name or "").strip()
    if not name:
        raise ApiError(1001, "缺少标签名称", 200)
    if body.level not in (1, 2):
        raise ApiError(1002, "layer 取值应为 1 或 2", 200)
    parent_uuid: UUID | None = None
    if body.level == 2:
        if not body.parent_id:
            raise ApiError(1002, "二级标签必须指定 parent_id", 200)
        try:
            parent_uuid = UUID(body.parent_id)
        except ValueError:
            raise ApiError(1002, "parent_id 格式非法", 200)
        parent = await session.get(IdeologicalTag, parent_uuid)
        if parent is None or parent.level != 1:
            raise ApiError(1002, "parent_id 必须指向一级标签", 200)
    elif body.parent_id:
        raise ApiError(1002, "一级标签不得指定 parent_id", 200)
    existing = (await session.execute(select(IdeologicalTag).where(IdeologicalTag.name == name))).scalar_one_or_none()
    if existing is not None:
        raise ApiError(4003, "标签名已存在", 200)
    tag = IdeologicalTag(name=name, level=body.level, parent_id=parent_uuid, sort_order=body.sort_order or 0)
    session.add(tag)
    await session.flush()
    add_audit(session, operator_id=user.id, action="tag_create", target_type="tag", target_id=str(tag.id), detail={"name": name})
    await session.commit()
    return ok(_tag_dict(tag))


@router.patch("/admin/tags/{tag_id}", summary="编辑或停用思政标签")
async def patch_tag(tag_id: str, body: dict[str, Any], user: AdminUser, session: SessionDep) -> dict[str, Any]:
    try:
        tid = UUID(tag_id)
    except ValueError:
        raise ApiError(3000, "标签不存在", 404)
    tag = await session.get(IdeologicalTag, tid)
    if tag is None:
        raise ApiError(3000, "标签不存在", 404)
    if "level" in body and body["level"] != tag.level:
        raise ApiError(4000, "层级调整非法", 200)
    if "name" in body:
        name = str(body["name"] or "").strip()
        if not name:
            raise ApiError(1001, "缺少标签名称", 200)
        conflict = (await session.execute(select(IdeologicalTag).where(IdeologicalTag.name == name, IdeologicalTag.id != tag.id))).scalar_one_or_none()
        if conflict is not None:
            raise ApiError(4003, "标签名已存在", 200)
        tag.name = name
    if "parent_id" in body:
        if tag.level == 1:
            if body["parent_id"]:
                raise ApiError(4000, "层级调整非法", 200)
        else:
            if not body["parent_id"]:
                raise ApiError(4000, "层级调整非法", 200)
            try:
                parent_uuid = UUID(str(body["parent_id"]))
            except ValueError:
                raise ApiError(4000, "层级调整非法", 200)
            parent = await session.get(IdeologicalTag, parent_uuid)
            if parent is None or parent.level != 1:
                raise ApiError(4000, "层级调整非法", 200)
            tag.parent_id = parent_uuid
    if "is_active" in body:
        if not isinstance(body["is_active"], bool):
            raise ApiError(1002, "is_active 应为布尔值", 200)
        tag.is_active = body["is_active"]
    if "sort_order" in body:
        try:
            tag.sort_order = int(body["sort_order"])
        except (TypeError, ValueError):
            raise ApiError(1002, "sort_order 应为整数", 200)
    tag.updated_at = now_utc()
    add_audit(session, operator_id=user.id, action="tag_update", target_type="tag", target_id=str(tag.id), detail={"name": tag.name, "is_active": tag.is_active})
    await session.commit()
    return ok(_tag_dict(tag))


def _profession_dict(profession: Profession) -> dict[str, Any]:
    return {
        "id": str(profession.id),
        "name": profession.name,
        "is_active": profession.is_active,
        "sort_order": profession.sort_order,
    }


@router.get("/admin/professions", summary="专业列表（含停用）")
async def admin_professions(user: AdminUser, session: SessionDep) -> dict[str, Any]:
    rows = (
        await session.execute(select(Profession).order_by(Profession.sort_order, Profession.name))
    ).scalars().all()
    return ok({"items": [_profession_dict(item) for item in rows]})


@router.post("/admin/professions", summary="新增专业")
async def create_profession(body: ProfessionCreateBody, user: AdminUser, session: SessionDep) -> dict[str, Any]:
    name = (body.name or "").strip()
    if not name:
        raise ApiError(1001, "缺少专业名称", 200)
    existing = (await session.execute(select(Profession).where(Profession.name == name))).scalar_one_or_none()
    if existing is not None:
        raise ApiError(4003, "专业名已存在", 200)
    profession = Profession(name=name, sort_order=body.sort_order or 0)
    session.add(profession)
    await session.flush()
    add_audit(session, operator_id=user.id, action="profession_create", target_type="profession", target_id=str(profession.id), detail={"name": name})
    await session.commit()
    return ok(_profession_dict(profession))


@router.patch("/admin/professions/{profession_id}", summary="编辑或停用专业")
async def patch_profession(profession_id: str, body: dict[str, Any], user: AdminUser, session: SessionDep) -> dict[str, Any]:
    try:
        pid = UUID(profession_id)
    except ValueError:
        raise ApiError(3000, "专业不存在", 404)
    profession = await session.get(Profession, pid)
    if profession is None:
        raise ApiError(3000, "专业不存在", 404)
    if "name" in body:
        name = str(body["name"] or "").strip()
        if not name:
            raise ApiError(1001, "缺少专业名称", 200)
        conflict = (await session.execute(select(Profession).where(Profession.name == name, Profession.id != profession.id))).scalar_one_or_none()
        if conflict is not None:
            raise ApiError(4003, "专业名已存在", 200)
        profession.name = name
    if "is_active" in body:
        if not isinstance(body["is_active"], bool):
            raise ApiError(1002, "is_active 应为布尔值", 200)
        profession.is_active = body["is_active"]
    if "sort_order" in body:
        try:
            profession.sort_order = int(body["sort_order"])
        except (TypeError, ValueError):
            raise ApiError(1002, "sort_order 应为整数", 200)
    profession.updated_at = now_utc()
    add_audit(session, operator_id=user.id, action="profession_update", target_type="profession", target_id=str(profession.id), detail={"name": profession.name, "is_active": profession.is_active})
    await session.commit()
    return ok(_profession_dict(profession))


@router.get("/admin/statistics/home", summary="平台统计")
async def statistics(user: AdminUser, session: SessionDep) -> dict[str, Any]:
    return ok(await admin_statistics(session))
