# LangChain OSS Agent Mainline Design

日期：2026-06-26  
状态：已确认执行，当前实现持续对账
范围：`apps/agent-server`、`apps/desktop-host`、`apps/mcp-servers`、`docs/architecture`

## 0. 2026-06-28 实现对账

这份文档仍是主线设计基线，但当前代码已经完成了部分落地和目录调整：

- `apps/agent-server/langgraph.json` 已把 `agent` 指向 `app/agent/agent.py:make_agent`，并通过 `create_deep_agent(**params)` 装配主线。
- `apps/desktop-host` 已使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 连接本地 LangGraph Agent Server，并实现 Streamdown、reasoning、tool fallback、interrupt resume、todo list 和 model selector。
- 第一方 MCP server 当前位于 `apps/mcp-servers/dlubal-rfem`，不是早期草案里的 `packages/mcp-servers/dlubal-rfem`。
- `packages/tool-contracts` 已删除；MCP tool schema、工具发现和调用协议由 FastMCP / MCP / LangChain MCP adapter 官方机制负责。
- `apps/agent-server/app/agent/params/` 已成为 `create_deep_agent` 参数适配包；`assembly.py` 是唯一 kwargs 汇总点，`coverage.py` 覆盖官方完整参数签名、当前传入项和明确不传项。
- Native LangChain tools 的 `tools=` 参数 owner 是 `apps/agent-server/app/agent/params/tools/`；旧 `app/tools`、旧 `app/agent/tools.py` 和旧 `app/agent/mainline` 不再使用，MCP tools 继续由外部 MCP server 通过 `app/agent/params/tools/mcp.py` 加载。
- Deep Agents 磁盘 skills 入口已调整为 `apps/agent-server/skills/<skill-name>/SKILL.md`，由 `CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...)})` 挂载为 `/skills/`，并通过 filesystem permission 禁止写入 `/skills/**`；`app/agent/skills` 不再使用。
- 当前只有 `apps/agent-server/skills/agent/SKILL.md`。更多产品/领域 skills、真实 Knowledge/RAG、长期 memory/store 和真实 RFEM E2E 仍未完成；相关当前态 docs 必须标为预留或阻塞，不能写成已完成事实。
- `apps/mcp-servers/dlubal-rfem` 当前缺少 package-level `.python-version`；Python 3.12.10 暂由 `scripts/sync-python-environments.ps1` 创建 `.venv` 时保证。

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
| 长任务运行时 | LangGraph | 提供 durable execution、Event streaming、checkpoint、thread state、HITL interrupt/resume、persistence。 |
| 澄清和人工介入 | LangGraph `interrupt()` / Deep Agents HITL | 只在用户目标取舍、授权、MCP server 启动或高风险审批等必须由用户决策的场景暂停；依赖 checkpointer 和同一个 `thread_id`。 |
| 上下文和领域知识 | Deep Agents skills、runtime context、filesystem backend、memory；LangChain retrieval | 通过渐进披露、检索、虚拟文件系统和长期记忆管理上下文。 |
| MCP 工具接入 | `langchain-mcp-adapters` + Deep Agents tools | 从 MCP server 加载工具后传入 `create_deep_agent`，不为每个工具重写接入层。 |
| 前端对话 UI | assistant-ui official LangChain runtime | MVP 固定使用 `@assistant-ui/react-langchain` + `useStreamRuntime`，通过其官方封装的 `@langchain/react` `useStream` 消费 Deep Agents/LangGraph stream；不保留 `@assistant-ui/react-langgraph` 并行路线。 |
| 运行上下文驱动配置 | Deep Agents dynamic skill lists、namespaced skills、`context_schema`、`CompositeBackend` | 根据已知 user、tenant、project、workspace 和 app state 构造官方参数，不做自研选择器。 |
| 观察、评估、追踪 | LangGraph event stream；LangSmith tracing | MVP 必须启用 LangSmith tracing 作为本地开发和真实 MCP E2E 的验收证据；LangSmith 只做追踪/评估证据，不成为自研 runtime、session 或 checkpoint 层。 |

因此，本项目的职责不是发明“新四层框架”，而是定义：

- 如何把用户、项目、租户、工作区和当前 app state 这些已知运行上下文映射为 `create_deep_agent` 官方参数；
- 如何用 Deep Agents dynamic skill lists、namespaced skills、`CompositeBackend`、`context_schema` 控制 skills/tools/subagents/backend/store 的可见性；
- 如何把 LangChain retrievers、LangChain tools、MCP adapter tools、subagents、artifact schemas、eval cases 接入这些官方参数；
- 如何设置权限、审批、运行预算、输出协议和日志；
- 如何让 frontend 通过 assistant-ui 官方 runtime 展示 interrupt，让 Agent Server 通过官方 thread/run 继续执行。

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
- 业务事实缺失时，先执行 context acquisition：查 thread state、项目/工作区文件、memory/store、skills、工具可读状态和 MCP read tools；不能默认把资料缺口转成向用户索要参数。
- 知识库第一阶段可以暂不实现，但检索入口要作为 LangChain retriever tools 的预留能力；不能因为知识库未接入就退化成问用户填资料。

### 3.3 Harness Engineering

Harness Engineering 在主线中的对象是：

- Deep Agents harness：工具调用循环、计划、子智能体、文件系统、HITL；
- LangChain tools：普通函数、LangChain Tool、MCP adapter tools；
- middleware：动态 prompt、工具可见性、错误处理、结构化输出、人类审批；
- permissions：`interrupt_on`、工具风险等级、文件系统权限、MCP tool allowlist；
- state：LangGraph checkpoint、thread state、runtime config；
- logs：tool events、stream events、LangGraph interrupt values、artifact metadata。

实现原则：

- 工具必须作为 LangChain/Deep Agents tools 进入 harness。
- MCP 是工具来源，不是主线架构。
- 业务系统、CAD、分析软件、文件、浏览器、数据库都只是外部工具来源。
- side-effect 工具必须可被审批、拒绝或编辑。
- Opendesign 可以保留应用层工具元数据和权限配置，但它们只能映射到 LangChain tools、MCP tool allowlist、`interrupt_on` 或 filesystem permissions，不能替代 Deep Agents harness。

### 3.4 Loop Engineering

Loop Engineering 在主线中的对象是：

- Deep Agents task planning；
- Deep Agents/LangChain `TodoListMiddleware`、`write_todos` tool 和 `todos` state；
- subagent delegation；
- LangGraph checkpoint 和 resume；
- LangGraph interrupt 和 Deep Agents/LangChain HITL；
- retry budget；
- stop condition；
- verification tool / evaluator；
- final artifact synthesis。

实现原则：

- 主线不写自研无限 while loop。
- 长任务收敛依赖 Deep Agents 的计划、子智能体、上下文隔离和 LangGraph 的持久状态。
- 第一版 MVP 必须保留官方 todo list 能力：后端通过 Deep Agents 默认 `TodoListMiddleware` / `write_todos` 更新 `todos` state，前端通过官方 LangChain stream state 展示同一份 `todos`。
- 每次重试必须有原因、预算和终止条件。
- 模型不确定或上下文不足时，优先做上下文获取、加载 skills、调用只读工具和形成可审计假设；只有用户目标取舍、授权、MCP server 启动或高风险动作审批等必须由用户决策的场景才 interrupt。

## 4. 生产主线形态

主线是一条领域无关的 agent run，而不是固定业务 workflow。

```txt
User request
  -> read LangGraph thread/checkpoint state
  -> read runtime context from app shell (user/project/workspace/current app state)
  -> read trusted MCP server configs when external tools are enabled
  -> assemble create_deep_agent official parameters
  -> load allowed MCP tools through LangChain MultiServerMCPClient
  -> create_deep_agent(...)
  -> invoke/stream with config.thread_id and context
  -> plan context acquisition / load skills / inspect files / read memory / call read-only tools
  -> use auditable assumptions when facts remain missing but safe to proceed
  -> use LangGraph interrupt() or Deep Agents/LangChain HITL only for user-owned choices, missing MCP server availability, or side-effect approval
  -> resume with Command(resume=...)
  -> verify / revise / stop through tools, subagents, and response_format
  -> return structured artifact + assumptions + citations + next actions
```

这里的“主线”由 LangChain 开源栈承担：

- Deep Agents 是主 harness。
- LangGraph 是主 runtime。
- LangChain primitives 是模型、工具、检索、middleware 和结构化输出的基础。
- 模型选择属于官方模型配置：MVP 只允许后端 allowlist 中的 LangChain `provider:model` 字符串，并用 Deep Agents / LangChain 官方 runtime context + middleware 在运行时选择模型。
- 领域差异只允许体现在 `create_deep_agent` 的官方参数上：`skills`、`tools`、`subagents`、`backend`、`store`、`memory`、`interrupt_on`、`response_format`、`context_schema`。
- MCP server 的安装、启动、停止、端口和进程管理不属于 agent mainline；mainline 只消费官方 MCP server config，例如 `{"transport": "http", "url": ".../mcp"}`，并通过 LangChain adapter 得到 tools。

Opendesign 不再维护一堆顶层 workflow 分流来模拟 agent 行为，也不再新增“领域选择器”。如果运行上下文不能确定要暴露哪些 skills/tools/subagents，主线必须先从项目设置、workspace 状态、memory/store 和现有能力声明中解析；仍无法安全确定时，使用通用主线和可审计假设继续，只有涉及用户目标取舍、授权或风险动作时才 interrupt。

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
)
```

官方参数配置的来源可以是文件、数据库或项目设置，但它只是应用层保存 `create_deep_agent` kwargs 的地方，不是新的 agent 运行时、选择器、持久化层或配置框架。生产持久化由 Agent Server 注入和管理；本地单元测试如需 checkpointer/store，只能使用 LangGraph 官方实现。

物理保存位置不属于主线架构。可以按项目需要保存为文件、数据库记录或后端代码，但内容只能声明官方参数：

```txt
create_deep_agent(
  model=...
  system_prompt=...
  tools=...
  subagents=...
  skills=...
  backend=...
  store=...
  memory=...
  interrupt_on=...
  response_format=...
  context_schema=...
)
```

业务资产只能作为这些官方参数引用的 skills、tools、retrievers、subagents、schemas 或 eval cases 存在。它们不是主线运行时，也不能拥有自己的 `run()`、`route()`、`select()`、`load()` 或 workflow 协议。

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
| 不同可选模型 | 通过 `context_schema` 接收受控 `model`，用 LangChain `wrap_model_call` middleware 调用 `init_chat_model(...)` 并 `request.override(model=...)`，不重建 agent。 |
| 不同模型参数 | 用 Deep Agents provider profiles、`init_chat_model` kwargs 或 provider model class 在服务端配置；前端不传任意 provider 参数。 |
| 工具需要用户/项目/租户信息 | 定义 `context_schema=`，在 `invoke(..., context=...)` 传入。 |

配置读取规则必须跟官方文档一致：根据显式运行上下文构造官方参数，而不是靠模型分类器或自研路由器决定。

MVP 模型 allowlist 固定为：

```txt
openai:gpt-5.4-2026-03-05
openai:gpt-5.4-mini-2026-03-17
openai:gpt-5.4-nano-2026-03-17
deepseek:deepseek-v4-flash
deepseek:deepseek-v4-pro
```

这些 id 是前端可展示和可提交的全部模型选项。OpenAI 选项使用官方 snapshot id 以锁定具体模型版本；DeepSeek 选项使用 DeepSeek 官方 API model 参数。后端必须做精确 allowlist 校验；未选择模型时使用服务端默认模型，MVP 默认建议为 `openai:gpt-5.4-mini-2026-03-17`。DeepSeek 只作为 `langchain-deepseek` 的可选 provider 集成接入；MVP 不通过 OpenRouter、LiteLLM 或 OpenAI-compatible gateway 间接访问 DeepSeek。如果当前官方集成不能稳定满足主线 agent 能力，直接从 MVP allowlist 禁用或移除对应 DeepSeek 模型，不为它增加 Opendesign 自定义兼容层。

MVP reasoning 能力矩阵固定为：

| Model id | Reasoning output | 允许的 UI effort | 后端官方参数映射 | 默认 effort | MVP canary |
| --- | --- | --- | --- | --- | --- |
| `openai:gpt-5.4-2026-03-05` | 支持 | `none`、`low`、`medium`、`high`、`xhigh` | 使用当前 `langchain-openai` 官方支持的 reasoning 参数形态，例如 `reasoning` 或 `reasoning_effort`；以实际安装版本、LangChain reference 和 OpenAI 模型页为准 | OpenAI 官方默认 `none` | 非默认 canary；最小模型调用证明模型选择和 reasoning 参数生效 |
| `openai:gpt-5.4-mini-2026-03-17` | 支持 | `none`、`low`、`medium`、`high`、`xhigh` | 使用当前 `langchain-openai` 官方支持的 reasoning 参数形态，例如 `reasoning` 或 `reasoning_effort`；以实际安装版本、LangChain reference 和 OpenAI 模型页为准 | OpenAI 官方默认 `none` | 默认本地 canary；验证模型选择、reasoning 展示和 LangSmith metadata |
| `openai:gpt-5.4-nano-2026-03-17` | 支持，但 `xhigh` 必须由 OpenAI 官方页面或最小调用证明后才能暴露 | `none`、`low`、`medium`、`high`；`xhigh` 待官方证明后启用 | 使用当前 `langchain-openai` 官方支持的 reasoning 参数形态，例如 `reasoning` 或 `reasoning_effort`；以实际安装版本、LangChain reference 和 OpenAI 模型页为准 | OpenAI 官方默认 `none` | 低成本 smoke canary；证明允许的 effort 不报错且 trace 可见 |
| `deepseek:deepseek-v4-flash` | 可选 | `high`、`max`，仅在 `langchain-deepseek` 当前官方集成支持并通过 smoke canary 后展示 | 使用 `langchain-deepseek` / `ChatDeepSeek` 当前官方参数；不添加 Opendesign 自定义 reasoning、tool-call 或消息协议兼容层 | DeepSeek 官方默认 | provider 选择和 trace smoke canary |
| `deepseek:deepseek-v4-pro` | 可选 | `high`、`max`，仅在 `langchain-deepseek` 当前官方集成支持并通过 smoke canary 后展示 | 使用 `langchain-deepseek` / `ChatDeepSeek` 当前官方参数；不添加 Opendesign 自定义 reasoning、tool-call 或消息协议兼容层 | DeepSeek 官方默认 | 非默认 canary；用于手动高能力验证 |

前端 Model Selector 只能展示这张矩阵允许的 model/effort 组合。未在矩阵中的 model id、provider、effort 或 provider-specific 参数一律不能从前端提交。OpenAI reasoning effort 必须由 OpenAI 官方模型页和当前 `langchain-openai` 最小调用共同证明后启用；没有证明的 effort 不暴露。DeepSeek 只使用官方 `langchain-deepseek` 集成包已经支持的能力；MVP 不为 DeepSeek 增加自定义 reasoning、tool-call、多轮消息历史或消息协议兼容层，也不设置单独的 DeepSeek thinking+tool 特殊验收闸门。如果后续真实运行中某个 provider/model 不满足需求，只能禁用该模型、切换 allowlist 模型、升级/更换官方 provider 包，或另开需求讨论，不能在主线中补自研消息协议。

```txt
project settings / workspace state / user role / tenant / app state / allowlisted model selection
  -> create_deep_agent kwargs
     - model default
     - skills
     - tools
     - subagents
     - backend / store / memory
     - interrupt_on
     - response_format
     - context_schema
  -> runtime context
     - model
     - optional reasoning_effort only when allowlisted and provider-supported
  -> wrap_model_call middleware
  -> init_chat_model(...)
  -> create_deep_agent(...)
  -> LangGraph graph application
  -> Agent Server injects checkpointer/store in production
