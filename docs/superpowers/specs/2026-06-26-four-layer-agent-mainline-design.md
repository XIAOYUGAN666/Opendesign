# Four-Layer Agent Mainline Design

日期：2026-06-26  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`packages/tool-contracts`、`docs/architecture`

## 1. 背景

当前 Agent Server 已有 Capability Registry、Tool Runtime State、Harness Policy、Workflow Profile、Governance Graph、Deep Agent factory 和若干 deterministic workflow，但职责边界已经混在一起：

- `software_read/write/execute/export` 过早把主线绑定到“软件操作”业务分类。
- `workspace_file` 出现在 registry/schema/test 中，但没有可执行主路径。
- Deep Agent 被作为 fallback route 使用，容易变成绕过主线治理的黑洞。
- RFEM MVP 设计和历史残留把业务流程混进通用执行架构。

目标不是把某个业务 workflow 跑通，而是建立一条领域无关、可生产化的智能体主线。RFEM、web、workspace、CAD、分析软件、文件导出等都只能作为 capability/tool provider 接入，不能定义顶层架构。

## 2. 目标架构

主线由四层工程协同组成：

```txt
User Intent
  -> Prompt Contract
  -> Context Assembly
  -> Harness Plan / Execute
  -> Loop Controller
  -> Final Response / Artifact
```

四层职责：

1. Prompt Engineering：确保任务被准确表达。核心对象是指令、约束、示例、输出协议和任务契约。
2. Context Engineering：确保模型看到正确的信息。核心对象是检索、上下文窗口、记忆、引用、runtime state 和信息质量。
3. Harness Engineering：确保模型可以安全可靠地行动。核心对象是工具接口、权限沙箱、状态管理、审批、验证和日志。
4. Loop Engineering：确保系统能在反馈中收敛。核心对象是观察、评估、重试、终止条件、人类介入和循环治理。

这些层不是平行模块，也不是互相替代的抽象。Prompt 定义任务目标，Context 根据目标装配信息，Harness 在信息环境内安全执行，Loop 根据观察结果决定继续、重试、升级给人或终止。

## 3. LangChain 开源栈分层

采用组合式架构，而不是单选一个框架：

- LangChain：底层模型、prompt、tools、retrievers、output parser、structured output。
- LangGraph：顶层状态机，负责主线节点、条件边、循环、HITL、checkpoint 和 traceable state。
- Deep Agents：可选开放式执行 lane，只能在主线授权后作为子图/子 agent 使用，不能绕过 Prompt/Context/Harness/Loop。

推荐主线：

```txt
LangGraph Governance Mainline
  prompt_contract
  context_assembly
  action_planning
  permission_and_preflight
  governed_execution
  observation_and_verification
  loop_decision
  synthesize_response
```

LangChain primitives 在每个节点内部使用。Deep Agents 只在 `action_planning` 或 `governed_execution` 明确选择开放式执行时进入，并且必须继承同一套 capability visibility、approval、runtime revision、checkpoint、interrupt 和 trace。

## 4. 主线节点边界

### 4.1 `prompt_contract`

输入用户消息和 runtime context，输出结构化任务契约：

- user goal；
- explicit constraints；
- missing assumptions；
- required output protocol；
- risk class；
-是否允许行动，还是只能回答/澄清。

它不选择具体业务 workflow，不读 provider，不执行工具。

### 4.2 `context_assembly`

根据任务契约收集上下文：

- conversation state；
- runtime date/time/user/workspace；
- capability registry；
- tool runtime state；
- relevant docs/retrieval/memory；
- provider manifests；
- prior observations。

它不执行 side-effect 工具，只返回带引用和质量标记的 context bundle。

### 4.3 `action_planning`

基于任务契约和 context bundle 生成候选行动：

- answer only；
- ask user；
- retrieve more；
- call read tool；
- request side-effect approval；
- delegate to Deep Agent lane；
- terminate。

计划必须是领域无关的 action model，不能是 `software_write`、`rfem_beam_create` 这类顶层 workflow 名。

### 4.4 `permission_and_preflight`

把候选行动映射到 capability/tool，并做执行前验证：

- domain/action/risk 是否被 policy 允许；
- provider 是否 running；
- tool 是否 enabled；
- runtime revision 是否匹配；
- 参数是否通过 schema；
- side-effect 是否需要 approve/edit/reject/respond。

它可以中断等待用户，但不能自行调用危险工具。

### 4.5 `governed_execution`

唯一允许执行工具的主线节点。要求：

- 所有工具调用经过 governed executor；
- 执行前重新读取可变状态；
- 写入结构化 tool events；
- 捕获错误并分类；
- 不允许裸调用 MCP/desktop/script side-effect 工具。

### 4.6 `observation_and_verification`

把执行结果变成 observation：

- result artifact；
- provider state read-back；
- expected vs actual；
- error class；
- confidence；
- citations/log references。

这一步决定 Harness 的行动是否真的完成，而不是只看工具返回是否成功。

