# 官方 assistant-ui Run Activity 与工具展示迁移设计

状态：待用户审阅，未实施。本文是临时设计记录，不证明组件已安装、运行已接通或任何 runtime 验收已通过。

日期：2026-10-09。范围：Desktop Frontend、Agent Server、documentation/testing。用户要求先头脑风暴完成 spec；本轮不安装产品依赖、不修改运行代码。用户已明确同意：删除自研展示，保留唯一 runtime，允许为官方 Run Activity 补齐最小数据适配和明确的运行／答案标记。

## 1. 目标与范围

聊天过程展示采用 assistant-ui 官方组件及官方公开 API：外层 `RunActivity`，内部官方 Chain of Thought 分组、Reasoning、Tool Group 与 Tool Fallback。删除当前同类自研展示、专用 Tool Call 展示以及其专属依赖和测试；将所有当前工具（包括知识库 `task`）统一呈现为官方通用工具 UI。

成功的界面是：运行时有简洁的状态和最新活动摘要；用户可随时展开查看按原顺序排列的过程；最终答案与需要用户处理的内容始终在折叠区外；完成、等待输入、取消、错误和未完成保持不同语义。

本次保留现有模型、工具、权限策略、审批提交、知识引用校验、附件、Todo、Composer、Thread List 和 Workspace 行为。不替换 Agent framework、不增加 runtime/provider、不创建 Next.js API route，也不调整 Tauri Core、Business API 或 MCP Provider 的职责。

“删除 Tool Call”指 `elements/tool-call.tsx` 等专用展示组件及其接线，绝不删除 assistant-ui/LangGraph 的 `tool-call` 消息类型、`toolCallId`、MCP tool contract 或实际工具执行。

## 2. 当前实现证据

以下均来自本轮读取的 source/configuration；历史 spec、记忆和架构描述只用于定位。

| 当前事实 | 证据与影响 |
| --- | --- |
| 唯一 runtime 已存在 | `apps/desktop/src/components/MyAssistant.tsx` 使用 `useStreamRuntime` 和 `AssistantRuntimeProvider`；继续在此 owner 下组合界面。 |
| 官方包和 registry 已配置 | 安装的 `@assistant-ui/react` 为 `0.15.22`、`@assistant-ui/react-langchain` 为 `0.0.33`；`components.json` 使用 `base-nova` 和官方 `@assistant-ui` registry。不重新 init 项目。 |
| “过程记录”外壳为本地实现 | `elements/chain-of-thought.aui.tsx` 定义 `processing/reply/paused/settled`、尾部文本推断、强制展开和自动收起；`thread.aui.tsx` 依赖这些逻辑。全部替换。 |
| 默认工具 renderer 被覆盖 | `MyAssistant.tsx` 的 `WORKSPACE_THREAD_COMPONENTS.ToolFallback` 指向 `WorkspaceToolCallPresentation`。该文件组合专用 `ToolCall`、自研异常披露和知识库子代理进度。删除此覆盖及其实现。 |
| 工具 UI 和知识引用职责可分离 | `KnowledgeCitationTextPart`、citation data UI、`knowledge-research-contract.ts` 独立校验最终答案。删除专用进度卡不要求删除引用功能。 |
| 旧过程组件仍残留 | `tool-timeline.tsx`、`reasoning-panel.aui.tsx`、`reasoning-panel.tsx` 已不是生产助手消息入口；当前引用主要来自专属测试。纳入删除清单。 |
| 官方文件不能仅按文件名判断 | 与本轮官方 registry 比较并忽略换行差异：`tool-group.aui.tsx` 内容一致；`tool-fallback.aui.tsx`、`reasoning.aui.tsx` 不一致。前者包含状态文案、结果和 approval 实现差异，后者存在 ref 写法差异。迁移应恢复核验后的官方来源。 |
| 架构文档存在过期主张 | Agent 架构仍称 `TurnActivityMiddleware` 已实现，但当前 Agent source、factory 和测试中没有该实现。不得把它当作可复用后端能力；实施时同步修正文档。 |

