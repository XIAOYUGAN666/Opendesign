# ADR-012: Context Compaction

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

当前 Agent 已具备显式 LangGraph `StateGraph`、Tool Registry、TodoWrite、Subtask
delegation、Skill loading、Knowledge Orchestrator、SQLite checkpoint 与长期记忆。但长会话中
`messages` 会持续累积，尤其是大工具结果、按需加载的技能正文、知识检索结果和多轮中间状态。
如果不治理活跃上下文，模型调用会逐步接近供应商上下文窗口，并最终出现
`prompt_too_long` 或 `too many tokens`。

学习仓库 s08 的核心思想是：上下文治理应放在每次模型调用前，先跑便宜的结构化压缩，再用摘要
兜底，最后对上下文长度错误做有限次数的应急恢复。

## 决策

在现有 LangGraph 架构中引入 context compaction，不改成 `create_agent()`，不引入 Deep Agents：

- 新增 [backend/app/agent/context.py](../../backend/app/agent/context.py) 作为上下文治理纯函数层。
- `agent` 节点在构造模型输入前执行 `budget -> snip -> micro -> auto` 管线。
- 大 `ToolMessage` 超预算时写入 `.langgraph_api/context/tool-results`，模型输入只保留路径与预览。
- 旧工具结果只保留最近 N 条完整内容，更早的大结果替换为可重跑占位符。
- 长历史按头尾保留，中间用边界消息标记。
- 超出 `auto_compact_chars` 时写 JSONL transcript 到 `.langgraph_api/context/transcripts`，并用摘要消息替换活跃历史。
- 新增内置 `compact` 工具，作为 `builtin/context`、read-only、默认启用；它删除旧 messages，写入 `context_summary`，并保留当前 compact tool-call/tool-result pair 的合法消息序列。
- 模型遇到 `prompt_too_long` / `too many tokens` / context length 错误时，做有限次数 reactive compact 后重试。
- `task` 子任务显式排除 `compact`，避免子任务压缩父 thread 上下文。
- 阈值由 `CONTEXT_POLICY_JSON` 配置。

## 取舍

优点：

- 保持显式 `StateGraph` 主线和现有 Tool Registry / ToolNode 边界。
- 大工具结果和长历史不会无界进入每次模型输入。
- transcript 保留可追溯记录，活跃上下文只保留摘要。
- reactive compact 避免上下文长度错误直接终止长会话。

代价：

- 当前 auto/compact 摘要为确定性摘要，不额外发起嵌套 LLM 摘要调用；后续可替换为模型摘要器。
- transcript 只是落盘记录，第一版不提供检索工具。
- snip/micro/budget 只治理传给模型的活跃输入，checkpoint 仍保留原始 thread 历史，除非模型显式调用 `compact`。

## 后果

- 新增大输出工具时，应优先让工具本身分页或限量返回；context compaction 是兜底，不替代工具设计。
- 若后续引入模型摘要器，应保持 `context.py` 的纯函数接口可测试，并给摘要调用单独限流和失败熔断。
- 文档中不得再声称 skill 正文会“随压缩”处理但没有实现。

## 回滚

1. 从 `build_tool_registry(...)` 移除 `compact`。
2. 从 `AgentState` 移除 `context_summary`。
3. 在 `build_call_model_node(...)` 中恢复直接拼接 `state.messages`。
4. 移除 `CONTEXT_POLICY_JSON` 配置和 context compaction 测试。
