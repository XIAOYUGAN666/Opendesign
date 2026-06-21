# Agent Server 多模型与 Thread UI MVP 设计

日期：2026-06-21  
状态：已确认，待实现计划  
范围：`apps/agent-server`、`apps/desktop-host`

## 目标

完成一个可实际使用的本地桌面智能体 MVP：

- Deep Agents 作为主智能体 harness。
- LangGraph Agent Server 负责 threads、runs、streaming、checkpoints 和 persistence。
- LangChain 负责模型实例、工具和 middleware。
- assistant-ui 负责完整聊天、模型选择、thread list 和工具调用 UI。
- 用户可以创建和管理历史会话、选择模型、发送消息、流式接收回复，并让智能体调用 Tavily 或现有 MCP 工具。

MVP 采用单机单用户设计，但接口边界应允许后续迁移到正式 PostgreSQL Agent Server。

## 非目标

本阶段不实现：

- 登录、认证、租户或 workspace 隔离。
- 语音输入。
- 文件和附件上传。
- 引用消息和文本选区引用。
- Slash commands。
- `@` mentions。
- assistant-ui Cloud。
- 自定义 FastAPI chat facade。
- 自研 Tavily wrapper。
- UI 展示 Auto 最终选择的底层模型。
- 自定义主题切换器。

## 架构原则

1. 前端通过 `useLangGraphRuntime`、`@assistant-ui/react-langgraph` 和 `@langchain/langgraph-sdk` 直连 `http://127.0.0.1:2024`。
2. 主对话只通过 LangGraph Agent Server 的标准 threads/runs/stream 协议运行。
3. 主 `agent` graph 使用 Deep Agents；辅助 `title` graph 直接使用 LangChain chat model。
4. Thread metadata 和 checkpoints 由 Agent Server 管理，不再建立 SQLite 或前端 localStorage 数据源。
5. MVP 使用 `.langgraph_api` 本地磁盘持久化；生产迁移 PostgreSQL 时保持前端 adapter 契约不变。
6. 模型通过供应商类直接实例化后传给 `create_deep_agent`，不把 DeepSeek 当作其他 provider 的字符串路由。

```mermaid
flowchart LR
    UI["Tauri + assistant-ui"] --> SDK["LangGraph SDK Client"]
    SDK --> API["LangGraph Agent Server :2024"]

    API --> Agent["agent graph / Deep Agents"]
    API --> Title["title graph / DeepSeek Flash"]
    API --> Threads["Threads API"]
    API --> Disk[".langgraph_api"]

    Agent --> Router["Model middleware"]
    Router --> OpenAI["ChatOpenAI"]
    Router --> DeepSeek["ChatDeepSeek"]
    Agent --> Tavily["TavilySearch"]
    Agent --> MCP["MCP registry tools"]

    Threads --> Disk
    Agent --> Disk
```

## Agent Server Graphs

`langgraph.json` 注册两个 graph：

- `agent`：主 Deep Agent graph。
- `title`：轻量标题生成 graph。

### 主 Agent Graph

主 graph 使用 factory function 构建，核心调用形态为：

```python
create_deep_agent(
    model=configured_model_instance,
    tools=tools,
    system_prompt=system_prompt,
    middleware=[dynamic_model_middleware],
    context_schema=AgentRuntimeContext,
    interrupt_on=interrupt_policy,
)
```

实现必须使用当前 Deep Agents API 的 `system_prompt` 参数，而不是旧示例中的 `instructions`。

Graph factory 负责：

- 验证设置。
- 创建默认模型实例。
- 加载 Tavily 和已启用 MCP tools。
- 构建 interrupt policy。
- 注册模型选择 middleware。

### Title Graph

Title graph：

- 固定使用 `ChatDeepSeek(model="deepseek-v4-flash")`。
- 输入首条用户消息。
- 输出简短、可读、与用户语言一致的 thread 标题。
- 不使用 Deep Agents、工具或长期记忆。
- 对模型输出去除引号、压缩空白并限制为最多 60 个 Unicode 字符。
- 失败重试后回退为首条消息压缩空白后的前 40 个 Unicode 字符。
- 模型标题或 fallback 写入后均设置 `title_generated = true`，避免重复生成。

标题生成异步执行，不阻塞主 agent run。

## 模型目录

前后端共享同一组稳定模型 ID：

