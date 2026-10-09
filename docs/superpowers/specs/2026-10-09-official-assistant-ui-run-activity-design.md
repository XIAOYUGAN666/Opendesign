# 官方运行过程展示与 Deep Agents 通用子智能体 UI 迁移设计

状态：修订稿，待用户审阅，未实施。日期：2026-10-09。本文把本轮要求合并进正文并替换上一版相关决定；不证明组件已安装、子会话已接通或 runtime 验收已通过。

范围：Desktop Frontend、Agent Server、documentation/testing。用户已允许最小接线：删除自研展示，保留唯一 runtime，补齐明确的运行／答案标记。本轮只读取项目、核对官方资料与源码、修订 spec；不安装产品依赖、不修改或删除运行代码、不生成图片或原型、不进入实施计划执行。

## 1. 产品目标与职责

主过程以官方 `RunActivity` 为唯一整轮容器；内部用官方 Runtime Reasoning 展示真实公开推理，Runtime Tool Group 组织连续普通工具，Runtime Tool Fallback 展示普通工具，Runtime Task Group / Task Card 展示实际子智能体委派和子会话。最终回答、待审批和需要处理的异常在折叠区外。

子智能体另有独立状态概览，过程收起时仍可查看实际子执行；详情位于对应委派的 Task Card。两者读取同一官方 runtime 数据。新增采用标准 Deep Agents `task` 委派的子智能体，不要求前端增加按名称判断的通信分支、进度契约或专用卡片。

“删除自研路线”只删除被官方能力替代的展示、发现适配和推断，不删除鉴权、实际工具执行、业务校验、审批恢复与必要应用组合。删除专用 Tool Call 展示，不删除 `tool-call` 类型、`toolCallId`、标准 `task` 或 MCP contract。

不再组合另一套完整 Chain of Thought 外壳。允许 `MessagePrimitive.GroupedParts`、`groupPartByType` 和公开 custom `groupBy`；官方源码里的 `group-chainOfThought` 等内部名称无需机械删除。禁止的是重复的展示体系。

保留唯一根 `useStreamRuntime` / `AssistantRuntimeProvider`，现有 LangGraph Agent Server、模型和工具执行所有权。附件、Todo、Composer、Thread List、Workspace、产物区域不扩大改造；不新增 runtime、Next API route、全局任务服务或轮询。Tauri Core、Business API 和 MCP Provider 的职责不转移。

## 2. 当前实现与证据边界

以下来自本轮实际 source、引用、configuration 和安装类型；旧 spec、历史运行总结和架构描述仅作定位。

| 已观察事实 | owning source／影响 |
| --- | --- |
| 唯一 runtime 已存在 | `apps/desktop/src/components/MyAssistant.tsx`；沿用当前 Thread/list/Workspace 接线。 |
| 专用展示覆盖 | `WORKSPACE_THREAD_COMPONENTS.ToolFallback = WorkspaceToolCallPresentation`，并注册 `Text: KnowledgeCitationTextPart`、`ViewportFooterInteraction: ApprovalPresentation`。 |
| 自研过程外壳 | `elements/chain-of-thought.aui.tsx` 的阶段、尾部文本推断、强制展开与结束折叠，经 `thread.aui.tsx` 使用。 |
| 专用子智能体路线 | `tool-call-presentation.tsx` 识别知识 task，调用官方 discovery/scoped hooks 后推导检索阶段、childSteps、耗时；`findKnowledgeSubagent` 限定名称及根 parentId。并非另建独立 stream 的证据。 |
| 本地 Thread 尚无任务槽 | `elements/thread.aui.tsx` 的 `ThreadComponents` 不含 `TaskGroup`；现有 AssistantMessage 没有任务组分派。仅添加 prop 无法生效。 |
| 安装包已有原生子会话 | `react-langchain/src/useSubagentTranscripts.ts` 和 `attachSubagentTranscripts.ts` 按 toolCallId 挂接 messages、递归转换；core 派生 thread.tasks。这不是产品接通验收。 |
| 后端采用官方委派 | `app/agent/composition.py` 调用 create_deep_agent；factory 返回 CompiledSubAgent；知识 child 为 create_agent，经 PrivateVisualRunnable 保留可检查 wrapped graph 和私有视觉缓存清理。不能删除该业务保护 wrapper。 |
| 现有流式测试覆盖有限 | `tests/agent/test_subagent_stream.py` 用另一个 dictionary researcher 检查 root task/namespaced messages；读取不等于执行，也不证明 production compiled child 的流式、历史恢复或 UI 挂接。 |
| 当前委派数量受业务限制 | middleware factory 的 `_MAX_SUBAGENT_DELEGATIONS_PER_RUN = 1`，system prompt 同样要求每轮一次。并发 UI 验收需标准委派 fixture；不能顺手放宽生产策略。 |
| 根审批与 child 审批不同 | ApprovalPresentation 单次 respond 固定 `namespace: []`；`app/security/approval_resume.py` 的 _one_response 拒绝非空 namespace。不能外推为任意嵌套审批已支持。 |
| 知识文件兼有业务职责 | Text part 有待校验门禁；parent KnowledgeCitationsMiddleware 校验真实 evidence ledger；child 校验检索来源并移除 reasoning/encrypted blocks。按职责审查，不能整批删除。 |
| 残留组件／过期文档 | timeline、reasoning-panel 当前主要由专属测试引用；Agent 架构声称已实现 TurnActivityMiddleware，但当前 source/factory 未发现实现。实施时修正，不能复用不存在的能力。 |

