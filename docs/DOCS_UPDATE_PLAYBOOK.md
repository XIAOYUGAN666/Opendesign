# 文档更新清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

当代码改动影响运行方式、架构边界、API、配置、工具策略、模型策略或用户可见行为时，按本清单更新文档。

## 1. 先确认代码事实

优先读取这些入口：

- `langgraph.json`：Agent Server graph 与 auxiliary FastAPI 挂载。
- `backend/app/agent/graph.py`：Agent Server graph factory。
- `backend/app/agent/coordinator/`：Deep Agents context、state、subagents、middleware、HITL 和 backends。
- `backend/app/agent/capabilities/`：tool catalog、MCP/web tools 和 risk policy。
- `backend/app/modules/`：附件、知识、连接器、会话及其他产品模块。
- `backend/app/integrations/`：外部 API、SDK 和协议适配。
- `backend/app/platform/`：配置、数据库、存储、安全和可观测性基础设施。
- `backend/main.py` 与 `backend/app/api/`：auxiliary API 外壳。
- `src/features/chat/ChatLayout.tsx`：thread id 持久化和 assistant-ui runtime 挂载。
- `src/features/chat/runtime/`：`useStreamRuntime`、run context helper 和 adapters。
- `src/features/chat/ui/`：assistant-ui Thread、Message、Composer、ThreadSidebar。
- `src/features/chat/assistant-ui/`：markdown、tool fallback、data parts、MCP 配置入口。
- `src/features/chat/features/attachments/`：assistant-ui AttachmentAdapter 与 `/api/attachments` client。
- `src/features/chat/features/mcp/`：assistant-ui MCP connector/storage bridge。
- `src/features/admin/` 与 `src/features/connectors/`：本机管理页面。

## 2. 最小更新范围

- 架构或流程变化：更新 `docs/architecture/overview.md` 与相关专题文档。
- Deep Agents graph、subagents、MCP、HITL、memory 变化：更新 `docs/architecture/backend.md` 与 `docs/reference/ai-strategy.md`。
- 前端 assistant-ui runtime、run context、data parts、composer 或 API client 变化：更新 `docs/architecture/frontend-web.md`。
- 配置变化：更新 `docs/reference/configuration.md` 与本地排障 runbook。
- API 变化：更新 `docs/reference/api-chat-runtime.md`。
- 发布或运维变化：更新 `docs/runbooks/`。
- 架构级取舍变化：新增或更新 `docs/decisions/`。
- 重要变更收口：追加 `docs/CHANGELOG.md` 的 `[未发布]`。

## 3. 自检

提交前至少确认：

- 文档中的路径仍存在。
- 当前态文档不再把旧显式 StateGraph agent loop 描述为主线。
- 当前态文档不再把 `todo_write`、`load_skill`、`compact`、旧 `task`、persistent task system、agent teams 当作当前主线工具。
- 当前态文档不再指导用户通过聊天内 `mcp_connect` 启用 MCP。
- 当前态文档明确前端使用 assistant-ui primitives，并通过 `@assistant-ui/react-langchain useStreamRuntime` 包装 `@langchain/react useStream`。
- MCP 说明包含 run context、empty tools fail-closed、subagent allowlist 和 unknown tool rejection。
- 附件说明包含 assistant-ui `AttachmentAdapter`、`/api/attachments` 和 `/attachments/...` 虚拟路径。
- 当前态文档不再引用旧右侧 Agent State panels、`McpThreadDialog`、`AttachmentStrip` 或 `src/features/chat/lib/deepAgentStream.ts` 作为当前主线。
- HITL 说明包含 official `interrupt_on` / interrupt-resume。
- Memory 说明包含 `/memories/`、`/project/`、`/attachments/` route。
- 历史 ADR 不改写正文；通过 status、索引或新 ADR 说明 superseded 关系。

## 4. 推荐验证命令

文档变更不一定需要跑完整测试，但若文档声称某命令可用，应尽量验证：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```

如果只改文档，至少执行一次路径/术语搜索，确认没有明显过期入口残留。
