# 后端架构设计 V2（全新单轨）

## 1. 设计目标

本架构用于替代旧的单任务硬编码流程，目标是建立可扩展的 LangChain + LangGraph 执行平台：

- 不保留旧流程兼容层，避免双轨混淆。
- 支持多 MCP Server 接入，不再与 RFEM 单点绑定。
- 支持运行时模型切换，不在节点中写死模型。
- 统一通过图编排执行，WebSocket 输出标准化事件流。
- 支持中断控制、可追踪执行、后续可平滑扩展持久化恢复。

## 2. 架构原则

1. 单一执行入口
- 所有请求统一进入 Orchestrator。
- API 层不直接依赖具体工具实现。

2. 编排与工具解耦
- Graph 节点只描述意图和流程。
- 工具调用统一通过 Tool Gateway。

3. 配置驱动
- 图模板、模型、工具调用配置由运行时参数控制。
- 避免把业务策略硬编码在节点函数中。

4. 可观测优先
- 所有运行过程输出统一事件结构。
- 事件流可直接映射到前端 Step/日志面板。

## 3. 分层设计

### 3.1 API 层

职责：
- 处理 HTTP/WS 协议与会话生命周期。
- 接收用户请求并映射为执行请求对象。
- 透传执行事件到前端。

关键文件：
- [backend/app/api/chat.py](backend/app/api/chat.py)
- [backend/app/api/websocket.py](backend/app/api/websocket.py)
- [backend/app/api/connection_manager.py](backend/app/api/connection_manager.py)

### 3.2 Runtime 层

职责：
- 管理运行时上下文（session/thread/graph/model/trace）。
- 提供图注册中心和执行编排器。
- 提供模型路由能力。

关键文件：
- [backend/app/runtime/context.py](backend/app/runtime/context.py)
- [backend/app/runtime/config.py](backend/app/runtime/config.py)
- [backend/app/runtime/graph_registry.py](backend/app/runtime/graph_registry.py)
- [backend/app/runtime/orchestrator.py](backend/app/runtime/orchestrator.py)
- [backend/app/runtime/model_router.py](backend/app/runtime/model_router.py)

### 3.3 Graph 层

职责：
- 定义状态结构、节点逻辑与模板图。
- 只依赖抽象工具调用接口，不直接依赖具体 MCP 客户端。

关键文件：
- [backend/app/graphs/state.py](backend/app/graphs/state.py)
- [backend/app/graphs/nodes.py](backend/app/graphs/nodes.py)
- [backend/app/graphs/templates/design_template.py](backend/app/graphs/templates/design_template.py)
- [backend/app/graphs/templates/qa_template.py](backend/app/graphs/templates/qa_template.py)

### 3.4 Tool 层

职责：
- 统一执行本地适配器与远程 MCP 工具。
- 统一重试、超时、错误包装策略。

关键文件：
- [backend/app/tools/gateway.py](backend/app/tools/gateway.py)
- [backend/app/tools/mcp_registry.py](backend/app/tools/mcp_registry.py)
- [backend/app/tools/adapters/rfem_adapter.py](backend/app/tools/adapters/rfem_adapter.py)
- [backend/app/tools/adapters/neo4j_adapter.py](backend/app/tools/adapters/neo4j_adapter.py)

### 3.5 State 与 Telemetry 层

职责：
- 提供图级 checkpointer 与长期 store 的挂载点。
- 提供 trace_id/run_id 和标准事件结构。

关键文件：
- [backend/app/state/checkpointer.py](backend/app/state/checkpointer.py)
- [backend/app/state/store.py](backend/app/state/store.py)
- [backend/app/telemetry/events.py](backend/app/telemetry/events.py)
- [backend/app/telemetry/tracing.py](backend/app/telemetry/tracing.py)

## 4. 执行流程

1. 前端发送 WS 请求到 chat 路由。
2. API 组装 ExecutionRequest（graph_id/model/tool_calls/trace_id/run_id）。
3. Orchestrator 根据 graph_id 从 Registry 取编译后的图。
4. 图节点按顺序运行：意图分类 -> 工具规划 -> 工具执行 -> 结果生成。
5. Tool Gateway 调本地 adapter 或远程 MCP。
6. Orchestrator 持续输出 updates/final/aborted 事件。
7. API 将事件原样转发给前端并落库消息。

## 5. 运行时扩展点

1. 新增图模板
- 在 templates 下新增图构建函数。
- 在 graph_registry 注册 graph_id。

2. 新增 MCP Server
- 在运行时配置增加 server 连接定义。
- 若为本地仿真工具，可在 mcp_registry 注册本地 adapter。

3. 新增模型策略
- 在 model_router 增加路由规则（按任务复杂度、租户策略、成本策略）。

4. 新增事件维度
- 在 telemetry/events 扩展 payload 字段。
- 前端按 type 与 payload 渲染不同面板。

## 6. 开发约束（必须遵守）

1. 禁止回引旧目录
- 不得重新引入 engine、mcp、services 下旧逻辑。
- 不得新增 legacy/compat 兼容分支。

2. 禁止节点内直连第三方
- 节点函数不直接连接数据库或外部服务。
- 必须通过 Tool Gateway 或 Runtime 注入。

3. 禁止静态写死任务流程
- 新任务必须以模板图注册方式接入。
- 禁止在 chat 路由中写任务 if/else 特判链。

4. 测试先行
- 新增功能必须补充测试：registry/gateway/orchestrator 至少覆盖其一。

## 7. 后续里程碑建议

### M1（当前已落地）
- 单轨新架构上线。
- 旧逻辑删除完成。

### M2
- 接入真实 MultiServerMCPClient 生产配置。
- 增加远程 MCP 工具调用与认证头注入。

### M3
- 增加持久化 checkpointer（sqlite/postgres）。
- 补全中断后恢复（thread_id + resume）。

### M4
- 接入 LangSmith tracing 与 tags/metadata。
- 增加任务级性能指标与失败重放流程。

## 8. 参考（官方 Docs by LangChain）

- Application structure: https://docs.langchain.com/oss/python/langgraph/application-structure
- Graph API: https://docs.langchain.com/oss/python/langgraph/use-graph-api
- MCP: https://docs.langchain.com/oss/python/langchain/mcp
- Persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- Streaming: https://docs.langchain.com/oss/python/langgraph/streaming
- Interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
- Observability: https://docs.langchain.com/oss/python/langgraph/observability
