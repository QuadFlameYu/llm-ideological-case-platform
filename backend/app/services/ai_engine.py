import json
import logging
from datetime import datetime
from typing import Any

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

ANGLES = ("课堂讲授与案例研讨", "项目驱动式学习", "小组协作探究", "情境模拟与角色扮演", "专题研讨与反思总结")


def _today() -> str:
    return datetime.now().strftime("%Y%m%d")


def _strip_fence(text: str) -> str:
    content = text.strip()
    if content.startswith("```"):
        content = content[3:]
        if content.lower().startswith("json"):
            content = content[4:]
        if content.endswith("```"):
            content = content[:-3]
    return content.strip()


def _clamp_score(value: Any) -> int:
    try:
        score = int(round(float(value)))
    except (TypeError, ValueError):
        score = 8
    return min(max(score, 1), 10)


def generate_builtin(params: dict[str, Any], references: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    ideological_list = list(params.get("ideological_elements") or ["科技自立自强"])
    professions = list(params.get("profession") or ["相关专业"])
    keywords = [str(item) for item in (params.get("keywords") or []) if str(item).strip()]
    refs = references or []
    drafts: list[dict[str, Any]] = []
    for variant in range(3):
        profession = professions[variant % len(professions)]
        topic = keywords[variant % len(keywords)] if keywords else f"{profession}课程思政"
        subject = ideological_list[variant % len(ideological_list)]
        ref = refs[variant % len(refs)] if refs else None
        ref_title = (ref or {}).get("title") or ""
        ref_bg = ((ref or {}).get("background") or "").strip().rstrip("。")
        if ref_title:
            title = f"{ref_title}的启示：{profession}专业课程思政教学案例"
        else:
            title = f"{topic}中的{subject}：{profession}专业教学案例"
        if ref_title:
            background = (
                f"案例库中《{ref_title}》呈现了相关领域的真实实践{('：' + ref_bg) if ref_bg else ''}。"
                f"本案例面向{profession}专业课程，围绕“{topic}”组织教学，引导学生理解“{subject}”的现实意义。"
            )
        else:
            background = (
                f"在{profession}专业教学与人才培养过程中，围绕“{topic}”相关实践，将“{subject}”等思政元素"
                "融入课程教学，回应专业教育与价值引领相融合的现实需求。"
            )
        case = {
            "title": title,
            "category": "行业案例",
            "source": "AI辅助生成",
            "source_url": "",
            "publish_date": _today(),
            "background": background,
            "process": (
                f"课堂以{ANGLES[variant % len(ANGLES)]}为主线：教师先以“{topic}”的真实实践导入并提出问题情境；"
                f"随后组织学生分组查阅资料、开展讨论，从{profession}专业视角分析技术路径与价值取向；"
                f"再引导学生归纳“{subject}”在本领域的体现；最后通过研讨与反思总结，将思政元素内化为职业素养与责任意识。"
            ),
            "result": f"学生围绕“{topic}”完成分析与讨论，深化了对“{subject}”的理解，提升了运用{profession}专业知识分析现实问题的能力。",
            "profession": professions,
            "keywords": keywords[:3] if keywords else [topic, "课程思政", "教学案例"],
            "professional_knowledge": [topic] + [item for item in keywords if item != topic][:2],
            "ideological_elements": ideological_list[:3],
            "teaching_value": (
                f"本案例适用于{profession}相关课程，结合“{topic}”相关知识点，引导学生在专业学习中体会"
                f"“{subject}”的时代价值，实现知识传授与价值引领相统一。"
            ),
            "content": "",
        }
        dimensions = [
            {"name": "思政相关性", "score": _clamp_score(8 + variant % 3), "comment": "思政元素与专业内容结合紧密"},
            {"name": "内容质量", "score": _clamp_score(7 + (variant * 2) % 4), "comment": "内容完整，表述严谨"},
            {"name": "结构完整", "score": _clamp_score(8 + (variant + 1) % 2), "comment": "包含背景、过程、结果与教学价值"},
            {"name": "教学适用性", "score": _clamp_score(7 + (variant + 2) % 3), "comment": "适用于相关专业课程教学"},
        ]
        total = round(sum(item["score"] for item in dimensions) / len(dimensions) * 10)
        evaluation = {
            "total": total,
            "dimensions": dimensions,
            "suggestions": [
                "建议补充可核实的原文来源链接，增强案例可追溯性",
                f"可进一步结合“{topic}”补充具体教学环节与学时安排",
                "教学价值部分可补充目标课程与学情说明",
            ],
        }
        drafts.append({"case": case, "evaluation": evaluation})
    return drafts


def _normalize_evaluation(raw: Any, params: dict[str, Any]) -> dict[str, Any]:
    evaluation = raw if isinstance(raw, dict) else {}
    dimensions: list[dict[str, Any]] = []
    for item in evaluation.get("dimensions") or []:
        if isinstance(item, dict) and item.get("name"):
            dimensions.append(
                {
                    "name": str(item["name"]),
                    "score": _clamp_score(item.get("score", 8)),
                    "comment": str(item.get("comment") or ""),
                }
            )
    if not dimensions:
        dimensions = [
            {"name": "思政相关性", "score": 8, "comment": "思政元素与专业内容结合"},
            {"name": "内容质量", "score": 8, "comment": "内容完整"},
        ]
    try:
        total = int(round(float(evaluation.get("total"))))
    except (TypeError, ValueError):
        total = round(sum(item["score"] for item in dimensions) / len(dimensions) * 10)
    total = min(max(total, 0), 100)
    suggestions = [str(item) for item in (evaluation.get("suggestions") or []) if str(item).strip()]
    return {"total": total, "dimensions": dimensions, "suggestions": suggestions}


def _generate_prompt(params: dict[str, Any], references: list[dict[str, Any]] | None = None) -> str:
    ideological = "、".join(params.get("ideological_elements") or [])
    professions = "、".join(params.get("profession") or [])
    keywords = "、".join(params.get("keywords") or []) or "无"
    refs_block = ""
    if references:
        lines = []
        for idx, ref in enumerate(references[:3], 1):
            title = ref.get("title") or ""
            bg = (ref.get("background") or "").strip()[:120]
            source = ref.get("source") or ""
            extra = f"，来源：{source}" if source else ""
            extra += f"，摘要：{bg}" if bg else ""
            lines.append(f"{idx}. 《{title}》（{ref.get('id', '')}{extra}）")
        refs_block = (
            "\n平台已发布案例库中的参考案例（可借鉴其真实事件方向与写作风格，但不得照抄原文）：\n"
            + "\n".join(lines)
            + "\n"
        )
    return (
        "你是课程思政案例库的案例编辑。请根据以下条件生成 3 篇候选案例，并逐篇按维度评分（10 分制）。\n"
        f"思政方向：{ideological}\n适用专业：{professions}\n补充关键词：{keywords}\n"
        f"{refs_block}"
        "写作要求：\n"
        "1. 必须是基于真实公开事实的案例，例如国家重大工程、科技攻关、产业实践、公开政策或权威媒体报道；写明具体主体、项目/事件、时间、做法与成效，内容具体可信，避免空泛套话，不要使用“第一阶段/第二阶段/第三阶段”式模板化表述；\n"
        "2. 可借鉴给定参考案例中的真实事件与写法，但不得直接照抄原文；\n"
        "3. 不得编造无法核实的统计数据、机构或链接，source_url 固定留空字符串；source 固定填写“AI辅助生成”，不要填写或编造任何媒体、机构名称；\n"
        "4. 思政元素从给定思政方向中选择；\n"
        "5. 字符串内容中不要出现英文双引号，请使用中文引号“”或「」；\n"
        "6. 只返回 JSON，不要输出解释或 Markdown。\n"
        "返回格式：{\"drafts\":[{\"case\":{\"title\":\"...\",\"category\":\"人物案例/政策文件/行业案例/新闻资讯/专业资料/项目资料\","
        "\"source\":\"AI辅助生成\",\"source_url\":\"\",\"publish_date\":\"YYYYMMDD\",\"background\":\"...\",\"process\":\"...\","
        "\"result\":\"...\",\"profession\":[\"...\"],\"keywords\":[\"...\"],\"professional_knowledge\":[\"...\"],"
        "\"ideological_elements\":[\"...\"],\"teaching_value\":\"...\"},"
        "\"evaluation\":{\"total\":90,\"dimensions\":[{\"name\":\"思政相关性\",\"score\":9,\"comment\":\"...\"}],"
        "\"suggestions\":[\"...\"]}}]}"
    )


def _parse_json(content: str) -> Any:
    text = _strip_fence(content)
    try:
        return json.loads(text, strict=False)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1], strict=False)
        raise


