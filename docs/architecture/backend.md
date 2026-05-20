# 后端架构（LangGraph Agent Server）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-20
Review Due: 2026-06-15
Scope: backend

当前后端运行主线是 LangGraph Agent Server。项目不再维护自定义 Chat Runtime HTTP/WS 服务作为前端主链路，前端直接通过 LangChain 官方 `useStream` 协议连接 Agent Server。

## 1. 目标与范围

1. 运行入口

- 本地 Agent Server：`http://127.0.0.1:2024`
- API 文档：`http://127.0.0.1:2024/docs`
- Graph ID：`agent`
- Graph 配置：[langgraph.json](../../langgraph.json)
- Graph 工厂：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)

2. 当前协议

- v2 命令：`POST /threads/{thread_id}/commands`
- v2 事件流：`POST /threads/{thread_id}/stream/events`
- OpenAPI 不描述 WebSocket，但 Agent Server v2 也支持 `WS /threads/{thread_id}/stream/events`；当前前端显式使用 SSE。

3. 已删除/不再作为主线

- `/api/v1/chat/*`
- `/ws/v1/chat/*`
- `/api/agent/*`
- `/ws/agent/*`
- 自定义 run state store、event stream、retry/cancel HTTP contract

## 2. 主链路时序

```mermaid
sequenceDiagram
    participant FE as React useStream
    participant AS as LangGraph Agent Server
    participant GRAPH as make_graph(agent)
    participant GRAPH_IMPL as StateGraph agent/tool loop
    participant MCP as MultiServerMCPClient
    participant LLM as Chat Model

    FE->>AS: POST /threads/{thread_id}/stream/events
    FE->>AS: POST /threads/{thread_id}/commands run.start
    AS->>GRAPH: load graph agent
    GRAPH->>MCP: load enabled backend/mcp.json tools
    MCP-->>GRAPH: LangChain tools
    GRAPH->>GRAPH_IMPL: compile StateGraph(checkpointer=SQLite)
    GRAPH_IMPL->>LLM: streamed model call
    GRAPH_IMPL-->>AS: messages / tools / values events
    AS-->>FE: ProtocolEvent stream
```

## 3. 关键模块

1. Agent graph

- [backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- 使用显式 `StateGraph` 定义 agent/tool 循环，并通过 `ToolNode` 执行工具调用。
- [backend/app/agent/nodes.py](../../backend/app/agent/nodes.py) 承载模型节点，后续复杂流程节点继续在 `agent/` 下扩展。
- [backend/app/agent/state.py](../../backend/app/agent/state.py) 定义 graph state。
- [backend/app/agent/prompts.py](../../backend/app/agent/prompts.py) 管理系统提示词。
- [backend/app/agent/persistence.py](../../backend/app/agent/persistence.py) 使用 `AsyncSqliteSaver` 编译 checkpoint，默认写入 `.langgraph_api/opendesign-checkpoints.sqlite`。
- [backend/app/agent/memory.py](../../backend/app/agent/memory.py) 使用 `AsyncSqliteStore` 保存用户维度长期记忆，默认写入 `.langgraph_api/opendesign-memory.sqlite`。
- 在 Agent Server execution runtime 下加载 MCP 工具；在 schema/import 场景下不加载远程工具，避免启动期副作用。

2. 配置

- [backend/app/runtime/config.py](../../backend/app/runtime/config.py)
- 负责读取 `DEFAULT_MODEL`、`LANGGRAPH_CHECKPOINT_DB`、`LANGGRAPH_MEMORY_STORE_DB`、`MODEL_POLICY_JSON`、`MODEL_AUTO_FALLBACK`、`MODEL_RETRY_*` 和 `backend/mcp.json`。

3. 模型与工具策略

- [backend/app/runtime/model_factory.py](../../backend/app/runtime/model_factory.py)
- 模型标识使用 `provider:model`，当前支持 `openai` 与 `deepseek`。
- 图节点只在用户请求联网、最新信息、搜索、来源或引用时向模型绑定 web search 类工具。
- 图节点根据 `MODEL_POLICY_JSON` 在默认模型与复杂模型之间选择。
- 图节点按 `MODEL_RETRY_*` 执行模型调用重试；自动 fallback 默认关闭。

4. MCP

- [backend/app/agent/mcp.py](../../backend/app/agent/mcp.py)
- MCP 配置唯一来源为 `backend/mcp.json`；该文件不提交，模板为 [backend/mcp.example.json](../../backend/mcp.example.json)。
- Agent 只接收启用的 MCP server 生成的 LangChain tools。

## 4. 运行约束

1. 启动脚本必须带 v2 flag

```powershell
npm run agent:dev
```

该脚本当前会设置：

- `FF_V2_EVENT_STREAMING=true`
- `PYTHONUTF8=1`
- `PYTHONIOENCODING=utf-8`

2. 依赖版本约束

- `@langchain/react==1.0.4`
- `langgraph-api==0.9.0rc1`
- `langgraph>=1.2.0`
- `langchain-core>=1.4.0`
- `langgraph-checkpoint-sqlite>=3.0.0`
- `langgraph-cli==0.4.26`
- `langgraph-runtime-inmem==0.29.0.dev3`

不要把 `langgraph-cli` 改回 `langgraph-cli[inmem]`，否则 pip 会要求 `langgraph-api<0.9.0`，前端 v2 client 会再次请求后端不存在的 v2 endpoints。

3. Windows UTF-8 约束

在 Windows 上直接运行 `langgraph dev` 时也要设置：

```powershell
$env:FF_V2_EVENT_STREAMING = "true"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
```

缺少 `PYTHONUTF8=1` 时，RC 版本可能在读取 OpenAPI 资源时抛出 `UnicodeDecodeError: 'gbk' codec can't decode byte ...`。

## 5. 启动与验证

实际启动与验收流程请参考：

- [docs/tutorials/local-web-agent-quickstart.md](../tutorials/local-web-agent-quickstart.md)
- [docs/runbooks/local-runtime-troubleshooting.md](../runbooks/local-runtime-troubleshooting.md)

