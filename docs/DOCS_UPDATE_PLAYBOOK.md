# 文档更新清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-14
Review Due: 2026-06-28
Scope: cross-cutting

当代码改动影响运行方式、架构边界、API、配置、工具策略、模型策略或用户可见行为时，按本清单更新文档。

## 1. 先确认代码事实

优先读取这些入口：

- `langgraph.json`：Agent Server graph 与 auxiliary FastAPI 挂载。
- `backend/app/agent/graph.py`：Agent Server graph factory。
- `backend/app/agent/deep/__init__.py`：`create_deep_agent` 配置。
- `backend/app/agent/deep/context.py`：run context schema。
- `backend/app/agent/deep/state.py`：Deep Agent state extension。
- `backend/app/agent/deep/subagents.py`：declarative subagents。
- `backend/app/agent/deep/mcp.py`：run-scoped dynamic MCP middleware。
- `backend/app/agent/deep/hitl.py`：high-risk `interrupt_on` policy。
- `backend/app/agent/deep/backends.py`：memory/project/attachments backend。
- `backend/app/agent/tools/registry.py`：runtime tool registry and legacy filtering.
- `backend/app/mcp_runtime/`：connector manifests、profiles、thread settings、discovery。
- `backend/main.py` 与 `backend/app/api/routers/`：auxiliary API。
- `src/features/chat/ChatLayout.tsx`：chat submit、run context、`useStream`。
- `src/features/chat/lib/deepAgentStream.ts`：todos、subagents、MCP snapshot normalization。
- `src/features/admin/` 与 `src/features/connectors/`：本机管理页面。

## 2. 最小更新范围

- 架构或流程变化：更新 `docs/architecture/overview.md` 与相关专题文档。
- Deep Agents graph、subagents、MCP、HITL、memory 变化：更新 `docs/architecture/backend.md` 与 `docs/reference/ai-strategy.md`。
- 前端 stream、run context、panel 或 API client 变化：更新 `docs/architecture/frontend-web.md`。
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
- 当前态文档明确前端使用 `@langchain/react useStream`。
- MCP 说明包含 run context、empty tools fail-closed、subagent allowlist 和 unknown tool rejection。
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
