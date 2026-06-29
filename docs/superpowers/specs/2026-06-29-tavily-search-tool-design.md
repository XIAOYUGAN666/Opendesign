# Tavily 搜索工具官方架构设计

日期：2026-06-29

## 目标

将 agent-server 的 native tools 收敛为一个可用的内置搜索工具：`web_search`。该工具由 `langchain-tavily` 的 `TavilySearch` 执行，由 LangChain 的 `@tool` 包装成模型可调用工具，并通过官方 dynamic tool selection 模式按运行时上下文过滤。

本次目标只覆盖工具部分：

- native tools 只保留 `web_search`。
- 移除当前不可用的 `read_context_status` 和 `search_project_knowledge`。
- Deep Agents 自带工具继续由 `create_deep_agent` harness 保留。
- MCP tools 继续由现有 MCP loader 加载并追加到 `tools=`。
- 搜索工具默认不暴露给模型。只有前端搜索开关开启，并且本次 run 的 runtime context 带有搜索 capability 时，模型才看到 `web_search`。

## 非目标

- 不实现项目知识库检索或 RAG。`search_project_knowledge` 不以占位工具保留。
- 不让前端执行 Tavily 搜索。Tavily API key 和调用逻辑只在 agent-server。
- 不使用 LangChain runtime tool registration。Tavily 是已知工具，应预注册后过滤。
- 不改变 Deep Agents 内置 `write_todos`、filesystem、`task` 等工具的来源或名称。
- 不改变 MCP server 配置格式和 MCP tool loading 机制。
- 不为搜索结果做自定义 assistant-ui tool UI。MVP 使用默认 tool-call 渲染。

## 官方架构依据

