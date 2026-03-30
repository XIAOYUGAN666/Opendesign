# Phase 0 调研与技术决策（桌面智能体产品化重构）

## 官方实践检索证据

1. LangGraph Streaming
- 关键词: langgraph streaming tool calls progress events
- 结论: 运行时应输出结构化流式事件，覆盖步骤进度、工具调用与结果，便于前端可视化。

2. LangGraph Persistence / Checkpoint
- 关键词: langgraph persistence checkpoint durable execution
- 结论: 应基于 thread 维度持久化状态并支持中断恢复，恢复时需保证事件顺序一致。

3. LangChain MCP Integration
- 关键词: langchain mcp model context protocol tools
- 结论: 工具调用应通过统一工具抽象接入 MCP，便于本地与远程工具统一治理。

4. LangChain Tool Integration / Observability
- 关键词: langchain tool integrations callbacks observability
- 结论: 工具调用链路应具备统一追踪上下文，便于审计与排障。

## 本轮 Docs by LangChain MCP 检索记录（T002）

检索时间：2026-03-30

1. 查询：`LangGraph runtime Python pregel state management`
- 证据链接：https://docs.langchain.com/oss/python/langgraph/pregel
- 结论：LangGraph runtime 以统一状态推进执行过程，适合作为 Thread/Run 状态机的承载基础。

2. 查询：`Trace LangGraph applications`
- 证据链接：https://docs.langchain.com/langsmith/trace-with-langgraph#trace-langgraph-applications
- 结论：建议将 `trace_id` 贯穿运行时、工具调用与审计写入，保证可观测链路一致。

3. 查询：`LangChain Python integrations providers overview`
- 证据链接：https://docs.langchain.com/oss/python/integrations/providers/overview
- 结论：模型与工具供应商接入应通过抽象层统一治理，避免业务层直接耦合具体 provider。

4. 查询：`LangGraph Python SDK`
- 证据链接：https://docs.langchain.com/langsmith/langgraph-python-sdk
- 结论：运行时接口建议保持清晰的 thread/run 维度，便于后续自动化管控和恢复策略落地。

## 决策 1：运行时采用 LangGraph 线程化状态模型
- Decision: 使用 thread_id 作为会话主键，run_id 作为一次执行实例，step 作为执行单元。
- Rationale: 与 LangGraph 持久化与恢复机制天然对齐，便于断线恢复和多轮会话追踪。
- Alternatives considered:
  - 仅使用 message 列表推导状态：恢复与错误定位复杂。
  - 每次请求无状态执行：无法满足会话恢复要求。

## 决策 2：事件协议固定为“任务-步骤-工具-结果”六类核心事件
- Decision: 固定输出 task_started、step_progress、tool_call、tool_result、final_answer、error 六类核心事件。
- Rationale: 与规格验收条款一一对应，便于前后端和测试统一。
- Alternatives considered:
  - 自由文本事件：难以进行自动化断言与契约测试。

## 决策 3：MCP 网关统一本地工具与远程工具
- Decision: 在后端工具层实现统一网关，适配本地 MCP 与远程 MCP。
- Rationale: 避免业务流程分支绑定具体工具形态，降低后续扩展成本。
- Alternatives considered:
  - 在业务逻辑中直接分支调用：耦合高，不利于维护。

## 决策 4：优先交付 MVP 最小闭环
- Decision: 按用户偏好，先交付“用户对话 -> 自动工具调用 -> 带来源结果返回”。
- Rationale: 最小可验证价值最明确，可快速收集真实反馈并压缩重构风险。
- Alternatives considered:
  - 先做管理端：无法验证核心用户价值。
  - 先做 Tauri 壳层：增加交付复杂度且不提升主流程正确性。

## 决策 5：管理端与用户端分离为双入口，不拆成两套后端
- Decision: 采用同一后端 + 不同前端入口 + 强制 RBAC 校验。
- Rationale: 兼顾开发成本、维护复杂度与权限隔离要求。
- Alternatives considered:
  - 两套独立程序：维护成本高，不适合当前团队成熟度。

## 决策 6：消息编辑采用单节点起点重算（MVP）
- Decision: MVP 仅支持从单个编辑节点向后重算。
- Rationale: 实现复杂度可控，满足主要使用场景。
- Alternatives considered:
  - 多节点批量回溯：状态冲突复杂度高，延后处理。

## 决策 7：提示词版本采用全量即时发布 + 一键回滚
- Decision: 管理端发布策略采用全量即时生效，异常时一键回滚。
- Rationale: 治理流程简单清晰，便于快速止损。
- Alternatives considered:
  - 灰度发布：收益更高但依赖额外流量治理能力，延后。

## 决策 8：持久化采用 SQLite + Checkpointer 双层
- Decision: 业务实体落 SQLite，图执行状态由 checkpointer 管理。
- Rationale: 与当前仓库约束一致，低门槛实现恢复能力。
- Alternatives considered:
  - 仅数据库持久化图状态：实现复杂，且与框架能力重复。

## 决策 9：失败恢复采用“失败步骤重试 + 单任务单并发重试”
- Decision: 只允许从失败步骤恢复，同一 run 同时仅允许一个重试。
- Rationale: 控制重复执行风险，避免结果覆盖和额外成本。
- Alternatives considered:
  - 从头重跑：成本高。
  - 并发重试：状态一致性风险高。

## 决策 10：桌面壳层后置收口
- Decision: Tauri 打包与发行放在 Phase 4，在 Web 主流程稳定后实施。
- Rationale: 减少早期变量，确保核心业务逻辑先稳定。
- Alternatives considered:
  - 同步推进 Web 与桌面：问题定位困难，回滚成本高。
