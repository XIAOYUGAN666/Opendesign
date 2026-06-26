# LangChain OSS Agent Mainline Design

日期：2026-06-26  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`packages/tool-contracts`、`docs/architecture`

## 1. 结论

主线不再定义为“Prompt 层、Context 层、Harness 层、Loop 层”四个物理模块，也不再定义为 `software_*`、`workspace_file`、RFEM、木结构或任何单一业务 workflow。

正确方向是：

```txt
通用生产 Agent 主线
  = Deep Agents agent harness
  + LangGraph production runtime
  + LangChain primitives
  + create_deep_agent 官方参数配置
```

四个 AI 工程支柱仍然必须满足，但它们是生产主线的工程关注点和验收维度，不是必须硬拆出来的四个目录：

- Prompt Engineering：任务是否被准确表达。
- Context Engineering：模型是否看到正确信息。
- Harness Engineering：模型是否能安全可靠地行动。
- Loop Engineering：系统是否能在反馈中收敛。

LangChain 开源栈已经提供这些能力的主体构建块。Opendesign 应该组合、配置和扩展这些构建块，而不是重新实现一套 agent loop、subagent 调度、HITL、checkpoint、memory、filesystem 或工具调用循环。

## 2. 官方构建块定位

基于 LangChain 官方文档，主线采用以下分工：

| 需求 | LangChain 开源栈构建块 | 在 Opendesign 中的职责 |
| --- | --- | --- |
| 可运行 agent harness | `deepagents.create_deep_agent` | 顶层生产 agent 主线，承接长任务、规划、工具、子智能体、文件系统、记忆和 HITL。 |
| 模型、prompt、tools、middleware | LangChain `create_agent` / tools / middleware / structured output | 提供模型调用、工具定义、结构化输出、动态提示词和中间件能力。 |
| 长任务运行时 | LangGraph | 提供 durable execution、streaming、checkpoint、thread state、HITL interrupt/resume、persistence。 |
| 澄清问题和人工介入 | LangGraph `interrupt()` / Deep Agents HITL | 主动向用户提问、等待审批、恢复执行；依赖 checkpointer 和同一个 `thread_id`。 |
| 上下文和领域知识 | Deep Agents skills、runtime context、filesystem backend、memory；LangChain retrieval | 通过渐进披露、检索、虚拟文件系统和长期记忆管理上下文。 |
| MCP 工具接入 | `langchain-mcp-adapters` + Deep Agents tools | 从 MCP server 加载工具后传入 `create_deep_agent`，不为每个工具重写接入层。 |
| 运行上下文驱动配置 | Deep Agents dynamic skill lists、namespaced skills、`context_schema`、`CompositeBackend` | 根据显式 user role、tenant、project、request type 构造官方参数，不做自研选择器。 |
| 观察、评估、追踪 | LangGraph event stream；可选 LangSmith | 主线先保留开源运行事件和日志接口；LangSmith 可作为可选观测/eval 平台。 |

因此，本项目的职责不是发明“新四层框架”，而是定义：

- 如何把用户、项目、租户、请求类型这些显式运行上下文映射为 `create_deep_agent` 官方参数；
- 如何用 Deep Agents dynamic skill lists、namespaced skills、`CompositeBackend`、`context_schema` 控制 skills/tools/subagents/backend/store 的可见性；
- 如何把 LangChain retrievers、LangChain tools、MCP adapter tools、subagents、artifact schemas、eval cases 接入这些官方参数；
- 如何设置权限、审批、运行预算、输出协议和日志；
- 如何让 UI/Agent Server 驱动 LangGraph interrupt/resume。

## 3. 不变的四个工程支柱

四个支柱必须覆盖，但不等于四个固定层级。

### 3.1 Prompt Engineering

Prompt Engineering 在主线中的对象是：

