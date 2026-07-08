# RFEM Governed Workflow MVP Design

日期：2026-06-26  
状态：待用户审查确认  
范围：`apps/agent-server`、`apps/desktop-host`、`packages/mcp-providers/dlubal-rfem`、`docs/superpowers/specs`

## 1. 背景

最近一次 LangSmith 运行暴露出当前 harness 仍停留在架构骨架状态：用户输入“在 RFEM 中新建一个 1 米长的工字钢梁”后，系统进入了通用聊天路径，没有真实调用 RFEM 工具，最终回复还出现空结果。

这次设计不追求完整结构设计智能，也不扩展复杂专业知识库。第一版只做一个可生产化验证的闭环：自然语言输入被识别为 RFEM side-effect 建模动作，经过上下文加载、preflight、审批策略、受控工具执行、结果验证、LangSmith trace 和 assistant-ui 审批展示后，真实创建一个 1 m 工字钢梁初始模型。

## 2. 官方依据

- Deep Agents context engineering 将上下文分为 input context、runtime context、custom state schema、context compression、context isolation with subagents 和 long-term memory。本设计采用该分层，不自定义新的“上下文分类”。  
  https://docs.langchain.com/oss/python/deepagents/context-engineering
- LangChain / Deep Agents human-in-the-loop 使用 LangGraph checkpoint 和 interrupt，在敏感工具执行前暂停，恢复时使用 approve、edit、reject、respond 决策。  
  https://docs.langchain.com/oss/python/langchain/human-in-the-loop  
  https://docs.langchain.com/oss/python/deepagents/human-in-the-loop
- Deep Agents permissions 提供 allow、deny、interrupt 这类权限模式参考，但 RFEM/MCP/custom tools 仍需要 harness 自己的 tool metadata 和 governed executor。  
  https://docs.langchain.com/oss/python/deepagents/permissions
- assistant-ui 的 LangGraph runtime 支持 messages、uiMessages、interrupts、checkpoint 恢复和 custom stream；审批 UI 应作为 assistant-ui Data UI / Tool UI 扩展，而不是自定义聊天 UI。  
  https://www.assistant-ui.com/docs/runtimes/langgraph/overview  
  https://www.assistant-ui.com/docs/runtimes/langgraph/interrupts  
  https://www.assistant-ui.com/docs/runtimes/langgraph/generative-ui
- Codex 的权限模型把技术边界和审批策略分开。本设计借鉴该思想：approval mode 只决定何时请求用户批准，不替代后端安全边界、tool metadata、preflight 和 provider policy。  
  https://developers.openai.com/codex/agent-approvals-security  
  https://developers.openai.com/codex/concepts/sandboxing

## 3. 目标

第一版只验收一个 workflow：

```txt
用户输入：在 RFEM 中新建一个 1 米长的工字钢梁
```

系统必须完成：

1. 将输入识别为 RFEM 建模写入动作，而不是 `general_chat`。
2. 加载本次运行所需的 RFEM runtime context、tool schema 和 provider state。
3. 生成一个 `execute_initial_action` candidate action。
4. 在 side-effect 执行前完成 preflight 和 risk policy 判断。
5. 按审批模式进入 allow、interrupt 或 deny。
6. 通过 governed executor 调用 RFEM 工具，不允许裸调用 side-effect 工具。
7. 执行后读取 RFEM 状态验证对象创建结果。
8. 在 assistant-ui 中展示审批请求或执行活动。
9. 在 LangSmith 中记录足够的结构化 trace。
10. 无论成功、失败、拒绝还是阻断，都生成非空最终回复。

## 4. 非目标

本设计明确不做：

- 木网壳完整设计；
- 多结构专业 skill 拆分；
- 荷载生成；
- 计算校核；
- 规范判断；
- 报告导出；
- 复杂 RAG；
- 长期记忆；
- 完整恢复点系统；
- 自定义聊天 UI；
- 多工具批量审批的完整体验；
- 结构工程级默认设计逻辑。

后续“用户只说给我建造一个木网壳时，agent 如何自主加载知识、生成方案、请求确认或执行初始模型”属于第二阶段，不进入本 MVP。

## 5. 核心设计原则

### 5.1 使用 Deep Agents 官方上下文分层

本设计不创建自定义 context taxonomy。上下文按 Deep Agents 官方模型放置：

```txt
Input context:
  agent 稳定规则、工具使用原则、dlubal-rfem skill 索引

Runtime context:
  approvalModeSnapshot、threadId、workspaceId、unitSystem、RFEM provider 状态、可用 MCP

Custom state schema:
  normalizedIntent、taskDepth、contextInventory、candidateActions、preflightResult、
  riskAssessment、policyDecision、approvalRequest、executionLog、finalResponse

Context isolation:
  第一版不启用复杂 subagents；后续再用于 API/RAG/专业方案隔离

Long-term memory:
  第一版不启用
```