## 3. 官方来源与安装约束

本轮执行了用户提供的 `npx setup-agent https://setup.assistant-ui.com/lBsqESUEoiTk`，取到 Chain of Thought 安装指南；该 setup 当前为 `waiting`。本轮使用返回的官方技术指南进行设计，不启动或完成浏览器安装流程。

事实源：

- [Run Activity 文档](https://www.assistant-ui.com/elements/run-activity)：props 驱动的官方展示组件，不自动分类文本、不执行工具、不创建 runtime。
- [Chain of Thought 指南](https://www.assistant-ui.com/docs/guides/chain-of-thought)：新接线使用 `MessagePrimitive.GroupedParts`；LangGraph 的 `thinking/reasoning` blocks 可由官方 adapter 转换。
- [Tool Fallback](https://www.assistant-ui.com/elements/tool-fallback) 与 [Tool Group](https://www.assistant-ui.com/elements/tool-group)：使用 Runtime 版本，不换成另一个 props 驱动的 Static Tool Group。
- [官方 Run Activity source](https://github.com/assistant-ui/assistant-ui/blob/91a6ffa50ab65557378624990d4493d404e896a3/packages/ui/src/components/react/assistant-ui/elements/run-activity.tsx) 和 [官方完整接线示例](https://github.com/assistant-ui/assistant-ui/blob/91a6ffa50ab65557378624990d4493d404e896a3/apps/docs/components/demo/elements/run-activity.tsx)：核对的 upstream revision 为 `91a6ffa50ab65557378624990d4493d404e896a3`。
- [LangChain middleware 官方扩展点](https://docs.langchain.com/oss/python/langchain/middleware/custom)：补标记在现有 Agent 装配中使用 middleware hooks，不能另建 workflow/runtime。

官方网页给出的 Run Activity item 是 `@assistant-ui/elements-run-activity`，不是 `@assistant-ui/run-activity`。工具与 reasoning items 为 `@assistant-ui/tool-fallback`、`@assistant-ui/tool-group`、`@assistant-ui/reasoning`。

本轮 `https://r.assistant-ui.com/styles/base-nova/elements-run-activity.json` 返回 404；官方 GitHub source 和技术文档可以读取。实施时先重新核验该官方 item；若仍不可取，则从上述固定官方 revision 导入组件及其必要 dependency closure，保留官方文件名、行为和样式，并记录来源。此路径属于官方源码导入，不允许根据截图重写一个近似 Run Activity。

固定 revision 的 Run Activity 依赖 `collapsible-root.tsx` 和 `surfaces.tsx`；前者当前本地不存在。必须核对整条依赖链，不能只复制一个文件或盲目覆盖共享 `surfaces.tsx`。现有依赖可满足时直接复用；新增 dependency 必须能由官方源的真实 import 解释。

官方 source 与当前包的类型兼容性尚未通过执行验证。先检查 peer/types；仅在真实不兼容时更新所需官方包与 lock，不能默认升级整个前端或改写官方 source 来迁就旧测试。

## 4. 已选择的方案

| 方案 | 结果与代价 | 决定 |
| --- | --- | --- |
| **官方组件 + 现有 runtime + 最小权威标记** | 满足完整运行展示；需要 Agent 明确运行边界、文本归属和时间，以及 Frontend 对官方 props 的只读投影。 | 用户已选择。 |
| 只改前端 | 可以恢复官方工具和 reasoning UI；缺少标记时无法可靠形成完整 Run Activity，未分类内容只能留在外部。 | 不作为最终交付方案。 |
| 改用示例中的独立 external-store runtime | 会扩大 Thread、审批、附件、持久化和取消接线的改动范围。 | 不采用。 |

Chain of Thought 在此是内部官方分组方式，不再保留一个自研同名外层折叠。Run Activity 是唯一的整轮过程外壳，Tool Group 和 Reasoning 继续提供各自官方详情折叠。

## 5. 组件组合与界面行为

```text
MyAssistant.tsx：现有唯一 useStreamRuntime / AssistantRuntimeProvider
  Thread / AssistantMessageShell
    官方 RunActivity（每个明确的逻辑运行一个）
      entries：按原顺序的公共 commentary、reasoning 展示和工具历史
        官方 GroupedParts / groupPartByType
          ReasoningRoot / Trigger / Content / Text
          ToolGroupRoot / Trigger / Content
            官方 ToolFallback
      attention：需要关注的工具状态、未分类内容和现有恢复展示
      children：明确标记的最终答案，沿用现有 Text/citation renderer
  现有 ApprovalPresentation：在 viewport footer 中提交后端审批
```

1. `RunActivity` source 保持官方实现。只使用它实际声明的 `status`、`statusLabel`、`durationLabel`、`entries`、`open`、`onOpenChange`、`attention`、`children` 等公开 props；不传当前自研的 `phase`，不新增皮肤、隐藏状态或自定义折叠 API。
2. 按官方示例，每个稳定 run/message 实例的 `open` 初始为 `false`；流式增长、工具状态变化和结束均不覆盖用户选择。展开前调用官方 `useScrollLock`；不强制打开、不强制禁用、不在结束时自动收起，也不新增跨重载的折叠偏好存储。
3. 运行中，折叠行由 Run Activity 显示最新非空活动 label；label 取公共 commentary 的短摘要或真实 `toolName`，不生成模型猜测或自行挖掘工具参数。
4. 空活动只显示状态，不出现空的披露按钮。无 reasoning 的模型不显示空 Reasoning 面板，也不修改模型或 `reasoning_effort` 来制造思维链。
5. 分组使用官方 `GroupedParts` / `groupPartByType`；Reasoning 的 `streaming/active`、Tool Group 的 `count/active` 直接来自官方 group status 和 indices。Tool Group 采用官方 Thread 的 Runtime 组合；其 `ghost` 用法是官方展示选项，不实现新分组器或 Static `GroupedTool` 状态副本。
6. 正常工具直接使用官方 `<ToolFallback {...part} />`，保留真实 `args/argsText/result/status/isError/timing`。删除 `toDisplayText`、自研成功/异常文案及按工具名切换 UI 的分支；由官方组件处理参数和结果格式。
7. 保留官方 `part.toolUI ?? fallback` 优先级作为框架 extension point；本阶段不注册专用工具 renderer，也不预留空的 Tool Call 注册层。以后专用工具 UI 另立需求。
8. 叶子 part 通过官方 `MessagePrimitive.PartByIndex` 在原 message/part scope 中呈现。不能同时再渲染整条 `MessagePrimitive.Parts` 导致重复；相邻活动内部用官方 GroupedParts 渲染。attention 切开历史时仍保留同一个外层 Run Activity。
9. Tool Group 只合并连续的工具历史，commentary/reasoning 隔开时分成不同内部组。attention 不计入隐藏工具组，也不把跨 commentary 的工具重排到一起。
10. `text/reasoning/tool-call/data/file/image/indicator` 的现有有效叶子能力逐一核对；attachment、citation data UI 和未知部分不得因迁移而丢弃。未分类内容在外部显示，内部标记 data 不另生成可见 JSON 卡片。

## 6. 最小应用接线与运行标记

官方组件不提供 OpenDesign 的 LangGraph 分类协议。以下为明确获准的应用接线，不能称作官方内置能力。

### 6.1 权威来源

Agent Server 为每个逻辑运行生成稳定身份、源 user/message 关联、公共内容分类和可用时间。标记只含引用、分类与时间，不复制工具结果、文本、审批状态或 Agent transcript。状态仍以真实 graph/run/checkpoint 和官方消息状态为准。

传输使用现有标准 LangGraph `ui` state、`push_ui_message` / `ui_message_reducer`，转换为当前 `useStreamRuntime` 支持的 data part。新增应用标记名为 `run_activity`；它不是 assistant-ui 的保留字段，也不等于官方示例中的 `metadata.custom.activityPresentation`。选定这一条路径，不同时维护两套 metadata/UI 标记。

新的 typed contract 由 Agent Server 的权威 Python 类型定义并生成前端类型；Frontend 对外部 payload 做 runtime validation。本文只规定语义，不另手写一份完整 wire schema。

标记必须表达：schema version、逻辑运行 identity、当前分支的 user/message 关联、属于该运行的有序源 AI message ID、各源文本的 `commentary/answer/attention` 归属、已知 start 和 terminal 时间。工具使用原生 `toolCallId`；reasoning 保持官方 part 类型。任何无法明确定位的 mixed content 不强制归类。

源 AI message 的全部普通文本可采用同一明确归属；同一 source 中若需要不同文本归属，必须有可验证的稳定 block identity。当前 adapter 会丢掉文本 block 的 `id`，因此不能照搬官方示例的 `text:${part.id}` 映射。

### 6.2 使用现有 adapter，而非重写消息转换

本轮确认的 adapter 已通过官方 external message converter 合并连续 AI/Tool messages。Frontend 使用官方公开的 `getExternalStoreMessages` 获取 message/part 来源，用 source message identity 和原生 `toolCallId` 关联标记；只投影显示内容，不改消息列表、不复制 converter，也不访问 private symbol。

当前 `useStreamRuntime` 没有可供应用传入 `convertMessage` 的选项；不得在实施计划中虚构这个 API。`metadata.custom` 的合并是浅层覆盖，不能把每个源消息的一小段 annotation 直接写到同名字段后声称历史映射完整。

内部活动 entry 使用 source identity／稳定 block identity 或 tool ID 作 key；运行中的数组下标只允许作为官方 `PartByIndex` 当次渲染定位，不作持久 identity。同一源消息的公共文本和 reasoning 可作为一个稳定活动段由官方分组呈现；不能为追求逐 token entry 发明第二个 transcript。

在 focused 接线测试中先证明：多条 AI/Tool 的 source association、空块归一化、重复内容、live → checkpoint/history、interrupt/resume 和编辑分支均保持 identity。不能证明关联的 part 留在 attention；若当前公开 API 无法满足整个运行的稳定投影，则这是实施阻碍，不能静默改成私有 patch 或第二 runtime。

### 6.3 分类时点和最终答案

- 有明确的公共 commentary/channel 信息时直接使用该信息。模型暴露的 reasoning 只沿用官方 adapter 已提供的可显示 reasoning parts；不读取或重建 Provider 未公开的隐藏推理。
- 现有 Agent 没有独立公共 commentary channel。可在官方 `after_model` 等确定边界确认带工具的 AI 文本属于过程；不要在 token 尚未构成完整响应时预测未来 tool call。
- 只有正常 Agent terminal boundary、必要的知识引用校验和内容修正完成后，才明确标记最终 AI message 的答案。需要验证 middleware 的实际执行顺序，不能在引用校验改写答案之前冻结标记。
- 没有明确标记的流式文本先在外部呈现；获得权威 commentary 分类后可进入历史。真正的最终答案从流式到完成一直在外部。不会通过“最后一段文本”“标点”“工具已返回”或“停止 streaming”猜测最终答案。
- 不强求每条过程文字在首个 token 到达时就折叠；现有模型没有提前分类能力时，以明确标记为准。这是已选接线方案的产品边界，不用自研猜测补齐。

### 6.4 运行边界、恢复与时间

逻辑运行从 user turn 开始；多次工具循环属于同一个运行。对明确的 pending interrupt 提交决定后沿用该逻辑运行；不能把一次 resume 的新 transport run ID 当作新的用户轮次。编辑、重新生成和新用户输入按真实 graph/checkpoint 分支形成独立运行，不能仅以最后一个 HumanMessage ID 合并所有尝试。

开始时间在 Agent 的运行开始边界记录。耗时定义为从开始到已确认 terminal 的墙钟时间，包含审批等待；只有 terminal 时间已知时才冻结时长。不能把 SDK 的某条 AI `totalStreamTime` 宣称为整轮耗时，除非已验证其 scope。

暂停时保留 start 和身份，不产生成功 end；正常结束、真实取消和真实失败分别记录可确认的 terminal。若异常退出或取消没有持久 terminal 证据，重载后保持未完成且不显示虚构耗时。实时计时使用官方现有 elapsed utility 和 server start，重载不以组件 mount 时间重算历史耗时。

重复事件使用稳定 UI message ID/revision 语义更新现有标记，不追加重复活动。接线只接受当前 Thread/分支及源消息匹配的数据；数据缺失、版本不支持或身份矛盾时保留内容并降级为未分类展示，不让展示失败影响审批和发送。

## 7. 状态、审批与知识引用

### 7.1 Run Activity 状态

遵循官方示例的 runtime status 映射，不添加第二套前端状态机：

| 权威状态 | 官方 RunActivity status | 本地可提供的 statusLabel |
| --- | --- | --- |
| `running` | `running` | 正在处理 |
| `requires-action` | `requires-action` | 等待输入 |
| 正常 `complete` | `complete` | 已完成；已知时长时可用“已处理” |
| `incomplete` / `cancelled` | `cancelled` | 已停止 |
| `incomplete` / `error` | `error` | 运行失败 |
| 其他 incomplete 或缺少 terminal 证据 | `incomplete` | 尚未完成 |

`statusLabel` 是官方明确交给应用的本地化入口。Tool Fallback、Tool Group 和 Reasoning 保留核验后官方 source 的默认文案与格式；本轮不为汉化内部文案 fork 官方组件。

### 7.2 审批和错误不藏进历史

审批提交继续由现有 `ApprovalPresentation` 和 `useLangChainRespond` / `useLangChainRespondAll` 独占。它使用现有官方 `ApprovalCard`，不是被删除的专用 Tool Call 展示，也不因迁移复制到 Run Activity 内再提交一次。

需要关注的 tool part（requires-action、incomplete、isError、用户审批或 interrupt）放到 attention；自动批准且正常执行的工具可留在 history。已呈现的决定／异常保持外部位置，重载由持久标记和真实 runtime 数据恢复，不能仅靠本地 mounted Set 保存事实。

恢复官方完整 Tool Fallback 后，必须验证当前 LangGraph pending status 的 `reason`。官方新版对无 payload 的 `reason="interrupt"` 不提供通用按钮，但 `reason="tool-calls"` 可以调用 `addResult`；不能把后端 action-bound approval 伪装成前端 human tool。

对于被现有后端审批 owner 接管的 pending part，如果完整 Tool Fallback 会额外暴露通用 Allow/Deny，使用其官方 `Root/Trigger/Content/Error/Args/Result` 子组件做只读组合，省略 `Approval`，接线留在现有 Thread 消息组合处。没有自研 trigger、label、结果格式或专属工具卡。这是必要的官方 composition，不改写 registry source，也不改变 part status 或 callbacks。普通、错误和取消工具继续尽可能用完整官方 fallback。

验收必须证明：同一决定只有一套可操作按钮，提交一次产生一次有效 resume；过期、重复、错误 Thread 和失败提交保持现有安全处理。错误详情沿用各 owner 的安全 boundary representation，不能借迁移新增 raw path、secret 或底层 payload 展示。

### 7.3 知识库 task 统一使用通用工具 UI

删除知识库 task 的专用进度、阶段和 child-step 卡片，以及仅为这些卡片读取子代理的接线。`task` 像其他工具一样显示官方参数与真实结果，不改后端的知识研究、结果 schema 或工具返回。

最终知识答案继续使用 `KnowledgeCitationTextPart`、citation data UI 和现有 evidence gate。commentary 使用官方 Markdown renderer，避免把过程误当作待校验的知识结论；明确的 answer 才走现有 citation Text renderer。删除进度展示不删除引用入口，也不以原始 task JSON 绕过最终答案校验。

## 8. 删除、替换与保留清单

实施前再次查引用；删除范围包括 source、专属 tests/mocks、CSS selectors、imports、exports 和长期文档中的旧入口。不要按文件名 substring 批量删除 runtime contract。

| 路径（相对仓库根） | 动作 |
| --- | --- |
| `apps/desktop/src/components/assistant-ui/elements/chain-of-thought.aui.tsx` | 删除自研外壳、阶段和文本推断；不建立新的同名外壳。 |
| `apps/desktop/src/components/assistant-ui/elements/tool-call.tsx` | 删除专用 Tool Call 组件。 |
| `apps/desktop/src/components/chat/tool-call-presentation.tsx` | 删除覆盖、格式转换、异常披露和专用知识 task 分支。 |
| `apps/desktop/src/components/chat/knowledge-subagent-presentation.tsx` | 删除本阶段专用工具进度 UI。 |
| `apps/desktop/src/lib/agent-server/knowledge-subagent-discovery.ts` | 确认仍仅供上述 UI 使用后删除；保留框架本身的 subagent 能力。 |
| `apps/desktop/src/components/assistant-ui/elements/tool-timeline.tsx` | 删除旧 timeline 与本地 renderStep seam。 |
| `apps/desktop/src/components/assistant-ui/elements/reasoning-panel.aui.tsx`、`reasoning-panel.tsx` | 删除旧 Static 展示及 adapter；保留官方 Runtime Reasoning。 |
| 上述组件的就近专属 unit tests，以及只供它们使用的 helper | 删除旧实现测试；由新组合和接线行为测试覆盖本次需求。 |
| `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx` | 移除旧分组/phase 接线，组合 Run Activity 与官方叶子；保留 unrelated Composer 和消息功能。 |
| `apps/desktop/src/components/MyAssistant.tsx` | 移除 WorkspaceToolCallPresentation import 和 ToolFallback 覆盖；仍为唯一 runtime owner。 |
| `tool-fallback.aui.tsx`、`tool-group.aui.tsx`、`reasoning.aui.tsx` | 核验／恢复官方 Runtime source，不为了旧测试修改官方行为。 |
| `run-activity.tsx` 及缺少的官方必要依赖 | 由官方 registry 或固定 upstream revision 导入。 |
| Agent middleware/factory、typed presentation contract 与 generated consumer | 只增加第 6 节所需标记，复用当前 official extension points。不恢复已删除的旧 TurnActivity 体系。 |
| `approval-presentation.tsx`、approval contracts、knowledge citation components/contracts、MyAssistant runtime、附件/Todo | 保留现有职责；只允许本次必要接线和回归测试。 |

不删除整个 `utils/task.ts` 或共享 `surfaces.tsx`；它们还有其他官方组件消费者。未被本次替换造成的无关 dead code 不扩大清理范围。

## 9. 测试与可观察验收

先执行 focused checks 证明 source association 和运行标记，再组合官方 UI；这是一份验收要求，不是已经执行的测试结果。

| 场景 | 必须观察到的结果 |
| --- | --- |
| reasoning → commentary → 两个工具 → reasoning → 最终答案 | 一个外层 Run Activity，内部顺序正确；连续工具进入官方 Tool Group；最终答案一直可见。 |
| 纯文本、没有 reasoning、空运行、缺少标记的旧会话 | 无空折叠或崩溃，不隐藏未分类内容，不为旧历史编造 duration/完成状态。 |
| 流式 commentary 之后出现工具 | 只按服务端明确标记归类；不使用尾部猜测，文字无丢失、复制或跨源串组。 |
| 用户运行中展开／收起，再到新工具和完成 | 用户选择保留；键盘 Enter/Space 生效，无强制锁定、焦点丢失或视口跳动。 |
| 多 AI/Tool source、空文本块、重复文字、多 final blocks | source identity 与分组不依赖归一化数组位置；每个叶子恰好呈现一次。 |
| pending 审批、批量审批、拒绝、重复点击、提交失败 | 决定始终可见；不新增 Tool Fallback 通用按钮路径；保持一次有效 resume 和现有重试处理。 |
| 取消、错误、stream 断开、缺失 terminal | 不显示成功完成；已知 terminal duration 冻结，未知时长不补造。 |
| interrupt/resume、重载、历史 hydration、Thread 切换 | 当前运行身份与原顺序可恢复；不遗留另一 Thread 的状态／timer；旧时间不从 mount 重算。 |
| 编辑／重新生成分支 | 不与之前的逻辑运行混合，无复用历史结束时间或 attention 决定。 |
| knowledge task 成功、无证据、失败／停止、坏 citation payload | task 用通用 fallback；最终引用仍经原 evidence gate，正确链接和拒绝结论行为保留。 |
| 长 args/result、浅／深主题、标准／窄／宽窗口 | 官方布局可读，正常滚动；按仓库要求记录 console、交互和同状态截图。 |

复用并更新现有 `tests/e2e/tool-activity.spec.ts`、`approval-presentation.spec.ts` 和 `knowledge-subagent.spec.ts`。后者改为验证通用 task 与最终引用，不保留旧专用卡片断言。Agent 的 `test_chain_of_thought_fixture.py` 和 deterministic fixture 同步产生真实设计的标记，不用 fixture 成功替代 production 接线证明。

实施后的 Desktop 必需门禁在 `apps/desktop` 运行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
```

Agent 在其独立 workspace 运行 focused contract/middleware tests，随后作用域门禁：

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

新增生成 contract 必须有生成一致性检查；沿用项目已有 Python → TypeScript 生成模式，不新增通用 schema 框架。

最终还需真实 LangGraph 流式/恢复样本和 Windows Tauri WebView 中的展开、审批、停止、重载、主题与窄窗口检查。浏览器 fixture、build 和 native UI 分开报告；不把它们外推为 RFEM/Rhino 或 production persistence 验收。

## 10. 文档与完成定义

实施时更新最近的长期事实源：Desktop `frontend-engineering.md`、`design-system.md` 和 `architecture.md`，Agent `docs/architecture.md`，以及根 `docs/status.md`、`docs/development/testing.md`、`docs/CHANGELOG.md` 中被实际改变的内容。删除旧“过程阶段/锁定”、Static Reasoning 和不存在的 TurnActivity 实现主张；历史测试结果保留其日期和证据边界，不改写成新实现通过。

文档变化在根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1`、治理要求的 `scripts/tests/check-docs.ps1` 和受影响路径的 `git diff --check`。代码改变后再运行 `graphify update .`；本轮只写 spec，不更新代码知识图谱。

完成必须同时满足：

1. 上述自研展示和专属 Tool Call source/接线已实际删除，没有平行旧入口或占位注册层。
2. 新展示 source 来自可核验的官方 item/revision；应用只经公开 API 提供内容、分类、状态、时间和审批接线。
3. 唯一 runtime、Agent state owner、审批、引用和工具执行边界得到回归证据；第 9 节行为已验证或逐项明确记录外部验证限制。
4. 当前 source association、registry 下载或类型兼容性的真实失败已解决，或明确阻止对应完成主张；不以手写相似组件、private patch 或放宽断言掩盖。
5. 长期文档与实际实现一致，final diff 仅含本次相关文件，无 unrelated stage/format/commit。

本 spec 审阅通过后才进入实施计划。用户目前只确认最小接线范围，没有授权本轮修改运行代码；不将这一确认视作已批准未呈现的实现计划。

## 11. 本轮文档验证记录

`pwsh -NoProfile -File scripts/check-docs.ps1` 实际执行通过；仅提示现有 status/testing 文档较长。未执行应用 typecheck、Jest、build、E2E 或 native 验收，因为本轮没有运行代码变更。

`pwsh -NoProfile -File scripts/tests/check-docs.ps1` 实际失败：`Valid fixture exit code. Expected '0', got '1'.` 进一步使用该测试原有的 `New-ValidFixture` 在仓库外生成独立基线，复现检查器因缺少 ADR 0014、0015、0016 文档及导航而退出 1；该 fixture 不包含本次新 spec。检查器自测 fixture 与当前必需文档列表不同步，本轮不扩大范围修改它，不声称所有文档检查均通过。
