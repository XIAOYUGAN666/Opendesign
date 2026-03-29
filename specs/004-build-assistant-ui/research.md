# Phase 0 研究记录：assistant-ui 生产化落地

## 研究输入

- Spec: `specs/004-build-assistant-ui/spec.md`
- 技术栈基线: `docs/architecture/tech-stack.md`
- 官方资料来源: Docs by LangChain MCP 检索结果（assistant-ui、frontend integrations、streaming、LangGraph production/deploy）

## 实现启动检索证据（2026-03-29）

- 检索关键词：`assistant-ui useExternalStoreRuntime useStream integration examples`
  - 链接：`https://docs.langchain.com/oss/javascript/langchain/frontend/integrations/assistant-ui#assistant-ui`
  - 结论：assistant-ui 官方集成建议使用 `useExternalStoreRuntime` 连接消息源，并通过 `AssistantRuntimeProvider` 承载线程 UI。
- 检索关键词：`assistant-ui installation npm package`
  - 链接：`https://docs.langchain.com/oss/javascript/langchain/frontend/integrations/assistant-ui#installation`
  - 结论：安装命令示例为 `bun add @assistant-ui/react @assistant-ui/react-markdown`，可作为前端运行时依赖基线。
- 检索关键词：`LangChain frontend integrations overview assistant-ui`
  - 链接：`https://docs.langchain.com/oss/javascript/langchain/frontend/integrations/overview#integrations`
  - 结论：assistant-ui 被列为前端集成形态，运行时桥接点与 `useExternalStoreRuntime` 一致。

## US2 检索证据（稳定性与恢复，2026-03-29）

- 检索关键词：`assistant-ui runtime reconnect websocket streaming resume events best practices`
  - 链接：`https://docs.langchain.com/langsmith/streaming#streaming-api`
  - 结论：流式链路应支持中断后重连续传，前端需要可恢复连接和状态同步能力。
- 检索关键词：`LangGraph production error handling retries manual retry patterns no fallback`
  - 链接：`https://docs.langchain.com/oss/javascript/langgraph/thinking-in-langgraph#handle-errors-appropriately`
  - 结论：错误需分级处理并提供明确修复路径；对可恢复错误提供重试，而非静默策略漂移。
- 检索关键词：`LangGraph streaming javascript`
  - 链接：`https://docs.langchain.com/oss/javascript/langgraph/streaming#streaming`
  - 结论：流式事件应维持有序和可消费语义，便于前端断点续传与恢复渲染。

## 收口阶段检索证据（T055/T056，2026-03-29）

- 检索关键词：`LangChain integration testing production-like workflows`
  - 链接：`https://docs.langchain.com/oss/python/langchain/test/integration-testing#integration-testing`
  - 结论：集成测试应覆盖组件交互与真实依赖路径，作为发布前关键门禁。
- 检索关键词：`LangSmith local development production-like testing`
  - 链接：`https://docs.langchain.com/langsmith/local-dev-testing`
  - 结论：发布前应执行本地生产近似环境验证，并保留可审计结果证据。

## 决策 1：前端运行时采用 assistant-ui + useExternalStoreRuntime 适配

- Decision: 使用 assistant-ui 作为无头 UI 基础层，通过 `useExternalStoreRuntime` 将 `useStream` 结果适配到 Assistant Runtime Provider。
- Rationale: 官方集成路径直接给出该适配模式，可减少自研状态机复杂度，并天然支持消息/工具/推理过程展示。
- Alternatives considered:
  - 自研聊天状态机 + 自定义组件：可控性高，但实现成本与维护风险更高。
  - 仅保留当前控制台组件：不满足“类似 assistant-ui”的交互目标。

## 决策 2：后端事件契约继续以 Agent Runtime HTTP/WS 为主，不引入第二套协议

- Decision: 继续使用 `/api/agent/execute`、`/api/agent/{task_id}/status`、`/api/agent/{task_id}/retry` 与 `/ws/agent/{task_id}` 映射，不新增并行通道。
- Rationale: 现有后端已形成生产主链路，沿用单轨协议可满足宪章“单轨架构”与“模块边界清晰”原则。
- Alternatives considered:
  - 新增 assistant-ui 专用后端接口：短期可简化前端接入，但会造成协议重复与维护成本上升。

## 决策 3：流式交互采用“队列串行 + 可取消当前任务”

- Decision: 同一会话内消息按队列串行处理，提供取消当前任务能力；不允许同会话并发执行多个运行任务。
- Rationale: 该策略可稳定上下文顺序，降低状态错乱与重复写入风险，更适合生产可追踪要求。
- Alternatives considered:
  - 完全并发：吞吐更高，但顺序一致性与错误恢复复杂度高。
  - 新消息覆盖旧任务：响应更快，但可能破坏业务审计完整性。

## 决策 4：模型失败策略采用“无自动回退 + 手动重试”

- Decision: 主模型失败后直接返回失败态，并暴露明确重试入口，不进行静默自动切换。
- Rationale: 与澄清结果一致，保证结果来源可解释，避免“模型切换导致行为漂移”在审计中不可见。
- Alternatives considered:
  - 自动单级或多级回退：可提升短期可用性，但会引入策略漂移和结果可解释性问题。

## 决策 5：附件处理采用“输入不限 + 后端动态裁剪”

- Decision: 前端允许任意格式/大小输入，由后端统一执行安全扫描、资源配额检查和可观测裁剪，并返回可解释处理结果。
- Rationale: 符合用户澄清要求，且可将风险控制集中在后端策略层。
- Alternatives considered:
  - 前端白名单 + 固定大小：实现简单，但灵活性不足。
  - 无裁剪直接透传：生产风险不可控。

## 决策 6：数据生命周期采用“180 天热数据 + 365 天归档删除”

- Decision: 会话热数据保留 180 天，归档保留至 365 天后自动删除；删除操作必须可审计。
- Rationale: 在审计追溯与存储成本之间取得平衡，易于建立定时清理作业和合规检查。
- Alternatives considered:
  - 90 天：成本低，但追溯窗口较短。
  - 无限保留：审计友好但成本与隐私风险过高。

## 决策 7：生产验证采用双阶段（Mock -> 真实 E2E）

- Decision: 开发阶段允许 Mock 验证交互与故障分支，收口阶段强制真实模型/真实后端 E2E。
- Rationale: 与项目宪章 IX 一致，可兼顾迭代速度和上线可靠性。
- Alternatives considered:
  - 仅真实链路：反馈慢，调试成本高。
  - 仅 Mock：无法证明生产可落地。

## 冲突检查结论

- 技术栈文档与 Docs by LangChain 官方指导未发现不可调和冲突。
- 若后续实现阶段出现“官方集成要求”与“现有接口约束”冲突，将按用户要求立即反馈并等待决策。
