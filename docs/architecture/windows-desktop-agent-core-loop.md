---
title: "Windows 桌面智能体核心闭环"
owner: "architecture-team"
status: "active"
ssot_level: "primary"
last_updated: "2026-07-31"
---

# Windows 桌面智能体核心闭环

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-31

本文档描述当前 Windows 桌面智能体主线闭环。后端主线已经迁到 LangGraph Agent Server + Deep Agents：Desktop Host / assistant-ui 表达用户意图和展示状态，Tauri 管理本地 MCP server 生命周期，Agent Server 导出的 `agent` 是通过 `create_deep_agent(...)` 组装的 LangChain OSS mainline。

## 分层

```txt
Desktop / assistant-ui
  -> 发送用户消息、展示能力状态、提交 HITL resume

Tauri Desktop Host
  -> MCP server lifecycle: install / start / stop / health / port / process
  -> process supervisor
  -> MCP stdout / stderr / lifecycle log capture
  -> FastMCP server-level tool visibility control

LangGraph Agent Server
  -> Deep Agents mainline
      -> assemble create_deep_agent official parameters
      -> validate allowlisted runtime model context
      -> load native LangChain tools
      -> discover configured runtime MCP tools at model/tool-call runtime
      -> apply Claude-aligned runtime MCP approval policy and final execution gate
      -> omit structured response until a concrete artifact consumer exists
      -> optional official LangSmith trace/eval when explicitly enabled

Deep Agents
  -> task planning / todos
  -> context acquisition through skills, files, memory, tools and MCP read tools
  -> subagent context isolation
  -> HITL approval for side-effect tools
```

## Agent Server 主线

