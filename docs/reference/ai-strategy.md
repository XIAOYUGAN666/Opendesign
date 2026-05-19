# AI 策略说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-03-30
Review Due: 2026-04-15
Scope: backend

## 1. 目标

定义模型选择、Prompt 管理、工具调用、降级与回滚规则，确保策略可追踪、可验证。

## 2. 模型策略

1. 默认模型
- `DEFAULT_MODEL` 控制默认路径，格式为 `provider:model`。
- 模型路由使用 `provider:model` 形式；当前支持 `openai:`、`deepseek:` 与 `mock:`。
- 主链路通过 LangChain `init_chat_model()` 构建模型，不再维护自定义 provider adapter。

2. 升级策略
- 对复杂任务使用 LangChain `wrap_model_call` middleware 在模型调用时选择 `complex_model`。

3. 降级策略
- 模型瞬时错误通过 LangChain `ModelRetryMiddleware` 有限重试。
- 自动模型回退通过 LangChain `ModelFallbackMiddleware` 实现，生产默认关闭（无 silent fallback）。
- 主模型失败后返回可执行重试提示，由用户手动触发重试。
- 失败与重试结果必须进入日志、指标与事件流。

4. chat v1 运行形态（US1/US2）
- 以 thread 为会话主键，run 为一次执行实例。
- 执行图保留单一产品边界节点：`agent_turn`。
- `agent_turn` 使用 LangChain `create_agent()`，并把 `mcp.json` 中启用的全部 MCP tools 通过 `MultiServerMCPClient.get_tools()` 载入。
- `agent_turn` 在模型调用前使用 LangChain `wrap_model_call` middleware 动态过滤工具：普通问答不暴露 MCP 工具；仅在用户明确需要联网、最新信息、网页/文档检索、来源或引用时暴露 web search 工具。
- `agent_turn` 使用 `response_format` 产出结构化答案与引用，失败时回退到消息解析。
- 多轮追问时，读取 thread 历史消息拼装上下文，再注入 agent 输入。

## 3. Prompt 策略

1. 版本化要求
- 重要 Prompt 变更必须记录版本号、变更目的、预期收益和风险。

2. 变更门禁
- Prompt 变更必须附带评测对比结果。

## 4. 工具调用策略

1. 超时
- 按工具类别设定超时，避免单工具长期阻塞任务。

2. 重试
- 对可重试错误允许有限重试（次数与间隔可配置）。
- 重试入口必须显式触发，不允许因模型失败自动切换模型。

3. 统一入口
- Agent 主链路的 MCP 工具统一从 `mcp.json` 读取并经 LangChain MCP adapter 加载。
- 所有 MCP 工具必须先经过工具选择 middleware 过滤后才暴露给模型，避免模型在普通问答中误调用外部工具。
- 本地兼容工具仍可经 `ToolGateway` 调度。
- 工具调用记录统一返回 `tool_source` 并透传 trace/run 上下文。

4. 失败处理
- 连续失败应触发降级或中断，并向前端回传错误事件。

5. 引用来源策略（US1）
- synthesis 阶段必须生成 `citations`。
- 最终回答与引用来源同步返回，确保结果可追溯。

## 5. 可观测性要求

最低记录项：

- 模型选择结果与降级链路
- 工具调用耗时、失败类型、重试次数
- 任务级成功率、超时率
- 取消确认率与恢复时长
- 首事件延迟、恢复耗时均值、重试成功率
- 多轮上下文连续性检查结果（US2）

## 6. 回滚策略

满足任一条件应回滚策略：

- 成功率显著下降
- 超时率异常上升
- 关键任务失败率持续超过阈值

回滚时同步记录：

- 回滚版本
- 触发原因
- 恢复验证结果
