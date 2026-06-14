# ADR-013: Structured Long-Term Memory

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

学习仓库 `s09_memory` 的核心思想是：压缩摘要会丢细节，因此需要一层不参与
context compaction、可跨 thread / session 保留的长期记忆。它用 Markdown 文件、
`MEMORY.md` 索引、相关记忆按需加载、回合结束提取和低频整理来保存稳定偏好、
项目事实和反馈。

OpenDesign 当前已经使用显式 LangGraph `StateGraph`，并通过 SQLite checkpointer
保存 thread-scoped short-term state，通过 SQLite Store 保存 cross-thread 数据。
因此长期记忆应落在 LangGraph Store 上，而不是复制学习仓库的 `.memory/` 文件结构，
也不切换到 `create_agent()` 或 Deep Agents。

## 决策

在现有 LangGraph 架构中，将长期记忆从“每轮问答片段”改为结构化语义记忆：

- Store namespace 继续按 `("opendesign", "memories", user_id)` 隔离。
- 每条记忆使用 JSON record，字段为 `name`、`type`、`description`、`body`、
  `created_at`、`updated_at`、`source_thread_id`。
- `type` 限定为 `user`、`feedback`、`project`、`reference`，对应 s09 的四类记忆。
- 模型调用前读取 Store 中的结构化记忆，并根据最新用户消息做确定性相关性筛选，
  最多注入 5 条。
- 模型最终回答且没有 tool calls 时，才从最近用户消息中提取稳定记忆。
- 普通问答不再写入长期记忆，避免 Store 被对话日志污染。
- 使用 `name` 作为 Store key，相同偏好会 upsert，而不是无限追加。
- 提供确定性整理函数：超过上限时优先保留 `user`、`feedback`，再按更新时间保留。

## 取舍

优点：

- 保持显式 `StateGraph` 和 LangGraph Store 持久化主线。
- 避免把旧问答日志当作“记忆”回灌到系统提示词。
- 记忆内容更接近 s09 的稳定知识层，可跨压缩、跨 thread 使用。
- 相关性筛选和去重整理均可单元测试，不依赖额外后台 agent。

代价：

- 第一版提取器是确定性规则，不使用 LLM side-query 提取任意偏好。
- 第一版相关性筛选是关键词/短语匹配，不使用 embedding 或 LLM 选择。
- 没有维护单独的 `MEMORY.md` 文件索引；轻量索引存在于 Store record 的
  `name + description` 中。

## 后果

- 后续如要增强提取器，应保留当前纯函数/Store 边界，先写失败测试，再接入模型提取。
- 不应恢复“每轮问答都写 Store”的行为；这会把 episodic history 和 semantic memory
  混在一起。
- 对需要检索大量历史对话的场景，应另建 past-conversation search 工具，而不是污染
  user memory namespace。

## 回滚

1. 恢复 [backend/app/agent/runtime/memory.py](../../backend/app/agent/runtime/memory.py)
   中的问答片段保存逻辑。
2. 将 `backend/app/agent/nodes.py` 的
   `load_long_term_memory(...)` 调用恢复为不传 messages。
3. 删除长期记忆结构化测试。
4. 更新本文档和架构说明，重新标注长期记忆为问答片段缓存。