- `apps/backend/agent-server/langgraph.json` 是本地 LangGraph Agent Server graph 配置，`agent` 指向已编译的 `./app/agent/agent.py:agent`。
- `apps/backend/agent-server/app/agent/` 是 LangChain OSS 主线的薄组装层：模块加载时同步汇总官方参数并仅调用一次 `create_deep_agent(...)`，供同一 Agent Server 进程复用。它负责把严格 Runtime Context、官方 `ModelRetryMiddleware`、仅作用于 `web_search` 的官方 `ToolRetryMiddleware`、每 run 一个 `task` 的官方 `ToolCallLimitMiddleware`、24 次 model call 的官方 `ModelCallLimitMiddleware`、native LangChain tools、runtime MCP discovery/execution middleware、Deep Agents skills、subagents 和 backend 传给 `create_deep_agent(...)`；当前不传 `response_format`，也不为内部文件工具配置静态 `interrupt_on`。Agent Server 仍在每个 run 注入 checkpoint/store/lifecycle，Runtime Context 的模型仍在每次 model call 选择，MCP discovery 仍按 run 执行。
- Agent Server 由 LangGraph API 以异步 stream run 执行主线；参与模型调用或工具调用的 runtime middleware 只实现 LangChain async hooks（如 `awrap_model_call` / `awrap_tool_call`），不把同步 `wrap_model_call` 作为当前主线兼容入口。
- `apps/backend/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 唯一汇总 kwargs，`coverage.py` 覆盖官方完整参数签名，根目录只保留官方 18 个参数目录，参数目录内部文件只服务对应参数；它不是自研配置框架、连接器层或 workflow 系统。
- 对第一方本地 MCP provider，Agent Server 从 `apps/backend/agent-server/.mcp.json` 读取官方形态 `mcpServers` 连接配置，只接受 loopback `http` / `sse` endpoint，并通过 `langchain-mcp-adapters` 在模型调用和工具调用运行时发现/执行当前 MCP `tools/list` 可见的工具。Desktop/Tauri 仍是唯一的本地进程管理者，并通过本地 FastMCP custom route 控制 server-side tool visibility。Agent Server 不读取 Desktop Host runtime state，也不通过 `.mcp.json` 管理工具级 enable/disable。
- Runtime MCP discovery 读取 `.mcp.json` 配置快照时必须使用 async 入口，并将本地文件系统 `exists/stat/read_text` 放到线程中执行，避免 LangGraph dev 的 ASGI 事件循环触发 blocking I/O 检测。
- Agent Server 访问本地 loopback MCP endpoint 时使用不读取环境/系统代理的 HTTP client，避免 Windows 系统代理把 `127.0.0.1` MCP Streamable HTTP 请求转发到外部代理并导致 `502 Bad Gateway`。
- 已删除的旧控制面和 RFEM 默认入口不是当前主线事实来源。

当前实现状态：

- 已落地：模块级一次编译的 `agent`、严格的五字段 Runtime Context（新增可选 `approval_mode`）、每次主 Agent model call 刷新的用户本地时间 middleware、transient model retry middleware、仅覆盖 `web_search` 的 tool retry middleware、native read-only context tools、runtime MCP config loader 和 discovery/execution registry、adapter 生成的 MCP tool prefix 与同名冲突失败、由 middleware 贡献 State 的 Claude 对齐审批策略（独立 DeepSeek reviewer、每批官方 HITL、Store 策略和最终执行门禁）、Desktop Approval Dock、MCP 三态工具策略、MCP 运行日志查看和 FastMCP server-level visibility 重放、`CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...), "/memories/": FilesystemBackend(...)})`、普通 StateBackend 内部文件、只读磁盘 `/memories/AGENTS.md` memory 入口，以及可选的只读 `knowledge-graph-researcher`：它以官方 `langchain-neo4j` 提供固定五工具 Agentic RAG、调用预算和只读证据检索。没有强制知识图谱委派或 `context-researcher` 子代理。
- 预留或未完成：RFEM 木结构工程以外的更多产品/领域 Deep Agents skills 尚未创建；结构化 artifact 输出当前未启用；项目级 skill namespace、生产 auth/authorization、多用户 memory isolation、用户自管理任意 MCP server、remote MCP endpoints、per-session FastMCP visibility 和真实 RFEM E2E 仍需后续补齐。知识图谱的导入/重建、Entity embedding、Community 生成和知识管理 UI 也仍未实现。

## Source Of Truth

后端主线的事实来源是 `apps/backend/agent-server/langgraph.json` 和 `apps/backend/agent-server/app/agent/`。模型选择、runtime context、native tools、runtime MCP discovery middleware 和 HITL policy 都通过 `create_deep_agent(...)` 官方参数组装。当前主线不传 `response_format`，因此不产出 `structured_response`。

Desktop Host 侧的本地 MCP server 生命周期管理不得替代 Agent Server 的 Deep Agents mainline，也不得作为当前后端主线入口。

### assistant-ui LangChain Runtime

- Desktop renderer 只调用一次 react-langchain `useStreamRuntime({ apiUrl: "http://127.0.0.1:2024", assistantId: "agent", unstable_threadListAdapter })`。adapter 是模块稳定的官方 `RemoteThreadListAdapter` 薄映射，调用 LangGraph SDK `Client.threads`；不传 `create` / `delete`、`cloud` 或导航用 `onThreadIdChange`，也不在外层嵌套第二个 remote runtime、History Adapter 或 custom runtime。
- assistant-ui 是 Thread/ThreadList UI 与选择状态的所有者：`ThreadListPrimitive.New` 只创建新 UI 项，`ThreadListPrimitive.Items` / `LoadMore` 通过 adapter 列出和分页 Agent Server 目录，`ThreadListItemPrimitive.Trigger` 选择已有项。名称、未读、归档和删除使用官方 thread item runtime，再由 adapter 持久化到 Agent Server。
- 历史目录元数据始终由 Agent Server 持久化，但 Desktop renderer 只保留当前选中的已初始化任务的 `useStream` runtime 与 SSE 订阅。`ActiveThreadRuntimeLifecycle` 观察官方 `threads.mainThreadId`，在切换后仅对前一个 `regular` / `archived` item 调用官方 `detach()`；它不处理 `new` item，不删除任务，也不取消 Agent Server run。这样离开历史任务会释放客户端连接，而正在服务器执行的 run 可继续完成。
- `@langchain/react` 的 stream 是当前 run 的 canonical Agent Server thread identity。首个 Enter/点击由私有 composer gate 排序为 `aui.threadListItem().initialize()` → adapter `threads.create()` → stream 绑定同一 `externalId` → composer send；启动和“新建任务”不 create，失败保留输入可重试，历史选择后继续发送不 create。需要调用 `threads.getState()` / `updateState()` 等 thread-scoped Agent Server API 的 Desktop 代码只读取 `useLangChainStream().threadId`；assistant-ui 的内部 `mainThreadId`、`remoteId`、`externalId` 和 `__LOCALID_*` 都不能替代服务器 ID。
- `AppNavigation` 只管理 `chat` / `plugins` product surface 及前进后退历史，不保存、创建或恢复 thread ID；`AssistantShell` 不再根据导航调用 `switchToThread()`。
- Agent Server 是目录、消息、checkpoint 和 interrupt 的事实源。应用重启后 adapter 通过 `threads.search/get` 恢复目录，并由选择的标准 stream hydrate 消息；title/custom/archive/unarchive/delete 都由 Agent Server metadata 或 Threads API 持久化。目录 SDK Client 的请求截止时间为 15 秒；永久删除提交后对话框仍可“关闭”以移除遮罩，但该操作不撤销已发出的服务器删除请求。删除是永久删除服务器任务、消息和持久化状态。`ThreadHistoryAdapter`、time travel、branch rehydration、thread branch 创建和多用户授权均未实现。决策见 [ADR 0001](../adr/0001-official-assistant-ui-langchain-agent-server-stack.md)。
- Thread 主区用官方 `thread.isLoading` / `useLangChainStream().isThreadLoading` 显示 hydrate 状态，并用 `useLangChainError()` 直接显示 hydrate/run 错误；reasoning、tool-call 和 ToolMessage result 继续只由标准 LangChain message content blocks 经 assistant-ui runtime 渲染。
- Desktop renderer 读取 HITL 时优先使用 `@assistant-ui/react-langchain` 的 live interrupt projection；若当前 thread 已停止且该 projection 为空，则使用 `useLangChainStream().threadId` 只读查询 official `threads.getState()`，从 `tasks[].interrupts` 恢复 checkpoint 中实际 pending 的 interrupt。该恢复路径不写入消息、tool result 或 Agent state。
- Desktop renderer 启动时通过 Tauri `start_agent_server` 静默请求本地 LangGraph Agent Server；如果 `127.0.0.1:2024/ok` 已经健康，则复用现有进程。启动失败不在 UI 展示 Agent Server 状态，也不自动重试。
- 前端不依赖 `@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown` 或自定义 LangGraph stream/thread adapter。`assistant-stream@0.3.24` 仅由 `agentServerThreadListAdapter` 的确定性 `generateTitle()` 直接使用，以实现官方 adapter 的标题流 contract。
- Model Selector 只展示后端当前 allowlist model id，并把选择写入 assistant-ui `runConfig.custom` 的严格扁平字段：`model`、`reasoning_effort`、`web_search_enabled`、可选 `user_time_zone` 和可选 `approval_mode`。当前链路是 `ModelSelector / ApprovalModeSelector -> runConfig.custom -> @assistant-ui/react-langchain -> config.configurable -> LangGraph runtime context -> request.runtime.context`；新消息读取操作系统 IANA 时区，`thread.runStart` 冻结当次 config，Resume 重用该快照。前端不使用 `config.modelName`，不支持旧的 `runConfig.custom.context` / `runConfig.context`，也不维护自定义 context bridge。时区不是 Locale 或位置上下文，缺失时不猜测。选择器界面采用 assistant-ui 官方 “With search, provider filters + groups” 组合，只显示 OpenAI/DeepSeek 两个厂商、五个允许模型的 Logo 与名称；新任务默认 `DeepSeek V4 Flash + High`。思考强度遵循官方 Sticky Selection：不兼容值暂不写入 `reasoning_effort`，切回支持模型后恢复。厂商筛选仅为 renderer 展示状态，不进入线程 metadata、Runtime Context 或 Agent Server。
- assistant 文本使用 `@assistant-ui/react-streamdown` 和 Streamdown 插件渲染；reasoning 与 tool-call UI 使用 assistant-ui 官方 `MessagePrimitive.GroupedParts`、Reasoning、ToolGroup 和 ToolFallback。主消息 reasoning 在 `ReasoningRoot` 显式使用 `ghost` 视觉变体，同时保留 `streaming={running}` 的运行时自动展开、结束自动折叠和首次手动切换优先语义；它不改变 runtime、消息协议或 Agent 状态。
- 消息 Footer 继续组合 assistant-ui 官方 primitive：Assistant ActionBar 为 Copy/Reload/ExportMarkdown，User ActionBar 为 Copy/Edit，二者均使用 `hideWhenRunning`、`autohide="not-last"`、`autohideFloat="always"`，并排在 `hideWhenSingleBranch` BranchPicker 前。User ActionBar 虽然只在悬停时挂载，页脚仍须固定预留其完整 34px 外框高度，避免后续 assistant 消息在显示按钮时产生垂直位移。Copy/ExportMarkdown 和当前消息投影由 runtime 管理；默认连接下需要远端 thread catalog identity 的 Reload/Edit 跨重启能力尚未列为已完成。
- assistant-ui `MessageRepository` 是当前 renderer session 的分支事实源。普通流式回答从第一份非乐观 Assistant 快照开始必须保持稳定 message ID；乐观占位由官方 runtime 回收。运行期间不隐藏真实 BranchPicker，只禁用切换；跨重启 branch rehydration 尚未完成。
- Deep Agents todo list 来自 LangChain stream state 的 `todos`，frontend 不维护自研 todo store。Desktop renderer 将它呈现在 chat surface 右侧的 Cowork 式任务状态栏首个 `Progress` 模块中：整栏与模块可独立折叠，整栏以固定 `320px` 宽度推动 Thread，并在 chat workspace 从宽布局进入 `<920px` 时自动平滑收起。开关由 `AssistantShell` 放在 chat 主页面 Thread 区域右上角（而非 `WindowTitleBar`），并随 Thread 的右边缘移动。尚未收到 todo 时，运行 fallback 只显示“任务正在执行”；assistant 消息 indicator 只显示“助手正在处理”，不把通用运行误称为连接或创建计划。该行为只属于 renderer UI state；关闭状态栏不停止 Run、stream 或 checkpoint，窄布局不切换为 overlay。
- interrupt resume 使用 `@assistant-ui/react-langchain` 的 live interrupt projection、只读 `threads.getState()` checkpoint 恢复和 LangGraph SDK `Command` payload 的 `resume` 语义。Approval Dock 是唯一审批入口：每个卡片只产生 `approve` 或 `reject`，所有待决定 action/interrupt ID 在最后一项决定后由一次 `useLangChainSubmit(null, { command: { resume, update? }, multitaskStrategy: "reject" })` 提交；`Allow for this task` 将 grant 与 decisions 放在同一 Command update 中。ToolFallback 不含审批动作或 Resume callback，不能用 synthetic `ToolMessage` / `addResult("Approved by user")` 替代 HITL resume。409 或已 resolved 冲突只刷新任务状态，绝不盲目重放旧 Command。Desktop 在 `thread.runStart` 时按 assistant-ui thread 记录该次有效 `runConfig`，HITL resume 优先使用该快照；仅在应用刷新后没有快照时才回退当前 composer 配置。
- Desktop Host 提供 `system | light | dark` 三态本地主题和模态设置浮层。主题偏好只保存在 renderer
  的 `localStorage`，通过 `<html>` 的 resolved theme class 驱动语义颜色 token；`system` 监听 Windows
  color-scheme。设置浮层不属于 `AppNavigation` surface，主题不进入 assistant-ui runtime、LangGraph
  thread/custom metadata、runtime context、Tauri process state、Agent Server config 或 MCP config。
- “外观”页还提供独立的 UI 与代码字体偏好。两项分别保存到 renderer `localStorage`，启动前写入
  `<html data-ui-font>` / `<html data-code-font>`，只改变 renderer 的 CSS 字体 token；它们不进入
  assistant-ui runtime、LangGraph thread/custom metadata、runtime context、Tauri process state、Agent
  Server config 或 MCP config。Noto Sans SC 和 JetBrains Mono 作为 Desktop Host 的 Vite 本地资源打包，
  其余“跟随系统”、微软雅黑 UI、等线、Cascadia Mono 与 Consolas 依赖系统已安装字体及 CSS fallback。
- 主侧栏对用户使用“新建任务、连接器、历史记录”语言，其中“连接器”内部继续映射现有 `plugins`
  surface。Desktop renderer 的共享 Button 统一使用只改变颜色的短 hover 过渡；窗口关闭、危险操作、
  主操作、禁用和开关状态继续保留各自语义。主侧栏收起时保留 renderer DOM，通过 220ms 宽度过渡
  让右侧工作区随 flex 布局平滑补位；展开状态采用顶部操作、中部可滚动历史和底部不可收缩设置
  footer 的三段 flex 列，历史内容不得遮挡设置入口；收起内容使用 `aria-hidden`、`inert` 和禁用
  pointer events，不引入新的导航或 runtime 状态。
- 设置浮层内部提供“外观”和“已归档任务”两页，后者通过 `ThreadListPrimitive.Items archived` 显示 Agent Server 的归档目录。分页只使用 runtime `hasMore/isLoadingMore` 与官方 `LoadMore` cursor；取消归档或删除调用同一 adapter，恢复会立即回到普通历史列表，设置浮层不关闭。该页不引入新的 `AppNavigation` surface、前端消息仓库、Tauri 状态或 Agent 状态。

### MCP Server 控制面边界

- Desktop-host 是本地 MCP server 的唯一 process manager，负责 install/start/stop/health/port/process 和本地 stdout/stderr/lifecycle 日志采集。
- 对第一方本地 MCP provider，Agent Server 只消费 `apps/backend/agent-server/.mcp.json` 中的 server 连接配置；它不安装、启动、停止或管理本地 MCP 进程，也不从 Desktop Host runtime state 推断 endpoint。
- 本地 MCP server 的 command、cwd、env、port 和 process id 只存在 desktop-host 私有 runtime state 中，不写入 Agent Server 消费的 config。
- 本地 MCP server 的运行日志也只存在 desktop-host 私有 runtime state 中；前端“连接器”详情页（内部仍为 `plugins` surface）可以只读查看和清空日志，但这些日志不进入模型上下文、不写入 Agent Server config，也不是 MCP schema 或工具调用协议的一部分。
- 本地 MCP server 包由 FastMCP 构建；工具 schema、工具列表、annotations、tags 和调用协议来自 FastMCP / MCP，不维护自研 manifest 副本。
- Desktop/Tauri 只通过 FastMCP custom route 查询/切换 server-level visible tools；当前不是 per-session visibility。该 custom route 仅接收 `{ toolName, enabled }`，返回 provider 全量工具及 `enabled` 状态。Desktop 以 Agent Server Store 的每工具 `always_allow / ask / block` 为事实源：首次迁移把旧 `enabled=false` 映射为 `block`、已启用只读工具映射为 `always_allow`、其余映射为 `ask`；每次工具快照或启动后都重放 `block -> enabled=false`、其余策略 `-> enabled=true`。Tauri 不保存审批模式、grant、reviewer 结果或 decision；Agent Server 不消费控制面快照，仍只通过 `.mcp.json` 中的 MCP endpoint 执行 `tools/list` 发现当前可见工具。
- `dlubal-rfem` 仍是用户显式启用的外部 MCP provider 和 E2E 验收对象，不是 Agent Server 的静态内置工具或默认 provider。`rfem-timber-engineering` 是按需加载的主 Agent 指令 skill；它不会启动 provider、注册工具或使 RFEM 对其他任务变成必选能力。
- `dlubal-rfem` 当前工具面是官方最小闭环：`health_check`、`inspect_rfem_api`、`run_rfem_script`。对象 CRUD / Pydantic schema tools 已移除，后续如恢复必须重新设计并提供真实 RFEM E2E 证据。

## 主流程

```mermaid
sequenceDiagram
    participant User as "User"
    participant UI as "assistant-ui"
    participant Tauri as "Tauri"
    participant Agent as "LangGraph Agent Server"
    participant Mainline as "Deep Agents Mainline"
    participant Provider as "Provider / MCP"

    User->>UI: 发送任务
    UI->>Tauri: 启动时静默 start_agent_server
    Tauri->>Agent: 复用健康 2024 或启动本地 langgraph dev
    UI->>Agent: LangGraph stream run
    Agent->>Mainline: create_deep_agent official params
    Mainline->>Provider: runtime discover configured MCP tools when needed
    Mainline->>Mainline: context acquisition / todos / subagents / HITL
    Mainline->>Provider: native LangChain or runtime MCP tool call
    Provider-->>Mainline: tool result
    Mainline-->>UI: streamed messages / todos / state
