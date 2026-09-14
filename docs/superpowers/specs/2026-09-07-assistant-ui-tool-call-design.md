# OpenDesign：assistant-ui turn 用时、当前活动、工具调用、工具时间线与单一审批入口 Spec

日期：2026-09-14
状态：修订草案 v5，已纳入用户确认的 message-local Thinking Indicator 位置；尚未实施。
代码基线：`e85f382d9c33` 加取证时工作区中的现有用户改动。
职责分类：Desktop Frontend presentation、Agent Server turn activity projection 与 documentation/testing；只读核对 Tauri Core、Business API 和 MCP Provider 边界。

## 1. 结论与建议

### 1.1 直接回答

`Tool Call`、`Tool Timeline`、`Thinking Indicator` 与 turn 用时组合后，视觉语言会接近用户截图中的 Codex，但不能称为“和 Codex 一样”。它们覆盖的是不同粒度：

- [Tool Call](https://www.assistant-ui.com/elements/tool-call) 是一次调用的折叠披露，负责一行摘要以及展开后的 Request / Result。
- [Tool Timeline](https://www.assistant-ui.com/elements/tool-timeline) 是一条 assistant message 内整个工作过程的汇总，负责最外层总览行和展开后的步骤列表。
- [Thinking Indicator](https://www.assistant-ui.com/elements/thinking-indicator) 是运行期间位于最后一条 assistant message 内容之后的实时状态行，负责脉冲点、当前动作标签与可选 elapsed；它随消息列表滚动，不固定在 viewport，并且只渲染调用方给出的文案，不会自己知道代理正在做什么。
- [Message Timing](https://www.assistant-ui.com/elements/message-timing) 读取当前 assistant message 的流式遥测；它不是 turn/run 计时器，也不提供折叠容器。
- 截图中的 Codex 还包含 turn 级用时、assistant 过程叙述与工具事件的时序交错、最终回答边界、Shell 原始输出和动作入口。这些不是四个 Element 自动拼接后就会得到的能力。
- 官方 `ToolTimeline` 没有 `toolCallId`、每步状态、错误、审批、点击或子内容插槽；官方 `ToolCall` 只有 `running: boolean`，结束时固定显示成功勾，不能单独正确表达 `requires-action`、取消、失败和结果未知。

因此，本 Spec 推荐把 `ToolTimeline` 提升为每个有工具活动的 assistant turn 的唯一外层 disclosure，并为本地复制的 source 增加一个极窄、向后兼容的 `id/renderStep` 插槽。最终形成五层组合：

1. Agent Server 用官方 LangChain middleware 记录本轮起点，并用官方 LangGraph `push_ui_message` 写入持久化的 `turn_activity_boundary`。
2. 项目级 `AssistantMessage` 通过 boundary 将过程 parts 与最终回答分开；不根据文本位置或工具名称猜测边界。
3. 单个 `ToolTimeline` 作为 turn 的外层活动折叠，完成后显示 `用时 5m 32s`，展开后仍按原始 part 顺序呈现过程叙述、reasoning 和工具步骤。
4. `ToolCall` 作为正常单次调用的内层详情；异常和待审批状态使用无动作的只读状态披露。
5. `ThinkingIndicator` 只在最后一条 assistant message 确实运行时，作为 message content/`ToolTimeline` 之后、message footer 之前的同级状态行，显示由 runtime parts 可证明的“正在思考 / 正在运行工具 / 正在继续处理”；进入审批暂停、开始输出 text/reasoning 或运行结束时立即消失。

主行的 `用时` 取 Agent Server 写入的 turn activity contract。浏览器只在运行中根据 server 起点刷新显示，完成值必须回到 server `elapsedMs`。assistant-ui 自带 `metadata.timing.totalStreamTime` 只可标为“响应流式用时”等辅助遥测，不能作为主行的 turn 用时。

这个组合可实现截图中“turn 用时总览 → 过程叙述/多个工具行 → 当前操作状态 → 折叠区外最终回答”的主要交互，但仍不得宣称复刻 Codex 的私有事件模型、自然语言状态生成或精确计时语义。

### 1.2 `Thinking Indicator` 与截图底部状态行

是，截图最下面的 `Planning agent-server architecture inspection` 与官方 `Thinking Indicator` 的**视觉职责和交互位置相同**：它们都是只在 run 活跃时出现、位于最后一条消息内容之后、用于说明“代理此刻在做什么”的临时状态行。

位置必须明确为 **message-local**：组件挂在最后一条运行中 `MessagePrimitive.Root` 内，位于 message content/`ToolTimeline` 之后、message footer/action bar 之前。它是 `ToolTimeline` 的同级元素，不在可折叠的 `ToolTimeline.Content` 内，因此 Timeline 收起时仍可见；它也不进入 sticky `ThreadPrimitive.ViewportFooter`，所以会随消息列表自然滚动。官方 Element 本身不决定 fixed/sticky/scroll placement，这个位置由 OpenDesign 的 `AssistantMessage` composition 保证。

它们不是数据语义上的自动等价。assistant-ui 官方明确说明 runtime 不会直接提供 `Reading the docs` 这类短语；官方示例只从 `s.message.status` 和未完成的 tool-call part 推导 `Running <toolName>`，无可用 part 时回退为 `Thinking`。因此本期采用官方 Element 和官方 parts 驱动线路，但只显示当前系统能够证明的中文标签，不从 reasoning 文本、工具参数、结果、文件名或模型隐藏思维中编造更具体的动作。

`ThinkingIndicator.elapsed` 本期不传值。整轮经过时间已经由外层 `ToolTimeline` 的 server-owned 计时显示；在底部状态行再放一个浏览器 mount timer 会产生第二套时钟，也会让屏幕阅读器每秒重复播报。若以后 Agent Server 提供独立、typed、可审计的 activity status contract，再单独扩展更丰富的 `正在规划……` 文案。

### 1.3 审批重复的确定根因

当前重复审批不是 `ToolGroup` 产生的：

- [thread.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx) 中的 `ToolGroup` 只包裹相邻工具调用，显示“1 tool call / N tool calls”并折叠 `children`。
- 同一文件对每个工具 part 执行 `part.toolUI ?? <ToolFallbackComponent {...part} />`。
- [tool-fallback.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx) 在 `status.type === "requires-action"` 时挂载 `ToolFallbackApproval`。
- `ToolFallbackApproval` 会根据 part 调用 `respondToApproval`、`resume` 或 `addResult`，并在无声明选项时生成 `Allow / Deny`。
- [approval-presentation.tsx](../../../apps/desktop/src/components/chat/approval-presentation.tsx) 又从同一个 LangGraph checkpoint 的 interrupts 渲染独立 `ApprovalCard`，所以出现两套动作入口。

修复原则是：**工具调用区域只展示，Approval Card 是唯一可交互的 approval/resume owner。**

实现时必须通过 `Thread.components.ToolFallback` 替换默认完整 fallback，不能仅用 CSS 隐藏按钮，也不能删除官方通用 `ToolFallbackApproval`。新的项目 renderer 不导入、不解构、不转发 `addResult`、`resume` 或 `respondToApproval`。

### 1.4 本 Spec 的最终推荐

| 决策             | 推荐选择                                                             | 依据                                                                 |
| ---------------- | -------------------------------------------------------------------- | -------------------------------------------------------------------- |
| turn 外层折叠    | 一条有工具活动的 assistant turn 只渲染一个 `ToolTimeline`            | 与官方“whole working session”定位和 Codex 截图层级一致               |
| turn 总用时      | Agent Server `turn_activity` state + 持久化 boundary props           | 能跨工具循环、审批 resume、Thread 切换和 reload                      |
| 过程/答案边界    | LangGraph `push_ui_message("turn_activity_boundary", ...)`           | 使用官方 Generative UI 通道，不靠文字或工具名猜测                    |
| 当前操作状态     | message-local 官方 `ThinkingIndicator` + runtime message/part 状态   | 最后一条消息下方随消息滚动；只显示可证明阶段，不新增 Agent authority |
| 辅助流式遥测     | `MessageTiming` 或 `useMessageTiming()`，明确标为“响应流式统计”      | 官方 contract 是当前 message stream，不是 turn wall time             |
| 普通调用         | 使用官方 `ToolCall` source                                           | 符合单次调用折叠披露目标                                             |
| Timeline 子内容  | 给官方 source 增加可选 `id/renderStep`                               | stock API 不能容纳现有真实 tool renderer 和过程 part                 |
| message 组合入口 | 使用 Thread 的 `components.AssistantMessage` 官方插槽                | turn 级切分高于 `ToolGroup` 粒度                                     |
| 现有等待动画     | 保留 synthetic `AssistantLoadingState` 与 viewport `TypingIndicator` | 分别承担 message loading 与始终可见的 thread busy presentation       |
| 动态默认工具     | `MessagePrimitive.PartByIndex` 使用只读项目 fallback                 | 保留 runtime tool UI registry 优先级，不复制动态 MCP catalog         |
| 待审批动作       | 只允许 `ApprovalPresentation → ApprovalCard` 提交                    | 当前项目已经接通并验证的产品合同                                     |
| 异常状态         | 使用只读异常披露，不把 `ToolCall` 的结束勾当成失败状态               | `ToolCall` 没有完整状态 prop                                         |
| 运行时           | 保留唯一 `useStreamRuntime → AssistantRuntimeProvider`               | messages、`ui`、`turn_activity` 和 interrupts 都来自同一 graph state |
| 后端改动         | 只新增 Agent middleware state/UI projection                          | 不改变模型工具、审批决策、MCP、Tauri 或 Business API contract        |

## 2. 范围

### 2.1 目标

本期必须实现以下产品行为：

1. 普通 backend、Deep Agents built-in 与动态 MCP 工具都有一致的紧凑调用行。
2. 一轮有工具活动的 assistant turn 只显示一条 Codex 风格总览：运行中显示经过时间，完成后显示 `用时 5m 32s`。
3. 展开总览后，过程叙述、reasoning 和工具调用保持 server message 中的原始顺序；每个调用仍可单独展开 Request / Result。
4. 最终回答位于 turn activity 折叠区外，收起过程后仍完整可读。
5. 完成耗时来自 Agent Server；运行中浏览器仅基于 server 起点做显示插值，不建立第二份权威 run store。
6. 工具状态由 assistant-ui runtime 的当前 part 驱动；`running`、`complete`、`requires-action`、`incomplete`、取消和 `isError` 不互相冒充。
7. 待审批工具只显示“等待审批”的只读状态；允许、拒绝和 Thread grant 只出现在现有 Approval Card。
8. 同名并行调用按稳定 `toolCallId` 区分；显示层不拆解 connector ID，也不猜测 Provider 业务语义。
9. 审批 resume 沿用同一个 activity 起点；历史恢复、Thread 切换和 reload 恢复同一个已完成值或仍在等待的起点。
10. 长参数和长结果只在用户展开后挂载，并在受限高度内滚动，不再默认占满对话。
11. 保留现有中文产品文案、技术工具名、主题、键盘操作、焦点可见性和 reduced-motion 行为。
12. 用 middleware/组件测试、确定性 LangGraph 浏览器测试和有界真实 Tauri 验收分别给出证据，不混称。
13. 最后一条活跃 assistant message 最多显示一条 `ThinkingIndicator`；它位于 message content/Timeline 之后、message footer 之前，随消息滚动且不受 Timeline 折叠控制，标签随可证明的运行阶段变化，并在暂停、正文流式输出或 terminal 时消失。

### 2.2 不在本期内

本期不实现：

- Codex 私有 run/event protocol、未公开的计时语义或完全像素复刻。
- 从 hidden chain-of-thought、reasoning 正文、工具参数或结果自动生成 `Planning ...` 一类自然语言状态；本期只投影结构化 runtime 事实。
- “仅计算模型/工具活跃 CPU 时间并排除人工审批等待”的计时；本期定义用户感知的 graph wall-clock，并明确包含审批等待。
- 任意硬杀发生在 terminal marker 写入前时，伪造一个精确的失败/取消历史耗时；没有 server terminal evidence 时只显示真实状态，不显示完成用时。
- 通用终端模拟、命令退出码推断、编辑器跳转或 “Open in Codex”。
- frontend tool execution、human tool 表单或通过 `addResult` 完成工具。
- 新的 Next Route Handler、Tauri command、HTTP endpoint、WebSocket 或私有消息协议；本期复用既有 LangGraph `values/custom` 与 Generative UI。
- 前端复制 MCP schema、风险分类、approval policy、grant 或 ExecutionGate 状态。
- 把 MCP `structuredContent` 自动映射为业务卡片或 Artifact 区域。
- 按 Provider 建立静态工具清单；RFEM 是当前首个 Provider，不是 UI 的永久分支条件。
- 修复任意硬杀、断电和主机崩溃下的 checkpoint durability；该限制仍属于独立 production persistence 范围。

### 2.3 成功定义

本期完成后，以下六个不变量必须同时成立：

- 每个 tool-call part 在 assistant message 中只出现一次。
- 每个待审批 action 只出现一个可操作入口，且该入口位于 Approval Card。
- 展开、收起或浏览工具详情不会发起 run、提交 tool result 或发送 approval response。
- 每个 activity 只有一个稳定 `activityId`、一个 server 起点和一个 boundary marker；resume 不重置起点，retry/new turn 不复用已完成 activity。
- `用时` 永远不从 `metadata.timing.totalStreamTime`、组件 mount 时间或文字长度推导。
- 每条活跃 assistant message 最多有一个 `ThinkingIndicator` 当前操作状态行；现有 message-local loading animation 与 viewport `TypingIndicator` 可以在不同位置继续存在，但这三种 presentation 同一时刻最多一个承担可播报 live status。任何 indicator 都没有执行、审批、resume 或计时 authority，terminal history 不保留“正在……”文案。

## 3. 官方指导与已核对能力

### 3.1 assistant-ui 官方线路

| 官方材料                                                                                      | 已核对的 contract                                                                                                                                                       | 对本项目的含义                                                    |
| --------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| [Tool Call](https://www.assistant-ui.com/elements/tool-call)                                  | 调用 renderer 收到 `args`、`argsText`、`result`、`status`、`toolName`、`toolCallId`、`isError`；视觉组件只接收字符串、`running` 与受控 open state                       | 只把它用于 running 和已确认成功状态                               |
| [Tool Timeline](https://www.assistant-ui.com/elements/tool-timeline)                          | 官方把它定义为“一整个 working session”的单行折叠；runtime 示例直接从 `s.message.parts` 派生 steps，active/resting label 均由调用方传入                                  | 用作 turn 唯一外层 disclosure；它本身不计时                       |
| [Thinking Indicator](https://www.assistant-ui.com/elements/thinking-indicator)                | `label` 是必填字符串，`elapsed` 是可选预格式化字符串；runtime 只给 message status/parts，不提供“正在读文档”一类短语；官方示例从无结果 tool call 推导 label              | 放在最后一条 message content 后；随消息滚动，不传第二份 elapsed   |
| [Message Timing](https://www.assistant-ui.com/elements/message-timing)                        | `useMessageTiming()` 精确读取当前 assistant message 的 `metadata.timing`；`totalStreamTime` 未完成前组件返回 `null`，官方推荐放在 action bar                            | 只能作为流式遥测；不能驱动运行中的主计时或历史 turn 用时          |
| [Tool Group](https://www.assistant-ui.com/elements/tool-group)                                | `Thread` 用 `GroupedParts` 对相邻调用分组；override 只拥有相邻 group                                                                                                    | 粒度不足以拥有 turn 级总览；保留为无 boundary 时的安全 fallback   |
| [Tool Fallback](https://www.assistant-ui.com/elements/tool-fallback)                          | 未注册工具的默认 renderer；requires-action 时可显示审批按钮并调用三个动作 callback                                                                                      | 正是当前重复审批来源；项目消息 renderer 必须传只读 fallback       |
| [Thread](https://www.assistant-ui.com/elements/thread)                                        | `components.AssistantMessage` 是替换整条 assistant message 的正式插槽；按名 tool renderer 仍优先于 fallback                                                             | turn 级切分从该插槽接入，不 fork runtime                          |
| [Tool UI](https://www.assistant-ui.com/docs/tools/tool-ui)                                    | 已在 backend/MCP/LangGraph 定义的工具可用 `type: "backend"` 注册 render-only UI                                                                                         | 以后只给少量稳定工具做专用 UI；本期不复制动态 catalog             |
| [LangChain React Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)               | `useStreamRuntime` 以 graph state 为事实源；`useLangChainState` 可读任意 custom state；`uiStateKey` 默认为 `ui`；UI messages 会转为关联 assistant message 的 data parts | 当前 adapter 已具备 state 与 Generative UI 接线，无需迁移 runtime |
| [LangGraph Generative UI](https://www.assistant-ui.com/docs/runtimes/langgraph/generative-ui) | Python `push_ui_message` 可把结构化 UI message 关联到指定 `AIMessage`，经 `ui` state 在 Thread 切换和 reload 后恢复                                                     | 用作显式过程/最终回答 boundary                                    |
| [Interrupts](https://www.assistant-ui.com/docs/runtimes/langgraph/interrupts)                 | interrupt 从 server checkpoint 加载并在 Thread 切换后恢复                                                                                                               | Approval Card 继续消费 server authority                           |

官方 `ToolTimeline` 示例把 Timeline 放在 `MessagePrimitive.Parts` 旁边，并把 Tool Fallback 与 Reasoning 设为空以避免重复。本 Spec 遵守“一条 turn 只呈现一份工具活动”这个原则，但不能直接复制示例代码：OpenDesign 还要把过程叙述放入同一个折叠区、保留每次调用详情、异常状态、专用 `part.toolUI` 与独立 Approval Card。因此由项目级 `AssistantMessage` 统一分区，Timeline 的 `renderStep` 渲染已有真实 parts；普通 `MessagePrimitive.Parts` 不再同时渲染同一批 activity parts。

官方 `Thinking Indicator` 示例同样只是 presentation：它在 `s.message.status.type === "running"` 时检查 parts，找到未返回结果的 tool call 就显示工具名；空消息显示 `Thinking`，已有可见正文且没有 pending tool 时返回 `undefined`。本 Spec 复用这条判定原则，并补上 last-message guard、审批暂停、与 Timeline 同级的滚动位置，以及和两个现有 loading presentation 的并存/无障碍约束。

### 3.2 后端官方线路

| 官方材料                                                                               | 已核对的 contract                                                                                                                                            | 当前设计含义                                                                 |
| -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------- |
| [Custom middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom) | `before_agent/after_agent` 每次 invocation 各一次，`after_model` 每次模型响应后运行；after hooks 按 middleware 逆序执行；node-style hook 可更新 custom state | `TurnActivityMiddleware` 使用正式 lifecycle/state 扩展点，不包裹或替换 graph |
| [LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)   | checkpointer 持久化 Thread graph state；Agent Server 自动管理 persistence infrastructure                                                                     | `turn_activity` 与 `ui` 跟随现有 checkpoint，不建浏览器数据库                |
| [LangGraph UI messages](https://docs.langchain.com/oss/python/langgraph/graph-api)     | message state reducer按 message ID 更新；项目安装的 LangGraph 还提供 `push_ui_message` 与 `ui_message_reducer`                                               | boundary 是有版本的 state/data contract，不修改 MCP wire                     |
| [LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)     | interrupt 保存 checkpoint；resume 必须使用同一 Thread，并可能从节点开头重新执行                                                                              | resume 必须复用未完成 activity，不能重新开始计时                             |
| [LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp)                   | `langchain.mcp.MCPAdapter` 建立在 FastMCP 上，负责发现并适配 MCP tools                                                                                       | 工具执行线路保持不变                                                         |
| [MCP Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)     | Provider 拥有 `inputSchema`、可选 `outputSchema`、content、structuredContent 与 `isError`；annotations 不能被客户端盲目信任                                  | Frontend 只展示 runtime 已投影的 part，不直连 Provider 或重新判定风险        |

本 Spec 只在 Agent Server 增加与消息呈现有关的 middleware state/UI projection，不以 UI Element 安装为理由迁移或重写后端 MCP、approval、E2B 或 Provider 线路。

### 3.3 当前版本快照

以下是 2026-09-14 的安装快照，只用于解释本 Spec 的兼容边界：

| 层                     | 当前版本                                                              |
| ---------------------- | --------------------------------------------------------------------- |
| Desktop                | `@assistant-ui/react 0.15.17`、`@assistant-ui/react-langchain 0.0.28` |
| LangGraph JS transport | `@langchain/react 1.0.32`、`@langchain/langgraph-sdk 1.9.31`          |
| Web stack              | Next `16.3.3`、React `19.2.8`、TypeScript `6.0.3`                     |
| Agent Server           | Deep Agents `0.6.12`、LangChain `1.4.0`、LangGraph `1.2.11`           |
| MCP client             | FastMCP `4.0.3`、MCP `2.2.0`                                          |

当前仓库还没有 `components/assistant-ui/elements/tool-call.tsx`、`tool-timeline.tsx` 或 `thinking-indicator.tsx`。取证阶段只读取了官方页面与 registry source，没有执行安装，也没有把 registry 文件写入仓库。

## 4. 当前项目事实

### 4.1 Frontend 组合

当前唯一 runtime 线路位于 [MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx)：

```text
Root Layout
  └─ MyAssistantProvider
      └─ ReadyAssistantRuntime
          └─ useStreamRuntime(apiUrl, assistantId, bearer headers, thread adapter)
              └─ AssistantRuntimeProvider
                  ├─ AppSidebar / RemoteThreadListAdapter
                  └─ MyAssistant
                      └─ Thread(components=PROJECT_THREAD_COMPONENTS)
```

`PROJECT_THREAD_COMPONENTS` 当前只配置：

- `ViewportFooterInteraction: ApprovalPresentation`
- `ComposerActionBarLeading: PermissionProfileComposerAction`
- `ComposerFooter: ProjectComposerFooter`

它没有覆盖 `ToolFallback` 或 `ToolGroup`，所以工具落到官方默认实现。

[thread.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx) 当前使用：

```text
MessagePrimitive.GroupedParts
  ├─ group-chainOfThought
  │   ├─ group-reasoning
  │   └─ group-tool
  │       └─ tool-call → part.toolUI ?? ToolFallbackComponent
  ├─ text
  ├─ standalone-tool-call
  ├─ data
  ├─ file
  ├─ image
  └─ synthetic indicator → 当前 AssistantLoadingState（九宫格动画 +“生成中”）
```

这条结构已经能够保留相邻 part 的顺序和专用 renderer 优先级，不应重写。当前安装的 `MessagePrimitive.GroupedParts` 默认 `indicator="no-text"`：message 仍为 running，且没有 part 或最后一个 part 不是 text/reasoning 时，它会在真实 parts 后产生一个 synthetic `{ type: "indicator" }`。这个 synthetic part 只是 assistant-ui 提供的临时 loading 插槽，不是 server message part，也不是某个固定图形。取证时工作区已经把原先的裸 `●` renderer 改为 `AssistantLoadingState`；本 Spec 必须保留这项现有用户改动，不能再把当前行为写成裸圆点或把 synthetic mechanism 当成待删除对象。

当前还有第二条等待动画：[thread.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx) 的 `ThreadViewportControl` 在最后一条 assistant message 仍为空时，把 [typing-indicator.tsx](../../../apps/desktop/src/components/assistant-ui/elements/typing-indicator.tsx) 放在 sticky viewport footer 中央、Composer 上方。它只显示三点动画，不知道 tool 或阶段；消息有首个 part 后，该位置恢复为 ScrollToBottom。现有测试明确要求首段内容到达前 `AssistantLoadingState` 与 viewport `TypingIndicator` 同时存在，因此二者是已定义的现有体验，不是本 Spec 可以无证据删除的重复代码。

三种状态 presentation 的位置与职责不同：

| presentation                                    | DOM/视觉位置                                                            | 随消息滚动               | 职责                                                   | 本期决定 |
| ----------------------------------------------- | ----------------------------------------------------------------------- | ------------------------ | ------------------------------------------------------ | -------- |
| synthetic `indicator` → `AssistantLoadingState` | `aui_assistant-message-content` 内的 parts 尾部                         | 是                       | 当前 message 正等待/继续生成内容                       | 保留     |
| `ThinkingIndicator`                             | 最后一条 `MessagePrimitive.Root` 内，content/Timeline 之后、footer 之前 | 是                       | 描述当前可证明的代理动作                               | 新增     |
| viewport `TypingIndicator`                      | sticky `ThreadPrimitive.ViewportFooter` 中央、Composer 上方             | 否；锚定 viewport footer | 空 assistant message 时提供始终可见的 thread busy 提示 | 保留     |

视觉层可以并存。无障碍层不能让三个动画同时作为 live region 重复播报：`ThinkingIndicator` 可见时由它承担唯一 `role="status"`/`aria-live="polite"`；同时出现的 `AssistantLoadingState` 和 viewport `TypingIndicator` 保持动画但设为 decorative。`ThinkingIndicator` 不可见时，现有 loading presentation 中只允许一个承担可播报状态。具体切换由共享 message selector 和组件测试冻结，不依赖 CSS 猜测。

### 4.2 当前 Approval Card

[approval-presentation.tsx](../../../apps/desktop/src/components/chat/approval-presentation.tsx) 已经：

- 使用 `useLangChainInterrupts` 读取当前 checkpoint 的全部 interrupts。
- 通过严格的 `parseApprovalInterrupt` 校验 schema 和 identity。
- 单 interrupt 使用 `useLangChainRespond`；并行 interrupts 使用 `useLangChainRespondAll`。
- 单 action 选择后立即提交，多 action 保持原序并一次提交。
- 在请求中、失败、Thread 切换和 history hydration 时执行去重与 fail-closed 处理。
- 在 pending 时替换 Composer 交互区，不把授权保存到浏览器。

Agent Server 的 auth-first boundary 会重新读取当前 Thread 与 interrupt，拒绝 stale/重复/缺项输入，再把 protocol-v2 `input.respond` 转成官方 `/threads/{thread_id}/runs` 请求并固定 `durability="sync"`。这条链已经是产品审批 owner。

### 4.3 当前工具与 Provider 线路

Agent Server 当前从 Host snapshot 得到已验证 connector descriptor，在每个 run 的作用域内使用：

```text
MCPAdapter
  └─ FastMCP ClientGroup
      └─ connector instance
          └─ signed managed Provider
              └─ engineering application API
```

[discovery.py](../../../apps/backend/agent-server/app/agent/plugin_runtime/discovery.py) 校验 catalog digest、工具 schema、annotations 和 `<connector_instance_id>_<native_tool_name>` 映射；[execution_gate.py](../../../apps/backend/agent-server/app/agent/plugin_runtime/execution_gate.py) 在调用前重新检查 generation、偏好和 registry admission。审批 middleware、permit 与通用 ExecutionGate 仍位于 Agent Server。

Frontend 不应：

- 根据下划线拆解 connector identity。
- 从工具名或 MCP annotations 推断是否允许执行。
- 建立 RFEM 专用默认分支。
- 直接读取 Provider、Tauri plugin state 或 Business API 私有数据。

### 4.4 当前消息投影

已安装的 `@assistant-ui/react-langchain` 转换器执行以下映射：

```text
AIMessage.tool_calls[]
  → tool-call part {
      toolCallId,
      toolName,
      args,
      argsText: JSON.stringify(args)
    }

ToolMessage
  → {
      toolCallId,
      toolName,
      result: content,
      artifact,
      isError: status === "error"
    }
```

assistant-ui runtime 按 `toolCallId` 把 ToolMessage 合并回相应调用。UI 只消费这个投影，不解析 MCP wire response，也不把 `artifact` 擅自转为当前 Artifact panel 的业务数据。

同一 user message 后连续出现的 `AIMessage → ToolMessage → AIMessage` 会被 External Store converter 合并为一条 assistant-ui assistant message。这个事实让 turn 级 UI 可以在一条 message 内展示完整工具循环，但也产生两个必须处理的边界：

1. 原始 AI message 的分界在公开 parts 中没有保留，不能靠“最后一个 text part”可靠判断最终回答。
2. 当前 `@assistant-ui/react-langchain` 使用浏览器侧 `useStreamingTiming` 跟踪“最后一个 AI message id”；工具循环进入新的 AI message 时会切换 tracker，合并后的 `metadata.timing` 又以后一个 AI message 的值覆盖前一个。因此 `totalStreamTime` 通常只代表最后一段 AI stream，而且 reload 后没有持久化保证。

当前 adapter 已经支持本 Spec 所需的官方投影：

```text
Agent state.turn_activity
  → useStream().values.turn_activity
  → useLangChainState("turn_activity")

LangGraph state.ui + push_ui_message
  → useStreamRuntime(uiStateKey="ui")
  → 关联 AIMessage 后的 data part
  → turn_activity_boundary
```

所以无需新增 transport 或自定义 message converter；需要新增的是 server-owned typed state/UI message 和项目级 message composition。

### 4.5 当前缺口

| 项目                         | 当前状态                                      |
| ---------------------------- | --------------------------------------------- |
| Tool Call Element            | 未安装                                        |
| Tool Timeline Element        | 未安装                                        |
| Thinking Indicator Element   | 未安装                                        |
| Message Timing Element       | 未安装；adapter 已生成非持久化 message timing |
| 相邻工具分组                 | 已有，使用默认 ToolGroup                      |
| 通用工具 fallback            | 已有，默认 ToolFallback                       |
| Approval Card / resume       | 已实现并接通                                  |
| 审批入口唯一性               | 缺失；默认 ToolFallback 与 Approval Card 重复 |
| turn activity state/boundary | 未实现                                        |
| Codex 风格 turn 用时折叠     | 未实现，纳入本 Spec                           |
| 当前操作状态行               | 缺失；现有九宫格/三点动画不表达当前阶段       |
| Codex 私有等价运行视图       | 未实现，也不是本期承诺                        |

## 5. 目标体验

### 5.1 消息内的层级

```mermaid
flowchart TB
  V[ThreadPrimitive.Viewport: scroll container] --> M[最后一条 Assistant message]
  M --> T[ToolTimeline: turn activity]
  T --> P1[过程叙述 / reasoning]
  T --> C1[ToolCall / 只读状态披露 1]
  T --> P2[后续过程叙述]
  T --> C2[ToolCall / 只读状态披露 2]
  M --> B[turn_activity_boundary]
  M --> F[最终回答，始终在折叠区外]
  M -. running / last only .-> I[ThinkingIndicator: content 后、footer 前]
  M -. GroupedParts synthetic .-> L[AssistantLoadingState: content 内]
  V --> VF[sticky ViewportFooter]
  VF --> TI[TypingIndicator: Composer 上方]
  M -. pending interrupt .-> A[ViewportFooterInteraction]
  A --> AC[唯一 ApprovalCard]
```

`turn_activity_boundary` 是不可见结构 part。它只标记前后区域，不渲染卡片、按钮或文案。

视觉行为：

1. 一轮存在工具活动时只出现一个外层 Timeline trigger，不再为每个相邻工具组重复一条总览。
2. 运行中默认展开，文案为 `正在处理 · 1m 24s`；有效审批 interrupt 存在时改为 `等待审批 · 1m 24s`。
3. server 写入完成 marker 后，文案切换为 `用时 5m 32s`，并在用户尚未手动控制 open state 时自动收起一次。
4. 用户一旦手动展开或收起，该 mounted message 后续 stream update 不再抢回 open state。
5. 展开后，过程叙述、reasoning 与工具调用按原 part 顺序出现；每个正常 Tool Call 的 Request / Result 仍由第二层 disclosure 控制。
6. 运行中且没有正在流式显示的 text/reasoning 时，最后一条 assistant message 在 content/Timeline 之后、message footer 之前显示唯一 `ThinkingIndicator`。它与 `ToolTimeline` 同级，随消息滚动，不进入 sticky viewport footer。
7. `ThinkingIndicator` 不传 `elapsed`。外层 trigger 是唯一 turn 计时展示；用户主动收起 active Timeline 后，消息下方状态行仍然可见，trigger 继续显示“正在处理”。
8. 最终回答不属于 Timeline content。无论 outer Timeline 是否收起，最终回答都保持可见；最终正文开始流式显示时状态行先消失。
9. 待审批调用只显示“正在等待审批，请在审批卡中作出决定”，不显示 `ThinkingIndicator`、允许、拒绝、确认或重试按钮。
10. Approval Card 继续位于当前 composer/footer interaction 区，不嵌入 Timeline 或 Tool Call，也不因 outer Timeline 收起而隐藏。
11. 已完成历史 activity 默认收起；history hydration 的本地 open preference 可以重置，它不是 server state，历史消息不渲染“正在……”状态。
12. 没有工具活动或没有可信 boundary 的普通回答沿用当前 message rendering，不凭启发式强行加 Timeline；现有 synthetic `AssistantLoadingState` 和 viewport `TypingIndicator` 均保留，shared message shell 仍可在最后一条 live message 下方显示 `ThinkingIndicator`。

### 5.2 推荐文案

外层 turn trigger：

| 状态                       | 文案                  | 时间来源                                |
| -------------------------- | --------------------- | --------------------------------------- |
| running                    | `正在处理 · 1m 24s`   | server `startedAt` + 浏览器只读显示插值 |
| valid approval interrupt   | `等待审批 · 1m 24s`   | 同一 `startedAt`，继续累计 wall-clock   |
| complete + valid boundary  | `用时 5m 32s`         | server `elapsedMs`                      |
| failed/cancelled           | `运行失败` / `已停止` | v1 只显示 runtime 状态，不伪造完成耗时  |
| legacy message timing only | 不显示 turn 主行耗时  | 可在辅助位置标 `响应流式用时 1.23s`     |

最后一条 assistant message 下方的当前操作行：

| 可证明状态                                                       | `ThinkingIndicator.label`          |
| ---------------------------------------------------------------- | ---------------------------------- |
| message/thread 正在运行，parts 仍为空                            | `正在思考`                         |
| 正好一个 `status.type === "running"` 的 tool-call                | `正在运行工具 · <toolName>`        |
| 同时有两个或更多 running tool-call                               | `正在运行 <N> 个工具`              |
| 最后一个可见 part 不是 text/reasoning，工具均已返回但 run 未结束 | `正在继续处理`                     |
| text 或 reasoning 正在流式显示                                   | 不渲染，由真实流式内容表达当前活动 |
| 有效 approval interrupt、message/thread 非 running 或 terminal   | 不渲染                             |

状态选择必须按当前 part 顺序和严格 status 完成；不能仅用 `result === undefined` 把 `requires-action` 冒充正在运行，也不能从工具 args/result 或过程正文抽取一句话作为状态。单个 `toolName` 沿用本节下方相同的真实技术名与长度约束。

三个 presentation 的运行矩阵固定为：

| 阶段                                 | synthetic `AssistantLoadingState` | message-local `ThinkingIndicator` | viewport `TypingIndicator` |
| ------------------------------------ | --------------------------------- | --------------------------------- | -------------------------- |
| live，parts 为空                     | 显示                              | `正在思考`                        | 显示                       |
| live，最后 part 为 running tool-call | 显示                              | `正在运行工具…`                   | 隐藏                       |
| live，工具已返回、下一段内容未到     | 显示                              | `正在继续处理`                    | 隐藏                       |
| text/reasoning 正在流式显示          | 隐藏                              | 隐藏                              | 隐藏                       |
| 有效 approval pause                  | 隐藏                              | 隐藏                              | 隐藏                       |
| completed/failed/cancelled/history   | 隐藏                              | 隐藏                              | 隐藏                       |

“显示”描述视觉存在，不代表三个 live region 同时播报。`ThinkingIndicator` 可见时它是唯一语义 status，其余动画 decorative；在它不可见而现有 loading UI 可见的兼容路径中，也只能选择一个可播报 status。

展开后的单次调用：

| 状态               | 单次调用示例                  |
| ------------------ | ----------------------------- |
| running            | `正在调用工具 · <toolName>`   |
| complete           | `已调用工具 · <toolName>`     |
| requires-action    | `工具等待审批 · <toolName>`   |
| error              | `工具调用失败 · <toolName>`   |
| cancelled          | `工具调用已取消 · <toolName>` |
| unknown/incomplete | `工具调用未完成 · <toolName>` |

`toolName` 保留 runtime 的真实技术值，并使用截断、换行和 `title`/可访问名称处理极长名称。默认 renderer 不把 `<connector>_<native>` 拆成伪造的中文名称。以后若某个工具需要业务文案，应通过名称精确匹配的 backend toolkit renderer 提供。

### 5.3 计时语义

本 Spec 明确定义 `用时`，避免一个标签承载三种不同概念：

```text
startedAt:
  Agent Server 首次进入本轮 graph 的 before_agent

completedAt:
  最终无 tool_calls 的 AIMessage 已生成，graph 到达 after_agent terminal hook

elapsedMs:
  max(0, completedAt - startedAt)

elapsedKind:
  graph_wall_clock

includesApprovalWait:
  true
```

它包含模型调用、工具执行、retry、审批等待、同一 activity 的 resume 和断线后重新观察所经过的 wall-clock。它不声称包含进入 graph 前的 HTTP 排队、Project/E2B preflight，也不等同于 CPU 时间、token 生成时间、账单时间或 Codex 私有指标。

运行中可以每秒刷新一次，但该数字是 presentation estimate。最终落字和 reload 后的值只能来自 server marker。若系统时间回拨，UI clamp 为零并等待 server 完成值；不得把浏览器计时写回 checkpoint。

### 5.4 与 Codex 截图的对应关系

| 截图能力                   | 本期来源                                             | 等价程度                                         |
| -------------------------- | ---------------------------------------------------- | ------------------------------------------------ |
| 顶部 `用时 5m 32s` 折叠    | ToolTimeline + server turn activity                  | 视觉和主要交互接近；计时语义由本 Spec 明确定义   |
| 展开后的过程叙述           | boundary 前 parts + final response leading reasoning | 通过 part 类型保留过程区原序                     |
| 展开后的多工具步骤         | ToolTimeline `renderStep` + activity segments        | 接近                                             |
| 单个调用折叠               | ToolCall / 只读异常披露                              | 接近                                             |
| 最后一条消息下方当前操作   | ThinkingIndicator + runtime status/parts             | 随消息滚动且与 Timeline 同级；只能显示可证明阶段 |
| Request / Result           | ToolCall                                             | 接近                                             |
| 最终回答独立可见           | boundary 后第一个 answer-capable part 起             | 接近                                             |
| 响应首 token/速度/chunks   | 可选 Message Timing                                  | 官方 message stream 遥测，不混入 turn 主计时     |
| Shell 流式终端和 exit code | 无                                                   | 不实现                                           |
| 文件/编辑器动作            | 无                                                   | 不实现                                           |
| Codex 内部事件分类         | 无                                                   | 不实现                                           |
| 审批                       | OpenDesign Approval Card                             | 使用现有产品合同，不模仿 ToolFallback 按钮       |

验收文案只能说“Codex 风格的 turn 活动与分层工具展示”或“接近截图中的折叠层级”，不能说“与 Codex 一样”。

## 6. 目标组件设计

### 6.1 官方 source 的安装

在实施阶段从 Desktop 目录按官方命令逐个安装主线路所需的三个 Element：

```powershell
cd apps\desktop
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-call"
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-timeline"
pnpm dlx shadcn@latest add "@assistant-ui/elements-thinking-indicator"
```

如果讨论后还要在 action bar 或展开区显示首 token、速度、chunks 等辅助遥测，再单独安装官方 runtime Message Timing：

```powershell
pnpm dlx shadcn@latest add "@assistant-ui/message-timing"
```

它不是主线路前置条件，也不能替代第 6.6 节的 server turn activity contract。默认产品界面不同时显示两个都叫“用时”的值；启用时必须把它的可访问名称和 tooltip 改为“当前回答的流式统计”。

每条命令后必须检查 `git status --short` 和 CLI 输出。Windows 上若 shadcn 把嵌套路径错误展平，必须按 registry `files[].path` 恢复到：

```text
apps/desktop/src/components/assistant-ui/elements/tool-call.tsx
apps/desktop/src/components/assistant-ui/elements/tool-timeline.tsx
apps/desktop/src/components/assistant-ui/elements/thinking-indicator.tsx
apps/desktop/src/components/assistant-ui/elements/message-timing.aui.tsx # 仅可选安装时
```

只修复路径，不建立根目录副本，不修改 `components.json` alias。当前仓库已经有三个主 registry item 所需的 `surfaces.tsx`、`utils/range.ts`、`collapsible.tsx`、`lucide-react` 和 `tw-shimmer`；最终仍以 CLI 实际 diff 为准。

### 6.2 `ToolCall` 的使用边界

新增项目 renderer `ProjectToolCallPresentation`，类型保持为 `ToolCallMessagePartComponent`。它只读取：

```text
toolCallId
toolName
args
argsText
result
status
isError
timing（仅在已有可靠值时用于辅助文案）
```

它不得读取或传递：

```text
addResult
resume
respondToApproval
```

`ToolCall` 仅在以下两种状态使用：

- `status.type === "running"`
- `status.type === "complete" && isError !== true`

原因是官方 `ToolCall` 在 `running=false` 时固定显示成功勾。待审批、取消、失败、结果未知和未来未知状态必须走只读异常披露，避免误报成功。

推荐 normal mapping：

```tsx
<ToolCall
  label="已调用工具"
  activeLabel="正在调用工具"
  query={toolName}
  request={argsText}
  result={toDisplayText(result)}
  running={status.type === "running"}
  open={open}
  onOpenChange={setOpen}
  className="max-w-none"
/>
```

这是设计示意，不是本轮实现代码。

### 6.3 只读异常与待审批披露

新增的 `ProjectToolStateDisclosure` 可以复用当前官方 fallback 的无动作 primitives：

- `ToolFallbackRoot`
- `ToolFallbackTrigger`，若它不能正确表达 `isError`，则使用同一视觉 token 组合项目 trigger
- `ToolFallbackContent`
- `ToolFallbackArgs`
- `ToolFallbackResult`
- `ToolFallbackError`，并补充 `isError` 的明确分支

它绝不能挂载 `ToolFallbackApproval`。

状态优先级固定为：

1. `isError === true`
2. `status.type === "requires-action"`
3. `status.type === "incomplete" && reason === "cancelled"`
4. 其他 `incomplete`
5. `running`
6. `complete`
7. 未知状态

高优先级状态覆盖低优先级视觉。任何未知组合都显示中性“状态不可用/未完成”，不能显示成功勾，也不能提供执行动作。

### 6.4 Result 文本投影

`ToolCall` 只接收字符串。`toDisplayText` 必须遵守：

| 输入                 | 展示                             |
| -------------------- | -------------------------------- |
| `undefined` 且仍运行 | 空结果区域或“等待结果”           |
| `undefined` 且已完成 | `工具已完成，未返回可展示内容。` |
| string               | 原值                             |
| `null`               | `null`                           |
| `false`              | `false`                          |
| `0`                  | `0`                              |
| JSON object/array    | `JSON.stringify(value, null, 2)` |
| 无法安全序列化       | 中性“结果无法序列化”文案         |

实现不得用 `result ? ... : ""`，否则会丢失 `false`、`0` 和空字符串的真实结果。

Request 优先使用 runtime 的 `argsText`，不从 `args` 建立第二套规范化合同。参数和结果区域必须保留换行、允许长单词断行、设最大高度并滚动；不能把完整值写入 localStorage、日志或 analytics。

### 6.5 `ToolTimeline` 的受控本地扩展

官方 stock API 没有容纳预渲染 Tool Call children 的插槽。为了同时使用 Tool Timeline 和 Tool Call，实施阶段允许对刚安装的本地 source 做以下唯一行为扩展：

```ts
export interface TimelineStep {
  id?: string;
  verb: string;
  chip: string;
  icon: LucideIcon;
}

export interface ToolTimelineStepContext {
  step: TimelineStep;
  index: number;
  active: boolean;
}

export interface ToolTimelineProps {
  // 保留所有官方 props
  renderStep?: (context: ToolTimelineStepContext) => ReactNode;
}
```

渲染规则：

- `renderStep` 未提供时，输出必须与官方 registry 默认步骤行保持一致。
- `renderStep` 提供时，每个 visible step 的位置渲染调用方内容；返回 `null` 必须被尊重，不能回退到默认行。
- React key 使用 `step.id ?? <官方兼容 fallback>`；项目 wrapper 始终传 `toolCallId` 作为 `id`。
- `visibleSteps`、`streaming`、outer open state、标签、stats 和 reduced-motion 行为继续由官方组件拥有。
- 不向 Element source 引入 runtime、LangGraph、MCP、Approval Card 或产品 store import。
- 在文件顶部用简短注释记录这一个本地扩展，方便以后与 registry source 对比。

这是本 Spec 为实现 Codex 风格两层 disclosure 接受的唯一上游差异。若后续讨论决定必须保持 registry 文件完全无差异，则应回退为“当前官方 ToolGroup + ToolCall”，并删除 Tool Timeline 的强制采用；不能同时保留 stock Timeline steps 与 ToolCall children 造成重复。

### 6.6 Agent Server turn activity contract

新增的 graph state 只保存当前或最近一次 activity；历史 turn 的完成事实由 `ui` 中的 boundary message 保存。公开形状固定为：

```ts
type TurnActivityStateV1 = Readonly<{
  schemaVersion: 1;
  activityId: string;
  initialRunId: string;
  userMessageId: string;
  assistantMessageId: string | null;
  boundaryParentMessageId: string | null;
  status: "running" | "completed";
  startedAt: string;
  hasToolActivity: boolean;
  completedAt?: string;
  elapsedMs?: number;
  elapsedKind: "graph_wall_clock";
  includesApprovalWait: true;
}>;
```

Agent 侧由 middleware 自己贡献 state schema，不修改或复制 approval schema：

```python
class TurnActivityMiddlewareState(AgentState):
    turn_activity: NotRequired[dict[str, object]]
    ui: Annotated[list[AnyUIMessage], ui_message_reducer]
```

`contract.py` 负责把内部值构造为 v1 shape；middleware 不接受 Frontend 提交这些字段。`ui` 使用官方 reducer，`turn_activity` 是单值替换，不把每次 tick 写进 checkpoint。

字段规则：

- `activityId` 由 Agent Server 生成，重试/重新生成在上一 activity 已 terminal 时必须生成新值。
- `initialRunId` 取 Agent Server 已校验的 `configurable.run_id`。它只用于 server 区分同一 checkpoint continuation 与取消后的新 run，不由 Frontend 生成；approval resume 即使收到新的物理 run ID，也在 pending checkpoint 条件满足时保留原值。
- `userMessageId` 是开始 activity 时 graph state 中最后一个有效 HumanMessage ID。
- `assistantMessageId` 在第一次出现 tool calls 时固定为这一轮首个 assistant message ID；Frontend 用它把仍在运行的 state 限定到正确消息。
- `boundaryParentMessageId` 始终更新为本轮最后一个含 tool calls 的 AIMessage ID；完成 marker 必须关联到它。
- `startedAt/completedAt` 是 server UTC 时间；`elapsedMs` 由同一 server clock 计算并 clamp 到非负整数。
- `waiting_approval` 不是持久化 status。Frontend 只在当前严格校验通过的 interrupt 与本消息的 `toolCallId` 相交时，把 `running` 投影成“等待审批”。
- 未知 `schemaVersion`、缺字段、非法时间、ID 不匹配或重复 boundary 都按无可信 contract 处理，不猜测。

v1 parser 与构造器还必须约束：ID 是无控制字符的非空字符串且不超过 512 code points；时间是带 `Z` 的 RFC 3339 UTC；`elapsedMs` 是 non-negative safe integer；`running` 不接受 `completedAt/elapsedMs`，`completed` 必须同时具有两者；completed marker 的两个 message ID 必须为非空、`hasToolActivity` 必须为 `true`。v1 出现额外 key 时按 invalid 处理，未来扩展必须升 `schemaVersion`。

Agent middleware 生命周期固定为：

1. `before_agent`：读取最后一个 HumanMessage 和 Agent Server 已校验的当前 run ID。只有同一未完成 activity 的同 ID continuation，或仍有匹配 pending approval 的 resume，才保持原 `activityId/startedAt`；新 user turn、已 terminal activity、取消后重试或其它新 run 都创建新 activity。
2. `after_model`：发现当前 AIMessage 含 tool calls 时设置 `hasToolActivity=true`，固定首个 `assistantMessageId`，更新 `boundaryParentMessageId`。
3. approval middleware 可能随后 interrupt；前一步更新必须已进入 checkpoint，因此暂停和 resume 不丢起点。
4. `after_agent`：只在 graph 到达 terminal、最后一个 AIMessage 无 tool calls、pending approval 为空且 state 匹配时完成 activity。官方把 `after_agent` 定义为每次 agent 完成一次，适合最终边界；`after_model` 每个模型响应都会运行，不能单独代表整轮结束。
5. exception、取消或硬杀未到达 `after_agent` 时不伪造 terminal marker；Frontend 只显示失败/停止状态，不落一个虚假的完成用时。

`TurnActivityMiddleware` 在 middleware 列表中位于 approval middleware 之后，使它的 `after_model` 按官方反向执行顺序先记录 tool activity，再由 approval middleware 发出 interrupt。它不包裹 model/tool，不改变 retry、policy、permit 或 dispatch。

### 6.7 持久化 boundary

`after_agent` 完成有工具活动的 turn 时，调用已安装的官方 LangGraph Generative UI API：

```python
activity_id = activity["activityId"]
push_ui_message(
    "turn_activity_boundary",
    {
        "schemaVersion": 1,
        "activityId": activity_id,
        "initialRunId": activity["initialRunId"],
        "userMessageId": activity["userMessageId"],
        "assistantMessageId": activity["assistantMessageId"],
        "boundaryParentMessageId": activity["boundaryParentMessageId"],
        "status": "completed",
        "startedAt": activity["startedAt"],
        "hasToolActivity": True,
        "completedAt": completed_at,
        "elapsedMs": elapsed_ms,
        "elapsedKind": "graph_wall_clock",
        "includesApprovalWait": True,
    },
    id=f"turn-activity:{activity_id}",
    message=boundary_parent_message,
    state_key="ui",
)
```

上面是 contract 示意；实现要使用 typed helper，而不是在 middleware 内散落字典。

Server 只在 `userMessageId` 对应 HumanMessage 之后的 message slice 中寻找 anchor：`assistantMessageId` 必须是该 slice 的首个 AIMessage ID，`boundaryParentMessageId` 必须是该 slice 的最后一个 tool-calling AIMessage ID。找不到唯一 slice、ID 缺失或最终消息仍含 tool calls 时，不发 marker。

必须关联 `boundaryParentMessageId` 对应的最后一个 tool-calling AIMessage。当前官方 adapter 会把 UI message 转为该 AIMessage 末尾的 data part，而 External Store 会继续把后续最终 AIMessage 拼到同一 assistant message，因此稳定顺序为：

```text
过程 content/reasoning → tool-call parts → turn_activity_boundary → 最终回答 parts
```

稳定 UI message ID 让 checkpoint replay、`custom` 与 `values.ui` 合并、reload 和 branch hydration 都更新同一个 marker，不生成重复边界。Agent state 必须声明 `ui` 字段并使用官方 `ui_message_reducer`；`useStreamRuntime` 继续使用默认 `uiStateKey="ui"`。

### 6.8 项目级 `AssistantMessage`

新增 `ProjectAssistantMessage`，通过现有 `Thread.components.AssistantMessage` 接入。它不建立新的 runtime，也不直接读取 LangGraph stream object；只使用当前 MessagePrimitive 上下文、`useLangChainState("turn_activity")` 与 `useLangChainInterrupts()`。

解析步骤：

1. 读取当前 `s.message.parts` 和 message ID。
2. 严格查找唯一、版本受支持且 ID 匹配的 `turn_activity_boundary` data part。该 marker 表示最终模型响应开始，不是文本启发式。
3. 有可信 boundary 时：boundary 前的 parts 与其后紧邻的 leading reasoning prefix 属于 activity；第一个 answer-capable part 及其后内容属于 final answer；marker 本身不渲染。这样最终模型的 reasoning 仍在 Timeline 内，同时保持剩余 parts 的连续原序。`GroupedParts` 的 synthetic indicator 不属于 `s.message.parts`，不参加 index 分区。
4. 尚无 boundary，但 `turn_activity.status="running"`、`assistantMessageId` 等于当前 message ID 且当前 parts 含 tool call 时：把当前 parts 临时视为活动区并保持展开。最终回答流式片段可能在 marker 到达前暂留展开区；marker 到达后按 server 顺序移动到外部。
5. 没有可信 marker，也没有匹配的 active state 时：fail open，调用当前默认 assistant message path，正文、工具和错误全部照常显示，不显示主用时。
6. 多个 marker、未知版本、非法 props、marker 位于不可能位置或消息 ID 不匹配时同样 fail open，不隐藏任何用户内容。

这里的 answer-capable part 指 marker 后第一个非 `reasoning` 的可渲染真实 part。marker 后再次出现 `tool-call` 说明 server 过早结束，整条 fail open；若只有 leading reasoning 而没有答案 part，则保留 Timeline 和现有 MessageError，不制造空答案。

活动区按 tool-call part 划分为稳定 segment：

```ts
type ActivitySegment = TimelineStep & {
  readonly partIndices: readonly number[];
};
```

- 每个 tool call 产生一个 Timeline step，`id=toolCallId`。
- 第一个 segment 从 activity 起点到第一个 tool call；后续 segment 从前一调用之后到当前调用。
- 最后一个 segment 吸收 boundary 前剩余的过程 part，以及 marker 后连续的 leading reasoning prefix。
- 每个 segment 内使用公开 `MessagePrimitive.PartByIndex` 按绝对 index 渲染，因此 text、reasoning、data、file、image 和专用 `part.toolUI` 保持原序。
- tool-call part 传入 `ProjectToolCallPresentation` 作为 fallback；已注册的 `part.toolUI` 继续优先。
- 必填的 `verb/chip/icon` 分别使用状态文案、完整 `toolName` 和通用工具图标；它们不承载授权或 Provider 分类。自定义 step body 仍由真实 part renderer 展示。

如果分段发现空 `toolCallId`、重复 ID、index 越界或 PartByIndex 数量不守恒，整条消息回退到当前默认 path。不能只丢弃坏 step。

推荐组合形状：

```tsx
<AssistantMessageShell
  afterContent={<AssistantThinkingStatus paused={hasMatchingApproval} />}
>
  <ToolTimeline
    steps={segments}
    visibleSteps={segments.length}
    stats={[]}
    renderStep={({ index }) => (
      <>
        {segments[index]!.partIndices.map((partIndex) => (
          <MessagePrimitive.PartByIndex
            key={partIndex}
            index={partIndex}
            components={PROJECT_MESSAGE_PART_COMPONENTS}
          />
        ))}
      </>
    )}
  />
  {finalPartIndices.map((partIndex) => (
    <MessagePrimitive.PartByIndex
      key={partIndex}
      index={partIndex}
      components={PROJECT_MESSAGE_PART_COMPONENTS}
    />
  ))}
  <AssistantLoadingPresentation paused={hasMatchingApproval} />
</AssistantMessageShell>
```

示意中的 components map 与当前默认 message renderer 使用相同的 Text、Reasoning、File、Image 和 data renderer；只把未注册 tool fallback 替换为项目的只读 renderer。`afterContent` 在 shell 关闭 `aui_assistant-message-content` 后、渲染 message footer/action bar 前挂载，因此 Thinking Indicator 不是 Timeline 的 child。`AssistantLoadingPresentation` 留在 content 内，复用当前 `AssistantLoadingState` 视觉，并按 GroupedParts `no-text` 语义显示；它不替代下面的当前操作行。

实施时在 `thread.aui.tsx` 把现有 Root/content/error/footer 组合原样提取为 `AssistantMessageShell`，并把现有默认实现导出为 `DefaultAssistantMessage`。默认实现和 `ProjectAssistantMessage` 都使用同一个 shell；fail-open 直接返回 `DefaultAssistantMessage`。除增加 message-local `afterContent` 状态行和为三种 indicator 协调可访问语义外，该重构不得改变现有 content DOM、`AssistantLoadingState`/viewport `TypingIndicator` 的视觉、action bar、branch picker、error 或 CSS class，也不得创建第二套消息操作或 provider。

### 6.9 Timeline open state 与 Codex 风格

每条 message 只有一个外层 `ToolTimeline`：

- active 或 waiting 首次挂载默认 `open=true`。
- completed history 首次挂载默认 `open=false`。
- active → completed 时，如果用户从未操作过，自动收起一次。
- 用户第一次触发 `onOpenChange` 后设置 `userHasToggled=true`；后续 stream/state update 不覆盖用户选择。
- Thread 切换或 reload 可以重置本地 open preference；它不是 graph state。

时间格式固定：

```text
0–59 秒       32s
1–59 分钟     5m 32s
60 分钟以上   1h 05m 32s
```

输入先向下取整到整秒；完成值不再跳动。视觉采用当前主题 token：全宽紧凑 trigger、底部分隔线、muted 文案和 chevron；不写死截图像素或颜色。可访问名称使用完整中文，例如 `用时 5 分 32 秒，已收起`，状态不能只靠颜色表达。

运行中每秒重绘一次，仅计算 `Date.now() - Date.parse(startedAt)`。若结果为负数、超出保护上限或时间不可解析，只显示 `正在处理/等待审批`。最终值始终使用 server `elapsedMs`，浏览器不得写回或修正 server state。

### 6.10 `ThinkingIndicator` 当前操作投影

安装官方 source 后，增加薄适配组件 `AssistantThinkingStatus`。它只读取当前 assistant-ui message/thread scope，接收由项目消息层给出的 `paused`，并把严格状态投影为 `ThinkingIndicator.label`：

```ts
function deriveThinkingLabel({
  messageIsLast,
  messageRunning,
  threadRunning,
  parts,
  paused,
}: ThinkingInput): string | undefined {
  if (!messageIsLast || !messageRunning || !threadRunning || paused) {
    return undefined;
  }

  const runningTools = parts.filter(
    (part) => part.type === "tool-call" && part.status.type === "running",
  );
  if (runningTools.length === 1) {
    return `正在运行工具 · ${runningTools[0]!.toolName}`;
  }
  if (runningTools.length > 1) return `正在运行 ${runningTools.length} 个工具`;
  if (parts.length === 0) return "正在思考";

  const last = parts.at(-1);
  if (last?.type === "text" || last?.type === "reasoning") return undefined;
  return "正在继续处理";
}
```

上面是行为示意，实际 selector 必须使用当前安装版本公开的 part type。它不读取 `turn_activity.status` 来断言客户端仍有 live run：持久化 state 可能因断线或非正常终止暂留 `running`，只有当前 `s.message.isLast && s.thread.isRunning && s.message.status.type === "running"` 能打开脉冲状态。`paused` 由严格匹配当前 toolCallId 的有效 approval interrupt 得出。

接线规则：

- 默认/legacy path 保留 `MessagePrimitive.GroupedParts indicator="no-text"`；当前 `case "indicator"` 通过薄的 `AssistantLoadingPresentation` 继续渲染现有 `AssistantLoadingState`，只增加 paused/decorative 协调，不改变其图形和文案。不得把 synthetic part 改名为 Thinking Indicator，也不得删除这条现有视觉路径。
- `ProjectAssistantMessage` 自己分区，无法消费 GroupedParts 自动生成的 synthetic part，因此在 content 尾部使用 `AssistantLoadingPresentation` 按相同 `no-text` 条件复用 `AssistantLoadingState`；parity test 必须证明两条路径的显隐一致。
- 默认与项目 path 都通过共享 `AssistantMessageShell.afterContent` 在 content/Timeline 之后、message footer 之前渲染一个 `<AssistantThinkingStatus paused={hasMatchingApproval} />`。它不放进 `renderStep`、`ToolTimeline.Content`、ViewportFooter 或 Composer。
- 状态行参与 `MessagePrimitive.Root` 的正常 block flow，不使用 `position: fixed/sticky`、portal 或 viewport-relative transform；滚动离开最后一条消息时它也随之离开视口。
- 首个 tool-call 尚未到达时，现有 `AssistantLoadingState`、message-local `ThinkingIndicator("正在思考")` 与 viewport `TypingIndicator` 可以在三个不同位置同时可见；出现首个真实 part 后，viewport `TypingIndicator` 按当前条件自然消失。
- text/reasoning 正在显示、有效审批暂停、completed、failed、cancelled、Thread 非 running 或组件 unmount 时返回 `null`。
- `ThinkingIndicator` 传 `data-slot="aui_assistant-thinking-status"`、`role="status"`、`aria-live="polite"`；官方组件会把除 `children` 外的 div props 转发到 root。它可见时，`AssistantLoadingState` 与 viewport `TypingIndicator` 继续绘制但使用 decorative 模式，不能再暴露第二个 `role="status"`。只在阶段标签变化时播报；`elapsed` 保持 `undefined`，不能启动第二个每秒 interval。
- 保留官方 label 更换时的淡入效果；`prefers-reduced-motion` 下停用脉冲和 shimmer，状态文字仍可读。
- `ThreadViewportControl` 保留当前逻辑：等待首段内容时继续显示 viewport `TypingIndicator`，随后恢复 ScrollToBottom，左侧 TodoList 不变。它锚定 sticky footer，不是 Thinking Indicator 的挂载位置。

这条投影不增加 Agent Server 字段。若以后要显示截图中那样具体的 `正在规划 Agent Server 架构检查`，必须先定义 server-owned、typed、可审计且不含 hidden reasoning 的 activity status event；不能把模型正文裁成标签，也不能让 Frontend 猜测。

### 6.11 Thread 接线

[MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx) 中的稳定模块级对象最终为：

```tsx
const PROJECT_THREAD_COMPONENTS: ThreadComponents = {
  AssistantMessage: ProjectAssistantMessage,
  ToolFallback: ProjectToolCallPresentation,
  ViewportFooterInteraction: ApprovalPresentation,
  ComposerActionBarLeading: PermissionProfileComposerAction,
  ComposerFooter: ProjectComposerFooter,
};
```

不覆盖 `ToolGroup`。它只在 legacy/fail-open 消息路径继续负责相邻工具分组；新的 turn activity path 由 `ProjectAssistantMessage + ToolTimeline` 拥有。两个路径都使用同一个只读 `ToolFallback`，所以都不会恢复 inline approval。

`ThinkingIndicator` 不是 `ThreadComponents` 中的新 authority slot；默认 path 与项目 path 复用同一个只读适配组件和 shell 的 `afterContent` 位置。`thread.aui.tsx` 保留现有 synthetic `AssistantLoadingState` 与 viewport `TypingIndicator`；共享 Root/content/error/footer 结构只增加 content 后的状态行挂载点和必要的可访问语义协调。

### 6.12 `MessageTiming` 的辅助位置

如果产品还需要 TTFT、token/s、chunks 或单段流式时间，则把官方 runtime `MessageTiming` 放到 `AssistantActionBar`，tooltip/aria-label 写成“当前回答的流式统计”。它只在 `totalStreamTime` 存在后出现，这是官方组件合同。

不得把它放到 Timeline trigger 充当 `用时`，也不得同时把 `totalStreamTime` 和 server `elapsedMs` 都标成“用时”。当前 LangChain adapter 会在浏览器观察 stream，并在合并消息中以后一个 AIMessage 的 timing 覆盖前一个；因此它适合诊断响应流，不适合本 Spec 的跨工具、审批与 reload 总时长。

该 API 在 assistant-ui 官方 guide 中仍标为 experimental。若不需要性能诊断，主线路可以不安装 Message Timing；这不会影响 Codex 风格 turn 总览。

### 6.13 专用 `part.toolUI`

当前 Frontend 没有 toolkit/tool UI 注册；所有工具都走 fallback。以后新增专用 backend renderer 时，Thread 仍会优先使用 `part.toolUI`。

新增专用 renderer 必须遵守：

- 只做展示时使用 `type: "backend"`。
- 不重复声明动态 MCP schema 或 `execute`。
- 不调用 approval/resume callback。
- 若需要独立于 Timeline 展示，必须先扩展 boundary/segment contract 并独立验收，不能自行设 `display: "standalone"` 绕开唯一活动区。
- 仍以 `toolCallId`、status、result 为事实源。
- 不把 Provider annotations 当作授权证据。

## 7. 完整运行线路

### 7.1 启动与连接

```mermaid
sequenceDiagram
  participant T as Tauri Core
  participant B as Business API
  participant A as Agent Server
  participant P as MCP Provider
  participant F as Desktop Frontend

  T->>B: 启动固定 API child 并检查 /ok
  T->>A: 注入受限运行配置并启动 Agent Server
  T->>A: runtime reconcile
  T-->>F: typed lifecycle connection
  F->>F: 创建唯一 useStreamRuntime
  F->>A: LangGraph SDK/HTTP + bearer
  A-->>F: messages + values.turn_activity + values.ui + custom
  opt 用户启用已安装插件
    T->>P: 签名校验、Credential Manager、匿名管道、启动
    T->>A: 发布受限 Host snapshot
    A->>P: MCPAdapter/ClientGroup 发现并校验工具
  end
```

Business API 不在聊天消息或工具结果传输路径中；它继续拥有 Project、Workspace 和 Knowledge 业务数据。Tauri 不代理模型 tool call，也不把 Provider 私有状态交给 WebView。本期新增 state 与 boundary 继续走已有 LangGraph stream/checkpoint。

### 7.2 正常工具 turn

```mermaid
sequenceDiagram
  participant U as 用户
  participant F as Desktop Frontend
  participant A as TurnActivity middleware
  participant M as 模型
  participant G as Approval/ExecutionGate
  participant P as MCP Provider
  participant E as 工程软件

  U->>F: 发送消息
  F->>A: 当前 Thread 的新 run
  A->>A: before_agent 创建 activity + server startedAt
  F->>F: 空 running message 保留两个现有 loader，并在消息下方显示“正在思考”
  A->>M: model invocation
  M-->>A: AIMessage.tool_calls
  A->>A: after_model 固定 assistantMessageId/last tool parent
  A-->>F: messages + turn_activity
  F->>F: 展开 Timeline，消息下方状态切换为正在运行工具
  A->>G: normalize → policy/review → permit → dispatch gate
  G->>P: 标准 MCP tools/call
  P->>E: 官方工程软件 API
  E-->>P: 结果或工程错误
  P-->>G: MCP CallToolResult
  G-->>A: ToolMessage(content, artifact, status)
  G-->>F: tool part 完成，消息下方状态切换为正在继续处理
  A->>M: 继续模型循环
  M-->>A: 最终无 tool_calls 的 AIMessage
  F->>F: 最终 text/reasoning 开始显示，移除 ThinkingIndicator
  A->>A: after_agent 计算 elapsedMs 并 push boundary
  A-->>F: final message + custom/ui + completed state
  F->>F: 按 marker 分区，最终回答移到折叠区外
  F->>F: 若用户未操作则自动收起，显示用时 5m 32s
```

展开 Timeline 或 Tool Call 只改变 Frontend local component state，不发网络请求、不创建 run、不提交 tool result。

### 7.3 审批暂停与恢复

```mermaid
sequenceDiagram
  participant F as Tool presentation
  participant C as Approval Card
  participant A as Agent Server
  participant G as Approval middleware / ExecutionGate
  participant P as MCP Provider

  A->>A: after_model 先保存 activity 与 tool parent
  A-->>F: tool-call part + running activity
  F->>F: Timeline 同级的消息下方状态显示正在运行工具
  G->>G: 生成 pending action 并 interrupt
  G-->>C: checkpoint interrupt approval_required
  F->>F: Timeline 显示等待审批并继续 wall-clock
  F->>F: 移除脉冲 ThinkingIndicator
  F->>F: 工具 step 只读，不显示 Allow/Deny
  C->>C: 用户选择 deny / once / thread
  C->>A: useLangChainRespond 或 respondAll
  A->>A: 从同一 checkpoint 恢复，保留 activityId/startedAt
  A-->>F: live run 恢复后按当前 parts 恢复状态行
  A->>A: auth-first 重读并校验 current interrupt
  alt deny
    A->>A: 清空 pending，graph 继续生成最终回答
  else once 或有效 Thread grant
    A->>G: checkpointed permit + immediate gate
    G->>P: 至多一次受控 dispatch
    P-->>A: ToolMessage
  end
  A->>A: graph terminal 后写 completed state + boundary
  A-->>F: server elapsedMs 包含整个审批等待
```

resume 可能从 checkpoint 中断节点继续，而不重新进入 `before_agent`；若 framework/路径确实再次进入，该 hook 也必须按相同 `userMessageId + running activity` 幂等保留起点。集成测试必须覆盖可观察结果：只有一个 activityId，且 `startedAt` 不变。

工具区域不会成为 Approval Card 失败时的备用授权入口。interrupt 无效、提交失败或 history hydration 不完整仍 fail closed。

### 7.4 Thread 切换、reload 与历史

1. Agent Server checkpoint/thread 是 authority。
2. `RemoteThreadListAdapter` 切换当前 Thread，`useStreamRuntime` 重新加载 messages、`ui`、`turn_activity` 和 interrupts。
3. 已完成历史从 boundary props 恢复相同 `elapsedMs`；不依赖组件曾经 mount。
4. 正在等待审批的最新消息从 `turn_activity.startedAt + interrupt` 恢复“等待审批”；不创建新 run。
5. `MessageTiming` 可能因客户端流式遥测未持久化而缺失；主 `用时` 不受影响。
6. 本地 open state 和未提交的视觉选择可以重置；grant、permit、审批决定和计时起点不能存于这些组件。
7. reload 不自动响应 interrupt，也不自动重放工具。
8. `ThinkingIndicator` 不从 hydrated `turn_activity.status="running"` 单独恢复；只有 adapter 重新进入 live message/thread running 状态时才出现，pending approval 历史保持静止。

### 7.5 retry、legacy 与非正常结束

- 对已完成消息点重新生成时，上一 `turn_activity.status` 已 terminal，因此 server 为同一 HumanMessage 创建新的 `activityId`；branch 各自持有自己的 boundary。
- 对尚未完成 run 的 transport reconnect 不创建 activity；同一 checkpoint state 继续。
- 历史消息没有 v1 marker 时走当前默认 rendering，不根据创建时间、消息长度或 ToolMessage 猜一个用时。
- exception/cancel/hard kill 没有 server terminal marker 时显示 runtime 能证明的状态，不显示“失败于 N 秒”。
- reconnect 期间如果 runtime 没有确认当前 message/thread 正在运行，不显示脉冲状态；连接恢复后由实时状态重新计算，不沿用浏览器旧标签。
- 当前已知任意硬杀 durability 限制仍存在；本 Spec 不把 controlled resume 证据扩大成 production hard-kill 保证。

## 8. 单一审批入口规范

### 8.1 所有权

| 数据或动作                                       | 唯一 owner                            |
| ------------------------------------------------ | ------------------------------------- |
| turn activity 起点、terminal 值与 boundary       | Agent Server / LangGraph checkpoint   |
| approval policy、action identity、grant、permit  | Agent Server                          |
| checkpoint interrupt、resume、durability         | Agent Server / LangGraph runtime      |
| Provider tool schema 与实际工程错误              | MCP Provider                          |
| process、port、credential、generation attachment | Tauri Core                            |
| 审批选择和提交交互                               | `ApprovalPresentation → ApprovalCard` |
| Timeline/Tool Call 展示、每秒刷新与 open state   | Desktop Frontend presentation         |
| Message stream timing 遥测                       | assistant-ui runtime metadata         |

### 8.2 必须删除的运行行为

这里的“删除”指从 OpenDesign Thread composition 中移除，不是删除官方 source export：

- 不再在项目工具 renderer 中挂载 `ToolFallbackApproval`。
- 不再让工具调用区域调用 `addResult("Approved by user")` 或 `addResult("User denied tool execution")`。
- 不再让工具调用区域调用 `resume({ approved })`。
- 不再让工具调用区域调用 `respondToApproval(...)`。
- 不再出现英文 `Allow / Deny` 作为 Approval Card 的平行动作。

[tool-fallback.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx) 保持通用官方组件；项目 Thread 通过 `ToolFallback` slot 不再选择它的完整 composition。

### 8.3 为什么不能用 CSS 隐藏

CSS 隐藏不符合要求，因为：

- 按钮仍可能留在可访问树或键盘路径中。
- action callback 仍被挂载，未来样式回归可能重新暴露。
- 测试无法证明只有一个 submission owner。
- 它掩盖了错误的组件职责，而没有修复职责。

正确修复是 renderer 层根本不创建这些按钮和回调路径。

### 8.4 对未来 human/frontend tools 的影响

默认 fallback 不再支持通过 `addResult` 完成 frontend/human tool。这是有意的 fail-closed 行为，因为当前仓库没有此类注册。

未来若要引入 human tool，必须单独设计专用 `part.toolUI`、用户输入合同和安全边界，不能依赖通用 fallback 的 Allow/Deny 作为隐式实现。

## 9. 状态、顺序和数据规则

### 9.1 状态矩阵

| Runtime 状态                  | 视觉组件       | 成功勾 | Result            | 审批动作           |
| ----------------------------- | -------------- | ------ | ----------------- | ------------------ |
| running                       | ToolCall       | 无     | 等待/当前流式值   | 无                 |
| complete + `isError !== true` | ToolCall       | 有     | 显示，含 falsy 值 | 无                 |
| complete + `isError === true` | 只读错误披露   | 无     | 安全错误结果      | 无                 |
| requires-action               | 只读待审批披露 | 无     | 已有值可读        | 只在 Approval Card |
| incomplete/cancelled          | 只读取消披露   | 无     | 已有值可读        | 无                 |
| incomplete/error              | 只读错误披露   | 无     | 安全错误          | 无                 |
| 未知新状态                    | 只读未知披露   | 无     | 不丢弃已有值      | 无                 |

### 9.2 顺序

- assistant turn 顺序只来自 `s.message.parts`。
- boundary 只来自严格校验的 `turn_activity_boundary` data part。
- segment 和 call identity 只来自 part index 与 `toolCallId`。
- 不按完成时间重新排序，不按工具名合并同名调用，不跨 assistant message 聚合。
- 并行工具按 server message 中的调用顺序呈现；每个状态独立更新。
- activity/final 分区前后 part 数量加 marker 必须与原数组守恒，否则 fail open。

### 9.3 Timeline stats

官方示例的 `files changed` 是示例业务映射，不是 runtime 通用事实。OpenDesign 本期传 `stats={[]}`，不得从工具名、参数、MCP annotations 或自然语言结果猜测文件变更。

若未来 Workspace ChangeSet 提供权威 typed file stats，应由该 owner 提供明确的安全投影后再接入。

### 9.4 当前操作状态

- `ThinkingIndicator` 只代表“当前客户端正在观察一个 live run”，不代表后台进程健康、MCP 调用成功或业务操作已完成。
- label 优先级固定为：非 live/paused 隐藏 → 并行或单个 running tool → 空消息 thinking → text/reasoning 隐藏 → 其它 no-text running 状态继续处理。
- 同时运行多个工具时只显示数量，不挑选一个名称冒充唯一当前操作；每个工具的具体状态仍由各自 ToolCall 行呈现。
- label 变化只更新 presentation，不写回 graph、message、tool result、interrupt 或 localStorage。
- 一个 message DOM 中 `data-slot="aui_assistant-thinking-status"` 最多出现一次，并且只能位于 content/Timeline 之后、footer 之前；synthetic `AssistantLoadingState` 与 viewport `TypingIndicator` 保留在各自原位置。
- 多种视觉动画可以同时存在；`ThinkingIndicator` 可见时由它独占 `role="status"`/`aria-live`，其它 loader 使用 decorative mode，避免重复播报。
- `elapsed` 不传，主时间仍遵守下一节；状态行不创建 interval。

### 9.5 turn 用时与 Message Timing

主时间规则：

- 只有匹配的 active state 才显示运行中估算。
- 只有 v1 completed boundary 才显示稳定完成用时。
- `elapsedMs` 使用 server 值，格式化函数不得重新计算。
- approval wait 包含在内；tooltip 明确写“从本轮智能体开始到最终回答完成，包含审批等待”。
- 无 terminal evidence 不显示完成时间。

辅助 Message Timing 规则：

- 仅显示当前 assistant message 的流式统计。
- 文案必须是“响应流式用时/首 token/速度/chunks”，不能简称“用时”。
- 缺少 `totalStreamTime` 时遵守官方行为返回 `null`。
- 该值不得回填、校正或覆盖 `turn_activity`。

### 9.6 安全显示

- Frontend 不从本地文件、Tauri logs、Provider logs 或环境变量补充 Request/Result。
- secret、credential、raw command envelope、private path 和 bearer token 应在 owner 边界前就不进入 message；UI 不建立秘密副本。
- MCP annotations 只作不可信提示，不能驱动审批按钮或允许状态。
- 展开内容不写入 console、telemetry、browser storage 或 URL。
- 组件对超长内容做布局约束，不静默改写原始 evidence。

## 10. 文件变更设计

### 10.1 本轮实际修改

本轮只修改：

```text
docs/superpowers/specs/2026-09-07-assistant-ui-tool-call-design.md
```

本轮不安装组件，不修改运行代码、测试、lockfile、配置或长期状态文档。

### 10.2 讨论通过后的新增文件

| 文件                                                                                             | Owner                          | 内容                                                         |
| ------------------------------------------------------------------------------------------------ | ------------------------------ | ------------------------------------------------------------ |
| `apps/desktop/src/components/assistant-ui/elements/tool-call.tsx`                                | assistant-ui registry source   | 官方 Tool Call；只做必要样式适配                             |
| `apps/desktop/src/components/assistant-ui/elements/tool-timeline.tsx`                            | assistant-ui registry source   | 官方 Tool Timeline，加可选 `id/renderStep` seam              |
| `apps/desktop/src/components/assistant-ui/elements/thinking-indicator.tsx`                       | assistant-ui registry source   | 官方 Thinking Indicator；保持 props-driven presentation      |
| `apps/desktop/src/components/assistant-ui/elements/assistant-thinking-status.tsx`                | Desktop Frontend projection    | 从最后一条 live message/parts 派生 message-local 中文状态行  |
| `apps/desktop/src/components/assistant-ui/elements/message-timing.aui.tsx`                       | assistant-ui registry source   | 可选流式遥测 badge；不参与主用时                             |
| `apps/desktop/src/lib/agent-server/turn-activity-contract.ts`                                    | Desktop transport boundary     | v1 state/boundary 严格 parser、type guard 与 duration format |
| `apps/desktop/src/components/chat/tool-call-presentation.tsx`                                    | Desktop Frontend presentation  | ToolCall normal path 与只读异常/审批 path                    |
| `apps/desktop/src/components/chat/turn-activity-presentation.tsx`                                | Desktop Frontend composition   | message 分区、segments、Timeline、timer/open state           |
| `apps/desktop/src/lib/agent-server/__tests__/turn-activity-contract.test.ts`                     | Desktop contract tests         | malformed/version/ID/time/parser 边界                        |
| `apps/desktop/src/components/chat/__tests__/tool-call-presentation.test.tsx`                     | Desktop component tests        | tool 状态矩阵、result 与零审批 callback                      |
| `apps/desktop/src/components/chat/__tests__/turn-activity-presentation.test.tsx`                 | Desktop component tests        | 分区、顺序、计时、history、fail-open                         |
| `apps/desktop/src/components/assistant-ui/elements/__tests__/tool-timeline.test.tsx`             | Element compatibility tests    | stock path 与 `renderStep` seam                              |
| `apps/desktop/src/components/assistant-ui/elements/__tests__/assistant-thinking-status.test.tsx` | Element projection tests       | 状态优先级、并行工具、隐藏与零 timer                         |
| `apps/desktop/src/components/__tests__/thread-thinking-indicator.test.tsx`                       | Thread integration tests       | message-local 位置、Timeline 同级关系与现有 loaders 并存     |
| `apps/desktop/tests/e2e/tool-activity.spec.ts`                                                   | Browser E2E                    | 真实 adapter stream、审批唯一入口与 reload                   |
| `apps/backend/agent-server/app/agent/params/middleware/turn_activity/__init__.py`                | Agent Server                   | package export                                               |
| `apps/backend/agent-server/app/agent/params/middleware/turn_activity/contract.py`                | Agent Server state/UI contract | typed v1 values、UTC/elapsed helpers                         |
| `apps/backend/agent-server/app/agent/params/middleware/turn_activity/middleware.py`              | Agent Server lifecycle owner   | before_agent、after_model、after_agent、boundary             |
| `apps/backend/agent-server/tests/agent/test_turn_activity_middleware.py`                         | Agent Server tests             | 生命周期、resume、marker 与 middleware order                 |

`message-timing.aui.tsx` 只有在讨论后确认需要辅助性能遥测时新增；turn 主用时和 Thinking Indicator 的其余文件不依赖它。

### 10.3 讨论通过后的修改文件

| 文件                                                                                              | 修改                                                                                   |
| ------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `apps/desktop/src/components/MyAssistant.tsx`                                                     | 给稳定 `PROJECT_THREAD_COMPONENTS` 增加 `AssistantMessage` 与只读 `ToolFallback`       |
| `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx`                                | 提取共享 message shell；在 content 后新增 Thinking Indicator；保留两条现有 loader 路径 |
| `apps/desktop/src/components/assistant-ui/elements/loading-state.aui.tsx`                         | 保留当前视觉；允许与 Thinking Indicator 共存时切换为 decorative                        |
| `apps/desktop/src/components/assistant-ui/elements/typing-indicator.tsx`                          | 保留当前视觉与位置；增加受控 decorative/announce 语义                                  |
| `apps/desktop/src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx` | 覆盖三个 presentation 的位置、显隐、并存和单一 live status                             |
| `apps/desktop/src/components/__tests__/thread-typing-indicator.test.tsx`                          | 保留现有 viewport 位置/切换测试，并补充 decorative 断言                                |
| `apps/backend/agent-server/app/agent/params/middleware/factory.py`                                | 在 approval 后接入 `TurnActivityMiddleware`，保持其它 middleware 顺序                  |
| `apps/backend/agent-server/tests/fixtures/project_preflight_agent.py`                             | 增加隔离 prompt 分支，产生确定性多步工具/审批/最终回答；不替换生产 graph               |
| `apps/desktop/docs/architecture.md`                                                               | 记录 turn projection、Tool presentation 与 Approval Card owner                         |
| `apps/desktop/docs/frontend-engineering.md`                                                       | 记录 Timeline seam、消息分区、只读 fallback 与 Message Timing 限制                     |
| `apps/backend/agent-server/docs/architecture.md`                                                  | 记录 middleware state、boundary 与 persistence ownership                               |
| `docs/status.md`                                                                                  | 实现并验证后再更新当前能力和证据                                                       |
| `docs/development/testing.md`                                                                     | 记录 focused、deterministic、真实 Tauri 与 hard-kill 证据边界                          |

若 shadcn CLI 更新依赖或 lockfile，只接受官方 registry 确实需要的 diff 并单独说明。当前只读 registry 显示主组件所需基础依赖已存在，最终仍以安装后的 diff 为准。

### 10.4 明确保留的现有文件

以下当前文件及其视觉职责必须保留，不得把 Thinking Indicator 接入解释为删除旧 loading presentation：

- `apps/desktop/src/components/assistant-ui/elements/loading-state.tsx`
- `apps/desktop/src/components/assistant-ui/elements/loading-state.aui.tsx`
- `apps/desktop/src/components/assistant-ui/elements/typing-indicator.tsx`
- `apps/desktop/src/components/assistant-ui/elements/__tests__/loading-state.aui.test.tsx`
- `apps/desktop/src/components/assistant-ui/elements/__tests__/thread-assistant-indicator.test.tsx`
- `apps/desktop/src/components/__tests__/thread-typing-indicator.test.tsx`

允许对 props、selector 与测试做最小修改，以建立 decorative/announce 切换和新位置断言；不得删除组件、移除视觉元素，或把 viewport indicator 移进 message DOM。

### 10.5 明确不修改的边界

生产实现预期不修改：

- `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx`
- `apps/desktop/src/components/assistant-ui/elements/tool-group.aui.tsx`
- `apps/desktop/src/components/chat/approval-presentation.tsx`
- `apps/desktop/src/lib/agent-server/approval-contract.ts`
- `apps/backend/agent-server/app/agent/params/middleware/approval/**`
- `apps/backend/agent-server/app/agent/plugin_runtime/**`
- `apps/backend/api-server/**`
- `apps/desktop/src-tauri/**`
- `apps/backend/plugins/**`

实现若发现必须改变 approval wire、MCP、Tauri、Business API 或 Provider contract，必须先回到本 Spec 说明新原因；不能把跨边界变化藏进 UI 接入。

### 10.6 接入后目录形状

```text
apps/
├─ backend/agent-server/
│  ├─ app/agent/params/middleware/
│  │  ├─ approval/                       # 现有 authority
│  │  ├─ turn_activity/                  # 新增 presentation projection owner
│  │  │  ├─ __init__.py
│  │  │  ├─ contract.py
│  │  │  └─ middleware.py
│  │  └─ factory.py                      # 接入 middleware
│  └─ tests/agent/
│     └─ test_turn_activity_middleware.py
└─ desktop/src/
   ├─ components/
   │  ├─ MyAssistant.tsx                 # 唯一 runtime/provider owner
   │  ├─ assistant-ui/elements/
   │  │  ├─ thread.aui.tsx
   │  │  ├─ loading-state.tsx
   │  │  ├─ loading-state.aui.tsx
   │  │  ├─ typing-indicator.tsx
   │  │  ├─ tool-call.tsx
   │  │  ├─ tool-timeline.tsx
   │  │  ├─ thinking-indicator.tsx
   │  │  ├─ assistant-thinking-status.tsx
   │  │  └─ message-timing.aui.tsx       # 可选
   │  └─ chat/
   │     ├─ approval-presentation.tsx    # 唯一审批动作 owner
   │     ├─ tool-call-presentation.tsx   # 只读/状态展示
   │     └─ turn-activity-presentation.tsx
   └─ lib/agent-server/
      └─ turn-activity-contract.ts
```

## 11. 实施顺序

### Phase A：锁定 RED 与 contract

1. 为当前 requires-action 写 RED，证明默认 ToolFallback 的 inline `Allow/Deny` 与 Approval Card 重叠。
2. 先写 Agent contract/parser 测试，冻结 v1 字段、server clock、稳定 ID 和 malformed fail-open。
3. 写 lifecycle 测试，冻结 tool loop 不提前完成、approval interrupt 不完成、resume 不重置、retry 生成新 activity。
4. 检查当前 middleware order，并用测试约束 turn after_model 必须先于 approval interrupt。

### Phase B：先实现 Agent Server projection

1. 增加 `turn_activity`/`ui` state schema 与 typed helpers。
2. 实现幂等 `before_agent`、tool-aware `after_model` 和 terminal-only `after_agent`。
3. 用稳定 ID 调用 `push_ui_message`，关联最后一个 tool-calling AIMessage。
4. 验证 `custom` live event 与 `values.ui` hydration 不重复。
5. 运行 Agent focused/full tests；此阶段旧 Frontend 应安全忽略未知 data part。

### Phase C：安装官方 Elements

1. 顺序运行 Tool Call、Tool Timeline 与 Thinking Indicator shadcn 命令。
2. 检查 Windows 路径、依赖、import 和 registry 初始 source。
3. 若确认需要辅助遥测，再单独安装 Message Timing。
4. 先运行 Elements 最小 render test。

### Phase D：增加 Timeline seam

1. 给 `TimelineStep` 增加可选稳定 `id`。
2. 给 `ToolTimeline` 增加可选 `renderStep`。
3. 传入 renderer 时使用 block/full-width step content；未传时保持 stock DOM。
4. 测试重复 chip、null renderer、visibleSteps、streaming、keyboard 与 reduced motion。

### Phase E：实现 Frontend presentation

1. 实现 v1 strict parser、duration formatter、状态分类和 result stringification。
2. 实现 `ProjectToolCallPresentation` 与无动作异常/待审批 disclosure。
3. 实现 boundary 分区与 tool-anchored segments。
4. 实现一个 ToolTimeline、active timer、用户 open state 和 fail-open path。
5. 实现 `AssistantThinkingStatus`，覆盖最后一条消息、空消息、单/并行 running tool、tool 后等待下一模型响应、正文流式和 terminal。
6. 提取共享 message shell；把官方状态行挂到 content/Timeline 之后、footer 之前，并通过 `AssistantMessage` 与 `ToolFallback` slots 接入，不改 runtime owner。
7. 保留 synthetic `AssistantLoadingState` 与 viewport `TypingIndicator` 的视觉和位置；为三种 presentation 增加显隐矩阵、Timeline 收起独立性以及三者最多一个 live status 的测试。

### Phase F：审批唯一性与恢复

1. requires-action 时只保留 Approval Card 动作。
2. 验证单项、多项、并行 interrupt、deny/once/thread、transport retry 均走现有 hooks。
3. 验证 approval wait 被 server completed value 计入。
4. 验证 Thread 切换/reload 恢复 marker、startedAt 和 pending 卡片，不创建新 run。

### Phase G：端到端与文档

1. 扩展确定性 fixture，覆盖多工具、多模型循环、error、pending/resume 和 final boundary。
2. 跑浏览器与真实 Tauri 有界验收。
3. Backend 先部署、Frontend 后部署；旧 UI 会忽略 marker，新 UI 才开始依赖它。
4. 更新长期架构、测试和状态文档，运行所有受影响 owner gates。
5. 运行 `graphify update .`，检查没有临时 fixture state、错误展平文件或无关格式化。

## 12. 测试与验收

### 12.1 Agent Server middleware 测试

至少覆盖：

1. 新 HumanMessage 创建一次 activity，UTC start/ID 稳定。
2. 无工具的普通回答完成但不生成 boundary。
3. 第一轮 tool calls 固定 `assistantMessageId`，后续 tool round 只更新 `boundaryParentMessageId`。
4. `after_model` 不生成 completed marker；只有合法 `after_agent` 能完成。
5. approval interrupt 前 state 已有 activity 与 tool parent。
6. resume 保持 activityId/startedAt；审批等待反映在最终 elapsedMs。
7. deny 后最终回答仍产生一个 completed boundary，且无 Provider dispatch 的既有 gate 测试继续通过。
8. retry/regenerate 在 terminal state 后产生新 activity，即使 `userMessageId` 相同。
9. reconnect/replay 不重复 marker；相同 UI ID 替换同一记录。
10. exception/cancel/hard-kill 模拟不伪造 completed elapsed。
11. marker 关联最后一个 tool-calling AIMessage，并位于最终 AIMessage 前。
12. 多 middleware 的 state schema 合并和 reverse hook order 与当前版本兼容。

### 12.2 Frontend contract 与 presentation 测试

至少覆盖：

1. v1 completed boundary 精确切分 activity/final；marker 不可见。
2. active state 只匹配 `assistantMessageId` 相同的 message。
3. malformed、重复、未知版本和 ID 不匹配全部 fail open，正文不丢失。
4. fail-open 使用 `DefaultAssistantMessage`；除新增 shell `afterContent` 状态行以及 loading presentation 的 announce/decorative 语义外，现有 content DOM、视觉、action bar、branch picker 与 error slot 保持一致。
5. segment 保留 reasoning/text/data/file/image/tool 的原 index 顺序。
6. 同名 tool 不合并，`toolCallId` 分别作为 step key。
7. active/waiting 初始展开；completed history 初始收起。
8. 用户手动切换后，stream update 与 completion 不抢 open state。
9. fake timer 每秒更新，负时差/非法时间只显示状态；completed 使用 server elapsedMs。
10. `32s`、`5m 32s`、`1h 05m 32s` 格式与中文 aria label。
11. reload hydration 使用 marker 值；不读取旧 browser timer。
12. active message 的 content/Timeline 后只有一个 Thinking Indicator；它与 Timeline 同级，用户收起 Timeline 后状态行仍可见。
13. Thinking Indicator 的最近祖先是当前 `aui_assistant-message-root`；它不在 `aui_assistant-message-content`、`ToolTimeline.Content`、`aui_thread-viewport-footer` 或 portal 内。
14. 首段内容前两个现有 loading visuals 仍存在；新增状态行后，视觉数量符合第 5.2 节矩阵，具有 live-status 语义的元素始终恰好一个。

### 12.3 Tool Call 与 Element 兼容测试

至少覆盖：

1. running/complete/error/cancel/requires-action/unknown 状态矩阵。
2. `false`、`0`、空字符串、`null`、object 和不可序列化 result 不丢失。
3. 工具 renderer 不导入/调用 `addResult`、`resume`、`respondToApproval`。
4. 不传 `renderStep` 时 ToolTimeline 保持官方 verb/icon/chip path。
5. 传 `renderStep` 时每个 visible step 正好一次，返回 `null` 不出现默认副本。
6. `visibleSteps` clamp、last-step shimmer、stats 空数组、稳定 key 不回归。
7. outer/inner disclosure 的 Enter/Space、`aria-expanded`、focus ring 与 reduced motion。
8. 长 toolName/args/result 不造成水平页面溢出，折叠时长内容不挂载。
9. Thinking Indicator 的 last-message guard、空消息、单工具、并行工具、工具完成后继续处理和 label 更换符合第 5.2 节矩阵。
10. text/reasoning streaming、approval pause、thread/message 非 running、completed/error/cancelled 均不渲染状态行。
11. `elapsed` 未传、没有第二个 interval；`role=status` 只在阶段变化时播报，reduced-motion 下文字仍可读。
12. 默认/legacy 与 ProjectAssistantMessage path 各自最多一个 Thinking Indicator；synthetic `AssistantLoadingState` 与 viewport 三点动画仍存在于规定位置，但这三者之间最多一个可播报 live status。

### 12.4 Approval 唯一性测试

现有 [approval-presentation.test.tsx](../../../apps/desktop/src/components/chat/__tests__/approval-presentation.test.tsx) 与 [approval-presentation.spec.ts](../../../apps/desktop/tests/e2e/approval-presentation.spec.ts) 必须继续通过，并新增：

- 页面只有一个 `待确认的操作` region。
- 每个 action 只在该 region 内出现一次审批控件。
- tool activity 区域没有英文 `Allow/Deny` 或中文动作副本。
- approval pending 时不存在带脉冲动画的 Thinking Indicator；静态“等待审批”只出现在 Timeline/工具行，动作只在卡片。
- 单击卡片后只产生一个 `input.respond`；并行 interrupts 仍只走一次 `respondAll`。
- 提交失败时卡片可重试，工具行不出现备用入口。
- reload 后 pending card 与只读 tool row 恢复，但 `run.start` 不增加。
- deny 后零 Provider mutation；once/thread dispatch 仍由已有后端 gate 决定。

### 12.5 确定性 E2E

fixture 必须经真实 `useStreamRuntime`/converter，不可直接塞 assistant-ui mock parts。场景包括：

1. 单工具 running → ToolMessage → final → boundary → completed。
2. 多次 model/tool loop 的叙述与调用原序。
3. 同名并行调用不同 ID。
4. 空 running message → 单/并行工具 → 工具结果 → 最终正文期间，三个 presentation 的位置、标签、并存和显隐按矩阵变化。
5. ToolMessage error、取消/停流和无 terminal marker。
6. pending → deny 与 pending → once 的 checkpoint resume；暂停时 indicator 消失，resume 后只在 live run 中恢复。
7. final answer 在 Timeline 外，收起后继续完整可读。
8. Timeline 与 ToolCall 两层鼠标/键盘操作不产生网络 command、run 或 tool result。
9. Thread 切换、reload、history branch 与 regenerate；历史不留下“正在……”状态。
10. `custom` 先到/`values.ui` 后到以及只从 `values.ui` hydration 都只显示一个 marker。
11. 一个和超过五个 steps、长内容与窄 viewport。

### 12.6 真实 Tauri 验收

实现完成后至少做两个有界场景：

- 一个真实 Provider 只读工具：观察 server 起点、`正在思考 → 正在运行工具 → 正在继续处理 → 消失`、真实 tool name/result、最终 boundary、稳定用时和 history 恢复。
- 一个真实待审批写工具选择“拒绝”：确认暂停期间没有脉冲 Thinking Indicator、唯一 Approval Card、inline 动作数为零、response 只提交一次、Provider 侧零 mutation，且最终用时包含等待。

如果安全环境允许可再验证一次 `once`，但 UI 接入完成不以真实写入成功为前提。该 smoke 证明 Desktop WebView → Agent → MCP Provider 的显示线路；它不替代 RFEM 八工具、installer、clean-machine 或 production durability 验收。

### 12.7 实施阶段命令

Agent Server：

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent/test_turn_activity_middleware.py
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

Desktop：

```powershell
cd apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
pnpm run test:compatibility:approval
```

文档与仓库：

```powershell
cd ..\..
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
graphify update .
```

按仓库测试文档确认实际 script 名称；不存在的命令不能自行写成通过。focused 通过时仍要逐项记录未运行的 full、browser、Tauri、Provider 或 live gate。

### 12.8 完成判据

以下条件全部满足后，才可把本 Spec 对应能力写为已实现：

- Agent Server v1 activity/boundary state 经 checkpoint 与真实 adapter 恢复。
- 三个官方主 Element 已按 registry source 安装到正确目录。
- Timeline 本地 seam 有默认兼容测试和 source 注释。
- `MyAssistant.tsx` 仍是唯一 runtime/provider owner。
- 一条工具 turn 只有一个 outer Timeline，每个 tool part 只出现一次。
- final answer 位于可信 boundary 后并在折叠区外。
- completed 用时来自 server；active timer 只做只读插值。
- 当前操作只来自最后一条 live message 的 runtime status/parts；每条消息最多一个 Thinking Indicator，位置在 content 后且不受 Timeline 折叠影响，terminal history 为零。
- synthetic `AssistantLoadingState` 与 viewport `TypingIndicator` 的现有视觉均保留；三个 presentation 并存时最多一个承担 live status。
- requires-action 工具区域没有 action callback 或审批按钮。
- Approval Card 单项、多项、并行、retry、reload 测试通过。
- deterministic browser 与真实 Tauri 证据分开记录。
- 长期文档只写本轮实际通过的能力与限制。
- 工作区无错误位置 registry 文件、fixture 残留或非预期 diff。

## 13. 风险与控制

| 风险                                      | 控制                                                                        |
| ----------------------------------------- | --------------------------------------------------------------------------- |
| Message Timing 被误当 turn 用时           | 主 trigger 只读 server contract；辅助标签显式写“响应流式”                   |
| Thinking Indicator 被误当状态 authority   | 只从 live runtime status/parts 投影；不写回、不驱动执行                     |
| 状态标签虚构具体工作                      | 仅使用固定阶段文案和真实 toolName；更丰富文案需未来 typed server contract   |
| 三种 indicator 被误判为重复并删除         | 按 message content、message status row、sticky viewport 三个位置分别测试    |
| 多个动画造成重复无障碍播报                | Thinking Indicator 可见时独占 live status；其余视觉切为 decorative          |
| Timeline 收起时误隐藏当前操作             | Thinking Indicator 挂在 Timeline 外、message content 后；collapsed DOM 测试 |
| approval 暂停仍显示脉冲工作状态           | 严格 interrupt match 优先隐藏 indicator；Timeline/Card 显示静态等待         |
| Timeline 与 Tool Call/默认 parts 重复     | ProjectAssistantMessage 分区 + `renderStep`；每个 index 守恒测试            |
| boundary 缺失或损坏导致正文隐藏           | strict parser，任何不确定性整条 fail open                                   |
| marker 关联错误导致最终回答进入折叠       | server 保存 last tool AI ID；adapter 顺序集成测试                           |
| approval interrupt 前未保存 tool activity | middleware 位于 approval 后，利用 after hooks 反向顺序；checkpoint 测试     |
| `ToolCall` 把异常画成成功                 | 仅 running 和成功 complete 进入 ToolCall                                    |
| 两个审批入口                              | 项目 fallback 不挂 action callbacks；DOM 与提交次数 E2E                     |
| Timeline registry source 漂移             | 极窄可选 prop、默认兼容测试、上游 source 对比注释                           |
| 浏览器/server 时钟偏差                    | active 只称显示估算；异常差值隐藏数字；completed 只用 server elapsedMs      |
| 用户展开状态被 streaming 重置             | `userHasToggled` latch；只自动收起一次                                      |
| branch/retry 串用 activity                | terminal + user/message IDs 和稳定 UI ID；branch/regenerate tests           |
| `ui` state 持续增长                       | 每个有工具 turn 一个小 marker，随 Thread history 线性增长；不写 args/result |
| 大结果拖慢页面                            | disclosure 内懒挂载、最大高度、overflow；不建立第二份缓存                   |
| raw result 暴露秘密                       | owner 边界先行；UI 不补读、不记录、不持久化                                 |
| middleware/state schema 升级回归          | v1 version、optional state、官方 reducer、当前版本 compatibility tests      |
| hard kill 没有 terminal 时间              | 不伪造；保留 production persistence 限制                                    |

## 14. 部署与回退

上线顺序固定为 Agent Server 先、Desktop Frontend 后：旧 Frontend 会把未知 data renderer 视为空，不依赖 marker；新 Frontend 只有在 strict marker/state 存在时才启用 turn Timeline。

回退顺序：

1. 先从 `PROJECT_THREAD_COMPONENTS` 移除 `AssistantMessage` override，恢复默认消息 path。
2. 继续保留只读 `ToolFallback` override，保证 Approval Card 仍是唯一动作入口。
3. 再移除 Timeline/ToolCall presentation；Thinking Indicator 可以继续作为 message content 后的独立状态行。
4. 若连当前操作行也回退，只删除新增 Thinking Indicator adapter/source 与 shell 挂载点；synthetic `AssistantLoadingState`、viewport `TypingIndicator` 及其测试始终保留，不能留下空 running message。
5. Agent Server 的 optional v1 state/marker 可暂时保留；旧 UI 安全忽略。
6. 若最终移除 server middleware，历史 `ui` marker 仍由未知 data part 安全忽略，不需要 destructive checkpoint migration。

不得直接完整回退到当前默认 `ToolFallback`，否则会重新出现 inline approval。Server state 字段与 marker 不含 args、result、secret 或业务数据，回退不需要 Tauri、Provider、MCP 或 Business API migration。

## 15. 已定选择与后续讨论边界

本稿已经给出一条可实施的推荐线路：

- 采用 `ToolTimeline + ToolCall`，并接受 registry source 的单一 `renderStep/id` seam。
- 采用官方 `ThinkingIndicator` 作为最后一条运行中 assistant message 下方的当前操作状态行；它与 Timeline 同级、随消息滚动，只投影 live runtime 可证明的固定阶段。
- 保留 synthetic `AssistantLoadingState` 与 sticky viewport `TypingIndicator` 的现有视觉和位置；多种动画可以并存，但只允许一个可播报 live status。
- 采用 Agent Server `graph_wall_clock`，完成时间包含审批等待。
- 每个有工具 activity 只用一个 Timeline，最终回答位于 marker 之后。
- Approval Card 是唯一审批动作入口。
- `MessageTiming` 只作为可选实验性流式诊断。

如果后续决定不接受 Agent Server 改动，只能实现近似值：用 assistant-ui `metadata.timing.totalStreamTime` 显示“响应流式用时”，并保留当前 ToolGroup/ToolCall 展示。该方案不能声称得到截图中的 turn 总用时，也不能跨审批暂停、reload 和多个 AIMessage 保持同一值。

如果后续决定不接受 registry source seam，则保留“当前 ToolGroup + ToolCall/只读 fallback”。不能把 stock ToolTimeline 与当前 Message Parts 同时渲染，因为这会显示两份相同工具活动。

## 16. 本次取证与状态声明

本次修订已核对：

- 用户提供的 Codex 展开/折叠工具、底部当前操作状态和重复审批截图。
- 当前 `MyAssistant.tsx`、Thread GroupedParts/AssistantMessage slot、synthetic indicator、viewport TypingIndicator、ToolGroup、ToolFallback、ApprovalPresentation 与 approval parser。
- 当前 `@assistant-ui/react-langchain` converter、`uiStateKey`/Generative UI 合并、message join 与 client streaming timing source。
- 当前 Agent middleware factory、approval after_model interrupt、state schema、plugin discovery、ExecutionGate 与现有架构文档。
- 当前 Python 环境中 `push_ui_message`、`ui_message_reducer` 的实际签名和 state/custom 行为。
- assistant-ui Tool Call、Tool Timeline、Thinking Indicator、Message Timing、Thread、Tool UI、LangChain Runtime 与 Generative UI 官方页面。
- LangChain custom middleware execution order、persistence、interrupt 和 MCP 官方页面，以及 MCP Tools 规范。
- Tool Call、Tool Timeline、Thinking Indicator 与 Message Timing 的实时 registry/source 说明。

这份文档描述推荐实现，不证明新增 UI 或 Agent projection 已经存在。本轮没有安装 Element、修改运行代码或改变 Phase 6、Provider、RFEM、Business API、Tauri 与 production readiness 的既有证据边界。
