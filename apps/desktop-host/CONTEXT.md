# Desktop Host

Desktop Host 是 OpenDesign 的 Windows 桌面宿主。它包含 assistant-ui 会话界面和 Tauri 本地 MCP 生命周期控制面，但 Agent 推理和工具执行归 Agent Server。

## Implemented Assistant Runtime

- Desktop Host 继续只建立一个 `@assistant-ui/react-langchain` `useStreamRuntime` 连接，并以 `defineToolkit` 注册通用后端 `task` Tool UI。该 UI 使用 `useLangChainSubagents`、`useLangChainStream`、`useMessages`、`useToolCalls`、`convertLangChainBaseMessage` 和 `ReadonlyThreadProvider` 呈现内联完整子代理卡片，不增加第二条流、自定义事件协议、全局侧栏或前端 Agent 状态机。
- 子代理运行时保持展开，完成后首次自动折叠，失败或取消保持展开；嵌套工具成功后首次自动折叠，运行或失败保持展开。自动动作只发生在状态首次转换时，随后尊重用户手动展开或折叠。

## Language

**Desktop Host**:
Windows 桌面应用边界，由 React assistant-ui renderer 和 Tauri backend 组成。它表达用户意图、展示运行状态，并控制本地 MCP server 生命周期。
_Avoid_: Web app、后端、Agent runtime

**assistant-ui Conversation Surface**:
renderer 侧交互界面，负责 threads、messages、composer input、reasoning、tool-call display、todos、model selection 和 HITL resume controls。
_Avoid_: Tool executor、workflow engine、自定义 Agent UI runtime

**Tauri MCP Control Plane**:
Tauri 侧本地控制面，负责安装、启动、停止、健康检查、监督本地 MCP server 进程，并向 UI 暴露状态。
_Avoid_: Agent orchestrator、model backend、MCP tool schema owner

**Thread Catalog**:
用户可见的 LangGraph-backed conversation thread 列表及其 metadata，例如 title、archive state、`custom.is_unread` 和 UI custom metadata。普通/归档列表只使用 assistant-ui Thread Catalog；各自首显 20 条并按需调用 catalog 分页，不复制消息或 checkpoint。
_Avoid_: Message store、checkpoint store、chat database

**Run State Display**:
Agent run 的可见状态，包括 streamed messages、reasoning、tool-call groups、interrupts 和 Deep Agents todos。
_Avoid_: Agent state machine、本地 planner

**Run Status Panel**:
chat surface 右侧的 renderer-only 状态栏。开关由 `AssistantShell` 放在 chat 主页面 Thread 区域右上角，而非 `WindowTitleBar`；打开时按钮随 Thread 的右边缘移动。当前只包含直接投影 Deep Agents `todos` 的 `Progress` 模块；整栏和模块折叠状态不属于 Agent state、thread metadata、runtime context、Tauri process state 或 MCP config。Working folders、Context、Sources 和 Usage 仍未实现。

**Model Selection**:
为一次 run 选择后端 allowlist model 及相关 runtime context 字段的 UI 偏好。
_Avoid_: Provider router、frontend model client

**HITL Resume**:
interrupt 后提交回 LangGraph 的用户决定 payload，例如 approve、edit、reject 或 respond。
_Avoid_: 直接工具执行、本地 approval bypass

**MCP Server Lifecycle**:
第一方或未来配置的 MCP server 的本地进程生命周期，包括 install、start、stop、health、port、process 和 visible-tool state。
_Avoid_: Agent tool discovery、LangChain tool execution

**Visible Tool State**:
Desktop Host 通过 provider visibility route 选择展示或隐藏的 server-level MCP tools 集合。
_Avoid_: Per-session authorization、model policy、tool schema

## Boundary Rules

- React frontend 不执行模型工具，不把浏览器侧工具注册进模型上下文，也不维护自定义 Agent 状态机。
- Tauri 层不执行推理、不组装 Deep Agents、不调用模型，也不拥有 MCP tool schema。
- Desktop 只在新消息开始时向 `runConfig.custom` 传递 `model`、`reasoning_effort`、`web_search_enabled` 和操作系统给出的可选 IANA `user_time_zone`；不传具体当前时间、Locale、位置、活动文档、工程项目、选择摘要、Provider lifecycle 或 feature flags。
- `thread.runStart` 冻结当次运行配置，HITL Resume 使用同一快照；等待期间改变 UI 选择只影响下一次新消息。Desktop 不自行生成用户本地时间，后端官方 middleware 在每次 model call 生成它。
- 软件模型、当前选择和未保存状态是 Provider live state；UI 不得制造假 `active_document` 或类似上下文。
- Desktop Host 可以为本地控制面写入 MCP lifecycle/config 产物，但 Agent Server 不得把 Desktop Host 私有进程状态当作 Agent 工具来源。
- 涉及 model selection、thread metadata、MCP lifecycle state 或 HITL controls 的用户可见改动，必须与当前架构文档保持一致。
- 线程菜单与设置内归档页只能调用 assistant-ui thread item runtime；`custom.is_unread` 的更新必须合并已有模型/Web Search 字段。归档或删除当前 thread 后，renderer 切换到新会话并清除 `AppNavigation` 中的旧 id。
- 不得从 `write_todos` tool-call 参数重建任务进度，也不得让任务状态栏执行工具、管理 Run 或持久化第二份 Todo；只能通过 `@assistant-ui/react-langchain` 的 `useLangChainState("todos", [])` 展示官方 graph state。

## RFEM MCP control-plane status

- Tauri 在实际 provider spawn 时生成并私有保存 control token，仅为 visibility custom route 发送 bearer header；token 不写入 UI snapshot、`.mcp.json` 或 Agent Server config。
- Tauri 持有 provider 外层 process tree 的 Job Object guard；它不管理 provider 内 worker PID、MCP schema 或 tool execution。
- 已完成代码级验证覆盖 token redaction、Bearer request 和 compile；Windows descendant E2E 仍须在可启动 `mcp_server_runtime_tests` 的环境中补证据。