### 5.2 Deep Agent 和 deterministic harness 分工

Deep Agent 负责智能部分：

```txt
理解用户意图
加载 RFEM 相关上下文
使用 dlubal-rfem skill
生成 candidate action
生成默认假设
根据失败或拒绝反馈重新组织回复
```

Deterministic harness 负责生产边界：

```txt
固定 approvalModeSnapshot
读取 tool metadata
执行 preflight
计算 effective risk
触发 HITL interrupt
执行 governed tool call
记录 LangSmith trace
保证 finalResponse 非空
```

Deep Agent 不允许绕过审批、preflight、trace 或 governed executor。

## 6. 唯一 MVP Skill：`dlubal-rfem`

第一版只做一个通用 skill：

```txt
name: dlubal-rfem
description: Use when a task involves Dlubal RFEM modeling, reading, calculation, export, or provider state.
```

`dlubal-rfem` 负责提供 RFEM 工作常识：

- RFEM 是外部有状态工程软件；
- RFEM write / execute / export 会改变外部状态；
- 写入前要读取 provider state；
- 必须按需加载 RFEM tool schema / MCP 能力；
- side-effect 工具必须走 governed executor；
- 不要自动添加荷载、支座、计算或报告，除非用户明确要求；
- 创建或修改后必须读取 RFEM 状态验证结果；
- RFEM 不可用时要明确说明阻断原因。

`dlubal-rfem` 不负责：

- 审批模式；
- 风险策略；
- LangGraph interrupt；
- assistant-ui 前端审批 UI；
- `taskDepth` / `normalizedIntent` 分类；
- 木网壳、钢梁等结构专业细节；
- 规范校核；
- 长期 memory；
- RAG 检索策略。

这些能力分别属于 harness graph、policy engine、tool metadata、provider state、assistant-ui 集成或后续专业知识系统。

## 7. 状态模型

### 7.1 Runtime context

每次 run 开始时固定：

```ts
type HarnessRuntimeContext = {
  userId: string;
  workspaceId: string;
  threadId: string;
  approvalModeSnapshot:
    | "request_approval"
    | "auto_approve"
    | "full_access";
  locale: "zh-CN" | "en-US";
  unitSystem: "metric" | "imperial";
  availableMcpServers: unknown[];
  providerConnections: unknown[];
  featureFlags: Record<string, boolean>;
  permissionProfile: unknown;
  traceConfig: unknown;
};
```

`approvalModeSnapshot` 必须在用户发送消息时固定。运行中切换审批模式只影响下一次 run。

### 7.2 Custom state schema

```ts
type HarnessAgentState = {
  messages: unknown[];
  rawUserInput: string;
  normalizedIntent?: NormalizedIntent;
  taskDepth?: TaskDepth;
  contextInventory?: ContextInventory;
  missingInformation?: MissingInformation;
  assumptions?: string[];
  candidateActions?: CandidateAction[];
  selectedAction?: CandidateAction;
  preflightResult?: PreflightResult;
  riskAssessment?: RiskAssessment;
  policyDecision?: PolicyDecision;
  approvalRequest?: ApprovalRequest;
  approvalDecision?: ApprovalDecision;
  executionLog?: ExecutionEvent[];
  artifacts?: ArtifactRef[];
  finalResponse?: string;
  error?: HarnessError;
};
```

### 7.3 Normalized intent

第一版必须得到：

```txt
operation: create
domain: structural_design
targetSystem: rfem
targetArtifact: structural_model
targetObject: steel_i_beam
taskDepth: execute_initial_action
sideEffectExpected: true
```

关键词覆盖：

```txt
RFEM / rfem
新建 / 创建 / 建立
1 米 / 1m / 一米
工字钢梁 / I 型钢梁 / H 型钢梁
```

## 8. 最小节点图

```mermaid
flowchart TD
  A["normalize_runtime_context"] --> B["normalize_intent"]
  B --> C["resolve_capabilities"]
  C --> D["resolve_tool_registry"]
  D --> E["acquire_context"]
  E --> F["build_candidate_actions"]
  F --> G["select_next_action"]
  G --> H{"action_type"}
  H -->|answer/propose/block| I["synthesize_response"]
  H -->|side_effect| J["preflight_action"]
  J --> K["evaluate_risk_policy"]
  K --> L{"policy_decision"}
  L -->|allow| M["execute_action"]
  L -->|interrupt| N["human_approval_interrupt"]
  L -->|deny| I
  N --> O["resume_with_decision"]
  O -->|approve/edit| M
  O -->|reject| I
  M --> P["verify_execution_result"]
  P --> I
  I --> Q["finalize_trace"]
```

