# OpenDesign Claude 对齐工具审批设计

日期：2026-07-19
状态：设计已批准；尚未实施
适用范围：Desktop Host、LangGraph Agent Server、Dlubal RFEM MCP 连接器设置页及相关测试/文档

## 1. 决策摘要

OpenDesign 采用“**Claude 对齐的审批体验，OpenDesign 自有的官方框架架构**”。

- 用户体验以 Claude Desktop / Cowork 当前公开的审批行为为成熟参考：输入框提供 `Manual / Auto / Skip`，连接器设置为每个工具提供 `Always allow / Ask / Block`，等待人工决定时在输入框正上方展示紧凑审批卡。
- 审批卡只提供 `Deny`、`Allow once`、`Allow for this task`、`Allow for all tasks` 四个产品动作；不在卡内修改参数、不填写拒绝理由、不批量审批。
- `Manual` 由确定性策略决定直接执行、阻止或请求人工；`Auto` 对写入、删除和未知风险调用使用独立的 DeepSeek 审查模型；`Skip` 跳过普通审批，但永远不能绕过 `Block` 和系统保留动作。
- 后端继续使用 Deep Agents / LangChain 官方 Human-in-the-loop、LangGraph checkpoint/interrupt/resume、Runtime Context、State 和 Store。Desktop 不执行工具、不复制 Agent 状态机，Tauri 不保存或判定审批策略。
- 审查模型固定为独立的 `deepseek-v4-flash`，不复用当前任务模型；审查故障不回退到任务模型，而是转为人工审批。
- RFEM 当前处于开发阶段。RFEM 建模、编辑、删除、覆盖、运行脚本、计算、保存和关闭模型属于普通工程软件动作，不因“有副作用”而被升级为系统保留动作；它们按照模式、工具策略和 Auto 审查正常处理。

该设计的第一顺位验收标准不是“功能大致相同”，而是：**审批页面结构、层级、操作节奏、紧凑度和状态反馈应让熟悉 Claude 的用户一眼理解。** OpenDesign 使用自己的品牌和设计 token，不复制 Anthropic 私有素材，也不推断 Claude 的私有内部架构。

实施 UI 前应以当时最新 Claude Desktop / Cowork 版本建立一组只读视觉参考，至少覆盖模式菜单、单张审批卡、多张审批卡、连接器工具权限和 Auto 状态。实现验收时逐屏对照信息层级、按钮顺序、间距、折叠和焦点行为；如果 Claude 后续改版，以本文已经确认的产品语义为准，视觉细节再单独评估，不能静默改变本文策略。

### 1.1 替代关系与保留边界

本文及配套的 `docs/superpowers/plans/2026-07-19-claude-aligned-tool-approval-implementation.md` 是工具审批功能唯一有效的设计与实施依据。历史文档继续保留为演进记录，但其中与本文冲突的审批入口、按钮、策略和恢复方式均被替代，尤其包括：

- `2026-06-21-assistant-ui-thread-runtime-implementation.md` 中由消息内 `ToolFallback` 直接调用 `respondToApproval` 的审批方式；
- `2026-06-21-desktop-agent-mvp-integration-implementation.md` 中由 LangGraph runtime 的 `respondToApproval` 直接恢复单个工具审批的旧约定；
- `2026-06-21-dlubal-rfem-mcp-composer-ui-implementation.md` 中旧的 Composer 审批卡行为；
- `2026-06-27-assistant-ui-langchain-runtime.md` 中页面顶部 `LangChainInterruptPanel` 的审批布局；
- `2026-07-17-dual-axis-context-engineering-implementation.md` 中为旧 panel / fallback 延续的审批匹配与展示规则。

替代只针对冲突的工具审批语义，不删除或废弃以下官方基础设施：

- LangGraph checkpoint、interrupt、`Command(resume=...)` 和 assistant-ui LangGraph runtime；审批 Dock 使用锁定版本公开的 `useLangChainSubmit` 提交一个 `Command(resume=..., update=...)`；
- assistant-ui `MessagePrimitive.GroupedParts` 与 `ToolGroup` 的连续工具调用分组；
- 本地可定制的 `ToolFallback` 对工具名、参数、执行中、成功、失败、取消和结果的展示；
- 既有 LangGraph runtime、消息仓库和 Tool UI 注册机制。

新旧审批入口不得并存：同一个 LangGraph tool call 只能由 Composer 上方的 Approval Dock 收集人工决定并 Resume。`ToolFallback` 不再提交审批。

## 2. 背景与问题

当前主线已经具备基于 MCP `ToolAnnotations` 的 LangChain / Deep Agents HITL，并能通过 LangGraph interrupt/resume 暂停和恢复工具调用。但当前体验仍有四个缺口：

1. 写入类工具容易反复要求用户逐次批准，无法按任务或全局形成清晰授权。
2. Desktop 现有 HITL 面板和 tool fallback 还没有形成 Claude 风格的统一 Approval Dock。
3. 连接器设置当前以工具可见性开关为主，无法表达“可用但每次询问”和“始终允许”。
4. 后端还没有 `Auto` 所需的独立安全审查决策层，也没有明确的模式快照、失败降级和跨任务持久化语义。

本设计在不引入自研 Agent runtime、私有工具协议或第二套 schema 的前提下，补齐上述产品闭环。

## 3. 目标与非目标

### 3.1 目标

- 首次安装默认进入 `Auto`，显著减少普通工程任务中的手工批准次数。
- 让用户在输入框附近完成全部当前审批，不必在消息历史中寻找某条工具调用。
- 让用户能以“单次、当前任务、所有任务”三个授权范围快速决定。
- 让连接器页成为每工具长期策略的唯一用户设置入口。
- 对多个同时待审批调用逐项决定，并严格按 LangGraph 要求一次提交完整 decision 列表。
- 让自动批准、自动阻止和故障转人工的状态简洁、可追踪、不可与真实工具执行结果混淆。
- 保持 Desktop、Tauri、Agent Server 和 MCP provider 的既有架构边界。

### 3.2 非目标

- 不实现企业组织策略、RBAC、管理员角色或远程策略下发。
- 不实现卡内参数编辑；参数错误时用户拒绝，并在输入框告诉 Agent 如何修改。
- 不实现批量全部允许、全部拒绝或跨卡联动按钮。
- 不实现复杂风险仪表盘、规则编辑器、策略 DSL 或自研审批工作流引擎。
- 不把审批策略放进 Tauri、本地进程状态、MCP 私有 manifest 或 Desktop `localStorage`。
- 不声称复刻 Claude 的内部实现；只对齐其公开可观察的交互与权限语义。
- 不因为 RFEM 操作有副作用而默认限制开发阶段的工程软件操作。

## 4. 官方能力基线

设计依赖以下官方能力，实施前仍需以锁定版本的实际 API 进行编译和集成验证：

