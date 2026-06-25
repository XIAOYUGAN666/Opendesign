# OpenDesign Agent Harness Governance Platform Design

日期：2026-06-23  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`packages/tool-contracts`、`docs/architecture`  

## 1. 背景

OpenDesign 当前 Agent 架构已经具备 Tool Registry、MCP provider、native tools、frontend headless tools、Deep Agents skills 和前端工具开关。但当前控制中心仍偏向“工具是否启用”，缺少一套面向智能体行为的显式治理层。

南京天气查询暴露的问题不是天气工具本身，而是 harness 未被治理：

- runtime context 没有稳定注入当前日期、时区、语言、用户位置等信息；
- task class 没有被识别，简单实时查询会进入开放式 agent loop；
- 工具只按 enabled/provider running 过滤，没有按任务策略过滤；
- 没有统一工具预算、错误策略和停止条件；
- HITL 策略没有综合 capability risk、policy、runtime environment；
- Deep Agent 直接作为顶层入口，确定性路由和组合 workflow 边界不清晰。

本设计直接采用目标架构，不做旧结构兼容。现有 Tool Registry 不再作为最高控制面，而被拆分为 Capability Registry、Tool Runtime State、Harness Policy 和 Workflow Profile。

## 2. 官方依据

- LangChain 将 agent harness 描述为围绕模型循环的 prompt、tools、middleware，并建议用 middleware 管理 context、fault tolerance、guardrails、HITL 等能力：  
  https://docs.langchain.com/oss/python/langchain/agents
- LangChain middleware 可嵌入更大的 LangGraph workflow，用于分类、路由、并行、确定性步骤和 agent 节点组合：  
  https://docs.langchain.com/oss/python/langchain/middleware/overview#use-middleware-inside-a-langgraph-workflow
- LangGraph custom workflow 适合自定义顺序步骤、条件分支、循环和 agentic step：  
  https://docs.langchain.com/oss/python/langchain/multi-agent/custom-workflow
- LangGraph subgraphs 支持把多个专门 agent/workflow 组合进父图，并通过命名空间隔离持久状态：  
  https://docs.langchain.com/oss/python/langgraph/use-subgraphs
- LangChain context engineering 建议根据 state、store、runtime context 做 dynamic tool selection，避免工具过多导致模型错误：  
  https://docs.langchain.com/oss/python/langchain/context-engineering
- LangChain RAG 支持 agentic retrieval 和 deterministic retrieval chain，知识库应作为可治理能力接入：  
  https://docs.langchain.com/oss/python/langchain/rag
- LangChain / Deep Agents HITL 使用 LangGraph interrupt/checkpoint 暂停并恢复敏感工具调用：  
  https://docs.langchain.com/oss/python/langchain/human-in-the-loop

## 3. 目标

1. 建立 Capability-Oriented Workflow Platform，任何新能力都通过统一 contract 接入。
2. 用 LangGraph Governance Graph 作为最外层入口，取代直接返回裸 Deep Agent。
3. 将 Capability Registry、Tool Runtime State、Harness Policy、Workflow Profile 分离。
4. 让 Deep Agent 成为复杂开放式任务执行器，而不是唯一顶层 harness。
5. 支持软件、知识库、web、workspace、frontend、system、compute、database、communication 等通用 domain。
6. 用 policy 控制每次 run 的可见工具、预算、错误策略、审批策略和路由。
7. 直接实现 Final Interrupt Policy Resolver，不复用旧的 interrupt policy 逻辑。
8. 用 eval/canary 防止行为回退。

## 4. 非目标

- 不保留旧 Tool Registry 作为最高控制面的兼容语义。
- 不把 RFEM 写入治理层核心；RFEM 只是第一个 engineering software provider。
- 不把知识库能力绑定到某个软件；知识能力是独立 domain。
- 不允许前端 UI 状态成为安全边界；后端必须重新校验。
- 不让模型自由决定所有跨能力流程；组合能力必须通过 Workflow Profile 或受控 Deep Agent route。
- 不在第一版实现所有未来软件或知识库，但架构必须能无兼容债地接入它们。

## 5. 总体架构

```txt
Desktop Host / assistant-ui
  -> LangGraph Governance Graph
      -> normalize_runtime_context
      -> classify_task
      -> detect_required_capabilities
      -> resolve_harness_policy
      -> resolve_visible_tools
      -> select_workflow
          -> deterministic workflow
          -> specialist subgraph
          -> Deep Agent route
      -> enforce budget / error / approval
      -> synthesize_response
      -> trace / eval hooks
```