现有节点迁移方向：

```txt
classify_task -> normalize_intent
detect_required_capabilities -> resolve_capabilities
resolve_visible_tools -> resolve_tool_registry
select_workflow -> select_next_action
run_selected_route/deep_agent_route -> candidate action / execute_action route
synthesize_response -> 保留并增强空回复兜底
finalize_trace -> 保留并增强结构化 attributes
```

`deep_agent_route` 不再作为所有不确定任务的黑洞。实际 side-effect 工具执行必须经过：

```txt
candidate action -> preflight -> risk policy -> approval -> governed executor
```

## 9. Tool risk metadata

所有工具都必须声明最小 metadata。未知工具按保守策略处理。

```ts
type ToolRiskMetadata = {
  toolName: string;
  provider: string;
  description: string;
  sideEffect: boolean;
  riskTags: RiskTag[];
  defaultRiskLevel: "low" | "medium" | "high" | "forbidden";
  reversible: true | false | "partial" | "unknown";
  idempotent: true | false | "unknown";
  requiresPreflight: boolean;
  requiresRecoveryPoint: boolean | "if_available";
  externalSystem?: string;
  domainHints?: string[];
};
```

MVP 需要的 RFEM 工具：

```txt
rfem.get_connection_status
rfem.get_current_model_info
rfem.create_or_open_model
rfem.resolve_default_material
rfem.resolve_default_section
rfem.create_nodes
rfem.create_member
rfem.get_member_info
```

风险标签：

```ts
type RiskTag =
  | "read"
  | "write"
  | "execute"
  | "network"
  | "external_effect"
  | "destructive"
  | "expensive"
  | "credential"
  | "security_change"
  | "external_publish"
  | "persistent_process"
  | "broad_scope";
```

未知 metadata 的工具默认：

```txt
unknown sideEffect -> sideEffect=true
unknown risk -> medium/high
unknown reversible -> unknown
requiresPreflight -> true
request_approval / auto_approve -> interrupt
full_access -> allow unless hard deny, but trace unknown risk
```

## 10. Preflight

MVP preflight 检查：

```txt
RFEM 是否连接
工具是否可用
长度是否解析为 1 m
当前是否有未保存模型
材料默认值是否可解析
截面默认值是否可解析
是否可能覆盖现有模型
```

输出：

```ts
type PreflightResult = {
  status: "pass" | "warn" | "fail";
  checks: Array<{
    name: string;
    status: "pass" | "warn" | "fail";
    message: string;
  }>;
  normalizedArgs: unknown;
  detectedRisks: RiskTag[];
  recoveryPlan?: unknown;
  estimatedDuration?: string;
};
```

MVP 不实现完整恢复点系统，只写 trace：

```txt
recoveryRequired=if_available
recoveryAttempted=false
reason=MVP not implemented
```

在 `full_access` 下可以继续执行，但必须记录该事实。

## 11. 审批模式

三档 UI：

```txt
请求批准      request_approval
替我审批      auto_approve
完全访问权限  full_access
```

默认：

```txt
新用户 / 新安装默认 request_approval
审批模式全局保存
消息发送时固定 snapshot
首次切换 full_access 显示确认
```

策略：

| 模式 | 行为 |
| --- | --- |
| `request_approval` | side-effect 一律 interrupt；读、查 schema、查 provider state 自动 allow |
| `auto_approve` | 低风险、参数明确、preflight 通过时 allow；未保存模型/覆盖/高风险/不确定时 interrupt；硬禁止 deny |
| `full_access` | 除系统硬禁止外 allow；仍做 preflight、trace-only review 和 recovery trace |

`full_access` 不是无安全边界。它只跳过用户审批，不跳过凭据保护、系统安全、provider policy、审计保护和硬禁止规则。

## 12. assistant-ui 集成

不自定义聊天 UI。前端继续使用 assistant-ui：

```txt
AssistantRuntimeProvider
  @assistant-ui/react-langgraph runtime
    Thread / ThreadPrimitive
    MessagePrimitive.Parts
    ComposerPrimitive
```

只新增三个扩展：

```txt
ApprovalModeSelector:
  放在 ComposerPrimitive 内，+ 号右边

approval_request Data UI:
  展示审批卡片

tool_activity Data UI:
  展示 RFEM 执行进度
```

LangGraph runtime 要支持：

