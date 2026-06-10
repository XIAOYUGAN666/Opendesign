# OpenDesign Harness Kernel 设计

日期：2026-06-10

Owner：OpenDesign Team

状态：Draft for review

范围：backend、frontend、runtime、agent harness、extension plugin、evaluation

## 摘要

OpenDesign 当前已经不是简单的“模型调用工具”系统，而是一个基于 LangGraph `StateGraph` 的自研 Agent Harness。现有系统包含模型路由、工具治理、MCP 扩展、审批、审计、上下文压缩、长期记忆、任务委派、后台任务、团队协议、技能加载和知识编排等能力，但这些能力目前分散在 `graph.py`、`nodes.py`、tool hooks、prompt builder、runtime 服务和前端 timeline 中，缺少统一生命周期、状态边界、事件契约和可重复评测。

本设计的目标是保留现有 LangGraph `StateGraph` 的可控性和持久运行能力，同时把 OpenDesign 自研 Harness 做成生命周期上对齐 LangChain `create_agent` 的生产级 Harness。第一期采用 Parallel Kernel Shadow Mode：现有执行链继续运行，新 Harness Kernel 旁路观察、生成标准事件和分层状态投影，并通过 eval 回归基线证明稳定后再逐步接管执行权。

本设计不对任何单一工程软件 MCP 做专项修改。RFEM、Revit、Rhino、浏览器、数据库、企业知识库等后续能力都应通过统一 Extension Plugin API 接入。

## 背景与官方基线

LangChain 官方把 agent 抽象为“模型 + Harness”。`create_agent` 的价值不只是一个函数，而是把模型、工具、system prompt、middleware、状态和控制流组织为可配置的 agent loop。官方 middleware 文档说明，middleware 可以在 agent 执行生命周期中的特定点运行，并支持 node-style hooks 与 wrap-style hooks。

LangGraph 官方定位更偏底层 orchestration runtime，强调 durable execution、streaming、human-in-the-loop 和 persistence。OpenDesign 已经选择显式 `StateGraph`，因此本次不迁移到 LangChain `create_agent()`，而是在现有 `StateGraph` 上建立一个生命周期语义对齐 `create_agent` 的 OpenDesign Harness Kernel。

参考：

- LangChain agents：https://docs.langchain.com/oss/python/langchain/agents
- LangChain custom middleware：https://docs.langchain.com/oss/python/langchain/middleware/custom
- LangGraph overview：https://docs.langchain.com/oss/python/langgraph/overview
- LangGraph interrupts：https://docs.langchain.com/oss/python/langgraph/interrupts
- 当前 AI 策略：[docs/reference/ai-strategy.md](../../reference/ai-strategy.md)
- 当前评测标准：[docs/reference/evaluation-standard.md](../../reference/evaluation-standard.md)

## 已确认决策

- 保留现有 LangGraph `StateGraph`，不把主入口迁移到 LangChain `create_agent()`。
- 对齐方式是生命周期对齐，而不是源码级兼容。
- 第一期核心是标准 Harness Kernel。
- 允许较大内部重构。
- 保留现有 HTTP/API 入口，允许前端事件协议和 Run Inspector 协议调整。
- 采用分层 `AgentState`，不继续把新字段堆到顶层。
- Middleware 使用类式对象。
- Middleware 执行顺序使用依赖图排序，而不是简单 priority。
- 第一期目标包含完整错误策略。
- 第一期目标包含完整可观测平台接口，但允许分阶段落地 adapter。
- 验收采用单元测试、集成测试、eval 和可比较回归基线。
- Deep Agents 风格能力作为 OpenDesign built-in middleware，不直接依赖官方 Deep Agents。
- MCP 和未来 connector 统一进入 Extension Plugin API。
- 前端第一期做 Run Inspector v2，不做完整历史 replay/debug console。
- 实现策略采用 Parallel Kernel Shadow Mode。
- Shadow Mode 通过至少 12 类以上场景后才能切换执行权。
- Kernel 第一批接管事件源和分层状态投影，不先接管模型或工具执行。

