# Desktop Host

Desktop Host 是 OpenDesign 的 Windows 桌面宿主。它包含 assistant-ui 会话界面和 Tauri 本地 MCP 生命周期控制面，但 Agent 推理和工具执行归 Agent Server。

## Implemented Assistant Runtime

- `TaskRuntimeProvider` 只建立一次 `useStreamRuntime({ apiUrl, assistantId, unstable_threadListAdapter })`。它是唯一创建 LangGraph SDK `Client` 与 `RemoteThreadListAdapter` 的 Desktop Host 组件；没有 Assistant Cloud、外层 `useRemoteThreadListRuntime()`、History Adapter、第二个 runtime 或浏览器侧消息数据库。
- adapter 只管理 Agent Server thread metadata：`Client.threads.search/create/get/update/delete`。所有现有 Agent Server threads 都显示为用户可见“任务”；`thread_id` 同时是 `remoteId` 和 `externalId`。标题和归档状态写入 `opendesign_title` / `opendesign_archived`，删除调用 `threads.delete()`；消息、Run、checkpoint 和 interrupt/resume 不复制到前端。
- 新建任务不预创建 server thread。首次 Enter/发送先初始化当前 assistant-ui item，确认响应式 `externalId` 等于初始化返回的 server ID 后才调用 composer send。并发入口共享初始化请求，失败保留输入并给出可重试错误。前端不生成 UUID，也不让临时 local ID 穿过 Agent Server/Tauri 边界。
- `components/assistant-ui/` 只保留通用 primitives 和 Streamdown text renderer；任务提交协调放在 `features/tasks/`，不让共享 chat 组件依赖任务业务或 Agent Server。

## Not implemented by the current `src/` task foundation

- 模型选择、MCP 管理、插件、设置、todos/子代理显示、完整 HITL controls、branch/time-travel 和真实 Agent Server browser E2E fixture。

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
用户可见的全部 Agent Server thread 目录。`RemoteThreadListAdapter` 将 `thread_id` 映射为 assistant-ui 的 remote/external ID，并将标题与归档状态写入该 thread metadata；任务选择后的 graph state、消息和 run stream 仍由 `@langchain/react` / Agent Server 处理。
_Avoid_: Message store、checkpoint store、chat database、第二个 runtime

**Run State Display**:
Agent run 的可见状态，包括 streamed messages、reasoning、tool-call groups、interrupts 和 Deep Agents todos。
_Avoid_: Agent state machine、本地 planner

**Run Status Panel**:
chat surface 右侧的 renderer-only 状态栏。开关由 `AssistantShell` 放在 chat 主页面 Thread 区域右上角，而非 `WindowTitleBar`；打开时按钮随 Thread 的右边缘移动。当前只包含直接投影 Deep Agents `todos` 的 `Progress` 模块；整栏和模块折叠状态不属于 Agent state、thread metadata、runtime context、Tauri process state 或 MCP config。Working folders、Context、Sources 和 Usage 仍未实现。

**Model Selection**:
为一次 run 选择后端 allowlist model 及相关 runtime context 字段的 UI 偏好。
_Avoid_: Provider router、frontend model client

**HITL Resume**:
interrupt 后提交回 LangGraph 的用户决定 payload。Approval Dock 只提交 `approve` / `reject`；多个 interrupt/action 由一次 `Command(resume, update?)` + `multitaskStrategy: "reject"` 恢复。
_Avoid_: 直接工具执行、本地 approval bypass

**MCP Server Lifecycle**:
第一方或未来配置的 MCP server 的本地进程生命周期，包括 install、start、stop、health、port、process 和 visible-tool state。
_Avoid_: Agent tool discovery、LangChain tool execution

**Visible Tool State**:
Desktop Host 通过 provider visibility route 选择展示或隐藏的 server-level MCP tools 集合。
_Avoid_: Per-session authorization、model policy、tool schema

**Approval Dock**:
Composer 上方唯一的 LangGraph 工具审批入口；它展示后端 state/evaluation，并写入 Store scope 或提交官方 Resume，不能执行工具或创建本地 Agent 状态机。
_Avoid_: Tool executor、ToolFallback 内审批、`respondAll` 兼容路径

## Boundary Rules

- React frontend 不执行模型工具，不把浏览器侧工具注册进模型上下文，也不维护自定义 Agent 状态机。
- Tauri 层不执行推理、不组装 Deep Agents、不调用模型，也不拥有 MCP tool schema。
- 当前基础层不写 `runConfig.custom`，不提供模型、审批、连接器或工具策略 UI；将来接入时必须仍由 Agent Server 作最终执行和授权边界。
- 任务目录只调用 adapter 暴露的 `Client.threads` 元数据操作。assistant-ui runtime 和 `@langchain/react` 负责选中任务的 run/stream；React 不直接请求 Commands/stream endpoints，不执行工具，也不复制 Agent state。
- 软件模型、当前选择和未保存状态是 Provider live state；UI 不得制造假 `active_document` 或类似上下文。
- Desktop Host 可以为本地控制面写入 MCP lifecycle/config 产物，但 Agent Server 不得把 Desktop Host 私有进程状态当作 Agent 工具来源。
- 涉及 model selection、thread metadata、MCP lifecycle state 或 HITL controls 的用户可见改动，必须与当前架构文档保持一致。
- 线程菜单与设置内归档页只能调用 assistant-ui thread item runtime；`custom.is_unread` 的更新必须合并已有模型/Web Search 字段。归档或删除当前 thread 后的切换由官方 item runtime 负责；`AppNavigation` 不保存或清理 thread ID。
- 不得从 `write_todos` tool-call 参数重建任务进度，也不得让任务状态栏执行工具、管理 Run 或持久化第二份 Todo；只能通过 `@assistant-ui/react-langchain` 的 `useLangChainState("todos", [])` 展示官方 graph state。

## RFEM MCP control-plane status

- Tauri 在实际 provider spawn 时生成并私有保存 control token，仅为 visibility custom route 发送 bearer header；token 不写入 UI snapshot、`.mcp.json` 或 Agent Server config。
- Tauri 持有 provider 外层 process tree 的 Job Object guard；它不管理 provider 内 worker PID、MCP schema 或 tool execution。
- 已完成代码级验证覆盖 token redaction、Bearer request 和 compile；Windows descendant E2E 仍须在可启动 `mcp_server_runtime_tests` 的环境中补证据。