| ID | UI 名称 | 实例 |
| --- | --- | --- |
| `dynamic` | Auto | 后端 middleware 动态选择 |
| `openai:gpt-5.4-2026-03-05` | GPT-5.4 | `ChatOpenAI` |
| `openai:gpt-5.4-mini-2026-03-17` | GPT-5.4 Mini | `ChatOpenAI` |
| `openai:gpt-5.4-nano-2026-03-17` | GPT-5.4 Nano | `ChatOpenAI` |
| `deepseek:deepseek-v4-flash` | DeepSeek V4 Flash | `ChatDeepSeek` |
| `deepseek:deepseek-v4-pro` | DeepSeek V4 Pro | `ChatDeepSeek` |

新 thread 默认使用 `dynamic`。

每个供应商模型由明确的 factory 直接创建。MVP 只统一设置供应商均支持的 timeout/retry；不强制统一 temperature、reasoning effort 等供应商特定参数。

## 模型选择协议

前端 ModelSelector 只传稳定模型 ID。消息发送流程：

1. ModelSelector 将选择写入 composer run config。
2. LangGraph stream adapter 将该值映射到 run payload 的顶层 `context.modelName`。
3. `AgentRuntimeContext` 接收 `modelName`。
4. Middleware 将 ID 解析为配置好的模型实例，并通过 `request.override(model=...)` 执行。
5. Thread metadata 更新 `last_model`。

切换历史 thread 时，前端从 metadata 恢复 `last_model`。同一 thread 内每次发送前仍可切换模型。

### Auto 路由规则

Auto 使用无额外模型调用的启发式计分：

- 最近用户消息超过 600 字：`+1`。
- 最近用户消息超过 1500 字：再 `+1`。
- 包含代码块或明显代码内容：`+2`。
- 包含“架构、重构、详细分析、规划、推理、比较、完整实现”等复杂任务词：`+1`。
- 当前 thread 已有至少 8 轮用户对话：`+1`。

总分达到 `2` 时使用 `deepseek-v4-pro`，否则使用 `deepseek-v4-flash`。

所有阈值必须定义为可测试常量。路由结果记录到结构化日志和 run metadata，但不展示在 MVP UI。

## 工具系统

### Tavily

- 依赖包：`langchain-tavily`。
- 严格使用官方 `TavilySearch()`。
- 不自研 wrapper。
- 不扩展官方 tool schema。
- Agent 只能动态传入官方 schema 暴露的参数。
- Tavily 是低风险工具，不进入 human approval。
- `TAVILY_API_KEY` 缺失或 Tavily 初始化失败时，Agent Server 启动失败。

### MCP

- 保留现有 Tool Registry 和 MCP loader。
- 使用 `langchain-mcp-adapters` 加载 enabled MCP providers。
- 最终工具集合为 `[tavily_search, *mcp_tools]`。
- MCP 工具是否需要 approval 由 registry interrupt policy 决定。
- 单个 MCP provider 连接失败时记录错误并标记不可用，但不阻止主聊天、Tavily 和其他 providers 启动。

### 工具渲染

所有没有专用 UI 的工具统一使用 assistant-ui 官方 `ToolFallback`：

- 工具名称。
- running、complete、error 状态。
- 可折叠参数。
- 可折叠结果。

Tavily 不提供专用结果组件。

## Thread 与持久化

### Metadata Schema

每个 LangGraph thread 使用：

```text
title: string
archived: boolean
last_model: ModelId
title_generated: boolean
```

新 thread 默认 metadata：

```text
title = "New Chat"
archived = false
last_model = "dynamic"
title_generated = false
```

`thread_id`、`created_at`、`updated_at`、运行状态和 checkpoints 使用 LangGraph 原生字段。

### assistant-ui RemoteThreadListAdapter

Adapter 直接映射 `client.threads.*`：

- `remoteId` = LangGraph `thread_id`。
- `externalId` = LangGraph `thread_id`。
- `title` = `metadata.title`。
- assistant-ui `status` 由 `metadata.archived` 映射为 `regular/archived`。
- `lastMessageAt` = LangGraph `updated_at`。
- `custom.last_model` = `metadata.last_model`。

Adapter 实现：

- `list` 和分页；每页 50 条，adapter cursor 映射为 LangGraph API offset。
- `fetch`。
- `initialize`。
- `rename`。
- `updateCustom`。
- `archive`。
- `unarchive`。
- `delete`。
- `generateTitle`。

`generateTitle` 调用 `title` graph，并让 assistant-ui 完成标题更新流程。
所有 metadata 更新必须读取并合并现有 metadata，不得因更新 `last_model` 或
`archived` 而覆盖 `title` 等其他字段。