## 目标

1. 建立 OpenDesign Harness Kernel，统一定义 run、model、tool、error、state、event 的生命周期。
2. 把当前散落的能力收束为 middleware，而不是继续分散在 graph node、tool hook、prompt builder 和 runtime 服务中。
3. 建立分层 `AgentState`，让 conversation、runtime、harness、model、tools、extensions、planning、memory、context、knowledge、tasks、ui 各自拥有清晰边界。
4. 建立依赖图排序的 middleware planner，启动时校验依赖、检测环、生成稳定执行计划。
5. 建立统一 `HarnessError`、错误分类和恢复动作，让模型、工具、runtime、状态和 extension 错误有一致语义。
6. 建立结构化 `HarnessEvent`，作为 Run Inspector v2、eval、trace、LangSmith/OpenTelemetry adapter 的统一事实来源。
7. 建立 Extension Plugin API，让未来软件、服务、知识源和工具能力通过同一 manifest、adapter、capability catalog 和 policy 接入。
8. 通过 Shadow Mode 在不改变现有执行行为的前提下验证新 Harness 的 state projection、event log 和 eval baseline。

## 非目标

- 第一期不迁移到 LangChain `create_agent()`。
- 第一期不引入官方 Deep Agents 作为顶层 orchestrator。
- 第一期不对某个具体工程软件 connector 做专项策略或专项工具修改。
- 第一期不废弃 LangGraph `messages` reducer 和现有 streaming HTTP 入口。
- 第一期不要求所有旧顶层 state 字段立即删除。
- 第一期不做完整历史 replay/debug console。
- 第一期不承诺 LangChain 官方 middleware 可以直接源码级挂载到 OpenDesign。

## 当前系统评估

当前主图入口是 `langgraph.json` 中的 `agent` graph，指向 `backend/app/agent/graph.py:make_graph`。`graph.py` 构建显式 `StateGraph`，包含 agent 节点、tools 节点、knowledge 分支、background/team/task snapshot 节点，并通过 SQLite checkpointer/store 编译图。

现有优点：

- 已经具备 LangGraph durable runtime 基础。
- 已有 Tool Registry、Tool Hooks、PermissionPolicy、MCP Tool Provider、知识编排、todo、task、skill、memory、context compaction、background tasks、team protocols。
- 模型调用已有 retry/fallback/输出截断恢复和 context length reactive compact。
- 工具执行已挂在 `ToolNode.awrap_tool_call` 边界，可做审批、审计和后台任务。
- 前端已经有 tool timeline 和 run inspector 的雏形。

主要问题：

- 主执行逻辑集中在 `nodes.py` 和 `graph.py`，职责过多。
- `AgentState` 顶层字段不断膨胀，缺少命名空间和迁移规则。
- 工具错误恢复主要依赖模型读懂 ToolMessage，缺少确定性错误分类和恢复状态机。
- Middleware 概念不统一，prompt、tool selection、memory、context、audit、approval 都有自己的接入方式。
- 事件协议不是 Harness 级事实来源，难以做稳定 replay、eval 和前端调试。
- Extension 能力和 Harness 生命周期尚未统一，未来 connector 容易把专项逻辑渗入核心。

## 目标架构

目标架构保留 LangGraph 作为 durable runtime，把 OpenDesign Harness Kernel 放在 StateGraph 节点内部和工具执行边界之上。

```mermaid
flowchart TD
    UI["Chat UI / Run Inspector v2"] --> API["HTTP/API 入口"]
    API --> LG["LangGraph StateGraph Runtime"]
    LG --> HK["OpenDesign Harness Kernel"]
    HK --> MW["Middleware Graph"]
    MW --> PM["Prompt / Model Lifecycle"]
    MW --> TL["Tool Lifecycle"]
    MW --> ER["Error Recovery"]
    MW --> EV["Harness Event Log"]
    MW --> SP["Layered State Projection"]
    HK --> EXT["Extension Plugin API"]
    EXT --> CAT["Capability Catalog"]
    CAT --> TL
    EV --> UI
    SP --> UI
    EV --> EVAL["Eval / Regression Baseline"]
```

