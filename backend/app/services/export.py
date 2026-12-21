import csv
import io
import re
from typing import Any

from docx import Document

from app.core.errors import ApiError
from app.core.validators import format_date
from app.models import Case, CaseVersion

EXPORT_COLUMNS = [
    "id",
    "title",
    "category",
    "source",
    "source_url",
    "publish_date",
    "collect_date",
    "profession",
    "keywords",
    "background",
    "content",
    "process",
    "result",
    "professional_knowledge",
    "ideological_elements",
    "teaching_value",
    "review_status",
    "version",
]


def clean_filename_title(title: str | None) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", title or "").strip()
    return cleaned[:80] or "未命名案例"


def build_docx(case_code: str, version: CaseVersion, tags: list[str], professions: list[str]) -> bytes:
    document = Document()
    document.add_heading(version.title or "（未填写标题）", level=1)
    meta_lines: list[tuple[str, str]] = [
        ("来源", version.source or ""),
        ("原文链接", version.source_url or ""),
        ("发布日期", format_date(version.publish_date) or "待核实"),
        ("内容分类", version.category or ""),
        ("适用专业", "、".join(professions)),
        ("思政标签", "、".join(tags)),
    ]
    for label, value in meta_lines:
        if value:
            paragraph = document.add_paragraph()
            label_run = paragraph.add_run(f"{label}：")
            label_run.bold = True
            paragraph.add_run(value)
    sections: list[tuple[str, str | None]] = [
        ("案例背景", version.background),
        ("案例过程", version.process),
        ("案例结果", version.result),
    ]
    for heading, text in sections:
        if text and text.strip():
            document.add_heading(heading, level=2)
            document.add_paragraph(text.strip())
    if version.keywords:
        document.add_heading("关键词", level=2)
        document.add_paragraph("、".join(version.keywords))
    if version.professional_knowledge:
        document.add_heading("专业知识点", level=2)
        document.add_paragraph("、".join(version.professional_knowledge))
    if version.teaching_value and version.teaching_value.strip():
        document.add_heading("教学应用价值", level=2)
        document.add_paragraph(version.teaching_value.strip())
    if version.document_url:
        document.add_heading("原文附件", level=2)
        document.add_paragraph(version.document_url)
    footer_text = (
        f"来源链接：{version.source_url or '无'}    "
        "本文件由课程思政案例库平台导出，仅供教学使用"
    )
    for section in document.sections:
        footer_paragraph = section.footer.paragraphs[0]
        footer_paragraph.text = footer_text
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _csv_safe(value: Any) -> str:
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@"):
        text = "'" + text
    return text


def version_csv_row(case: Case, version: CaseVersion, rel: dict[str, list[str]]) -> list[str]:
    row = [
        case.case_code,
        version.title or "",
        version.category or "",
        version.source or "",
        version.source_url or "",
        format_date(version.publish_date) or "",
        format_date(version.collect_date) or "",
        ";".join(rel.get("profession") or []),
        ";".join(version.keywords or []),
        version.background or "",
        version.document_url or "",
        version.process or "",
        version.result or "",
        ";".join(version.professional_knowledge or []),
        ";".join(rel.get("ideological_elements") or []),
        version.teaching_value or "",
        version.review_status,
        version.schema_version,
    ]
    return [_csv_safe(item) for item in row]


def build_csv(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(EXPORT_COLUMNS)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


def decode_csv(content: bytes) -> list[tuple[int, dict[str, str]]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ApiError(6002, "文件解析失败：请使用 UTF-8 编码的 CSV", 200)
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise ApiError(6002, "文件解析失败：文件为空", 200)
    header = [item.strip().lstrip("﻿") for item in rows[0]]
    if "title" not in header:
        raise ApiError(6002, "文件解析失败：缺少表头或 title 列", 200)
    result: list[tuple[int, dict[str, str]]] = []
    for index, row in enumerate(rows[1:], start=2):
        if not any(cell.strip() for cell in row):
            continue
        record = {header[i]: (row[i].strip() if i < len(row) else "") for i in range(len(header))}
        result.append((index, record))
    return result
