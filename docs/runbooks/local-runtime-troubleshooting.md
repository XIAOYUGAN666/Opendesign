# Runbook: 本地运行链路排障

Owner: OpenDesign Team
Last Updated: 2026-03-29
Applies To: cross-cutting

## 1. 触发条件

本地开发中出现启动失败、鉴权错误、模型超时或端口冲突。

## 2. 影响范围

- 前后端无法连通
- Agent 任务无法正常完成

## 3. 快速诊断

1. 后端健康检查：`http://127.0.0.1:8000/health`
2. 前端访问：`http://localhost:1420`
3. 检查配置项与请求头是否一致

## 4. 常见问题与处理

### 4.1 `--env-file .env` 报找不到文件

原因：未在 `backend` 目录执行启动命令。

处理：

```powershell
Set-Location backend
.\.venv\Scripts\python -m uvicorn main:app --env-file .env --host 127.0.0.1 --port 8000
```

### 4.2 Agent 接口返回 401/403

原因：请求头与 `.env` 中允许值不一致。

处理：对齐以下三项。

- `Authorization` -> `AGENT_API_KEY`
- `X-Tenant-Id` -> `AGENT_ALLOWED_TENANT`
- `X-Client-Id` -> `AGENT_ALLOWED_CLIENT`

若访问 `/api/agent/config/*` 返回 403，额外检查：

- `AGENT_API_SCOPES` 是否包含 `agent:admin`
- 请求头是否包含 `X-User-Id`

### 4.3 `gpt-5-nano` 偶发超时或 `PROVIDER_UNAVAILABLE`

原因：超时阈值过低或上游可用性波动。

处理：确认 `.env` 至少包含。

```env
OPENAI_TIMEOUT_SECONDS=60
OPENAI_COMPLEX_TIMEOUT_SECONDS=90
OPENAI_GPT5_MIN_TIMEOUT_SECONDS=60
```

### 4.4 端口冲突

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
Get-NetTCPConnection -LocalPort 1420 -State Listen
```

### 4.5 断线后无法恢复订阅

原因：前端未携带或后端未识别 `last_event_seq`。

处理：

1. 在浏览器网络面板确认 WS URL 含 `last_event_seq`。
2. 检查事件流是否收到 `resume_ack`。
3. 若恢复失败，使用“恢复订阅”按钮并刷新任务状态。

### 4.6 取消任务无响应

处理：

1. 调用 `POST /api/agent/{task_id}/cancel` 检查返回码。
2. 验证任务状态是否进入 `cancelled` 或终态。
3. 检查限流与并发冲突，必要时更换 `X-Client-Id` 复测。

## 5. 验证恢复

- 后端健康检查正常
- 前端可提交任务并收到事件流
- 一次 execute/status/retry 最小闭环通过

## 6. 回滚步骤

1. 回滚最近配置变更。
2. 重启前后端并重新验证。
3. 若仍失败，执行 Provider 故障 runbook。

## 7. 关联文档

- 快速上手：`../tutorials/local-web-agent-quickstart.md`
- Provider 故障：`incident-provider-unavailable.md`
- 发布检查：`deploy-local-production-checklist.md`