### 4.7 `loop_decision`

根据 observation 决定：

- finish；
- retry with bounded budget；
- ask user；
- revise plan；
- retrieve more context；
- escalate to Deep Agent lane；
- stop with visible error。

Loop 必须有预算、终止条件和 trace，不允许无限自循环。

### 4.8 `synthesize_response`

只负责生成最终用户可见结果：

- 成功结果；
- 阻断原因；
- 审批等待；
- 需要用户补充的信息；
- 引用和日志摘要。

它不再补做工具调用，不改变执行结果。

## 5. 当前代码归类

### 保留为主线基础设施

- `app/agent/governance/graph.py`：继续作为 LangGraph 顶层入口，但节点需要重命名和重分层。
- `app/agent/capabilities/*`：Capability Registry。
- `app/agent/tools/runtime_state.py`：Tool Runtime State。
- `app/agent/tools/inventory.py`、`visibility.py`、`executor.py`：Harness 执行基础。
- `app/agent/policy/*`：Harness Policy 和审批策略。
- `app/agent/deep_agent/factory.py`：保留，但只能作为受治理 lane。

### 降级为旧兼容或待迁移

- `workflows/software_read.py`
- `workflows/software_write.py`
- `workflows/software_execute.py`
- `workflows/software_export.py`
- `workflows/software_common.py`

这些文件代表旧的业务分类 workflow，不应继续作为目标主线。第一阶段可以先让测试通过，但新的主线不再新增 `software_*` 分支。

### 删除或移出主线

- RFEM MVP workflow 和 business workflow hooks：不进入主线。
- `workspace_file` workflow profile：当前不可执行，应从默认 registry/schema/test 移除，除非同时实现为通用 capability action。
- `__pycache__` 和历史 `.pyc` 残留：直接清理。
- 任何按 provider 或业务对象命名的顶层 workflow：不进入主线。

## 6. 删除原则

删除不是为了减少文件数量，而是为了消除错误抽象：

1. 顶层 workflow 名不得绑定具体业务域。
2. 未实现的 profile 不得出现在默认 registry 中。
3. Deep Agent 不得作为 bypass route 跳过 Harness。
4. Side-effect 工具不得绕过 `governed_execution`。
5. RFEM、CAD、文件、web、RAG 都应通过 capability/context/action model 接入。

## 7. 第一阶段实现目标

第一阶段只建立可运行骨架，不接业务固定流程：

1. 新增或重构 Governance Graph 为四层主线节点。
2. 定义 `PromptContract`、`ContextBundle`、`ActionPlan`、`Observation`、`LoopDecision` 状态对象。
3. 将现有 tool visibility / executor / approval 接到 `permission_and_preflight` 与 `governed_execution`。
4. 删除 `workspace_file` 默认 workflow profile 和相关“已支持”断言。
5. 清理 `workflows/__pycache__` 和 RFEM MVP 残留。
6. 将 `software_*` 标记为 legacy，或在计划中迁移到通用 `ActionPlan`。
7. 更新测试：验证一条领域无关主线能完成 answer-only、read-tool、side-effect approval、blocked-provider 四类路径。

不在第一阶段做：

- RFEM 专用 workflow；
- 木网壳专业设计；
- 长期记忆；
- 完整 RAG；
- 多 agent 自动协作；
- 自定义复杂 UI。

## 8. 验收标准

主线跑通必须满足：

1. 用户输入先生成任务契约，而不是直接进入业务 workflow。
2. Context assembly 能输出带来源的上下文包。
3. Harness 只通过 governed executor 调工具。
4. Side-effect 行动能稳定 interrupt，并在 resume 后重新验证 runtime revision。
5. Loop 有明确预算和终止条件。
6. Deep Agent lane 只能在主线授权后进入。
7. trace 能显示四层状态，而不是只显示 route/workflowProfile。
8. `software_*`、`workspace_file`、RFEM MVP 都不是主线成立的前提。

## 9. 迁移后目录意图

目标结构：

```txt
app/agent/
  graph/
    mainline.py              # LangGraph four-layer mainline
    state.py                 # PromptContract / ContextBundle / ActionPlan / Observation
  prompt/
    contract.py              # Prompt Engineering layer
  context/
    assembly.py              # Context Engineering layer
  harness/
    permissions.py
    executor.py
    verification.py
  loop/
    decision.py
    budgets.py
  deep_agent/
    factory.py               # governed lane only
  workflows/
    legacy_software_*.py     # temporary, if kept during migration
```

实际迁移可以分步完成，不要求一次性移动所有文件。关键是主线命名和状态边界先明确。

## 10. 风险

- 直接删除 `software_*` 会导致现有测试大面积失败。应先引入四层主线测试，再迁移旧测试。
- 如果 Deep Agent fallback 不收紧，复杂任务会继续绕过 Harness。
- 如果只改文档不改 trace，后续仍看不出每次运行经过了哪一层。
- 如果把 RFEM 继续做成 workflow，主线会再次被业务对象污染。