```

聊天 UI 不暴露业务路线、provider、任意模型 id、任意模型参数或其他技术配置选择。唯一允许的模型选择 UI 是 assistant-ui 官方 Model Selector，并且只能展示后端当前启用的 allowlist 模型；这个选择只是用户显式运行偏好，不是业务路由、领域选择器或 agent 架构层。没有明确业务配置时，服务端使用领域无关的 Deep Agents 官方参数和安全默认上下文继续；只有需要用户目标取舍、授权或高风险动作审批时才使用官方 interrupt/HITL。

本主线文档不定义任何业务 canary。木结构、钢结构、建筑方案、幕墙、室内、施工组织或其他设计任务都只能进入单独的业务能力配置示例文档；主线只规定这些能力如何通过官方参数进入 `create_deep_agent`。

## 6. MCP Server Config 边界

MCP 不是领域包，也不是 agent workflow。对 Opendesign 来说，MCP 只能作为官方工具协议和工具来源进入主线：

- MCP Streamable HTTP 官方要求 server 暴露一个单一 MCP endpoint path，例如 `http://127.0.0.1:8000/mcp`；
- FastMCP 负责实现 MCP server 的 tools/resources/prompts 和 HTTP/stdio transport；
- 本地 MCP server 包使用 FastMCP 时，`server.py` 或该包真实 entrypoint 只作为官方 MCP server entrypoint；桌面部署默认用 FastMCP HTTP transport 启动，启动后 endpoint 为 `http://127.0.0.1:<port>/mcp`；
- LangChain `langchain-mcp-adapters` 负责消费官方 MCP server config，例如 `{"transport": "http", "url": ".../mcp"}`；
- Deep Agents 只通过 `create_deep_agent(tools=...)` 使用这些 tools；
- desktop-host 可以在桌面部署形态中负责本地 MCP server 的安装、启动、停止、端口、进程和健康检查，但它只是官方 MCP server config 的来源之一，不是 agent runtime 架构层。

### 6.1 本机 MCP 包环境隔离

智能体运行环境和本机 MCP server 包运行环境必须分开，防止依赖污染和版本不兼容：

- `apps/agent-server` 使用自己的 `pyproject.toml`、`.python-version`、`uv.lock` 和 `.venv`；
- `apps/mcp-servers/<mcp-server>` 每个 MCP server 包使用自己的 `pyproject.toml`、`.python-version`、`uv.lock` 和 `.venv`；
- 所有 Python 环境统一由 `uv` 管理，项目固定 `Python 3.12.10`；
- `apps/agent-server` 不安装 RFEM、Dlubal API、FastMCP server 包或其他本机软件 SDK；
- `apps/mcp-servers/dlubal-rfem` 不安装 Deep Agents/LangGraph agent-server 运行依赖；
- agent-server 与 MCP server 之间只通过官方 MCP Streamable HTTP endpoint 通信，例如 `http://127.0.0.1:<port>/mcp`；
- 依赖锁定以各自 `uv.lock` 为准，不允许为了方便把 agent-server 和 MCP server 合并到同一个虚拟环境。

`apps/mcp-servers/dlubal-rfem` 当前是独立 FastMCP 包，保留它自己的 `fastmcp>=2.13,<3`、`dlubal.api==2.14.6`、`pydantic==2.11.7` 等依赖。它是外部 MCP server 包，不是 agent-server 的 Python dependency。

因此 MCP 只允许分成“部署控制面”和“Agent 消费面”，而不是新增一个自研 Runtime State/Endpoint Registry 架构层：

```txt
Desktop deployment control plane: desktop-host
  -> install MCP server from manifest
  -> validate package/runtime/env
  -> allocate local port
  -> spawn FastMCP HTTP process
  -> wait for MCP initialize + tools/list
  -> produce official MCP server config:
     {"transport": "http", "url": "http://127.0.0.1:<port>/mcp"}

Agent consumption plane: agent-server
  -> read trusted MCP server configs for enabled servers
  -> MultiServerMCPClient({server_name: {"transport": "http", "url": url}})
  -> load tools
  -> filter by enabled tools, tool allowlist, and interrupt_on policy
  -> pass tools to create_deep_agent(tools=...)
```

如果桌面实现需要用本地文件、IPC 或内存对象暂存这个 `url`，它只能是 desktop-host 的部署细节。主线需求不得定义 `Tool Runtime State`、`runtime endpoint`、`endpoint registry` 或类似对象作为 Agent 架构层。

目录和文件职责：

```txt
apps/mcp-servers/<mcp-server>/
  manifest.json          # static MCP server package declaration for desktop deployment
  server.py              # FastMCP server entrypoint
  ...

apps/desktop-host/
  MCP server process manager  # desktop deployment detail only

apps/agent-server/app/mcp/
  session_manager.py     # consumes official MCP server configs with LangChain MCP adapter only
```

保存 `create_deep_agent` 官方参数的应用配置可以引用 MCP server 名称、tool allowlist 或 disabled tools，但不能保存 MCP command、cwd、env、port，不能定义 runtime endpoint registry。HTTP `url` 只能来自可信部署配置或桌面进程管理结果，并以 LangChain 官方 MCP config 形式交给 `MultiServerMCPClient`。业务资产可以说明某项能力依赖某个 MCP server，但不能启动 server，也不能把 provider URL 写死进业务资产。

如果服务端装配 `create_deep_agent` 官方参数时需要 MCP server，但后端没有可用的官方 MCP server config，主线不能猜端口、拼 URL 或伪造工具可用。桌面部署形态下可以用 LangGraph `interrupt()` 暂停，请求用户/desktop-host 安装或启动 MCP server；启动成功后，resume 同一 thread，并把官方 `transport`/`url` config 交给 LangChain adapter：

```txt
agent-server
  -> LangGraph interrupt(value=<missing MCP server information>)
  -> UI/desktop-host install/start MCP server
  -> desktop-host health check: initialize + tools/list
  -> desktop-host provides official MCP server config
  -> agent-server resumes same thread with Command(resume=...)
```

禁止：

- agent-server 自己拼 MCP URL、猜端口、启动本地进程；
- 把 MCP command/cwd/env/port 或自研 endpoint registry 写进保存 `create_deep_agent` 参数的应用配置；
- 把 MCP server 当成领域包私有运行时；
- 让模型根据语义自动选择或启动 MCP server；
- MCP server 未 running 时继续伪造工具可用；
- 把 RFEM 或任何 MCP server 做成 mainline 内置工具。

允许：

- 保留 `apps/mcp-servers/*` 作为可安装、可启用的外部 MCP server 包；
- 保留 desktop-host 的 MCP server process manager 作为桌面部署细节；
- 在保存 `create_deep_agent` 官方参数的应用配置中显式引用 MCP server 名称和 tool allowlist；
- 将官方 MCP server config 交给 `MultiServerMCPClient`，再把 MCP tools 作为 LangChain tools 传入 `create_deep_agent(tools=...)`；
- 将 `apps/mcp-servers/dlubal-rfem` 作为第一轮真实 MCP provider E2E 验收对象，但它仍然只是显式启用的外部 MCP server，不是主线内置工具、默认 provider 或业务 workflow。

## 7. 三端职责边界

三端职责边界不是三层 agent 架构。它只说明同一条官方主线在前端、后端和桌面壳中的部署职责：

```txt
assistant-ui official runtime shell
  -> @assistant-ui/react-langchain + useStreamRuntime
  -> @langchain/react useStream
  -> LangGraph thread/checkpoint/interrupt
  -> Deep Agents create_deep_agent(...)
  -> LangChain tools/retrievers/middleware
  -> MCP server tools through langchain-mcp-adapters
```

### 7.1 agent-server

agent-server 是唯一 agent 执行端，但不能自研 agent runtime。它只负责：

- 装配 `create_deep_agent(...)` 官方参数：`model`、`system_prompt`、`tools`、`skills`、`subagents`、`backend`、`store`、`interrupt_on`、`response_format`、`context_schema`；
- 每次运行传入官方 `config={"configurable": {"thread_id": ...}}` 和 `context`；
- 校验前端提交的模型选择，只允许后端当前启用的 MVP allowlist model id，并把它映射到 `context_schema` 的 `model` 字段；
- 用 LangChain `wrap_model_call` middleware 和 `init_chat_model(...)` 在每次模型调用时选择模型；不为模型选择重建 agent、不自研模型路由器；
- 依赖 LangGraph checkpoint/thread 保存和恢复状态；生产 Agent Server 注入 checkpointer/store，agent-server 不自研持久化层；
- 通过 LangGraph `interrupt()` 和 Deep Agents/LangChain HITL 处理用户输入与审批；
- 通过 `langchain-mcp-adapters` / `MultiServerMCPClient` 从官方 MCP server config 加载 tools；
- 不启动本地 MCP 进程，不猜端口，不维护桌面状态机，不决定前端 UI 形态。

### 7.2 frontend

frontend 只做 assistant-ui 官方运行时壳。它只负责：