- system prompt；
- `system_prompt` / skills / tool descriptions / response schema；
- skill `SKILL.md` 描述和完整指令；
- subagent instructions；
- output protocol / artifact schema；
- 约束、示例、风险声明、拒绝条件。

实现原则：

- 主线 prompt 必须领域无关，只描述 agent 的生产行为、澄清策略、权限边界和输出纪律。
- 领域知识不写死进主线 prompt，而由 Deep Agents skills、memory、tool descriptions、retriever tools 或 `response_format` 提供。
- 输出要求优先使用 LangChain structured output 或明确的 artifact schema，而不是靠自然语言约定。

### 3.2 Context Engineering

Context Engineering 在主线中的对象是：

- Deep Agents input context：system prompt、skills、memory；
- Deep Agents runtime context：当前用户、项目、租户、角色、连接、工具配置、feature flags；
- Deep Agents context compression：长任务自动摘要和上下文卸载；
- Deep Agents context isolation：通过 subagents 隔离重上下文工作；
- Deep Agents virtual filesystem / backend：保存中间产物、计划、草稿、引用；
- LangChain retrieval：document loaders、splitters、embeddings、vector stores、retrievers；
- LangGraph store：跨 thread 的长期记忆和用户/项目偏好。

实现原则：

- 不把所有业务资料一次性塞进 prompt。
- skills、retrievers、tools 只通过 `create_deep_agent` 官方参数、`context_schema` 和 backend namespace 暴露，主线不另建领域加载器。
- 检索结果必须带来源、时间、适用范围和质量标记。
- 长任务中间产物进入虚拟文件系统或 store，而不是无限堆进消息历史。

### 3.3 Harness Engineering

Harness Engineering 在主线中的对象是：

- Deep Agents harness：工具调用循环、计划、子智能体、文件系统、HITL；
- LangChain tools：普通函数、LangChain Tool、MCP adapter tools；
- middleware：动态 prompt、工具可见性、错误处理、结构化输出、人类审批；
- permissions：`interrupt_on`、工具风险等级、文件系统权限、MCP tool allowlist；
- state：LangGraph checkpoint、thread state、runtime config；
- logs：tool events、stream events、interrupt payload、artifact metadata。

实现原则：

- 工具必须作为 LangChain/Deep Agents tools 进入 harness。
- MCP 是工具来源，不是主线架构。
- 业务系统、CAD、分析软件、文件、浏览器、数据库都只是 ToolProvider。
- side-effect 工具必须可被审批、拒绝或编辑。
- Opendesign 可以保留 capability registry / policy，但它们是工具元数据和权限配置，不是替代 Deep Agents 的自研 harness。

### 3.4 Loop Engineering

Loop Engineering 在主线中的对象是：

- Deep Agents task planning；
- 任务清单 / plan state；
- subagent delegation；
- LangGraph checkpoint 和 resume；
- interrupt-driven clarification / approval；
- retry budget；
- stop condition；
- verification tool / evaluator；
- final artifact synthesis。

实现原则：

- 主线不写自研无限 while loop。
- 长任务收敛依赖 Deep Agents 的计划、子智能体、上下文隔离和 LangGraph 的持久状态。
- 每次重试必须有原因、预算和终止条件。
- 模型不确定、上下文不足、工具风险过高时，优先 interrupt 询问用户，而不是继续猜。

## 4. 生产主线形态

主线是一条领域无关的 agent run，而不是固定业务 workflow。

```txt
User request
  -> read explicit runtime context (user/project/tenant/request type)
  -> read desktop-host tool runtime state for running MCP providers
  -> assemble create_deep_agent official parameters
  -> load allowed MCP tools from running provider endpoints
  -> create_deep_agent(...)
  -> invoke/stream with config.thread_id and context
  -> Deep Agents middleware plans / loads skills on demand / delegates / calls tools
  -> interrupt_on or LangGraph interrupt for clarification or approval
  -> resume with Command(resume=...)
  -> verify / revise / stop through tools, subagents, and response_format
  -> return structured artifact + assumptions + citations + next actions
```