```

MCP server 管理流程：

```mermaid
sequenceDiagram
    participant UI as "Desktop plugin UI"
    participant Tauri as "Tauri MCP commands"
    participant Runtime as "MCP server runtime supervisor"
    participant Proc as "Local MCP server process"
    participant Agent as "Agent Server runtime MCP client"

    UI->>Tauri: install/start/stop/health/list tools/set visibility
    Tauri->>Runtime: allocate port and supervise process
    Runtime->>Proc: python -m dlubal_rfem_mcp with PORT
    Proc-->>Runtime: stdout / stderr
    Runtime-->>UI: lifecycle and process log events
    Tauri->>Proc: GET/POST /opendesign/visibility/tools
    Agent->>Proc: discover/call tools over configured loopback MCP endpoint
    Proc-->>Agent: FastMCP tool metadata/result
```

## HITL

软件写入、执行、导出等高风险操作必须通过 LangChain/Deep Agents 官方 HITL / interrupt-resume 语义。内部 StateBackend 文件工具不配置静态审批；`/skills/**` 与 `/memories/**` 写入由官方 permissions 拒绝。Runtime MCP tools 由 FastMCP `ToolAnnotations` 推导 runtime review policy：read-only tools 不中断，非破坏性写入允许 approve/edit/reject，破坏性或未知风险工具允许 approve/reject。前端只提交 approve/edit/reject/respond，后端按当前 tool call 和 annotations 决定是否执行；修改性工具不作盲目自动重试。

Desktop confirmation panel 必须展示每个有效的 pending HITL（包括单个 action），使用户不依赖某一条 tool-call 行的临时状态。ToolFallback 只有在存在 assistant-ui native `interrupt`/`approval` primitive 或能唯一匹配 live LangGraph HITL action 时才展示内联确认；普通 `requires-action: tool-calls` 状态不得渲染 Allow/Deny。协议仍然是 LangGraph HITL resume：单个 interrupt 使用 `respond({ decisions })`，同一 checkpoint 的多个 pending interrupt 使用 `respondAll({ [interruptId]: { decisions } })`。Runtime MCP HITL 收到缺失或非法 `decisions` 的 resume payload 时必须报明确错误，不得静默解释为用户 reject。

## Runtime Context 与瞬时时间

Agent Server 只接受严格的 `model`、`reasoning_effort`、`web_search_enabled` 和可选 IANA `user_time_zone`。未知时区保持缺失；不接受 feature flags、日期、Locale、用户/项目/工作区身份、活动文档、选择摘要或 Provider 生命周期数据。Runtime Context 在 Run 开始时验证并冻结；Desktop 的 HITL Resume 重用同一快照。

`Current User Time` LangChain middleware 仅在主 Agent 的每次 model call 前按服务器时钟和冻结时区附加瞬时系统消息。因此 Resume 后显示新时间但保留原时区；时间文本绝不进入 Messages、State、Checkpoint、Memory、Store 或 trace metadata。Runtime model middleware metadata allowlist 只含 `context.model` 和可选 `context.reasoning_effort`。

## LangSmith 边界

LangChain/LangGraph 继续使用官方自动 tracing，不添加自定义 trace wrapper、匿名化框架或本地 trajectory store。默认 `.env.example` 设置 `LANGSMITH_TRACING=false`，并隐藏 inputs、outputs 与 metadata；操作员必须明确启用 tracing、提供 key 和 project。合成 FastMCP harness 已通过本地测试，但当前没有受控 LangSmith key 运行真实 trace shape 探测，故 dataset、evaluator、experiment 和实验成功证据均未完成。

## Persistence

在 LangGraph Agent Server 环境中，server 提供 checkpoint persistence，用于 thread、interrupt 和 resume。直接 Python invoke 的单元测试使用 `InMemorySaver`。如果未来脱离 Agent Server 自托管 runtime，必须显式配置生产 checkpointer。

Desktop 的 assistant-ui ThreadList 通过官方 `unstable_threadListAdapter` 映射到 Agent Server 目录，因此 title、archive 和 `custom` metadata 可跨重启持久化。消息历史、对话上下文、checkpoint 和 interrupt/resume 仍由 `@langchain/react` stream 所持 `threadId` 对应的 Agent Server checkpoint 负责；Desktop/Tauri 不复制消息、不维护自定义 agent 状态机，也不把 thread metadata 写入 Tauri 私有 process lifecycle state。`ThreadHistoryAdapter`、time travel、branch rehydration 与多用户授权仍未实现。

当前主 Agent 的全局 memory 通过 Deep Agents `memory=["/memories/AGENTS.md"]` 启用，并由 `CompositeBackend` 将 `/memories/` 路由到 `apps/backend/agent-server/memories` 的 `FilesystemBackend(root_dir=..., virtual_mode=True)`。`apps/backend/agent-server/memories/AGENTS.md` 是单用户本地开发期的人工维护文件，所有本地 thread 共享读取同一份内容。`params/permissions` 对 `/memories/**` 配置 `FilesystemPermission(operations=["write"], mode="deny")`，按官方 read-only memory 语义允许读取但禁止 Agent 通过 `write_file` 或 `edit_file` 修改；当前不实现自动总结、静默写入或 Store-backed memory。

## Knowledge / RAG

Agent Server 的 `knowledge-graph-researcher` 是可选的只读上下文隔离能力，只在实际任务需要知识图谱证据时由主 Agent 选择。它不是所有领域事实的强制委派，也不成为全局 runtime、RFEM、HITL 或其他主任务的门禁。

该子代理只注册五个固定 `query: str` 工具：Document Hybrid 检索、默认 GraphRAG 检索、Entity neighborhood、Community Hybrid 检索和 Text-to-Cypher。前四者使用现有的 `Neo4jVector.from_existing_index(...)`；Text-to-Cypher 使用 `Neo4jGraph` 和 `GraphCypherQAChain`。所有图扩展是代码常量，运行时不会创建或修复索引、写入图数据或生成 embedding。每 run 有官方 model/tool call limit、仅 transient 的一次工具重试、180 秒 deadline guard 和结构化 `ResearchResult` 正常终态。`Neo4jGraph` 使用基础 schema；`enhanced_schema=True` 会触发 APOC 全图扫描，超出该子代理的 30 秒数据库调用预算。为避免把数据库的无关标签/关系带入模型提示，Text-to-Cypher 通过官方 `include_types` 参数固定为 Document/Chunk/Entity/Community 及 `PART_OF`、`HAS_ENTITY`、`IN_COMMUNITY`。

Chunk 的 Document/GraphRAG 已可用；当前 `entity_vector` 没有 Entity embedding，且没有 Community 数据，所以对应两个工具会以 `no_evidence` 安全返回，不阻塞其它工具。`tests/evals/knowledge_graph/` 提供脱敏的本地回归数据和 LangSmith 兼容确定性评估器；运行和告警字段见 `docs/development/knowledge-graph-observability.md`。

Desktop Host 复用 Agent Server 的标准 LangGraph stream 和 assistant-ui 官方 LangChain 适配层，在主消息流中展示通用 `task` 内联卡片。卡片以官方 `useMessages(stream, subagent)` 和 `useToolCalls` 取出已匹配子代理范围，直接渲染范围内消息与嵌套工具，因而可容忍流式暂时未配对的 tool result。它可查看子代理消息、Cypher、参数、结果、证据、分数、错误和总结；完成状态首次自动折叠，失败或取消保持展开，用户可随时重新打开。前端不执行知识检索、不建立第二连接、不定义私有事件协议。

知识图谱导入、重建、Entity embedding 写入、Community/GDS pipeline、index 生命周期、独立知识管理界面和自动告警投递仍未实现，需要单独设计。RFEM 等外部软件继续通过 MCP/HITL。

## Smoke 边界

`scripts/smoke-mainline-local.ps1` 当前覆盖 Agent Server pytest、desktop React tests/build、Tauri cargo test/check 和旧主线扫描。RFEM MCP server package 测试需单独运行 `apps\backend\mcp-providers\dlubal-rfem` 下的 pytest；真实 RFEM E2E 需要有 RFEM 6 本机环境和人工证据。

## 验证入口

以下 2026-07-04 thread-list adapter 验证是历史记录；该 adapter 已被 2026-07-30 的 [ADR 0001](../adr/0001-official-assistant-ui-langchain-agent-server-stack.md) 废止，不再代表当前运行路径：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- langGraphThreadListAdapter RuntimeProvider
# 2 test files, 7 tests passed

npm test
# 24 test files, 63 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

2026-07-04 desktop first-turn thread adoption 修复已执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- langGraphThreadListAdapter RuntimeProvider
# 2 test files, 9 tests passed

npm test
# 24 test files, 65 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

### Desktop 历史会话管理（2026-07-18）

以下是当时基于远端 catalog fixture 的历史验收记录。2026-07-31 起当前运行路径已通过官方 `unstable_threadListAdapter` 恢复 Agent Server 目录；下列数字与视觉取证仍仅代表当时的 fixture，不是当前真实 Agent Server CRUD 验收：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test
# 42 test files, 135 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings
```

- 自动化覆盖 `state_updated_at` 排序、未读 metadata 合并与清除、20 条分页、重命名/删除对话框、当前项移除后的新会话导航、设置内归档页与本地时间；
- Playwright 在 1440×900 浅色、1440×900 深色和 620×800 深色下检查了设置与归档空状态。使用临时本地 thread catalog fixture 检查了 20 条首显、“展开显示”、未读蓝点/悬停菜单、菜单项目和重命名浮窗；该 fixture 不写入 LangGraph、Tauri 或 Agent Server；
- 视觉检查中发现“展开显示”会被固定设置区遮挡，已将历史区域改为弹性可滚动列后复验可点击并展示第 21–25 条；
- 本地真实 Agent Server 未启动时浏览器对 `127.0.0.1:2024/threads/search` 的拒绝连接是预览环境限制，不影响上述 fixture 或自动化验证。

常用完整验证入口：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo test
cargo check
```

2026-07-07 RFEM MCP visibility 控制面快照变更已执行：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 55 passed, 100 existing introspection deprecation warnings

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_middleware.py -q
# 11 passed

cd D:\AI\Opendesign\apps\desktop
npm test
# 25 test files, 67 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check
# passed

cargo test
# blocked in tests\mcp_command_tests.rs process startup with STATUS_ENTRYPOINT_NOT_FOUND after earlier test binaries passed; no Rust assertion failure was reported.
```

2026-07-07 legacy Desktop MCP config write path removal 已执行：

```powershell
cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check --tests
# passed

cargo test --test mcp_server_runtime_tests start_does_not_write_desktop_mcp_config_file -- --nocapture
# blocked at test binary startup with STATUS_ENTRYPOINT_NOT_FOUND after compilation; no Rust assertion failure was reported.

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_agent_export.py tests/agent/test_runtime_mcp_middleware.py -q
# 13 passed

cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 55 passed, 100 existing deprecation warnings

cd D:\AI\Opendesign\apps\desktop
npm test
# 25 files / 67 tests passed

npm run build
# passed with existing Vite chunk-size warnings

cd D:\AI\Opendesign
graphify update .
# passed
```

2026-07-07 Agent Server retry middleware 变更已执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_params.py tests/agent/test_models.py tests/agent/test_runtime_mcp_middleware.py -q
# 34 passed

uv run python -m pytest -q
# 73 passed
```

2026-07-07 RFEM MCP local HTTP proxy bypass 变更已执行：

```powershell
cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest tests/agent/test_runtime_mcp_middleware.py tests/agent/test_mcp.py -q
# 14 passed

# With a temporary dlubal-rfem MCP server on 127.0.0.1:8766,
# MultiServerMCPClient + local no-proxy httpx factory returned:
# health_check, run_rfem_script, inspect_rfem_api
```

2026-07-08 MCP provider 目录迁移到 `apps/backend/mcp-providers` 已执行：

```powershell
cd D:\AI\Opendesign\apps\backend\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 70 passed, 100 existing introspection deprecation warnings

cd D:\AI\Opendesign\apps\desktop\src-tauri
cargo check
# passed

cargo test --test rfem_runtime_tests
# 14 passed
```

2026-07-09 LangGraph HITL approval 接线修复已执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test -- tool-fallback.test.tsx LangChainInterruptPanel.test.tsx
# 2 test files, 12 tests passed

npm test
# 25 test files, 73 tests passed

npm run build
# passed; Vite emitted existing large chunk warnings

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_runtime_mcp_middleware.py
# 19 passed

uv run python -m pytest -q
# 97 passed
```

2026-07-10 LangGraph HITL checkpoint 恢复与确认 UI 修复已执行：

```powershell
cd D:\AI\Opendesign\apps\desktop
npm test
# 25 test files, 75 tests passed

npm run build
# passed; Vite emitted existing chunk-size warnings

cd D:\AI\Opendesign\apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_runtime_mcp_middleware.py
# 19 passed
```

## 2026-07 RFEM MCP hardening status

已完成的 RFEM provider 采用 private one-shot worker：provider 主进程只负责 validator gate、single-flight、deadline、bounded pipe collection 和 MCP adapter；用户 Python 不在 provider 主进程执行。AST 是 guardrail，不是完整 sandbox；worker 也不是 OS sandbox。Tauri 只持有 provider 外层 process tree/control token，Agent Server 仍只读官方 loopback MCP config，不读 token、worker PID 或 lifecycle metadata。真实 RFEM E2E 与 Windows descendant cleanup 的运行级证据仍分别需要实际 RFEM 环境和可启动 Rust integration binary。