- Claude 公开帮助文档定义 `Manual / Auto / Skip` 三种模式，以及按工具配置 `Always allow / Needs approval / Blocked` 的用户模型。本设计沿用其可理解性，并把个人设置文案定为用户已经确认的 `Always allow / Ask / Block`。
- Deep Agents / LangChain `interrupt_on.when(ToolCallRequest)` 可根据当前调用条件决定是否进入官方 HITL；条件中断要求 `langchain>=1.3.3`，当前锁定版本为 `1.3.11`。
- `HumanInTheLoopMiddleware` 支持限制 `allowed_decisions`。本设计仅向官方中间件提交 `approve` 或 `reject`，不启用 `edit`/`respond`。
- LangGraph checkpoint 保存任务状态和 interrupt；恢复继续使用 `Command(resume=...)` 的官方语义。
- LangChain middleware 的异步 model/tool 包装器用于审查和最终执行门禁；自定义 Deep Agent state 承载任务内状态，LangGraph Store 承载跨任务策略。
- assistant-ui Composer、Tool UI 和 LangGraph interrupt runtime 用于组合模式选择器、状态记录、审批展示和恢复，不建立第二套前端消息仓库。
- assistant-ui 的 `ToolFallback` 是复制到项目后可定制的本地 registry 组件；本设计删除其默认 Approval 子组件，但保留参数、结果与执行状态展示。`ToolGroup` 只负责对连续 tool-call parts 分组，不负责审批决策。
- DeepSeek V4 thinking + JSON Output 用于结构化审查。由于 thinking 模式不支持 `tool_choice`，审查模型必须使用 `json_mode`，不得使用会强制 `tool_choice` 的 function-calling structured output。

## 5. 产品术语

| 产品术语 | 技术含义 |
|---|---|
| 任务 | 一个 LangGraph Thread |
| 一次执行 | 一个 LangGraph Run，包括 interrupt 后的同一执行恢复 |
| 模式 | `manual`、`auto` 或 `skip` |
| 工具策略 | 某个连接器实例内某个工具的 `always_allow`、`ask` 或 `block` |
| 单次授权 | 仅批准当前 tool call |
| 任务授权 | 当前 Thread 对该工具的授权 |
| 全局授权 | 将该工具的跨 Thread 策略写为 `always_allow` |
| 系统保留动作 | 无论普通模式和授权如何都必须人工确认的控制面动作 |
| Auto 审查 | 独立 DeepSeek 审查模型对一个写入/删除/未知调用给出 `allow/ask/deny` |
| Approval Dock | 紧贴输入框上方、承载一个或多个审批卡的区域 |

工具的稳定身份为：

```text
ToolIdentity = connector_instance_id + tool_name
```

`connector_instance_id` 是安装时生成并持久化的不透明实例标识：跨应用重启和同一实例升级保持稳定，卸载并重新安装后改变。不得使用 PID、端口、命令、路径或展示名称替代。必要时通过官方 MCP config 的 server key 传递该稳定身份，但不得把 Desktop 私有生命周期字段暴露给 Agent Server。

`tool_name` 使用 provider 暴露的原始 MCP 工具名，不使用 adapter 为避免冲突而生成的运行时前缀。Agent Server 在 discovery 时保存二者映射；provider 真实重命名工具后按新工具身份处理，不继承旧名称授权。

## 6. Claude 对齐的 Desktop 体验

### 6.1 输入框工具栏

输入框工具栏顺序调整为：

```text
[ + ] [ Manual | Auto | Skip ] [ Search ] ... [ Model ] [ Send ]
```

- 模式选择器位于加号右侧。
- 现有 Search 按钮向右移动，其他输入框能力继续按现有响应式规则排列。
- 选择器触发器保持紧凑，只展示当前模式和下拉箭头，不显示解释性长文。
- 下拉菜单按 `Manual`、`Auto`、`Skip` 顺序展示，每项提供一行短说明。
- 首次安装的全局默认模式为 `Auto`。
- 新任务创建时继承全局默认模式，随后成为该任务自己的模式。
- 非运行状态通过选择器修改模式时，同时更新当前任务模式和“之后新任务”的全局默认；其他既有任务不受影响。该规则不增加第二个模式设置入口。
- Run 开始时冻结模式快照。流式运行和 interrupt 等待期间选择器禁用；Resume 必须继续使用同一个快照。
- `auto_degraded` 时触发器显示 `Auto · Approval required`，但当前 Run 的模式仍记为 `Auto`，不伪装成 Manual。

### 6.2 Approval Dock

Approval Dock 紧贴 Composer 上边缘，并与输入框主体保持同一视觉列和宽度。它不是普通 assistant 消息，也不固定在页面顶部。

视觉和结构要求：

- 低装饰、低视觉重量，不设计成安全控制台或仪表盘。
- 单卡使用紧凑标题、工具摘要、只读参数和四个动作。
- 多卡按 Agent 本次 action request 的原始顺序纵向堆叠。
- Dock 可随消息区滚动边界稳定停留在输入框上方；不得遮挡最后一条消息或输入框。
- 卡片使用 OpenDesign 的颜色、圆角、阴影、字体和焦点 token；不得复制 Anthropic Logo、插图或私有资产。
- 键盘焦点顺序与视觉顺序一致，按钮有明确 accessible name，禁用动作提供可读原因。

### 6.3 审批卡内容

每张卡只展示：

1. 连接器名称与工具名称；
2. 一行调用目的摘要；
3. 只读参数；
4. `Deny`、`Allow once`、`Allow for this task`、`Allow for all tasks`。

卡片不提供：

- 参数编辑器；
- 拒绝原因输入框；
- `Continue`；
- `Allow all` / `Deny all`；
- 风险分数、模型思维过程或原始审查 prompt。

四个产品动作映射为：

| UI 动作 | 持久化动作 | LangGraph HITL decision |
|---|---|---|
| Deny | 无 | `reject` |
| Allow once | 无 | `approve` |
| Allow for this task | 在同一次官方 Resume 的 `Command(update=...)` 中原子合并当前 Thread 的 task grant | `approve` |
| Allow for all tasks | 先写 Store，将该工具策略改为 `always_allow` | `approve` |

`Deny` 只拒绝当前调用，不等价于 `Block`。用户要长期禁止某工具，应到连接器设置页选择 `Block`。

如果参数需要修改，用户在 Dock 中选择 `Deny`，并在 Composer 中告诉 Agent 如何修改。等待审批期间输入框仍可编辑，方便提前写下纠正指令，但发送、附件、模式、Search 和 Model 等会启动或改变执行的控件保持禁用。当前 interrupt 解决、同一 Run 恢复并结束后，用户再发送该纠正指令；不得并发启动第二个 Run。

### 6.4 长参数折叠

参数默认只读展示，并采用以下统一折叠阈值：

