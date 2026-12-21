from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.validators import (
    CATEGORIES,
    EDITABLE_STATUSES,
    EDITING_STATUSES,
    REVIEW_STATUSES,
    content_safety_issues,
    format_date,
    missing_fields,
    validate_case_payload,
)
from app.models import (
    AiGenerationRecord,
    Case,
    CaseImportBatch,
    CaseReview,
    CaseVersion,
    CaseVersionIdeologicalTag,
    CaseVersionProfession,
    Favorite,
    IdeologicalTag,
    Profession,
    QaRecord,
    User,
)
from app.services import kb
from app.services.audit import add_audit
from app.services.dicts import (
    load_professions_by_name,
    load_tags_by_name,
    resolve_profession_ids,
    resolve_tag_ids,
    set_version_relations,
    version_relations,
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def parse_sort(sort: str | None, allowed: tuple[str, ...], default: str) -> list[tuple[str, bool]]:
    raw = (sort or default).strip()
    tokens = [token.strip() for token in raw.split(",") if token.strip()]
    pairs: list[tuple[str, bool]] = []
    if len(tokens) == 2 and tokens[1].lower() in ("asc", "desc") and tokens[0] not in ("asc", "desc"):
        pairs.append((tokens[0], tokens[1].lower() == "desc"))
    elif len(tokens) % 2 == 0:
        for index in range(0, len(tokens), 2):
            field = tokens[index]
            direction = tokens[index + 1].lower()
            if direction not in ("asc", "desc"):
                raise ApiError(1002, "sort 参数格式错误", 200)
            pairs.append((field, direction == "desc"))
    elif len(tokens) == 1:
        pairs.append((tokens[0], False))
    else:
        raise ApiError(1002, "sort 参数格式错误", 200)
    for field, _ in pairs:
        if field not in allowed:
            raise ApiError(1002, f"sort 字段不在白名单内：{field}", 200)
    return pairs


async def find_case(session: AsyncSession, ref: str) -> Case | None:
    case = (await session.execute(select(Case).where(Case.case_code == ref))).scalar_one_or_none()
    if case is not None:
        return case
    try:
        uid = UUID(str(ref))
    except (ValueError, AttributeError):
        return None
    return await session.get(Case, uid)


async def editing_version(session: AsyncSession, case_id: UUID) -> CaseVersion | None:
    return (
        await session.execute(
            select(CaseVersion).where(
                CaseVersion.case_id == case_id,
                CaseVersion.review_status.in_(EDITING_STATUSES),
            )
        )
    ).scalar_one_or_none()


async def formal_version(session: AsyncSession, case_id: UUID) -> CaseVersion | None:
    return (
        await session.execute(
            select(CaseVersion).where(
                CaseVersion.case_id == case_id,
                CaseVersion.review_status.in_(("published", "offline")),
            )
        )
    ).scalar_one_or_none()


async def all_versions(session: AsyncSession, case_id: UUID) -> list[CaseVersion]:
    return (
        await session.execute(
            select(CaseVersion).where(CaseVersion.case_id == case_id).order_by(CaseVersion.revision_no.desc())
        )
    ).scalars().all()


async def next_case_code(session: AsyncSession) -> str:
    codes = (await session.execute(select(Case.case_code))).scalars().all()
    maximum = 0
    for code in codes:
        if code and code.startswith("case_") and code[5:].isdigit():
            maximum = max(maximum, int(code[5:]))
    return f"case_{maximum + 1:03d}"


async def is_favorited(session: AsyncSession, user_id: UUID, case_id: UUID) -> bool:
    row = (
        await session.execute(
            select(Favorite.id).where(Favorite.user_id == user_id, Favorite.case_id == case_id)
        )
    ).first()
    return row is not None


def _base_fields(version: CaseVersion) -> dict[str, Any]:
    return {
        "title": version.title or "",
        "category": version.category or "",
        "source": version.source or "",
        "source_url": version.source_url or "",
        "publish_date": format_date(version.publish_date),
        "collect_date": format_date(version.collect_date),
        "background": version.background or "",
        "process": version.process or "",
        "result": version.result or "",
        "teaching_value": version.teaching_value or "",
        "keywords": list(version.keywords or []),
        "professional_knowledge": list(version.professional_knowledge or []),
        "content": version.document_url or "",
        "review_status": version.review_status,
        "version": version.schema_version,
        "revision_no": version.revision_no,
        "created_at": iso(version.created_at),
        "updated_at": iso(version.updated_at),
        "published_at": iso(version.published_at),
        "offline_at": iso(version.offline_at),
    }


def offline_stub(case: Case, version: CaseVersion, favorited: bool) -> dict[str, Any]:
    data = _base_fields(version)
    for key in ("background", "process", "result", "teaching_value", "source_url", "keywords", "professional_knowledge"):
        data[key] = [] if key in ("keywords", "professional_knowledge") else ""
    data.update(
        {
            "id": case.case_code,
            "source_type": case.source_type,
            "ideological_elements": [],
            "profession": [],
            "favorited": favorited,
            "has_document": False,
            "submitter_name": "",
        }
    )
    return data


async def detail_for_user(session: AsyncSession, case: Case, user: User) -> dict[str, Any] | None:
    editing = await editing_version(session, case.id)
    formal = await formal_version(session, case.id)
    is_owner = case.created_by == user.id
    is_admin = user.role == "admin"
    favorited = await is_favorited(session, user.id, case.id)
    chosen: CaseVersion | None = None
    if editing is not None and (is_owner or is_admin):
        chosen = editing
    elif formal is not None and formal.review_status == "published":
        chosen = formal
    elif formal is not None and formal.review_status == "offline":
        if is_owner or is_admin:
            chosen = formal
        else:
            return offline_stub(case, formal, favorited)
    if chosen is None:
        return None
    relations = await version_relations(session, [chosen.id])
    rel = relations[chosen.id]
    submitter = await session.get(User, case.created_by)
    data = _base_fields(chosen)
    data.update(
        {
            "id": case.case_code,
            "source_type": case.source_type,
            "ideological_elements": rel["ideological_elements"],
            "profession": rel["profession"],
            "favorited": favorited,
            "has_document": bool(chosen.document_url),
            "submitter_name": submitter.username if submitter else "",
            "created_by": str(case.created_by),
        }
    )
    return data


def _public_record(case: Case, version: CaseVersion, rel: dict[str, list[str]]) -> dict[str, Any]:
    return {
        "id": case.case_code,
        "title": version.title or "",
        "category": version.category or "",
        "ideological_elements": rel["ideological_elements"],
        "profession": rel["profession"],
        "source": version.source or "",
        "publish_date": format_date(version.publish_date),
        "source_type": case.source_type,
        "review_status": version.review_status,
    }


def _heat_expressions():
    fav_count = (
        select(func.count(Favorite.id)).where(Favorite.case_id == Case.id).correlate(Case).scalar_subquery()
    )
    qa_count = (
        select(func.count(QaRecord.id)).where(QaRecord.case_id == Case.id).correlate(Case).scalar_subquery()
    )
    return fav_count, qa_count, fav_count + qa_count * 2


def _apply_public_sort(statement: Any, pairs: list[tuple[str, bool]]) -> Any:
    fav_count, qa_count, heat = _heat_expressions()
    for field, descending in pairs:
        if field == "publish_date":
            order = CaseVersion.publish_date.desc() if descending else CaseVersion.publish_date.asc()
            statement = statement.order_by(order.nulls_last())
        elif field == "collect_date":
            order = CaseVersion.collect_date.desc() if descending else CaseVersion.collect_date.asc()
            statement = statement.order_by(order.nulls_last())
        elif field == "updated_at":
            order = CaseVersion.updated_at.desc() if descending else CaseVersion.updated_at.asc()
            statement = statement.order_by(order)
        elif field == "hot":
            order = heat.desc() if descending else heat.asc()
            statement = statement.order_by(order, CaseVersion.publish_date.desc().nulls_last(), Case.case_code.asc())
    statement = statement.order_by(CaseVersion.publish_date.desc().nulls_last(), Case.case_code.asc())
    return statement


async def list_public_cases(
    session: AsyncSession,
    *,
    keyword: str | None = None,
    tag_ids: str | None = None,
    profession: str | None = None,
    category: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    pairs = parse_sort(sort, ("publish_date", "collect_date", "updated_at", "hot"), "publish_date,desc")
    statement = (
        select(Case, CaseVersion)
        .join(CaseVersion, CaseVersion.case_id == Case.id)
        .where(CaseVersion.review_status == "published")
    )
    if category:
        if category not in CATEGORIES:
            raise ApiError(1002, "category 取值非法", 200)
        statement = statement.where(CaseVersion.category == category)
    if keyword and keyword.strip():
        like = f"%{keyword.strip()}%"
        statement = statement.where(
            or_(
                CaseVersion.title.ilike(like),
                cast(CaseVersion.keywords, Text).ilike(like),
                cast(CaseVersion.professional_knowledge, Text).ilike(like),
                CaseVersion.background.ilike(like),
                CaseVersion.process.ilike(like),
            )
        )
    if profession and profession.strip():
        names = [item.strip() for item in profession.split(",") if item.strip()]
        if names:
            sub = (
                select(CaseVersionProfession.case_version_id)
                .join(Profession, Profession.id == CaseVersionProfession.profession_id)
                .where(Profession.name.in_(names))
            )
            statement = statement.where(CaseVersion.id.in_(sub))
    if tag_ids and tag_ids.strip():
        raw_ids: list[UUID] = []
        for token in tag_ids.split(","):
            token = token.strip()
            if not token:
                continue
            try:
                raw_ids.append(UUID(token))
            except ValueError:
                raise ApiError(1002, "tag_ids 格式非法", 200)
        if raw_ids:
            selected = (
                await session.execute(select(IdeologicalTag).where(IdeologicalTag.id.in_(raw_ids)))
            ).scalars().all()
            names: list[str] = []
            for tag in selected:
                names.append(tag.name)
                if tag.level == 1:
                    children = (
                        await session.execute(
                            select(IdeologicalTag.name).where(IdeologicalTag.parent_id == tag.id)
                        )
                    ).scalars().all()
                    names.extend(children)
            if names:
                sub = (
                    select(CaseVersionIdeologicalTag.case_version_id)
                    .join(IdeologicalTag, IdeologicalTag.id == CaseVersionIdeologicalTag.ideological_tag_id)
                    .where(IdeologicalTag.name.in_(names))
                )
                statement = statement.where(CaseVersion.id.in_(sub))
    statement = _apply_public_sort(statement, pairs)
    total = (await session.execute(select(func.count()).select_from(statement.subquery()))).scalar_one()
    rows = (await session.execute(statement.offset((page - 1) * size).limit(size))).all()
    relations = await version_relations(session, [version.id for _, version in rows])
    records = [_public_record(case, version, relations[version.id]) for case, version in rows]
    return {"records": records, "total": total, "page": page, "size": size}


async def _version_dict_for_checks(session: AsyncSession, version: CaseVersion) -> dict[str, Any]:
    relations = await version_relations(session, [version.id])
    rel = relations[version.id]
    data = {
        "title": version.title or "",
        "category": version.category,
        "source": version.source or "",
        "source_url": version.source_url or "",
        "background": version.background or "",
        "process": version.process or "",
        "result": version.result or "",
        "teaching_value": version.teaching_value or "",
        "keywords": list(version.keywords or []),
        "professional_knowledge": list(version.professional_knowledge or []),
        "profession": rel["profession"],
        "ideological_elements": rel["ideological_elements"],
    }
    return data


def _apply_version_payload(version: CaseVersion, data: dict[str, Any]) -> None:
    for key in ("title", "source", "source_url", "category", "background", "process", "result", "teaching_value"):
        if key in data:
            setattr(version, key, data[key])
    if "document_url" in data:
        version.document_url = data["document_url"]
    if "publish_date" in data:
        version.publish_date = data["publish_date"]
    if "collect_date" in data:
        version.collect_date = data["collect_date"] or date.today()
    if "keywords" in data:
        version.keywords = data["keywords"]
    if "professional_knowledge" in data:
        version.professional_knowledge = data["professional_knowledge"]


async def _apply_relations_from_payload(session: AsyncSession, version_id: UUID, payload: dict[str, Any]) -> None:
    tags = await load_tags_by_name(session)
    professions = await load_professions_by_name(session)
    existing = await version_relations(session, [version_id])
    current = existing[version_id]
    if "ideological_elements" in payload:
        names = payload["ideological_elements"]
        tag_ids = resolve_tag_ids(names, tags)
    else:
        tag_ids = [tags[name].id for name in current["ideological_elements"] if name in tags]
    if "profession" in payload:
        names = payload["profession"]
        profession_ids = resolve_profession_ids(names, professions)
    else:
        profession_ids = [professions[name].id for name in current["profession"] if name in professions]
    await set_version_relations(session, version_id, tag_ids, profession_ids)


async def create_draft(
    session: AsyncSession,
    user: User,
    payload: dict[str, Any],
    *,
    record_id: UUID | None = None,
) -> tuple[Case, CaseVersion]:
    data = validate_case_payload(payload)
    case = Case(case_code=await next_case_code(session), source_type="teacher", created_by=user.id)
    session.add(case)
    await session.flush()
    now = now_utc()
    version = CaseVersion(
        case_id=case.id,
        revision_no=1,
        schema_version=str(payload.get("version") or "V1.1"),
        review_status="draft",
        collect_date=data.get("collect_date") or date.today(),
        keywords=data.get("keywords", []),
        professional_knowledge=data.get("professional_knowledge", []),
        created_by=user.id,
        updated_by=user.id,
        created_at=now,
        updated_at=now,
    )
    _apply_version_payload(version, data)
    session.add(version)
    await session.flush()
    await _apply_relations_from_payload(session, version.id, data)
    if record_id is not None:
        record = await session.get(AiGenerationRecord, record_id)
        if record is not None and record.user_id == user.id and record.deleted_at is None:
            record.saved_case_id = case.id
            case.source_type = "ai"
    return case, version


async def update_draft(
    session: AsyncSession,
    case: Case,
    user: User,
    payload: dict[str, Any],
) -> dict[str, Any]:
    if "source_type" in payload:
        raise ApiError(4000, "source_type 不可修改", 200)
    version = await editing_version(session, case.id)
    if version is None:
        raise ApiError(4000, "当前状态不可编辑，已发布或已下线案例请先发起修订", 200)
    if version.review_status == "pending":
        raise ApiError(4000, "案例正在审核中，不能编辑", 200)
    if version.review_status == "rejected":
        raise ApiError(4000, "已驳回的案例不可编辑，请删除后重新发起", 200)
    if version.review_status not in EDITABLE_STATUSES:
        raise ApiError(4000, "当前状态不可编辑", 200)
    data = validate_case_payload(payload)
    _apply_version_payload(version, data)
    version.updated_by = user.id
    version.updated_at = now_utc()
    case.updated_at = now_utc()
    await _apply_relations_from_payload(session, version.id, data)
    return await detail_for_user(session, case, user) or {}


async def delete_case(session: AsyncSession, user: User, case: Case) -> None:
    version = await editing_version(session, case.id)
    if version is None or version.review_status not in ("draft", "rejected"):
        raise ApiError(4000, "仅草稿与审核驳回状态的案例可删除", 200)
    formal = await formal_version(session, case.id)
    code = case.case_code
    if formal is None:
        await session.delete(case)
    else:
        await session.delete(version)
    add_audit(
        session,
        operator_id=user.id,
        action="case_delete",
        target_type="case",
        target_id=code,
        detail={"from": version.review_status},
    )
    await session.commit()


async def submit_case(session: AsyncSession, settings: Settings, user: User, case: Case) -> dict[str, Any]:
    version = await editing_version(session, case.id)
    if version is None:
        raise ApiError(4000, "当前状态不允许提交", 200)
    if version.review_status not in EDITABLE_STATUSES:
        messages = {
            "pending": "案例正在审核中，不能重复提交",
            "rejected": "已驳回的案例不可提交，请删除后重新创建",
            "published": "已发布案例请先发起修订",
            "offline": "已下线案例请先发起修订",
        }
        raise ApiError(4000, messages.get(version.review_status, "当前状态不允许提交"), 200)
    checks = await _version_dict_for_checks(session, version)
    missing = missing_fields(checks)
    if missing:
        version.review_status = "needs_supplement"
        version.updated_at = now_utc()
        case.updated_at = now_utc()
        opinion = "缺失或未达标字段：" + ", ".join(missing)
        session.add(
            CaseReview(
                case_id=case.id,
                revision_no=version.revision_no,
                case_version_id=version.id,
                reviewer_id=None,
                result="needs_supplement",
                opinion=opinion,
            )
        )
        await session.commit()
        raise ApiError(
            4001,
            "内容不完整，无法提交审核",
            200,
            data={"missing": missing, "review_status": "needs_supplement"},
        )
    issues = content_safety_issues({**checks, "source": version.source or ""})
    if issues:
        raise ApiError(5000, "内容安全校验未通过：" + "、".join(issues), 200)
    creator = await session.get(User, case.created_by)
    is_admin_creator = creator is not None and creator.role == "admin" and case.created_by == user.id
    manual_import = False
    if case.import_batch_id is not None:
        batch = await session.get(CaseImportBatch, case.import_batch_id)
        manual_import = batch is not None and batch.origin == "manual"
    formal = await formal_version(session, case.id)
    republish_offline = formal is not None and formal.review_status == "offline"
    direct = is_admin_creator and not manual_import and case.source_type != "ai" and not republish_offline
    if direct:
        if not version.document_url:
            raise ApiError(4001, "缺少原文文件，不能发布", 200, data={"missing": ["content"], "review_status": version.review_status})
        relations = await version_relations(session, [version.id])
        rel = relations[version.id]
        ok, error = await kb.sync_case_document(session, settings, case, version, rel["ideological_elements"], rel["profession"])
        if not ok:
            add_audit(
                session,
                operator_id=user.id,
                action="kb_sync_failed",
                target_type="case",
                target_id=case.case_code,
                detail={"error": error},
            )
            await session.commit()
            raise ApiError(6003, "知识库同步失败，请稍后重试", 200)
        if formal is not None:
            await session.delete(formal)
            await session.flush()
        now = now_utc()
        version.review_status = "published"
        version.published_at = now
        version.updated_at = now
        case.updated_at = now
        add_audit(
            session,
            operator_id=user.id,
            action="case_publish",
            target_type="case",
            target_id=case.case_code,
            detail={"revision_no": version.revision_no, "from": "draft", "to": "published"},
        )
        await session.commit()
        return {"id": case.case_code, "review_status": "published"}
    version.review_status = "pending"
    version.updated_at = now_utc()
    case.updated_at = now_utc()
    await session.commit()
    return {"id": case.case_code, "review_status": "pending"}


async def review_case(
    session: AsyncSession,
    settings: Settings,
    reviewer: User,
    case: Case,
    result: str,
    opinion: str | None,
    *,
    commit: bool = True,
) -> dict[str, Any]:
    if result not in ("approved", "needs_supplement", "rejected"):
        raise ApiError(1002, "result 取值非法", 200)
    if result in ("needs_supplement", "rejected") and not (opinion or "").strip():
        raise ApiError(1001, "请填写审核意见", 200)
    version = await editing_version(session, case.id)
    if version is None or version.review_status != "pending":
        raise ApiError(4000, "当前状态不是待审核", 200)
    opinion_text = (opinion or "").strip() or None
    if result == "approved":
        if not version.document_url:
            raise ApiError(4001, "缺少原文文件，不能发布", 200)
        relations = await version_relations(session, [version.id])
        rel = relations[version.id]
        ok, error = await kb.sync_case_document(session, settings, case, version, rel["ideological_elements"], rel["profession"])
        if not ok:
            add_audit(
                session,
                operator_id=reviewer.id,
                action="kb_sync_failed",
                target_type="case",
                target_id=case.case_code,
                detail={"error": error},
            )
            if commit:
                await session.commit()
            raise ApiError(6003, "知识库同步失败，请稍后重试", 200)
        formal = await formal_version(session, case.id)
        if formal is not None and formal.id != version.id:
            await session.delete(formal)
            await session.flush()
        now = now_utc()
        version.review_status = "published"
        version.published_at = now
        version.updated_at = now
        case.updated_at = now
        session.add(
            CaseReview(
                case_id=case.id,
                revision_no=version.revision_no,
                case_version_id=version.id,
                reviewer_id=reviewer.id,
                result="approved",
                opinion=opinion_text,
            )
        )
        add_audit(
            session,
            operator_id=reviewer.id,
            action="case_review",
            target_type="case",
            target_id=case.case_code,
            detail={"result": "approved", "from": "pending", "to": "published", "opinion": opinion_text},
        )
        if commit:
            await session.commit()
        return {"id": case.case_code, "review_status": "published"}
    version.review_status = result
    version.updated_at = now_utc()
    case.updated_at = now_utc()
    session.add(
        CaseReview(
            case_id=case.id,
            revision_no=version.revision_no,
            case_version_id=version.id,
            reviewer_id=reviewer.id,
            result=result,
            opinion=opinion_text,
        )
    )
    add_audit(
        session,
        operator_id=reviewer.id,
        action="case_review",
        target_type="case",
        target_id=case.case_code,
        detail={"result": result, "from": "pending", "to": result, "opinion": opinion_text},
    )
    if commit:
        await session.commit()
    return {"id": case.case_code, "review_status": result}


async def offline_case(
    session: AsyncSession,
    settings: Settings,
    admin: User,
    case: Case,
    reason: str,
) -> dict[str, Any]:
    if not (reason or "").strip():
        raise ApiError(1001, "请填写下线原因", 200)
    version = await formal_version(session, case.id)
    if version is None or version.review_status != "published":
        raise ApiError(4000, "当前状态不是已发布", 200)
    ok, error = await kb.remove_case_document(session, settings, case)
    if not ok:
        add_audit(
            session,
            operator_id=admin.id,
            action="kb_sync_failed",
            target_type="case",
            target_id=case.case_code,
            detail={"error": error},
        )
        await session.commit()
        raise ApiError(6003, "知识库同步失败，请稍后重试", 200)
    now = now_utc()
    version.review_status = "offline"
    version.offline_at = now
    version.updated_at = now
    case.updated_at = now
    session.add(
        CaseReview(
            case_id=case.id,
            revision_no=version.revision_no,
            case_version_id=version.id,
            reviewer_id=admin.id,
            result="offline",
            opinion=reason.strip(),
        )
    )
    add_audit(
        session,
        operator_id=admin.id,
        action="case_offline",
        target_type="case",
        target_id=case.case_code,
        detail={"reason": reason.strip(), "from": "published", "to": "offline"},
    )
    await session.commit()
    return {"id": case.case_code, "review_status": "offline"}


async def revise_case(session: AsyncSession, user: User, case: Case) -> dict[str, Any]:
    editing = await editing_version(session, case.id)
    if editing is not None:
        hints = {
            "draft": "当前已有草稿，可直接编辑，无需发起修订",
            "needs_supplement": "当前状态可直接编辑，无需发起修订",
            "pending": "案例正在审核中，不能发起修订",
            "rejected": "已驳回的案例不可编辑，请删除后重新发起",
        }
        raise ApiError(4000, hints.get(editing.review_status, "当前状态不允许发起修订"), 200)
    formal = await formal_version(session, case.id)
    if formal is None:
        raise ApiError(4000, "当前状态不允许发起修订，只有已发布或已下线案例可以发起修订", 200)
    versions = await all_versions(session, case.id)
    max_revision = max((item.revision_no for item in versions), default=0)
    now = now_utc()
    copy = CaseVersion(
        case_id=case.id,
        revision_no=max_revision + 1,
        schema_version=formal.schema_version,
        title=formal.title,
        source=formal.source,
        source_url=formal.source_url,
        document_url=formal.document_url,
        publish_date=formal.publish_date,
        collect_date=formal.collect_date,
        category=formal.category,
        review_status="draft",
        background=formal.background,
        process=formal.process,
        result=formal.result,
        keywords=list(formal.keywords or []),
        professional_knowledge=list(formal.professional_knowledge or []),
        teaching_value=formal.teaching_value,
        created_by=user.id,
        updated_by=user.id,
        created_at=now,
        updated_at=now,
    )
    session.add(copy)
    await session.flush()
    relations = await version_relations(session, [formal.id])
    rel = relations[formal.id]
    tags = await load_tags_by_name(session)
    professions = await load_professions_by_name(session)
    tag_ids = [tags[name].id for name in rel["ideological_elements"] if name in tags]
    profession_ids = [professions[name].id for name in rel["profession"] if name in professions]
    await set_version_relations(session, copy.id, tag_ids, profession_ids)
    case.updated_at = now
    await session.commit()
    return {"id": case.case_code, "review_status": "draft"}


async def review_info(session: AsyncSession, case: Case) -> dict[str, Any]:
    editing = await editing_version(session, case.id)
    formal = await formal_version(session, case.id)
    current_status = editing.review_status if editing else (formal.review_status if formal else "")
    current_revision = editing.revision_no if editing else (formal.revision_no if formal else 0)
    rows = (
        await session.execute(
            select(CaseReview, User.username)
            .outerjoin(User, User.id == CaseReview.reviewer_id)
            .where(CaseReview.case_id == case.id)
            .order_by(CaseReview.revision_no.desc(), CaseReview.created_at.desc())
        )
    ).all()
    history: list[dict[str, Any]] = []
    latest: dict[str, Any] | None = None
    for review, reviewer_name in rows:
        item = {
            "result": review.result,
            "opinion": review.opinion,
            "reviewer_name": reviewer_name,
            "reviewed_at": iso(review.created_at),
            "revision_no": review.revision_no,
        }
        history.append(item)
        if latest is None and review.revision_no == current_revision:
            latest = {k: v for k, v in item.items() if k != "revision_no"}
    return {"review_status": current_status, "latest": latest, "history": history}

