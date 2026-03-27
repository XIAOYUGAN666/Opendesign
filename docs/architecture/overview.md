# 架构概览（2026-03-27）

## 架构结论

OpenDesign 已完成后端架构切换，采用单轨平台化方案：

- 仅保留新目录体系：app/runtime、app/graphs、app/tools、app/state、app/telemetry。
- 旧目录体系 app/engine、app/mcp、app/services 已删除。
- 系统入口由 Orchestrator 统一编排，Graph 模板化注册，工具通过 Tool Gateway 统一治理。

## 系统拓扑

客户端（Tauri + React）
-> WebSocket / REST
-> FastAPI API 层
-> Orchestrator（运行时入口）
-> Graph Registry（模板选择）
-> LangGraph 执行流
-> Tool Gateway（统一工具执行）
-> MCP Servers（本地或远程）

并行能力：
- State Checkpointer（线程状态）
- Telemetry（事件与追踪）

## 后端分层

1. API 层
- 位置：app/api
- 职责：会话接口、WebSocket 连接、请求转发、事件回传。

2. Runtime 层
- 位置：app/runtime
- 职责：运行时配置、模型路由、图注册、执行编排。

3. Graph 层
- 位置：app/graphs
- 职责：状态定义、节点逻辑、模板图构建（design/qa 等）。

4. Tools 层
- 位置：app/tools
- 职责：MCP 注册、工具网关、适配器、重试与降级。

5. State 层
- 位置：app/state
- 职责：checkpointer 与 store 的统一封装。

6. Telemetry 层
- 位置：app/telemetry
- 职责：运行事件、trace/run 标识生成与记录。

## 关键通信协议

1. 前后端
- WebSocket：ws://localhost:8000/ws/chat/{session_id}
- REST：/api/sessions、/api/sessions/{id}/messages

2. 后端内部
- 统一事件对象：type、run_id、timestamp、payload
- 常见事件：updates、final、aborted

3. 工具执行
- 本地适配器工具
- 远程 MCP（通过 MultiServerMCPClient）

## 当前能力边界

已支持：
- 多图模板注册（design、qa）
- 工具网关统一执行（本地优先、远程可扩展）
- 运行时模型参数注入
- 会话级中止控制与统一事件回传

进行中：
- 持久化 checkpointer 升级
- 多 provider 模型路由策略
- LangSmith tracing 接入

## 开发约束

- 禁止新增旧架构目录或兼容桥接代码。
- 所有新功能必须落在新分层内。
- 变更必须同步更新 docs/PLAN.md 和 docs/CHANGELOG.md。

## 参考

- docs/PLAN.md
- docs/architecture/backend-architecture-design.md
- docs/decisions/001-tech-stack.md