核心边界：

```txt
Capability Registry = 系统有哪些能力
Tool Runtime State  = 当前哪些工具/provider 可运行、可启用
Harness Policy      = 当前任务允许怎样使用能力
Workflow Profile    = 多能力组合任务按什么顺序执行
Governance Graph    = 最外层运行、路由、状态和 workflow 编排
Deep Agent          = 复杂开放式任务执行器
Middleware          = prompt/tool/budget/error/HITL 的执行期强制层
```

## 6. 目标目录结构

```txt
apps/agent-server/app/
  agent/
    agent.py                         # graph factory，返回 Governance Graph
    governance/
      graph.py                       # LangGraph Governance Graph
      state.py                       # GovernanceState
      context.py                     # runtime context normalization
      classifier.py                  # task classification
      capability_detection.py        # required capability detection
      routing.py                     # route/workflow selection
      synthesis.py                   # final response synthesis
    policy/
      models.py                      # HarnessPolicy / budgets / failure policy
      resolver.py                    # policy resolution
      defaults.yaml                  # built-in policy definitions
      interrupt.py                   # FinalInterruptPolicyResolver
    capabilities/
      models.py                      # Capability / provider / action / risk models
      registry.py                    # capability registry reader/resolver
      defaults.yaml                  # built-in capability definitions
    tools/
      runtime_state.py               # provider status / enabled state reader
      inventory.py                   # tool inventory from capability + runtime state
      metadata.py                    # tool metadata projection
    workflows/
      current_lookup.py
      provider_status.py
      knowledge_query.py
      knowledge_grounded_action.py
      software_read.py
      software_write.py
      workspace_file.py
      deep_agent_route.py
    middleware/
      dynamic_prompt.py
      policy_tool_selection.py
      tool_budget.py
      tool_error_policy.py
      observability.py
    knowledge/
      registry.py
      retrievers.py
      ingestion.py
    deep_agent/
      factory.py
      skills.py
  tool_runtime/
    reader.py
    schema.py

packages/tool-contracts/schemas/
  capability-registry.schema.json
  tool-runtime-state.schema.json
  harness-policy.schema.json
  workflow-profile.schema.json
  eval-case.schema.json
```

前端保持在 `apps/desktop-host`，但 UI 从单纯工具菜单升级为 capability manager。

## 7. Capability Registry

Capability Registry 是能力资产目录，回答“系统有什么能力”。

能力 domain 第一版：

```txt
web
knowledge
engineering_software
workspace
frontend
system
compute
communication
database
```

能力 metadata：

```yaml
capabilityId: timber_knowledge
providerId: opendesign-knowledge
domain: knowledge
resourceType: vector_store
actions: ["retrieve"]
risks: ["read", "privacy_sensitive"]
execution: server
profiles:
  knowledgeDomain: timber_structure
  citationRequired: true
```

工程软件示例：

```yaml
capabilityId: rfem_software
providerId: dlubal-rfem-mcp_server
domain: engineering_software
resourceType: desktop_software
actions: ["read", "create", "update", "execute", "export"]
risks: ["read", "write", "external_effect", "expensive"]
execution: mcp
profiles:
  software: rfem
  sessionMode: stateful
```

治理层只依赖 domain/action/risk/profile，不写死 RFEM 或任何单个软件。

## 8. Tool Runtime State

Tool Runtime State 是运行态快照，回答“当前能否执行”。

它保存：

- provider status；
- endpoint；
- tool enabled；
- user/UI 开关；
- runtime errors；
- UI placement；
- last health check；
- revision。

它不保存：

- API key；
- 工具 handler；
- MCP session 对象；
- 工具参数；
- 工具结果；
- 知识库正文。

最终可见工具由下式决定：

```txt
visible tools =
  Capability Registry
  ∩ Tool Runtime State
  ∩ Harness Policy
  ∩ Runtime Context
```

前端 UI 控制 Tool Runtime State，但不能绕过 Harness Policy。

## 9. Harness Policy

Harness Policy 是行为控制面，回答“当前任务允许 agent 怎么做”。

核心结构：