这里的“主线”由 LangChain 开源栈承担：

- Deep Agents 是主 harness。
- LangGraph 是主 runtime。
- LangChain primitives 是模型、工具、检索、middleware 和结构化输出的基础。
- 领域差异只允许体现在 `create_deep_agent` 的官方参数上：`skills`、`tools`、`subagents`、`backend`、`store`、`memory`、`interrupt_on`、`response_format`、`context_schema`。
- MCP provider 的安装、启动、停止、端口和进程管理不属于 agent mainline，由 desktop-host 的 provider runtime 承担；mainline 只消费运行态 endpoint。

Opendesign 不再维护一堆顶层 workflow 分流来模拟 agent 行为，也不再新增“领域选择器”。如果运行上下文不能确定要暴露哪些 skills/tools/subagents，主线必须通过 LangGraph/Deep Agents interrupt 向用户澄清，而不是模型暗中猜测。

## 5. 官方配置边界

LangChain/Deep Agents 没有官方的“领域包”运行时概念。为了避免重新发明架构，主线不得引入自研领域包、领域选择器、领域加载器或类似运行时抽象。

这里删除的是“领域包作为运行时抽象”，不是删除业务能力的物理组织。业务能力当然需要有地方放，但它只能作为 `create_deep_agent` 官方参数会引用的资产和声明存在，不能拥有自己的 `run()`、`route()`、`select()`、`load()` 或 workflow 协议。

如果产品需要按领域暴露不同能力，只能把它表达为 `create_deep_agent` 参数配置：

```txt
create_deep_agent(
  model=...
  system_prompt=...
  tools=...
  subagents=...
  skills=...
  memory=...
  backend=...
  store=...
  interrupt_on=...
  response_format=...
  context_schema=...
  checkpointer=...
)
```

官方参数配置的来源可以是文件、数据库或项目设置，但它只是应用层保存 `create_deep_agent` kwargs 的地方，不是新的 agent 运行时。

推荐拆成两类目录：

```txt
agent_configs/
  wood_structure_design.py
    # 只声明/返回 create_deep_agent 官方参数：
    # model, system_prompt, tools, subagents, skills,
    # backend, store, memory, interrupt_on,
    # response_format, context_schema, checkpointer

capabilities/
  wood_structure/
    skills/
      wood-structure/
        SKILL.md
        references/
    tools.py
    retrievers.py
    subagents.py
    schemas.py
    evals.yaml
```

`agent_configs/*` 是“官方参数声明”，`capabilities/*` 是这些参数引用的业务资产。二者都不是主线运行时；主线只拿到一个明确的 `agent_config_id`，读取对应声明，装配 `create_deep_agent(...)`。

官方对应机制如下：

| 需要变化的能力 | 官方做法 |
| --- | --- |
| 不同业务能力看到不同 skills | 构造不同 `skills=[...]`，使用 Deep Agents dynamic skill lists。 |
| 不同用户/项目隔离 skills | 用 `StoreBackend` / `CompositeBackend` 做 namespaced skills。 |
| 不同业务工具 | 传入不同 `tools=[...]`，MCP 工具用 `langchain-mcp-adapters` 加载后传入。 |
| 不同专业子智能体 | 传入不同 `subagents=[...]`，自定义 subagent 显式配置自己的 skills/tools。 |
| 不同文件/记忆策略 | 配置 `backend=`、`store=`、`memory=`，需要混合存储时用 `CompositeBackend`。 |
| 不同审批策略 | 配置 `interrupt_on=` 或 filesystem permissions。 |
| 不同输出协议 | 配置 `response_format=`。 |
| 工具需要用户/项目/租户信息 | 定义 `context_schema=`，在 `invoke(..., context=...)` 传入。 |

配置读取规则必须跟官方文档一致：根据显式运行上下文构造参数，而不是靠模型分类器或自研路由器决定。

