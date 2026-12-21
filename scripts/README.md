# 演示与联调脚本

## 环境配置（组内快速启动）

- 仓库根目录的 `.env.example` 是可直接运行的本地开发模板（数据库密码、开发用 SECRET_KEY、端口均已配好）。
- `demo.env` 含组内共享的演示用 DeepSeek Key，因仓库为公开仓库**不入库**：向组内成员获取后放到仓库根目录，`scripts/dev.ps1` 会自动把它复制为 `.env`。
- 没有 `demo.env` 时首次启动会使用 `.env.example`：除 AI 生成/问答使用内置演示生成器外，其他功能与演示完全一致；如需真实大模型生成效果，请在 `.env` 中填写 `LLM_API_KEY`（DeepSeek）。

如果本机此前用其他密码初始化过 PostgreSQL 数据卷，需要先删除旧卷再启动，否则密码不匹配：

```powershell
docker compose --env-file .env -f infra/compose.yaml down -v
```

> `demo.env` 与 `.env` 中的密钥仅供组内演示，请勿提交到仓库或对外传播。

## 一键启动后端

在项目根目录执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1
```

脚本会依次完成：检查 `.env` → 启动 PostgreSQL → 等待健康 → 准备 Python 3.13 虚拟环境 → 执行迁移 → 写入种子数据 → 启动 FastAPI。

## 启动前端

另开一个终端：

```bash
cd frontend
npm install --registry=https://registry.npmmirror.com
npm run dev
```

访问 `http://localhost:5174`，Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`。

## 环境自检（配置 / 数据库 / 大模型连通性）

```bash
backend/.venv/Scripts/python scripts/check_env.py
```

会依次检查配置加载、数据库连接、大模型是否配置及能否连通 DeepSeek，并给出失败原因提示。

### AI 生成没有调用大模型 / 调用失败怎么办

1. 确认仓库根目录 `.env` 中 `LLM_PROVIDER=openai` 且 `LLM_API_KEY` 已填写（有 `demo.env` 时删除旧 `.env` 后重新运行 `dev.ps1` 即可自动生成）；
2. 运行上面的 `check_env.py` 看是“未配置”还是“调用失败”；
3. 常见原因：
   - `LLM_API_KEY` 为空（`dev.ps1` 会提示）：生成会使用内置演示生成器，结果呈模板化；
   - Key 失效或余额不足：接口返回 401/402/429，按提示更换 Key 或充值；
   - 网络无法访问 `https://api.deepseek.com`（超时）：检查网络或使用代理，恢复后重试；
   - 修改 `.env` 后没有重启后端：重新运行 `dev.ps1` 或重启 uvicorn；
4. 也可以直接访问 `GET /api/v1/health/llm` 查看当前是 `llm` 还是 `builtin` 模式；
5. 配置了 Key 但模型调用失败时，接口会返回“AI 服务暂不可用或超时”，不会静默换成模板；后端日志会打印具体失败原因。

## 演示账号

| 角色 | 账号 | 密码 |
|---|---|---|
| 学生 | student01 | Demo1234 |
| 教师 | teacher01 | Demo1234 |
| 管理员 | admin01 | Demo1234 |

## 端到端冒烟

后端启动后，在项目根目录执行：

```bash
backend/.venv/Scripts/python scripts/e2e_smoke.py
```

覆盖登录、检索、收藏、教师生产与提交、审核发布、修订与下线、AI 生成与问答、批量导入、导出、用户与字典管理、审计日志。

## 回退到 Mock

如果现场后端异常，可让前端回到旧的假数据：

```bash
cd frontend
VITE_USE_MOCK=true npm run dev
```

Windows PowerShell：

```powershell
$env:VITE_USE_MOCK="true"; npm run dev
```