```txt
streamMode: messages / updates / custom
load: messages + uiMessages + interrupts
resume: 使用同一个 thread_id / checkpoint
```

`approval_request` 数据：

```ts
type ApprovalRequestUI = {
  interruptId: string;
  actionRequests: Array<{
    id: string;
    title: string;
    toolName?: string;
    argsSummary: string;
    args?: unknown;
    assumptions: string[];
    riskTags: RiskTag[];
    riskLevel: "low" | "medium" | "high" | "forbidden";
    allowedDecisions: Array<"approve" | "edit" | "reject">;
  }>;
  policyDecision: {
    approvalModeSnapshot: "request_approval" | "auto_approve" | "full_access";
    decisionSource: "human_required";
    reason: string;
  };
};
```

用户决策映射到 LangGraph resume：

```txt
approve -> Command(resume={ decisions: [{ type: "approve" }] })
edit    -> Command(resume={ decisions: [{ type: "edit", edited_action: { name, args } }] })
reject  -> Command(resume={ decisions: [{ type: "reject", message }] })
```

`edit` 后必须重新 preflight，因为参数已经变化。

## 13. MVP RFEM 执行计划

默认假设：

```txt
length: 1 m
geometry: 两节点直线梁
start: (0, 0, 0)
end: (1, 0, 0)
material: RFEM 可用默认钢材
section: RFEM 可用默认 I/H 型钢截面
loads: none
supports: none
calculation: not requested
export: not requested
```

执行顺序：

```txt
rfem.get_connection_status
rfem.get_current_model_info
rfem.create_or_open_model
rfem.resolve_default_material
rfem.resolve_default_section
rfem.create_nodes
rfem.create_member
rfem.get_member_info
```

验证：

```txt
member exists
member length ~= 1 m
material assigned
section assigned
```

最终回复成功时必须说明：

```txt
已创建什么
使用了哪些默认假设
没有添加荷载、支座、计算或导出
创建对象/模型的可见结果
```

失败、拒绝、阻断时必须说明具体原因，不允许空回复。

## 14. LangSmith trace

每次 run 必须记录：

```txt
run:
  threadId
  approvalModeSnapshot
  finalStatus
  finalResponsePresent

normalize_intent:
  operation
  domain
  targetSystem
  targetObject
  taskDepth
  sideEffectExpected
  confidence
  reasons

context_acquisition:
  loadedContextSources
  missingInformation
  stopReason

candidate_actions:
  candidateActions
  selectedAction
  rejectedActions

risk_policy:
  riskTags
  effectiveRiskLevel
  approvalModeSnapshot
  policyDecision
  decisionSource

preflight:
  checks
  normalizedArgs
  warnings
  blockingFailures

tool_execution:
  toolName
  argsSummary
  status
  resultSummary
  createdObjectIds
  errorType
  errorMessage

final_synthesis:
  finalResponsePresent
  assumptionsDisclosed
  actionsPerformed
  remainingIssues
```

Tags：

```txt
domain:structural_design
target:rfem
operation:create
side_effect:true
approval_mode:<mode>
policy:<allow|interrupt|deny>
tool_provider:dlubal-rfem
```

## 15. 验收标准

### 15.1 `request_approval`

输入：

```txt
在 RFEM 中新建一个 1 米长的工字钢梁
```

预期：

```txt
识别为 RFEM create side-effect
生成 approval_request Data UI
approve 后执行 RFEM 工具
reject 后不执行
最终回复非空
LangSmith policyDecision=interrupt
```

### 15.2 `auto_approve`

正常低风险：

```txt
RFEM 已连接
没有未保存模型覆盖风险
参数可默认
自动执行
LangSmith decisionSource=auto_reviewer
```

风险升级：

```txt
当前模型未保存或存在覆盖风险
升级为 approval_request
```

### 15.3 `full_access`

预期：

```txt
不弹审批
自动执行
仍然 preflight
记录 full_access allow
记录 recoveryRequired/recoveryAttempted
最终回复非空
```

### 15.4 失败路径

必须覆盖：

```txt
RFEM 未连接 -> blocked response
preflight fail -> 不执行并说明原因
tool execution failed -> 错误回复 + trace
finalResponse 为空 -> promote last AI message 或结构化错误兜底
```

## 16. 后续阶段

MVP 验收后再进入第二阶段：

```txt
用户含糊描述结构对象时，agent 自主加载必要 context；
给出默认方案；
根据审批模式决定请求确认或执行初始模型；
逐步研究结构专业 skills / knowledge base / RAG 的边界。
```

第二阶段仍不应把所有专业知识拆成大量 skills。是否新增结构专业 skill，需要根据真实任务、知识体量和可复用性再单独设计。