```txt
explicit agent_config_id
  + project settings / user role / tenant / explicit request type
  -> create_deep_agent kwargs
     - skills list
     - tools list
     - subagents list
     - backend/store namespace
     - interrupt_on / response_format / context_schema
  -> create_deep_agent(...)
```

`agent_config_id` 只能来自用户显式选择、项目设置、API 入参或 interrupt 澄清结果。没有明确配置时，主线必须暂停询问用户，不能自动猜一个业务配置。

木结构只是第一组 `create_deep_agent` 参数配置和 `capabilities/wood_structure` 业务资产，不是主线本身。将来换成钢结构、建筑方案、幕墙、室内、施工组织或其他设计任务，只换这些官方参数和业务资产，不换 agent mainline。

## 6. MCP Provider Runtime 边界

MCP 不是领域包，也不是 agent workflow。对 Opendesign 来说，MCP 是一种工具 provider runtime：

- FastMCP 负责 MCP server 的 tools/resources/prompts 和 HTTP/stdio transport；
- desktop-host 负责本地 MCP provider 的安装、启动、停止、端口、进程、健康检查和运行态写入；
- LangChain `langchain-mcp-adapters` 负责把运行中的 MCP endpoint 转成 LangChain tools；
- Deep Agents 只通过 `create_deep_agent(tools=...)` 使用这些 tools。

因此 MCP 要分成两个平面：

```txt
Control plane: desktop-host
  -> install provider from manifest
  -> validate package/runtime/env
  -> allocate local port
  -> spawn FastMCP HTTP process
  -> wait for MCP initialize + tools/list
  -> write capability-registry/current.json
  -> write tool-runtime-state/current.json

Consumption plane: agent-server
  -> read OPENDESIGN_TOOL_RUNTIME_STATE_PATH
  -> find providers with status=running and endpoint
  -> MultiServerMCPClient({provider_id: {"transport": "http", "url": endpoint}})
  -> load tools
  -> filter by runtime enabled, agent_config allowlist, policy, interrupt
  -> pass tools to create_deep_agent(tools=...)
```

RFEM 当前实现就是这个模式的例子：`packages/mcp-servers/dlubal-rfem/manifest.json` 声明 `streamable-http`、`managed-local`、`127.0.0.1`、`portEnv`、`/mcp`、command、capabilities、tools、risk 和 interrupt；desktop-host 根据 provider runtime adapter 启动进程并把真实 endpoint 写入 Tool Runtime State；agent-server 只读取这个 endpoint 并用 LangChain MCP adapter 加载 tools。

目录和文件职责：

```txt
packages/mcp-servers/<provider>/
  manifest.json          # static provider declaration: transport, command, tools, risk, interrupt
  server.py              # FastMCP server entrypoint
  ...

apps/desktop-host/
  provider runtime       # install/start/stop/health/process/port management

%APPDATA%/OpenDesign/
  capability-registry/current.json
  tool-runtime-state/current.json

apps/agent-server/app/mcp/
  session_manager.py     # LangChain MCP client adapter only
```

`agent_configs/*` 可以声明 `provider_id`、`capability_id`、tool allowlist 或 disabled tools，但不能保存 MCP command、cwd、env、port 或 endpoint。`capabilities/*` 可以说明业务能力依赖某个 provider，但不能启动 provider，也不能把 provider endpoint 写死进业务资产。

如果某个 `agent_config_id` 需要 MCP provider，但 Tool Runtime State 没有 running endpoint，主线必须中断并请求用户/desktop-host 安装或启动 provider：

```txt
agent-server
  -> interrupt(provider_required)
  -> UI/desktop-host install_provider/start_provider(provider_id)
  -> desktop-host health check: initialize + tools/list
  -> desktop-host update tool-runtime-state
  -> agent-server resume same thread
```

禁止：

