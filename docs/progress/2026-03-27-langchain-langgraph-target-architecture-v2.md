# 后端目标架构 V2（面向多任务、多MCP、多模型）

## 1. 先说结论

当前后端不应继续围绕单一设计流程做参数微调，而应升级为“运行时可组合平台”：

- Graph 只是编排层，不承载具体软件绑定细节。
- MCP Server 是可插拔工具源，不是写死在节点里的依赖。
- 模型是可路由资源，不是全局单例常量。
- 会话与执行状态由 thread + checkpointer 管理，支持中断、恢复、回放。
- 全链路以 streaming v2 + tracing 为标准输出协议。

该方向符合 LangGraph 官方的 Application structure、Persistence、Streaming、Interrupts、MCP 集成最佳实践。

## 2. 官方能力映射（与本项目直接相关）

### 2.1 应用结构（必须重构）

依据官方 Application structure：应用应由 graphs + config + dependencies + env 构成，而不是把流程写死在节点函数里。

- 参考：
  - https://docs.langchain.com/oss/python/langgraph/application-structure
- 对应落地：
  - 引入图注册配置与运行时配置。
  - 将当前“固定 graph 构建”改为“模板图工厂 + registry”。

### 2.2 Graph API 运行时配置（必须采用）

官方建议通过 context/runtime 传入模型、提示词、策略等运行时参数，避免污染 state。

- 参考：
  - https://docs.langchain.com/oss/python/langgraph/use-graph-api
- 对应落地：
  - 模型切换、MCP 工具白名单、任务模板选择全部放入 runtime context。

### 2.3 MCP 多服务接入（必须采用）

官方 MCP 适配器支持 MultiServerMCPClient、多传输（stdio/http）、状态化 session、interceptor。

- 参考：
  - https://docs.langchain.com/oss/python/langchain/mcp
- 对应落地：
  - RFEM 只是一个 server 名称，不是固定类。
  - 允许新增 SAP2000、ETABS、OpenSees 等 MCP server 而不改主流程。

### 2.4 持久化与可恢复执行（必须采用）

官方要求 checkpointer + thread_id 才能实现 interrupt/resume、time-travel、故障恢复。

- 参考：
  - https://docs.langchain.com/oss/python/langgraph/persistence
  - https://docs.langchain.com/oss/python/langgraph/durable-execution
  - https://docs.langchain.com/oss/python/langgraph/interrupts
- 对应落地：
  - 当前会话级 abort 标记升级为 run/thread 驱动的恢复机制。

### 2.5 流式协议标准化（建议强制）

官方 streaming v2 提供统一 StreamPart 输出，可同时传 updates/messages/tasks/checkpoints/custom。

- 参考：
  - https://docs.langchain.com/oss/python/langgraph/streaming
- 对应落地：
  - WebSocket 改为标准事件协议，前端无需感知具体图内部实现。

### 2.6 可观测性（建议强制）

官方建议启用 LangSmith tracing，并支持 metadata/tags/anonymizer。

- 参考：
  - https://docs.langchain.com/oss/python/langgraph/observability#langsmith-observability
- 对应落地：
  - trace_id、session_id、graph_id、tool_call_id 全链路贯通。

## 3. 为什么你会觉得“换 MCP 就要大改”

根因不是某个参数，而是架构边界错误：

1. 编排层与工具层耦合。
2. MCP 连接策略写在业务节点中。
3. workflow 没有任务模板与插件机制。
4. 模型选择没有 runtime middleware。
5. 输出协议未标准化，chat 层只能写特判。

只要继续在原结构上修补，这些问题会反复出现。

## 4. 目标架构（可扩展平台形态）

## 4.1 分层

1. API 层
- HTTP/WS 只负责输入输出协议、鉴权、会话绑定。
- 不直接调用 RFEM 或 Neo4j。

2. Orchestrator 层
- 根据任务类型选择 graph 模板。
- 组织 runtime context（模型、server 路由、用户策略）。

3. Graph 层
- 多图注册中心：design_graph、qa_graph、review_graph、planner_graph。
- 图只依赖抽象工具接口，不依赖具体 MCP 地址。

4. Tool Gateway 层（核心）
- 统一管理 MCP 工具源、重试、超时、降级、熔断、鉴权头。
- 基于 MultiServerMCPClient + interceptor。

5. Provider 层
- 模型提供方与参数模板（OpenAI/Anthropic/Ollama/本地模型）。
- 动态模型选择 middleware。

6. State & Memory 层
- checkpointer（短期执行状态）
- store（跨线程长期记忆）

7. Observability 层
- stream v2 事件总线
- LangSmith tracing
- 结构化日志与指标

## 4.2 关键设计约束

- 任何新 MCP server 接入，最多新增配置与 tool adapter，不改 graph 主流程。
- 任何模型切换通过 context/middleware 生效，不改节点代码。
- 任何任务新增通过 graph registry + template 完成，不复制 workflow 文件。

## 5. 建议目录重构（增量）