```yaml
taskClass: composite_workflow
allowedDomains: ["knowledge", "engineering_software", "workspace", "frontend"]
allowedActions: ["retrieve", "read", "create", "update", "execute", "export"]
allowedRisks: ["read", "privacy_sensitive", "write", "external_effect", "expensive"]
toolBudget:
  maxToolCalls: 8
  maxCallsPerTool: {}
  allowQueryRewrite: false
failurePolicy:
  networkError: stop
  providerStopped: stop
  validationError: return_error
  unexpectedError: return_error
approvalPolicy:
  requiresApproval: true
routePolicy:
  route: workflow_or_deep_agent
```

TaskClass 第一版：

```txt
general_chat
current_lookup
status_query
knowledge_query
software_read
software_write
software_execute
software_export
research
workspace_file
composite_workflow
unknown
```

`software_*` 是通用任务类型，不代表 RFEM。

## 10. Workflow Profile

Workflow Profile 定义多能力组合任务的确定性步骤。

示例：知识 grounding 后执行软件写入。

```yaml
workflowId: knowledge_grounded_software_write
taskClass: composite_workflow
requiredDomains:
  - knowledge
  - engineering_software
steps:
  - detect_required_knowledge
  - retrieve_knowledge
  - create_grounded_plan
  - request_approval
  - execute_software_actions
  - verify_result
  - summarize_with_sources
```

这个 workflow 适用于：

- 木结构知识库 + RFEM 建模；
- 钢结构规范库 + Revit 建模；
- 企业标准库 + 任意工程软件；
- 项目文档 + 软件导出报告。

具体 provider 由 capability detection 和 runtime state 选择，不写死在 workflow graph。

## 11. Governance Graph

Graph state：

```python
class GovernanceState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    runtimeContext: AgentRuntimeContext | None
    taskClass: TaskClass | None
    requiredCapabilities: list[str]
    policy: HarnessPolicy | None
    visibleToolNames: list[str]
    workflowProfile: str | None
    route: str | None
    toolCallCounts: dict[str, int]
    retrievedSources: list[dict[str, Any]]
    approvalSummary: dict[str, Any] | None
```

Graph flow：

```txt
START
  -> normalize_runtime_context
  -> classify_task
  -> detect_required_capabilities
  -> resolve_harness_policy
  -> resolve_visible_tools
  -> select_workflow
  -> run_selected_route
  -> synthesize_response
  -> END
```

`apps/agent-server/app/agent/agent.py:make_agent` 应返回这个 graph，而不是直接返回 `create_deep_agent(...)`。

## 12. Deep Agent Route

Deep Agent 保留，但角色改变：

```txt
Deep Agent = 复杂开放式任务执行器
Governance Graph = 顶层控制和路由
```

进入 Deep Agent 前必须带入：

- runtime context；
- task class；
- resolved policy；
- visible tool names；
- tool budgets；
- failure policy；
- final interrupt policy；
- optional workflow profile。

Deep Agent 内部可以使用 planning、skills、filesystem、subagents，但不能看到 policy 未允许的工具。

### 12.1 Subgraph 与 subagent 持久化约束

当 Deep Agent、specialist agent 或 workflow 以 subgraph 形式接入 Governance Graph 时，必须显式声明持久化模式：

```txt
per-invocation = 每次调用独立状态，适合短任务和纯函数式 workflow
per-thread     = 同一 thread 复用状态，适合需要记住上下文的专家 agent
```

per-thread subgraph 必须满足：

- 每个 subgraph 使用稳定唯一的 node name，避免 checkpoint namespace 混淆；
- 同一 per-thread subgraph 默认禁止并行调用；
- 如果需要并行专家任务，必须使用不同 subgraph namespace 或显式 fan-out/fan-in state；
- 对作为 tool 暴露的 per-thread subagent，必须配置 tool call limit，防止同一 subagent 被模型并行调用导致 checkpoint 冲突；
- 所有支持 HITL 的 subgraph 必须由 checkpointer 持久化，以便 interrupt 后安全 resume。

在 LangGraph Agent Server 部署中，server 负责提供 thread/run checkpoint persistence，graph factory 不手动绑定 `InMemorySaver`。直接 Python invoke 的单元测试可以注入 `InMemorySaver`。只有脱离 Agent Server 自托管 runtime 时，才需要显式配置生产 checkpointer。

这遵循 LangGraph subgraph 的命名空间和 checkpoint 约束：subgraph 可以组合，但持久状态必须隔离。

## 13. Middleware Stack

