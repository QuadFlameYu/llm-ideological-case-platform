from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.models import CaseVersionIdeologicalTag, CaseVersionProfession, IdeologicalTag, Profession


async def load_tags_by_name(session: AsyncSession) -> dict[str, IdeologicalTag]:
    rows = (await session.execute(select(IdeologicalTag))).scalars().all()
    return {row.name: row for row in rows}


async def load_professions_by_name(session: AsyncSession) -> dict[str, Profession]:
    rows = (await session.execute(select(Profession))).scalars().all()
    return {row.name: row for row in rows}


def resolve_tag_ids(names: list[str], tags: dict[str, IdeologicalTag]) -> list[UUID]:
    resolved: list[UUID] = []
    for name in names:
        tag = tags.get(name)
        if tag is None or not tag.is_active:
            raise ApiError(1002, f"思政标签不存在或已停用：{name}", 200)
        if tag.id not in resolved:
            resolved.append(tag.id)
    return resolved


def resolve_profession_ids(names: list[str], professions: dict[str, Profession]) -> list[UUID]:
    resolved: list[UUID] = []
    for name in names:
        profession = professions.get(name)
        if profession is None or not profession.is_active:
            raise ApiError(1002, f"专业不存在或已停用：{name}", 200)
        if profession.id not in resolved:
            resolved.append(profession.id)
    return resolved


async def version_relations(session: AsyncSession, version_ids: list[UUID]) -> dict[UUID, dict[str, list[str]]]:
    result: dict[UUID, dict[str, list[str]]] = {vid: {"profession": [], "ideological_elements": []} for vid in version_ids}
    if not version_ids:
        return result
    prof_rows = (
        await session.execute(
            select(CaseVersionProfession.case_version_id, Profession.name)
            .join(Profession, Profession.id == CaseVersionProfession.profession_id)
            .where(CaseVersionProfession.case_version_id.in_(version_ids))
            .order_by(CaseVersionProfession.sort_order, Profession.name)
        )
    ).all()
    for version_id, name in prof_rows:
        result[version_id]["profession"].append(name)
    tag_rows = (
        await session.execute(
            select(CaseVersionIdeologicalTag.case_version_id, IdeologicalTag.name)
            .join(IdeologicalTag, IdeologicalTag.id == CaseVersionIdeologicalTag.ideological_tag_id)
            .where(CaseVersionIdeologicalTag.case_version_id.in_(version_ids))
            .order_by(CaseVersionIdeologicalTag.sort_order, IdeologicalTag.name)
        )
    ).all()
    for version_id, name in tag_rows:
        result[version_id]["ideological_elements"].append(name)
    return result


async def set_version_relations(session: AsyncSession, version_id: UUID, tag_ids: list[UUID], profession_ids: list[UUID]) -> None:
    await session.execute(CaseVersionProfession.__table__.delete().where(CaseVersionProfession.case_version_id == version_id))
    await session.execute(
        CaseVersionIdeologicalTag.__table__.delete().where(CaseVersionIdeologicalTag.case_version_id == version_id)
    )
    for index, tag_id in enumerate(tag_ids):
        session.add(CaseVersionIdeologicalTag(case_version_id=version_id, ideological_tag_id=tag_id, sort_order=index))
    for index, profession_id in enumerate(profession_ids):
        session.add(CaseVersionProfession(case_version_id=version_id, profession_id=profession_id, sort_order=index))
