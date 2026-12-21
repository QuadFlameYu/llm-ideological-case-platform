from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Response
from sqlalchemy import select

from app.core.deps import CaseReader, Exporter, SessionDep
from app.core.errors import ApiError
from app.core.response import ok
from app.core.validators import format_date
from app.models import Case, Favorite, User
from app.services import export as export_service
from app.services.cases import (
    detail_for_user,
    editing_version,
    find_case,
    formal_version,
    list_public_cases,
    now_utc,
)
from app.services.dicts import version_relations

router = APIRouter(tags=["案例检索与浏览"])

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@router.get("/cases", summary="检索已发布案例")
async def search_cases(
    user: CaseReader,
    session: SessionDep,
    keyword: str | None = None,
    tag_ids: str | None = None,
    profession: str | None = None,
    category: str | None = None,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    data = await list_public_cases(
        session,
        keyword=keyword,
        tag_ids=tag_ids,
        profession=profession,
        category=category,
        page=page,
        size=size,
        sort=sort,
    )
    return ok(data)


@router.get("/cases/{case_ref}", summary="案例详情")
async def case_detail(case_ref: str, user: CaseReader, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    data = await detail_for_user(session, case, user)
    if data is None:
        raise ApiError(3000, "案例不存在", 404)
    return ok(data)


@router.post("/cases/{case_ref}/favorite", summary="收藏案例")
async def favorite_case(case_ref: str, user: CaseReader, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在或未发布", 404)
    formal = await formal_version(session, case.id)
    if formal is None or formal.review_status != "published":
        raise ApiError(3000, "案例不存在或未发布", 404)
    existing = (
        await session.execute(
            select(Favorite).where(Favorite.user_id == user.id, Favorite.case_id == case.id)
        )
    ).scalar_one_or_none()
    if existing is None:
        session.add(Favorite(user_id=user.id, case_id=case.id, created_at=now_utc()))
        await session.commit()
    return ok({"favorited": True})


@router.delete("/cases/{case_ref}/favorite", summary="取消收藏")
async def unfavorite_case(case_ref: str, user: CaseReader, session: SessionDep) -> dict[str, Any]:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    existing = (
        await session.execute(
            select(Favorite).where(Favorite.user_id == user.id, Favorite.case_id == case.id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        await session.delete(existing)
        await session.commit()
    return ok({"favorited": False})


@router.get("/users/me/favorites", summary="我的收藏")
async def my_favorites(
    user: CaseReader,
    session: SessionDep,
    page: int = 1,
    size: int = 10,
    sort: str | None = None,
) -> dict[str, Any]:
    page = max(1, int(page))
    size = min(max(1, int(size)), 100)
    sort_raw = (sort or "favorited_at,desc").strip()
    field, _, direction = sort_raw.partition(",")
    field = field.strip()
    descending = direction.strip().lower() != "asc"
    if field not in ("favorited_at", "publish_date"):
        raise ApiError(1002, f"sort 字段不在白名单内：{field}", 200)
    rows = (
        await session.execute(
            select(Favorite, Case).join(Case, Case.id == Favorite.case_id).where(Favorite.user_id == user.id)
        )
    ).all()
    items: list[dict[str, Any]] = []
    formal_cache: dict[Any, Any] = {}
    for favorite, case in rows:
        formal = await formal_version(session, case.id)
        if formal is None:
            continue
        formal_cache[case.id] = formal
        relations = await version_relations(session, [formal.id])
        rel = relations[formal.id]
        items.append(
            {
                "id": case.case_code,
                "title": formal.title or "",
                "category": formal.category or "",
                "ideological_elements": rel["ideological_elements"],
                "profession": rel["profession"],
                "source": formal.source or "",
                "publish_date": format_date(formal.publish_date),
                "source_type": case.source_type,
                "review_status": formal.review_status,
                "favorited_at": favorite.created_at.isoformat() if favorite.created_at else None,
                "_publish": formal.publish_date,
            }
        )
    if field == "publish_date":
        items.sort(key=lambda item: (item["_publish"] is None, item["_publish"] or 0), reverse=descending)
    else:
        items.sort(key=lambda item: item["favorited_at"] or "", reverse=descending)
    total = len(items)
    paged = items[(page - 1) * size : page * size]
    for item in paged:
        item.pop("_publish", None)
    return ok({"records": paged, "total": total, "page": page, "size": size})


@router.get("/cases/{case_ref}/export", summary="案例导出 Word")
async def export_case(case_ref: str, user: Exporter, session: SessionDep) -> Response:
    case = await find_case(session, case_ref)
    if case is None:
        raise ApiError(3000, "案例不存在", 404)
    formal = await formal_version(session, case.id)
    published = formal if formal is not None and formal.review_status == "published" else None
    if user.role == "teacher":
        if published is None:
            if case.created_by == user.id:
                raise ApiError(2001, "教师仅可导出已发布案例", 403)
            raise ApiError(3000, "案例不存在", 404)
        version = published
    else:
        version = formal or await editing_version(session, case.id)
        if version is None:
            raise ApiError(3000, "案例不存在", 404)
    relations = await version_relations(session, [version.id])
    rel = relations[version.id]
    content = export_service.build_docx(case.case_code, version, rel["ideological_elements"], rel["profession"])
    title_part = export_service.clean_filename_title(version.title)
    utf8_name = f"案例_{case.case_code}_{title_part}.docx"
    ascii_name = f"case_{case.case_code}.docx"
    headers = {
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(utf8_name)}"
    }
    return Response(content=content, media_type=DOCX_MEDIA_TYPE, headers=headers)