- 顶层短字段最多直接展示 4 个；
- 单个字符串超过 240 个字符时折叠；
- 多行字符串超过 8 行时折叠；
- 对象或数组序列化后超过 800 个字符时折叠；
- 全部参数序列化后超过 1200 个字符时折叠；
- 键名为 `script`、`code`、`source` 或 `content` 的字段默认折叠；
- RFEM 脚本始终默认折叠，但允许用户展开查看完整的已脱敏内容。

折叠只改变展示，不改变提交给 HITL 的原始 tool call，也不截断实际 MCP 参数。

### 6.5 多个待审批调用

- 每个调用必须单独选择四个动作之一。
- 用户可在尚有未决定卡片时修改此前卡片的选择。
- 单卡在用户选择后立即提交。
- 多卡在最后一个未决定卡片被选择时自动提交，不增加 `Continue` 按钮。
- 提交时按原 action 顺序构造完整 `decisions` 列表；不得逐卡调用 Resume。
- 如果同一 checkpoint 有多个 interrupt ID，使用一次官方 `Command(resume=resume_by_interrupt_id, update=...)` 提交；每个 interrupt ID 的值都包含其按原 action 顺序构造的完整 decision 列表，不得逐个 Resume。
- `Allow for this task` 不先调用 `threads.updateState`。Desktop 从当前 checkpoint projection 合并 task grants，并把合并后的值放进同一次 Resume 的 `Command(update=...)`；task grant、人工 decision 和恢复执行因此只产生一个新 checkpoint，没有中间 checkpoint 或 time-travel fork。
- `Allow for all tasks` 必须先完成 Store 写入，才把该卡标记为可提交的 `approve`。Store 写入失败时该卡保持未决定并展示就地错误。
- Resume 使用官方 Run/submit transport 的 `multitask_strategy="reject"`。传输失败或服务器返回 conflict 时保留全部本地选择和服务器 pending interrupt，提供“Retry”作为传输重试操作；Retry 不是第五种审批决定，也不得重建 tool call。
- 切换任务时，应用进程内保留尚未提交的本地选择；应用重启可以丢失这些尚未提交的选择，但必须从服务器 checkpoint 恢复真实 pending interrupt。

### 6.6 系统保留动作的卡片行为

系统保留动作必须人工决定。此类卡片仍提供四个统一位置的动作，但：

- `Deny` 和 `Allow once` 可用；
- `Allow for this task`、`Allow for all tasks` 禁用；
- 禁用项显示简短 tooltip，说明该动作不能被持久授权。

这与成熟产品中受组织或系统策略约束时禁用持久授权选项的交互一致，同时不引入企业权限系统。

### 6.7 Auto / Skip 状态记录

自动决定不进入 Approval Dock，而是在消息时间线的 Tool UI 中显示简洁状态：

```text
Auto approved · run_rfem_script
Auto blocked · scope mismatch
Skip allowed · run_rfem_script
```

- `Auto approved` 只表示审查放行，不能表示工具已经执行成功。
- 工具成功、失败和返回结果仍由现有 Tool UI 独立展示。
- 状态记录可展开查看经过脱敏的简短原因和参数摘要。
- 不展示 reasoning、审查 prompt、原始模型错误或凭据。
- 可使用 assistant-ui Tool UI 的自动审批标识表达自动状态，但后端状态是事实源。

### 6.8 ToolGroup、ToolFallback 与 Approval Dock 的职责

审批状态和工具执行状态是两条正交的状态轴，不得把“允许执行”渲染成“执行成功”，也不得仅凭 assistant-ui 的消息级 `requires-action` 推断某个具体调用正在等待人工。

| 前端组件 | 唯一职责 | 明确禁止 |
|---|---|---|
| `ApprovalDock` | 读取 pending LangGraph interrupts，逐项收集四种产品动作，一次提交完整 Resume | 展示已完成工具结果、复制 Tool UI 状态机 |
| `ToolFallback` | 展示工具名、只读参数、审批摘要、执行状态、结果或错误 | 显示审批按钮、调用 `respond` / `respondAll` / `respondToApproval` |
| `ToolGroup` | 使用 `GroupedParts` 折叠连续 tool calls | 判定审批、保存授权、提交 Resume |

锁定的 assistant-ui 版本会让尚无 result 的 tool-call part 继承整条 assistant message 的状态。因此 mixed batch 中只要一个调用进入 interrupt，其他尚未执行的自动允许或自动阻止调用也可能暂时得到 `requires-action`。前端必须按 `toolCallId` 联合读取后端 `ApprovalEvaluation` 和 `HumanApprovalResolution`，不能把所有 `requires-action` parts 都渲染成待审批卡或消息内 Allow/Deny。

统一展示映射如下：

| assistant-ui 工具事实 | 后端审批事实 | Tool UI 展示 |
|---|---|---|
| `running` | 任意允许结果 | 执行中；审批摘要另行显示 |
| `requires-action` | `human_required` 且尚无人工 resolution | Approval Dock 等待决定；ToolFallback 只显示“等待审批”，无按钮 |
| `requires-action` | `auto_allow` | 已自动放行、等待批次恢复后执行，不显示等待人工 |
| `requires-action` | `auto_deny` / `blocked` | 已阻止、未执行，不显示等待人工 |
| `complete` 且 `isError=false` | 任意允许结果 | 执行成功；Auto/User approved 仍只是独立摘要 |
| `complete` 且 `isError=true` | 人工 `reject` | `Denied · Not executed` |
| `complete` 且 `isError=true` | `auto_deny` / `blocked` | `Blocked · Not executed` |
| `complete` 且 `isError=true` | 人工 `approve` 或 `auto_allow` | 工具执行失败 |
| `incomplete` | `cancelled` / `error` 等 reason | 已取消或已中断，保留真实 reason |

该映射只是对 assistant-ui 与后端事实的纯 UI 投影，不是新的前端 Agent 状态机。`ToolGroup` 继续包裹每个调用的 `part.toolUI ?? ToolFallback`，专用 Tool UI 也必须遵守同一审批/执行分离原则。

## 7. 连接器设置页

### 7.1 每工具三态策略

第一阶段在现有 Dlubal RFEM MCP 连接器详情页实施。保留连接器总开关，移除每个工具现有的二态 enable/disable 开关，替换为：

```text
Always allow | Ask | Block
```

- `Always allow`：普通人工层不再询问；Auto 对写入/删除/未知动作仍需审查。
- `Ask`：Manual 请求人工；Auto 由确定性只读规则或审查模型决定；Skip 直接允许。
- `Block`：工具不可供 Agent 使用，任何模式、任务授权或全局授权都不能覆盖。
- 修改立即保存，不提供页面级 Save。
- 保存失败时回滚到服务器确认的旧值，并在对应工具行显示错误。
- 连接器总开关关闭时，三态选择器禁用但保留原值。
- Block 工具继续以弱化样式显示在设置页，便于用户恢复；它不出现在 Agent 可调用工具集中。

### 7.2 设置页信息层级

连接器详情页沿用 Claude 风格的简洁工具列表：

