# Runbook: 本地运行链路排障

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
Review Due: 2026-04-15
Scope: cross-cutting

## 1. 触发条件

本地开发中出现启动失败、鉴权错误、模型超时或端口冲突。

## 2. 影响范围

- 前后端无法连通
- Chat Runtime v1 会话/运行无法完成或上下文不连续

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

### 4.2 Chat 接口返回 401/403

原因：请求头与 `.env` 中允许值不一致。

处理：对齐以下三项。

- `Authorization` -> `CHAT_API_KEY`
- `X-Tenant-Id` -> `CHAT_ALLOWED_TENANT`
- `X-Client-Id` -> `CHAT_ALLOWED_CLIENT`

### 4.2.1 chat v1 返回 403（仅 user 可访问）

原因：`/api/v1/chat/*` 需要 `X-Role: user`。

处理：

1. 请求头增加 `X-Role: user`。
2. 确认 `X-User-Id` 与会话 owner 一致。

### 4.2.2 chat v1 返回 THREAD_NOT_FOUND / RUN_NOT_FOUND

原因：会话或运行标识不存在，或跨用户访问。

处理：

1. 先调用 `POST /api/v1/chat/sessions` 创建会话。
2. 使用同一 `thread_id` 创建 run 并查询状态。
3. 检查是否使用了不同 `X-User-Id` 查询同一 thread。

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

### 4.7 多轮上下文不连续（US2）

原因：thread 历史消息未正确拼装，或调用了错误 thread。

处理：

1. 确认多轮请求使用同一个 `thread_id`。
2. 先执行第一轮，再执行第二轮，不要混用不同会话。
3. 用 `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}` 检查 `final_answer` 是否含历史上下文痕迹。
4. 若本地测试失败，优先运行 `backend/tests/integration/test_us2_multi_turn_context_mock.py`。

### 4.6 取消任务无响应

处理：

1. 调用 `POST /api/v1/chat/sessions/{thread_id}/runs/{run_id}/cancel` 检查返回码。
2. 验证任务状态是否进入 `cancelled` 或终态。
3. 检查限流与并发冲突，必要时更换 `X-Client-Id` 复测。

### 4.8 chat run 重试返回 RETRY_IN_PROGRESS

原因：同一 run 已存在进行中的重试锁。

处理：

1. 等待当前重试完成后再重试。
2. 调用 `GET /api/v1/chat/sessions/{thread_id}/runs/{run_id}` 确认 run 是否进入终态。
3. 若终态后仍冲突，检查是否存在未释放锁并重启后端复测。

### 4.9 chat 断线恢复后事件不连续或重复终态

原因：`last_event_seq` 上报错误，或客户端未处理 `resume_ack`。

处理：

1. 确认 WS 连接参数包含正确的 `last_event_seq`。
2. 确认客户端先处理 `resume_ack` 再处理 replay 事件。
3. 若出现重复终态，检查前端是否按 run_id 做终态去重。

### 4.10 工具降级/外部依赖波动导致频繁失败

原因：远程工具临时不可用或超时阈值不足。

处理：

1. 检查 `tool_call.failed` 事件中的 error_code。
2. 对 `RETRYABLE_TIMEOUT` 或依赖波动错误执行单次重试。
3. 多次失败后转人工排障，并保留 trace_id/run_id/thread_id 供审计检索。

### 4.11 Tavily 远程 MCP 未生效

原因：未配置本地 `mcp.json`，或 `MCP_SERVERS_JSON` 覆盖了文件配置，或 `TAVILY_API_KEY` 缺失。

处理：

1. 推荐复制 `mcp.example.json` 为本地 `mcp.json`，并在 `.env` 中配置 `TAVILY_API_KEY`。
2. 确认 `MCP_SERVERS_JSON={}`，否则环境变量 JSON 会优先覆盖 `mcp.json`。
3. 如需显式配置，确保 `web_research` server 的 `transport` 为 `http`，`url` 指向 `https://mcp.tavily.com/mcp/`，`tool` 为 `tavily_search`。
4. 若出现 `未找到 tool`，检查 Tavily MCP 可用工具列表，并调整 `mcp.json` 中的 `tool`。

## 5. 验证恢复

- 后端健康检查正常
- 前端可提交 chat run 并收到事件流
- 一次 create session/create run/status/retry 最小闭环通过

## 6. 回滚步骤

1. 回滚最近配置变更。
2. 重启前后端并重新验证。
3. 若仍失败，执行 Provider 故障 runbook。

## 7. 关联文档

- 快速上手：`../tutorials/local-web-agent-quickstart.md`
- Provider 故障：`incident-provider-unavailable.md`
- 发布检查：`deploy-local-production-checklist.md`
