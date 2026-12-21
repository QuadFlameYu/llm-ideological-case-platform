from __future__ import annotations

import re
from datetime import datetime
from io import BytesIO

from app.core.config import Settings
from app.core.errors import ApiError
from app.services import ai_engine

ALLOWED_EXTENSIONS = {"txt", "doc", "docx", "pdf"}
MAX_SIZE = 20 * 1024 * 1024
DATE_PATTERNS = (
    re.compile(r"(20\d{2})[年\-/.](\d{1,2})[月\-/.](\d{1,2})"),
    re.compile(r"(20\d{2})(\d{2})(\d{2})"),
)
SOURCE_PATTERN = re.compile(r"来源[:：]\s*([^\n，。;；]{2,40})")


def _extract_doc_binary(data: bytes) -> str:
    candidates: list[str] = []
    for encoding in ("utf-16le", "gb18030", "utf-8"):
        try:
            decoded = data.decode(encoding, errors="ignore")
        except Exception:
            continue
        runs = re.findall(r"[一-鿿\w，。；：、“”（）\-\.\s]{8,}", decoded)
        candidates.extend(part.strip() for part in runs if len(part.strip()) >= 8)
        if sum(len(item) for item in candidates) > 200:
            break
    return "\n".join(candidates)


def extract_text(filename: str, data: bytes) -> str:
    if len(data) > MAX_SIZE:
        raise ApiError(1002, "文件大小不能超过 20MB", 200)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ApiError(1002, "仅支持 txt/doc/docx/pdf 格式", 200)
    try:
        if extension == "txt":
            if b"\x00" in data[:1024] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                raise ApiError(6002, "文件解析失败，请手工填写", 200)
            text = ""
            for encoding in ("utf-8-sig", "utf-8", "gb18030"):
                try:
                    text = data.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            if not text:
                raise ApiError(6002, "文件解析失败，请手工填写", 200)
        elif extension == "docx":
            if not data.startswith(b"PK"):
                raise ApiError(6002, "文件解析失败，请手工填写", 200)
            from docx import Document

            document = Document(BytesIO(data))
            parts = [paragraph.text for paragraph in document.paragraphs]
            for table in document.tables:
                for row in table.rows:
                    parts.append(" ".join(cell.text for cell in row.cells))
            text = "\n".join(parts)
        elif extension == "pdf":
            if not data.startswith(b"%PDF"):
                raise ApiError(6002, "文件解析失败，请手工填写", 200)
            from pypdf import PdfReader

            reader = PdfReader(BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
        else:
            if not (data.startswith(b"\xd0\xcf\x11\xe0") or data.startswith(b"PK")):
                raise ApiError(6002, "文件解析失败，请手工填写", 200)
            text = _extract_doc_binary(data)
    except ApiError:
        raise
    except Exception:
        raise ApiError(6002, "文件解析失败，请手工填写", 200)
    if not text or not text.strip():
        raise ApiError(6002, "未能从文件中提取文字，请手工填写", 200)
    return text.strip()


def _normalize_date(match: re.Match[str]) -> str:
    year, month, day = match.group(1), int(match.group(2)), int(match.group(3))
    try:
        return datetime(int(year), month, day).strftime("%Y%m%d")
    except ValueError:
        return ""


def rule_fields(text: str) -> dict[str, str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    title = lines[0] if lines else ""
    title = re.sub(r"^(#+|\d+[\.、]\s*|【|\[)", "", title).strip("】] ")[:80]
    publish_date = ""
    for pattern in DATE_PATTERNS:
        match = pattern.search(text)
        if match:
            publish_date = _normalize_date(match)
            if publish_date:
                break
    source_match = SOURCE_PATTERN.search(text)
    source = source_match.group(1).strip() if source_match else ""
    body = "\n".join(lines[1:]) if len(lines) > 1 else text
    background = re.sub(r"\s+", " ", body).strip()[:200]
    if not background:
        background = re.sub(r"\s+", " ", text).strip()[:200]
    return {
        "title": title,
        "source": source,
        "publish_date": publish_date,
        "background": background,
    }


async def extract_candidate_fields(settings: Settings, text: str) -> dict[str, object]:
    fallback = rule_fields(text)
    if not ai_engine._llm_configured(settings):
        return fallback
    try:
        extracted = await ai_engine.extract_fields(settings, text)
    except Exception:
        return fallback
    result: dict[str, object] = dict(fallback)
    for key, value in extracted.items():
        if value:
            result[key] = value
    return result
