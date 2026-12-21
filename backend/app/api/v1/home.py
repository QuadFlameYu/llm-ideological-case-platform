from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import CaseReader, SessionDep
from app.core.errors import ApiError
from app.core.response import ok
from app.models import IdeologicalTag, Profession
from app.services.stats import home_index_data

router = APIRouter(tags=["基础字典与首页"])


def _tag_dict(tag: IdeologicalTag) -> dict[str, Any]:
    return {
        "id": str(tag.id),
        "name": tag.name,
        "level": tag.level,
        "parent_id": str(tag.parent_id) if tag.parent_id else None,
        "sort_order": tag.sort_order,
    }


@router.get("/tags", summary="思政标签字典")
async def list_tags(
    user: CaseReader,
    session: SessionDep,
    level: int | None = None,
    parent_id: str | None = None,
) -> dict[str, Any]:
    if level is not None and level not in (1, 2):
        raise ApiError(1002, "level 取值非法", 200)
    rows = (
        await session.execute(
            select(IdeologicalTag)
            .where(IdeologicalTag.is_active.is_(True))
            .order_by(IdeologicalTag.sort_order, IdeologicalTag.name)
        )
    ).scalars().all()
    if level is not None:
        return ok({"items": [_tag_dict(tag) for tag in rows if tag.level == level]})
    if parent_id is not None:
        try:
            pid = UUID(parent_id)
        except ValueError:
            raise ApiError(1002, "parent_id 格式非法", 200)
        return ok({"items": [_tag_dict(tag) for tag in rows if tag.parent_id == pid]})
    children: dict[UUID, list[IdeologicalTag]] = defaultdict(list)
    for tag in rows:
        if tag.level == 2 and tag.parent_id is not None:
            children[tag.parent_id].append(tag)
    items: list[dict[str, Any]] = []
    for tag in rows:
        if tag.level != 1:
            continue
        item = _tag_dict(tag)
        item["children"] = [_tag_dict(child) for child in children.get(tag.id, [])]
        items.append(item)
    return ok({"items": items})


@router.get("/professions", summary="专业字典")
async def list_professions(
    user: CaseReader,
    session: SessionDep,
    keyword: str | None = None,
) -> dict[str, Any]:
    statement = (
        select(Profession)
        .where(Profession.is_active.is_(True))
        .order_by(Profession.sort_order, Profession.name)
    )
    if keyword and keyword.strip():
        statement = statement.where(Profession.name.ilike(f"%{keyword.strip()}%"))
    rows = (await session.execute(statement)).scalars().all()
    return ok(
        {
            "items": [
                {"id": str(item.id), "name": item.name, "sort_order": item.sort_order}
                for item in rows
            ]
        }
    )


@router.get("/home/index-data", summary="首页平台数据")
async def home_data(user: CaseReader, session: SessionDep) -> dict[str, Any]:
    return ok(await home_index_data(session))
