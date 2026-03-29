# Tutorial: 本地 Web Agent 快速上手

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-29
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 前置条件

- Windows 10/11
- Node.js 18+
- Python 3.11+

## 2. 目标结果

完成本地最小闭环：

1. 后端可启动并健康检查通过
2. 前端可访问并连通后端
3. `gpt-5-nano` 可完成一次任务执行

## 3. 一次性安装

在仓库根目录执行：

```powershell
npm install
```

在 `backend` 目录执行：

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## 4. 配置后端环境

在 `backend` 目录创建 `.env`：

```powershell
Set-Location backend
Copy-Item .env.example .env -Force
```

至少确认以下项：

```env
OPENAI_API_KEY=你的真实 OpenAI Key
DEFAULT_MODEL=openai:gpt-5-nano
MODEL_PROVIDER_DEFAULT=openai:gpt-5-nano
AGENT_API_KEY=dev-local-key
AGENT_ALLOWED_TENANT=opendesign-prod
AGENT_ALLOWED_CLIENT=web-console
OPENAI_TIMEOUT_SECONDS=60
OPENAI_COMPLEX_TIMEOUT_SECONDS=90
OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60
```

## 5. 启动后端

```powershell
Set-Location backend
.\.venv\Scripts\python -m uvicorn main:app --env-file .env --host 127.0.0.1 --port 8000
```

健康检查：

- 打开 http://127.0.0.1:8000/health
- 返回 `{"status":"ok"}`

## 6. 启动前端

在仓库根目录执行：

```powershell
npm run dev
```

访问：

- http://localhost:1420

## 7. 执行一次真实模型验证

1. 保持前后端都在运行。
2. 打开 `Agent Runtime` 面板。
3. 输入提示词：`请简要列出钢梁校核步骤`。
4. 模型输入：`openai:gpt-5-nano`。
5. 点击执行，确认拿到 `completed`。

## 8. 进阶验证（API 方式）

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

## 9. 相关文档

- 故障排查：`../runbooks/local-runtime-troubleshooting.md`
- Provider 故障：`../runbooks/incident-provider-unavailable.md`
- 配置参考：`../reference/configuration.md`
- API 参考：`../reference/api-agent-runtime.md`
