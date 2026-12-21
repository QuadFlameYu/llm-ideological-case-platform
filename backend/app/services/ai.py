from __future__ import annotations

import asyncio
from datetime import date
from typing import Any, AsyncIterator
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.models import AiGenerationRecord, Case, CaseVersion, QaRecord
from app.services import ai_engine
from app.services.cases import now_utc
from app.services.dicts import version_relations

CHUNK_SIZE = 20
CHUNK_DELAY = 0.008


def provenance_source(references: list[dict[str, str]]) -> str:
    if not references:
        return "AI辅助生成"
    refs_text = "、".join(f"{item['id']}《{item['title']}》" for item in references)
    return f"AI辅助生成（参考案例：{refs_text}）"


def compose_generated_text(case: dict[str, Any]) -> str:
    lines = [
        f"【案例标题】{case.get('title', '')}",
        f"【内容分类】{case.get('category', '')}",
        f"【来源】{case.get('source', '')}",
        "",
        "【案例背景】",
        str(case.get("background") or ""),
        "",
        "【案例过程】",
        str(case.get("process") or ""),
        "",
        "【案例结果】",
        str(case.get("result") or ""),
        "",
        f"【适用专业】{'、'.join(case.get('profession') or [])}",
        f"【关键词】{'、'.join(case.get('keywords') or [])}",
        f"【专业知识点】{'、'.join(case.get('professional_knowledge') or [])}",
        f"【思政元素】{'、'.join(case.get('ideological_elements') or [])}",
        "",
        "【教学应用价值】",
        str(case.get("teaching_value") or ""),
    ]
    return "\n".join(lines)


def _chunks(text: str, size: int = CHUNK_SIZE) -> list[str]:
    return [text[index : index + size] for index in range(0, len(text), size)]


async def find_references(session: AsyncSession, params: dict[str, Any]) -> list[dict[str, str]]:
    rows = (
        await session.execute(
            select(Case, CaseVersion)
            .join(CaseVersion, CaseVersion.case_id == Case.id)
            .where(CaseVersion.review_status == "published")
        )
    ).all()
    if not rows:
        return []
    relations = await version_relations(session, [version.id for _, version in rows])
    tags = set(params.get("ideological_elements") or [])
    professions = set(params.get("profession") or [])
    keywords = [str(item).lower() for item in (params.get("keywords") or []) if str(item).strip()]
    scored: list[tuple[int, date, str, Case, CaseVersion]] = []
    for case, version in rows:
        rel = relations[version.id]
        score = 0
        score += 3 * len(tags & set(rel["ideological_elements"]))
        score += 4 * len(professions & set(rel["profession"]))
        title_text = (version.title or "").lower()
        keywords_text = " ".join(version.keywords or []).lower()
        knowledge_text = " ".join(version.professional_knowledge or []).lower()
        body_text = f"{(version.background or '')} {(version.process or '')}".lower()
        keyword_hits = 0
        for keyword in keywords:
            if not keyword:
                continue
            if keyword in title_text:
                score += 8
                keyword_hits += 1
            elif keyword in keywords_text:
                score += 6
                keyword_hits += 1
            elif keyword in knowledge_text or keyword in body_text:
                score += 3
                keyword_hits += 1
        if keywords and keyword_hits == 0 and not (tags & set(rel["ideological_elements"])):
            continue
        if score > 0:
            scored.append((score, version.publish_date or date.min, case.case_code, case, version))
    scored.sort(key=lambda item: (-item[0], -(item[1].toordinal()), item[2]))
    return [
        {
            "id": case.case_code,
            "title": version.title or "",
            "source": version.source or "",
            "background": (version.background or "")[:160],
        }
        for _, _, _, case, version in scored[:3]
    ]


def build_references(version: Any, rel: dict[str, list[str]], question: str = "") -> list[dict[str, str]]:
    candidates = [
        ("案例背景", version.background),
        ("案例过程", version.process),
        ("案例结果", version.result),
        ("教学应用价值", version.teaching_value),
        ("思政元素", "、".join(rel.get("ideological_elements") or [])),
        ("专业知识点", "、".join(version.professional_knowledge or [])),
    ]
    items: list[dict[str, str]] = []
    for section, text in candidates:
        if text and str(text).strip():
            items.append({"section": section, "text": str(text).strip()[:300]})
    if question:
        priority = []
        if "思政" in question or "价值" in question or "元素" in question:
            priority = ["思政元素", "教学应用价值"]
        elif "过程" in question or "实施" in question or "难点" in question or "方法" in question:
            priority = ["案例过程", "专业知识点"]
        elif "结果" in question or "成效" in question or "成果" in question:
            priority = ["案例结果", "教学应用价值"]
        elif "背景" in question or "来源" in question:
            priority = ["案例背景"]
        if priority:
            items.sort(key=lambda item: 0 if item["section"] in priority else 1)
    return items[:4]


def references_from_data(data: dict[str, Any], question: str = "") -> list[dict[str, str]]:
    class _Version:
        pass

    version = _Version()
    version.background = data.get("background") or ""
    version.process = data.get("process") or ""
    version.result = data.get("result") or ""
    version.teaching_value = data.get("teaching_value") or ""
    version.professional_knowledge = list(data.get("professional_knowledge") or [])
    rel = {"ideological_elements": list(data.get("ideological_elements") or [])}
    return build_references(version, rel, question)


