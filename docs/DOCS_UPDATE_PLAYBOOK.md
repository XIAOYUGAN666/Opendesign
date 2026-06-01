# 文档更新清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-01
Review Due: 2026-06-15
Scope: cross-cutting

当代码改动影响运行方式、架构边界、API、配置、工具策略、模型策略或用户可见行为时，按本清单更新文档。

## 1. 先确认代码事实

优先读取这些入口：

- `langgraph.json`：Agent Server graph 与 auxiliary FastAPI 挂载。
- `backend/app/agent/graph.py`：LangGraph `StateGraph` 主流程。
- `backend/app/agent/tools/registry.py`：工具注册、metadata、动态选择基础设施。
- `backend/app/agent/tools/policy.py`：RFEM 工具风险分类与 HITL interrupt。
- `backend/app/agent/rag/dlubal.py`：Dlubal 专用 RAG 分支。
- `backend/main.py` 与 `backend/app/api/routers/`：管理端、知识库、MCP、thread capabilities 辅助 API。
- `src/components/ChatLayout.tsx`：聊天 UI、能力开关、interrupt 响应、thread 历史。
- `src/features/admin/`：本地管理页面。

## 2. 最小更新范围

- 架构或流程变化：更新 `docs/architecture/overview.md` 与相关专题文档。
- 后端 graph、工具、RAG、MCP 变化：更新 `docs/architecture/backend.md` 与 `docs/reference/ai-strategy.md`。
- 前端交互、页面或 API client 变化：更新 `docs/architecture/frontend-web.md` 与 feature README。
- 配置变化：更新 `docs/reference/configuration.md` 与本地排障 runbook。
- API 变化：更新 `docs/reference/api-chat-runtime.md`。
- 发布或运维变化：更新 `docs/runbooks/`。
- 架构级取舍变化：新增或更新 `docs/decisions/`。
- 重要变更收口：追加 `docs/CHANGELOG.md` 的 `[未发布]`。

## 3. 自检

提交前至少确认：

- 文档中的路径仍存在。
- 不把历史 ADR 改写成当前态说明。
- 不再把已删除的 `/api/v1/chat/*`、`/ws/v1/chat/*` 或 `/api/agent/*` 作为主链路。
- 不再把 `src/features/admin` 描述为“空壳”；当前已有知识库和 MCP 管理页。
- 工具相关说明包含 Tool Registry、thread capability flags、web intent selection、RFEM HITL。
- Dlubal 说明包含知识来源、Chroma 索引、`search_dlubal_knowledge` 和 graph 专用 RAG 分支。

## 4. 推荐验证命令

文档变更不一定需要跑完整测试，但若文档声称某命令可用，应尽量验证：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend -q
npm run test
npm run build
```

如果只改文档，至少执行一次路径/术语搜索，确认没有明显过期入口残留。