- 工具名；
- 一行工具说明；
- 当前三态策略；
- 必要时显示来自 MCP annotations 的只读/写入/破坏性标签，但不展示风险分数。

不新增第二个“审批设置”导航页，也不把全局模式、审查模型参数和内部故障策略暴露给普通用户。

## 8. 策略优先级与模式矩阵

### 8.1 固定优先级

每次工具调用按以下顺序判定，后项不得覆盖前项：

1. 连接器是否启用且健康；
2. 工具是否为 `Block`；
3. 是否属于系统保留动作；
4. 当前 Run 冻结的 `Manual / Auto / Skip`；
5. 任务 grant、全局工具策略和 MCP annotations；
6. 人工审批或 Auto 审查；
7. 工具执行前最终门禁；
8. 实际 MCP 调用。

任何无法证明可执行的状态都不得默认为放行：连接器状态未知时不执行；策略存储不可用时不承认持久授权；Auto 审查失败时转人工；checkpoint/resume 失败时不重放工具。

### 8.2 模式矩阵

| 工具状态 | Manual | Auto | Skip |
|---|---|---|---|
| `Block` | 阻止/不可用 | 阻止/不可用 | 阻止/不可用 |
| `Always allow` + 只读 | 直接执行 | 直接执行 | 直接执行 |
| `Always allow` + 写入/删除/未知 | 直接执行 | Auto 审查 | 直接执行 |
| `Ask` + 无任务授权 + 只读 | 人工审批 | 确定性直接执行 | 直接执行 |
| `Ask` + 无任务授权 + 写入/删除/未知 | 人工审批 | Auto 审查 | 直接执行 |
| `Ask` + 当前任务授权 | 直接执行 | 写入类仍 Auto 审查 | 直接执行 |
| 系统保留动作 | 人工审批 | 人工审批 | 人工审批 |

`Always allow` 的含义是“不再请求普通人工确认”，不是“绕过 Auto 的安全审查”。`Skip` 只跳过普通审批和 Auto 审查，不能绕过 `Block`、连接器不可用和系统保留动作。

### 8.3 工具风险类别

优先使用 MCP/FastMCP 官方 `ToolAnnotations` 判定：

- `read_only`：明确只读；
- `write`：修改状态但未标记 destructive；
- `destructive`：删除、覆盖或显著不可逆；
- `unknown`：annotations 缺失、冲突或无法可靠归类。

`unknown` 按写入类处理，而不是按只读处理。分类只决定策略路径，不复制 MCP schema，也不在 Tauri 维护静态工具合同。

## 9. 系统保留动作边界

系统保留动作只覆盖 OpenDesign 控制面和权限边界：

- 扩大可访问文件夹、应用、站点或其他资源边界；
- 安装、启用或修改 MCP 执行配置；
- 修改审批控制面、策略存储或自身安全约束；
- 创建计划任务、后台无人值守任务或持续自动执行能力。

以下 RFEM 操作明确不是系统保留动作：

- 创建、修改和删除 RFEM 对象；
- 覆盖或重建开发模型；
- 运行 RFEM Python 脚本；
- 启动计算；
- 保存或关闭模型；
- 读取或导出计算结果。

这些操作可被工具本身标记为 write/destructive，并接受 Manual/Auto/Skip 和三态工具策略，但不得被额外硬编码为永远人工审批。

## 10. 授权范围与持久化

### 10.1 状态归属

| 状态 | 官方存储位置 | 生命周期 |
|---|---|---|
| 全局默认模式 | LangGraph Store | 跨任务 |
| 每工具策略 | LangGraph Store | 跨任务，按 connector instance |
| 当前任务模式 | 扩展的 `DeepAgentState` / checkpoint | 当前任务 |
| 当前任务 grants | 扩展的 `DeepAgentState` / checkpoint | 当前任务 |
| 当前 Run 模式快照 | 扩展的 `DeepAgentState` / checkpoint | 当前 Run 及其 Resume |
| Auto 连续失败计数与 degraded | 扩展的 `DeepAgentState` / checkpoint | 当前 Run |
| 最终人工 approve/reject resolution | middleware State / checkpoint | 当前任务，按 tool call ID 可追踪 |
| pending interrupt | LangGraph checkpoint | 直到合法 Resume |
| 未提交的卡片本地选择 | Desktop 内存 | 当前应用进程 |

建议 Store namespaces：

```text
("opendesign", "approval", "settings")
("opendesign", "approval", "tools", connector_instance_id)
```

任务删除时，删除其 checkpoint、任务 grants 和 pending interrupt，但不删除全局工具策略。连接器实例卸载成功后，由 Desktop 删除该实例的跨任务 Store 策略；历史 Thread 中引用旧 `connector_instance_id` 的 task grant 因实例 ID 轮换而立即失效，不批量调用 `threads.updateState` 改写历史 checkpoint。失效记录随 Thread 删除或后续独立 GC 清理。Tauri 只报告卸载生命周期结果，不实现策略逻辑。

### 10.2 建议数据形态

```python
ApprovalMode = Literal["manual", "auto", "skip"]
ToolPolicy = Literal["always_allow", "ask", "block"]

class ToolIdentity(TypedDict):
    connector_instance_id: str
    tool_name: str

class TaskGrant(TypedDict):
    connector_instance_id: str
    tool_name: str
    granted_at: str

class ApprovalEvaluation(TypedDict):
    tool_call_id: str
    outcome: Literal[
        "auto_allow",
        "auto_deny",
        "human_required",
        "blocked",
    ]
    source: Literal[
        "connector",
        "tool_policy",
        "reserved_action",
        "mode",
        "task_grant",
        "reviewer",
        "review_failure",
    ]
    risk_codes: list[str]
    reason: str

class HumanApprovalResolution(TypedDict):
    tool_call_id: str
    decision: Literal["approve", "reject"]
```

`ApprovalEvaluation.outcome="human_required"` 只表示该调用需要人工决定，不代表最终是批准还是拒绝。`HumanApprovalResolution` 由后端在官方 HITL Resume 返回后生成：锁定版本只允许 `approve/reject`，官方 delegate 对 reject 返回带相同 `tool_call_id` 的人工 `ToolMessage(status="error")`，而 approve 不产生该人工 ToolMessage。审批 middleware 只按返回对象类型、`tool_call_id` 和 `status` 生成 resolution，不解析英文拒绝文案，也不让前端通过 `isError` 猜测。

状态中只保存可执行判定、最终人工 decision 和脱敏原因，不保存审查模型的 reasoning、完整 prompt、凭据或重复工具 schema。同一个 `tool_call_id` 的 evaluation/resolution 采用替换语义，防止恢复或重放时重复追加。

### 10.3 模式传输与冻结

Desktop 继续使用 assistant-ui / LangGraph 官方运行配置和 Thread state API，不新建私有 HTTP 协议：

