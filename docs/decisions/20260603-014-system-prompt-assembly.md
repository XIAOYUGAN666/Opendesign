# ADR-014: Runtime System Prompt Assembly

Owner: OpenDesign Team
Status: Superseded by ADR-022
Last Updated: 2026-06-14
Review Due: 2026-06-30
Scope: backend

Current note: ADR-022 is the current Deep Agents clean core runtime decision. This ADR is retained as historical context.

## 背景

学习仓库 `s10_system_prompt` 的核心思想是：系统提示词不应只是一个静态大字符串，
而应由稳定 section 与运行时上下文共同组装。上下文来自真实 state、工具、workspace、
memory 等事实源，并且需要稳定的 section 顺序和 cache key，便于测试、观察和回归。

OpenDesign 当前已经使用显式 LangGraph `StateGraph`，模型节点负责读取 state、
选择工具、加载长期记忆并构造模型输入。因此 s10 的思想应落在模型节点的 prompt
assembly 边界，而不是切换到 `create_agent()`，也不引入 Deep Agents 或复制学习仓库
的原始文件结构。

## 决策

新增 [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py)，将系统提示词
从单一 `SYSTEM_PROMPT` 字符串改为运行时组装：

- `BASE_PROMPT_SECTIONS` 固定提供 `identity`、`workflow`、`tool_policy`、
  `domain_policy` 四段基础系统约束。
- `PromptAssemblyContext` 接收当前 graph state、长期记忆、skill catalog 和本轮实际
  绑定的工具名。
- `assemble_system_prompt(...)` 返回多个 `SystemMessage`，而不是拼成一个不可观察的大串。
- 动态 section 按固定顺序追加：`tools`、`skill_catalog`、`web_search`、
  `todo_reminder`、`context_summary`、`memory`。
- `tools` section 只列出本轮 `relevant_tools` 实际绑定的工具名，避免模型假设未暴露工具。
- `build_prompt_cache_key(...)` 对输入上下文做稳定 JSON 序列化和哈希，用于后续观测、
  去重或缓存扩展。
- `backend/app/agent/nodes.py` 保留现有 LangGraph 节点
  结构，只把 prompt 拼装委托给 `prompting.py`。

## 取舍

优点：

- 提示词结构可单元测试，可验证 section 顺序和动态注入条件。
- 动态上下文来自真实 graph state、长期记忆、skill catalog 和工具选择结果。
- 保持显式 `StateGraph` 主线，不引入新的 agent 框架层。
- 删除孤立的 `prompts.py` 常量，减少“文档说一套、运行时代码另一套”的风险。

代价：

- 第一版仅返回 cache key，不引入全局 prompt cache；组装开销很小，先避免缓存可变
  `SystemMessage` 列表带来的状态污染。
- section 内容仍是代码常量；如后续需要后台可配置 prompt 版本，需要单独恢复版本治理、
  审计和回滚测试。
- `tools` section 目前只列工具名，不展开完整 schema；完整能力边界仍由 LangChain
  tool binding 传给模型。

## 后果

- 任何新增 prompt section 都必须增加单元测试，覆盖启用条件、顺序和关键约束文本。
- `build_system_messages(...)` 应继续作为节点适配器，避免业务逻辑重新散落在
  `nodes.py`。
- 未来如要启用 prompt cache，应缓存不可变 section payload，并在返回时重新构造
  `SystemMessage`，不要复用可变 message list。
- 回归评测应重点覆盖工具误调用、skill 未加载细节臆造、todo reminder、context summary
  和长期记忆注入。

## 回滚

1. 将 `backend/app/agent/nodes.py` 的
   `build_system_messages(...)` 恢复为直接构造固定 `SystemMessage` 列表。
2. 删除 [backend/app/agent/prompting.py](../../backend/app/agent/prompting.py) 与
   [backend/tests/test_prompting.py](../../backend/tests/test_prompting.py)。
3. 如确需恢复单字符串入口，可重新创建 `backend/app/agent/prompts.py`，但必须同步
   更新 AI 策略文档和 prompt 回归测试。