在相关 chat、agent-server client 和 Agent source 检索中，未发现应用自建的子会话 namespace parser、专属 SSE/WebSocket 转发、消息累计器或子会话轮询。thread-item-loader 的动画 timer、权限 Store namespace、SDK 内部 discovery/projection 不是删除对象；实施仍按实际引用复核。

## 3. 官方来源、发布状态与版本门禁

本轮逐项读取官方 [Run Activity](https://www.assistant-ui.com/elements/run-activity)、[Reasoning](https://www.assistant-ui.com/elements/reasoning)、[Tool Group](https://www.assistant-ui.com/elements/tool-group)、[Tool Fallback](https://www.assistant-ui.com/elements/tool-fallback)、[Subagent List](https://www.assistant-ui.com/elements/subagent-list)、[Task Card](https://www.assistant-ui.com/elements/task-card)、[Agent Status](https://www.assistant-ui.com/elements/agent-status)、[LangChain discovery](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-discovery)、[scoped views](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-views)、[Multi-Agent UI](https://www.assistant-ui.com/docs/tools/multi-agent)、[Message primitives](https://www.assistant-ui.com/docs/api-reference/primitives/message)、Deep Agents [subagent streaming](https://docs.langchain.com/oss/python/deepagents/frontend/subagent-streaming) 和 [HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)。网页示例不是 OpenDesign 接通保证。

本轮固定 upstream revision 为 `d90bf230a319eb6ea285d98cda60eaad61428e8a`。核对 [registry 定义](https://github.com/assistant-ui/assistant-ui/blob/d90bf230a319eb6ea285d98cda60eaad61428e8a/apps/registry/src/registry.ts)、[RunActivity](https://github.com/assistant-ui/assistant-ui/blob/d90bf230a319eb6ea285d98cda60eaad61428e8a/packages/ui/src/components/react/assistant-ui/elements/run-activity.tsx)、[Runtime TaskCard](https://github.com/assistant-ui/assistant-ui/blob/d90bf230a319eb6ea285d98cda60eaad61428e8a/packages/ui/src/components/react/assistant-ui/elements/task-card.aui.tsx)、[Runtime TaskTray](https://github.com/assistant-ui/assistant-ui/blob/d90bf230a319eb6ea285d98cda60eaad61428e8a/packages/ui/src/components/react/assistant-ui/elements/agent-status.aui.tsx)、[SubagentList](https://github.com/assistant-ui/assistant-ui/blob/d90bf230a319eb6ea285d98cda60eaad61428e8a/packages/ui/src/components/react/assistant-ui/elements/subagent-list.tsx) 和 [GroupedParts](https://github.com/assistant-ui/assistant-ui/blob/d90bf230a319eb6ea285d98cda60eaad61428e8a/packages/core/src/react/primitives/message/MessageGroupedParts.tsx)。不把 main 的能力当成本地能力。

| 证据层 | 本轮核实／实施影响 |
| --- | --- |
| 当前网页 | RunActivity 是 props 展示；TaskCard/TaskTray 有 bound 版本；SubagentList 的 Runtime 示例仍映射到同一 props-only 组件。 |
| HTTP registry | `styles/base-nova/elements-run-activity.json`、`base/elements-run-activity.json` 均 404；`styles/base-nova/task-card.json`、`agent-status.json` 和 `base/elements-subagent-list.json` 可取。错误的 `styles/base-nova/subagent-list.json` 404 不代表正确 item 不存在。 |
| registry 要求 | Runtime TaskCard、AgentStatus、tool-fallback、tool-group、reasoning、task utility 要求 `@assistant-ui/react@^0.15.25`。 |
| npm 发布包 | react 0.15.25 的 metadata、tarball 与公开 d.ts/source 可取，导出 TaskState、groupPartByType、getExternalStoreMessages 等所需能力；依赖 core ^0.3.24、store ^0.3.17。adapter 0.0.33 semver 范围允许这些版本，但单实例解析和整体类型编译仍待验证。 |
| 本地 configuration/lock/安装 | react 0.15.22、core 0.3.21、react-langchain 0.0.33、LangChain React 1.0.32／SDK 1.9.31；Python Deep Agents 0.7.18、LangGraph 1.2.11。已有 base-nova/官方 registry，不重新 init。 |
| 发布文件 exports | task-card.json import 的 formatUnknownValue、offersInterruptAction 在所取 tool-fallback.json 的底部 export 列表中存在；不能只凭声明处没有 export 关键字判为缺失。整条依赖的版本/类型兼容尚需执行验证。 |

正确 items：Run Activity 为 `@assistant-ui/elements-run-activity`；bound TaskCard/AgentStatus 为 `@assistant-ui/task-card`、`@assistant-ui/agent-status`；SubagentList 为 `@assistant-ui/elements-subagent-list`。Reasoning/普通工具用 Runtime items，不换成 Static step-panel 或 props-driven parallel-tools。

若实施时 Run Activity 仍不可取，从固定官方 revision 导入完整 import closure，记录来源与差异，不据截图重写、不只复制单文件。已核对的直接／递归依赖：

| 来源入口 | 必须一起核对的依赖 |
| --- | --- |
| RunActivity | collapsible-root → @base-ui/react/collapsible；surfaces → utils/useIsomorphicLayoutEffect；cn、React、lucide-react。 |
| Runtime TaskCard/TaskGroup | 官方 task-card.tsx、utils/task.ts、MarkdownText、同 revision 的 tool-fallback（含上述 exports）、surfaces；fallback 的 Button/Textarea、collapsible-root 与真实包链。 |
| Runtime TaskTray/AgentStatus | agent-status.tsx、TaskStateIcon、task utility、surfaces、官方 Popover 及真实包链。 |
| Reasoning/ToolGroup/Markdown | 同 revision 的 reasoning base、timing/scroll utilities、Markdown 官方 renderer/包链；按实际 import/registry 展开，本表不取代完整审计。 |

共享 surfaces、Popover、Markdown/UI primitives 不盲目覆盖。必要升级限定官方相关包与 lock，避免 react/core/store 多实例；固定源码仍须核对发布类型、全 imports 并编译。目前只记录，不安装。Windows CLI 按 Desktop AGENTS 检查落盘路径归位，不改 alias。

上一轮指定的 `npx setup-agent https://setup.assistant-ui.com/lBsqESUEoiTk` 已取到 Chain of Thought 指南；它作为官方分组背景，不决定第二套展示或本次安装范围。

## 4. 独立概览：可行性、取舍与范围

### 4.1 SubagentList 的实际限制

SubagentItem 只有 `name/model`；公开参数是 `agents/completedCount/progress/showSummary/summaryAgent/className` 和 div props，没有逐项 status、稳定 item ID、selectedId、onSelect 或定位详情 API。

源码用 `index < completedCount` 标记完成，以 `agent.name` 作 React key。A、B 并发且 B 先结束，completedCount=1 会标错 A；同名调用还有重复 key。其余项统一 spinner，无法区分运行、等待、失败、取消；summary 也是 spinner。progress 缺失位置回落 0，不能当成真实进度；不捏造模型或百分比。

当前组件不能正确满足本次并发实例概览。禁止通过完成项重排、名称拼接、数组位置、DOM/className、fork 或 timer/progress 通道补齐。官方 `render: () => null` 示例把视觉所有权交给列表；这里详情属于 TaskCard，不照搬隐藏委派，也清除旧专用 renderer 的抢占。

### 4.2 推荐，待用户审阅

| 官方方案 | 匹配与交互差异 | 取舍 |
| --- | --- | --- |
| SubagentList | 常驻列表，但上述状态／乱序／同名／未知进度限制不满足需求。 | 不作为已批准方案，保留具体不适用原因。 |
| Runtime TaskTray | 订阅 `s.thread.tasks`；按钮打开弹出列表，逐项真实状态、label/meta、可用耗时、嵌套缩进，四项分页；全部结束仍有入口。 | **推荐，待审阅**；按钮＋弹出列表，不能称为常驻列表。 |
| Runtime AgentStatus | 同一数据的聚合胶囊；无逐项列表，全部停止运行／等待后消失。 | 不能单独满足概览，不再增加重复摘要。 |

TaskTray bound 只有 className，没有 task filter 或选择／跳转 props。本次不强制点击定位。其总数包含嵌套任务，不能称为根委派数；取消项行内为 cancelled，但聚合 done 只是已结束数量，不代表全成功。官方 taskStateOf 把非取消 incomplete 映射 failed，这是 UI 映射，不是额外业务结论。

推荐放在现有对话工作区、RunActivity 折叠区外，复用最小 footer/status 组合位置，标明“当前对话任务”；不建新页、固定宽度或左右面板。此取舍尚未因本文而获批，其他设计继续完成。

### 4.3 Scope 与实例身份

| 范围 | 实际覆盖／本次限制 |
| --- | --- |
| 后端配置的类型 | factory 的可调用定义，不是实际执行列表。 |
| 当前逻辑运行 | logicalRunId 所属 root source/toolCallId 及递归 child；RunActivity 详情按此归属。 |
| 当前 Thread／所选分支 | thread.tasks 从当前 runtime 消息里所有带 messages 的调用派生，含历史、空数组及嵌套，按文档顺序；TaskTray 用此范围。 |
| 官方 discovery | 当前 stream 的 cheap snapshot maps，key 为 namespace；历史可由 checkpoint seed 恢复。不是 transcript，也不是跨 Thread 服务。 |
| 跨 Thread 全部后台执行 | 当前数据不能保证覆盖，不在本次范围，不建全局聚合、独立连接或轮询。 |

同类型并发按不同 toolCallId 区分。嵌套 payload 可能重复 tool ID，官方 `aui.thread.task({id})` 取文档顺序首个匹配；关联还需 thread/branch、所属 message 和父委派链／官方 scope，不能用全局裸 ID 或显示名。namespace 交给官方处理，不自行解析；下标仅作当前渲染／官方 index selector，不作持久身份。

## 5. 官方数据路线与实际组合

### 5.1 唯一根 Runtime 和原生 transcript

```text
Agent Server：create_deep_agent → 标准 task → child graph
  现有 LangGraph SDK/HTTP：root messages、subgraph streaming、checkpoint/ui
    MyAssistant：唯一 useStreamRuntime / AssistantRuntimeProvider
      discovery hooks：存在、scope、生命周期，非完整 transcript
      adapter：task.toolCallId → ToolCallMessagePart.messages
      core：thread.tasks → 独立概览（推荐 TaskTray，待审阅）
      原消息的最小展示投影 → 官方 RunActivity
        entries.content：原 message/part scope 的 GroupedParts
          group-reasoning → 官方 Reasoning 公开组合
          group-tool → Runtime ToolGroup → ToolFallback
          group-task → Runtime TaskGroup → TaskCard → 只读子会话
        attention：审批／持续异常／临时未分类，各一次
        children：明确 final，经适用业务校验
```

useLangChainSubagents/useLangChainSubgraphs 用于发现；额外只读检查可用同一 useLangChainStream 的 `useMessages(stream, target)` / `useToolCalls(stream, target)`，target 为真实 snapshot。TaskCard 消费已转换 part.messages，不再重复拉取、转换或累计。provider 外 stream 可 undefined，须在正确 scope 使用。

安装 adapter 已有 toolCallId 关联、递归与历史 seed；transcript 上限 16 层，core task walk 上限 32。必须用实际 backend/config 证明 subgraph 流可见、compiled child 可检查、snapshot/root call 匹配、checkpoint/history 恢复，不能仅改 import。子结果返给父模型仍由 Deep Agents 负责，前端不拼 prompt。

禁止 child 各建 useStream、另开连接，复制 namespace parser/projection、平铺 child 到根消息或新建生命周期协议。标准 task 默认识别正常保留；业务名称只出现在自身检索／校验职责。

### 5.2 RunActivity 参数与 GroupedParts 内容限定

RunActivityProps 为 `status/statusLabel/durationLabel?/entries/open/onOpenChange/attention?/children?/className?`；Entry 为 `{id, kind: "commentary" | "tool", label, content}`。Reasoning 放进 commentary-kind entry 的 content 是展示映射，原始 reasoning 不变、不伪造工具／计入普通工具数；无内容不显示空 panel。同 source 混合 entry 可用 commentary-kind 外层，内层真实类型/计数仍由官方组件负责。

按权威 source 关联构造有序 entry，保留原 runtime message/part 对象；同一 source 活动子集可含 Reasoning/commentary/tools，不跨 source 合并。answer、attention、未分类、内部标记明确排除，不构造复制文字或结果的虚拟消息。

**GroupedParts 没有 indices/slice 参数，JSX 位置不会自动限定内容。** 使用以下公开组合：

1. 在原 message scope 订阅 `s.message.parts`，依据已验证 source/tool identity 得到 entry 的当次成员集合及下标。groupBy 的成员判断使用同一来源关联函数，不假定不同订阅返回的对象引用相同；对象／下标仅作当次定位。合并 part 的多来源分类冲突则外部呈现，不拆文字猜测。
2. entry 的 custom `groupBy(part, context)` 对成员返回 `group-entry` 前缀＋官方工具/reasoning/task 路径；非成员返回 `group-omit`。run_activity data 也 omit，作为相邻边界，不计数。
3. renderer 对 group-omit 返回空 fragment，抑制整个子树；group-entry 返回 children；Reasoning/ToolGroup 使用真实 group/children；group-task 返回 `<TaskGroup group={part} />`，不另渲染同 task children/fallback。
4. groupPartByType 的官方分类处理普通/standalone 工具，再按官方 task-aware 条件分 task：tool-call、messages !== undefined、无 registered toolUI、无 ui:// MCP app。不同路径、reasoning、commentary、omit 均隔开邻接，不另写 adjacency/group tree 引擎。
5. 叶子 callback 已有官方 part scope：reasoning 用 Reasoning，text 用适用业务 Text，普通工具尊重注册 UI 后用 ToolFallback；source/file/image 等用核验后的官方叶子 renderer，按 enriched part 的实际 props 呈现。若需 PartByIndex，先从当次来源映射得到原下标，不在叶子内重新渲染全消息 Parts。隐藏 data 返回空 fragment；null 会触发注册 fallback，不能当隐藏。
6. 外部 answer/attention 在原 message scope 用 PartByIndex 定位。不得同时渲染整个 Parts 和同一批叶子；全界面各一次。多个 GroupedParts 会扫描各自完整 scope，本 recipe 明确过滤输出，实施验证长 transcript 的代价。

这是只读 props 投影和公开分组选择，不是 converter、消息存储或任务状态机。来源、group context、注册 toolUI、渲染唯一性的 focused 检查必须先通过；不用 private symbols，不修改真实消息状态。

### 5.3 TaskGroup 接入与内部 transcript 缺口

不能仅设置 Thread.components.TaskGroup。实施需在本地 typed slot 和实际 RunActivity AssistantMessage 的 groupBy/switch 都接入，以固定官方 Thread 的 task-aware composition 核对；无关 Composer 等保留。

`messages === undefined` 表示挂接缺失，保留 fallback／明确缺失信息，不制造 transcript；`messages: []` 表示已识别但当前空的 task，可以有卡片，无虚构 child。移除旧专用注册和 render-null；概览只重复短 label/state，完整详情/结果只在 TaskCard 一次。

Runtime TaskGroup 使用原 group indices、part client、四项分页；TaskCard 读取 native status/isError/args/timing/messages，不建 lifecycle 副本。ReadonlyThreadProvider 是官方显示 scope，不是后端连接；不添加未支持的发送/重试/停止。

**已核实限制：** 固定 source 的私有 NestedMessage 只为 Parts 配置 Text: MarkdownText 与递归 task/普通 fallback；当前 web Parts 默认无 reasoning/source/file renderer，这些内容会缺失。registered data/tool UI 可以继承 scope，主 Thread components、知识 Text gate、file/source 呈现不会自动继承。bound TaskCard 只有 part/className，TaskGroup 只有 group/className，没有 transcript components 或 lane override。

因此“子会话 reasoning、来源、文件和业务校验全部正确呈现”仍有官方接入缺口。实施前须找到并核验已发布官方 transcript 组合槽或上游公开能力；未解决不能宣称全部接通，也不能删除必要业务保护。禁止虚构 props、fork NestedMessage、注册专用 task UI 抢占 TaskGroup，或卡外复制完整 transcript。官方 props-only TaskCard base 可供经审阅的最小公开组合，但不能借机重建任务状态或替代官方 TaskGroup lane 引擎；本稿不自动批准扩大方案。

## 6. 最小 Run Activity 标记、身份与恢复

### 6.1 权威来源与传输

RunActivity 不自动识别完整运行或答案。以下是已获准的应用注释，不是官方自动能力，child 不另建协议。

| 身份 | 用途／owner |
| --- | --- |
| Thread ID | 后端会话；区别前端 list item ID，匹配官方 externalId。 |
| logicalRunId | 同一用户意图；复用 EffectiveRunContext，approval resume 延续。 |
| transport run ID | 每次 SDK/Server 尝试，resume 可变化，不代替逻辑 ID。 |
| branch/checkpoint | 官方 fork/retry/history 来源，防跨分支注释。 |
| source AI message ID | 转换前稳定 message identity，关联文本分类与运行。 |
| UI message ID | reducer 更新/去重 identity，不是 parent AI ID。 |
| toolCallId | 真实工具/task；结合 parent scope 区别嵌套重复 ID。 |
| child namespace | 官方 discovery/响应目标 scope，不按显示名推导或自行解析。 |

采用标准 LangGraph ui state，注释名 `run_activity`；权威 Python typed source 生成前端类型，外部 payload runtime validation。只含 version、必要引用、分类和已知 start/terminal/time，不复制文字、工具结果、审批决定、evidence 或 transcript。

同名注释有两种用途：每个逻辑运行一个无 parent 的 run summary record，每个 AI source 一个 parent-bound classification record；各有稳定 UI ID，同 ID replacement 更新，不互相覆盖。run record 记录开始/可确认终态；source record 引用 logicalRunId/source，明确 commentary/answer/attention。工具/子会话保持官方数据。

### 6.2 push_ui_message / reducer / converter 的真实接线

本地 langgraph.graph.ui 已核对：`push_ui_message(..., message=AIMessage(id=...))` 写 metadata.message_id，发 custom event，并向 state_key 提交；ui_message_reducer 同 ID 替换，merge=True 为 props 合并。本方案用完整 record replacement，避免旧 terminal/branch 字段残留；schema 用 `ui: Annotated[list[AnyUIMessage], ui_message_reducer]`，不加通道。

useStreamRuntime 默认 uiStateKey="ui"，reconcile live custom 与 checkpoint ui；converter 按 Python metadata.message_id／JS metadata.id 匹配 AI source，转为 data part。无 parent record 不会自动成为某条消息的 part：根工作区通过公开 `useLangChainState("ui")` 读取并按 Thread/branch/source validation 选择，不能任取最后 ui 项。

首 AI 前，在官方 before_agent 等已完成 graph step 写无 parent start，确保模型开始前进入 checkpoint；resume 读原 logical start，不重置。首 token 前失败：start 已持久化则在根工作区呈现同一官方 RunActivity 的无 entries 状态与官方 error/recovery；无 AI 不捏造 AIMessage/tool-call，不拿 HumanMessage 当 AI parent。入口/checkpoint 前即失败只显示实际 root error 和未知时间，不声称已有记录。

消息出现后绑定真实 AI ID，无 ID/匹配失败则未分类。公开 getExternalStoreMessages 获取来源：joined message 绑定原外部 inputs；part 的绑定可能是带 ID 的转换输出，合并后可有多个来源，须验证形状，不能总当 raw LangChain message。native subagent attachment 保持来源的 source/tests 仅是接线线索，不是产品测试结果。

源关联与 native toolCallId 投影，不照搬示例 text:<part.id>：本地 adapter 不保证 text block ID；同 source 文本用同一明确分类，混合归属需要真实稳定 block identity，否则外部。metadata.custom 浅合并不能保存整套历史。useStreamRuntime 没有应用 convertMessage 选项，不复制 converter。

历史使用当前 checkpoint 的 ui/messages 交集；重放同 UI ID 更新一次。fork 可继承过去，但新尝试产生新 logical identity，不能靠最后 HumanMessage ID、挂载时间、全 Thread 最新 terminal 串联。empty normalization、重复文字、reasoning merge、多 final、resume/hydrate/branch 关联都列为门禁。

### 6.3 分类顺序、terminal 与时间

真实公开 commentary channel 可直接用；现有 Agent 无独立提前分类，未分类先外部。官方模型/Agent 生命周期在响应完成、将进入下一 model step 时明确标记已消费的过程 source，前端不猜后续工具或最后文字。根正常完成、适用知识校验/修正与必要业务收尾后才标 final；验证 middleware 与 Workspace finalization 的真实顺序。

暂停是 requires-action，不是成功 terminal；interrupt/resume 保留 logical identity。正常根收尾写 complete；owner 可确认的 cancellation/error 写对应终态。after_agent 不保证覆盖异常、进程崩溃或外部取消；官方 wrap hooks/既有 graph scope finally 能观察什么、能否正常 state/checkpoint 持久化，须真实 backend 测试。未完成 checkpoint 的记录不能当可靠 terminal，不新建第二 run tracker。

| 条件 | 展示规则 |
| --- | --- |
| managed start + 当前真实 stream 活跃 | running；pending interrupt 优先 requires-action。 |
| managed + 根权威 terminal complete | complete，不由 child/tool 完成推出。 |
| managed + 实际 error/cancel terminal | error/cancelled，保留确认的时间。 |
| **Runtime 自动 complete，managed terminal 缺失** | incomplete，结束未确认，不显示成功或冻结推断时长。 |
| disconnect/root error，无持久 terminal | 实际 transport error/recovery，逻辑终态未确认；重连以 checkpoint 为准。 |
| legacy 无标记 | 官方原 parts，明确没有整轮完成/耗时证据，不补造成功/时间。 |

耗时为 admitted start 至确认 logical terminal 的墙钟时间，包含审批等待；不是 AI stream 时长或 child 时长之和。live 有真实 start 才用官方 elapsed utility tick；无 terminal 的静止/history 省略 duration。历史 discovery first-seen 不是真实起点，adapter 对非实时见证 history 已省略 timing，保持此行为。

open/onOpenChange 只保存用户选择，按 Thread/branch/logicalRunId 隔离；stream/task/terminal 不强制展开、禁用或折叠。使用官方滚动组合及公开 useScrollLock，不恢复旧阶段状态机。

## 7. 文本位置、知识业务与安全

### 7.1 临时未分类与持续 attention

未分类是可改变归属的临时外部内容，不是永久 attention。commentary 权威到达后同一叶子移入过程，不留复制品或 attentionIds 锁定。final 始终外部；真实审批、需处理异常/恢复按明确 identity 和处理规则持续外部。已处理决定可保留唯一 receipt，不由“曾外部显示”推断待处理。

官方 attention 与现有 footer 组合时指定唯一挂载；同一 approval 不出现两次。无 entry 不造空折叠；内部 run_activity data 永无可见 JSON/card，不当答案、来源或工具数。

### 7.2 按职责重审知识代码

| 当前职责 | 本次处理 |
| --- | --- |
| 知识专用 discovery、phase/childSteps、完成卡、tool-call 分支 | native messages/tasks 取代后删除，不改名 generic。 |
| 实际检索、authenticated scope、snapshot/ledger、页范围、私有视觉/隐藏 reasoning 清理、错误归一化 | 保留必要知识/安全职责，不用于通用任务发现、状态或完成。 |
| KnowledgeCitationTextPart、citation data UI、result contract | 分开评估 Text gate、来源校验、引用点击；只留必要职责，移除旧展示耦合，不再“全部保留”。 |
| 官方 source/标准消息替代来源呈现 | 需真实安全可访问 link 和 ledger 关联；source 不证明真实性。现有知识契约不是现成 URL，不能拼假链接或取消验证。 |

知识 gate 只适用于明确知识业务/source，不要求所有 child 采用 KnowledgeResearchResult、knowledge_citations/evidence schema。通用 lifecycle 来自 native status，证据不足不是全部 task 的通用门槛。

顺序：child 来源验证 → 真实 task result → parent 响应 → ledger/citation/page 校验与安全替换 → final/terminal 收尾 → 前端验证引用呈现。受校验文本包含未分类、外部和 commentary，均遵循待校验策略，不能因不是 answer 而直接 Markdown 放行。该轮已有知识委派但 source scope 尚未确认时沿用 fail-closed 待校验，scope 明确后再放行；普通无知识业务任务不经此 gate。不能仅凭“task 参数尚未流完／尚未出现 citation data”宣称知识内容已获准。若业务 scope 尚不能被可信地确定，后端需在既有知识公开输出边界延迟受保护内容至校验，或者保持该内容待校验；这项行为必须证明，不能假定 after_agent 能撤回此前已公开的 token。

TaskCard 内部 Markdown/result 也不能绕过 gate；Agent 的公开 stream/checkpoint 边界保留必要脱敏/安全修正，验证首 token 不暴露需阻止内容。Text gate 未继承按 5.3 缺口处理，“只读”不等于安全。官方 seam 不足应记录阻碍，不能删除保护。

现有 toDisplayText 只是字符串/JSON/fallback，未见脱敏能力；删除不代表官方 formatter 提供安全。args/result/error 的 secret、raw path、私有视觉过滤由实际 backend owner 保持，先检查 sanitizer/normalizer/tests，不新建安全框架。

## 8. 审批、准确目标与动作唯一性

保留根 ApprovalPresentation 为唯一决定提交 owner，通过 useLangChainInterrupts、useLangChainRespond/useLangChainRespondAll，保留 contract 校验、选择、提交中、失败重试和 stale/conflict。关联精确 Thread、当前 checkpoint、interruptId、action.toolCallId、真实 namespace，不按 task 名称/UI scope 猜。

Runtime TaskCard 自动插 ToolFallbackApproval，ToolFallback 也有通用动作；它们不是现有业务 payload 的天然适配器。不得重复 Allow/Deny/resume 或用 addResult 代替 server 审批。

选定公开只读组合：提交仍在真实根 provider；历史/工具详情用官方 ReadonlyThreadProvider 呈现原始 ThreadMessage 引用。在根 scope 先读取 Thread/branch/运行注释及原 message，provider 内通过官方 ThreadPrimitive.MessageByIndex 建立所选原 message scope，再用 TaskGroup/ToolFallback。不能假定 root message context 自动指向只读 thread；该 provider 的 thread-list identity 是 readonly，不用于后端请求。它是有意只读展示，不复制消息、开连接或修改真实 status/approval；本地 core 的 setMessages 保留传入对象与显式状态，其 answerToolCall=false/no-op part methods 抑制动作。必须验证 live 状态、请求、结果/错误仍正确而无提交控件。根概览、branch/edit/cancel 保持在真实根 scope。

只读不能伪造等待或判为 stopped；待处理 root/child 通过唯一外部入口可发现可操作，RunActivity/TaskCard 折叠不影响。需移到 attention 的 part 不在隐藏区重复呈现。

**child 审批门禁：** 当前 root-only namespace validation 不能证明任意 child 支持。须让官方 discovery/interrupt/response target 贯穿既有 validation/claim/rewrite，准确 checkpoint/namespace，保留鉴权、幂等、grant 范围；不能改写 child 为 namespace=[] 或绕过安全层。这是现有 owner 的必要接线，不是新 lifecycle 协议。单/批量 child resume 必须真实测试，未通过不宣称支持。

同一决定只有一个有效 resume；提交成功不等于执行成功，等待权威 removal/结果。重复、失败重试、晚响应、Thread switch、旧 checkpoint 不误提交。Readonly child 无独立发送/重试/取消。

## 9. 清理清单与迁移原则

本表是后续处理，**本轮未删除运行代码**。

| 当前入口/职责 | 删除、替换或保留 |
| --- | --- |
| elements/chain-of-thought.aui.tsx 与 Thread phase/推断/锁定 | RunActivity 接通后删除自研功能与专属 tests/mocks；不删官方内部 group 名。 |
| elements/tool-call.tsx、chat/tool-call-presentation.tsx | 删除 ToolCall、WorkspaceToolCallPresentation、知识分支、格式化/异常披露；先审查安全 owner。 |
| MyAssistant 的旧 ToolFallback 覆盖 | 移除 import/覆盖，官方 fallback；唯一 runtime、typed approval/data/Text 接线保留。 |
| chat/knowledge-subagent-presentation.tsx、lib/agent-server/knowledge-subagent-discovery.ts | 删除名称/parentId 过滤、phase/child-step/outcome 展示与专属 exports/tests；不改名保留。 |
| elements/tool-timeline.tsx、reasoning-panel.aui.tsx、reasoning-panel.tsx | 删除旧 timeline/Static panel、专属 tests/mocks/styles；保留 Runtime Reasoning。 |
| namespace/订阅/轮询/SSE/WebSocket/累计器 | 当前未发现应用专属实现，复核后只删实际重复者；保留 SDK/root HTTP/无关 timer。 |
| knowledge-research-contract.ts | 删除旧进度 UI 耦合/冗余解析；必要 gate/evidence 业务保留或验证替代，按职责拆 tests。 |
| knowledge-citation-text-part.tsx、knowledge-citation-text.tsx | 重组 gate/来源/data 展示，不预先整文件保留/删除，不设为通用 child 门槛。 |
| elements/thread.aui.tsx | 移除过程自研层，接 RunActivity/真实 TaskGroup；保留无关 Composer、附件、action bar/分支。 |
| Runtime fallback/group/reasoning 与新官方组件 | 同源可核验导入与完整依赖，核对 exports/版本并解决 transcript seam。 |
| Agent root 标记 | 官方 middleware/state/reducer＋既有 identity，不新增 child schema/状态机/runtime。 |
| knowledge_researcher 后端 | 保留实际执行、来源/内容保护、private visual/cache cleanup；仅按引用删被替代纯展示/通信。 |
| ApprovalPresentation/contract/backend policy/resume | 保留唯一 submit/安全校验，补真实 child target，不随 UI 删除权限审批。 |
| tests/e2e、样式、导出和长期文档 | 替换旧 UI 断言与专属 mocks，保留流/审批/知识证据，不改写旧通过记录。 |

后续顺序：官方来源/依赖/API 门禁 → 唯一根 Runtime/实际 Agent 的替代数据路线、task grouping、恢复验证 → 最小 root 标记及业务/审批组合 → 主过程/child 行为验证 → 删除已证明被替代的 source/注册/tests/styles/exports → owner 回归及长期文档。不留并行新旧入口、空 renderer 层或改名旧协议。本段是原则，不是本轮进入实施计划。

## 10. 前置门禁与验收矩阵

全部为**后续必须执行**；只读审查没有通过这些测试。source/版本/association/transcript seam/child 审批/checkpoint 未满足，阻止相应完成主张；不能靠私有 patch、近似自研 UI 或删除断言掩盖。

| 场景 | 必须观察到的结果 |
| --- | --- |
| 官方来源/types | 完整依赖、exports 一致、revision 可核验、目标发布包 typecheck，无重复 core/store。 |
| 实际标准 task | production 等价 compiled child/fixture 在唯一根得到 native messages；root call、snapshot/child、标记稳定关联，不按名称。 |
| custom AssistantMessage | TaskGroup 实际分派，ordinary/task 分离，无旧 toolUI/null renderer/专用卡抢占。 |
| Reasoning→Commentary→连续普通工具→审批→子任务→Reasoning→final | 一个整轮外壳，原顺序，每叶一次，reasoning 不算 tool。 |
| 纯文本/无 reasoning/空运行/首 token 前失败/legacy | 无空 panel/假消息/假成功；无 AI start 可呈现，内部标记无卡片。 |
| 临时未分类 | 外部→权威 commentary 后移入，无 latch/复制；真实 attention 持续，final 外部，所有位置遵守适用知识 gate。 |
| 多 source/empty/重复文字/多 final/reasoning merge/UI 重放 | 无下标持久身份、跨 source 串组、丢叶子，live/state 去重。 |
| Runtime complete，terminal 缺失 | managed incomplete；child 完成不等根完成，error/cancel/disconnect 真实，未知时长省略。 |
| 两种业务 child | 无新 name 分支/进度协议/专用卡；native 结果回父，知识 schema 只用于知识业务。 |
| 同名并发/乱序 | IDs 分开，B先完成不标错A；一失败其他继续，waiting/cancelled/done 区分。fixture 不放宽生产 policy。 |
| 嵌套 child/计数 | 父子层次、document order、scope 清楚；嵌套重复 ID 不误关联，超过官方深度限制明确降级。 |
| 概览真实性 | 折叠外可见、批准组件的真实交互；无假 model/百分比/时间；settled≠全成功，不叫跨 Thread 全部后台。 |
| transcript 类型/业务 | text/reasoning/tools/nested/source/file/image/data 正确可见，默认缺 renderer 不能吞内容，不能绕知识/安全 gate。 |
| 缺失 transcript | undefined 与 [] 分别验证；legacy 缺内容明确，无虚构结果/历史 mount timer。 |
| 根/child 审批 | 双折叠仍可发现操作，准确 namespace/checkpoint/interrupt/action，一处 submit；单/批量批准/拒绝按 contract。 |
| 重复/失败/stale/resume | 正确 retry/child continuation，一个有效 resume，无重复 Continue/Allow/Deny。 |
| hydrate/switch/disconnect/resume/edit branch | identity、来源、时间正确，无旧任务/选择残留，不串分支。 |
| 展开/主题/窗口 | stream/完成不覆盖用户选择；键盘/焦点/滚动、长 args/result、窄宽和浅深主题正常。 |
| 知识引用边界 | success/partial/no_evidence/failed/stopped、坏 payload、未知/跨 snapshot ID、错页号正确拒绝/链接/脱敏，其他 task 不受阻。 |
| 保留执行职责 | 实际工具、权限、标准回传、private visual 清理、root cancel/recovery 不退化，UI 成功不当工程正确。 |

复用更新 tests/e2e/tool-activity.spec.ts、approval-presentation.spec.ts、knowledge-subagent.spec.ts，补 generic concurrent/nested fixtures；删除旧专用卡断言。backend stream、知识业务、approval/root marker 各测 owner。fixture 产生真实标准委派/ui reducer/checkpoint/公开 runtime，不只填 UI 数组。

Desktop 实施门禁（apps/desktop）：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
```

Agent 先 focused source association/middleware/stream/knowledge/approval，再在独立 workspace：

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

新 contract 采用既有 typed source→frontend 生成一致性检查，不新增 schema framework。四层证据分别报告：deterministic fixture、浏览器渲染/console/交互、真实 Agent Server 流式/checkpoint/provider、Windows Tauri WebView。build、一次 invocation、browser fixture 不外推原生或真实知识/工程正确性。

## 11. 文档、待解决门禁与完成定义

实施同步最近长期事实源：Desktop architecture/frontend-engineering/design-system，Agent architecture，根 status/testing/changelog 实际改变内容。移除旧阶段/强制折叠/不存在 TurnActivity 主张，记录 generic UI/概览 scope/root 注释/知识职责/审批范围，不建长期流水账。代码改后再 graphify update，本轮不更新代码图谱。

保留的明确门禁：

1. **取舍待审阅：** SubagentList 不满足，推荐 TaskTray 弹出列表，尚未自动批准替代。
2. **官方获取与版本：** RunActivity 仍 404，需要完整同 revision 源或官方发布修复；其他可取 items 的必要 exports 已核对，最小版本兼容与整体编译尚待验证。
3. **transcript seam：** bound 实现缺 renderer 覆盖，reasoning/source/file/知识 Text gate 不自动继承；需实际官方能力，不 fork/复制 transcript。
4. **child 审批：** root-only namespace/validation 在官方路径下补齐并验证。
5. **root 标记持久性：** 首 AI 前 start、异常/取消 terminal、source association/resume/branch 需实际测试，不以 import 证明。

迁移完成须同时有：可核验官方 source/dependencies；唯一 runtime 下 standard task/root markers 正确接通；矩阵及 owner 门禁执行证据；旧 source/注册/推断实际删除且无并行入口；必要业务/审批/安全保留或验证替代；长期文档一致；diff/stage/commit 无无关改动。官方 API 无法满足时明确阻止相应完成主张，提出具体取舍，不自研偷偷补齐。

本稿审阅通过后才进入实施计划。最小接线授权不等于本轮实施，也不等于接受未审阅的 TaskTray/TaskCard 扩大组合。

## 12. 本轮审查与文档验证记录

本轮完成网页、固定源码、可下载 registry/npm metadata、本地 source/types 的只读核对，修订正文、组件树、身份/数据路线、清理与验收矩阵。证据下载在仓库外临时目录，没有安装产品包、迁移或删除运行代码。

本轮实际执行 `pwsh -NoProfile -File scripts/check-docs.ps1` 通过，只有现有 status/testing 文档较长的提醒；受影响 spec 的 `git diff --check` 通过。没有执行应用 typecheck、unit/build/E2E、真实 backend/Tauri 验收，第 10 节均为待实施验证。

本轮重跑 `pwsh -NoProfile -File scripts/tests/check-docs.ps1` 仍失败：`Valid fixture exit code. Expected '0', got '1'.` 上一轮已在仓库外用原 New-ValidFixture 复现缺 ADR 0014/0015/0016 与导航，该 fixture 不含本 spec。既有 fixture 与 checker 必需列表不同步，本轮未扩大范围修改，不声称全部文档检查通过。
