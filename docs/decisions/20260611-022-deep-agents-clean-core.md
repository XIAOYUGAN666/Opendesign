# ADR-022: Deep Agents Clean Core

Owner: OpenDesign Team
Status: Accepted
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: backend/frontend

> 状态更新（2026-06-17）：本 ADR 仍是当前后端 agent runtime 主线。前端聊天 UI 已由 ADR-025 细化为 assistant-ui runtime/primitives；底层仍通过 LangChain `useStream` 消费 LangGraph official stream。

## 背景

OpenDesign 之前在 LangGraph Agent Server 上叠加了自研显式 StateGraph agent loop、ToolNode hooks、todo/task/team/compact/load_skill 工具链和多套运行状态。该路线能快速验证想法，但长期维护成本高：前端状态协议复杂，工具权限边界分散，MCP 动态工具和 high-risk HITL 难以统一证明安全。

项目现在需要回到官方 LangChain / LangGraph / Deep Agents 能力：

- `create_deep_agent`
- Deep Agents event streaming
- `stream.values.todos`
- `stream.subagents`
- LangChain middleware
- `langchain-mcp-adapters`
- official HITL interrupt/resume

## 决策

采用 Deep Agents clean core 作为当前 agent runtime 主线。

后端：

- `backend/app/agent/graph.py:make_graph` 仍是 Agent Server graph factory。
- graph factory 打开 SQLite checkpointer/store，构建 runtime tool registry，然后调用 `build_opendesign_deep_agent(...)`。
- `build_opendesign_deep_agent(...)` 调用 `deepagents.create_deep_agent(...)`。
- Deep Agents backend 使用 `CompositeBackend`：
  - `/memories/` -> user scoped `StoreBackend`
  - `/project/` -> user + project scoped `StoreBackend`
  - `/attachments/` -> read-only attachment backend
- Deep Agents skills 位于 `backend/skills/*/SKILL.md`。

前端：

- 保持 LangChain official stream；当前 UI 由 ADR-025 的 assistant-ui `useStreamRuntime` 包装 `@langchain/react useStream`。
- 读取官方 messages、`values.todos`、subagents。
- 不重建旧自研 streaming 协议。

MCP：

- 通过 `langchain-mcp-adapters` 在 middleware 中动态加载。
- run context 携带 `enabled_mcp_servers` 和 `enabled_tool_groups`。
- 空 server 或空 tool/group 均 fail-closed。
- graph build 后未知动态工具不暴露、不执行。
- subagent 按 allowlist 暴露动态 MCP。

HITL：

- 所有 high-risk static tools 和 dynamic MCP tools 进入 official `interrupt_on`。
- root 和 declarative subagents 都显式配置审批策略。
- 不维护自研 interrupt/resume 协议。

## 取代内容

以下历史决策不再作为当前主线：

- ADR-008 TodoWrite planning tool：由 Deep Agents built-in `todos` 取代。
- ADR-009 subtask delegation：由 Deep Agents declarative subagents 取代。
- ADR-010 skill loading：由 Deep Agents skills 取代。
- ADR-012 context compaction：由 Deep Agents / LangChain runtime 能力和后续专门设计取代。
- ADR-016 persistent task system、ADR-017 background tasks、ADR-018/019 agent teams、ADR-020/021 teammate runner：不再作为当前 chat runtime 主线。

ADR-006 的 Agent Server v2 event streaming 继续有效。

ADR-007 中 tool metadata、RAG 和 risk-governance 思想部分保留，但执行边界从自研 ToolNode hooks 转为 Deep Agents middleware 和 official `interrupt_on`。

## 后果

收益：

- 更接近官方 Deep Agents 能力，减少自研协议面。
- 前端状态模型更简单，直接使用 `todos` 和 `subagents`。
- MCP 动态工具隔离可通过 middleware 和 allowlist 明确证明。
- high-risk tool 审批统一到 official HITL。

代价：

- 历史 task/team/persistent task UI 不再是当前主线。
- 旧 ADR 仍保留为历史记录，但不能当作当前实现说明。
- 后续若要恢复持久任务图或 agent teams，需要在 Deep Agents 架构下重新设计。

## 验证

当前验收命令：

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm test
npm run build
npm run agent:check
```

Agent Server smoke：

```powershell
npm run agent:dev
$env:OPENDESIGN_AGENT_E2E="1"
npx playwright test e2e/chat-runtime-e2e.spec.ts
```

## 回滚

不建议恢复旧自研 StateGraph agent loop。若 Deep Agents runtime 出现阻断，应优先：

1. 禁用相关 connector/capability。
2. 保持 MCP fail-closed 和 high-risk HITL。
3. 回退到上一稳定 Deep Agents commit。
4. 重新跑完整验证。
