# Tutorial: 本地 Chat Runtime 快速上手

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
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
3. Chat Runtime v1 可完成一次会话创建 + 多轮运行查询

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
MODEL_POLICY_JSON={}
CHAT_API_KEY=dev-local-key
CHAT_ALLOWED_TENANT=opendesign-prod
CHAT_ALLOWED_CLIENT=web-console
OPENAI_TIMEOUT_SECONDS=60
OPENAI_COMPLEX_TIMEOUT_SECONDS=90
OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60
CHAT_RUN_INLINE=1
```

## 5. 启动后端

```powershell
Set-Location backend
.\.venv\Scripts\python -m uvicorn main:app --env-file .env --host 127.0.0.1 --port 8000
```

后端启动位置只用于 API 和健康检查，不是前端应用入口。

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

这是本地应用启动入口。前端会通过 Vite 代理访问后端：

- HTTP API：`/api/v1/chat/*` -> `http://127.0.0.1:8000/api/v1/chat/*`
- 事件流：`/ws/v1/chat/*` -> `ws://127.0.0.1:8000/ws/v1/chat/*`

当前项目不提供 `/sse` 接口；如果后端日志出现 `GET /sse 404 Not Found`，说明有旧页面、浏览器插件或其他客户端请求了旧 SSE 地址，不影响后端启动。

前端默认使用本地开发凭据：`dev-local-key`、`opendesign-prod`、`web-console`、`dev-user`。
如需覆盖，设置 `VITE_CHAT_API_KEY`、`VITE_CHAT_TENANT_ID`、`VITE_CHAT_CLIENT_ID`、`VITE_CHAT_USER_ID`。

## 7. 验证 chat v1（US1/US2）

```powershell
$headers = @{
    Authorization = 'Bearer dev-local-key'
    'X-Tenant-Id' = 'opendesign-prod'
    'X-Client-Id' = 'web-console'
    'X-User-Id' = 'demo-user'
    'X-Role' = 'user'
}

$session = Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/chat/sessions' -Headers $headers -ContentType 'application/json' -Body (@{ title = 'quickstart' } | ConvertTo-Json)

$run1 = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/chat/sessions/$($session.thread_id)/runs" -Headers $headers -ContentType 'application/json' -Body (@{ message = '第一轮：给出结构设计建议'; idempotency_key = 'idem-quickstart-1' } | ConvertTo-Json)

$run2 = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/chat/sessions/$($session.thread_id)/runs" -Headers $headers -ContentType 'application/json' -Body (@{ message = '第二轮：结合上一轮补充荷载校核'; idempotency_key = 'idem-quickstart-2' } | ConvertTo-Json)

Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/api/v1/chat/sessions/$($session.thread_id)/runs/$($run2.run_id)" -Headers $headers
```

验证点：

- 返回 `status=completed`
- `final_answer` 存在
- `citations` 非空
- 第二轮回答应体现第一轮上下文痕迹

## 8. 前端验证

1. 保持前后端都在运行。
2. 打开 `http://localhost:1420`。
3. 输入提示词：`请简要列出钢梁校核步骤`。
4. 确认页面可提交、收到回答，并且浏览器网络面板只出现 `/api/v1/chat/*` 与 `/ws/v1/chat/*` 运行时请求。

## 9. 相关文档

- 故障排查：`../runbooks/local-runtime-troubleshooting.md`
- Provider 故障：`../runbooks/incident-provider-unavailable.md`
- 配置参考：`../reference/configuration.md`
- API 参考：`../reference/api-chat-runtime.md`