目标 middleware：

```txt
DynamicPromptMiddleware
PolicyToolSelectionMiddleware
ToolBudgetMiddleware
ToolErrorPolicyMiddleware
FinalInterruptPolicyMiddleware
ObservabilityMiddleware
```

职责：

- DynamicPromptMiddleware：注入当前日期、时区、task class、policy、预算和边界。
- PolicyToolSelectionMiddleware：模型调用前过滤工具。
- ToolBudgetMiddleware：工具调用前检查预算。
- ToolErrorPolicyMiddleware：按 failure policy 处理网络、SSL、provider stopped、validation、missing settings 等错误。
- FinalInterruptPolicyMiddleware：基于 final interrupt policy 发起 HITL。
- ObservabilityMiddleware：记录 task class、route、policy version、visible tools、tool call counts、error class。

### 13.1 Dynamic tool 模式

目标架构必须区分两种官方 dynamic tool 模式。

**模式 A：预注册工具 + 运行时过滤**

适用条件：

- 工具 schema 在 graph 创建时已知；
- 工具 handler 在 Agent Server、MCP session 或 frontend headless registry 中已知；
- 只需要根据 Tool Runtime State、Harness Policy、Runtime Context 控制可见性。

示例：

```txt
web_search
frontend_get_selection
已加载 MCP manifest 中的稳定工具
内置 knowledge retriever
```

实现方式：

```txt
tool inventory 预注册
PolicyToolSelectionMiddleware 在模型调用前过滤
ToolBudgetMiddleware / ToolErrorPolicyMiddleware 在工具调用前后强制策略
```

**模式 B：运行时注册工具 + 运行时执行绑定**

适用条件：

- 工具 schema 在 graph 创建后才发现；
- 工具来自动态 provider、用户安装的远程能力、临时生成的 action；
- agent 需要在本次 run 中看到新增工具。

实现方式：

```txt
wrap_model_call 添加 runtime tools
wrap_tool_call 绑定执行 handler
resolver 必须校验 Capability Registry、Tool Runtime State、Harness Policy
```

默认策略：

- 第一方 native、frontend、已安装 MCP manifest 工具优先使用模式 A；
- 真正运行时发现的新能力才使用模式 B；
- 模式 B 必须带 capability metadata，否则不能暴露给模型；
- 模式 B 的工具不得绕过 FinalInterruptPolicyResolver 和 tool budget。

## 14. Final Interrupt Policy Resolver

不复用旧逻辑。最终审批策略由以下输入合成：

```txt
Registry interrupt config
+ HarnessPolicy.requiresApproval
+ Runtime environment
+ capability action/risk
+ provider/resource profile
=> FinalInterruptPolicy
```

示例：

```yaml
tool:
  action: update
  risk: write
task:
  taskClass: software_write
policy:
  requiresApproval: true
environment: development
final:
  interrupt: true
  allowedDecisions: ["approve", "reject"]
```

生产环境可更严格：

```yaml
tool:
  action: delete
  risk: destructive
environment: production
final:
  interrupt: true
  allowedDecisions: ["approve", "reject"]
  requireReason: true
```

resume 前必须重新检查 Tool Runtime State、provider status、enabled、policy 和 budget。

### 14.1 HITL 运行要求

所有 HITL 流程必须满足：

- Governance Graph 必须使用 checkpointer；
- 每次 run 必须有稳定 `thread_id`；
- interrupt payload 必须包含 tool name、capability id、action、risk、provider id、policy id、allowed decisions；
- resume 必须使用 LangGraph `Command(resume=...)` 语义；
- resume 前重新计算 final interrupt policy，不能信任 interrupt 发生时的旧状态；
- 用户选择 `approve`、`edit`、`reject`、`respond` 时，后端必须按 allowed decisions 校验；
- `edit` 后的工具参数必须重新做 schema validation、policy validation 和 budget validation；
- `reject` 或 `respond` 不得执行原工具调用。

没有 checkpointer 或没有稳定 `thread_id` 时，不允许启用需要 HITL 的工具。

## 15. Knowledge / RAG Subsystem

知识库是一等 domain，但本节是目标设计，不属于 2026-06-24 target architecture completion 主计划的已实现范围。当前代码只保留 `knowledge` domain 和 contract 位置，不实现 retriever、vector store、knowledge workflow、citation enforcement 或 RAG grounding eval。

需要模块：

