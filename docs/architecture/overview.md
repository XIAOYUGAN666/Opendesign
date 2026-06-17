# 架构总览

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: cross-cutting

OpenDesign 是本地优先的工程设计 Agent 工作台。当前架构围绕 LangGraph Agent Server 和 Deep Agents 构建，前端只消费官方 event stream，不维护旧的自研 agent streaming 协议。

## 当前主线

```mermaid
flowchart TD
  UI["React/Vite assistant-ui Chat UI"]
  RUNTIME["useStreamRuntime (@assistant-ui/react-langchain)"]
  USE["useStream (@langchain/react)"]
  AS["LangGraph Agent Server"]
  GRAPH["backend/app/agent/graph.py:make_graph"]
  DEEP["create_deep_agent"]
  AUX["FastAPI auxiliary app"]
  MCP["MCP Runtime Service"]
  STORE["SQLite checkpointer/store"]
  ATT["Attachment store/blob backend"]
  RAG["Dlubal knowledge / Chroma"]

  UI --> RUNTIME
  RUNTIME --> USE
  USE --> AS
  AS --> GRAPH
  GRAPH --> DEEP
  AS --> AUX
  DEEP --> STORE
  DEEP --> MCP
  DEEP --> ATT
  DEEP --> RAG
```

## 运行边界

- `langgraph.json` 注册 graph id `agent`，入口是 `backend/app/agent/graph.py:make_graph`。
- `make_graph` 打开 SQLite checkpointer/store，构建 runtime tool registry，并调用 `build_opendesign_deep_agent(...)`。
- `build_opendesign_deep_agent(...)` 调用 `deepagents.create_deep_agent(...)`，配置 coordinator、subagents、skills、memory、backend、middleware 和 `interrupt_on`。
- `backend/main.py:app` 作为 Agent Server 的 `http.app` 挂载，提供 health、thread capabilities、MCP settings/storage、attachments 和 admin knowledge API。

## Agent 角色

- `opendesign-coordinator`：主协调器，保留少量安全通用工具和状态查询工具，默认不直接暴露动态 MCP 工具。
- `knowledge-researcher`：项目知识、历史决策、附件索引和通用文档检索。
- `rfem-docs-researcher`：RFEM/Dlubal 文档和 API 资料，只允许 read-only MCP 工具。
- `rfem-engineer`：RFEM 模型读取、分析和必要写操作，允许已知 RFEM MCP 工具，高风险工具必须经过官方 HITL。
- `attachment-analyst`：通过 `/attachments/...` 虚拟路径读取附件并摘要、提取结构化信息。

## Stream 状态

前端通过 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 接入 LangChain `useStream`，再用 assistant-ui primitives 渲染：

- `ThreadPrimitive` / `MessagePrimitive`：官方消息流。
- `ComposerPrimitive`：发送、取消、附件选择和 MCP 配置入口。
- assistant-ui data parts：`todos`、`subagents`、`mcp_snapshot`。
- assistant-ui tool fallback：后端 tool call 的通用渲染。

## MCP 策略

MCP 工具按 assistant-ui MCP storage 与 run context 动态加载，并按 subagent allowlist fail-closed：

- 没有启用 server：不暴露工具。
- assistant-ui storage 中 server 未 connected：不暴露工具。
- run context 未提供 tool/group allowlist 时，只受 server 与 graph-build policy 约束；提供 allowlist 时按 canonical tool name/group 继续过滤。
- 工具不在 graph build 时的 known policy：不暴露，也不能通过直接 tool call 执行。
- root、knowledge、attachment subagents 不暴露动态 MCP。
- `rfem-docs-researcher` 只暴露 read-only known tools。
- `rfem-engineer` 暴露 known tools，所有 high-risk tools 合并进 `interrupt_on`。

## Memory 与附件

Deep Agents backend 使用 `CompositeBackend`：

- `/memories/` 写入 trusted user scoped `StoreBackend`。
- `/project/` 写入 trusted user + project scoped `StoreBackend`。
- `/attachments/` 是只读附件 blob backend，隐藏真实文件路径。

## 已移除的旧主线

以下不再作为当前运行主线：

- 自研显式 StateGraph agent loop、手写 model/tool 节点和旧 tool hook 主链路。
- `todo_write`、`load_skill`、`compact`、旧 `task` 子任务工具作为 OpenDesign 自研内置工具。
- persistent task system、agent teams、teammate runner 作为当前 chat runtime 主线。
- 前端自研 streaming 协议或旧 `/stream` 状态解析。
- 前端旧右侧 Agent State panels、`McpThreadDialog`、`AttachmentStrip` 和 `deepAgentStream` normalization 层。