- agent-server 自己拼 MCP URL、猜端口、启动本地进程；
- 把 MCP command/cwd/env/port/endpoint 写进 `agent_configs/*`；
- 把 MCP server 当成领域包私有运行时；
- 让模型根据语义自动选择或启动 MCP provider；
- provider 未 running 时继续伪造工具可用；
- 把 RFEM 或任何 MCP provider 做成 mainline 内置工具。

允许：

- 保留 `packages/mcp-servers/*` 作为可安装、可启用的外部 MCP provider 包；
- 保留 desktop-host 的通用 provider runtime/control plane；
- 在 `agent_configs/*` 中显式引用 provider/tool allowlist；
- 将 MCP tools 作为 LangChain tools 传入 `create_deep_agent(tools=...)`。

## 7. 澄清问题不是自研架构

允许 agent 主动向用户澄清问题后再继续，是 LangChain 开源栈的运行时能力：

- LangGraph `interrupt()` 可以在任意节点动态暂停；
- checkpointer 保存当前 graph state；
- `thread_id` 指向同一个可恢复线程；
- `Command(resume=...)` 把用户答案传回暂停点；
- Deep Agents HITL/approval 可以在工具调用或关键决策前暂停。

在 Opendesign 中，澄清问题应作为一种 interrupt payload：

```txt
{
  "type": "clarification",
  "question": "...",
  "why_needed": "...",
  "options": [...],
  "free_text_allowed": true,
  "resume_contract": "answer updates runtime context and continues same thread"
}
```

UI/Agent Server 的职责是展示这个 payload、收集用户输入、用同一个 `thread_id` resume。不要为澄清问题另写独立 workflow。

## 8. 与现有代码的关系

### 8.1 保留的通用基础设施

现有这些模块可以保留，但只能服务于 LangChain 开源栈主线：

- Capability Registry：工具/能力元数据，不是主线 workflow 选择器。
- Tool Runtime State：工具可用性和连接状态，不是 agent state 的替代品。
- desktop-host Provider Runtime：本地 MCP provider 的安装、启动、停止、端口、进程和健康检查控制面。
- agent-server MCP Session Manager：只把 running endpoint 转成 LangChain MCP tools，不管理本地进程。
- Harness Policy：权限配置，不是自研 harness。
- Deep Agent factory：应升级为 `create_deep_agent` 主线装配入口，而不是 fallback route。

`Workflow Profile` 这套旧抽象不应作为兼容层继续存在。若未来需要描述领域能力，应直接配置 `create_deep_agent` 官方参数，不能复用旧 workflow profile 语义。

### 8.2 必须直接删除的旧分流

这些内容不做降级、不做 legacy、不作为 skills/tools/subagents/backend 配置暂存，直接从主线清掉：

- `workflows/software_read.py`
- `workflows/software_write.py`
- `workflows/software_execute.py`
- `workflows/software_export.py`
- `workflows/software_common.py`
- `workflows/defaults.yaml` 中的 `software_*` 和 `workspace_file` 条目
- policy、schema、eval、test 中的 `software_*` task class
- policy、schema、eval、test 中的 `workspace_file` profile/task class
- RFEM MVP workflow、RFEM 专用 intent/classifier/capability detection、RFEM skill、RFEM 作为 mainline 内置工具/默认 provider 的入口、RFEM examples/specs/plans/tests
- `__pycache__` 和 `.pyc` 残留

处理原则：

- 不允许把这些旧分流标记为 deprecated 后继续留在主线。
- 不允许把 `workspace_file` 改名后继续当默认能力。
- 不允许把 RFEM 作为内置工具、内置 skill、内置领域配置或默认 mainline provider 保留。
- `packages/mcp-servers/dlubal-rfem` 这类 MCP provider 包如果保留，只能作为 desktop-host 显式安装/启动的外部 provider；它不能进入主线默认路径。
- 不允许用“兼容旧测试”为理由保留旧入口；测试必须改成验证旧入口已不存在。
- 将来如果需要类似能力，必须按 `create_deep_agent` 官方参数重新设计：`skills`、`tools`、MCP adapter tools、`subagents`、`backend`、`store`、`interrupt_on`、`response_format`、`context_schema`，并由用户显式安装或启用，不从旧分流迁移。