LangGraph 继续负责：

- thread 和 run 边界；
- checkpoint/store；
- interrupt/resume；
- streaming；
- graph node 编排；
- 长运行任务的 durable runtime。

Harness Kernel 负责：

- runtime context；
- middleware lifecycle；
- prompt assembly；
- tool selection；
- model call wrapping；
- tool call wrapping；
- state update projection；
- structured event emission；
- error classification and recovery；
- extension capability consumption。

## Harness Kernel

Harness Kernel 是 OpenDesign agent loop 的标准入口。第一期它以 Shadow Mode 运行，不改变现有执行链结果，只观察和投影。

核心对象：

```python
class HarnessKernel:
    def __init__(self, middlewares, event_sink, state_projector, extension_registry):
        ...

    async def observe_run_start(self, ctx): ...
    async def observe_model_call(self, ctx, request, response=None, error=None): ...
    async def observe_tool_call(self, ctx, request, result=None, error=None): ...
    async def observe_state_update(self, ctx, legacy_state, updates): ...
    async def observe_run_end(self, ctx, result=None, error=None): ...

    async def project_state(self, ctx, legacy_state): ...
    async def plan_middlewares(self): ...
```

Shadow Mode 中，`observe_*` 方法只记录事件、生成投影和兼容性报告。接管阶段中，Kernel 将提供实际执行入口：

```python
async def invoke_model(self, ctx, messages, tools): ...
async def invoke_tool(self, ctx, tool_call): ...
async def apply_updates(self, ctx, updates): ...
```

## Runtime Context

`HarnessRuntimeContext` 是每个 run 中 middleware 和 Kernel 共享的只读上下文加受控写入接口。

建议字段：

```python
class HarnessRuntimeContext(TypedDict):
    thread_id: str
    run_id: str
    user_id: str | None
    graph_id: str
    node_name: str | None
    execution_cwd: str | None
    started_at: str
    config: dict
    state: dict
    layered_state: dict
    capabilities: dict
    event_sink: Any
    store: Any
    checkpointer: Any
```

规则：

- `thread_id` 是持久化边界，不能被 middleware 修改。
- `run_id` 是 event、audit、eval 的关联键。
- Middleware 不能直接改原始 LangGraph state，只能返回 `StatePatch`。
- Kernel 负责合并 `StatePatch`，并记录 state diff event。
- Shadow Mode 下 `StatePatch` 只进入 projection，不写回 legacy state。

## Middleware 模型

Middleware 使用类式对象，每个 middleware 声明 spec 和生命周期方法。

```python
class AgentMiddleware(Protocol):
    name: str
    spec: MiddlewareSpec

    async def before_run(self, ctx): ...
    async def after_run(self, ctx, result): ...
    async def before_model(self, ctx, request): ...
    async def wrap_model_call(self, ctx, request, call_next): ...
    async def after_model(self, ctx, request, response): ...
    async def before_tool(self, ctx, request): ...
    async def wrap_tool_call(self, ctx, request, call_next): ...
    async def after_tool(self, ctx, request, result): ...
    async def on_error(self, ctx, error): ...
```

`wrap_*` 方法按依赖图顺序嵌套执行。`before_*` 和 `after_*` 方法按计划顺序执行，其中 `after_*` 默认反向执行，保证资源释放、审计结束和 trace closure 成对出现。

### MiddlewareSpec

```python
class MiddlewareSpec(TypedDict):
    name: str
    provides: set[str]
    requires: set[str]
    optional_requires: set[str]
    before: set[str]
    after: set[str]
    phases: set[str]
```

排序规则：

1. `name` 必须唯一。
2. `requires` 中的 capability 必须由某个 middleware 的 `provides` 满足。
3. `optional_requires` 存在时影响排序，不存在时不报错。
4. `before` 和 `after` 以 middleware name 为目标。
5. `requires/provides/before/after` 合并为有向图。
6. 启动时检测环，发现环直接 fail fast。
7. 相同约束下按 `name` 做稳定排序，保证可重复。
8. 每次 run 都记录最终 middleware plan。