### Thread 操作

- Regular threads 按 `updated_at` 倒序显示。
- Archived threads 有独立入口，可查看并恢复。
- 删除前必须二次确认。
- 删除是物理删除：先取消活动 run，再调用 LangGraph thread delete。
- 删除或归档当前 thread 后，切换到最近的 regular thread；没有则进入新 thread。
- 用户可手动重命名 thread。

### 分支语义

- 编辑历史 user 消息，从相应 checkpoint 创建新分支并重新运行。
- Reload assistant 消息，从上一 checkpoint 创建新分支。
- BranchPicker 在同一 thread 内切换 checkpoint 分支。
- 分支不会复制成新 thread。
- 同一 thread 同时只允许一个活动 run。
- 运行中 composer 显示 Stop，不允许并发发送。
- 竞态 run 由 Agent Server 拒绝。

## 前端 UI

### 技术栈

- assistant-ui 官方 primitives 和 registry components。
- Tailwind CSS。
- shadcn/Radix。
- lucide-react 图标。

UI 以 assistant-ui `base.tsx` 为最低样式和行为基线，但只保留本规格确认的能力。

### 布局

- 桌面：可折叠左侧 thread sidebar。
- 移动端：Sheet thread list。
- 主区域：header、message viewport、sticky composer。
- Header 显示当前 thread 标题。
- 不显示无功能 Share 按钮。

### Thread List

- 新建 thread。
- Regular 历史列表。
- Archived 区域。
- 切换、重命名、归档、恢复和物理删除。
- 当前 thread 有明确选中状态。
- 标题异步生成后原位更新。

### Empty State

保留欢迎语和静态 suggestion chips。Suggestions 在前端配置，点击后直接发送预设 prompt。

首批类别：

- 搜索。
- 模型。
- 分析。
- 规划。

提示内容应面向 OpenDesign、工程分析和现有 RFEM/MCP 能力，不沿用文档示例的 Weather、Write 等内容。

### 消息

Assistant message 支持：

- Markdown。
- Reasoning 折叠区；流中不存在 reasoning 时不显示。
- Tool group 和 ToolFallback。
- Error 状态。
- Message timing。
- Copy。
- Reload。
- Export Markdown。
- BranchPicker。

User message 支持：

- 文本气泡。
- Edit。
- BranchPicker。

### Composer

- 纯文本自动增高输入。
- Send。
- Stop。
- ModelSelector 使用 `outline` 默认样式。
- 六个模型选项。
- 新 thread 默认 Auto。
- 历史 thread 恢复 `last_model`。

Composer 不包含语音、附件、引用、Slash commands 或 `@` mentions。

### 滚动与可访问性

- 流式输出时自动滚动。
- 用户主动向上滚动后不强制拉回底部。
- 有新内容时显示 ScrollToBottom。
- Composer、菜单、模型选择和图标按钮具有可访问名称。
- 支持完整键盘操作和正确的焦点恢复。
- 流式回复使用适当的 `aria-live`。
- Loading 状态保持稳定尺寸，避免布局跳动。
- 支持系统亮色/暗色主题；MVP 不提供独立主题切换。

## Desktop Host 生命周期

desktop-host 在开发和打包环境均负责 Agent Server 生命周期：

1. 检查配置。
2. 检查 `127.0.0.1:2024`。
3. 若已有服务，验证 `/ok` 和 `/info`，并确认存在兼容的 `agent`、`title` graphs。
4. 兼容则复用。
5. 端口被不兼容服务占用时明确失败，不结束未知进程。
6. 没有服务时启动 Agent Server。
7. 最多等待 30 秒健康检查。
8. 服务健康后才初始化 assistant-ui runtime。
9. 应用退出时只停止自己启动的子进程。

Agent Server 固定绑定 `127.0.0.1:2024`，不自动选择其他端口。

## 配置与安全

`apps/agent-server/.env` 和 `.env.example` 必须提供：

```dotenv
DEEPSEEK_API_KEY=
OPENAI_API_KEY=
TAVILY_API_KEY=
LANGSMITH_API_KEY=
```

前三项是启动必需项；缺少任意一项均阻止启动。`LANGSMITH_API_KEY` 可选。

安全边界：

- Agent Server 只绑定 localhost。
- CORS 只允许桌面应用源和 Vite 开发源。
- API key 不进入前端 bundle、thread metadata 或 run context。
- 日志不输出密钥和认证 headers。
- 不自动结束占用端口的未知进程。
- LangSmith 只在配置 key 时启用。