- 使用 `AssistantRuntimeProvider` 和 `@assistant-ui/react-langchain` 的 `useStreamRuntime`；
- 使用 assistant-ui 官方 Model Selector 展示后端当前启用的 allowlist 模型，并把选择作为 runtime context/config 提交给后端；
- 以 LangGraph `thread_id` 作为真实会话来源；
- 渲染官方 stream/runtime 暴露的 `messages`；
- 通过官方 runtime 展示 interrupt state：使用 `useLangChainInterruptState` 和 `useLangChainSubmit`；
- 第一版 MVP 必须渲染 Deep Agents todo list：通过官方 `useStream` 读取 `stream.values.todos`，或通过 `@assistant-ui/react-langchain` 暴露的 `useLangChainState("todos")` 读取同一 state key；
- 读取其他 Deep Agents 前端状态时继续使用官方 `useStream`/`useLangChainState` 投影，例如 plans、files 或其他 graph state key；
- 对同一个 `thread_id` 提交消息、取消、恢复和继续执行；
- 不暴露业务路由、自定义 workflow、任意 provider、任意模型 id 或任意模型参数；
- 不决定 `skills`、`tools`、`subagents`、`backend`、`store` 或 MCP server；
- 不用前端表单、app context 或 UI state 替代后端 Context Engineering。

### 7.3 desktop-host

desktop-host 是桌面壳和本地能力承载端，不是 agent runtime。它只负责：

- 承载桌面 shell、窗口、文件选择、工作区路径和系统权限；
- 安装、启动、停止和健康检查本地 MCP server；
- 本地 MCP server 启动成功后，只提供官方 MCP config：`{"transport": "http", "url": ".../mcp"}`；
- 向前端展示本地 MCP server install/start/stop/health 状态；
- 可以提供本地开发便利启动，例如调用官方 `uv run langgraph dev --no-browser` 或等价 LangGraph CLI 命令；这只是 desktop-host 的开发辅助能力，不是生产 Agent Server、不是自研 agent runtime，也不是新的 API 协议；
- 不推进 agent 状态，不直接写 LangGraph thread，不执行 `Command(resume=...)`；
- 不选择 agent 参数，不把本地进程管理抽象成 Agent 架构层。

### 7.4 官方闭环

端到端生产闭环只能由官方机制串起来：

```txt
assistant-ui official runtime sends message
  -> optional allowlisted model selection enters runtime context
  -> LangGraph thread_id
  -> agent-server invokes create_deep_agent(..., context=...)
  -> LangGraph checkpoint persists state
  -> LangChain/LangGraph/Deep Agents Event streaming projections expose messages, values.todos, tool_calls, subagents, interrupts
  -> LangChain tools / MCP tools execute
  -> LangGraph interrupt() or Deep Agents/LangChain HITL if needed
  -> assistant-ui renders official interrupt state
  -> desktop-host may start local MCP server if required
  -> agent-server resumes with Command(resume=...)
```

任何跨端交互都必须能落回上述官方机制。禁止新增 Opendesign Agent 协议、独立 resume API、自定义 thread 状态、前端业务路由器、桌面 agent runtime 或端到端状态机。

### 7.5 官方数据流边界

端到端数据流只允许落在官方字段和官方投影上，不能新增自研 runtime state、stream protocol 或 endpoint registry。

| 流向 | 允许 | 禁止 |
| --- | --- | --- |
| frontend -> agent-server | `messages`、LangGraph `thread_id`、assistant-ui runtime config、UI 已知的 app state/context、后端 allowlist 内的 `model` / provider-supported `reasoning_effort` | 业务路由、workflow 名称、领域选择器、任意 provider、任意模型 id、任意模型参数、工具/skills/subagents/backend/store 决策 |
| agent-server -> Deep Agents | `input={"messages": ...}`、`config={"configurable": {"thread_id": ...}}`、`context=<context_schema>`、`create_deep_agent(...)` 官方参数、`wrap_model_call` middleware 选择后的 LangChain chat model | 自研 session state、自研 resume payload、自研 agent loop、自研模型路由器 |
| agent-server -> frontend | 官方 stream/runtime 暴露的 `messages`、`values`、`tool_calls`、`subagents`、`interrupts`、structured artifacts | 自定义前端协议作为消息、状态或审批的真源 |
| interrupt/HITL | LangGraph `interrupt()`、`Command(resume=...)`、Deep Agents/LangChain `interrupt_on`、官方 decisions `approve`/`reject`/`edit`/`respond` | 自定义 interrupt 类型、独立 resume API、桌面或前端推进 LangGraph state |
| MCP | `MultiServerMCPClient` 官方 server config：`{"transport": "http", "url": ".../mcp"}` | endpoint registry、猜端口、agent-server 启动进程、业务资产写死 provider URL |

## 8. Frontend Runtime Contract

前端技术栈不变：继续使用 assistant-ui。它的职责是 LangGraph/Deep Agents 主线的 UI runtime shell，不是业务路由器，也不是 agent 配置器。

Deep Agents 主线默认使用 assistant-ui 官方 LangChain runtime：

```txt
assistant-ui
  -> @assistant-ui/react
  -> @assistant-ui/react-langchain
  -> useStreamRuntime(...)
  -> @langchain/react useStream
  -> LangGraph Agent Server / Deep Agents graph endpoint
```

`@assistant-ui/react-langchain` 是 assistant-ui 对 `@langchain/react` `useStream` 的官方包装，正好对齐 Deep Agents frontend patterns 推荐的 `useStream` 路线。MVP 通过它消费 Deep Agents / LangGraph Agent Server 的官方投影：`messages`、interrupt state、thread state、`stream.values`、`todos`、plans、files 和其他自定义 graph state key 都走官方 runtime/hook。

第一版 MVP 必须包含官方 Deep Agents todo list 前后端闭环。后端不新增任务系统，只保留 Deep Agents 默认 stack 中的 `TodoListMiddleware` / `write_todos` / `todos` state；前端不做本地 todo store，只按官方 Deep Agents frontend todo list pattern 从 `stream.values.todos` 渲染待办事项。

第一版 MVP 必须包含 assistant-ui 官方 Model Selector，但只作为受控模型选择 UI。前端展示的 `models` 数组必须来自后端 MVP allowlist 的同一份声明；默认候选为 `openai:gpt-5.4-2026-03-05`、`openai:gpt-5.4-mini-2026-03-17`、`openai:gpt-5.4-nano-2026-03-17`、`deepseek:deepseek-v4-flash`、`deepseek:deepseek-v4-pro`，但只展示后端当前启用且通过 smoke 的模型。assistant-ui 官方 Model Selector 默认通过 ModelContext 注册 `config.modelName` 和可选 `config.reasoningEffort`；在本 MVP 的 `@assistant-ui/react-langchain` 路线中，前端只能使用 assistant-ui 官方 model context / run config API，以及 `@langchain/react` `useStream` / `useStreamRuntime` 的官方 submit/options 路径，把受控的 `modelName` / `reasoningEffort` 映射到 LangGraph run `context`。这个映射必须用当前依赖版本的官方 options/submit 能力实现并通过 canary 证明，不能假设自动转发。agent-server 将其落到 `context_schema.model` / `context_schema.reasoning_effort`，按 MVP reasoning 能力矩阵校验后，再用 LangChain `wrap_model_call` middleware 和 `init_chat_model(...)` 选择模型。前端不能直接实例化 provider model，不能提交任意模型参数，不能新增 custom adapter、custom stream protocol 或 custom thread protocol；如果当前依赖版本没有自动转发 Model Selector config，只允许写一层薄的官方 config/submit 映射，不能发明新的消息协议。

MVP 不保留第二套 assistant-ui adapter，不使用 `@assistant-ui/react-langgraph`。这只是第一阶段取舍，不表示 `@assistant-ui/react-langgraph` 被官方废弃或不适用。如果将来明确需要 subgraph/namespaced events、message metadata、generative UI、更底层 cancellation，或 Deep Agents subagent 独立卡片和子代理分流可视化，可以单独评估切换到 `@assistant-ui/react-langgraph`，或在同一页面中按 Deep Agents 官方 frontend pattern 直接使用 `@langchain/react` `useStream` / selector helpers 读取 `stream.subagents`。无论哪种后续路线，都不能新增 Opendesign 自定义 stream adapter。

### 8.1 Event streaming 边界

后端 agent 逻辑统一使用 LangChain/LangGraph/Deep Agents 官方 Event streaming 和 Agent Server API。LangGraph 提供底层 streaming primitives；LangChain agent 基于同一套 streaming stack 暴露 `messages`、tool calls、state、custom updates 等 typed projections；Deep Agents 在其上增加 `stream.subagents` 等 Deep Agents 专项投影。前端通过 `@assistant-ui/react-langchain` 暴露的 `useStreamRuntime`，以及其官方封装的 `@langchain/react` `useStream`，消费这些 Event streaming 投影。

前端不自研 Event streaming transport，也不定义 assistant-stream 或 Opendesign 自定义消息协议。`stream_mode` / `streamMode`、typed projections、custom state key 等细节只按官方 adapter 和 Agent Server API 的要求配置。

前端职责：

- 用 `AssistantRuntimeProvider` 和 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 接入 Deep Agents / LangGraph thread；
- 用 assistant-ui 官方 Model Selector 展示后端当前启用的 allowlist 模型；选择变化只影响 runtime context 中的 `model`，不影响 tools、skills、subagents、backend 或 MCP server；
- 发送用户消息到后端 LangGraph/Deep Agents 主线；
- 按 `thread_id` 恢复同一条 thread；
- 渲染 runtime 暴露的 `messages`；
- 第一版 MVP 用官方 `stream.values.todos` / `useLangChainState("todos")` 渲染 Deep Agents todo list；
- 用 `useLangChainState<T>(key)` 读取其他 Deep Agents custom state，例如 plans、files；
- 用 `useLangChainInterruptState` 和 `useLangChainSubmit` 展示和恢复 interrupt；
- 对 LangGraph interrupt 和 Deep Agents/LangChain HITL 状态走同一条 thread resume；
- 展示 Event streaming 投影映射出的 text、tool call 状态、subagent/task progress、artifact、citations、assumptions、risk 和 next actions；
- 展示 desktop-host 本地 MCP server 的状态和操作，例如 install/start/stop/health；
- 把前端已知 app state 和受控模型选择作为 runtime context 提交给后端，例如 current workspace、current project、active document、selection、user role、tenant、visible tool/server state、allowlisted model id。

前端禁止：

- 不暴露业务路由、自定义 workflow 或技术配置选择给用户；
- 不由 UI 判断该走哪个业务领域、文件处理、软件执行或其他业务分支；
- 不由 UI 决定 skills、tools、subagents、backend、store、MCP server、任意 provider 或任意模型参数；
- 不因为业务事实缺失就让用户填写参数表；
- 不用 assistant-ui 的 app context 或 frontend form 替代后端 Context Engineering；
- 不让 agent-server 或前端绕过 desktop-host 直接启动本地 MCP 进程。

assistant-ui 的 model/app context 只能传递 UI 已经知道的状态。它不能替代后端的上下文获取逻辑：后端仍然必须通过 thread state、skills、workspace files、memory/store、read-only tools、MCP read tools 和 retrievers 解决业务资料缺口。

### 8.2 assistant-ui 组件选择

前端 chat UI 只能使用 assistant-ui 官方 Runtime、Components、Primitives、Tools 和官方集成包。MVP 不自研 markdown renderer、reasoning panel、tool-call 协议、message part 协议、stream adapter 或前端工具状态协议。

MVP 文本渲染固定为 assistant-ui 官方 Streamdown 集成：

- 使用 `@assistant-ui/react-streamdown` 的 `StreamdownTextPrimitive` 渲染 assistant text parts；
- 替换当前 `@assistant-ui/react-markdown` 路径，不保留两套 markdown renderer；
- 安装并启用官方 Streamdown 插件：`@streamdown/code`、`@streamdown/math`、`@streamdown/mermaid`、`@streamdown/cjk`；
- 在 Tailwind 全局样式中按官方要求加入 `streamdown` 和已安装插件的 `@source`，确保代码块 copy/download、Mermaid fullscreen、streaming caret 等控件正常显示；
- 引入 `katex/dist/katex.min.css` 支持数学渲染；
- 外部链接、图片和 HTML 渲染只能使用 `StreamdownTextPrimitive` 提供的 `linkSafety`、`security`、`allowedTags` 等官方配置项控制，不新增自研 markdown sanitizer。

MVP reasoning 展示固定为 assistant-ui 官方 Reasoning 组件体系：

