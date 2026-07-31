# OpenDesign 当前架构

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-07-30
Scope: Desktop Host, Agent Server, MCP servers, assistant-ui

本文档记录当前主线事实。系统收敛为四层：assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层。

## Knowledge-graph researcher

- Agent Server 已实现同步 `knowledge-graph-researcher`：实时发现 Neo4j schema/index，使用已有 index 的 `Neo4jVector` 和受保护的 `GraphCypherQAChain` Text2Cypher。它仅补充已索引的领域事实，不处理问候、一般产品问题或 connector/application/model/device 的实时状态。三个工具的结果均为有界 JSON evidence envelope；配置缺失与无效请求以不泄露连接细节的安全状态返回，Cypher 只读检查和只读 driver routing 同时生效。Neo4j 是内部只读资源，不是 MCP provider。
- Desktop Host 通过现有 `@assistant-ui/react-langchain` runtime 识别标准 `task` tool call 与匹配的 `SubagentDiscoverySnapshot.id`，以内联卡片展示任务、消息、工具、Cypher、参数、结果、证据、分数、错误和总结。卡片直接渲染范围内 LangChain 消息，因此流式暂时未配对的工具结果不会中断 UI；它不维护第二连接或私有子代理协议。

## 当前完成度

已在代码中落地：