## 错误处理

- 配置或模型初始化错误：阻止启动并显示明确原因。
- 单个 MCP provider 错误：降级该 provider，其他能力继续运行。
- 模型 run 错误：使用 assistant-ui ErrorPrimitive，并保留 Reload。
- 工具调用错误：在 ToolFallback 显示，并把错误交回 agent。
- 标题生成错误：重试后使用首条消息短标题。
- 前端断线：显示 reconnect 状态；恢复后重新 fetch 当前 thread。
- 已取消 run：显示中断，不伪装为完成。
- `.langgraph_api` 数据异常：桌面应用不得主动清空目录；若 Agent Server 报告缓存不兼容或损坏，必须把警告和受影响路径显示到启动错误中，而不是在 UI 中伪装成全新历史。

## Observability

本地结构化日志始终启用，至少记录：

- Server 启动和健康检查。
- Thread 操作。
- 选定的模型 ID。
- Auto 最终路由模型和计分原因。
- Tool 调用名称、状态和耗时。
- MCP provider 降级。
- Run、title 和 persistence 错误。

存在 `LANGSMITH_API_KEY` 时额外启用 LangSmith tracing。

## 测试策略

### 后端单元测试

- 模型 catalog 和供应商实例。
- Auto 路由边界。
- Runtime context 默认值。
- 必需 key 校验。
- Tavily/MCP 工具合并。
- Approval policy。
- 标题生成和 fallback。

### Agent Server 集成测试

- `/ok` 和 `/info`。
- Thread CRUD、archive 和 metadata。
- 直接回复 streaming。
- Tavily tool call。
- MCP 部分失败降级。
- Stop/cancel。
- Edit/reload/branch。
- 重启后恢复历史。

### 前端测试

- 六个模型选项和默认 Auto。
- Run context 传递。
- RemoteThreadListAdapter 映射和分页。
- 归档、恢复和物理删除。
- 标题更新。
- `last_model` 恢复。
- ToolFallback 状态。
- Markdown、reasoning、timing 和 branch picker。

### E2E

桌面和移动视口覆盖：

- Sidebar 和移动 Sheet。
- Thread 创建、切换、归档、恢复和删除。
- 发送、stream、停止和错误恢复。
- Tavily 搜索。
- 编辑、Reload 和分支切换。
- Auto-scroll 和 ScrollToBottom。
- 键盘、焦点和 accessible names。
- 文本溢出、遮挡和布局稳定性。

常规自动化测试使用 fake chat model；真实供应商 key 仅用于 smoke test。

## MVP 验收标准

1. Desktop Host 能自动获得健康且兼容的 Agent Server。
2. 用户可以创建、切换和管理持久化 threads。
3. 用户可以选择五个具体模型或 Auto。
4. Agent 可以直接回复，也可以调用 Tavily 和可用 MCP tools。
5. ToolFallback 正确显示工具状态、参数和结果。
6. 标题、历史、模型选择和消息分支在应用重启后恢复。
7. 归档、恢复和物理删除语义正确。
8. `base.tsx` 中本规格保留的所有控件均有真实行为。
9. 后端测试、前端测试、构建和关键 E2E 流程通过。

## 文档影响

实现时必须同步更新当前态架构文档
`docs/architecture/windows-desktop-agent-core-loop.md`，至少修正：

- Agent Server 从单 graph 调整为 `agent` 和 `title` 两个 graphs。
- 当前 MVP 不包含语音和附件。
- Thread list 直接使用 LangGraph Threads API 和 RemoteThreadListAdapter。
- MVP 本地 persistence 使用 `.langgraph_api`，生产迁移 PostgreSQL。

## 参考资料

- https://docs.langchain.com/oss/python/deepagents/models
- https://docs.langchain.com/oss/python/deepagents/tools
- https://docs.langchain.com/oss/python/langchain/models#dynamic-model-selection
- https://docs.langchain.com/oss/python/integrations/tools/tavily_search
- https://reference.langchain.com/python/langchain-deepseek/
- https://reference.langchain.com/python/integrations/langchain_openai/
- https://reference.langchain.com/python/langchain-tavily/
- https://www.assistant-ui.com/docs/runtimes/langgraph/overview
- https://www.assistant-ui.com/docs/ui/model-selector
- https://www.assistant-ui.com/docs/ui/tool-fallback
- https://github.com/assistant-ui/assistant-ui/blob/main/apps/docs/components/examples/base.tsx
