import json
import re
from datetime import date, datetime
from typing import Any

from app.core.errors import ApiError

CATEGORIES = ("人物案例", "政策文件", "行业案例", "新闻资讯", "专业资料", "项目资料")
SOURCE_TYPES = ("crawler", "manual", "teacher", "ai")
REVIEW_STATUSES = ("draft", "pending", "needs_supplement", "rejected", "published", "offline")
EDITABLE_STATUSES = ("draft", "needs_supplement")
EDITING_STATUSES = ("draft", "pending", "needs_supplement", "rejected")
TERMINAL_STATUSES = ("published", "offline")

PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,}$")
URL_RE = re.compile(r"^https?://[^\s]+$")
DATE_RE = re.compile(r"^\d{8}$")
LIST_SPLIT_RE = re.compile(r"[;；|]")

SENSITIVE_WORDS = (
    "暴力恐怖",
    "分裂国家",
    "颠覆政权",
    "邪教",
    "色情",
    "赌博",
    "毒品",
    "涉密",
    "民族仇恨",
)


def validate_password(password: str) -> None:
    if not isinstance(password, str) or not PASSWORD_RE.match(password):
        raise ApiError(1002, "密码长度不少于 8 位，且须同时包含字母和数字", 200)


def parse_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not DATE_RE.match(value.strip()):
        raise ApiError(1002, "日期格式应为 YYYYMMDD", 200)
    try:
        return datetime.strptime(value.strip(), "%Y%m%d").date()
    except ValueError:
        raise ApiError(1002, "日期格式应为 YYYYMMDD", 200)


def format_date(value: date | None) -> str | None:
    return value.strftime("%Y%m%d") if value else None


def parse_str_list(value: Any, field: str = "字段") -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        items = value
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, list):
                items = parsed
            else:
                items = re.split(r"[;；|,，]", text)
        else:
            items = re.split(r"[;；|,，]", text)
    else:
        raise ApiError(1002, f"{field} 应为字符串数组", 200)
    result: list[str] = []
    for item in items:
        if item is None:
            continue
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return result


def parse_list_field(value: Any) -> list[str]:
    return parse_str_list(value, "列表字段")


def check_url(value: str | None, field: str = "source_url") -> None:
    if value and not URL_RE.match(value.strip()):
        raise ApiError(1002, f"{field} 须为 http/https 链接", 200)


def validate_case_payload(data: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ("title", "source", "source_url", "category", "background", "process", "result", "teaching_value"):
        if key in data:
            value = data[key]
            if value is not None and not isinstance(value, str):
                raise ApiError(1002, f"{key} 应为字符串", 200)
            text = value.strip() if isinstance(value, str) else None
            out[key] = text or None
    if "document_url" in data or "content" in data:
        value = data.get("document_url", data.get("content"))
        if value is not None and not isinstance(value, str):
            raise ApiError(1002, "content 应为字符串", 200)
        text = value.strip() if isinstance(value, str) else None
        out["document_url"] = text or None
        if out.get("document_url"):
            check_url(out["document_url"], "content")
    if out.get("category") and out["category"] not in CATEGORIES:
        raise ApiError(1002, "category 取值非法", 200)
    if out.get("source_url"):
        check_url(out["source_url"], "source_url")
    if out.get("title") and len(out["title"]) > 200:
        raise ApiError(1002, "标题长度不能超过 200 字", 200)
    if "publish_date" in data:
        out["publish_date"] = parse_date(data["publish_date"])
    if "collect_date" in data:
        out["collect_date"] = parse_date(data["collect_date"])
    for key in ("keywords", "professional_knowledge", "profession", "ideological_elements"):
        if key in data:
            out[key] = parse_str_list(data[key], key)
    if "keywords" in out and len(out["keywords"]) > 50:
        raise ApiError(1002, "关键词数量过多", 200)
    return out


def missing_fields(version: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    if len((version.get("title") or "").strip()) < 2:
        missing.append("title")
    if version.get("category") not in CATEGORIES:
        missing.append("category")
    if len((version.get("source") or "").strip()) < 2:
        missing.append("source")
    url = (version.get("source_url") or "").strip()
    if not url or not URL_RE.match(url):
        missing.append("source_url")
    if len((version.get("background") or "").strip()) < 10:
        missing.append("background")
    if len((version.get("process") or "").strip()) < 20:
        missing.append("process")
    if len((version.get("result") or "").strip()) < 5:
        missing.append("result")
    if len((version.get("teaching_value") or "").strip()) < 10:
        missing.append("teaching_value")
    if not version.get("keywords"):
        missing.append("keywords")
    if not version.get("professional_knowledge"):
        missing.append("professional_knowledge")
    if not version.get("profession"):
        missing.append("profession")
    if not version.get("ideological_elements"):
        missing.append("ideological_elements")
    return missing


def content_safety_issues(version: dict[str, Any]) -> list[str]:
    text = " ".join(
        str(version.get(key) or "")
        for key in ("title", "source", "background", "process", "result", "teaching_value")
    )
    text += " " + " ".join(str(item) for item in (version.get("keywords") or []))
    return [word for word in SENSITIVE_WORDS if word in text]