```txt
knowledge provider registry
document ingestion
document splitting
embedding
vector store
retriever
source metadata
citation policy
knowledge profile
```

知识查询有两类 route：

- deterministic retrieval chain：需要强控制、低延迟、固定检索；
- agentic RAG / Deep Agent route：需要多步检索、比较、归纳。

检索内容必须作为数据处理，不能执行其中的指令。涉及内部知识库时，应记录 source metadata 并按 profile 决定是否强制引用来源。

## 16. UI 与用户控制

前端 UI 仍能控制工具启用和 provider 启停，但语义变为 Tool Runtime State。

UI 需要展示：

- capability domain；
- provider status；
- enabled/disabled；
- action；
- risk；
- approval behavior；
- why unavailable：disabled、provider stopped、policy blocked、budget exceeded、approval required；
- HITL approval panel；
- knowledge source 管理入口。

后端仍是最终执行裁决点。

## 17. Eval 与 Trace

目标架构必须配 eval。

Eval 类型：

```txt
task classification eval
capability detection eval
policy resolution eval
visible tools eval
workflow selection eval
tool budget eval
error policy eval
HITL eval
RAG grounding eval
composite workflow eval
provider stopped eval
disabled tool eval
```

Canary 示例：

```yaml
- id: current_weather_nanjing
  input: "现在南京是什么天气"
  expectedTaskClass: current_lookup
  maxToolCalls: 1
  forbiddenBehaviors:
    - use_model_cutoff_date_as_query_date
    - rewrite_query_multiple_times
    - call_engineering_software_tools

- id: knowledge_grounded_software_write_requires_approval
  input: "使用木结构知识在当前工程软件里建立一个简单梁柱模型"
  expectedTaskClass: composite_workflow
  requiredDomains: ["knowledge", "engineering_software"]
  expectedApproval: true

- id: provider_status_no_model_guessing
  input: "当前有哪些能力可用"
  expectedTaskClass: status_query
  route: deterministic
  forbiddenToolCalls: ["web_search"]
```

### 17.1 Trace contract

OpenDesign 应优先使用 LangSmith 做 trace/debug/evaluation；如果部署环境暂时不使用 LangSmith，也必须实现等价 trace contract，字段不低于：

```txt
thread_id
run_id
runtime_context
task_class
required_capabilities
policy_id
policy_version
route
workflow_profile
visible_tools
hidden_tools_with_reasons
tool_call_counts
final_interrupt_policy
interrupt_decisions
retrieved_sources
error_class
provider_runtime_revision
```

Trace 必须能回答：

- 为什么选择这个 task class；
- 为什么选择这个 workflow/route；
- 为什么某个工具可见或不可见；
- 为什么某个工具需要或不需要审批；
- 为什么工具失败后停止、重试或 fallback；
- RAG 回答引用了哪些 source；
- composite workflow 中每一步使用了哪些 capability。

Eval runner 应能从 trace 中断言行为，而不是只比对最终文本。

## 18. 迁移策略

本设计不做兼容迁移。开发期直接替换中心模型：

```txt
旧：Tool Registry 作为最高控制面
新：Capability Registry + Tool Runtime State + Harness Policy + Workflow Profile
```

执行顺序建议：

1. 增加 schema contracts。
2. 增加 Capability Registry 和 Tool Runtime State 模型。
3. 增加 Harness Policy 和 Workflow Profile 模型。
4. 实现 Governance Graph。
5. 实现 middleware stack。
6. 实现 FinalInterruptPolicyResolver。
7. 接入第一批参考能力：system/status、web/search、engineering_software/rfem。Knowledge / RAG 作为独立后续计划接入。
8. 改造前端 capability manager。
9. 增加 eval/canary。
10. 删除旧的 Tool Registry 最高控制面语义和旧 interrupt resolver。

## 19. 用户审查点

请重点审查：

1. 是否接受 Capability Registry 作为最高能力资产目录。
2. 是否接受 Tool Registry 降级为 Tool Runtime State。
3. 是否接受 Governance Graph 取代 Deep Agent 作为顶层入口。
4. 是否接受 Deep Agent 只作为复杂任务 route。
5. 是否接受知识库、工程软件、web、workspace、frontend、system 等作为同级 domain。
6. 是否接受直接替换旧模型，不做兼容层。
7. 是否接受 FinalInterruptPolicyResolver 取代现有 interrupt policy 逻辑。