### Built-in Middleware

Kernel-required middleware：

| Middleware | 职责 |
| --- | --- |
| `StateMigrationMiddleware` | legacy state 与 layered state 的双向映射、版本迁移和 projection |
| `EventTracingMiddleware` | 生成结构化 HarnessEvent，写入 sink |
| `PromptAssemblyMiddleware` | 统一 system prompt、memory、context summary、tool list 注入 |
| `ToolSelectionMiddleware` | 根据 state、intent、capability、policy 选择本轮工具 |
| `ModelExecutionMiddleware` | 统一模型构造、绑定工具、调用和模型响应标准化 |
| `ToolExecutionMiddleware` | 统一工具请求、执行、结果标准化 |
| `ErrorRecoveryMiddleware` | 错误分类、恢复动作、retry/fallback/abort/interrupt 决策 |

OpenDesign built-in middleware：

| Middleware | 职责 |
| --- | --- |
| `ContextCompactionMiddleware` | tool result budget、history snip、reactive compact |
| `MemoryMiddleware` | 长期记忆读取、注入、保存 |
| `TodoMiddleware` | 当前 thread 计划状态和 reminder |
| `TaskDelegationMiddleware` | 子任务委派、隔离上下文、结果回传 |
| `SkillLoadingMiddleware` | 技能 catalog、按需加载、上下文注入 |
| `ApprovalMiddleware` | 高风险动作 interrupt、approve/reject/edit |
| `ToolAuditMiddleware` | 工具调用开始、完成、错误、审批审计 |
| `BackgroundTaskMiddleware` | 后台任务启动、通知采集、快照 |
| `ExtensionCapabilityMiddleware` | connector/plugin capability catalog、thread settings、tool exposure |
| `KnowledgeMiddleware` | 知识源选择、检索请求、证据约束回答 |

## 分层 AgentState

第一期保留 legacy `messages` 字段，作为 LangGraph message reducer 和前端 streaming 的兼容字段。新增能力进入分层命名空间。

```python
class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    conversation: ConversationState
    runtime: RuntimeState
    harness: HarnessState
    model: ModelState
    tools: ToolState
    extensions: ExtensionState
    planning: PlanningState
    memory: MemoryState
    context: ContextState
    knowledge: KnowledgeState
    tasks: TaskState
    ui: UiState
```

命名空间职责：

| Namespace | 职责 |
| --- | --- |
| `conversation` | messages 投影、当前用户输入、附件投影、可见响应 |
| `runtime` | thread/run/user/config/checkpoint/store/execution cwd |
| `harness` | middleware plan、kernel mode、event cursor、state version |
| `model` | selected model、model trace、fallback/retry 状态 |
| `tools` | selected tools、tool calls、tool results、tool errors、approval state |
| `extensions` | enabled plugins、capabilities、connector health、thread settings |
| `planning` | todo、当前计划、计划提醒计数 |
| `memory` | injected memories、memory write candidates、memory policy |
| `context` | context summary、compaction records、persisted tool output refs |
| `knowledge` | selected sources、query、hits、grade、answer policy |
| `tasks` | persistent tasks、background tasks、team protocols |
| `ui` | Run Inspector v2 projection、render hints、event summaries |

迁移规则：

- legacy 顶层字段继续可读。
- Kernel projection 优先写入分层 namespace。
- 旧代码读取 legacy 字段，新代码读取分层字段。
- 每个 legacy 字段只能有一个 canonical namespace owner。
- StateMigrationMiddleware 负责 legacy 到 layered 的 projection。
- 当某个 namespace 的读取方全部迁移完成后，再删除对应 legacy 字段。

## HarnessEvent

`HarnessEvent` 是 observability、Run Inspector v2、eval 和 adapter 的统一事件格式。