## 9. 目标目录意图

这不是一次性强制重排目录，而是目标边界。目录只服务于 `create_deep_agent` 官方参数来源，不形成新的运行时配置框架：

```txt
packages/mcp-servers/
  <provider>/
    manifest.json        # static MCP provider manifest
    server.py            # FastMCP server entrypoint

apps/desktop-host/
  # MCP provider control plane: install/start/stop/health/process/port/runtime state

apps/agent-server/app/agent/
  mainline/
    agent.py              # create_deep_agent assembly
    runtime.py            # LangGraph config, thread_id, checkpointer, store
    agent_config.py       # assemble official create_deep_agent parameters
    tools.py              # LangChain tools and MCP adapter tools
    mcp.py                # read runtime endpoints and load MCP tools; no process control
    permissions.py        # interrupt_on, allowlist, side-effect policy
    subagents.py          # subagent definitions passed to create_deep_agent
    schemas.py            # artifact and structured output schemas

  agent_configs/
    wood_structure_design.py
      # official create_deep_agent kwargs declaration only; no selector

  capabilities/
    wood_structure/
      skills/
        wood-structure/
          SKILL.md        # Deep Agents skill loaded through skills=[...]
          references/
      tools.py            # LangChain tools / MCP adapter tool references
      retrievers.py       # LangChain retriever tools
      subagents.py        # subagent definitions for this capability
      schemas.py          # structured output schemas
      evals.yaml          # eval cases for configured skills/tools/output schema
```

更重要的是运行边界，而不是目录名字：

- `mainline/` 装配 LangChain 开源栈；
- `agent_configs/` 只保存 `create_deep_agent` 官方参数声明，由明确的 `agent_config_id` 读取，不做选择器；
- `capabilities/` 只保存业务能力资产，供 `skills`、`tools`、`subagents`、`response_format` 等官方参数引用；
- `packages/mcp-servers/*` 只保存 MCP provider 包和 manifest；
- `desktop-host` 承担 MCP provider control plane；
- `agent-server/app/mcp` 只承担 LangChain MCP client adapter；
- LangChain tools、MCP adapter tools、subagents、response schemas 只通过 `create_deep_agent` 官方参数进入主线；
- `workflows/` 不再承载生产主线；旧 `software_*`、`workspace_file`、RFEM 分流应从该目录删除。

## 10. 第一阶段 MVP

第一阶段只做“通用生产主线 + 一组木结构 `create_deep_agent` 参数配置”，不把木结构写死进主线。

必须完成：

1. 一个 `create_deep_agent` 主入口，显式传入模型、`tools`、`skills`、`subagents`、`backend`、`store`、`checkpointer`、`system_prompt`、`interrupt_on`、`response_format`、`context_schema`。
2. 一个 LangGraph/Deep Agents 可恢复运行配置，支持 `thread_id`。
3. 一个澄清问题 interrupt 路径。
4. 一个 side-effect approval interrupt 路径。
5. 一个 retrieval/skill 路径，能通过 LangChain retriever tools 和 Deep Agents skills 按需加载领域知识。
6. 一个 MCP provider consumption 路径，只从 Tool Runtime State 的 running endpoint 加载 MCP tools。
7. 一个 structured output / artifact schema，输出设计假设、依据、方案、风险、待确认项和下一步。
8. 一个简单 eval case，验证主线会澄清、检索、计划、输出，而不是直接臆造。

MVP 示例任务可以是：

```txt
帮我做一个小跨度木结构空间结构的初步概念方案。
```

合格行为：

