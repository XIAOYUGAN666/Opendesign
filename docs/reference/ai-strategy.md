# AI 策略说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-05-20
Review Due: 2026-06-15
Scope: backend

## 1. 目标

定义模型选择、Prompt 管理、工具调用、降级与回滚规则，确保策略可追踪、可验证，并与当前 LangGraph Agent Server 主线一致。

## 2. 当前运行形态

- Agent 入口：[backend/app/agent/graph.py](../../backend/app/agent/graph.py)
- Agent 构造：显式 LangGraph `StateGraph`，节点内使用 LangChain chat models 与 tools
- 前端协议：`@langchain/react` v1 `useStream`
- 后端协议：LangGraph Agent Server v2 event streaming
- 状态持久化：SQLite checkpoint
- 长期记忆：SQLite Store，按 `context.user_id` 命名空间读取和写入近期交互摘要
- Graph ID：`agent`

## 3. 模型策略

1. 默认模型

- `DEFAULT_MODEL` 控制默认路径，格式为 `provider:model`。
- 当前支持 `openai:`、`deepseek:` 与 `mock:`。
- 主链路通过 LangChain `init_chat_model()` 构建模型，不维护自定义 provider adapter。

2. 动态选择

- 在 LangGraph 模型节点内选择 `default_model` 或 `complex_model`。
- 复杂度阈值由 `MODEL_POLICY_JSON.complexity` 控制。

3. 重试与回退

- 模型瞬时错误在模型节点内按 `MODEL_RETRY_*` 有限重试。
- 自动模型回退在模型节点内按 `MODEL_POLICY_JSON.fallback_models` 执行，默认关闭。
- 不做 silent fallback；启用 fallback 必须显式配置 `MODEL_AUTO_FALLBACK=true` 并更新评测记录。

## 4. Prompt 策略

当前系统提示词位于 [backend/app/agent/prompts.py](../../backend/app/agent/prompts.py)，核心要求：

- 以 OpenDesign 工程助手身份回答。
- 优先给出清晰、可执行、面向工程实践的回答。
- 只有在用户需要外部实时信息、检索资料或调用系统能力时才使用工具。
- 不编造工具没有返回的来源。
- 用户询问当前模型时，按服务端 `DEFAULT_MODEL` 配置回答。

重要 Prompt 变更必须记录目的、预期收益、风险，并附带评测对比结果。

## 5. 工具调用策略

1. 统一入口

- MCP 工具统一从 `backend/mcp.json` 读取。
- 通过 `MultiServerMCPClient.get_tools()` 加载为 LangChain tools。
- Agent Server schema/import 阶段不加载远程 MCP 工具，避免启动期副作用。

2. 工具暴露策略

- LangGraph 模型节点在每次调用前过滤工具，并只向模型绑定本轮相关工具。
- 普通问答不暴露 MCP 工具。
- 只有用户明确需要联网、最新信息、网页/文档检索、来源或引用时才暴露 web search 类工具。

3. 失败处理

- 工具失败应通过 Agent Server tool/message events 反映到前端。
- 对外部依赖波动，优先检查 MCP 配置、API key 与工具服务可用性。

## 6. 可观测性要求

最低记录项：

- Agent Server run/thread id
- 模型选择结果
- 工具调用名称、参数摘要、结果状态
- stream endpoint 状态
- provider timeout / unavailable 错误
- 前端是否收到 v2 `/commands` 与 `/stream/events`

## 7. 回滚策略

满足任一条件应回滚或冻结策略：

- 成功率显著下降
- 超时率异常上升
- 工具误调用率明显升高
- v2 protocol RC 出现阻断级兼容问题

回滚时必须同时处理前端和后端协议版本，不能只回滚其中一侧。