```python
class HarnessEvent(TypedDict):
    event_id: str
    event_type: str
    schema_version: str
    timestamp: str
    thread_id: str
    run_id: str
    graph_id: str
    node_name: str | None
    middleware: str | None
    sequence: int
    parent_event_id: str | None
    status: str
    duration_ms: int | None
    input_summary: dict
    output_summary: dict
    error: dict | None
    recovery: dict | None
    state_diff: dict | None
    metadata: dict
```

核心事件类型：

- `run.started`
- `run.finished`
- `run.failed`
- `middleware.plan.created`
- `middleware.started`
- `middleware.finished`
- `middleware.failed`
- `model.requested`
- `model.responded`
- `model.error`
- `model.retry`
- `model.fallback`
- `tool.requested`
- `tool.responded`
- `tool.error`
- `tool.retry`
- `tool.approval.requested`
- `tool.approval.resumed`
- `state.projected`
- `state.patch.applied`
- `extension.discovered`
- `extension.capability.selected`
- `interrupt.created`
- `interrupt.resumed`
- `stream.event.emitted`

事件写入规则：

- 事件必须 append-only。
- 每个事件必须包含 `thread_id` 和 `run_id`。
- 事件 payload 必须脱敏，不保存 secret 明文。
- 大型 tool output 只保存摘要和 persisted output ref。
- 事件 sequence 在单个 run 内严格递增。
- Shadow Mode 事件必须标记 `metadata.kernel_mode = "shadow"`。

## 错误策略

所有错误统一归一化为 `HarnessError`。

```python
class HarnessError(TypedDict):
    error_id: str
    category: str
    code: str
    message: str
    retryable: bool
    recoverable_by_model: bool
    requires_user: bool
    safe_to_repeat: bool
    source: str
    raw_type: str | None
    raw_message: str | None
    metadata: dict
```

错误分类：

| Category | 示例 |
| --- | --- |
| `model` | rate limit、timeout、provider 5xx、context length、output truncation、model unavailable |
| `tool` | validation error、transient transport error、external system busy、permission denied、unknown exception |
| `runtime` | graph node failure、checkpoint/store failure、streaming failure |
| `middleware` | middleware hook exception、dependency missing、cycle detected |
| `state` | state migration failure、schema version mismatch、state patch conflict |
| `extension` | plugin health failure、capability discovery failure、auth missing |
| `interrupt` | resume payload invalid、approval expired、resume target mismatch |

恢复动作：

| Action | 语义 |
| --- | --- |
| `retry` | 同一 provider/tool 同一请求可安全重试 |
| `fallback` | 切换模型、工具 endpoint 或 extension adapter |
| `repair_and_retry` | 让模型或 schema repair 生成修复后的参数再重试 |
| `continue_with_error_message` | 将错误作为 ToolMessage/事件返回给模型继续推理 |
| `interrupt_for_user` | 暂停运行并请求用户确认、补参或选择 |
| `abort_run` | 终止当前 run，返回可解释失败 |
| `dead_letter` | 记录不可恢复错误，保留排查上下文 |

安全规则：

- 非幂等工具默认 `safe_to_repeat = false`。
- `retry` 必须检查 idempotency key 或工具声明。
- 高风险外部动作在没有审批或幂等保证时不能自动 retry。
- `repair_and_retry` 必须限制次数，并记录原始参数与修复参数摘要。
- `fallback` 必须记录 fallback 原因和候选顺序。
- 未分类异常默认不可自动恢复。

## Extension Plugin API

Extension Plugin 是未来接入外部软件、服务、知识库、浏览器、数据库和本地工具的统一契约。Kernel 不知道具体 connector 细节，只消费 normalized capability。

```python
class ExtensionPlugin(Protocol):
    id: str
    manifest: ExtensionManifest

    async def discover(self) -> CapabilityCatalog: ...
    async def health(self) -> ExtensionHealth: ...
    async def start(self) -> ExtensionStatus: ...
    async def stop(self) -> ExtensionStatus: ...
    async def auth_status(self) -> AuthStatus: ...
```

Manifest 职责：

- plugin id、显示名称、vendor、category、description；
- runtime 类型；
- auth 模式；
- tools/resources/prompts/renderers/policies 支持情况；
- 默认启用策略；
- 风险策略；
- renderer hints；
- eval fixtures。

