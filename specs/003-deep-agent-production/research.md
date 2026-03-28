# Phase 0 调研结论（Deep Agents 生产化）

## 决策 1：运行时架构采用 Coordinator-Worker 分层
- Decision: 在现有 FastAPI + LangGraph 基础上引入 Deep Agents 风格的 Coordinator-Worker 分层。Coordinator 负责计划与调度，Worker 负责步骤执行与工具调用。
- Rationale: 官方文档明确 Deep Agents 采用 coordinator-worker architecture，可提升复杂任务的可控性、可追踪性与重试一致性。
- Alternatives considered:
  - 单层 Orchestrator（已存在）：实现快，但复杂任务下可观测性和恢复点管理困难。
  - 多 Agent 自由协作：灵活但行为不稳定，不利于生产治理。

## 决策 2：工作流编排采用 LangGraph Graph API（非 Functional API）
- Decision: 核心执行链路采用 Graph API，定义固定状态机与显式节点边。
- Rationale: Graph API 对状态机、异常处理、分支与恢复点更友好，符合任务状态追踪与可恢复重试要求。
- Alternatives considered:
  - Functional API：开发更快，但复杂分支下图结构可读性较弱。
  - 纯手写异步流程：可控但维护成本高，违背框架优势。

## 决策 3：模型适配采用统一 Provider Adapter（OpenAI/Anthropic/Gemini）
- Decision: 在 runtime 层新增 provider 适配器接口，首批实现 OpenAI、Anthropic、Google Gemini，统一请求超时、重试与错误码映射。
- Rationale: 规格要求真实模型直连且可扩展。统一适配层可避免上层业务分支爆炸。
- Alternatives considered:
  - 在业务节点内直接调用各 SDK：短期快，但耦合严重。
  - 仅保留单供应商：交付风险高，供应商波动时韧性不足。

## 决策 4：状态持久化采用 RunStateStore + Checkpointer 双层
- Decision: 任务级元信息保存在 RunStateStore（支持 sqlite），图执行上下文保存在 LangGraph checkpointer。
- Rationale: 既满足任务查询 API 的低开销读取，又保留图运行恢复能力。
- Alternatives considered:
  - 仅 InMemory：重启丢失状态，不满足生产。
  - 全部写入单一数据库表：可做但会增加执行路径复杂度。

## 决策 5：实时通道仅使用 WebSocket
- Decision: 仅保留 WebSocket 事件流通道（progress/result/error/heartbeat/resume）。
- Rationale: 已在澄清阶段确定；双向能力满足未来“暂停/取消/继续”控制。
- Alternatives considered:
  - SSE：实现简单但控制面能力不足。
  - WebSocket + SSE 双栈：维护成本高。

## 决策 6：重试策略采用“失败步骤恢复 + 单任务单重试并发”
- Decision: 仅从失败步骤恢复，不允许同一任务并发重试，冲突返回 409。
- Rationale: 降低模型成本，避免状态竞争和重复计费。
- Alternatives considered:
  - 从头全量重跑：成本高、耗时高。
  - 并发重试：状态一致性风险高。

## 决策 7：观测体系采用结构化日志 + 指标 + LangSmith Trace
- Decision: 统一记录 trace_id/run_id/task_id/tenant_id/step_id，指标覆盖成功率、耗时分位、重试率、冲突率，并接入 LangSmith tracing。
- Rationale: 官方文档提供 LangChain/LangGraph/Deep Agents tracing 入口，适配生产故障定位。
- Alternatives considered:
  - 仅日志：定位跨步骤问题困难。
  - 仅 APM：难以关联业务级任务语义。

## 决策 8：容量与部署基线
- Decision: 自托管私有机部署，入口网关限流 + 后端异步并发 + 连接池 + 背压队列，目标 1000+ QPS。
- Rationale: 满足规格硬约束，优先保障状态不丢失与服务稳定。
- Alternatives considered:
  - 无背压直接拒绝：高峰体验差。
  - 无限排队：尾延迟不可控。

## 已解析的不确定项
- 实时通道：仅 WebSocket。
- 鉴权模型：多租户 API Key（租户+调用方隔离）。
- 延迟指标：短任务 p95<=8s，复杂任务 p95<=20s。
- 重试行为：失败步骤恢复，且同任务仅允许一个重试进行中。