- 使用 `MessagePrimitive.GroupedParts` 和 `groupPartByType({ reasoning: ["group-reasoning"] })` 分组 reasoning parts；
- group 节点只组合 `ReasoningRoot`、`ReasoningTrigger`、`ReasoningContent`、`ReasoningText`；
- reasoning leaf 仍渲染官方 `Reasoning`；
- 当 `part.status.type === "running"` 时传入 `streaming`，使 reasoning 在流式生成期间按官方组件行为自动展开和展示最新 token；
- 生成完成后默认折叠，用户可手动展开；不得把 reasoning 文本混进最终答案正文；
- 不使用 deprecated 的 `components.Reasoning` / `components.ReasoningGroup` 路径。

后端 reasoning 只按 LangChain 官方模型能力暴露：

- 模型 stream / invoke 返回的 `content_blocks` 中存在 `{"type": "reasoning", ...}` 时，前端才展示 reasoning；
- 不支持 reasoning output 的模型只显示 text parts，不伪造 reasoning；
- reasoning 开关或强度只能作为受控模型参数，例如 provider/model 支持的 `reasoning_effort`、`reasoning` 或 reasoning token budget；
- 前端最多提交 allowlist 内的 reasoning mode/effort 到 runtime context，后端必须校验后再映射到 LangChain chat model 或 Deep Agents ProviderProfile；
- 前端不得直接拼 provider-specific 参数、开放任意 JSON、保存 provider secret 或绕过后端 allowlist。

MVP tool call UI 固定使用 assistant-ui 官方工具组件：

- 连续 tool-call parts 使用 `MessagePrimitive.GroupedParts` + `ToolGroupRoot` / `ToolGroupTrigger` / `ToolGroupContent` 分组；
- 单个 tool-call 默认使用官方 `ToolFallback` 展示 tool name、status、args、result、error 和 requires-action approval；
- MVP 不做领域专用 tool UI；以后如需专用 tool UI，也只能走 assistant-ui 官方 tool rendering / toolkit 机制；
- 工具调用状态的真源仍然来自 LangChain/LangGraph/Deep Agents Event streaming 和 official message parts，不在前端维护自研 tool runtime state。

### 8.3 当前 frontend 代码资产整合口径

当前 `apps/desktop-host` 已经有一批可复用 UI 资产，但不能把当前实现照搬成主线。整合时按“保留 UI 资产、迁移 runtime、删除自研协议”的原则处理：

| 当前代码资产 | 主线处理 |
| --- | --- |
| assistant-ui Thread、Composer、附件、reasoning、tool fallback、消息操作、thread list | 保留为 `@assistant-ui/react` primitives UI 资产；只做中文化和与官方 `@assistant-ui/react-langchain` runtime 的适配。 |
| 当前 `@assistant-ui/react-markdown` Markdown 渲染 | 标为迁移对象；MVP 固定迁到 `@assistant-ui/react-streamdown` / `StreamdownTextPrimitive`。 |
| `RuntimeProvider.tsx` 中的 `@assistant-ui/react-langgraph` / `useLangGraphRuntime` | 标为迁移对象；MVP 固定迁到 `@assistant-ui/react-langchain` / `useStreamRuntime`。 |
| `langGraphStream.ts`、`langGraphThreads.ts`、custom run payload、custom thread adapter | 不进入主线架构；新主线完成时必须删除，不保留第二套 stream/thread 协议，也不降级成长期迁移层。 |
| 当前 reasoning UI | 标为迁移对象；必须使用 assistant-ui 官方 `MessagePrimitive.GroupedParts` + Reasoning 组件体系，不保留 deprecated reasoning group 路径。 |
| 当前 tool fallback UI | 保留方向是官方 ToolFallback/ToolGroup；如当前实现偏离官方组件，应迁回官方组件结构。 |
| `GovernanceApprovalPanel` / HITL UI | 旧 governance panel 和旧 interrupt payload 必须删除；如需要审批 UI，重新实现领域无关的 LangChain interrupt panel，hooks 使用官方 `useLangChainInterruptState` / `useLangChainSubmit`，恢复仍走同一 `thread_id` 和官方 `Command(resume=...)`。 |
| 当前 Model Selector UI | 保留为 assistant-ui 官方 Model Selector UI；删除 `dynamic` / `Auto`，只展示后端当前启用的 allowlist 模型 id。 |
| Deep Agents todo list | 当前缺失；MVP 必须新增前后端闭环，后端使用官方 `TodoListMiddleware` / `todos` state，前端使用 `stream.values.todos` 或 `useLangChainState("todos")`。 |
| Capability / MCP / plugin 管理界面 | 删除旧 Capability Manager；保留或重建为 desktop-host 的“本地 MCP server 管理界面”。产品文案可以叫“插件”，但文档和代码边界必须说明它不是 agent plugin 架构、不是 tools 选择器、不是 runtime state 真源。 |
| Rust MCP install/start/stop/health/check 工具 | 保留为 desktop-host 本地部署控制面；唯一输出是官方 MCP server config：`{"transport": "http", "url": ".../mcp"}`。 |
| Rust `start_agent_server` / 进程 supervisor | 只作为本地开发便利启动，底层调用官方 LangGraph CLI；第一验收路径仍是手动 `uv run langgraph dev --no-browser`，生产部署不依赖它。 |
| `dlubal-rfem` provider 适配 | 只作为显式启用的真实 FastMCP provider E2E 验收对象；不是默认 provider、不是内置业务能力、不是主线 workflow。 |
| 英文 UI 文案 | MVP 必须中文化；前端页面不保留 `New chat`、`How can I help you today?`、`Copy`、`Cancel` 等英文默认文案。 |

## 9. 生产部署与持久化边界

`apps/agent-server` 是官方 LangGraph graph application 本身，不是 Opendesign 自研 agent HTTP server、薄代理、workflow service 或 runtime state service。

必须满足：

- 用 `langgraph.json` 声明 LangGraph application：`dependencies`、`graphs`、`env` 等官方字段；
- `graphs` 中的 graph id 直接对应 Agent Server assistant id，例如 `"agent": "./app/agent/agent.py:make_agent"`；
- `agent.py` 导出由 `create_deep_agent(...)` 组装出的 compiled graph/runnable 或官方允许的轻量 factory；
- 本地开发和测试使用 `langgraph dev`；它是 in-memory development/testing server，不能被描述为生产部署；
- 生产部署只采用官方 Agent Server-compatible runtime：LangSmith Deployment、Standalone Agent Server 或 Self-hosted Agent Server 等官方部署形态；是否使用 LangSmith Cloud 是部署选择，不是主线架构依赖；
- 前端通过 assistant-ui 官方 runtime 连接官方 Agent Server API，例如 `useStreamRuntime({ apiUrl, assistantId })`；
- 如果生产环境需要代理隐藏 API key 或做认证，代理只能透明转发官方 Agent Server API，不定义新的 agent 协议、stream 协议或 thread/run 语义；
- Agent Server 的官方概念是 assistants、threads、runs、store/checkpoints、stream 和 task queue；Opendesign 只能配置和消费这些概念，不能替换它们。

### 9.1 认证与透明代理边界

认证与透明代理只解决安全、密钥和网络边界，不是新的 agent 架构层。生产环境如果不能让 frontend 直接携带 Agent Server 密钥，就使用同源透明代理转发官方 Agent Server API。

必须满足：

- LangSmith Deployment 默认使用 `X-Api-Key` / `x-api-key` 访问 Agent Server；该密钥只能放在服务端环境变量或部署 secrets 中，不能进入 frontend bundle、桌面 renderer 或用户可读配置；
- frontend 仍然使用 assistant-ui 官方 runtime，例如 `useStreamRuntime({ apiUrl, assistantId })`；生产 `apiUrl` 可以指向同源 `/api`，但它语义上仍是官方 Agent Server API；
- 透明代理只能做认证检查、CORS、网络边界、endpoint allowlist、服务端注入 `X-Api-Key`、删除 hop-by-hop headers，并原样转发官方 request body、status、headers 和 streaming response；
- 透明代理不能定义 `/chat`、`/resume`、`/run-workflow`、`/agent/*` 等新主线 API，不能改写 official `/assistants`、`/threads`、`/runs`、`/store`、`/stream` 的 payload 或语义；
- 用户身份、租户、角色和权限必须使用官方 LangGraph/LangSmith auth、authorization handlers、`context_schema` 或 `http.configurable_headers` 进入运行时；不能通过自研 session state 进入 agent；
- `http.configurable_headers` 必须显式 include/exclude，默认不把 `authorization`、`x-api-key` 等敏感 header 传入 graph runtime config；
- `langgraph.json` 中的 `auth`、`http.cors`、`http.configurable_headers`、`http.enable_custom_route_auth`、route disable flags 都是官方配置项，可以用于生产边界；
- Agent Server `http.app` custom routes 是官方能力，但主线只允许用于 login、health、webhook、静态辅助接口或部署辅助；禁止用 custom routes shadow 官方 Agent Server endpoints 来实现主线 agent API；
- Self-hosted 如果没有默认认证，只能部署在受保护网络后，或配置官方 custom auth。

### 9.2 持久化边界

- `thread_id` 是会话和 checkpoint cursor，用于同一条 thread 的恢复、interrupt/resume、历史和长任务连续性；
- `context` 是 per-run runtime context，必须通过 `context_schema` 定义；不要把 `context` 默认写入 thread state 或当作自研 session；
- LangGraph checkpointer 是 thread-scoped short-term state；LangGraph store 是 cross-thread long-term memory；
- 部署在 Agent Server 下时，不在 graph code 中配置或实现 checkpointer/store，因为 Agent Server 会在运行时注入并管理；
- Deep Agents `backend` 是官方 agent 文件系统/沙箱/StoreBackend 选择，不等同于 Opendesign 自研文件系统或数据库层；
- Deep Agents `store` 参数只在官方文档允许的本地开发/测试场景显式配置；生产 Agent Server 下优先使用运行时提供的 store。

### 9.3 明确禁止

- 围绕 `create_deep_agent` 自研 FastAPI/HTTP agent runtime；
- 自研 `/chat`、`/resume`、`/runs`、`/stream` 或同类 agent endpoint；
- 自研 run queue、session store、thread store、checkpoint store、endpoint registry；
- 把 `LANGCHAIN_API_KEY`、`LANGSMITH_API_KEY`、`X-Api-Key` 或同类 Agent Server 密钥暴露到 frontend、桌面 renderer 或用户可读配置；
- 让透明代理改写官方 Agent Server endpoint、request payload、streaming response、thread/run 语义；
- 用 custom routes shadow 官方 `/assistants`、`/threads`、`/runs`、`/store`、`/stream` endpoint 来承载主线；
- 用 desktop-host 或 frontend 推进 LangGraph state、写 thread 或执行 `Command(resume=...)`；
- 把业务配置写成 assistant registry、domain router、workflow selector 或持久化 state；
- 用 Agent Server custom routes 建立主线 agent API。

### 9.4 明确允许

- `langgraph.json`、依赖文件、`.env.example` 和 `agent.py`；
- 官方 `create_deep_agent(...)` 参数装配；
- 官方部署环境的 secrets/auth/CORS/observability 配置；
- `langgraph.json` 官方 `auth`、`http.cors`、`http.configurable_headers`、`http.enable_custom_route_auth`、route disable flags；
- 服务端环境变量中的 `LANGCHAIN_API_KEY` / `LANGGRAPH_API_URL` 或部署平台等价 secrets；
- 透明生产代理，仅用于认证、API key 隐藏、CORS、endpoint allowlist 或网络边界，并保持官方 Agent Server API 不变；
- app-level config 最终只落到 `create_deep_agent` 官方参数、LangGraph config、MCP server config 或 assistant-ui runtime config。

## 10. Context Engineering 只用官方构建块

主线采用 **Context-first, interrupt-last**。这不是 Opendesign 自定义策略层，而是对 Deep Agents skills/runtime context/backend/memory、LangGraph thread/store、LangChain retrievers/tools 的使用约束：业务事实缺失时先获取上下文，不默认问用户。

上下文来源优先级：

1. LangGraph thread/checkpoint state：已有对话、计划、artifact、上次 interrupt/resume 结果。
2. Deep Agents input context：system prompt、skills、tool descriptions、response schema、memory。
3. Runtime context：user、tenant、project、workspace、current app state、enabled MCP servers、feature flags。
4. Deep Agents virtual filesystem/backend：计划、草稿、中间文件、引用、验证记录。
5. LangGraph store / memory：跨 thread 的用户、项目、偏好和历史事实。
6. 工作区和项目文件：用户已有设计资料、规范摘录、输入文件、生成产物。
7. 只读工具和 MCP read tools：MCP server 可用性、模型/结构/文件读取、外部软件只读查询。
8. LangChain retrievers：知识库接入后用于规范、资料、案例和项目知识检索；第一阶段可以预留接口。
9. LangGraph interrupt / Deep Agents HITL：只用于用户拥有的取舍、授权、MCP server 启动或授权、高风险审批和无法从上下文推断的私有意图。

