# Agent Harness Contract

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: Desktop Host, Agent Server, tool contracts, evals

本文档是 OpenDesign Agent Harness 的维护契约。任何新能力、provider、workflow、middleware 或 UI 控制项都必须能落到这里的字段和优先级里。

## Runtime Context

每次 run 至少维护：

```txt
threadId
runId
modelName
currentDate
timezone
environment
```

相对日期、实时查询、审批 resume 和 trace 都必须使用 runtime context，不得使用模型知识库截止日期替代当前日期。

## Task Classes

第一版 task class：

```txt
current_lookup
status_query
software_read
software_write
software_execute
software_export
workspace_file
general_chat
unknown
```

明确低歧义任务可 rule-first 分类；其他任务使用受约束 structured output。高风险不明确任务必须归入 `unknown` 或 ask_user，不自动执行。

## Capability Domain / Action / Risk

domain：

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

常用 action：

```txt
read
search
retrieve
create
update
delete
execute
export
write
```

常用 risk：

```txt
read
external_effect
write
destructive
expensive
privacy_sensitive
credential_sensitive
```

工具级 action/risk 来自 provider manifest 或内置工具定义，并写入 Tool Runtime State。Capability 可以声明能力全集，但单个工具执行使用工具级 action/risk。

## Policy Resolution

优先级：

```txt
runtime environment
  > explicit run/session policy
  > task class policy
  > provider/capability profiles
  > defaults.yaml
```

最终 policy 包含：

```txt
allowedDomains
allowedActions
allowedRisks
toolBudget
failurePolicy
approvalPolicy
routePolicy
```

## Workflow Selection

route precedence：

```txt
deterministic status/current routes
  -> workflow profile for known software/workspace tasks
  -> Deep Agent route for complex open tasks
  -> ask_user for unknown/high-risk ambiguous tasks
```

Deep Agent 不是最高 harness。它只能在 Governance Graph 决定进入 deep_agent route 后使用，并且只能看到 policy-visible tools。

## Visible Tool Formula

```txt
visible_tools =
  Capability Registry
  ∩ Tool Runtime State
  ∩ Tool Inventory
  ∩ Harness Policy
  ∩ Required Capabilities
  ∩ Runtime Context
```

隐藏原因必须稳定记录：

```txt
disabled
provider_stopped
provider_error
provider_unknown
missing_capability_metadata
missing_tool_metadata
capability_provider_mismatch
tool_metadata_mismatch
policy_blocked
capability_not_required
```

## Budget Semantics

`maxToolCalls` 限制单次 run 总调用数。`maxCallsPerTool` 限制单工具调用数。成功、失败和被 middleware 捕获的调用都应计入预算。`allowQueryRewrite=false` 时，实时查询不得用多次搜索重写 query。

## Error Classes

稳定 error class：

```txt
tool_disabled
provider_stopped
provider_error
provider_unknown
missing_capability_metadata
missing_tool_metadata
policy_blocked
budget_exhausted
approval_required
invalid_resume
runtime_revision_changed
validation_error
network_error
unexpected_error
capability_unavailable
```

用户可见文本可以本地化，但 trace 和 eval 必须使用稳定 error class。

## Interrupt Payload

payload 至少包含：

```txt
interruptId
threadId
runId
toolCallId
toolName
capabilityId
providerId
action
risks
policyId
policyVersion
allowedDecisions
requireReason
arguments
runtimeRevision
```

allowed decisions：

```txt
approve
edit
reject
respond
```

resume 必须使用 LangGraph `Command(resume=...)` 语义，并在同一 thread 上恢复。resume 前后都要重新校验 runtime/policy/budget。

## Trace Fields

每次 run trace 至少包含：

```txt
task_class
classification_reason
required_capabilities
capability_resolution_reason
policy_id
policy_version
route
workflow_profile
workflow_selection_reason
visible_tools
hidden_tools_with_reasons
provider_runtime_revision
tool_events
approval_events
error_class
final_response
```

trace-based eval 必须从这些字段断言行为，不只断言最终文本。

## Versioning Rules

- schema 变更必须同步 `packages/tool-contracts`、Python、Rust、TypeScript。
- 新 domain/action/risk 必须更新本文件、schema example 和 eval。
- 删除旧字段必须删除 reader/writer/facade/test，不保留静默兼容层。
- Knowledge/RAG 字段可以保留为目标 contract，但实现必须由单独计划落地。
