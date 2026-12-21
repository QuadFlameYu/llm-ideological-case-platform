from collections import defaultdict
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.validators import SOURCE_TYPES, format_date
from app.models import Case, CaseVersion, Favorite, IdeologicalTag, Profession, QaRecord


async def home_index_data(session: AsyncSession) -> dict[str, Any]:
    rows = (
        await session.execute(
            select(Case, CaseVersion)
            .join(CaseVersion, CaseVersion.case_id == Case.id)
            .where(CaseVersion.review_status == "published")
        )
    ).all()
    total_cases = len(rows)
    total_ai = sum(1 for case, _ in rows if case.source_type == "ai")
    total_professions = (
        await session.execute(select(func.count(Profession.id)).where(Profession.is_active.is_(True)))
    ).scalar_one()
    total_tags = (
        await session.execute(
            select(func.count(IdeologicalTag.id)).where(
                IdeologicalTag.is_active.is_(True), IdeologicalTag.level == 1
            )
        )
    ).scalar_one()
    fav_rows = (await session.execute(select(Favorite.case_id, func.count(Favorite.id)).group_by(Favorite.case_id))).all()
    qa_rows = (await session.execute(select(QaRecord.case_id, func.count(QaRecord.id)).group_by(QaRecord.case_id))).all()
    fav_map = {case_id: count for case_id, count in fav_rows}
    qa_map = {case_id: count for case_id, count in qa_rows}
    scored: list[tuple[int, date, str, Case, CaseVersion]] = []
    for case, version in rows:
        heat = fav_map.get(case.id, 0) + qa_map.get(case.id, 0) * 2
        scored.append((heat, version.publish_date or date.min, case.case_code, case, version))
    scored.sort(key=lambda item: (-item[0], -item[1].toordinal(), item[2]))
    hot_cases = [
        {
            "id": case.case_code,
            "title": version.title or "",
            "category": version.category or "",
            "publish_date": format_date(version.publish_date),
            "heat": heat,
        }
        for heat, _, _, case, version in scored[:6]
    ]
    return {
        "total_cases": total_cases,
        "total_professions": total_professions,
        "total_tags": total_tags,
        "total_ai_generated": total_ai,
        "hot_cases": hot_cases,
    }


async def admin_statistics(session: AsyncSession) -> dict[str, Any]:
    cases = (await session.execute(select(Case))).scalars().all()
    versions = (await session.execute(select(CaseVersion))).scalars().all()
    by_case: dict[Any, list[CaseVersion]] = defaultdict(list)
    for version in versions:
        by_case[version.case_id].append(version)
    published_cases = 0
    offline_cases = 0
    for case in cases:
        statuses = {version.review_status for version in by_case.get(case.id, [])}
        if "published" in statuses:
            published_cases += 1
        elif "offline" in statuses:
            offline_cases += 1
    pending_reviews = sum(1 for version in versions if version.review_status == "pending")
    from app.models import User

    total_users = (await session.execute(select(func.count(User.id)))).scalar_one()
    source_counts: dict[str, int] = {source_type: 0 for source_type in SOURCE_TYPES}
    category_counts: dict[str, int] = defaultdict(int)
    for case in cases:
        if case.source_type in source_counts:
            source_counts[case.source_type] += 1
        case_versions = by_case.get(case.id, [])
        representative: CaseVersion | None = None
        for version in case_versions:
            if version.review_status == "published":
                representative = version
                break
        if representative is None:
            for version in case_versions:
                if version.review_status == "offline":
                    representative = version
                    break
        if representative is None and case_versions:
            representative = max(case_versions, key=lambda item: item.revision_no)
        if representative is not None and representative.category:
            category_counts[representative.category] += 1
    return {
        "total_cases": len(cases),
        "published_cases": published_cases,
        "offline_cases": offline_cases,
        "pending_reviews": pending_reviews,
        "total_users": total_users,
        "source_distribution": [
            {"type": source_type, "count": source_counts[source_type]} for source_type in SOURCE_TYPES
        ],
        "category_distribution": [
            {"category": category, "count": count} for category, count in sorted(category_counts.items())
        ],
    }
