# OpenDesign 启动与生产链路验证说明

本文档只保留当前代码可用、且你要执行的核心流程：

- 启动后端（FastAPI）
- 启动前端（Web）
- 在 Web 端验证真实模型（`gpt-5-nano`）链路

## 1. 环境要求

- Windows 10/11
- Node.js 18+
- Python 3.11+

## 2. 一次性安装

在仓库根目录执行：

```powershell
npm install
```

在 backend 目录执行：

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## 3. 后端配置（生产联调用）

在 backend 目录准备配置文件：

```powershell
Set-Location backend
Copy-Item .env.example .env -Force
```

至少确认以下配置项正确：

```env
OPENAI_API_KEY=你的真实 OpenAI Key
DEFAULT_MODEL=openai:gpt-5-nano
MODEL_PROVIDER_DEFAULT=openai:gpt-5-nano

# Agent 鉴权（前端默认会带这三项）
AGENT_API_KEY=dev-local-key
AGENT_ALLOWED_TENANT=opendesign-prod
AGENT_ALLOWED_CLIENT=web-console

# gpt-5 系列建议超时
OPENAI_TIMEOUT_SECONDS=60
OPENAI_COMPLEX_TIMEOUT_SECONDS=90
OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60
```

说明：

- `OPENAI_API_KEY` 是模型调用凭据。
- `AGENT_API_KEY` 是你自己服务的接口鉴权密钥，不是 OpenAI Key。

## 4. 启动后端（统一方式）

统一在 `backend` 目录启动，避免环境与日志路径混淆：

```powershell
Set-Location backend
.\.venv\Scripts\python -m uvicorn main:app --env-file .env --host 127.0.0.1 --port 8000
```

健康检查：

- 打开 http://127.0.0.1:8000/health
- 返回 `{"status":"ok"}` 即后端正常。

杀掉进程：

## 5. 启动前端（Web）

在仓库根目录执行：

```powershell
npm run dev
```

访问：

- http://localhost:1420

说明：

- Vite 已代理 `/api` 与 `/ws/agent` 到后端 `127.0.0.1:8000`。
- 前端默认 Agent 鉴权头为：
  - `Authorization: Bearer dev-local-key`
  - `X-Tenant-Id: opendesign-prod`
  - `X-Client-Id: web-console`

如需改成你自己的值，可在启动前设置：

```powershell
$env:VITE_AGENT_API_KEY="your-agent-key"
$env:VITE_AGENT_TENANT_ID="your-tenant"
$env:VITE_AGENT_CLIENT_ID="your-client"
npm run dev
```

## 6. Web 端真实模型验证（必做）

目标：验证 `gpt-5-nano` 在当前系统的真实可用性。

1. 保持后端、前端都在运行。
2. 打开页面中的 `Agent Runtime` 面板。
3. 输入测试提示词，例如：`请简要列出钢梁校核步骤`。
4. 模型输入 `openai:gpt-5-nano`。
5. 点击执行，观察：
   - 任务创建成功（拿到 task_id）
   - 事件流持续更新（progress / heartbeat / result）
   - 最终状态为 `completed`

如果页面执行失败，可用接口二次确认：

```powershell
$headers = @{
	Authorization = 'Bearer dev-local-key'
	'X-Tenant-Id' = 'opendesign-prod'
	'X-Client-Id' = 'web-console'
}

$body = @{
	input_prompt = '请简要列出钢梁校核步骤'
	model_profile = 'openai:gpt-5-nano'
} | ConvertTo-Json

$execute = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/agent/execute?inline=true' -Headers $headers -ContentType 'application/json' -Body $body
$execute

Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/api/agent/$($execute.task_id)/status" -Headers $headers
```

## 7. 常见问题（当前版本）

### 7.1 `--env-file .env` 报找不到文件

原因：未在 `backend` 目录执行启动命令。

处理：先执行 `Set-Location backend`，再按第 4 节命令启动。

### 7.2 Agent 接口返回 401/403

原因：前端请求头与后端 `.env` 中允许值不一致。

处理：对齐以下三项：

- `Authorization` 对应 `AGENT_API_KEY`
- `X-Tenant-Id` 对应 `AGENT_ALLOWED_TENANT`
- `X-Client-Id` 对应 `AGENT_ALLOWED_CLIENT`

### 7.3 `gpt-5-nano` 偶发超时或 `PROVIDER_UNAVAILABLE`

原因：超时阈值过低会触发上层取消。

处理：确保 `.env` 中至少包含：

```env
OPENAI_TIMEOUT_SECONDS=60
OPENAI_COMPLEX_TIMEOUT_SECONDS=90
OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60
```

### 7.4 端口冲突

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
Get-NetTCPConnection -LocalPort 1420 -State Listen
```

---

如需再验证桌面端（Tauri），在 Web 链路通过后再执行 `scripts\run-tauri-dev.cmd`。