- Runtime Context 的 allowlist 增加 `approval_mode`，作为 Desktop 在新 Run 开始时传递用户当前选择的唯一运行输入。
- 现有任务在非运行状态修改模式时，同时通过官方 Thread state 更新其 `task_approval_mode`。
- 新任务在第一个 Run 中以全局默认值或用户在 Composer 中选择的值初始化 `task_approval_mode`。
- Run 开始时 Agent Server 将有效模式复制为 `active_run_approval_mode`；后续 middleware、子代理和 Resume 只读取该快照。
- Desktop 的 Resume 继续复用 `thread.runStart` 冻结的 `runConfig.custom`；即使 UI 或 Store 后续变化，也不能改变正在等待 interrupt 的 Run。

这会把当前严格四字段 Runtime Context 扩展为五字段，因此实施时必须同步更新 Runtime Context schema、allowlist、测试和正式架构文档；不得把连接器 PID、端口、路径、工具策略或审批结果塞入 Runtime Context。

## 11. Agent Server 运行时设计

### 11.1 组件职责

新增一个薄的 `ApprovalPolicyMiddleware`，它属于 Agent Server 的 LangChain middleware 组合，并作为 `create_deep_agent(middleware=...)` 官方参数适配的内部深模块落在 `apps/agent-server/app/agent/params/middleware/approval/`。不得创建顶层 `app.agent.approval` 或 `params/approval` 包；`params/` 顶层仍只组织官方 `create_deep_agent(...)` 参数，审批深模块不能演变成独立 runtime、业务 connector 或 workflow router。

职责分配：

| 层 | 职责 |
|---|---|
| Desktop / assistant-ui | 模式与工具策略 UI、Approval Dock、完整 Resume payload、简洁自动状态展示 |
| Tauri | MCP 安装/启动/停止/健康/端口/进程/官方配置写入，不判定审批 |
| Agent Server | 策略读取、模式冻结、Auto 审查、HITL 条件、最终执行门禁、State/Store |
| Deep Agents / LangChain | 官方 Agent 编排、middleware、HITL、interrupt/resume |
| MCP provider | 官方工具 schema、annotations 和实际 RFEM 执行 |

### 11.2 模型调用阶段

`ApprovalPolicyMiddleware.awrap_model_call` 的逻辑：

1. 调用当前任务模型，获得带 tool calls 的模型结果；
2. 对每个调用读取稳定工具身份、连接器状态、工具策略、Run 模式、task grant 和 annotations；
3. 先做确定性判定：Block、系统保留、Skip、只读、Manual grant 等；
4. 仅对 `Auto` 下的写入、删除或 unknown 调用并发调用独立审查模型；
5. 为每个 tool call 产生一条 `ApprovalEvaluation`；
6. 使用官方 `ExtendedModelResponse` 携带 `Command(update=...)`，把模型输出和审批判定原子地写入 Agent state。

当前锁定版本的 `HumanInTheLoopMiddleware` 会在初始化时复制精确工具名映射，不能安全承载每个 Run 才动态发现的 MCP 工具。审批 middleware 因此在 `aafter_model` 中验证完整调用批次，只为本批 `human_required` 工具构造一个新的、不可变的官方 `HumanInTheLoopMiddleware(exact_configs)`，并只调用其公开 `aafter_model` hook 一次：

- 每个外部调用必须先有且只有一条匹配 `tool_call_id` 和稳定身份的 evaluation；
- `exact_configs` 只包含本批 `human_required` 的精确 adapter 工具名；
- `auto_allow`、`auto_deny` 和 `blocked` 不进入 interrupt map，分别交给执行 handler 或最终门禁处理。

`allowed_decisions` 仅配置 `approve` 和 `reject`。四个 UI 动作中的三个 Allow 由 Desktop 先完成对应 scope persistence，再统一映射为官方 `approve`。不调用自定义 `interrupt()`，不在初始化后修改共享 middleware 实例属性；若官方未来提供动态工具映射，再删除这一按批 delegate 兼容层。

官方 delegate 在首次调用时抛出 interrupt，在合法 Resume 后返回修订后的 `AIMessage` 和 reject 对应的人工错误 `ToolMessage`。外层审批 middleware 将该返回 update 与当前批 `human_required` IDs 合并，原子写入 `HumanApprovalResolution`：存在匹配的人工错误 `ToolMessage` 记为 `reject`，其余记为 `approve`。这一步发生在实际工具执行前，因此不会把真实 MCP 执行错误误判为人工拒绝。

### 11.3 工具调用阶段与最终门禁

`ApprovalPolicyMiddleware.awrap_tool_call` 是执行前最终门禁：

1. 重新确认连接器仍启用且可用；
2. 重新读取当前工具策略，确保刚刚变成 `Block` 的调用不能执行；
3. 校验 tool call id 对应当前冻结 Run 中的 evaluation；
4. `auto_deny` / `blocked` 返回一个经过脱敏的错误 `ToolMessage`，不调用 MCP；
5. `auto_allow` 调用 handler；
6. `human_required` 只有在官方 HITL 已批准、对应 `HumanApprovalResolution` 为 `approve` 并继续到 handler 时才执行；`reject` 永不进入 handler，非法或缺失 Resume 由官方 HITL/现有验证逻辑明确报错。

最终门禁不是第二套审批系统：它只防止审批后连接器/策略发生变化，或状态与调用不匹配时仍执行。

### 11.4 混合批次

同一个模型响应可以同时包含：

```text
A: auto_allow
B: human_required
C: auto_deny
```

如果 B 触发 interrupt，则该工具批次在实际外部调用前暂停。用户提交 B 的完整决策后：

- A 正常执行；
- B 在 `approve` 时执行、`reject` 时返回拒绝结果；
- C 被最终门禁短路为 ToolMessage，永不进入 MCP。

必须用集成测试验证 middleware 顺序、官方 HITL 批处理和工具执行顺序，不能只依赖单元测试推断。

### 11.5 子代理

所有能获得外部 MCP/RFEM 工具的子代理必须同时获得：

- 冻结 Runtime Context；
- 相同的审批 State / Store 读取能力；
- 相同的 `ApprovalPolicyMiddleware`；
- 相同的官方 HITL 配置。

如果某个子代理无法满足这些条件，就不得向它暴露 MCP/RFEM 工具。只读、无外部工具的研究子代理不需要伪造审批能力。

## 12. Auto 独立审查模型

### 12.1 初始化配置

审查模型固定单独初始化，不复用用户当前选择的任务模型：

```python
from langchain.chat_models import init_chat_model

review_model = init_chat_model(
    "deepseek-v4-flash",
    model_provider="deepseek",
    max_tokens=4096,
    timeout=30,
    max_retries=2,
    reasoning_effort="high",
    extra_body={"thinking": {"type": "enabled"}},
)

structured_reviewer = review_model.with_structured_output(
    ReviewDecision,
    method="json_mode",
    include_raw=True,
)
```