- Deep Agents 是当前顶层 agent harness，项目继续通过 `create_deep_agent(**params)` 组装。
- LangChain tool 使用 `langchain_core.tools.tool`，函数签名和 args schema 决定模型可见参数。
- `langchain-tavily` 的 `TavilySearch` 是 LangChain `BaseTool` 集成，负责实际 Tavily API 调用。
- LangChain dynamic tool selection 的推荐做法是：当工具全集已知时，在 agent 创建时预注册所有候选工具，再用 `wrap_model_call` 根据 state、store 或 runtime context 过滤 `request.tools`。
- assistant-ui 负责 composer UI 和 runtime state。当前项目使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime`，并已有 run config 到 LangChain runtime context 的 bridge。

关键参考：

- https://docs.langchain.com/oss/python/langchain/tools#dynamic-tool-selection
- https://docs.langchain.com/oss/python/langchain/tools#customize-tool-properties
- https://reference.langchain.com/python/langchain-core/langchain_core/tools/convert/tool
- https://reference.langchain.com/python/langchain-tavily/langchain_tavily/tavily_search/TavilySearch
- https://www.assistant-ui.com/docs/primitives/composer
- https://www.assistant-ui.com/docs/runtimes/langchain

## 后端设计

### Native tool catalog

`apps/agent-server/app/agent/params/tools/native.py` 只定义和导出一个 native tool：

- 模型可见名称：`web_search`
- 执行集成：`langchain_tavily.TavilySearch`
- 固定参数：
  - `max_results=5`
  - `topic="general"`
  - `search_depth="basic"`
- 模型可传参数：只允许 `query`

`web_search` 应使用 `@tool("web_search", args_schema=...)` 包装一个本地函数。args schema 不应直接使用 `TavilySearchInput`，因为该 schema 会暴露 `topic`、`search_depth` 等本次要求固定的参数。应定义项目自己的 Pydantic input schema，只包含 `query: str`，并在函数内部调用预配置的 `TavilySearch`。

如果 `TAVILY_API_KEY` 缺失，工具调用应返回清晰的配置错误，沿用现有 `MissingSettingsError` 语义。工具不能静默降级为假结果。

`create_native_tools()` 返回值变为：

```python
return [web_search]
```

### Tool assembly

`apps/agent-server/app/agent/params/tools/factory.py` 保持官方参数层职责：

```python
native_tools = create_native_tools()
mcp_tools = await load_mcp_tools(mcp_server_config)
return [*native_tools, *mcp_tools]
```

这意味着：

- Tavily `web_search` 是预注册候选工具。
- MCP tools 仍然作为外部工具集合追加。
- Deep Agents 内置工具不在 `create_native_tools()` 中声明，也不应被 native catalog 接管。

### Runtime context

沿用现有 `AgentRuntimeContext.feature_flags` 作为搜索开关输入。约定 flag 名称为：

```txt
web_search
```

当 runtime context 中包含 `feature_flags=("web_search", ...)` 时，`web_search` 可以暴露给模型。否则模型不可见。

默认策略是最小权限：

- 缺少 runtime context：搜索关闭。
- `feature_flags` 为空：搜索关闭。
- 前端未发送搜索 flag：搜索关闭。
- 搜索关闭时，不是禁用工具执行，而是在模型调用前从 `request.tools` 中移除 `web_search`。

### Dynamic tool selection middleware

新增一个 LangChain 官方 middleware，例如 `create_runtime_tool_selection_middleware()`。它使用 `@wrap_model_call`，读取 `request.runtime.context`，只过滤可选 native tool，不影响其他工具。

行为要求：

- 如果搜索 flag 关闭，从 `request.tools` 中移除 `name == "web_search"` 的工具。
- 如果搜索 flag 开启，保留 `web_search`。
- 所有其他工具原样保留，包括 MCP tools，以及任何 Deep Agents harness 在 `request.tools` 中提供的工具。
- 中间件必须调用 `handler(request.override(tools=filtered_tools))` 继续官方 agent loop。

实现时如果发现相邻 `wrap_model_call` 中间件没有调用 `handler(...)`，需要在同一实现中修正。否则 middleware 链会被截断，动态模型选择或动态工具选择都不是官方执行路径。

### Middleware assembly

`create_middleware_param()` 应继续返回官方 middleware 列表，并加入 runtime tool selection middleware。推荐顺序：

1. `MissingMcpServerConfigMiddleware`
2. runtime tool selection middleware
3. runtime model selection middleware

工具过滤和模型选择都通过 LangChain middleware 完成，不创建自定义 orchestrator。

### Dependencies

`apps/agent-server/pyproject.toml` 需要声明：

```toml
"langchain-tavily"
```

并更新 `uv.lock`。这是 dedicated integration package，不使用 deprecated `langchain_community` Tavily 工具路径。

## 前端设计

### Composer search toggle

`apps/desktop-host/src/tools/ComposerToolBar.tsx` 从空 toolbar 扩展为搜索开关组件。它位于现有 composer action row 的 start 区域，紧跟 attachment 加号右侧。UI 形态：

- 使用 lucide `SearchIcon`。
- 使用 icon button，不使用文本胶囊。
- `aria-pressed` 表示开关状态。
- tooltip 显示“搜索”或“关闭搜索”。
- 默认关闭。

该按钮不是 assistant-ui tool。它只是改变本次 thread composer 的 run config。

### Run config 合并

现有模型选择已经通过 composer `setRunConfig()` 将 `model` 和 `reasoning_effort` 放入 LangChain runtime context。搜索开关必须复用这条通道，不能覆盖模型选择。

推荐抽出一个共享 helper，例如：

```txt
agentRunConfig({ model, reasoning_effort, webSearchEnabled })
```

它生成同一个 `custom.context`：

```json
{
  "context": {
    "model": "...",
    "reasoning_effort": "...",
    "feature_flags": ["web_search"]
  }
}
```

当搜索关闭时，`feature_flags` 为空或省略。新 helper 替代当前单一的 `modelRunConfig()` 调用，确保模型选择和搜索开关不会互相覆盖 composer run config。

### Thread state

MVP 使用 per-thread 状态：

- 新 thread 默认搜索关闭。
- 用户在某个 thread 开启搜索后，该 thread 内后续发送默认带 `web_search` flag。
- 切换 thread 时恢复该 thread 的搜索开关状态。
- 搜索状态可以和当前模型选择一样存入 thread custom。建议 key 为 `web_search_enabled`。

如果 thread 仍处于 `new` 或 `deleted` 状态，不写入持久 custom，沿用当前模型选择器的持久化边界。

## 数据流

1. 用户在 assistant-ui composer 中点击搜索按钮。
2. 前端更新当前 thread 的搜索开关状态。
3. 前端调用 composer `setRunConfig()`，将 `feature_flags: ["web_search"]` 合并进 `custom.context`。
4. `@assistant-ui/react-langchain` 在发送消息时把 run config 放入 submit options。
5. 项目现有 bridge 将 `config.configurable.context` 提升为 LangChain runtime `context`。
6. Deep Agents run 启动，LangChain `wrap_model_call` middleware 读取 runtime context。
7. middleware 按 `feature_flags` 过滤预注册工具。
8. 搜索开启时，模型可见 `web_search`；搜索关闭时，模型不可见 `web_search`。
9. 如果模型调用 `web_search`，后端工具调用 `TavilySearch(max_results=5, topic="general", search_depth="basic")`。

## 错误处理

- `TAVILY_API_KEY` 缺失：工具调用失败并返回明确配置错误，不返回占位结果。
- Tavily API 调用失败：保留 LangChain tool error 语义，让 assistant-ui 默认 tool-call fallback 呈现错误。
- 前端搜索开关开启但发送失败：不改变本地开关状态，由 thread/runtime 错误状态呈现失败。
- 搜索关闭时模型仍尝试调用旧 tool name：这是不应发生的状态；后端不需要为关闭状态注册可调用 fallback。

## 测试要求

### 后端

- `create_native_tools()` 只返回 `web_search`。
- `read_context_status` 和 `search_project_knowledge` 不再导出、不再出现在 native tool list。
- `web_search` 的 args schema 只暴露 `query`。
- Tavily 调用固定使用 `max_results=5`、`topic="general"`、`search_depth="basic"`。
- runtime tool selection middleware 在 flag 缺失时过滤 `web_search`。
- runtime tool selection middleware 在 flag 存在时保留 `web_search`。
- middleware 不过滤 MCP fake tools 或任何其他非 `web_search` 工具。
- `assemble_agent_params()` 仍包含 MCP tools、middleware、context schema、Deep Agents 参数。

### 前端

- `ComposerToolBar` 渲染搜索 icon button，默认 `aria-pressed=false`。
- 点击搜索按钮后 `aria-pressed=true`。
- 搜索开关开启时，composer run config 的 context 包含 `feature_flags: ["web_search"]`。
- 搜索开关关闭时，run config 不包含 `web_search` flag。
- 搜索开关变更不丢失当前 `model` 和 `reasoning_effort`。
- thread 切换时恢复各自的搜索开关状态。
- bridge 测试覆盖 `feature_flags` 从 `config.configurable.context` 提升到 submit options 的 `context`。

## 验收标准

- agent-server native tool list 中只有 `web_search`。
- Deep Agents 内置工具仍可由 harness 使用。
- MCP tools 仍通过 `load_mcp_tools()` 追加。
- 搜索按钮关闭时，模型 tool schema 中没有 `web_search`。
- 搜索按钮开启时，模型 tool schema 中有 `web_search`。
- 模型不能修改 Tavily 的 `max_results`、`topic` 或 `search_depth`。
- 项目不再暴露返回静态占位文本的 native tools。

## 实施边界

本 spec 是单一实现单元，后续 implementation plan 应按以下顺序拆分：

1. 后端依赖和 native tool cleanup。
2. 后端 runtime tool selection middleware。
3. 前端 run config helper 和 composer 搜索开关。
4. 后端与前端测试。
5. 手动 smoke：搜索关闭和搜索开启各发送一次消息，确认模型可见工具集合符合预期。