def _normalize_drafts(payload: Any, params: dict[str, Any]) -> list[dict[str, Any]]:
    drafts: list[dict[str, Any]] = []
    if not isinstance(payload, dict):
        return drafts
    for item in payload.get("drafts") or []:
        if not isinstance(item, dict):
            continue
        case = dict(item.get("case") or {})
        if not case.get("title"):
            continue
        case.setdefault("category", "行业案例")
        case.setdefault("source", "AI辅助生成")
        case.setdefault("source_url", "")
        case.setdefault("publish_date", _today())
        case.setdefault("content", "")
        if not isinstance(case.get("profession"), list) or not case["profession"]:
            case["profession"] = list(params.get("profession") or [])
        if not isinstance(case.get("ideological_elements"), list) or not case["ideological_elements"]:
            case["ideological_elements"] = list(params.get("ideological_elements") or [])
        for list_key in ("keywords", "professional_knowledge"):
            if not isinstance(case.get(list_key), list):
                case[list_key] = []
        drafts.append({"case": case, "evaluation": _normalize_evaluation(item.get("evaluation"), params)})
    return drafts


async def _chat(settings: Settings, messages: list[dict[str, str]], *, json_mode: bool = False) -> str:
    base_url = str(settings.llm_base_url).strip().rstrip("/")
    api_key = settings.llm_api_key.get_secret_value().strip() if settings.llm_api_key else ""
    payload: dict[str, Any] = {
        "model": settings.llm_model or "deepseek-chat",
        "messages": messages,
        "temperature": 0.7,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
        response = await client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("模型响应格式异常") from exc


def llm_configured(settings: Settings) -> bool:
    if settings.llm_provider != "openai" or settings.llm_base_url is None or settings.llm_api_key is None:
        return False
    key = settings.llm_api_key.get_secret_value().strip()
    return bool(key) and key != "sk-xxxxxxxx"


_llm_configured = llm_configured


async def _generate_openai(settings: Settings, params: dict[str, Any], references: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    messages: list[dict[str, str]] = [
        {"role": "system", "content": "你是课程思政案例编辑，只输出合法 JSON。字符串内容不要出现英文双引号，请使用中文引号“”或「」。"},
        {"role": "user", "content": _generate_prompt(params, references)},
    ]
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            content = await _chat(settings, messages, json_mode=True)
            drafts = _normalize_drafts(_parse_json(content), params)
            if drafts:
                return drafts
            last_error = RuntimeError("模型未返回有效候选稿")
            logger.warning("LLM 输出缺少有效候选稿，重试")
        except Exception as exc:
            last_error = exc
            logger.warning("LLM 生成调用失败（第 %d 次）：%s", attempt + 1, exc)
        if attempt == 0:
            messages = messages + [
                {"role": "user", "content": "上一次输出不是合法 JSON。请重新只输出一个合法 JSON 对象，确保所有字符串内部没有未转义的英文双引号（改用中文引号“”或「」），不要输出任何额外文字。"}
            ]
    raise last_error or RuntimeError("模型生成失败")


async def generate_candidates(
    settings: Settings,
    params: dict[str, Any],
    references: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if not llm_configured(settings):
        return generate_builtin(params, references)
    return await _generate_openai(settings, params, references)


def answer_builtin(case_ctx: dict[str, Any], question: str, references: list[dict[str, str]]) -> str:
    title = case_ctx.get("title") or "该案例"
    lines = [f"关于「{title}」的解答：", "", f"针对您的问题“{question.strip()}”，结合案例内容分析如下："]
    mapping = [
        ("背景", case_ctx.get("background")),
        ("过程", case_ctx.get("process")),
        ("结果", case_ctx.get("result")),
        ("教学价值", case_ctx.get("teaching_value")),
    ]
    for label, value in mapping:
        if value and str(value).strip():
            lines.extend(["", f"{label}：{str(value).strip()}"])
    ideological = case_ctx.get("ideological_elements") or []
    knowledge = case_ctx.get("professional_knowledge") or []
    if ideological:
        lines.extend(["", f"思政元素：{'、'.join(ideological)}"])
    if knowledge:
        lines.extend(["", f"专业知识点：{'、'.join(knowledge)}"])
    if references:
        sections = "、".join(item["section"] for item in references if item.get("section"))
        lines.extend(["", f"以上回答依据本案例的{sections}。"])
    return "\n".join(lines)


def _ask_prompt(case_ctx: dict[str, Any], question: str, references: list[dict[str, str]]) -> str:
    refs = "\n".join(f"【{item['section']}】{item['text']}" for item in references) or "无"
    return (
        "你是课程思政案例助手。请仅基于下面的案例内容回答用户问题，回答要引用案例内容并注明依据，不要编造案例之外的事实。\n"
        f"案例标题：{case_ctx.get('title', '')}\n案例内容：{json.dumps(case_ctx, ensure_ascii=False)}\n"
        f"依据片段：\n{refs}\n\n用户问题：{question.strip()}"
    )


async def answer_question(
    settings: Settings,
    case_ctx: dict[str, Any],
    question: str,
    references: list[dict[str, str]],
) -> str:
    if not llm_configured(settings):
        return answer_builtin(case_ctx, question, references)
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            return await _chat(
                settings,
                [
                    {"role": "system", "content": "你是课程思政案例助手，回答基于当前案例内容。"},
                    {"role": "user", "content": _ask_prompt(case_ctx, question, references)},
                ],
            )
        except Exception as exc:
            last_error = exc
            logger.warning("LLM 问答调用失败（第 %d 次）：%s", attempt + 1, exc)
    raise last_error or RuntimeError("模型问答失败")


async def extract_fields(settings: Settings, text: str) -> dict[str, Any]:
    prompt = (
        "请从以下文本中抽取案例候选字段，无法确定的字段留空，只返回 JSON："
        "{\"title\":\"...\",\"source\":\"...\",\"publish_date\":\"YYYYMMDD或空\",\"background\":\"...\","
        "\"process\":\"...\",\"result\":\"...\",\"teaching_value\":\"...\",\"keywords\":[\"...\"],"
        "\"profession\":[\"...\"],\"ideological_elements\":[\"...\"]}。字符串内容中不要出现英文双引号。\n"
        f"文本：\n{text[:6000]}"
    )
    content = await _chat(
        settings,
        [
            {"role": "system", "content": "你是信息抽取助手，只输出 JSON。"},
            {"role": "user", "content": prompt},
        ],
        json_mode=True,
    )
    data = _parse_json(content)
    if not isinstance(data, dict):
        raise RuntimeError("抽取结果格式异常")
    keys = ("title", "source", "publish_date", "background", "process", "result", "teaching_value", "keywords", "profession", "ideological_elements")
    return {key: data.get(key) for key in keys if data.get(key) not in (None, "", [])}