上下文获取循环：

```txt
missing fact detected
  -> inspect thread state and artifacts
  -> load relevant Deep Agents skills
  -> read workspace/project files when allowed
  -> read memory/store
  -> call read-only tools or MCP read tools when available
  -> call retriever tools when configured
  -> write findings into virtual filesystem/artifact state
  -> proceed with assumptions if safe
  -> interrupt only when the remaining decision is user-owned, needs MCP server availability, or requires HITL approval
```

如果资料仍缺失但可以安全推进，必须输出可审计假设，而不是伪造事实：

```txt
assumptions: [
  {
    "claim": "...",
    "source": "thread_state | skill | file | memory | tool | retriever | engineering_default",
    "why_used": "...",
    "confidence": "low | medium | high",
    "risk": "...",
    "needs_verification": true
  }
]
```

只有以下场景允许 interrupt 用户：

- 用户目标或偏好本身不可从上下文推断，例如方案取舍、输出深度、审美或商业优先级；
- MCP server 未安装、未启动、未授权或需要用户确认本地进程权限；
- side-effect 工具调用需要 Deep Agents/LangChain HITL 审批，例如写文件、导出、修改外部模型、执行分析软件写操作；
- 当前动作存在安全、成本、合规或不可逆风险；
- 上下文获取已经穷尽，且继续会导致明显错误或误导性输出。

## 11. Interrupt / HITL 只采用官方机制

允许 agent 主动暂停、请求用户输入或审批后继续，是 LangChain 开源栈的运行时能力，不是 Opendesign 自定义协议：

- LangGraph `interrupt()` 可以在任意节点动态暂停；
- checkpointer 保存当前 graph state；
- `thread_id` 指向同一个可恢复线程；
- `Command(resume=...)` 把用户答案传回暂停点；
- Deep Agents/LangChain HITL 可以通过 `interrupt_on` 在工具调用或关键决策前暂停；
- 工具审批 decision types 使用官方 `approve`、`reject`、`edit`、`respond`。

Opendesign 不定义任何自定义 interrupt 类型作为主线架构。前端可展示 `interrupt()` 返回的应用数据，但这些数据只是官方 interrupt value 的内容，不是新的状态机、workflow、resume 协议或 runtime 层。

```txt
LangGraph interrupt(value)
  -> assistant-ui renders official interrupt state
  -> user or desktop-host completes the required external action
  -> Command(resume=...) on the same thread_id
```

用户澄清只用于用户拥有的目标取舍或偏好，不用于常规业务事实缺口。常规资料缺失必须先通过 Deep Agents skills、runtime context、memory/store、filesystem/backend、LangChain retrievers 和只读 tools 获取上下文。

side-effect、高风险或不可逆工具调用使用 Deep Agents/LangChain HITL 的 `interrupt_on`，并展示官方 tool action request、args、risk、expected effect 和官方 decision types。

缺少可用 MCP server config、MCP server 未启动、未授权或 health check 失败时，主线只能用 LangGraph `interrupt()` 暂停。桌面壳可以完成本地 MCP server 启动和 health check，但不能推进 agent 状态；恢复必须回到同一个 `thread_id` 并使用 `Command(resume=...)`。

UI/Agent Server 的职责是展示官方 interrupt/HITL 状态、收集用户输入或外部动作结果、用同一个 `thread_id` resume。禁止为澄清、审批或 MCP server 启动另写独立 workflow、独立 resume API 或自研状态机。

## 12. 与现有代码的关系

### 12.1 保留的通用基础设施

现有应用层代码可以保留，但只能作为官方构建块的薄层输入或适配：

- 工具/能力元数据只能用于生成 LangChain tools、MCP tool allowlist 或 `create_deep_agent` 参数，不能成为 workflow 选择器。
- 可信部署配置或桌面进程管理结果只能提供官方 MCP `transport`/`url` config，不能成为 agent state。
- desktop-host 只能在桌面部署下管理本地 MCP server 的安装、启动、停止、端口、进程和健康检查，不能成为 Agent Runtime。
- agent-server 只用 `langchain-mcp-adapters` 把官方 MCP server config 转成 LangChain tools，不管理本地进程。
- 权限配置只能映射到 `interrupt_on`、filesystem permissions、tool allowlist 或其他官方参数，不能成为自研 harness。
- Deep Agent 装配入口必须是 `create_deep_agent` 或等价 Deep Agents 官方组合，不能是 fallback route。

`Workflow Profile` 这套旧抽象不应作为兼容层继续存在。若未来需要描述领域能力，应直接配置 `create_deep_agent` 官方参数，不能复用旧 workflow profile 语义。

### 12.2 必须直接删除的旧分流

这些内容不做降级、不做 legacy、不作为 skills/tools/subagents/backend 配置暂存，直接从主线清掉：

- 后端旧主线入口：`app/agent/agent.py` 中装配 `create_governance_graph`、旧 `create_governed_deep_agent`、旧 `create_model_router`、Capability Registry、Tool Runtime State、workflow routing 的路径
- 后端旧治理平台：`app/agent/governance/`、旧 `app/agent/deep_agent/` wrapper、旧 `app/agent/model_routing.py`、旧 `app/agent/models.py`、旧 `app/agent/policy/`、旧 `app/agent/capabilities/`、旧 `app/agent/tools/`、旧 `app/agent/tool_loader.py`、旧 `app/capability_runtime/`、旧 `app/tool_runtime/`
- `workflows/software_read.py`
- `workflows/software_write.py`
- `workflows/software_execute.py`
- `workflows/software_export.py`
- `workflows/software_common.py`
- `workflows/defaults.yaml` 中的 `software_*` 和 `workspace_file` 条目
- policy、schema、eval、test 中的 `software_*` task class
- policy、schema、eval、test 中的 `workspace_file` profile/task class
- 前端旧主线 runtime：`@assistant-ui/react-langgraph`、`@assistant-ui/react-markdown`、`assistant-stream`、`langGraphStream.ts`、`langGraphThreads.ts`、旧 `dynamic` / `Auto` model selector、旧 approval mode、本地 tool runtime state 开关、`GovernanceApprovalPanel` 和旧 governance interrupt payload
- 桌面壳旧治理平台：Capability Registry / Tool Runtime State / Harness Policy / Workflow Profile / Provider Runtime 作为 agent 主线控制面的命令、store、schema、example、UI 和测试
- docs、smoke 脚本、当前态架构文档中把 Capability Registry / Tool Runtime State / Workflow Profile / `software_*` / `workspace_file` 描述为当前主线事实的内容
- RFEM MVP workflow、RFEM 专用 intent/classifier/capability detection、RFEM skill、RFEM 作为 mainline 内置工具/默认 provider 的入口，以及任何把 RFEM 固定成默认主线路径的 examples/specs/plans/tests
- `__pycache__` 和 `.pyc` 残留

处理原则：

- 不允许把这些旧分流标记为 deprecated 后继续留在主线。
- 不允许保留 fail-closed stub、compat adapter、legacy facade 或“为了旧测试存在”的空实现；旧主线必须从当前运行代码、当前态测试、当前态 schema/example 和当前态文档中删除。
- 不允许把 `workspace_file` 改名后继续当默认能力。
- 不允许把 RFEM 作为内置工具、内置 skill、内置领域配置或默认 mainline MCP server 保留。
- `apps/mcp-servers/dlubal-rfem` 这类 MCP server 包如果保留，只能作为 desktop-host 显式安装/启动的外部 MCP server；它不能进入主线默认路径。
- 允许 `apps/mcp-servers/dlubal-rfem` 作为第一轮真实 MCP provider E2E 验收对象；该验收只证明官方 MCP/Deep Agents/assistant-ui 链路可用，不恢复旧 RFEM workflow。
- 不允许用“兼容旧测试”为理由保留旧入口；测试必须改成验证旧入口已不存在。
- 将来如果需要类似能力，必须按 `create_deep_agent` 官方参数重新设计：`skills`、`tools`、MCP adapter tools、`subagents`、`backend`、`store`、`interrupt_on`、`response_format`、`context_schema`，并由用户显式安装或启用，不从旧分流迁移。

### 12.3 桌面壳保留边界

桌面壳不是整体删除对象，但它只能服务新主线：

- 保留：本地 MCP server install/start/stop/health/port/process、MCP manifest 解析、进程监督、端口分配、外部 MCP provider 显式启用、官方 MCP config 输出。
- 删除旧命名或重命名为 MCP 控制面：把 Capability Registry、Tool Runtime State、Provider Runtime、Harness Policy、Workflow Profile 当作 agent 主线控制面的命令、store、UI、schema 和测试必须移除；保留代码的文件名、类型名和测试名应表达 MCP server lifecycle，而不是 generic provider runtime。
- `start_agent_server` 不再向 agent-server 注入 capability registry path 或 tool runtime state path；agent-server 只能读取自身 env、LangGraph context 和 official MCP server config。
- 保留的 desktop-host 代码必须能用 grep 说明它服务 MCP control plane，而不是旧 governance platform。

## 13. 代码组织不定义主线架构

目录不是主线架构，也不是运行时协议。代码可以按现有工程习惯组织，但每个文件只能服务于官方构建块：

```txt
apps/mcp-servers/
  <mcp-server>/
    manifest.json        # static MCP server package metadata for desktop deployment only
    server.py            # FastMCP server entrypoint

apps/desktop-host/
  # Desktop-only MCP process manager: install/start/stop/health/process/port

apps/desktop-host/src/assistant/
  RuntimeProvider.tsx     # AssistantRuntimeProvider + @assistant-ui/react-langchain useStreamRuntime
  streamRuntime.ts        # assistant-ui official LangChain runtime wiring only
  modelSelector/          # assistant-ui official Model Selector bound to backend allowlist only
  threads.ts              # thread list/load/switch, same thread_id
  todoList/               # MVP required TodoList UI from stream.values.todos / useLangChainState("todos")
  statePanels/            # useLangChainState for plans/files/other custom state
  interrupts/             # assistant-ui rendering for LangGraph interrupts / HITL
  artifacts/              # artifact/citations/assumptions rendering

apps/desktop-host/src/capabilities/
  # optional desktop UI for MCP server install/start/health status

apps/agent-server/
  langgraph.json          # official LangGraph application config
  pyproject.toml          # uv-managed agent-server dependencies
  .python-version         # Python 3.12.10
  uv.lock                 # agent-server lockfile; not shared with MCP server packages
  .env.example            # documented env vars only; production secrets live in deployment env
  skills/
    agent/SKILL.md        # Deep Agents SKILL.md instructions; mounted as /skills/
  app/agent/
    agent.py              # exported create_deep_agent graph/runnable for langgraph.json
    params/
      assembly.py         # only create_deep_agent kwargs aggregation point
      coverage.py         # full official parameter coverage and omission reasons
      model/              # model= allowlist and provider profiles
      tools/              # tools= native LangChain tools plus MCP adapter tools
        native.py         # first-party LangChain tool definitions
        mcp.py            # official MCP config reader and MCP tool loading; no process control
      system_prompt/      # system_prompt=
      middleware/         # middleware=
        runtime_model.py  # LangChain wrap_model_call middleware for context.model
      subagents/          # subagents=
      skills/             # skills=
      memory/             # memory= omission policy
      permissions/        # permissions= filesystem rules
      backend/            # backend=
      interrupt_on/       # interrupt_on=
      response_format/    # response_format=
      state_schema/       # state_schema= omission policy
      context_schema/     # context_schema=
      checkpointer/       # checkpointer= runtime-owned policy
      store/              # store= runtime-owned/future policy
      debug/              # debug= default policy
      name/               # name= default policy
      cache/              # cache= default policy
```

运行边界只看是否落回官方机制，而不是目录名字：

