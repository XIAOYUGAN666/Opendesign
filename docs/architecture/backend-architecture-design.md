# 后端架构设计（单轨版）

## 1. 设计目标

本设计用于指导后续后端开发，确保系统持续遵循平台化、可扩展、可观测原则。

核心目标：

1. 支持多任务模板（不是单一硬编码流程）。
2. 支持多 MCP 服务接入与替换。
3. 支持运行时模型切换。
4. 支持可恢复执行与中断控制。
5. 支持统一事件输出与追踪。

## 2. 模块边界

## 2.1 API 层（app/api）

职责：
- 对外暴露 REST 与 WebSocket。
- 管理会话连接与请求校验。
- 将请求交给 Orchestrator，不承载业务编排。

约束：
- 不直接调用工具实现。
- 不直接拼装图节点执行逻辑。

## 2.2 Runtime 层（app/runtime）

职责：
- 读取运行时配置（图 ID、模型、MCP 服务配置、工具调用计划）。
- 选择图模板并发起执行。
- 统一管理 run_id 与 trace_id。

关键组件：
- config.py：配置读取与默认策略。
- graph_registry.py：图模板注册与编译缓存。
- model_router.py：模型调用与策略路由。
- orchestrator.py：统一执行入口与事件流输出。

## 2.3 Graph 层（app/graphs）

职责：
- 定义状态结构、节点逻辑、图模板。
- 聚焦业务流程，不承载外部连接细节。

关键组件：
- state.py：AppGraphState 定义。
- nodes.py：意图分类、工具计划、工具执行、响应组装。
- templates/design_template.py
- templates/qa_template.py

约束：
- 节点不得直接依赖具体 MCP SDK。
- 节点通过 Tool Gateway 间接访问工具能力。

## 2.4 Tools 层（app/tools）

职责：
- 统一封装工具调用。
- 统一处理重试、超时、降级与错误。
- 管理本地适配器与远程 MCP 工具。

关键组件：
- mcp_registry.py：工具注册。
- gateway.py：统一调用入口。
- adapters/*：具体工具能力实现。

约束：
- 新增工具时优先新增 adapter，不修改 Graph 主流程。

## 2.5 State 层（app/state）

职责：
- 执行状态持久化策略。
- 统一 checkpointer/store 封装。

当前实现：
- InMemorySaver + InMemoryStore（开发态）。

演进方向：
- 升级持久化 checkpointer（SQLite/Postgres）。

## 2.6 Telemetry 层（app/telemetry）

职责：
- 统一事件结构。
- run/trace 标识生成。
- 后续承接 LangSmith tracing。

关键组件：
- events.py
- tracing.py

## 3. 执行流程

1. 前端发送用户请求到 WebSocket。
2. API 层生成 ExecutionRequest 并调用 Orchestrator。
3. Orchestrator 根据 graph_id 从 Registry 取图。
4. Graph 节点按顺序执行：分类 -> 计划 -> 工具调用 -> 响应组装。
5. Tool Gateway 执行本地或远程 MCP 工具。
6. Orchestrator 统一回传 updates/final/aborted 事件。
7. API 层将最终响应入库并推送前端。

## 4. 事件协议

统一事件结构：
- type: updates | final | aborted
- run_id: 执行标识
- timestamp: UTC ISO 时间
- payload: 事件内容

约束：
- 前端只依赖该协议，不读取后端内部节点名常量进行特判。

## 5. 配置设计

主要配置：
- DEFAULT_GRAPH_ID
- DEFAULT_MODEL
- MCP_SERVERS_JSON
- TOOL_PROFILES_JSON

建议：
- 所有环境差异放在配置，不放在节点 if/else。

## 6. 扩展规范

新增图模板：
1. 在 app/graphs/templates 新建模板。
2. 在 graph_registry.py 注册 graph_id。
3. 新增对应测试。

新增 MCP 服务：
1. 在 MCP_SERVERS_JSON 中注册服务。
2. 如需本地能力，新增 adapter 并在 mcp_registry.py 注册。
3. 新增 gateway 级测试。

新增模型策略：
1. 在 model_router.py 增加路由策略。
2. 保证 mock 模型路径可回归测试。

## 7. 质量门槛

每次提交必须满足：

1. 后端测试通过。
2. 不引入旧目录引用。
3. 新增能力有对应测试。
4. CHANGELOG 与架构文档同步更新。

## 8. 禁止项

1. 禁止恢复 app/engine、app/mcp、app/services 旧目录逻辑。
2. 禁止新增兼容层以适配旧流程。
3. 禁止在 API 层堆积业务编排逻辑。

## 9. 后续建议

1. 引入持久化 checkpointer 并验证中断恢复。
2. 接入第二个 MCP provider 验证无侵入扩展能力。
3. 接入 LangSmith tracing 与脱敏策略。