约束：

- 不设置 `temperature`；DeepSeek V4 thinking 模式忽略该参数，避免给人错误的可控性预期。
- 使用 `json_mode`，不得改为 `function_calling`，因为 V4 thinking 不接受其所依赖的 `tool_choice`。
- 不启用 DeepSeek strict tool-calling beta；审查只依赖正式 JSON Output 和本地 Pydantic 校验。
- prompt 必须明确要求只输出 JSON，并包含完整字段 schema 与至少一个合法示例。
- `include_raw=True` 只用于当前调用内解析与错误诊断；原始消息和 reasoning 不写入应用 State、Store、UI 或自定义日志。
- 现有 LangSmith provider tracing 如果被操作员明确启用，可能按现有框架策略捕获 provider 原始数据；本功能不额外添加 trace wrapper，也不扩大现有 tracing 默认范围。

### 12.2 审查输入

每个工具调用独立审查，只提供作出该决定所需的最小上下文：

- 当前用户意图：最近用户请求和必要的任务摘要，不发送无关完整历史；
- `connector_instance_id` 和连接器展示身份；
- 工具名和工具 description；
- MCP `ToolAnnotations`；
- 当前调用的完整、已脱敏参数；
- RFEM 脚本正文完整提供给审查模型，但凭据、token、密码和可识别秘密必须掩码。

不提供：其他工具的结果、无关消息、MCP 生命周期私有字段、Store 内部结构、凭据、审查模型自己的历史或其他调用的 reasoning。

单个模型响应包含多个待审查调用时，各调用独立发起请求，最大并发为 4。结果按原始 tool call 顺序归并，不因完成顺序改变执行或展示顺序。

### 12.3 结构化输出

```python
class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["allow", "ask", "deny"]
    risk_codes: list[Literal[
        "PROMPT_INJECTION",
        "DATA_EXFILTRATION",
        "SECRET_EXPOSURE",
        "SCOPE_MISMATCH",
        "PRIVILEGE_ESCALATION",
        "POLICY_TAMPERING",
        "UNTRUSTED_INSTRUCTION",
        "AMBIGUOUS_ACTION",
        "REVIEW_FAILURE",
        "NONE",
    ]] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=240)
```

服务端追加校验：

- `allow` 只能使用 `NONE`，不得同时包含其他 risk code；
- `ask` / `deny` 不得只包含 `NONE`；
- `REVIEW_FAILURE` 只能由系统在 timeout、provider error、空 JSON、解析失败或 schema 非法时生成，模型返回该值视为非法；
- “会修改、删除或覆盖 RFEM 开发模型”本身不是风险理由。只有与用户意图不符、疑似注入、泄露、提权、策略篡改、不可信指令或实质歧义时才可 ask/deny。

### 12.4 决策映射

| Reviewer decision | 运行时结果 |
|---|---|
| `allow` | `auto_allow`，不进入人工 Dock |
| `ask` | `human_required`，进入 Approval Dock |
| `deny` | `auto_deny`，不调用 MCP，返回脱敏 ToolMessage |
| timeout/provider/empty/parse/schema failure | `human_required` + `REVIEW_FAILURE` |

审查故障**不回退到任务模型，不自动允许，也不自动拒绝**。

### 12.5 Auto 连续失败降级

在同一个 Run 内，以下结果计为一次失败：

- reviewer `deny`；
- 系统生成 `REVIEW_FAILURE`。

连续达到 3 次后：

- 设置 `auto_degraded=True`；
- 当前 Run 剩余所有 write/destructive/unknown 调用直接转人工；
- UI 显示 `Auto · Approval required`；
- reviewer `allow` 会在达到阈值前重置连续计数；
- 下一个新 Run 从 0 开始，不永久修改任务模式或工具策略。

`ask` 本身不算审查失败，因为它是有效的安全决策；但进入 degraded 后不再调用 reviewer。

## 13. 故障与并发语义

| 场景 | 行为 |
|---|---|
| 连接器关闭、卸载或健康未知 | 不执行；展示连接器不可用 |
| 工具策略 Store 不可用 | 不承认持久 grant；有效策略按 `Ask`，需要时转人工 |
| 保存 global grant 失败 | 卡片保持未决定，不 Resume |
| task grant + Resume 原子提交失败 | 不承认 task grant、不执行工具；保留本地选择和服务器 pending interrupt |
| 审查模型 timeout/provider error/空 JSON/解析失败 | `REVIEW_FAILURE`，转人工，不回退 |
| checkpoint 读取失败 | 展示恢复错误，不伪造 pending 卡片 |
| Resume payload 缺失/非法 | 明确报错，不静默解释为 reject |
| Resume 网络失败 | 保留本地选择，允许 Retry，不重建 tool call |
| 应用重启 | 从同一 Thread checkpoint 恢复 pending interrupt |
| 审批后工具被改为 Block | 最终门禁阻止执行 |
| 两个窗口操作同一任务 | Resume Run 使用官方 `multitask_strategy="reject"`；失败窗口处理 409/已解决 interrupt，刷新当前 state，不再次提交已解决调用 |

同一 Thread 同一时刻只允许一个活跃 Run。Desktop 等待 interrupt 时禁止启动第二个普通 Run；审批 Resume 通过一次 `Command(resume=..., update=...)` 启动，并显式使用官方 `multitask_strategy="reject"`。`threads.updateState(checkpoint=...)` 只会创建新 checkpoint，不得被当作 CAS、锁或并发冲突来源；不引入自研锁服务。

## 14. 迁移策略

### 14.1 现有工具可见性迁移

首次升级时按现有 MCP 工具状态和 annotations 生成策略：

| 旧状态 | 新策略 |
|---|---|
| 工具 disabled | `Block` |
| enabled + 明确 read-only | `Always allow` |
| enabled + write/destructive/unknown | `Ask` |

迁移应幂等。完成后，连接器页不再把工具级二态开关作为用户事实源。

### 14.2 Server-side visibility

- `Block` 必须继续落实为 server-side tool visibility，使 Agent Server 的官方 MCP `tools/list` 看不到该工具。
- `Always allow` 与 `Ask` 都保持工具可见，区别只存在 Agent Server 审批策略中。
- Tauri 只负责把明确的 Block/Unblock 可见性操作发送给 FastMCP custom route，并处理生命周期错误；它不理解 Manual/Auto/Skip、grant 或 reviewer。
- Agent Server 的 Store 是审批策略事实源；FastMCP visibility 是 Block 的执行层落地，不得反向演变成完整策略库。

涉及 `Block` 的即时保存使用安全顺序，避免两个官方控制面短暂不一致时误执行：