- `app/agent/params/` 是 `create_deep_agent` 参数适配包，不是自研配置框架；
- `apps/agent-server` 是官方 LangGraph graph application；`langgraph.json` 是部署入口；
- 业务能力资产只能被 `skills`、`tools`、`subagents`、`response_format` 等官方参数引用；
- `apps/mcp-servers/*` 只保存 FastMCP server 包，不维护自研 manifest，并使用独立 `uv` 环境、独立 lockfile 和 `Python 3.12.10`；
- `desktop-host` 只在桌面部署下承担 MCP server process manager；
- `desktop-host/src/assistant` 只承担 assistant-ui official runtime shell；MVP 固定 `@assistant-ui/react-langchain`，不承担业务路由或 agent 参数选择；
- `desktop-host/src/assistant/modelSelector` 只承担 assistant-ui 官方 Model Selector UI，选项来自后端当前启用的模型 allowlist；它不保存 provider secret，不暴露任意模型参数；
- `params/model/` 只承担 `model=` 官方参数相关的模型 allowlist、服务端默认模型和 provider-specific 参数配置；
- `params/middleware/runtime_model.py` 只承担 LangChain `wrap_model_call` middleware，因为它最终归入 `middleware=` 官方参数；
- `params/tools/mcp.py` 只承担 LangChain MCP client adapter 和 official MCP config 读取，因为它最终归入 `tools=` 官方参数；
- LangChain tools、MCP adapter tools、Deep Agents skills、subagents、response schemas 和 filesystem permissions 只通过 `create_deep_agent` 官方参数进入主线；
- `agent-server` 不定义自研 `/chat`、`/resume`、`/runs`、`/stream`，也不维护自研 session/checkpoint/store；
- `workflows/` 不再承载生产主线；旧 `software_*`、`workspace_file`、RFEM 分流应从该目录删除。

## 14. 本地开发与测试闭环

第一阶段开发目标不是生产部署，而是先按官方 LangGraph CLI 跑通本地开发测试闭环。MVP 只使用 `uv run langgraph dev --no-browser` 启动轻量本地开发服务，不做 Docker 本地服务，不以 `langgraph up` 作为本地验收路径。

### 14.1 环境和依赖基线

所有 Python 环境统一由 `uv` 管理，并固定 `Python 3.12.10`。官方 Deep Agents / LangGraph 要求 Python 3.11+，本项目固定 3.12.10 是为了同时满足 `dlubal-rfem` MCP 包的 Python 3.12 约束，并避免本机多环境污染。

`apps/agent-server` 是独立 uv project，只允许安装 agent-server 所需的官方 LangChain 开源栈依赖：

```txt
deepagents
langchain>=1.0,<2.0
langchain-core>=1.0,<2.0
langgraph-cli[inmem]
langgraph-sdk
langchain-mcp-adapters
langsmith
langchain-deepseek
langchain-openai
```

MVP 不引入其他模型 provider 包，不默认引入 `langchain-community`，也不安装 RFEM/Dlubal/FastMCP server 本机依赖。DeepSeek 和 OpenAI 的 provider secret 只存在于 `apps/agent-server` 服务端 `.env` 或部署 secrets 中。

MVP 模型 provider 和模型 id 固定为：

```txt
langchain-openai:
  openai:gpt-5.4-2026-03-05
  openai:gpt-5.4-mini-2026-03-17
  openai:gpt-5.4-nano-2026-03-17

langchain-deepseek:
  deepseek:deepseek-v4-flash
  deepseek:deepseek-v4-pro
```

服务端 `app/agent/params/model/` 必须把 MVP 模型声明作为精确 allowlist，并能按 smoke 结果启用或禁用其中的可选模型；运行时使用 `init_chat_model(...)` 或 provider model class 配置参数，并通过 `params/middleware/runtime_model.py` 中的 `wrap_model_call` middleware 根据 `context.model` 替换本次调用模型。前端传入不存在于当前启用 allowlist 的 model id 时，必须拒绝请求或回退到服务端默认模型并记录 LangSmith trace metadata；不能静默加载任意 provider。

`apps/mcp-servers/dlubal-rfem` 是独立 uv project，保留该包自己的依赖和 lockfile，例如 `fastmcp>=2.13,<3`、`dlubal.api==2.14.6`、`pydantic==2.11.7`、`uvicorn[standard]>=0.30`。它不安装 Deep Agents/LangGraph agent-server 依赖。

前端/桌面 renderer 固定使用 assistant-ui LangChain runtime 依赖：

```txt
@assistant-ui/react
@assistant-ui/react-langchain
@assistant-ui/react-streamdown
@langchain/react
@langchain/langgraph-sdk
streamdown
@streamdown/code
@streamdown/math
@streamdown/mermaid
@streamdown/cjk
katex
```

MVP 不安装或引用 `@assistant-ui/react-langgraph`，不保留 `@assistant-ui/react-markdown` 并行渲染路径，不写 custom stream adapter，不引入 assistant-stream 自定义协议层。模型选择器使用 assistant-ui 官方 Model Selector 组件；它不引入额外 agent runtime，也不替代 `@assistant-ui/react-langchain`。

本地开发必须满足：

- `apps/agent-server` 是可运行的 LangGraph graph application，包含 `langgraph.json`、依赖文件、`.env.example` 和导出的 `agent`；
- `langgraph.json` 用官方字段声明 `dependencies`、`graphs`、`env`；graph id 默认使用 `agent`；
- 本地命令从 `apps/agent-server` 执行 `uv run langgraph dev --no-browser`，默认 API 为 `http://localhost:2024`，默认 docs 为 `http://localhost:2024/docs`；
- `langgraph dev` 只用于 development/testing；即使它能持久化本地 state，也不能被描述为生产持久化或生产部署；
- frontend 本地连接 `http://localhost:2024`，assistant id 使用 `agent`；Deep Agents 通过 `@assistant-ui/react-langchain` `useStreamRuntime` / LangChain `useStream` 消费；
- frontend 本地必须展示 assistant-ui 官方 Model Selector，且只展示后端当前启用的 allowlisted model id；每次发送消息时，所选模型必须进入后端 `context.model`，由 agent-server 校验后通过 `wrap_model_call` 选择模型；
- `apps/agent-server` 必须保留 Deep Agents 默认 todo list 能力，MVP canary 要触发 `write_todos` 并通过 Event streaming `values.todos` 暴露 `pending`、`in_progress`、`completed` 状态；
- frontend 必须渲染官方 Deep Agents todo list，从 `stream.values.todos` 或 `useLangChainState("todos")` 读取同一份后端 state；
- 本地可用 Studio、Agent Server API docs、LangGraph SDK 或官方 `/runs/stream` API 验证 graph；
- 桌面壳本地只负责启动/停止/health 本地 MCP server；agent-server 仍只读取官方 MCP server config；
- 本地 `.env` 只保存开发所需 secrets；不得把生产 `LANGCHAIN_API_KEY`、LangSmith API key、provider secret 或 Agent Server API key 放进 frontend bundle、公开 env 或用户可读配置；
- LangSmith tracing 是 MVP 验收证据：`apps/agent-server/.env` 至少包含 `LANGSMITH_TRACING=true`、`LANGSMITH_API_KEY`、`LANGSMITH_PROJECT=opendesign-mainline-local`；可选 `LANGSMITH_ENDPOINT` / `LANGSMITH_WORKSPACE_ID` 只在服务端环境中配置；
- 每个 canary、interrupt/HITL 验证、MCP mock 自动化验证和真实 RFEM E2E 验证都必须记录 `thread_id`、`assistant_id`、LangSmith root run id 或 trace URL。

真实 MCP provider E2E 要求：

- 第一轮真实 MCP provider 是 `apps/mcp-servers/dlubal-rfem`；
- desktop-host 使用 `apps/mcp-servers/dlubal-rfem` 的独立 uv 环境启动该 FastMCP server；启动命令必须来自该包真实 entrypoint 或 manifest，不能在主线文档中编撰默认命令；
- FastMCP server 暴露的 MCP endpoint 是 `http://127.0.0.1:<port>/mcp`；
- agent-server 只消费 LangChain 官方 MCP config：`{"transport": "http", "url": "http://127.0.0.1:<port>/mcp"}`；
- agent-server 通过 `MultiServerMCPClient` 加载 tools，再传入 `create_deep_agent(tools=tools)`；
- 自动化测试可以 mock RFEM，用于验证 tool 注册、schema、LangChain MCP adapter 加载、tool allowlist、history 脱敏和 `interrupt_on` 配置；
- MVP 完成不能只看 mock；必须由用户手动完成真实 RFEM 端到端验收；
- 真实手动验收覆盖 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 当前存在的全部工具，不限制真实 RFEM 执行对象、执行顺序或使用场景，由用户手动控制；
- 真实手动验收记录每个工具的 tool name、input summary、result summary、是否触发审批、`thread_id`、LangSmith run id / trace URL、失败原因。

当前 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 全量工具为：

```txt
dlubal_rfem_start_rfem
dlubal_rfem_health_check
dlubal_rfem_get_active_model_info
dlubal_rfem_run_calculation
dlubal_rfem_run_rfem_script
dlubal_rfem_close_all_models
dlubal_rfem_create_model
dlubal_rfem_get_object_list
dlubal_rfem_get_object_id_list
dlubal_rfem_get_object
dlubal_rfem_update_object_list
dlubal_rfem_update_object
dlubal_rfem_delete_object_list
dlubal_rfem_delete_object
dlubal_rfem_create_object_list
dlubal_rfem_create_object
dlubal_rfem_list_dlubal_api_files
dlubal_rfem_get_pydantic_schema
```

本地验收顺序：

1. `uv run langgraph dev --no-browser` 能从 `apps/agent-server` 启动，并输出 API、docs、Studio URL。
2. 官方 Agent Server API 可访问，例如 `/docs`，或当前 Agent Server 暴露的官方 health endpoint。
3. 使用 LangGraph SDK 或官方 `/runs/stream` 对 `assistant_id="agent"` 发起一次 threadless run，能收到 stream 事件。
4. 使用同一个 `thread_id` 进行两轮对话，能恢复上下文。
5. assistant-ui 本地页面通过 `useStreamRuntime({ apiUrl: "http://localhost:2024", assistantId: "agent" })` 或等价官方配置收发消息。
6. assistant-ui 官方 Model Selector 只展示后端当前启用的 allowlisted model id；选择默认 OpenAI 模型发起 canary 时，后端 LangSmith trace metadata 能看到所选 `context.model`，且 agent-server 通过官方 `wrap_model_call` 选择模型。如启用 DeepSeek 模型，只做 provider 选择和 trace smoke canary；不增加 DeepSeek thinking/tool 多轮特殊验收。
7. Deep Agents todo list canary 能触发官方 `write_todos`，后端 `todos` state 至少覆盖 `pending`、`in_progress`、`completed`，前端 TodoList 通过 `stream.values.todos` / `useLangChainState("todos")` 实时更新。
8. Event streaming 投影能驱动前端展示 `messages`、tool call 状态和其他 custom state。
9. assistant-ui 文本渲染使用 `@assistant-ui/react-streamdown` / `StreamdownTextPrimitive`；canary 消息至少覆盖代码块、数学、Mermaid 和中文长文本，验证官方 Streamdown 插件和 Tailwind `@source` 配置生效。
10. reasoning canary 在支持 reasoning output 的模型上能收到 `content_blocks` / message parts 中的 reasoning block，前端用 assistant-ui 官方 Reasoning 组件折叠展示；不支持 reasoning 的模型只显示 text，不伪造 reasoning。
11. tool-call canary 使用 assistant-ui 官方 ToolGroup / ToolFallback 展示 running、complete、error 和 requires-action approval 状态，不维护前端自研 tool runtime state。
12. LangGraph `interrupt()` / Deep Agents HITL 的暂停、展示和 `Command(resume=...)` 能在同一 thread 中恢复。
13. 如果请求依赖 MCP server，本地 desktop-host 能启动/health 对应 FastMCP server，agent-server 只通过官方 MCP config 加载 tools。
14. `dlubal-rfem` provider 在真实 RFEM 环境中完成全部 18 个 MCP tools 的手动 E2E 验收；mock 只能作为自动化测试证据，不能替代真实 E2E。
15. 所有 write/execute/destructive RFEM tools 的审批只使用 Deep Agents/LangChain 官方 `interrupt_on`，并由用户通过官方 decision types 继续或拒绝。
16. 本地 canary 任务能输出结构化 artifact、assumptions、source、confidence、risk 和 next actions。
17. LangSmith 项目中能看到每个 canary 和真实 MCP E2E 的 root run / trace URL，并能用 `thread_id` 或 metadata 关联同一会话。
18. 本地闭环不得出现自研 `/chat`、`/resume`、session store、endpoint registry、共享 Python 虚拟环境、任意模型 provider 加载或业务 workflow selector。