Capability 职责：

```python
class CapabilityDescriptor(TypedDict):
    type: Literal["tool", "resource", "prompt", "renderer"]
    plugin_id: str
    name: str
    canonical_name: str
    description: str
    input_schema: dict | None
    output_schema: dict | None
    risk_level: Literal["read", "write", "destructive", "external"]
    requires_confirmation: bool
    enabled_by_default: bool
    read_only: bool
    idempotent: bool
    renderer_key: str | None
    policy_tags: list[str]
```

ExtensionCapabilityMiddleware 负责：

- 加载 plugin manifest；
- 发现 capabilities；
- 合并 thread settings；
- 根据 tool policy 和 intent 暴露工具；
- 将 capability 使用写入 HarnessEvent；
- 为 Run Inspector v2 提供 capability projection。

## Run Inspector v2

Run Inspector v2 是 HarnessEvent 和 layered state projection 的前端消费端。

第一期展示：

- 当前 run 的 middleware plan；
- middleware 执行顺序、耗时、失败；
- model call、retry、fallback；
- tool call、retry、error、approval；
- state diff 摘要；
- extension capability 选择；
- interrupt/resume 状态；
- event timeline；
- final run status。

前端协议规则：

- 前端不直接依赖 legacy 顶层 state 字段展示 Harness 运行细节。
- Run Inspector v2 读取 `ui.run_inspector` projection 和 `HarnessEvent` stream。
- 未知 event type 使用 fallback renderer。
- 大 payload 只展示摘要和 persisted ref。
- 事件顺序以 `sequence` 为准，不以前端到达时间为准。

## Shadow Mode 迁移计划

### Phase 1：Shadow observe

现有 `StateGraph` 执行链不变。Harness Kernel 观察运行，生成：

- middleware plan；
- HarnessEvent；
- layered state projection；
- legacy/layered state 对比报告；
- eval baseline 指标。

成功标准：

- 不改变现有用户可见行为；
- 不改变模型和工具实际调用；
- event sequence 稳定；
- state projection 可解释；
- eval baseline 可重复运行。

### Phase 2：Event/state authority

Kernel 成为唯一 Harness event source。Run Inspector v2 从 Kernel event 和 layered projection 读取数据。legacy 顶层 state 保留兼容。

成功标准：

- 前端 Run Inspector v2 不依赖旧 timeline 私有字段；
- 所有 run 都有完整 event lifecycle；
- checkpoint resume 后 event 和 state projection 能继续。

### Phase 3：Prompt/tool selection authority

Kernel 接管 prompt assembly 和 tool selection。`nodes.py` 只调用 Kernel 产出的 model input 和 selected tools。

成功标准：

- 普通问答不误暴露外部工具；
- enabled capability 与 selected tools 一致；
- prompt sections 可追踪；
- eval 中 tool miscall 不劣于当前基线。

### Phase 4：Model/tool lifecycle authority

Kernel 接管 model call 和 tool call 的 middleware chain。现有 `ainvoke_with_retry`、`ToolHookRegistry` 能力迁移为 middleware 或 adapter。

成功标准：

- 模型 retry/fallback 行为不劣于当前基线；
- 工具审批、审计、后台任务、错误结果仍可追踪；
- tool lifecycle events 完整。

### Phase 5：Recovery/interrupt authority

Kernel 接管错误分类、恢复动作和 interrupt/resume 策略。

成功标准：

- transient 错误可自动恢复；
- validation 错误可 repair-and-retry；
- 不可恢复错误 graceful abort；
- interrupt/resume event 和 state 一致；
- 非幂等工具不会被错误重复执行。

### Phase 6：Legacy cleanup

删除已迁移的 scattered hooks、旧字段和旧前端 timeline 私有协议。

成功标准：

- legacy 字段移除前有 migration note；
- 所有测试和 eval 通过；
- 文档更新到新 Harness 架构。

## Shadow Mode 成功场景