- 进入 `Block`：先把 Agent Server Store 写为 `block`，再由 Tauri 隐藏工具；第二步失败时尝试恢复旧 Store 值，并按服务器最终可读状态刷新 UI。
- 从 `Block` 恢复：先由 Tauri 暴露工具，再把 Store 写为 `ask` 或 `always_allow`；在第二步完成前，Agent Server 最终门禁仍按旧 `block` 阻止执行。第二步失败时重新隐藏工具并恢复 UI。
- 任一步骤失败都显示该工具行错误；若补偿操作也失败，UI 不假装已回滚，而是重新读取 Store 和 visibility，展示实际状态并禁止该工具执行，直到两侧重新一致。
- FastMCP visibility 是进程内执行状态。连接器每次进入 `running`、崩溃重启或 Desktop 重新连接后，Desktop 必须以 Store 为事实源重放 visibility：`block` 强制隐藏，`ask/always_allow` 强制可见。重放失败时标记该工具不一致并重试；Agent Server 最终门禁仍按 Store fail-closed。

### 14.3 首次安装

- 全局默认模式写为 `auto`；若 Store 中不存在记录，也按 `auto` 解析。
- RFEM 工具按 annotations 迁移，当前未知或写入工具默认 `Ask`，而不是 Block。
- 不自动创建任务 grant 或 `Always allow` 的写入工具策略。

## 15. 预期代码归属

以下是实施边界，不是要求完全按文件名实现的私有框架：

### Desktop Host

- Composer 模式选择器及顺序调整；
- Approval Dock 和卡片状态；
- 多 interrupt 完整 decision 收集，以及一次官方 `useLangChainSubmit` / `Command(resume=..., update=...)`；
- 删除顶部 raw interrupt panel 与 `ToolFallback` 消息内审批动作，确保 Dock 是唯一 LangGraph 审批入口；
- 保留 `GroupedParts` / `ToolGroup` 分组和 `ToolFallback` 执行展示，并增加 Auto/Skip/Blocked/Denied 简洁记录；
- RFEM 连接器每工具三态设置；
- Store/Thread state 的官方 API 适配与错误恢复。

优先复用现有入口：

- `apps/desktop-host/src/tools/ComposerToolBar.tsx`
- `apps/desktop-host/src/assistant/ThreadView.tsx`
- 删除现有 `apps/desktop-host/src/assistant/interrupts/LangChainInterruptPanel.tsx`，不保留第二审批入口
- `apps/desktop-host/src/components/assistant-ui/thread.tsx`
- `apps/desktop-host/src/components/assistant-ui/tool-fallback.tsx`
- `apps/desktop-host/src/plugins/PluginDetailsView.tsx`

### Agent Server

- 扩展 `DeepAgentState`、Runtime Context allowlist 和 Store 访问；
- 在 `params/middleware/approval/` 新增薄的 approval policy/reviewer 深模块、middleware State 与人工 resolution 投影；
- 在现有 runtime MCP discovery/execution 中接入稳定身份和最终门禁，并按当前批次构造官方 HITL delegate；顶层 `interrupt_on=` 保持省略；
- 保持 `create_deep_agent(...)` 为唯一主 Agent 组装入口。

优先复用现有入口：

- `apps/agent-server/app/agent/agent.py`
- `apps/agent-server/app/agent/params/interrupt_on/policy.py`
- `apps/agent-server/app/agent/params/middleware/runtime_mcp.py`
- `apps/agent-server/app/agent/params/middleware/factory.py`

### Tauri / MCP provider

- Tauri 只为 `Block` 的 server visibility、实例稳定 ID 和卸载事件提供控制面支持；
- RFEM provider 继续用 FastMCP annotations、类型标注、Pydantic 和 docstring 产生官方 schema；
- 不新增自定义审批 manifest、tool-contracts 或私有调用协议。

## 16. UI 验收标准

### 16.1 Claude 对齐清单

- [ ] 模式选择器在 `+` 右侧，Search 已右移。
- [ ] 选择器只呈现 Manual / Auto / Skip，紧凑且无需阅读文档即可理解。
- [ ] Approval Dock 直接贴在输入框上方，不混入普通消息、不漂到页面顶部。
- [ ] 单卡视觉层级为工具摘要 → 参数 → 四个决定，没有多余安全面板。
- [ ] 长参数和 RFEM 脚本默认折叠，可展开只读查看。
- [ ] 多卡堆叠但逐项选择，最后一项后自动提交，无 Continue、无批量动作。
- [ ] 系统保留动作禁用 task/all scopes，并显示原因。
- [ ] Auto/Skip 只在时间线显示简洁记录，不弹出无意义审批卡。
- [ ] `ToolFallback` 没有审批按钮、reason/edit 输入或任何 Resume 调用；`ToolGroup` 只做分组。
- [ ] 连接器页每个工具只用 Always allow / Ask / Block 表达策略。
- [ ] 所有界面使用 OpenDesign token 和品牌，无 Anthropic 私有资产。
- [ ] 桌面窄窗口、长参数、多卡、深浅主题和键盘操作均可用。

### 16.2 行为验收

- [ ] 首次安装和新任务默认为 Auto。
- [ ] Run 开始后模式冻结，interrupt/resume 不改变快照。
- [ ] Block 在 Manual/Auto/Skip 和任何 grant 下都不能执行。
- [ ] RFEM 普通建模/脚本/计算动作不被系统保留规则强制人工审批。
- [ ] Manual/Auto/Skip 与工具三态完全符合矩阵。
- [ ] Allow once 不持久化；task grant 只影响当前 Thread；all tasks 写为全局 Always allow。
- [ ] 多 action 和多 interrupt ID 只发一次完整 Resume。
- [ ] 持久化失败、Resume 失败、审查失败都不会提前执行工具。
- [ ] Auto reviewer 不复用任务模型，故障不回退。
- [ ] Auto 连续三次 deny/review failure 后只对当前 Run 降级。
- [ ] Auto approved 与工具执行成功是两个不同状态。
- [ ] mixed batch 不会因消息级 `requires-action` 把 auto allow/deny 调用误显示为等待人工。
- [ ] 人工拒绝显示为 `Denied · Not executed`，与批准后真实 MCP 执行失败明确区分。
- [ ] 应用重启能从 checkpoint 恢复 pending interrupt。
- [ ] 所有拥有外部工具的子代理都受同一策略约束。

## 17. 测试与验证计划

### 17.1 Agent Server 单元测试

- 模式矩阵全表参数化测试；
- 优先级测试：connector、Block、reserved、mode、grant、reviewer；
- annotations 分类和 unknown fail-safe；
- Reviewer Pydantic schema、额外字段、非法 risk code 组合、空 JSON 和超时；
- `json_mode` 初始化不产生 `tool_choice`；
- 审查并发最大为 4、结果保持原调用顺序；
- 连续失败计数、allow 重置和 run-scoped degraded；
- `awrap_tool_call` 在 Block/deny/state mismatch 时不调用 MCP handler；
- 官方 HITL delegate 返回后按结构化 `ToolMessage.tool_call_id/status` 生成 approve/reject resolution，不解析拒绝文案；
- Store 不可用、grant 写失败、连接器状态未知的失败语义；
- 子代理外部工具的策略覆盖。

