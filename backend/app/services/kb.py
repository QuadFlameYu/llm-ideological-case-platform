from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Case, CaseMaxkbDocument, CaseVersion

KB_ID = "local"


def compose_document(case_code: str, version: CaseVersion, tags: list[str], professions: list[str]) -> str:
    lines: list[str] = []
    lines.append(f"{case_code} {version.title or ''}".strip())
    info_parts: list[str] = []
    if version.category:
        info_parts.append(f"分类：{version.category}")
    if version.source:
        info_parts.append(f"来源：{version.source}")
    if professions:
        info_parts.append(f"适用专业：{'、'.join(professions)}")
    if tags:
        info_parts.append(f"思政标签：{'、'.join(tags)}")
    if version.keywords:
        info_parts.append(f"关键词：{'、'.join(version.keywords)}")
    if version.publish_date:
        info_parts.append(f"原文发布时间：{version.publish_date.strftime('%Y%m%d')}")
    if info_parts:
        lines.append("基本信息：" + "；".join(info_parts))
    sections: list[tuple[str, str | None]] = [
        ("案例背景", version.background),
        ("案例过程", version.process),
        ("案例结果", version.result),
        ("教学应用价值", version.teaching_value),
    ]
    for label, content in sections:
        if content and content.strip():
            lines.append(f"{label}：{content.strip()}")
    if version.professional_knowledge:
        lines.append(f"专业知识点：{'、'.join(version.professional_knowledge)}")
    if version.source_url:
        lines.append(f"出处：{version.source_url}")
    return "\n".join(lines)


def is_local_mode(settings: Settings) -> bool:
    return bool(
        settings.maxkb_mock_enabled
        or settings.maxkb_base_url is None
        or settings.maxkb_api_key is None
        or not settings.maxkb_api_key.get_secret_value()
    )


async def _http_sync(settings: Settings, case: Case, text: str, existing: CaseMaxkbDocument | None) -> tuple[bool, str | None, str | None]:
    base = str(settings.maxkb_base_url).rstrip("/")
    headers = {"Authorization": f"Bearer {settings.maxkb_api_key.get_secret_value()}"}
    kb_id = getattr(settings, "maxkb_kb_id", "default")
    timeout = settings.maxkb_timeout_seconds
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            if existing is not None and existing.document_id and existing.sync_status == "synced":
                response = await client.put(
                    f"{base}/api/dataset/document/{existing.document_id}",
                    headers=headers,
                    json={"name": f"{case.case_code} {text.splitlines()[0].split(' ', 1)[-1]}", "paragraphs": [{"content": text}]},
                )
            else:
                response = await client.post(
                    f"{base}/api/dataset/{kb_id}/document",
                    headers=headers,
                    json={"name": f"{case.case_code} {text.splitlines()[0].split(' ', 1)[-1]}", "paragraphs": [{"content": text}]},
                )
            response.raise_for_status()
            payload: Any = response.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        document_id = None
        if isinstance(data, dict):
            document_id = data.get("id") or (data.get("data") or {}).get("id") if isinstance(data.get("data"), dict) else data.get("id")
        return True, str(document_id) if document_id else (existing.document_id if existing else None), None
    except Exception as exc:
        return False, None, f"MaxKB 同步失败：{type(exc).__name__}"


async def _http_remove(settings: Settings, document_id: str | None) -> tuple[bool, str | None]:
    if not document_id:
        return True, None
    base = str(settings.maxkb_base_url).rstrip("/")
    headers = {"Authorization": f"Bearer {settings.maxkb_api_key.get_secret_value()}"}
    try:
        async with httpx.AsyncClient(timeout=settings.maxkb_timeout_seconds, follow_redirects=False) as client:
            response = await client.delete(f"{base}/api/dataset/document/{document_id}", headers=headers)
            if response.status_code in (200, 204, 404):
                return True, None
        return False, "MaxKB 文档删除失败"
    except Exception as exc:
        return False, f"MaxKB 文档删除失败：{type(exc).__name__}"


async def get_mapping(session: AsyncSession, case_id) -> CaseMaxkbDocument | None:
    return (
        await session.execute(
            select(CaseMaxkbDocument).where(CaseMaxkbDocument.case_id == case_id, CaseMaxkbDocument.kb_id == KB_ID)
        )
    ).scalar_one_or_none()


async def sync_case_document(
    session: AsyncSession,
    settings: Settings,
    case: Case,
    version: CaseVersion,
    tags: list[str],
    professions: list[str],
) -> tuple[bool, str | None]:
    mapping = await get_mapping(session, case.id)
    if is_local_mode(settings):
        now = datetime.now(timezone.utc)
        if mapping is None:
            mapping = CaseMaxkbDocument(case_id=case.id, kb_id=KB_ID)
            session.add(mapping)
        mapping.document_id = f"local-{case.case_code}"
        mapping.sync_status = "synced"
        mapping.synced_at = now
        mapping.error_message = None
        mapping.updated_at = now
        return True, None
    text = compose_document(case.case_code, version, tags, professions)
    ok, document_id, error = await _http_sync(settings, case, text, mapping)
    now = datetime.now(timezone.utc)
    if mapping is None:
        mapping = CaseMaxkbDocument(case_id=case.id, kb_id=KB_ID)
        session.add(mapping)
    if ok:
        mapping.document_id = document_id
        mapping.sync_status = "synced"
        mapping.synced_at = now
        mapping.error_message = None
    else:
        mapping.sync_status = "failed"
        mapping.error_message = error
    mapping.updated_at = now
    return ok, error


async def remove_case_document(session: AsyncSession, settings: Settings, case: Case) -> tuple[bool, str | None]:
    mapping = await get_mapping(session, case.id)
    if is_local_mode(settings):
        now = datetime.now(timezone.utc)
        if mapping is None:
            mapping = CaseMaxkbDocument(case_id=case.id, kb_id=KB_ID)
            session.add(mapping)
        mapping.sync_status = "removed"
        mapping.document_id = None
        mapping.error_message = None
        mapping.updated_at = now
        return True, None
    ok, error = await _http_remove(settings, mapping.document_id if mapping else None)
    now = datetime.now(timezone.utc)
    if mapping is None:
        mapping = CaseMaxkbDocument(case_id=case.id, kb_id=KB_ID)
        session.add(mapping)
    if ok:
        mapping.sync_status = "removed"
        mapping.document_id = None
        mapping.error_message = None
    else:
        mapping.sync_status = "failed"
        mapping.error_message = error
    mapping.updated_at = now
    return ok, error