切换执行权前至少覆盖以下场景：

1. 普通对话，无工具。
2. 简单工具调用成功。
3. 多工具串行调用成功。
4. 工具 validation error 后修复并重试。
5. 工具 transient error 后重试成功。
6. 工具不可恢复错误后 graceful abort。
7. 模型 rate limit 或 timeout 后 retry。
8. 模型失败后 fallback model。
9. context length 后 compaction 并继续。
10. approval interrupt 后 resume approved。
11. approval interrupt 后 resume rejected。
12. memory load/save。
13. todo planning update。
14. task delegation foreground。
15. background task notification。
16. skill loading。
17. extension capability enable/disable。
18. knowledge no-answer / answered-with-citations。
19. checkpoint resume after process restart。
20. frontend Run Inspector event rendering。

## Eval 与回归基线

第一期新增 Harness eval baseline，覆盖：

- `success_rate`
- `recovery_rate`
- `interrupt_resume_success_rate`
- `state_projection_match_rate`
- `event_completeness_rate`
- `middleware_plan_stability`
- `median_latency_ms`
- `model_call_count`
- `tool_call_count`
- `token_estimate`
- `error_count_by_type`
- `middleware_duration_ms`

发布门槛：

- 核心场景成功率不低于当前基线。
- Shadow Mode 不改变 legacy 执行结果。
- event completeness 达到 100%。
- state projection mismatch 必须有解释或修复。
- 高风险动作审批语义不允许降级。
- checkpoint resume 场景必须通过。

## 文件边界建议

第一期新增后端模块：

```text
backend/app/agent/harness/
  __init__.py
  kernel.py
  context.py
  events.py
  errors.py
  middleware.py
  planner.py
  state.py
  projection.py
  recovery.py
  observability.py
  extensions.py
```

第一期可能修改：

```text
backend/app/agent/graph.py
backend/app/agent/nodes.py
backend/app/agent/state.py
backend/app/agent/tools/hooks.py
backend/app/agent/tools/registry.py
backend/app/mcp_runtime/*
src/features/chat/*
src/test/*
docs/reference/ai-strategy.md
docs/reference/evaluation-standard.md
```

约束：

- `harness/` 内模块不能依赖具体 connector 实现。
- connector 专项逻辑只能出现在 extension plugin 或 adapter 中。
- `nodes.py` 应逐步变薄，只保留 LangGraph node glue。
- `graph.py` 应逐步只负责 graph wiring 和 durable runtime 资源装配。

## 风险与缓解

| 风险 | 缓解 |
| --- | --- |
| 双轨期间复杂度上升 | Shadow Mode 只观察，不改变执行；每阶段有明确移除点 |
| 分层 state 与 legacy state 不一致 | StateMigrationMiddleware 生成 mismatch event 和 projection report |
| Middleware 依赖图过度复杂 | 启动 fail fast、稳定排序、单元测试覆盖 cycle/missing dependency |
| 错误恢复误重复外部动作 | `safe_to_repeat`、idempotency key、approval policy 强制校验 |
| 前端协议变更影响用户体验 | 保留 HTTP/API 入口，Run Inspector v2 使用 fallback renderer |
| 插件系统过早泛化 | 第一阶段只定义 API 和 capability catalog，执行权仍由现有链路保持 |
| eval 成本变高 | 先固定 20 个核心场景，指标稳定后再扩展 |

## 设计自检

- 本设计没有要求迁移到 LangChain `create_agent()`，符合“保留 StateGraph”的方向。
- 本设计没有对某个具体工程软件 connector 做专项修改。
- 本设计把第一期接管范围限定为 event source 和 layered state projection，符合 Shadow Mode。
- 本设计包含完整错误策略和 observability 目标，但通过 Phase 1 到 Phase 6 分阶段落地，避免一次性替换主执行链。
- 本设计明确了 middleware 生命周期、依赖图排序、分层 state、extension plugin、Run Inspector v2 和 eval baseline。
- 本设计没有留下未定义要求；未进入第一期执行的能力均被明确放入后续 phase。