def ask_context(version: CaseVersion, rel: dict[str, list[str]]) -> dict[str, Any]:
    return {
        "title": version.title or "",
        "category": version.category or "",
        "source": version.source or "",
        "background": version.background or "",
        "process": version.process or "",
        "result": version.result or "",
        "teaching_value": version.teaching_value or "",
        "ideological_elements": rel.get("ideological_elements") or [],
        "professional_knowledge": list(version.professional_knowledge or []),
        "keywords": list(version.keywords or []),
    }


def generated_context(data: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    return {
        "title": data.get("title") or "",
        "category": data.get("category") or "",
        "source": data.get("source") or "",
        "background": data.get("background") or "",
        "process": data.get("process") or "",
        "result": data.get("result") or "",
        "teaching_value": data.get("teaching_value") or "",
        "ideological_elements": list(data.get("ideological_elements") or params.get("ideological_elements") or []),
        "professional_knowledge": list(data.get("professional_knowledge") or []),
        "keywords": list(data.get("keywords") or []),
    }


async def generate_events(
    session_factory: async_sessionmaker,
    settings: Settings,
    user_id: UUID,
    params: dict[str, Any],
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    references_full: list[dict[str, str]] = []
    try:
        async with session_factory() as session:
            references_full = await find_references(session, params)
    except Exception:
        references_full = []
    references = [{"id": item["id"], "title": item["title"]} for item in references_full]
    if references:
        yield ("references", {"items": references})
    if ai_engine.llm_configured(settings):
        yield ("progress", {"stage": "drafting", "index": 0, "total": 3, "message": "正在生成候选案例…"})
    else:
        yield ("progress", {"stage": "drafting", "index": 0, "total": 3, "message": "未配置 LLM_API_KEY，当前使用内置演示生成器…"})
    try:
        drafts = await ai_engine.generate_candidates(settings, params, references_full)
    except Exception:
        yield ("error", {"code": 6000, "message": "AI 服务暂不可用，请稍后重试"})
        return
    if not drafts:
        yield ("error", {"code": 6001, "message": "生成结果为空，请调整条件后重试"})
        return
    total = len(drafts)
    for index in range(1, total + 1):
        yield ("progress", {"stage": "drafting", "index": index, "total": total, "message": f"生成第 {index}/{total} 稿"})
    for index in range(1, total + 1):
        yield ("progress", {"stage": "evaluating", "index": index, "total": total, "message": f"评分中（{index}/{total}）"})
    best = max(drafts, key=lambda item: item["evaluation"]["total"])
    best["case"]["source"] = provenance_source(references_full)
    best["case"]["source_url"] = ""
    text = compose_generated_text(best["case"])
    for chunk in _chunks(text):
        yield ("content", {"delta": chunk})
        await asyncio.sleep(CHUNK_DELAY)
    yield ("evaluation", best["evaluation"])
    async with session_factory() as session:
        record = AiGenerationRecord(
            user_id=user_id,
            input_params=params,
            result_content=text,
            result_data=best["case"],
            references=references,
            evaluation=best["evaluation"],
            created_at=now_utc(),
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)
        record_id = str(record.id)
    yield ("done", {"record_id": record_id})


async def answer_events(
    settings: Settings,
    context: dict[str, Any],
    references: list[dict[str, str]],
    question: str,
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    yield ("progress", {"stage": "retrieving", "message": "正在检索案例内容"})
    yield ("references", {"items": references})
    try:
        answer = await ai_engine.answer_question(settings, context, question, references)
    except Exception:
        yield ("error", {"code": 6000, "message": "AI 服务暂不可用，请稍后重试"})
        return
    if not answer or not answer.strip():
        yield ("error", {"code": 6001, "message": "回答结果为空，请稍后重试"})
        return
    for chunk in _chunks(answer):
        yield ("content", {"delta": chunk})
        await asyncio.sleep(CHUNK_DELAY)
    yield ("done", {"record_id": None})


async def ask_events(
    session_factory: async_sessionmaker,
    settings: Settings,
    user_id: UUID,
    case_id: UUID,
    context: dict[str, Any],
    references: list[dict[str, str]],
    question: str,
) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    yield ("progress", {"stage": "retrieving", "message": "正在检索案例内容"})
    yield ("references", {"items": references})
    try:
        answer = await ai_engine.answer_question(settings, context, question, references)
    except Exception:
        yield ("error", {"code": 6000, "message": "AI 服务暂不可用，请稍后重试"})
        return
    if not answer or not answer.strip():
        yield ("error", {"code": 6001, "message": "回答结果为空，请稍后重试"})
        return
    for chunk in _chunks(answer):
        yield ("content", {"delta": chunk})
        await asyncio.sleep(CHUNK_DELAY)
    async with session_factory() as session:
        record = QaRecord(
            user_id=user_id,
            case_id=case_id,
            question=question,
            answer=answer,
            references=references,
            created_at=now_utc(),
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)
        record_id = str(record.id)
    yield ("done", {"record_id": record_id})