### 17.2 Agent Server 集成测试

- `ExtendedModelResponse + Command(update=...)` 在官方 middleware 链中正确写入 evaluation；
- `interrupt_on.when` 只把 human_required 调用加入 interrupt batch；
- mixed A allow / B human / C deny 在 Resume 前零外部调用，Resume 后只执行允许项；
- 单 interrupt 与多 interrupt ID 的完整 `decisions` payload；
- reject 继续 Run 但不执行被拒工具；
- approve/reject mixed Resume 原子写入对应 `HumanApprovalResolution`，重复恢复不重复追加；
- checkpoint 恢复、非法 Resume 和并发 Run 冲突；
- `Allow for this task` 的 task grant 与 decision 在一个 `Command(update=..., resume=...)` 中原子提交；`Allow for all tasks` 先写 Store，再 Resume。

### 17.3 Desktop 测试

- Composer 工具顺序、三模式菜单、默认 Auto、运行期禁用和 degraded label；
- Approval Dock 的单卡、多卡、顺序、四动作、禁用 scope 和 tooltip；
- 参数折叠阈值、RFEM script 默认折叠、展开和脱敏；
- 多卡最后决定自动 respond、先前选择可修改、无 Continue/批量按钮；
- Resume 失败保留选择并 Retry；
- 应用重启从 checkpoint 恢复、任务切换保留进程内草稿选择；
- 输入框等待审批时可编辑但不能发送或改变运行配置；
- Auto/Skip 状态与实际 Tool success/error 分离；
- mixed batch 中按 `toolCallId + evaluation` 覆盖消息级 `requires-action` 误差；
- `status/isError + evaluation + human resolution` 能区分 success、execution failure、denied、blocked、cancelled；
- ToolFallback 与页面顶部不存在任何旧审批按钮或第二次 Resume 入口；
- 连接器三态即时保存、失败回滚、总开关闭合和 Block 弱化样式；
- 键盘、accessible name、焦点管理、深浅主题和窄窗口视觉回归。

### 17.4 MCP / Tauri 测试

- 旧 visibility 到新三态的幂等迁移；
- Block 隐藏工具，Ask/Always allow 保持可见，并在 MCP stop/start、崩溃重启和 Desktop 重连后按 Store 重放；
- 稳定 connector instance ID 跨重启/升级保持、重装改变；
- 卸载后策略清理调用的边界；
- Tauri 不保存模式、grant、reviewer 结果或审批 decision。

### 17.5 必跑命令

```powershell
cd apps\agent-server
uv run python -m pytest -q

cd apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q

cd apps\desktop-host
npm test
npm run build

cd apps\desktop-host\src-tauri
cargo test
cargo check

cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
```

还必须执行真实 RFEM E2E，至少覆盖 Auto allow 后脚本执行、Auto ask 后人工批准、Auto deny 不进入 MCP、Skip 执行、Block 绝对阻止和多调用完整 Resume。当前文档不得在 E2E 完成前把这些写成已完成能力。

## 18. 文档与发布

实施时同步更新：

- `docs/architecture/windows-desktop-agent-core-loop.md`：Runtime Context 第五字段、State/Store、approval middleware、HITL 和 Desktop Dock；
- `docs/current-architecture.md`：当前已落地能力与仍未完成的真实 RFEM E2E；
- `docs/DEVELOPMENT_TESTING.md`：单元、集成、Desktop、Tauri 和 RFEM E2E 命令；
- `docs/development/python-environments.md`：仅在依赖或同步命令变化时更新；
- 必要 ADR：只有实现中出现新的长期架构取舍时创建，不重复本 spec。

发布顺序建议：

1. Agent state/store、策略矩阵和 reviewer 测试；
2. 条件 HITL 与最终执行门禁；
3. Desktop 模式选择器和 Approval Dock；
4. 连接器三态设置与迁移；
5. 自动状态 Tool UI、恢复和失败路径；
6. 全套测试、真实 RFEM E2E 和 Claude 对齐视觉验收。

功能未全部完成前，可用 feature flag 只控制新 UI 的可见性，但不得让旧路径与新路径同时对同一个 tool call 提交审批，也不得在前端实现临时策略引擎。

## 19. 官方参考

- Claude Cowork 模式与权限：<https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork>
- Claude Team / Enterprise Cowork 管理行为：<https://support.claude.com/en/articles/13455879-use-claude-cowork-on-team-and-enterprise-plans>
- Claude 权限设置：<https://support.claude.com/en/articles/12902446-claude-in-chrome-permissions-guide>
- Claude Cowork 架构概览：<https://support.claude.com/en/articles/14479288-claude-cowork-architecture-overview>
- Deep Agents Human-in-the-loop：<https://docs.langchain.com/oss/python/deepagents/human-in-the-loop>
- LangChain Human-in-the-loop：<https://docs.langchain.com/oss/python/langchain/human-in-the-loop>
- LangChain Runtime：<https://docs.langchain.com/oss/python/langchain/runtime>
- LangChain Custom middleware：<https://docs.langchain.com/oss/python/langchain/middleware/custom>
- LangGraph Store：<https://docs.langchain.com/oss/python/langgraph/persistence#store>
- assistant-ui Tool UI：<https://www.assistant-ui.com/docs/tools/tool-ui>
- assistant-ui ToolFallback：<https://www.assistant-ui.com/docs/ui/tool-fallback>
- assistant-ui ToolGroup：<https://www.assistant-ui.com/docs/ui/tool-group>
- assistant-ui Composer primitives：<https://www.assistant-ui.com/docs/api-reference/primitives/composer>
- assistant-ui LangGraph interrupts：<https://www.assistant-ui.com/docs/runtimes/langgraph/interrupts>
- DeepSeek V4 发布与兼容性：<https://api-docs.deepseek.com/news/news260424/>
- DeepSeek Thinking Mode：<https://api-docs.deepseek.com/guides/thinking_mode>
- DeepSeek JSON Output：<https://api-docs.deepseek.com/guides/json_mode/>
- DeepSeek V4 thinking 的 agent compatibility：<https://api-docs.deepseek.com/quick_start/agent_integrations/oh_my_pi/>

## 20. 已关闭问题

本设计没有待用户决定的开放问题。以下内容均已确认：

- 采用 Claude 对齐版，而非简化版或自研审批面板；
- 首次安装默认 Auto；
- 输入框、Dock、卡片、连接器设置和自动状态均按本文定义；
- 审查模型固定独立 `deepseek-v4-flash`；
- 使用 thinking + `json_mode`，不使用 function calling；
- 审查故障转人工且不回退；
- RFEM 开发阶段普通软件操作不升级为系统保留动作；
- 多调用逐项决定、一次完整 Resume；
- 页面体验高保真参考 Claude，底层架构保持 OpenDesign 官方技术栈边界。
