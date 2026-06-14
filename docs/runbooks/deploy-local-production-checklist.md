# Runbook: 本地交付检查清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-14
Review Due: 2026-06-28
Scope: operations

发布或交付前必须确认当前 Deep Agents clean core 主线可运行。

## 1. 代码与依赖

- [ ] `backend/requirements.txt` 已安装到 `backend/.venv`。
- [ ] `npm install` 已完成。
- [ ] 未安装 `langgraph-cli[inmem]`。
- [ ] `npm run agent:check` 通过。
- [ ] `langgraph.json` graph id 仍为 `agent`。
- [ ] `FF_V2_EVENT_STREAMING=true` 在 Agent Server 启动脚本中启用。

## 2. 后端验证

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

必须通过。

重点覆盖：

- Deep Agents factory
- run context
- model middleware
- MCP middleware
- HITL policy
- attachment backend
- event streaming

## 3. 前端验证

```powershell
npm test
npm run build
```

`npm run build` 的 Vite chunk-size warning 不是阻断项，除非本次改动显著扩大 bundle。

## 4. Agent Server smoke

```powershell
npm run agent:dev
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```

必须看到：

- event stream ok
- `messages` channel
- `values` channel
- `mcp_snapshot`

## 5. MCP / HITL

- [ ] `/api/mcp/connectors` 可返回 RFEM connector。
- [ ] thread MCP settings 可保存 enabled connector 和 tool names。
- [ ] 下一次 run context 包含 `enabled_mcp_servers` 和 `enabled_tool_groups`。
- [ ] 空 enabled tools 不暴露动态 MCP。
- [ ] high-risk MCP tool 触发 official HITL interrupt。
- [ ] 前端 interrupt/resume 使用官方 `@langchain/react` 行为。

## 6. Attachments

- [ ] 文件可上传到 `/api/threads/{thread_id}/attachments`。
- [ ] submit input 包含 `pending_attachments`。
- [ ] run context 包含 `attachment_refs`。
- [ ] Agent 只能通过 `/attachments/...` 虚拟路径读取附件。
- [ ] `/attachments/...` backend 只读。

## 7. 回滚边界

如果 Deep Agents runtime 出现阻断：

1. 不要恢复旧自研 StateGraph agent loop。
2. 先禁用相关 capability 或 MCP connector。
3. 对 high-risk 工具保持 fail-closed。
4. 回滚依赖时同时验证 `agent:check` 和 Playwright E2E。