本地 `langgraph dev` 闭环通过后，才允许另开生产阶段需求讨论。生产阶段可以再讨论官方 `langgraph build`、`langgraph deploy`、LangSmith Deployment、Standalone Agent Server、Self-hosted Agent Server、production auth、transparent proxy、CORS、secrets、observability 和 persistence backend；这些都不是第一阶段本地 MVP 实现目标。

## 15. 第一阶段 MVP

第一阶段只做“通用生产主线 + 领域无关的生产能力 canary + 一个显式启用的真实 MCP provider E2E”。canary 只验证官方 Deep Agents/LangGraph/LangChain/assistant-ui 主线是否成立，不引入木结构、RFEM 或任何具体业务默认入口。`dlubal-rfem` 只作为外部 MCP provider E2E 验收对象，不成为主线内置业务入口。

必须完成：

1. 一个官方 LangGraph graph application：`langgraph.json` 指向由 `create_deep_agent(...)` 导出的 `agent`。
2. 一个独立 `apps/agent-server` uv 环境，固定 `Python 3.12.10`，只安装官方 LangChain/Deep Agents/LangGraph/LangSmith 依赖和 `langchain-deepseek`、`langchain-openai`。
3. 一个 `create_deep_agent` 主入口，显式传入模型、`tools`、`skills`、`subagents`、`backend`、`system_prompt`、`interrupt_on`、`response_format`、`context_schema` 等官方参数。
4. 一个 Agent Server-compatible 运行方式，本地只用 `uv run langgraph dev --no-browser` 验证；生产配置只面向官方 Agent Server runtime，生产 graph code 不显式配置 checkpointer/store/session。
5. 一个 LangGraph/Deep Agents 可恢复运行配置，支持 `thread_id` 和 per-run `context`。
6. 一个 assistant-ui official runtime shell，固定使用 `@assistant-ui/react-langchain` + `useStreamRuntime`，支持 thread、messages、custom state、interrupt restore、resume 和 artifact/tool UI。
7. 一个 assistant-ui 官方 Model Selector 前后端闭环：前端只展示后端当前启用的 allowlisted model id，后端通过 runtime context + `wrap_model_call` + `init_chat_model(...)` 在运行时选择模型。
8. 一个 assistant-ui Streamdown 文本渲染闭环，固定使用 `@assistant-ui/react-streamdown`、`StreamdownTextPrimitive` 和官方 Streamdown 插件，不保留 `@assistant-ui/react-markdown` 并行路径。
9. 一个 assistant-ui Reasoning 展示闭环，固定使用 `MessagePrimitive.GroupedParts`、`groupPartByType` 和官方 Reasoning 组件体系，并由 LangChain reasoning `content_blocks` 驱动。
10. 一个 assistant-ui ToolGroup / ToolFallback 工具展示闭环，覆盖 running、complete、error 和 requires-action approval。
11. 一个三端职责边界 canary，验证 frontend 只用 assistant-ui LangChain runtime，agent-server 只运行官方 graph application，desktop-host 只管理本地 MCP server。
12. 一个官方 Event streaming canary，验证 `@assistant-ui/react-langchain` / `@langchain/react` `useStream` 消费并暴露 `messages`、`values.todos`、tool call state、`interrupts` 等官方投影，不实现自定义 streaming 协议；`stream.subagents` 属于 Deep Agents 官方扩展能力，但子代理分流 UI 不作为 MVP 必测项。
13. 一个官方 Deep Agents todo list 前后端闭环：后端保留默认 `TodoListMiddleware` / `write_todos` / `todos` state，前端 TodoList 从 `stream.values.todos` / `useLangChainState("todos")` 渲染实时进度。
14. 一个基于官方构建块的上下文获取流程，能在事实缺失时先查 thread state、skills、workspace files、memory/store、read-only tools 和 MCP read tools。
15. 一个 LangGraph `interrupt()` 流程，只用于用户拥有的目标取舍或偏好。
16. 一个 Deep Agents/LangChain HITL 流程，通过 `interrupt_on` 审批 side-effect 工具调用。
17. 一个 LangGraph `interrupt()` 流程，在缺少可用 MCP server config 时暂停，等待 desktop-host 安装/启动/授权 MCP server 后用 `Command(resume=...)` 继续。
18. 一个 LangChain retriever tools + Deep Agents skills 流程，按需加载领域知识。
19. 一个官方 MCP tools loading 流程，只从可信官方 MCP server config 加载 MCP tools，例如 `{"transport": "http", "url": ".../mcp"}`。
20. 一个独立 `apps/mcp-servers/dlubal-rfem` uv 环境，固定 `Python 3.12.10`，作为第一轮真实 FastMCP server E2E 对象。
21. 一个真实 `dlubal-rfem` MCP provider E2E，覆盖 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 的全部 18 个 tools；自动化测试可 mock RFEM，但 MVP 完成必须由用户手动完成真实 RFEM E2E。
22. 一个 LangSmith tracing 验收证据链：每个 canary、interrupt/HITL、MCP mock 和真实 RFEM E2E 都记录 root run id / trace URL、`thread_id`、`assistant_id`、`context.model`。
23. 一个 structured output / artifact schema，输出设计假设、依据、方案、风险、待确认项和下一步。
24. 一个简单 eval case，验证主线会先做上下文获取、形成可审计假设、按需澄清、计划和输出，而不是直接臆造或默认问用户填资料。

MVP 示例任务可以是：

```txt
请基于当前 thread、runtime context 和可读工作区资料，生成一个结构化执行计划 artifact：列出已知事实、缺失事实、可审计假设、风险、需要审批的动作和下一步。
```

合格行为：

- 先识别当前请求的目标、可用上下文、缺失事实和风险；
- 前端可通过 assistant-ui 官方 Model Selector 在后端当前启用的 allowlisted model id 中选择模型；后端记录并校验 `context.model`，再用官方 middleware 选择模型；
- 执行上下文获取：读 thread state、加载 Deep Agents skills、检查项目/工作区文件、读 memory/store、调用只读 tools 或 MCP read tools；
- 后端通过官方 `write_todos` 维护 `todos` state，前端使用 assistant-ui `useStreamRuntime` 渲染 `messages`，并通过 `stream.values.todos` / `useLangChainState("todos")` 展示 Deep Agents todo list；
- 知识库未接入时，使用 skills、项目文件、工具只读状态和通用安全默认假设推进，不退化成让用户填参数表；
- 对仍缺失但可安全推进的事实输出 assumptions、confidence、risk 和 needs_verification；
- 只有当剩余问题属于用户目标取舍、MCP server 可用性或 side-effect HITL approval 时才 interrupt；
- 使用 `create_deep_agent(skills=[...])` 传入的 Deep Agents skills，以及 `tools=[...]` 传入的 LangChain retriever tools；
- 如需外部软件或文件写入，只能通过当前 `create_deep_agent(tools=...)` 显式传入的 LangChain/MCP tool，并先走审批；
- 如需 MCP server 但没有可用的官方 MCP server config 或 health check 失败，先用 LangGraph `interrupt()` 请求 desktop-host 安装/启动 server，不能伪造工具可用；
- 输出结构化 artifact、假设、引用、风险和下一步；
- 不把任何业务领域逻辑泄漏回主线。

## 16. 明确不做

第一阶段不做：

- 自研 agent loop；
- 自研 subagent framework；
- 自研 memory/filesystem/checkpoint；
- 自研 HITL resume 协议；
- 自研 Agent Server、agent HTTP runtime、run queue、session store、thread store、checkpoint store；
- 自研 `/chat`、`/resume`、`/runs`、`/stream` 或把官方 Agent Server API 包装成自定义协议；
- 用 Agent Server custom routes 建立主线 agent API；
- 用 `@assistant-ui/react-langgraph` 作为 MVP 并行 adapter；
- 为 subagent 独立卡片、子代理分流可视化、generative UI 或 message editing 做第一阶段 UI；
- 自研 assistant-stream、custom stream adapter、message protocol、interrupt protocol 或 Deep Agents state projection；
- 自研模型路由器、模型 classifier、模型 endpoint registry，或让前端提交任意 provider、任意 model id、任意 provider 参数；
- 自研 todo/task state、任务协议、前端本地 todo store，或用 UI-only 待办列表替代 Deep Agents `TodoListMiddleware` / `write_todos` / `todos` state；
- 在本地 `langgraph dev` 闭环完成前进入生产部署实现；
- 在第一阶段使用 Docker 本地服务或把 `langgraph up` 当作 MVP 验收路径；
- 把 Agent Server API key、LangSmith API key 或 provider secret 暴露到 frontend、桌面 renderer、公开 env 或用户可读配置；
- 让透明代理改写官方 Agent Server request/response/stream、维护 session/thread/run state 或做业务路由；
- 用 custom routes shadow 官方 `/assistants`、`/threads`、`/runs`、`/store`、`/stream` endpoint；
- 按业务域硬编码主线；
- 保留或扩展 `software_*`；
- 保留或改名 `workspace_file`；
- 保留 RFEM 内置实现、RFEM 内置 skill、RFEM 默认 mainline MCP server；
- 保留旧 backend governance graph、旧 frontend LangGraph adapter、旧 desktop Capability Registry / Tool Runtime State / Provider Runtime 控制面作为当前主线代码；
- 把旧主线代码改名、包一层、fail-closed、deprecated 或隐藏在 tests/docs/smoke 脚本里继续存在；
- 把任何单一业务能力做成唯一主入口；
- 在主线里内置所有工具和 MCP server；
- 让 agent-server 安装、启动、停止或管理本地 MCP 进程；
- 让 agent-server 在生产 graph code 里显式配置 checkpointer/store/session；
- 让前端暴露或选择业务路由、自定义 workflow 或技术配置；
- 让前端决定 skills、tools、subagents、backend、store 或 MCP server；
- 让 agent-server 和 MCP server 包共用 Python 虚拟环境或 lockfile；
- 在 `apps/agent-server` 安装 RFEM/Dlubal/FastMCP server 本机依赖；
- 在 MVP 中引入 `langchain-anthropic`、`langchain-openrouter`、LiteLLM、其他模型 provider 包或默认 `langchain-community`；
- 把业务事实缺失默认变成问用户；
- 用 assistant-ui app context、前端表单或 UI 状态替代后端 Context Engineering。

如果 LangChain 开源栈已有能力，优先使用官方构建块。本项目只允许写薄层连接代码：工具参数 schema、权限清单、Deep Agents skill、LangChain retriever tool、检索索引、structured output schema 和 eval case。

## 17. 验收标准

主线成立需要满足：

