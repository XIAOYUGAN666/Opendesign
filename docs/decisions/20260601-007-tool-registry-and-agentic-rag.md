# ADR-007: Tool Registry、Dlubal Agentic RAG 与 RFEM HITL 工具治理

Owner: OpenDesign Team
Status: Partially Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: RAG and risk-governance principles remain useful, but the current execution boundary is Deep Agents middleware and official interrupt_on per ADR-022.

## 背景

项目已经从自定义 Chat Runtime 迁移到 LangGraph Agent Server，并使用显式 `StateGraph` 管理 agent/tool loop。随着 Web search、Dlubal 知识库和 RFEM MCP 工具同时存在，单纯把所有 tools 传给模型会带来误调用、权限不清晰、审计困难和后续 hooks 难以接入的问题。

## 决策

采用 Tool Registry 作为工具治理基础设施：

- 用 `ToolDescriptor` 描述工具来源、分组、风险、开关、审批要求。
- 运行时统一装配 MCP、Web search、Dlubal knowledge tools。
- 模型节点每次调用前根据 state flags 与本轮 intent 选择工具。
- Web search 必须同时满足 `web_search_enabled` 和 web/search/latest/source intent。
- Dlubal knowledge tool 从普通 agent/tool loop 中分离，进入专用 RAG graph 分支。
- RFEM 高风险工具由 Tool Registry metadata 驱动 `ToolHookRegistry` 的 pre-tool hook，通过 LangGraph `interrupt()` 做 human-in-the-loop approval。
- `approve`、`reject`、`edit` 审批决策写入 `tool_audit_logs`，审计记录包含 `thread_id` / `run_id`，前端 RFEM interrupt card 支持编辑 JSON 参数后继续执行。

## 现状实现

- Tool Registry：[backend/app/agent/tools/registry.py](../../backend/app/agent/tools/registry.py)
- Tool Hooks：[backend/app/agent/tools/hooks.py](../../backend/app/agent/tools/hooks.py)
- Selector 入口：[backend/app/agent/tools/capabilities.py](../../backend/app/agent/tools/capabilities.py)
- Graph 接入：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- Dlubal RAG：`backend/app/agent/rag/dlubal.py`
- Permission / RFEM policy：[backend/app/agent/tools/policy.py](../../backend/app/agent/tools/policy.py)
- Auxiliary API：[backend/main.py](../../backend/main.py) + [backend/app/api/routers](../../backend/app/api/routers)
- 前端审批与能力开关：[src/components/ChatLayout.tsx](../../src/components/ChatLayout.tsx)

## 取舍

优点：

- 新增工具不需要改主 graph loop。
- 工具来源、风险和开关策略更可测试。
- s04 hooks 已落在 `ToolNode.awrap_tool_call` 边界，当前 s03 permission 管线作为 `PermissionPolicy.pre_tool_use` 接入，不再通过替换工具对象实现。
- Dlubal RAG 可以独立控制检索、打分、重写和证据约束。

代价：

- 工具相关逻辑分成 registry、selector、policy、graph 分支多个层次。
- Dlubal 不是普通工具自选路径，需要维护一条专用 graph branch。
- RFEM 参数编辑通过 JSON 文本框完成，复杂 schema 级表单可作为后续增强。

## 后果

- 文档中不得再把 s02 工具层描述为简单 MCP 加载或固定 `web_research` 工具。
- 权限与审计已挂在 Tool Registry / Tool Hooks / Tool Policy 上，后续新增工具应优先补充 descriptor metadata 与 hook 策略，而不是在节点代码里单独分支或包装工具对象。
- `tool_audit_logs` 当前记录 approval 决策、最终执行参数、thread 维度与 run 维度；如后续需要用户/租户维度，可扩展写入上下文。

## 回滚

如需回滚 Tool Registry：

1. 保留 `ToolNode` 普通执行路径。
2. 将 `graph.make_graph()` 退回显式拼接 MCP/Web/Dlubal tools。
3. 恢复 `capabilities.py` 的直接工具过滤逻辑。
4. 保持 RFEM 高风险工具默认不直接暴露，避免绕过审批。