- `apps/agent-server/langgraph.json` 导出已编译的 `agent`，入口为 `./app/agent/agent.py:agent`。
- `app.agent.agent` 在模块加载时读取 model settings，同步调用 `app.agent.params.assemble_agent_params(...)` 和一次 `create_deep_agent(...)`；同一 Agent Server 进程复用该图，Agent Server 仍为每个 run 注入 checkpoint/store/lifecycle。Runtime Context 模型选择仍发生在每次 model call，runtime MCP discovery 仍从 `apps/agent-server/.mcp.json` 和 run-scoped middleware registry 按 run 执行。
- `apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包：`assembly.py` 是唯一 kwargs 汇总点，`coverage.py` 记录官方完整参数签名、当前传入项、明确不传项和原因；根目录只保留官方 18 个参数目录，不是新的配置框架、运行时、连接器系统或领域包系统。
- Agent Server 已实现严格 Runtime Context schema（`model`、`reasoning_effort`、`web_search_enabled`、可选 IANA `user_time_zone`、可选 `approval_mode`）、OpenAI reasoning effort 白名单、每次主 Agent model call 刷新的瞬时用户本地时间 middleware、官方 `ModelRetryMiddleware` transient model retry、仅覆盖 `web_search` 的官方 `ToolRetryMiddleware`、每 run 一个 `task` 的官方 `ToolCallLimitMiddleware`、24 次 model call 后结束 stream 的官方 `ModelCallLimitMiddleware`、native read-only context tools、runtime MCP config loader 和 discovery/execution registry、adapter 生成的 MCP tool prefix 与同名冲突失败，以及 `params/middleware/approval/` 内部深模块的 Claude 对齐审批策略。审批 middleware 贡献自己的 State，使用 Agent Server runtime Store 保存默认模式和每连接器工具策略，以独立 `deepseek-v4-flash` reviewer 归并 Auto 判断，并为每批 `human_required` 调用创建新的官方 `HumanInTheLoopMiddleware`；最终 tool-call gate 再次核验 policy、identity 和 human resolution。没有静态 `interrupt_on` 文件审批策略，也没有 `context-researcher` 或强制知识图谱委派。runtime MCP config loader 在 discovery 路径使用 async snapshot，并把本地 `.mcp.json` 文件系统读取放到线程中执行。当前主 Agent 不传 `response_format`，不产出 `structured_response`。
- Agent Server 已落地首个领域 Deep Agents skill `apps/agent-server/skills/rfem-timber-engineering/SKILL.md`，并通过四个 `references/*.md` 渐进披露任务契约、Neo4j 规范证据门槛、RFEM 分阶段执行和 Timber Design 结果验证。该 skill 不注册工具、不复制 RFEM schema，也不改变现有 MCP/HITL runtime。
- Desktop renderer 已按 react-langchain 官方默认方式使用一次 `useStreamRuntime({ apiUrl: "http://127.0.0.1:2024", assistantId: "agent" })`，并实现 Model Selector、`Manual / Auto / Skip` Composer 模式、Streamdown 文本、reasoning、ToolGroup / 无动作 ToolFallback、Approval Dock 和 Deep Agents `todos` 展示。Dock 在 Composer 上方逐项呈现 `Deny / Allow once / Allow for this task / Allow for all tasks`；最后一项决定后一次提交完整 `Command.resume`，任务授权与 resume 在同一 Command update 中，且使用 `multitaskStrategy: "reject"`。Agent Server thread identity 只来自 `useLangChainStream().threadId`，导航和 assistant-ui 本地 thread ID 不参与后端请求。
- Deep Agents `todos` 已通过 Cowork 式右侧任务状态栏展示：`Progress` 是首个独立可折叠模块，整栏以 `320px` 推动 Thread、在 chat workspace 进入 `<920px` 时按边沿自动折叠。开关由 `AssistantShell` 放在 chat 主页面 Thread 区域右上角，而非 `WindowTitleBar`，并随 Thread 右边缘移动。未收到 todo 的运行 fallback 显示“任务正在执行”，assistant indicator 显示“助手正在处理”，两者均不伪装成连接或创建计划；该 renderer-only UI 不复制 Todo state，也不改变 Run 或 checkpoint。Working folders、Context、Sources、Usage、Todo 编辑、宽度拖拽、overlay 和跨重启 UI 持久化仍未实现。
- Desktop 主消息的 reasoning 使用官方 `MessagePrimitive.GroupedParts` 组合，并在 `ReasoningRoot` 显式选择 `ghost` 视觉变体；它继续由 `streaming={running}` 驱动运行时自动展开、结束时自动折叠，且首次用户手动切换优先。该呈现选择不进入 LangGraph runtime、thread metadata、Agent Server 或 MCP 协议。
- Desktop 当前 renderer session 内的任务列表以 20 条递增展示。`thread.custom.is_unread` 仅用于当前 UI 的手动未读标记，更新时保留模型/Web Search custom 字段；普通列表和设置内“已归档任务”都复用 assistant-ui Thread/ThreadList primitives 与 thread item runtime，不建立前端消息/Agent/Tauri 状态。重命名、归档、取消归档和删除只作用于当前默认 runtime 的 session catalog；当前项移除后的切换由官方 item runtime 负责。
- Desktop renderer 的 User/Assistant 消息 Footer 使用 `MessagePrimitive.Root` 内的官方 `ActionBarPrimitive` 与 `BranchPickerPrimitive`：Assistant 直接显示复制、重新生成、导出 Markdown，User 直接显示复制、编辑，ActionBar 位于 BranchPicker 前。动作状态和可用性由 primitive/runtime 管理；`hideWhenSingleBranch` 隐藏单分支 picker，运行中 ActionBar 隐藏而真实多分支 picker 保持显示且切换按钮禁用。Desktop 不维护自定义消息动作或分支状态。
- Desktop renderer 不传 `unstable_threadListAdapter`、`create` / `delete`、`cloud` 或导航用 `onThreadIdChange`。新建任务使用 `ThreadListPrimitive.New`，历史选择使用 `ThreadListItemPrimitive.Trigger`；`@langchain/react` stream 在首发时创建并持有 Agent Server `threadId`。`AppNavigation` 只管理 `chat` / `plugins` surface，不保存或恢复 thread ID。详见 [ADR 0001](adr/0001-official-assistant-ui-langchain-agent-server-stack.md)。
- Tauri Desktop Host 已作为本地 MCP server lifecycle 控制面，负责 RFEM MCP adapter 的 install/start/stop/health、端口、进程监督、stdout/stderr/lifecycle 日志采集和 FastMCP server-level visibility 切换。连接器页把每个原生工具显示为 `始终允许 / 询问 / 阻止`：策略保存在 Agent Server Store，Tauri 只执行由 Desktop 编排的 boolean visibility（`block -> false`，其余 -> `true`），不保存审批 mode、grant、reviewer 结果或 decision。
- 第一方 RFEM MCP server 已迁到 `apps/mcp-providers/dlubal-rfem` 的 `dlubal_rfem_mcp` 包，使用包内入口 `python -m dlubal_rfem_mcp` 启动 FastMCP HTTP `/mcp`，并暴露官方最小闭环 3 个 tools：`health_check`、`inspect_rfem_api`、`run_rfem_script`；tools 带有 FastMCP annotations/tags，并提供本地 `/opendesign/visibility/tools` custom route。该 route 是 Desktop/Tauri 控制面快照，返回 provider 全量工具及 `enabled` 状态；实际 Agent 可见工具仍以 MCP `tools/list` 当前返回值为准。旧对象 CRUD / Pydantic schema tools 已移除，不是已完成能力。

仍是预留或未完成：

- 除 RFEM 木结构工程外，更多产品/领域 Deep Agents skills 尚未落地。
- 结构化 artifact 输出当前未启用；主 Agent 不产出 `structured_response`。
- Knowledge/RAG 目前只有 `search_project_knowledge` 占位 tool，没有 vector store、retriever index 或 grounding eval。
- Desktop/UI 用户自管理任意 MCP server、remote MCP endpoints 和 per-session FastMCP visibility 尚未落地；当前 Agent Server 只支持人工维护的本地 loopback `http` / `sse` MCP 连接配置。
- 真实 RFEM E2E 尚未在本工作区完成；自动化测试可覆盖 mock 和 FastMCP app，但不能替代真实 RFEM 工具链验收。
- 完整的 RFEM HITL Resume 后模型/对象前置条件验证尚未实现；通用 `run_rfem_script(code)` 不能描述为已独立验证目标或前置条件。
- react-langchain 官方默认模式下，assistant-ui ThreadList 只保证当前 renderer session；应用重启后枚举/恢复 Agent Server 历史任务、远端 title/archive/delete 和跨重启 branch rehydration 尚未完成。Agent Server 已运行 thread 的 checkpoint 仍存在，但当前 UI 没有持久目录重新进入它们。
- 第二个真实工程软件 Provider、真实跨软件 E2E、Knowledge/RAG 产品化、StoreBackend/自动长期记忆与用户自管理 MCP 均未完成。双 Provider 合成 FastMCP 测试不是上述产品能力。
- LangSmith tracing 默认关闭且隐藏 I/O/metadata；受控 trace shape 因缺少 `LANGSMITH_API_KEY` 尚未运行，因此 dataset、evaluator、experiment 仍未完成。
- `apps/mcp-providers/dlubal-rfem` 当前没有 package-level `.python-version`；Python 3.12.10 由 `scripts/sync-python-environments.ps1` 创建 `.venv` 时强制。

## 四层边界

```mermaid
flowchart LR
    UI["assistant-ui Conversation Surface"]
    Tauri["Tauri MCP Control Plane"]
    Agent["LangGraph Agent Server"]
    Deep["Deep Agents Mainline"]
    MCP["Local MCP Servers"]

    UI -->|"messages / resume"| Agent
    UI -->|"local lifecycle commands"| Tauri
    UI -->|"visible tools"| Tauri
    Tauri -->|"lifecycle / visibility route"| MCP
    Agent -->|"create_deep_agent parameters"| Deep
    Deep -->|"native LangChain tools / runtime MCP discovery"| MCP
```

- assistant-ui 负责 Thread、Composer、消息渲染、model context、todos、Approval Dock 和 HITL resume；它不执行工具或判定最终 policy。
- Tauri 负责本地 MCP server 的 install/start/stop/health、端口、进程、运行日志和 FastMCP server-level visible tool 控制。
- Agent Server 负责 Deep Agents mainline 装配、model allowlist、runtime context、native tools、runtime MCP config/registry、Store-backed HITL policy、最终 tool gate、artifact schema、trace 和 eval。
- MCP server 暴露实际工具；`dlubal-rfem` 是显式启用的外部 MCP provider。

## 持久状态

聊天 graph thread 的消息历史、interrupt/resume 和 graph state 由 LangGraph Agent Server checkpoint persistence 负责。Desktop renderer 不维护远端 thread catalog 映射；`@langchain/react` stream 在首次 submit 时创建并持有 canonical `threadId`，后续 stream、approval 和 interrupt/resume 的 thread-scoped 请求只使用该 ID。assistant-ui 的列表、title、archive 与 `thread.custom` 当前属于 renderer-session 状态，不等同于 Agent Server 持久 metadata。

Desktop Host 的本地 MCP lifecycle 状态、运行日志和进程 metadata 只属于 Tauri 私有 runtime state。它们不作为 Agent Server 工具来源；Agent Server 不接受 MCP endpoint 的环境变量覆盖，也不从 Desktop Host 私有 runtime state 读取 command、cwd、env、port、process id 或运行日志。Agent Server 只读取 `apps/agent-server/.mcp.json` 中声明的本地 loopback MCP 连接配置。

## Context 边界

Desktop 在新 Run 把模型、reasoning effort、显式 web-search 开关、操作系统 IANA 时区和可选 `approval_mode` 写入 `runConfig.custom`；`thread.runStart` 冻结当次配置，HITL Resume 重用它。时区不是 Locale 或位置，缺失时不猜测。专用 middleware 每次主 Agent model call 按服务器时钟计算用户本地时间；该瞬时文本不持久化到 Message、Checkpoint、State、Memory、Store 或 trace metadata。

工程软件的活动模型、对象选择、未保存状态和 Provider 生命周期属于 live external state，只能由对应 MCP Provider 查询。Desktop 不制造 `active_document`、`selection_summary` 或类似假 UI 上下文。StateBackend 普通虚拟路径只保存 Agent 内部工作记录，不等于用户磁盘或工程工作区；`/skills/**` 和 `/memories/**` 继续禁止 Agent 写入。

## 当前工具来源

- Native LangChain tools：`tools=` 参数 owner 是 `apps/agent-server/app/agent/params/tools/`，当前包含 context status、知识库占位 retriever 和需要 `TAVILY_API_KEY` 的 `web_search`。
- Runtime MCP tools：`apps/agent-server/.mcp.json` 声明 Agent Server 可连接的本地 MCP server；`apps/agent-server/app/agent/params/middleware/runtime_mcp.py` 通过 `langchain-mcp-adapters` 在 runtime model call 中注入当前 MCP `tools/list` 可见工具，并在 runtime tool call 中只处理 run-scoped registry 内的 MCP tools。adapter 用 `<provider>_<tool>` 生成身份；任何与 native/Deep Agents tool 或另一 Provider 的同名冲突均明确失败。FastMCP visibility 是阻止策略的过程级暴露面；Agent Server Store policy 和最终 gate 才是工具级安全事实源。
- Deep Agents skills：只用于 `SKILL.md` 指令和渐进披露，不是 callable tools；内置磁盘入口是 `apps/agent-server/skills/<skill-name>/SKILL.md`，在 Deep Agents 中挂载为 `/skills/`，并禁止 agent 写入 `/skills/**`。
- Deep Agents memory：当前主 Agent 通过 `memory=["/memories/AGENTS.md"]` 读取 `apps/agent-server/memories/AGENTS.md`；该文件由本地用户人工维护，挂载为 `/memories/AGENTS.md`，并通过 filesystem permissions 禁止 agent 写入 `/memories/**`。

Frontend 不注册浏览器侧模型工具 runner，也不把本地 UI 状态直接写进模型上下文；工具策略 UI 通过 LangGraph Store API 读写 approval policy，再请求 Tauri 执行生命周期/visibility/log commands。FastMCP provider 全量控制面快照和 `enabled` 状态用于同步策略到新进程，不是独立的工具注册表或审批事实源。

## 验证入口

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check
```

2026-07-20 已验证 Agent Server 运行收束保护：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_execution_limits.py -q
# 2 passed

uv run python -m pytest tests/agent/test_params.py tests/agent/test_agent_canary.py -q
# 13 passed

uv run python -m pytest tests/agent/test_knowledge_graph_researcher_contract.py -q
# 2 passed

uv run python -m pytest tests/agent/test_subagent_stream.py -q
# 1 passed

uv run python -m pytest -q
# 246 passed, 1 skipped
```

2026-07-07 已验证 legacy Desktop MCP config write path removal：`cargo check --tests` 通过；新增 Rust 回归测试已编译，但本机 test binary 启动阶段仍以 `STATUS_ENTRYPOINT_NOT_FOUND` 阻塞，未报告 Rust assertion failure。相关 Agent Server focused pytest、RFEM MCP pytest、desktop Vitest、desktop build 和 `graphify update .` 已通过。

2026-07-07 已验证 Agent Server retry middleware 变更：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_params.py tests/agent/test_models.py tests/agent/test_runtime_mcp_middleware.py -q
# 34 passed

uv run python -m pytest -q
# 73 passed
```

2026-07-08 已验证 MCP provider 目录迁移到 `apps/mcp-providers`：

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
# 70 passed, 100 existing introspection deprecation warnings

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo check
# passed

cargo test --test rfem_runtime_tests
# 14 passed
```

## RFEM MCP hardening status (2026-07-14)

- 已完成：provider one-shot worker、bounded output/deadline/reap、structured ToolResult/ToolError、precise health、token-protected visibility route、version-keyed introspection cache。
- 已完成：Tauri 私有 control token 与 Windows Job Object code path；Agent Server config/HITL boundary regression。
- 未完成：真实 RFEM 6 E2E、worker CPU/memory quota、RFEM rollback/calculation cancellation。AST validator/worker/Job Object 均不是完整恶意代码 sandbox。
- 验证限制：当前机器的 `mcp_server_runtime_tests` binary 在测试执行前出现 `STATUS_ENTRYPOINT_NOT_FOUND`；不得把 descendant cleanup E2E 标为已验证。