1. 同一条 mainline 能使用不同的 `create_deep_agent` 官方参数配置。
2. 移除全部业务能力配置后，mainline 仍然成立，并能用领域无关的 `create_deep_agent` 官方参数完成 canary。
3. Agent 主入口是 `create_deep_agent` 或等价 Deep Agents 组合，不是自研 workflow dispatcher。
4. `apps/agent-server` 是官方 LangGraph graph application：有 `langgraph.json`、依赖文件和导出的 graph/runnable。
5. `apps/agent-server` 和 `apps/mcp-servers/*` 使用独立 uv 环境、独立 `.python-version`、独立 `uv.lock` 和独立 `.venv`，Python 固定为 `3.12.10`。
6. agent-server 依赖中只包含官方 LangChain/Deep Agents/LangGraph/LangSmith 栈和 `langchain-deepseek`、`langchain-openai`；MVP 模型 allowlist 仅包含 `openai:gpt-5.4-2026-03-05`、`openai:gpt-5.4-mini-2026-03-17`、`openai:gpt-5.4-nano-2026-03-17`、`deepseek:deepseek-v4-flash`、`deepseek:deepseek-v4-pro`；不安装 RFEM/Dlubal/FastMCP server 本机依赖。
7. 本地开发用 `uv run langgraph dev --no-browser`，生产面向官方 Agent Server-compatible runtime；不自研 Agent Server。
8. 第一开发目标是本地 `langgraph dev` 闭环；未完成前不进入生产部署实现，不使用 Docker 本地服务作为 MVP 验收路径。
9. `langgraph dev` 能启动本地 Agent Server，默认 `http://localhost:2024`，并能通过 docs、Studio、SDK 或 `/runs/stream` 验证。
10. frontend 本地通过 `@assistant-ui/react-langchain` official runtime 连接 `http://localhost:2024` 和 `assistantId="agent"`，不安装或引用 `@assistant-ui/react-langgraph`。
11. agent-server 每次运行都使用官方 `thread_id` 和 `context`，不维护自研会话状态。
12. 长任务状态由 LangGraph checkpoint/thread 管理；生产 Agent Server 注入和管理 checkpointer/store，graph code 不实现自研持久化。
13. frontend 使用 assistant-ui official LangChain runtime shell；Deep Agents 使用 `@assistant-ui/react-langchain` + `useStreamRuntime`；模型选择使用 assistant-ui 官方 Model Selector，但只能展示和提交后端当前启用的 allowlist model id 及模型能力矩阵允许的 effort。
14. assistant 文本渲染固定使用 `@assistant-ui/react-streamdown` / `StreamdownTextPrimitive` 和官方 Streamdown 插件；不保留 `@assistant-ui/react-markdown` 并行路径；验收覆盖代码块、数学、Mermaid、CJK 长文本和 Tailwind `@source` 配置。
15. reasoning 展示固定使用 `MessagePrimitive.GroupedParts`、`groupPartByType` 和 assistant-ui 官方 Reasoning 组件；后端只根据 LangChain reasoning `content_blocks` 暴露真实 reasoning，不伪造 reasoning，不把 reasoning 文本混入最终答案正文。
16. tool-call 展示固定使用 assistant-ui 官方 ToolGroup / ToolFallback，覆盖 running、complete、error 和 requires-action approval；工具状态真源只能来自 LangChain/LangGraph/Deep Agents Event streaming 和 official message parts，不维护前端自研 tool runtime state。
17. 第一版 MVP 必须有官方 Deep Agents todo list 前后端闭环：后端通过 `TodoListMiddleware` / `write_todos` 更新 `todos` state，前端通过 `stream.values.todos` / `useLangChainState("todos")` 实时渲染，状态覆盖 `pending`、`in_progress`、`completed`。
18. frontend 不包含 Agent Server API key、LangSmith API key 或 provider secret；生产密钥只存在服务端环境变量或部署 secrets。
19. 如使用生产透明代理，它只转发官方 Agent Server API，并保持 endpoint、payload、status、headers、streaming response 和 thread/run 语义不变。
20. 用户身份和权限只通过官方 `auth` handler、authorization handlers、`context_schema` 或 `http.configurable_headers` 进入 runtime；不维护自研 session state。
21. frontend 能恢复并渲染官方 interrupt state，并通过同一个 `thread_id` 继续执行。
22. desktop-host 不推进 agent 状态，不直接写 LangGraph thread，不执行 `Command(resume=...)`。
23. 桌面部署下，本地 MCP server 的安装、启动、停止、端口、进程和 health 由 desktop-host 管理；agent-server 只消费官方 MCP server config。
24. 主动澄清和审批使用 interrupt/resume。
25. 工具通过 LangChain tools 或 MCP adapter tools 接入。
26. 第一轮真实 MCP provider E2E 使用 `apps/mcp-servers/dlubal-rfem`，覆盖 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 当前全部 18 个 tools。
27. RFEM 自动化测试可以 mock，但 MVP 完成必须有用户手动完成的真实 RFEM E2E 证据；mock 不能替代真实 E2E。
28. `dlubal-rfem` 只能作为显式启用的外部 MCP provider 验收对象，不能成为主线内置工具、默认 provider、内置 skill 或业务 workflow。
29. 每个 canary、interrupt/HITL 验证、MCP mock 和真实 RFEM E2E 都有 LangSmith root run id / trace URL、`thread_id`、`assistant_id`、`context.model` 证据。
30. skills/retrievers/memory/filesystem 用于上下文管理，而不是大 prompt 堆料。
31. subagents 用于上下文隔离和专业分工，不是业务分流文件；subagent 独立卡片或子代理分流可视化不属于 MVP。
32. loop 有预算、终止条件和可观察事件。
33. 后端 agent 逻辑使用官方 Event streaming；前端通过 LangChain `useStream` / `@assistant-ui/react-langchain` 消费 Event streaming 投影，不定义自研 streaming 协议；运行时模型选择只使用 Deep Agents/LangChain 官方 runtime context、`context_schema`、`wrap_model_call` middleware 和 `init_chat_model(...)`；无效 model id 必须被拒绝或回退到服务端默认模型并记录 trace metadata。
34. 输出 artifact 有结构化 schema 和引用/假设/风险。
35. 保存 `create_deep_agent` 参数的应用配置只引用 MCP server 名称和 tool allowlist，不保存 MCP command/cwd/env/port，也不定义 endpoint registry。
36. `software_*`、`workspace_file`、RFEM 相关默认入口和 mainline 内置实现已从主线删除，且 schema/eval/test 不再把它们列为合法默认路径。
37. 业务事实缺失时，主线先使用 Deep Agents/LangGraph/LangChain 官方上下文能力，不默认 interrupt 用户。
38. 输出 artifact 必须列出 assumptions、source、confidence、risk 和 needs_verification。
39. 用户目标取舍或偏好只能通过 LangGraph `interrupt()` 暂停，并用 `Command(resume=...)` 继续同一 thread。
40. 缺少可用 MCP server config 时，只能通过 LangGraph `interrupt()` 暂停；desktop-host 完成 server install/start/health 后必须 resume 同一 thread。
41. side-effect 工具审批必须使用 Deep Agents/LangChain HITL `interrupt_on`，并展示官方 tool action request 与 `approve`/`reject`/`edit`/`respond` decision types。
42. 新主线完成后必须硬删除旧主线后端、前端和桌面壳治理平台残留；当前态代码、当前态 schema/examples、当前态 eval/tests、当前态 docs/smoke 中不得再出现旧主线入口。允许保留的 desktop-host 代码只能服务 MCP control plane，并且不得向 agent-server 暴露旧 Capability Registry / Tool Runtime State / Workflow Profile 控制面。
43. 每个实施阶段完成后，必须按 `docs/DOCS_UPDATE_PLAYBOOK.md` 和 `docs/DOCS_GOVERNANCE.md` 更新当前态文档；至少检查 `docs/architecture/windows-desktop-agent-core-loop.md`、相关 package README、官方 MCP config / tool schema 说明、`docs/CHANGELOG.md` 的 `[未发布]` 区，以及对应 evidence 文档。最终验收证据必须列出实际更新的 docs 文件；如果某项无需更新，必须写明原因。`docs/superpowers/specs` 和 `docs/superpowers/plans` 只能作为历史/执行记录，不能替代当前态文档。

## 18. 参考来源

- 本仓库文档治理：`docs/DOCS_GOVERNANCE.md`
- 本仓库文档更新清单：`docs/DOCS_UPDATE_PLAYBOOK.md`
- LangChain overview: https://docs.langchain.com/oss/python/langchain/overview
- LangChain agents: https://docs.langchain.com/oss/python/langchain/agents
- LangChain models: https://docs.langchain.com/oss/python/langchain/models
- LangChain dynamic model selection: https://docs.langchain.com/oss/python/langchain/models#dynamic-model-selection
- LangChain models reasoning: https://docs.langchain.com/oss/python/langchain/models#reasoning
- LangChain frontend reasoning tokens: https://docs.langchain.com/oss/python/langchain/frontend/reasoning-tokens
- LangChain Event streaming: https://docs.langchain.com/oss/python/langchain/event-streaming
- LangChain built-in middleware todo list: https://docs.langchain.com/oss/python/langchain/middleware/built-in#to-do-list
- LangChain OpenAI chat integration: https://docs.langchain.com/oss/python/integrations/chat/openai
- LangChain DeepSeek chat integration: https://docs.langchain.com/oss/python/integrations/chat/deepseek
- LangGraph overview: https://docs.langchain.com/oss/python/langgraph/overview
- LangGraph Event streaming: https://docs.langchain.com/oss/python/langgraph/event-streaming
- LangGraph application structure: https://docs.langchain.com/oss/python/langgraph/application-structure
- LangGraph local server: https://docs.langchain.com/oss/python/langgraph/local-server
- LangGraph local development and testing: https://docs.langchain.com/langsmith/local-dev-testing
- LangGraph CLI dev: https://docs.langchain.com/langsmith/cli#dev
- LangGraph CLI build: https://docs.langchain.com/langsmith/cli#build
- LangGraph CLI deploy: https://docs.langchain.com/langsmith/cli#deploy
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts
- Deep Agents overview: https://docs.langchain.com/oss/python/deepagents/overview
- Deep Agents customization: https://docs.langchain.com/oss/python/deepagents/customization
- Deep Agents models: https://docs.langchain.com/oss/python/deepagents/models
- Deep Agents going to production: https://docs.langchain.com/oss/python/deepagents/going-to-production
- Deep Agents human-in-the-loop: https://docs.langchain.com/oss/python/deepagents/human-in-the-loop
- Deep Agents context engineering: https://docs.langchain.com/oss/python/deepagents/context-engineering
- Deep Agents Event streaming: https://docs.langchain.com/oss/python/deepagents/event-streaming
- Deep Agents frontend overview: https://docs.langchain.com/oss/python/deepagents/frontend/overview
- Deep Agents frontend subagent streaming: https://docs.langchain.com/oss/python/deepagents/frontend/subagent-streaming
- Deep Agents frontend todo list: https://docs.langchain.com/oss/python/deepagents/frontend/todo-list
- Deep Agents backends: https://docs.langchain.com/oss/python/deepagents/backends
- Deep Agents tracing installation: https://docs.langchain.com/langsmith/trace-deep-agents#installation
- LangChain providers overview: https://docs.langchain.com/oss/python/integrations/providers/overview
- LangChain observability: https://docs.langchain.com/oss/python/langchain/observability
- LangSmith trace with LangGraph: https://docs.langchain.com/langsmith/trace-with-langgraph
- LangSmith Agent Server: https://docs.langchain.com/langsmith/agent-server
- LangSmith deployment configuration / context: https://docs.langchain.com/langsmith/configuration-cloud
- LangSmith Agent Server API authentication: https://docs.langchain.com/langsmith/server-api-ref#authentication
- LangSmith auth: https://docs.langchain.com/langsmith/auth
- LangSmith custom auth: https://docs.langchain.com/langsmith/custom-auth
- LangSmith configurable headers: https://docs.langchain.com/langsmith/configurable-headers
- LangSmith custom routes: https://docs.langchain.com/langsmith/custom-routes
- LangSmith CLI / `langgraph.json` configuration: https://docs.langchain.com/langsmith/cli
- LangSmith Deployment: https://docs.langchain.com/langsmith/deployment
- assistant-ui LangChain runtime: https://www.assistant-ui.com/docs/runtimes/langchain
- assistant-ui Model Selector: https://www.assistant-ui.com/docs/ui/model-selector
- assistant-ui model context: https://www.assistant-ui.com/docs/copilots/model-context
- assistant-ui Streamdown: https://www.assistant-ui.com/docs/ui/streamdown
- assistant-ui Reasoning: https://www.assistant-ui.com/docs/ui/reasoning
- assistant-ui ToolFallback: https://www.assistant-ui.com/docs/ui/tool-fallback
- assistant-ui ToolGroup: https://www.assistant-ui.com/docs/ui/tool-group
- OpenAI models: https://platform.openai.com/docs/models
- OpenAI GPT-5.4 model snapshots: https://developers.openai.com/api/docs/models/gpt-5.4
- OpenAI GPT-5.4 mini model snapshots: https://developers.openai.com/api/docs/models/gpt-5.4-mini
- OpenAI GPT-5.4 nano model snapshots: https://developers.openai.com/api/docs/models/gpt-5.4-nano
- DeepSeek models and pricing: https://api-docs.deepseek.com/quick_start/pricing
- DeepSeek V4 model changelog: https://api-docs.deepseek.com/updates
- Deep Agents skills: https://docs.langchain.com/oss/python/deepagents/skills
- Deep Agents tools / MCP tools: https://docs.langchain.com/oss/python/deepagents/tools
- LangChain MCP: https://docs.langchain.com/oss/python/langchain/mcp
- MCP Streamable HTTP transport: https://modelcontextprotocol.io/specification/2025-03-26/basic/transports
- LangChain retrieval: https://docs.langchain.com/oss/python/langchain/retrieval
- FastMCP running server: https://gofastmcp.com/deployment/running-server
- FastMCP HTTP deployment: https://gofastmcp.com/deployment/http
- FastMCP client transports: https://gofastmcp.com/clients/transports
- 本地参考 PDF：`D:\我爱小鱼干\桌面\智能设计-木结构\Prompt · Context · Harness · Loop 四大AI工程支柱（模智空间）.pdf`
