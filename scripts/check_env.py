"""环境自检：配置加载、数据库连接、大模型配置与连通性。"""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import get_settings
from app.db.session import DatabaseManager
from app.services import ai_engine


def check_db(settings) -> None:
    async def run() -> int:
        manager = DatabaseManager(str(settings.database_url))
        try:
            async with manager.engine.connect() as conn:
                await conn.exec_driver_sql("select 1")
                tables = (
                    await conn.exec_driver_sql(
                        "select count(*) from information_schema.tables where table_schema = 'public'"
                    )
                ).scalar()
                return int(tables or 0)
        finally:
            await manager.dispose()

    tables = asyncio.run(run())
    print(f"[2/3] 数据库连接: OK（public 表数量 {tables}）")


def check_llm(settings) -> int:
    if not ai_engine.llm_configured(settings):
        print(f"[3/3] 大模型: 未配置（LLM_PROVIDER={settings.llm_provider}，LLM_API_KEY 为空或占位值）")
        print("      当前 AI 生成/问答使用内置演示生成器（结果呈模板化）。")
        print("      如需真实大模型：向组内获取 demo.env 放到仓库根目录后重启 dev.ps1，")
        print("      或在仓库根目录 .env 中填写 LLM_API_KEY 后重启后端。")
        return 0
    base_url = str(settings.llm_base_url).strip().rstrip("/")
    api_key = settings.llm_api_key.get_secret_value().strip()
    model = settings.llm_model or "deepseek-chat"
    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": [{"role": "user", "content": "只回复 ok"}], "max_tokens": 5},
            timeout=min(settings.llm_timeout_seconds, 30),
        )
    except Exception as exc:
        print(f"[3/3] 大模型: 无法连接 {base_url} - {type(exc).__name__}: {str(exc)[:120]}")
        print("      请检查网络能否访问该地址（校园网可能需要代理），或稍后重试。")
        return 1
    if response.status_code == 200:
        print(f"[3/3] 大模型: 调用成功（model={model}, base={base_url}）")
        return 0
    print(f"[3/3] 大模型: 调用失败 HTTP {response.status_code} - {response.text[:160]}")
    if response.status_code in (401, 403):
        print("      请检查 LLM_API_KEY 是否有效或已被重置。")
    elif response.status_code == 402:
        print("      模型账户余额不足，请充值或更换 Key。")
    elif response.status_code == 429:
        print("      请求过于频繁或额度受限，请稍后重试。")
    return 1


def main() -> int:
    settings = get_settings()
    print(f"[1/3] 配置加载: OK（APP_ENV={settings.app_env}, LLM_PROVIDER={settings.llm_provider}）")
    try:
        check_db(settings)
    except Exception as exc:
        print(f"[2/3] 数据库连接: 失败 - {type(exc).__name__}: {str(exc)[:160]}")
        print("      请确认 PostgreSQL 已启动（docker compose --env-file .env -f infra/compose.yaml up -d postgres）")
        print("      并检查 .env 中 DATABASE_URL 的用户名、密码、端口与数据库是否一致。")
        return 1
    return check_llm(settings)


if __name__ == "__main__":
    sys.exit(main())