- 先识别缺失条件，例如跨度、荷载、场地、规范、材料等级、输出深度；
- 必要时 interrupt 询问用户；
- 使用 `create_deep_agent(skills=[...])` 传入的 Deep Agents skills，以及 `tools=[...]` 传入的 LangChain retriever tools；
- 如需外部软件或文件写入，只能通过当前 `create_deep_agent(tools=...)` 显式传入的 LangChain/MCP tool，并先走审批；
- 如需 MCP provider 但 provider 未 running，先 interrupt 请求 desktop-host 安装/启动 provider，不能伪造工具可用；
- 输出 2-3 个概念方案、假设、引用、风险和下一步；
- 不把木结构逻辑泄漏回主线。

## 11. 明确不做

第一阶段不做：

- 自研 agent loop；
- 自研 subagent framework；
- 自研 memory/filesystem/checkpoint；
- 自研 HITL resume 协议；
- 按业务域硬编码主线；
- 保留或扩展 `software_*`；
- 保留或改名 `workspace_file`；
- 保留 RFEM 内置实现、RFEM 内置 skill、RFEM 默认 mainline provider；
- 把木结构做成唯一主入口；
- 在主线里内置所有工具和 MCP server；
- 让 agent-server 安装、启动、停止或管理本地 MCP 进程。

如果 LangChain 开源栈已有能力，优先使用官方构建块。本项目只允许写薄层连接代码：工具参数 schema、权限清单、Deep Agents skill、LangChain retriever tool、检索索引、structured output schema 和 eval case。

## 12. 验收标准

主线成立需要满足：

1. 同一条 mainline 能使用不同的 `create_deep_agent` 官方参数配置。
2. 木结构配置被移除后，mainline 仍然成立。
3. Agent 主入口是 `create_deep_agent` 或等价 Deep Agents 组合，不是自研 workflow dispatcher。
4. 长任务状态由 LangGraph checkpoint/thread 管理。
5. 主动澄清和审批使用 interrupt/resume。
6. 工具通过 LangChain tools 或 MCP adapter tools 接入。
7. skills/retrievers/memory/filesystem 用于上下文管理，而不是大 prompt 堆料。
8. subagents 用于上下文隔离和专业分工，不是业务分流文件。
9. loop 有预算、终止条件和可观察事件。
10. 输出 artifact 有结构化 schema 和引用/假设/风险。
11. MCP provider 由 desktop-host 管理安装、启动、停止、端口、进程和 health；agent-server 只消费 running endpoint。
12. `agent_configs/*` 只引用 provider/tool allowlist，不保存 MCP command/cwd/env/port/endpoint。
13. `software_*`、`workspace_file`、RFEM 相关默认入口和 mainline 内置实现已从主线删除，且 schema/eval/test 不再把它们列为合法默认路径。

## 13. 参考来源

- LangChain overview: https://docs.langchain.com/oss/python/langchain/overview
- LangChain agents: https://docs.langchain.com/oss/python/langchain/agents
- LangGraph overview: https://docs.langchain.com/oss/python/langgraph/overview
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
- Deep Agents overview: https://docs.langchain.com/oss/python/deepagents/overview
- Deep Agents context engineering: https://docs.langchain.com/oss/python/deepagents/context-engineering
- Deep Agents skills: https://docs.langchain.com/oss/python/deepagents/skills
- Deep Agents tools / MCP tools: https://docs.langchain.com/oss/python/deepagents/tools
- LangChain MCP: https://docs.langchain.com/oss/python/langchain/mcp
- LangChain retrieval: https://docs.langchain.com/oss/python/langchain/retrieval
- FastMCP running server: https://gofastmcp.com/deployment/running-server
- FastMCP HTTP deployment: https://gofastmcp.com/deployment/http
- FastMCP client transports: https://gofastmcp.com/clients/transports
- 本地参考 PDF：`D:\我爱小鱼干\桌面\智能设计-木结构\Prompt · Context · Harness · Loop 四大AI工程支柱（模智空间）.pdf`