建议新增如下目录，不破坏现有模块：

- backend/app/runtime/
  - config.py
  - context.py
  - model_router.py
  - graph_registry.py
- backend/app/graphs/
  - templates/
    - design_template.py
    - qa_template.py
  - nodes/
    - planner.py
    - checker.py
    - reporter.py
- backend/app/tools/
  - gateway.py
  - mcp_registry.py
  - adapters/
    - rfem_adapter.py
    - neo4j_adapter.py
- backend/app/state/
  - schemas.py
  - checkpointer.py
  - store.py
- backend/app/telemetry/
  - events.py
  - tracing.py

## 6. 与当前代码映射（必须替换的硬耦合点）

1. workflow 固定拓扑
- 现状：[backend/app/engine/workflow.py](backend/app/engine/workflow.py)
- 目标：仅保留兼容入口，真实实现迁移到 graph_registry + template。

2. 节点直接依赖底层服务
- 现状：[backend/app/engine/nodes.py](backend/app/engine/nodes.py)
- 目标：节点通过 Tool Gateway 调用，不直接 import RFEMClient/Neo4j 查询函数。

3. WebSocket 占位与流程耦合
- 现状：[backend/app/api/chat.py](backend/app/api/chat.py)
- 目标：按 stream v2 协议转发 StreamPart，成为通用执行通道。

4. 中断控制过于简单
- 现状：[backend/app/api/websocket.py](backend/app/api/websocket.py)
- 目标：用 thread_id + Command(resume=...) 实现可恢复中断。

5. RFEM 客户端单点绑定
- 现状：[backend/app/mcp/rfem_client.py](backend/app/mcp/rfem_client.py)
- 目标：降级为一个 adapter，而不是平台唯一工具入口。

## 7. 模型切换正确做法（不是 if/else 写死）

采用 LangChain v1 middleware 动态模型选择：

- 根据任务类型、消息复杂度、成本策略选择模型。
- 支持 per-request 覆盖（前端可传 preferred_model）。
- 失败时自动 fallback 到备选模型。

参考：
- https://docs.langchain.com/oss/python/migrate/langchain-v1#model

## 8. MCP 多程序接入正确做法

采用 MultiServerMCPClient + server registry：

- 配置示例：
  - structural_rfem（http）
  - code_kb_neo4j（http 或 stdio）
  - sap2000_bridge（stdio）
- 每个 server 支持独立认证头、超时、重试策略。
- 通过 interceptor 注入 user context、tenant、trace headers。

参考：
- https://docs.langchain.com/oss/python/langchain/mcp

## 9. “实现全部功能”应如何界定

LangChain/LangGraph 功能很多，不建议追求“一次性全量实现”。
建议按能力等级分批完成，避免过度工程化：

L1（平台最小闭环）
- 多图注册
- 多MCP server 路由
- 动态模型切换
- stream v2 统一输出

L2（生产可用）
- checkpointer + thread resume
- 工具重试/超时/降级
- 结构化 tracing + tags/metadata

L3（高级能力）
- 子图编排 + map-reduce/send
- state store 跨线程记忆
- time-travel 回放与状态编辑
- HITL 审批工作流

## 10. 全新实施路线（不是旧方案修补）

### 阶段 A：平台骨架替换（先立边界）

- 建立 runtime + graph_registry + tool_gateway 三大骨架。
- 将 chat 接口改为“图执行网关”。
- 保留旧设计图为 legacy template，确保可回退。

### 阶段 B：功能迁移（逐能力迁移，不逐文件改）

- 把 RFEM、Neo4j 从 nodes 迁到 adapter。
- 把硬编码参数迁到 runtime context + policy。
- 把单一 workflow 迁到模板注册机制。

### 阶段 C：可靠性与可观测

- checkpointer + thread_id + resume。
- stream_mode 多路输出：updates/messages/tasks/checkpoints。
- tracing 接入与脱敏。

### 阶段 D：扩展验证

- 接入第二个结构计算 MCP provider（模拟或真实）。
- 接入第二个模型提供方。
- 验证“新增 provider 不改编排代码”。

## 11. 验收标准（关键）

通过以下场景才算成功：

1. 新增 MCP server 仅改配置与 adapter，不改 graph 主流程。
2. 切换模型仅改 runtime 参数，不改节点代码。
3. 同一会话可中断并恢复，且结果一致。
4. WebSocket 输出为统一事件协议，前端无特判。
5. 任意工具失败时有可预期降级路径。

## 12. 下一步建议（待你批准）

如果你认可此 V2 方向，下一步不直接改业务逻辑，先做“架构地基 PR”：

1. 新建 runtime/graph_registry/tool_gateway 三层骨架。
2. 定义统一执行入口和 stream v2 事件协议。
3. 把现有 design flow 作为 legacy 模板挂入 registry。

完成后再迁移 RFEM/Neo4j 能力，避免再次返工。

---

更新时间：2026-03-27
状态：待审查（V2，全新平台化方案）
