# 官方运行过程展示与 Deep Agents 通用子智能体 UI 迁移设计

状态：修订稿，待用户审阅，未实施。初稿：2026-10-09；本次修订：2026-10-10。本文把本轮要求合并进正文并替换上一版相关决定；不证明组件已安装、子会话已接通或 runtime 验收已通过。

范围：Desktop Frontend、Agent Server、documentation/testing。用户已允许最小接线：删除自研展示，保留唯一 runtime，补齐明确的运行／答案标记。本轮只读取项目、核对官方资料与源码、修订 spec；不安装产品依赖、不修改或删除运行代码、不生成图片或原型、不进入实施计划执行。

## 1. 产品目标与职责

已确认：主过程采用官方 Run Activity + Reasoning + Tool Group + Tool Fallback；委派详情采用 Task Group / Task Card；独立概览采用 **Runtime TaskTray 按钮＋弹出列表**，置于 Run Activity 折叠区外。最终回答和真实待处理事项始终在折叠区外。TaskTray 与最小公开组件组合不再是待确认选项。

后端同一主运行中**直接委派的子智能体最大同时执行数为 3**，同名调用分别计数；不限制为累计三个委派、不要求三个类型，也不宣称跨 Thread 或整棵嵌套执行树的总并发上限。生产接线及执行测量属于后续必要验收，不能仅验三张卡片。

核心目标是删除重复链路。替代顺序为：官方现成功能 → 官方配置 → 官方公开扩展点的最小通用组合 → 确无替代的最小业务实现。专用发现、任务识别、阶段推断、进度表示、重复状态、专用展示及仅服务于这些功能的契约/接线，均随官方替代删除；调用官方 hooks 不能成为保留上层专用流程的理由。

鉴权、实际检索、来源校验、审批恢复和私有数据保护保留的是必要职责，现有文件、wrapper、整套流程仍须逐项替换或缩减。已采用的 create_deep_agent、create_agent、CompiledSubAgent、ToolStrategy、@tool、ToolRuntime 正常复用。删除专用 Tool Call 展示，不删除标准 tool-call 数据、toolCallId、task 或 MCP contract。

不引入另一套完整 Chain of Thought。允许 MessagePrimitive.GroupedParts、groupPartByType、公开 custom groupBy；不修改官方内部 group-chainOfThought 命名。保留唯一根 useStreamRuntime / AssistantRuntimeProvider 与现有 LangGraph 兼容 Agent Server，不为 child 开 stream、连接或可写 Runtime，不由前端拼接 child transcript 回父模型。

本轮为架构 spec 修订，只有文档交付。附件、Todo、Composer、Thread List、Workspace、产物区域不扩大改造；不新增全局任务中心、常驻侧栏、独立 Async Subagents、调度框架或存储迁移。Tauri Core、Business API 和 MCP Provider 的职责不转移。

## 2. 当前实现与证据边界

### 2.1 本地与远程基线

2026-10-10 审查开始时：branch `005-desktop-agent-product`；HEAD `dab235cf3d50508567919d677d5e3419cb5c8a54`；git status --short 为空。origin 为 [XIAOYUGAN666/Opendesign](https://github.com/XIAOYUGAN666/Opendesign.git)，ls-remote 的 master 为 `ddac7ff20194f9a5c5133546e3678786410e1f24`，与外部审查提交相同。

只读取远程对象（fetch --no-tags --no-write-fetch-head），没有 reset、切分支或覆盖文件。两端相对共同祖先分别有远程 1、本地 2 个提交：远程为 PR #5 merge；本地为 c4ca5cc8 初稿及 dab235cf 修订。**两棵树的唯一文件差异是本 spec**，本地生产代码与此次远程审查树一致。实施设计依据仍是本地代码和当前正文；远程指出的问题已逐项以本地引用复核。

### 2.2 当前真实链路

展示链 A：MyAssistant 的唯一 useStreamRuntime → 官方 adapter 的 useSubagentTranscripts / attachSubagentTranscripts 挂接 ToolCallMessagePart.messages → core 派生 thread.tasks。当前 UI 尚未使用 TaskGroup/TaskTray：MyAssistant 把 ToolFallback 覆盖为 WorkspaceToolCallPresentation → knowledge 专用发现 → KnowledgeSubagentPresentation；Thread 的自研 ChainOfThought 负责阶段/尾部文本/自动展开折叠。Text 则经过 KnowledgeCitationTextPart 与注册的 knowledge_citations data UI。

业务链 B：agent.agent 的官方 graph factory → build_agent_graph / create_deep_agent → SubAgentMiddleware 的标准 task → subagents factory 中的知识 CompiledSubAgent → PrivateVisualRunnable → create_agent / ToolStrategy → search_knowledge（@tool，content_and_artifact）→ KnowledgeSearchClient → API Server `/api/internal/v1/knowledge/search` → KnowledgeRetrievalCoordinator 冻结 PostgreSQL snapshot、创建 query embeddings、调用 Qdrant、校验/投影证据与私有视觉 → child 工具 artifact/结构化结果 → Deep Agents 返回匹配父 task ID 的 ToolMessage → 主模型汇总 → KnowledgeCitationsMiddleware 校验最终答案/发送 UI data。

| 当前事实 | 实际 owner／影响 |
| --- | --- |
| 根 Runtime 与注册 | MyAssistant.tsx 唯一 runtime；WORKSPACE_THREAD_COMPONENTS.ToolFallback、Text、ViewportFooterInteraction 分别接专用工具、知识文字、ApprovalPresentation。 |
| 专用发现与推断 | findKnowledgeSubagent 同时要求 id、knowledge-researcher、parentId=null；tool-call-presentation 按 search_knowledge、消息数量、结果 schema 推断阶段和任务状态。不是自建独立 stream，但仍是应删除的重复应用逻辑。 |
| 任务组件未接通 | 本地 ThreadComponents 无 TaskGroup，AssistantMessage 未做原生 task 分派；安装包有 native attachment/thread.tasks 不证明产品已接通。 |
| 累计次数限制 | middleware factory 的 _MAX_SUBAGENT_DELEGATIONS_PER_RUN=1 / ToolCallLimitMiddleware(run_limit=1)，根 prompt 同样要求 once；它是累计预算，不是并发。MyAssistant、graph factory 和 resume rewrite 当前均未设 max_concurrency。 |
| 单知识任务假设 | 后端 KnowledgeCitationsMiddleware 的 len(tasks)!=1 拒绝；前端 tasks.length!==1 失败且 parts.find 只取第一份 citation data；child registry/tool 各自从 E1 编号。 |
| 关联命名不准确 | search_knowledge 中 SafeCorrelation.task_tool_call_id 实际传 runtime.tool_call_id，属于 child search 调用；默认 KnowledgeResearchContext 的 thread/run ID 为空，不能把该字段认作父 task 身份。 |
| 公开内容受后端限制 | knowledge middleware 只保留文本、清 additional_kwargs/reasoning/encrypted；视觉模型调用清 callbacks 并关 tracing。TaskCard 不能显示后端未输出的内容，完整保护效果仍需 stream/checkpoint 实测。 |
| 审批基线 | 根 ApprovalPresentation 提交 namespace=[]，_one_response 当前拒绝非空 namespace；这不能证明标准 child interrupt 必须另建 namespace 协议。 |
| 测试与文档边界 | test_subagent_stream 使用另一 dictionary child；本轮只读，未执行。Agent 架构的 TurnActivityMiddleware 已实现描述与当前 source/factory 不符，不能把它当现成 owner。 |

未发现应用自建 child namespace parser、SSE/WebSocket 转发、消息累计器或 child 轮询；SDK 内部实现及无关 UI timer 不在删除范围。现有知识子图只有 search_knowledge 与结构化输出工具；默认 general-purpose 子图也没有再装 SubAgentMiddleware；当前装配未提供嵌套 task 委派。将来显式注册带 task 的 compiled/fork 子图可改变这一事实，届时另验范围，不能以 UI 可递归证明当前后端可嵌套执行。

## 3. 官方来源、发布状态与版本门禁

本轮逐项读取官方 [Run Activity](https://www.assistant-ui.com/elements/run-activity)、[Reasoning](https://www.assistant-ui.com/elements/reasoning)、[Tool Group](https://www.assistant-ui.com/elements/tool-group)、[Tool Fallback](https://www.assistant-ui.com/elements/tool-fallback)、[Subagent List](https://www.assistant-ui.com/elements/subagent-list)、[Task Card](https://www.assistant-ui.com/elements/task-card)、[Agent Status](https://www.assistant-ui.com/elements/agent-status)、[LangChain discovery](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-discovery)、[scoped views](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-views)、[Multi-Agent UI](https://www.assistant-ui.com/docs/tools/multi-agent)、[Message primitives](https://www.assistant-ui.com/docs/api-reference/primitives/message)、Deep Agents [subagents](https://docs.langchain.com/oss/python/deepagents/subagents)、[retrieval](https://docs.langchain.com/oss/python/deepagents/retrieval)、[subagent streaming](https://docs.langchain.com/oss/python/deepagents/frontend/subagent-streaming)、[HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)，以及 LangGraph [graph API / max concurrency](https://docs.langchain.com/oss/python/langgraph/use-graph-api) 和 LangChain [custom middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom)。网页示例不是 OpenDesign 接通保证。

上一轮固定 revision 为 d90bf230a319eb6ea285d98cda60eaad61428e8a；2026-10-10 重新读取的 assistant-ui main 固定为 `96fd2a253a2b97e5c530f3487721a39d918b57dc`。核对 [registry 定义](https://github.com/assistant-ui/assistant-ui/blob/96fd2a253a2b97e5c530f3487721a39d918b57dc/apps/registry/src/registry.ts)、[RunActivity](https://github.com/assistant-ui/assistant-ui/blob/96fd2a253a2b97e5c530f3487721a39d918b57dc/packages/ui/src/components/react/assistant-ui/elements/run-activity.tsx)、[Runtime TaskCard](https://github.com/assistant-ui/assistant-ui/blob/96fd2a253a2b97e5c530f3487721a39d918b57dc/packages/ui/src/components/react/assistant-ui/elements/task-card.aui.tsx)、[Runtime TaskTray](https://github.com/assistant-ui/assistant-ui/blob/96fd2a253a2b97e5c530f3487721a39d918b57dc/packages/ui/src/components/react/assistant-ui/elements/agent-status.aui.tsx)、[SubagentList](https://github.com/assistant-ui/assistant-ui/blob/96fd2a253a2b97e5c530f3487721a39d918b57dc/packages/ui/src/components/react/assistant-ui/elements/subagent-list.tsx) 和 [GroupedParts](https://github.com/assistant-ui/assistant-ui/blob/96fd2a253a2b97e5c530f3487721a39d918b57dc/packages/core/src/react/primitives/message/MessageGroupedParts.tsx)。不把 main 的能力当成本地能力。

| 证据层 | 本轮核实／实施影响 |
| --- | --- |
| 当前网页 | RunActivity 是 props 展示；TaskCard/TaskTray 有 bound 版本；SubagentList 的 Runtime 示例仍映射到同一 props-only 组件。 |
| HTTP registry | 2026-10-09 两个 Run Activity 路径曾返回 404，仅是当时结果。2026-10-10 [base-nova/elements-run-activity.json](https://r.assistant-ui.com/styles/base-nova/elements-run-activity.json) 实测 HTTP 200，name=elements-run-activity，含目标文件；registryDependencies 为官方 surfaces/collapsible-root，npm dependency 为 lucide-react。不外推其他 style/path 已恢复或 CLI 已成功。 |
| registry 要求 | Runtime TaskCard、AgentStatus、tool-fallback、tool-group、reasoning、task utility 本次 registry 要求 `@assistant-ui/react@^0.15.26`。 |
| npm 发布包 | 当前 npm latest 为 react 0.15.26、core 0.3.25、react-langchain 0.0.36；react metadata 依赖 core ^0.3.25 / store ^0.3.18。本轮读取 published core 0.3.25 的 tarball/source，公开 Messages/GroupedParts 仍可用，Reasoning/Source/File 的默认叶子仍为空；与固定 UI source 分开核验。本地 adapter 0.0.33 的允许范围不是整体兼容证据，不自动追 latest，目标组合及单实例解析/typecheck 后续确认。 |
| 本地 configuration/lock/安装 | react 0.15.22、core 0.3.21、react-langchain 0.0.33、LangChain React 1.0.32／SDK 1.9.31；Python Deep Agents 0.7.18、LangGraph 1.2.11。已有 base-nova/官方 registry，不重新 init。 |
| 发布文件 exports | task-card.json import 的 formatUnknownValue、offersInterruptAction 在所取 tool-fallback.json 的底部 export 列表中存在；不能只凭声明处没有 export 关键字判为缺失。整条依赖的版本/类型兼容尚需执行验证。 |

正确 items：Run Activity 为 `@assistant-ui/elements-run-activity`；bound TaskCard/AgentStatus 为 `@assistant-ui/task-card`、`@assistant-ui/agent-status`；SubagentList 为 `@assistant-ui/elements-subagent-list`。Reasoning/普通工具用 Runtime items，不换成 Static step-panel 或 props-driven parallel-tools。

**首选官方 registry 安装路径**。仅实施时官方安装路径确实失败，才从固定官方 revision 导入完整 import closure，记录来源与差异，不据截图重写、不只复制单文件。已核对的直接／递归依赖：

| 来源入口 | 必须一起核对的依赖 |
| --- | --- |
| RunActivity | collapsible-root → @base-ui/react/collapsible；surfaces → utils/useIsomorphicLayoutEffect；cn、React、lucide-react。 |
| Runtime TaskCard/TaskGroup | 官方 task-card.tsx、utils/task.ts、MarkdownText、同 revision 的 tool-fallback（含上述 exports）、surfaces；fallback 的 Button/Textarea、collapsible-root 与真实包链。 |
| Runtime TaskTray/AgentStatus | agent-status.tsx、TaskStateIcon、task utility、surfaces、官方 Popover 及真实包链。 |
| Reasoning/ToolGroup/Markdown | 同 revision 的 reasoning base、timing/scroll utilities、Markdown 官方 renderer/包链；按实际 import/registry 展开，本表不取代完整审计。 |

当前 Python 发布包另有 Deep Agents 0.7.23、LangGraph 1.2.14、LangChain 1.4.4；本轮只下载 wheel 到仓库外解读源文件，未安装。其标准 atask/Send/异步执行器链与本地 0.7.18/1.2.11/1.4.2 的关键路线一致；这是版本敏感设计核对，不是升级决定。Agent Server 本地 langgraph-api 为 0.14.0。

共享 surfaces、Popover、Markdown/UI primitives 不盲目覆盖。必要升级限定官方相关包与 lock，避免 react/core/store 多实例；固定源码仍须核对发布类型、全 imports 并编译。目前只记录，不安装。Windows CLI 按 Desktop AGENTS 检查落盘路径归位，不改 alias。

上一轮指定的 `npx setup-agent https://setup.assistant-ui.com/lBsqESUEoiTk` 已取到 Chain of Thought 指南；它作为官方分组背景，不决定第二套展示或本次安装范围。

## 4. 独立概览：可行性、取舍与范围

### 4.1 SubagentList 的实际限制

SubagentItem 只有 `name/model`；公开参数是 `agents/completedCount/progress/showSummary/summaryAgent/className` 和 div props，没有逐项 status、稳定 item ID、selectedId、onSelect 或定位详情 API。

源码用 `index < completedCount` 标记完成，以 `agent.name` 作 React key。A、B 并发且 B 先结束，completedCount=1 会标错 A；同名调用还有重复 key。其余项统一 spinner，无法区分运行、等待、失败、取消；summary 也是 spinner。progress 缺失位置回落 0，不能当成真实进度；不捏造模型或百分比。

当前组件不能正确满足本次并发实例概览。禁止通过完成项重排、名称拼接、数组位置、DOM/className、fork 或 timer/progress 通道补齐。官方 `render: () => null` 示例把视觉所有权交给列表；这里详情属于 TaskCard，不照搬隐藏委派，也清除旧专用 renderer 的抢占。

### 4.2 已确认的独立概览

| 官方方案 | 匹配与交互差异 | 取舍 |
| --- | --- | --- |
| SubagentList | 常驻列表，但上述状态／乱序／同名／未知进度限制不满足需求。 | 不作为已批准方案，保留具体不适用原因。 |
| Runtime TaskTray | 订阅 `s.thread.tasks`；按钮打开弹出列表，逐项真实状态、label/meta、可用耗时、嵌套缩进，四项分页；全部结束仍有入口。 | **已确认采用**；折叠区外按钮＋弹出列表，不增加常驻列表。 |
| Runtime AgentStatus | 同一数据的聚合胶囊；无逐项列表，全部停止运行／等待后消失。 | 不能单独满足概览，不再增加重复摘要。 |

TaskTray bound 只有 className，没有 task filter 或选择／跳转 props。本次不强制点击定位。其总数包含嵌套任务，不能称为根委派数；取消项行内为 cancelled，但聚合 done 只是已结束数量，不代表全成功。官方 taskStateOf 把非取消 incomplete 映射 failed，这是 UI 映射，不是额外业务结论。

放在现有对话工作区、RunActivity 折叠区外，复用最小 footer/status 组合位置，标明“当前对话任务”；不建新页、固定宽度或左右面板。这是已确认的 TaskTray 位置与范围。

### 4.3 Scope 与实例身份

| 范围 | 实际覆盖／本次限制 |
| --- | --- |
| 后端配置的类型 | factory 的可调用定义，不是实际执行列表。 |
| 当前逻辑运行 | logicalRunId 所属 root source/toolCallId 及递归 child；RunActivity 详情按此归属。 |
| 当前 Thread／所选分支 | thread.tasks 从当前 runtime 消息里所有带 messages 的调用派生，含历史、空数组及嵌套，按文档顺序；TaskTray 用此范围。 |
| 官方 discovery | 当前 stream 的 cheap snapshot maps，key 为 namespace；历史可由 checkpoint seed 恢复。不是 transcript，也不是跨 Thread 服务。 |
| 跨 Thread 全部后台执行 | 当前数据不能保证覆盖，不在本次范围，不建全局聚合、独立连接或轮询。 |

同类型并发按不同 toolCallId 区分。嵌套 payload 可能重复 tool ID，官方 `aui.thread.task({id})` 取文档顺序首个匹配；关联还需 thread/branch、所属 message 和父委派链／官方 scope，不能用全局裸 ID 或显示名。namespace 交给官方处理，不自行解析；下标仅作当前渲染／官方 index selector，不作持久身份。

## 5. 唯一 Runtime、公开组合与标准委派并发

### 5.1 目标唯一展示与执行链

```text
Agent Server：create_deep_agent → 标准 task → child graph
  现有 LangGraph SDK/HTTP：root messages、subgraph streaming、checkpoint/ui
    MyAssistant：唯一 useStreamRuntime / AssistantRuntimeProvider
      官方 adapter 内部 discovery：挂接所需，应用默认卡片不另建发现链
      adapter：task.toolCallId → ToolCallMessagePart.messages
      core：thread.tasks → 独立概览（已确认 Runtime TaskTray）
      原消息的最小展示投影 → 官方 RunActivity
        entries.content：原 message/part scope 的 GroupedParts
          group-reasoning → 官方 Reasoning 公开组合
          group-tool → Runtime ToolGroup → ToolFallback
          group-task → Runtime TaskGroup／公开 TaskGroup 槽 → TaskCard → 原生只读子会话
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
2. entry 的 `<MessagePrimitive.GroupedParts indicator="never">` 使用 custom `groupBy(part, context)` 对成员返回 `group-entry` 前缀＋官方工具/reasoning/task 路径；非成员返回 `group-omit`。run_activity data 也 omit，作为相邻边界，不计数。
3. renderer 对 group-omit 返回空 fragment，抑制整个子树；group-entry 返回 children；Reasoning/ToolGroup 使用真实 group/children；group-task 交给所选公开 TaskGroup 组件，不另渲染同 task children/fallback。
4. groupPartByType 的官方分类处理普通/standalone 工具，再按官方 task-aware 条件分 task：tool-call、messages !== undefined、无 registered toolUI、无 ui:// MCP app。不同路径、reasoning、commentary、omit 均隔开邻接，不另写 adjacency/group tree 引擎。
5. 叶子 callback 已有官方 part scope：reasoning 用 Reasoning，text 用适用业务 Text，普通工具尊重注册 UI 后用 ToolFallback；source/file/image 等用核验后的官方叶子 renderer，按 enriched part 的实际 props 呈现。若需 PartByIndex，先从当次来源映射得到原下标，不在叶子内重新渲染全消息 Parts。隐藏 data 返回空 fragment；null 会触发注册 fallback，不能当隐藏。
6. 外部 answer/attention 在原 message scope 用 PartByIndex 定位。不得同时渲染整个 Parts 和同一批叶子；全界面各一次。来源/成员投影在原消息上统一计算并复用；叶子 callback 不再扫描全消息或嵌套第二份 Parts/GroupedParts。公开分段 GroupedParts 自身仍读取完整 scope，不能声称具有 slice API；验证过滤与代价，不新增消息副本或分组引擎。

所有分段实例 indicator="never"，不产生每段独立的整轮提示；唯一整轮运行状态由折叠外 RunActivity trigger 的 status/statusLabel 表达，首 AI 前沿用同一位置。Reasoning/ToolGroup 自身的真实局部运行态仍可显示。内部 data 不形成 indicator/card。

这是只读 props 投影和公开分组选择，不是 converter、消息存储或任务状态机。来源、group context、注册 toolUI、渲染唯一性的 focused 检查必须先通过；不用 private symbols，不修改真实消息状态。

### 5.3 已授权的 TaskGroup / TaskCard 最小公开组合

不能仅给当前 Thread 填一个无效 prop。接入官方 Thread 的 typed components.TaskGroup 槽及实际 AssistantMessage 的 task-aware groupBy/switch；普通工具走 ToolGroup/ToolFallback，原生委派走 TaskGroup/Card，不按 knowledge-researcher 名称注册 renderer。

优先完整 Runtime TaskGroup/Card。2026-10-10 固定 source 的 bound TaskCard 仍只有 part/className，TaskGroup 只有 group/className；私有 NestedMessage 仅设置 MarkdownText 与嵌套 tool fallback。published core 的 Reasoning/Source/File 默认为空，根 renderer 不自动继承，不能虚构 transcriptComponents/lane prop。

公开替代组合已获授权，缺内容 renderer 或动作控制时采用如下唯一通用接线：

1. components.TaskGroup 接收官方 GroupPart，使用其原 group.indices 在原 message scope 通过 MessagePrimitive.PartByIndex 的 index/components 建立各 task 的 part scope；其公开 API 没有 children callback，components.tools.Fallback 接同一个通用 TaskCard renderer。不重新发现/转换 child，不复制 TaskLane 的分页/分组算法，不再同时输出 group.children。
2. Task Card 基础组件使用官方 taskLabel、taskMeta、taskStateOf、useTaskElapsed/formatElapsed，读取当前官方 part 的 args/status/isError/timing。传官方公开 label/meta/state/elapsed/result/children/open/onOpenChange/actions，保留基础组件原样；缺业务动作时省略 actions，不创建 lifecycle state。
3. 在对应 tool part scope 内，`<MessagePartPrimitive.Messages components={...} />` 或其公开 children callback 渲染 child 原消息。primitive 自己建立官方 ReadonlyThreadProvider；用一个通用消息 renderer 的 Parts/GroupedParts 显式接 Text/Reasoning/tools/实际 Source/File/Image renderer，递归 task 仍用同一通用组合。不得复制私有 NestedMessage、converter 或另存消息。
4. 不给每个名称建分支、连接或完整 transcript 副本。若同一 child 终结消息已经承载委派 summary，TaskCard 的 result 区不再输出一份相同完整回答；只有 transcript 未承载的真实返回摘要/错误才使用 result。依据消息/输出关联判断，禁止字符串相等猜测或制造关联。

messages===undefined 代表 attachment 未提供，保留 fallback/明确缺失，不造 child；messages:[] 是原生 task 当前空会话，可有卡片。TaskTray 只重复必要短摘要，不重复完整过程/结果，不强制实现无公开 API 的点击定位。

内容验收只覆盖当前实际公开输出：根/普通 child 已有的 reasoning、工具、文本，以及真实返回的来源/文件/图片不能静默丢失；知识 child 已被后端过滤的 reasoning、私有图像不要求前端制造。内部数据隐藏，实际来源安全展示遵守第 7 节。未出现的未来消息类型不扩大本次门槛。类型编译、PartByIndex scope、嵌套 renderer、结果唯一性与动作省略仍需实施验证；这是已选定设计的验证事项，不再等待组合授权。

### 5.4 同一根运行最大同时执行 3

**参数与范围：** 顶层 RunnableConfig.max_concurrency=3，不放在 configurable。约束同一主逻辑运行当前执行尝试中根图直接委派的活动子智能体，按不同父 task toolCallId 计数；并行普通工具也占该根图执行器的名额。该值不是累计委派预算、任务卡数量、子类型数量或跨 Thread 配额。取消/interrupt 暂停后退出的执行区间不计活动；恢复后的实际重新进入另计区间，仍归属同一 logical run/task。

源码依据分层核对：本地 LangChain 1.4.2 factory 的 model_to_tools 对每个 pending tool call 返回一个 Send("tools", [tool_call])；Deep Agents 0.7.18 的标准 atask 在该工具节点 await child.ainvoke 后才返回 Command/ToolMessage；LangGraph 1.2.11 AsyncPregelLoop 使用 AsyncBackgroundExecutor，后者读取 config.max_concurrency，并用官方执行器内部 gate 延后超额 coroutine。因此根图参数能够约束标准直接委派；不使用 ToolNode 的异步多工具 gather 或一个简单演示图冒充该生产路径。当前发布 1.4.4/0.7.23/1.2.14 的对应路径也已静态核对，未执行并发测试。

当前知识 create_agent 子图无 task，默认 general-purpose 也无 SubAgentMiddleware，当前不能再嵌套标准委派。配置可由官方 ambient config 继承到 child，但各子图创建自己的执行器；将来带 task 的子图可能各自限 3，**不等于整棵树总计 3**。本轮承诺直接委派范围，不新增树级或全局锁。执行器调度等待与审批 waiting 不同：官方 TaskTray/task 状态没有独立排队字段，不能把无 snapshot 的第 4 个伪造为 waiting-for-approval 或前端 queue。测试可以测调度等待，UI 只显示框架已有状态。

**服务端唯一参数接线：** Agent Server 拥有值 3；在现有 HTTP/run 接受边界统一把该图的有效 config 规范为顶层 max_concurrency=3，覆盖普通 `/threads/{id}/runs`、wait/stream、protocol run.start 及审批 input.respond/direct resume 的最终官方 run-create body。缺值补入；客户端提供其他值不能提高上限（规范回 3），畸形 config 保持现有边界拒绝。保留其他正式 config、身份和权限校验，恢复仍 durability=sync。当前 _rewrite_resume_as_sync_run 重建 body 时未带 config，必须显式补齐，不能让恢复绕过。

现有 ApprovalResumeMiddleware 只匹配 thread-scoped routes，不能假定其覆盖 `/runs`、batch/stateless 或所有内部入口。沿已安装的同一 Agent HTTP 边界补最小通用参数规范；核对该 graph 实际可用的全部 run 创建入口及 auth：允许的入口也规范成 3，既有不允许入口仍拒绝，不增加新产品 endpoint。graph factory 给编译图绑定官方默认 config 3，内部受控执行也用同一参数来源。**单独 graph.with_config 默认值可被后传 config 覆盖，单独改 factory 收到的局部 config 也不保证改变 Server stream 使用的 config，二者均不能充当硬上限证据。**

本地 langgraph-api 0.14.0 的 stream.astream_state 从 run kwargs 取 config，传给 get_graph 和 graph.astream/astream_events；utils.config 接受 max_concurrency 顶层键。后续在标准 initial stream、worker、checkpoint resume 和实际子调用处采样最终生效值，确认图配置合并未丢失/被覆盖。客户端可以按官方 config contract 提交相同值，但服务器约束不能只依赖客户端。标准 route、resume rewrite 和配置合并的 focused 验证通过后，才认定接线完成。

HTTP/SDK 契约还需分层：本地 Server OpenAPI/SDK Config 类型只声明 tags、recursion_limit、configurable，没有声明 max_concurrency；OpenAPI Config 没有禁止额外属性，Server utils.config 又识别该顶层键。这是服务端 RunnableConfig 传递的静态线索，不能声称现有前端 SDK 已提供 typed maxConcurrency 选项。优先由服务器按官方 RunnableConfig 设置图默认值并规范实际 run config；不手改 SDK/OpenAPI、不误放 configurable、不用前端类型强转替代接线验证。HTTP 验证/保存/worker/恢复的实际贯通仍是门禁。

**累计预算另计：** 删除 _MAX_SUBAGENT_DELEGATIONS_PER_RUN=1、task 专属 run_limit=1 middleware 及 prompt 的 at most one/once 限制；不把其常量改成 3。本次不新增独立 task 累计上限：已有根 ModelCallLimitMiddleware(run_limit=24)、知识 child 的 model calls≤4、逻辑检索≤3/物理≤6、180 秒及既有 retry/错误熔断继续保持；不把知识预算推广给全部子类型。这些数值是当前预算，不是子智能体并发。必要预算记录继续由后端/private state 或工具 artifact 拥有，移除公开 UI 的 attempts 字段不能删除成本检查。它们不证明总 task 数至多 24，单次模型可发多个调用；将来确需额外累计成本预算须单独给出值和理由。父 prompt 允许独立子问题并行、后续继续委派，禁止无意义重复，结果由 Deep Agents 正常回父；不创建三个知识类型。

**后续真实验收：** 使用生产等价 create_deep_agent → 标准 task → 同名知识 CompiledSubAgent / private scope → create_agent 的路径，确定性模型只负责发出至少 4 个独立委派，检索服务用可控延迟替身；同一装配再覆盖真实 Server 异步流入口及 resume。记录 child 实际进入/退出、父 task ID、transport/logical run 和 monotonic 时间，仅作为测试测量，不引入产品 lifecycle contract。证据应达到：足够可运行时峰值=3、所有活动区间峰值≤3；第 4 个官方延后且最终执行，未被累计超限丢弃；后续模型波次仍能委派。

同名、乱序、局部失败、取消、interrupt/审批和 resume 均按实际区间检查，不串缓存/来源或重复已完成副作用；框架 pending writes 的成功分支不应重跑，发生重新进入时分清 task 重入与实际业务调用。审批等待不记作活动检索，但等待中未完成的 task 可保持官方 waiting。三张卡片、总耗时、简单图或 fixture-only UI 均不能证明生产上限。若该标准路径实测不满足，先定位参数丢失、Send 路径或执行范围；在官方公开 config/middleware 扩展点比较最小修补，再报告设计缺口，禁止预先添加应用 semaphore、队列、全局锁或调度框架。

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

## 7. 知识业务简化、引用关联与内容公开

### 7.1 临时未分类与持续 attention

未分类是可改变归属的临时外部内容，不是永久 attention。commentary 权威到达后同一叶子移入过程，不留复制品或 attentionIds 锁定；涉及明确受保护最终答案的 pending 内容适用 7.3，不能先泄露再移动。final 始终外部；真实审批、需处理异常/恢复按明确 identity 和处理规则持续外部。已处理决定可保留唯一 receipt，不由“曾外部显示”推断待处理。

attention 与现有 footer 指定唯一挂载，同一 approval 不出现两次。无 entry 不造空折叠；内部 run_activity data 无可见 JSON/card。stream/完成不覆盖用户展开选择。

### 7.2 两条链的职责与唯一位置

目标展示链 A：唯一根 Runtime → 官方 native messages/thread.tasks → 普通 ToolGroup/Fallback 或 task-aware TaskGroup → 官方 TaskCard/必要公开通用 transcript → 折叠外 TaskTray 短摘要；最终答案/来源独立于任务 lifecycle。目标业务链 B：标准 Deep Agents task → 知识 child → 官方检索 tool/标准 artifact → authenticated 知识服务 → 必要来源验证后的简洁结果 → 官方 ToolMessage 回父 → 主模型汇总 → 唯一后端最终引用校验。没有前端 prompt 拼接或知识任务状态协议。

以下前端路径相对 apps/desktop/src，Agent 路径相对 apps/backend/agent-server；API 路径相对 apps/backend/api-server。

| 现有路径／职责 | 官方替代能力 | 必要业务差异 | 最终唯一负责位置 | 删除／保留依据 |
| --- | --- | --- | --- | --- |
| chat/tool-call-presentation、knowledge-subagent-presentation、knowledge-subagent-discovery | adapter native attachment、thread.tasks、TaskGroup/Card/Tray | 无知识专用任务展示差异 | 官方根 Runtime＋通用组件槽 | 删除名称/parentId 发现、阶段/耗时/消息数量推断、childSteps/专用卡及注册；不能改名 generic 保留。 |
| MyAssistant、Thread/AssistantMessage | useStreamRuntime、公开 Thread slots/GroupedParts | 根运行/答案最小注释、既有审批 | MyAssistant 单一 provider；消息组合只读投影 | 保留根 owner，移除 WorkspaceToolCallPresentation；TaskCard 不另发现或转换一次。 |
| agent/composition、subagents/factory、knowledge definition | create_deep_agent/create_agent/CompiledSubAgent/ToolStrategy | 知识检索职责、模型选择 | Agent graph 装配及知识 child 定义 | 正常官方装配复用；不重写 framework。definition 不再强制保留 PrivateVisualRunnable。 |
| knowledge tools/client | @tool/ToolRuntime、content_and_artifact、标准 Document；retriever 可封装既有 API | scoped HTTP、snapshot 和安全错误；不是聊天传输 | Agent 只保留单一窄检索 tool/client 接入 | client 保留最小业务请求职责，不永久保留 wrapper；无实际复用不叠加自制 BaseRetriever/适配层。 |
| API internal_routes / retrieval/coordinator / integrations/qdrant | 官方 Qdrant client；LangChain vector store/retriever/Document | 当前三向量 RRF、IDF scope、PG 当前版本 snapshot、manifest/asset 校验 | Business API 检索 owner | 这些责任不能由 Task UI 替代；见下文逐项比较，能替代的检索算法/投影实现才替换，不迁移数据库权限。 |
| knowledge registry / schemas / evidence validation | ToolMessage.artifact、Document.id/metadata、ToolStrategy | 真实证据身份、snapshot、一致性、页/视觉声明 | child 后端的来源验证边界 | 删除 E<n> 编号 registry 和为 UI 携带的 attempts/elapsed/阶段；缩为必要 artifact 索引及来源验证，不保留旧全套 ResearchResult。 |
| middleware/knowledge_citations | 官方 task ToolMessage / 结构化输出 / ui reducer | 主答案中的跨任务引用/页声明需验证 | Agent 根最终答案校验 | 替换 len(tasks)!=1、按名称扫描、单结果配对与首份 data；不重复 child 全结果判定，不复制 transcript。 |
| knowledge-citation-text-part / knowledge-research-contract / citation-text | Markdown/Source/文件等公开呈现，安全业务 source slot | 私有文档无公共 URL，仍需真实授权打开及 wire validation | 前端来源安全展示；最终判定由后端 | 删除 task 数量 gate、task outcome 推导/完整研究验证；保留最小 payload/link 校验和真实来源访问。 |
| knowledge middleware/visuals/cache | 官方 context、ModelRequest.override、multimodal、tracing 扩展 | 私有图像不可入 checkpoint/traces/公开 stream，取消须清理 | 仅知识视觉调用的后端 scope | 替换或缩减现有调用 wrapper/过滤；不扩展为全部 child 流程，见 7.4。 |
| middleware/factory、prompt、security/approval_resume | RunnableConfig.max_concurrency、官方 run/resume | 上限 3 的服务端规范与现有权限 | Agent Server 边界/根图 config | 删除单次累计限制与 once prompt；补恢复 config，保留模型预算和审批校验，不增加调度器。 |

官方 [retrieval](https://docs.langchain.com/oss/python/deepagents/retrieval) 允许把既有服务包装成工具，无需重建知识库。本地 client 已是这个方向。Document 可以替代内部安全证据的通用 text/id/metadata 包装，tool artifact 承载检索出处；retriever 只提供 query→documents 接口，不自动完成鉴权、freeze/revalidate snapshot 或私有 asset 校验。官方 [QdrantVectorStore](https://docs.langchain.com/oss/python/integrations/vectorstores/qdrant) 的 dense/sparse hybrid 可作为已有查询替代候选，但当前 API 的 text_dense/text_sparse/multimodal_dense 三分支、exact knowledge_base/version filter、IDF corpus、RRF 排序及分支来源不能假定由默认配置等价覆盖。

本次选择继续通过业务 API 检索：既有 Qdrant 官方客户端已经承担底层数据访问；不为“官方化”额外套 retriever，也不预先永久保留 coordinator/client 全部实现。后续只在 API owner 内按实际官方公开配置验证可等价替换的查询、去重和标准 Document 投影；未经等价证据保留上述最小业务差异。客户端和工具移除重复 query/snapshot/显示编号逻辑时仍保留各边界输入/响应验证；不把数据库权限、token 或存储移到 Agent/Frontend，不重建知识库。

### 7.3 多知识任务引用：稳定来源、单一校验

采用现有 API 已生成的 evidence_key 及真实 knowledge_base/document/version/point 身份；它按这些 ID、摘录 hash 与 asset hashes 计算，不由任务完成顺序编号。**统一 source_id=(snapshot_id, evidence_key) 的确定性编码**，作为官方 Document.id 或 artifact 中的来源键；child draft 与父最终文本引用该来源键，不再把各 child 的 E1/E2 当父答案全局身份。界面短编号只是该答案的显示标签，不参与后端判定。

每个必要关联明确区分：父 task ToolMessage.tool_call_id；child search ToolRuntime.tool_call_id；原 source AI message ID；snapshot_id；真实文档/version/point/evidence_key。当前 SafeCorrelation.task_tool_call_id 的错名应修正或移除；child 的父关联在标准 task 返回边界由官方父 toolCallId 建立，不借消息数量/显示名或裸 child ID 推断。相同来源可去重呈现，但保留必要的 task/search provenance；不同 snapshot 或不同版本不能覆盖。

具体简化：

1. search 工具返回安全文本＋官方 artifact，artifact 仅含 snapshot、安全来源对象/ID、必要检索限制与 child search 调用关联。私有视觉仍在临时 scope。标准 Document 的 metadata 可承载业务身份，但不得承载完整 transcript、task 生命周期或 image bytes。
2. child ToolStrategy 的模型草稿收敛为 summary、cited_source_ids、必要 limitations；来源对象来自工具 artifact，不让模型复制 evidence、snapshot、attempts、elapsed 再由前后端三处重判。child 后端校验来源确实取回、内容/页/视觉声明匹配，生成简洁已验证的结果及所引用安全 source records；业务无证据/部分失败是结果内容，不推导 UI task 状态。
3. Deep Agents 自动把结构化结果序列化为父 task ToolMessage。根最终答案 owner 按实际来源型返回结果及父 toolCallId 收集必要已验证 source records；处理多个匹配结果/后续波次，不限制单个名称/数量。它只校验最终答案引用存在、关联、snapshot/version 与页声明；不再执行 child 的完整研究预算/结果判断。
4. 最终引用发布以真实 final source AI message 关联一份完整、幂等替换的已验证 source 集合，或按明确记录 identity 的分片协议读取全部记录；本次选**一份完整 replacement**，沿官方 ui reducer，不采用 parts.find 第一份碰巧匹配。为避免依赖 converter 尚未支持的 source 变换，必要安全业务 metadata 可继续走官方 ui/data，缩减旧 knowledge_citations 契约；标准 source part 已可用时复用，不复制 converter。
5. 前端仅验证 wire 形状、当前 message/branch/source identity、实际 source 目标并安全渲染；不检查 tasks.length、不解析 child 研究 outcome、不判断 task 成败。Document/artifact 不保证自动成为 assistant-ui Source part；没有真实 URL 的私有文档继续显示已授权安全摘录/来源卡。当前 citation 点击只定位来源卡，不能宣称已有文档打开能力，不新增假链接或 raw path。工具过程可显示安全检索观察，来源展示不绑定 TaskTray 的生命周期。

多结果/无证据/部分失败规则：可用结果支持其实际引用的结论，失败任务的错误和限制单独说明；所有任务无证据则提供明确无证据回答，不借模型记忆补作知识事实。相同局部 E1 的旧历史仅在原单任务作用域解释，不混入新多任务键；无法确定归属则拒绝相关引用，不能数组拼接碰撞。不同任务可以各有不同 snapshot，引用保留具体 snapshot/version 并声明差异，不假装同一快照；同一检索一致性 scope 混入多个 snapshot 仍由检索 owner 拒绝。未知来源、冲突记录、错页号和部分无效引用不得变为已验证结论；安全修正限受影响最终答案，不阻塞公开检索过程或其他正常 task。

权限/私有数据保护、最终引用校验、可公开检索过程是三个不同职责。API 的鉴权/scope/manifest/asset 校验与视觉输出保护持续生效；最终知识答案在后端引用校验完成前不公开为已验证答案。根模型产生受校验 final candidate 时，必须在首 token 前由输出 owner 延迟该候选的公开发布，优先官方模型 streaming 控制/公开 middleware；发布验证后的真实 AI source 与 source data，再标 answer/terminal。不能指望 after_agent 撤回已流出 token。

公开 commentary、检索工具安全文本、非受保护的中间观察不受“整轮含知识 task” blanket gate。未分类内容仅在有明确受保护候选关联时暂缓，分类后可移动；不因 citation data 尚未出现就阻塞全部 child/根文字。UI 可以根据后端 authoritative pending/validated 注释显示最小待验证状态，但不建立第二套研究判定。实际 root/child stream 的来源分类与安全发布仍须 focused 验证。

### 7.4 私有视觉：必要保护与实现替代分开

明确现有业务保护：私有 image bytes 不进入公开消息、父 prompt、checkpoint、trace/error；只在允许的知识模型调用中使用；退出/超时/取消清理；来源、页和实际查看证明不能伪造。现有 sanitizer 同时丢 reasoning/encrypted/additional_kwargs 是实现方式；不能据此断言所有公开 reasoning 必须永久隐藏。encrypted 不作公开文本，非视觉调用中本已可公开的 reasoning 可在官方标准 block 支持及安全验证后保留，不把知识特例推广到全部 child。

当前视觉 awrap_model_call 使用 ModelRequest.override 临时加入标准 image block，并在 tracing_context(enabled=False) 与 callbacks=[] 隔离 context 调用模型。clear callbacks 会切断依赖这些 handlers 的 token/模型事件；其余普通 child 消息不因此保证完整或保证被遮断。响应完成后的 sanitizer 也不能单独证明流式过程中从未泄露。中间图像/受保护内容缺失来自后端路径，不能归责 TaskCard renderer；不为显示 reasoning 取消图像保护。

首选缩减方案：保留官方 compiled create_agent 直接供 Deep Agents 检查，通过官方 invocation context / ToolRuntime / ModelRequest middleware 引用调用内的临时视觉资源；按父 task/child search identity 隔离，runtime/context 不写入持久 state。沿既有 graph execution scope 提供 try/finally 生命周期，含取消/异常；before_agent/after_agent 只覆盖正常路径，不能单独替代取消清理。模型调用使用标准 multimodal block、tracing 公开扩展；按真实公开回调过滤安全输出，不重建流协议。

若官方 invocation context 与现有 task 的 context 传递、取消清理经过验证能够完成保护，则删除 PrivateVisualRunnable/visuals.py 的调用包装及 EphemeralVisualCache 的 ContextVar wrapper；仅留最小调用内资源容器。若不能证明官方传递/退出 hook 覆盖取消，则暂时保留一个窄 finally guard＋隔离容器，它唯一负责非持久 image bytes 的生命周期，不负责发现、任务状态或消息转换；不得永久保留整个知识 middleware 或为了省事清所有 child callbacks。

后续验证必须在同名知识子任务并发 3 的真实路径中分别生成不同视觉/证据与上下文；取消/失败一个只清自己的缓存；其他仍能消费匹配证据，任务结束均无残留；审批恢复只重取授权图像，不从 checkpoint 复活 bytes。ContextVar 名称相同、已写 finally 或单任务测试通过都不是并发隔离证据。若安全回调筛选仍有缺口，仅延迟对应私有视觉模型输出并保留工具/安全终结消息，不放宽保护、不新增通用隐私框架。

## 8. 审批、准确目标与动作唯一性

保留根 ApprovalPresentation 为唯一有效决定提交 owner，通过官方 useLangChainInterrupts、useLangChainRespond/useLangChainRespondAll，保留 typed contract、选择、提交中、失败重试、stale/conflict 与后端 claim/grant 校验。关联 Thread、checkpoint、interruptId、action.toolCallId 和实际官方响应目标，不按 task 名称/UI scope 猜。

Runtime TaskCard/ToolFallback 的通用 Approval 动作不天然适配既有业务 payload。优先使用公开基础组件组合省略重复动作：根普通 ToolFallback 的 Root/Trigger/Content/Args/Result/Error 保留，属于既有外部 ApprovalPresentation 的请求不挂 Approval；TaskCard 通过公开 base 的 actions 控制。唯一性按实际 interrupt identity 判断，不隐藏其他真正没有外部 owner 的必要动作，也不用 addResult 代替后端审批。

**不预设把所有根工具/历史包进额外 ReadonlyThreadProvider。** 根详情保持原 message/part scope；标准子会话用 MessagePartPrimitive.Messages 自带的官方只读作用域。只读不是 waiting/stopped 的判定；待处理 root/child 通过唯一折叠外入口可发现可操作，正常内容/错误仍显示。

[官方 Deep Agents HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop) 说明标准 child interrupt 可在父 updates 中冒泡并经父 Command 恢复。故先验证实际 CompiledSubAgent/私有 scope 下的 interrupt → 父官方响应 → checkpoint continuation。**当前 namespace=[] 不构成必须扩展任意 child namespace 的依据**；父响应能恢复则沿用现有协议。必要权限/action 读取若缺少 child pending 信息，沿既有安全 owner 最小补读；只有真实请求要求额外 namespace/作用域时才扩展准确目标的校验/接线，不把 child 伪改为 root、不支持任意 namespace 通用授权。

单/多 child 同时 interrupt、批准/拒绝、失败重试、取消、恢复、Thread 切换与旧 checkpoint 均须验证；同一决定仅一个有效 resume，提交成功不等于执行成功。保持原权限/grant 边界，恢复 config 同样受第 5.4 节约束；child 只读会话不新增发送/重试/取消入口。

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
| knowledge-research-contract.ts | 删除旧进度、task outcome/单任务 gate 和前端重复研究判定；缩为来源 wire/link 验证，typed source 按 owner 生成。 |
| knowledge-citation-text-part.tsx、knowledge-citation-text.tsx | 移除 tasks.length gate/首份 data 假设，替换最终来源关联；只保留必要安全来源展示，不做 task 判定。 |
| elements/thread.aui.tsx | 移除过程自研层，接 RunActivity/真实 TaskGroup；保留无关 Composer、附件、action bar/分支。 |
| Runtime fallback/group/reasoning 与新官方组件 | 同源可核验导入与完整依赖，核对 exports/版本并解决 transcript seam。 |
| Agent root 标记 | 官方 middleware/state/reducer＋既有 identity，不新增 child schema/状态机/runtime。 |
| middleware/factory、system_prompt/prompt.py、knowledge_researcher/prompts.py | 删除 task run_limit=1 和 once 策略、父/child 的 E<n> 全局引用及单结果数组配对假设；改用已验证 source_id。官方 max_concurrency=3 由服务端统一规范，其他真实预算保留。 |
| knowledge registry/schema/citations middleware | 用标准 artifact/Document 身份及简洁结构化结果替代 E 编号和完整结果重判；唯一后端最终引用校验，不只删数量判断。 |
| API retrieval/client 接入 | 保留最小 authenticated HTTP/检索差异，官方配置等价证明后替换可替代算法/投影；不转移 DB owner 或重建存储。 |
| knowledge_researcher 后端 | 保留必要检索/来源/视觉保护职责；替换 E 编号 registry、重复 ResearchResult/预算展示；按 7.4 删除或缩为唯一视觉 guard，不预先保留整目录。 |
| ApprovalPresentation/contract/backend policy/resume | 保留唯一 submit/安全校验，先验标准父 resume；有实际 scope 缺口才最小接线，统一执行 config。 |
| tests/e2e、样式、导出和长期文档 | 替换旧 UI 断言与专属 mocks，保留流/审批/知识证据，不改写旧通过记录。 |

后续顺序：官方来源/依赖/API 门禁 → 唯一根 Runtime/实际 Agent 的替代数据路线、task grouping、恢复验证 → 最小 root 标记及业务/审批组合 → 主过程/child 行为验证 → 删除已证明被替代的 source/注册/tests/styles/exports → owner 回归及长期文档。不留并行新旧入口、空 renderer 层或改名旧协议。本段是原则，不是本轮进入实施计划。

## 10. 前置门禁与验收矩阵

全部为**后续必须执行**；只读审查没有通过这些测试。source/版本/association/公开组合/生产并发/child 审批/checkpoint 未满足，阻止相应完成主张；不能靠私有 patch、近似自研 UI 或删除断言掩盖。

| 场景 | 必须观察到的结果 |
| --- | --- |
| 官方来源/types | 完整依赖、exports 一致、revision 可核验、目标发布包 typecheck，无重复 core/store。 |
| 实际标准 task | production 等价 compiled child/fixture 在唯一根得到 native messages；root call、snapshot/child、标记稳定关联，不按名称。 |
| custom AssistantMessage | TaskGroup 实际分派，ordinary/task 分离，无旧 toolUI/null renderer/专用卡抢占。 |
| Reasoning→Commentary→连续普通工具→审批→子任务→Reasoning→final | 一个整轮外壳，原顺序，每叶一次，reasoning 不算 tool。 |
| 纯文本/无 reasoning/空运行/首 token 前失败/legacy | 无空 panel/假消息/假成功；无 AI start 可呈现，内部标记无卡片。 |
| 临时未分类 | 外部→权威 commentary 后移入，无 latch/复制；真实 attention 持续，final 外部，公开过程不受 blanket gate；受保护 final candidate 延迟至后端校验。 |
| 多 source/empty/重复文字/多 final/reasoning merge/UI 重放 | 无下标持久身份、跨 source 串组、丢叶子，live/state 去重。 |
| Runtime complete，terminal 缺失 | managed incomplete；child 完成不等根完成，error/cancel/disconnect 真实，未知时长省略。 |
| 两种业务 child | 无新 name 分支/进度协议/专用卡；native 结果回父，知识 schema 只用于知识业务。 |
| 同名并发/乱序 | IDs 分开，B先完成不标错A；一失败其他继续，waiting/cancelled/done 区分。真实标准直接委派 ≥4，执行测量达到 3 且峰值不超 3；第 4 个延后不丢弃，后续波次继续；覆盖生产 stream/resume config。 |
| 实际原生嵌套消息/计数 | 验证实际输出及通用只读 fixture 的父子层次、document order、重复 ID scope；不为此新增生产嵌套委派，不扩大为未来全部深度能力门槛。 |
| 概览真实性 | 折叠外 Runtime TaskTray 按钮/弹出列表；无假 model/百分比/时间；settled≠全成功，不叫跨 Thread 全部后台。 |
| transcript 类型/业务 | 当前实际公开 text/reasoning/tools/来源/文件/图片不丢失；protected/未输出不制造，内部 data 隐藏；公开 slot 编译/scope 正确。 |
| 缺失 transcript | undefined 与 [] 分别验证；legacy 缺内容明确，无虚构结果/历史 mount timer。 |
| 根/child 审批 | 双折叠仍可发现操作，先验标准父恢复，再处理真实 scope 缺口；准确 checkpoint/interrupt/action，一处 submit；单/批量批准/拒绝按 contract。 |
| 重复/失败/stale/resume | 正确 retry/child continuation，一个有效 resume，无重复 Continue/Allow/Deny。 |
| hydrate/switch/disconnect/resume/edit branch | identity、来源、时间正确，无旧任务/选择残留，不串分支。 |
| 展开/主题/窗口 | stream/完成不覆盖用户选择；键盘/焦点/滚动、长 args/result、窄宽和浅深主题正常。 |
| 知识引用边界 | 多任务/同名/旧 E1 碰撞、乱序、多结果/后续波次、无证据/部分失败、不同 snapshot/version、未知 ID/错页号；后端唯一校验，前端不重判 task。 |
| 私有视觉/并发隔离 | 三个同名任务的缓存、证据、context 独立；取消一个不影响其他；checkpoint/traces/公开 stream 无 bytes，清 callbacks 的流式影响明确；不靠 ContextVar 推定。 |
| 服务端上限入口 | initial runs/stream/wait、protocol start、direct/协议 resume、可用其他 run 入口均生效 3；客户超额 config 不能绕过；普通工具占根图名额，非树级/跨 Thread 保证。 |
| 保留执行职责 | 实际工具、权限、标准回传、private visual 清理、root cancel/recovery 不退化，UI 成功不当工程正确。 |

复用更新 tests/e2e/tool-activity.spec.ts、approval-presentation.spec.ts、knowledge-subagent.spec.ts，补 generic concurrent fixtures；嵌套仅验证真实当前输出，生产未装配的嵌套能力不冒充已实现；删除旧专用卡断言。backend standard task 并发/stream/resume、知识业务、approval/root marker 各测 owner。fixture 产生真实标准委派/ui reducer/checkpoint/公开 runtime，不只填 UI 数组。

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

API owner 如仅改内部证据投影/检索接入，仍按其 AGENTS 执行 focused/unit/integration、ruff、mypy 与 lock 检查；真实数据库/知识服务验收另报，本轮不碰存储。

新 contract 采用既有 typed source→frontend 生成一致性检查，不新增 schema framework。四层证据分别报告：deterministic fixture、浏览器渲染/console/交互、真实 Agent Server 流式/checkpoint/provider、Windows Tauri WebView。build、一次 invocation、browser fixture 不外推原生或真实知识/工程正确性。

## 11. 文档、剩余验证门禁与完成定义

后续实施同步 Desktop architecture/frontend-engineering/design-system、Agent architecture、根 status/testing/changelog 的实际变化。纠正不存在的 TurnActivity 主张，记录 generic Task UI/TaskTray scope、root 注释、并发参数与范围、引用和审批 owner；不把待验收方案写成当前能力。代码改变后再 graphify update，本轮不更新图谱。

已确认的产品决定：Runtime TaskTray；TaskGroup/Card 的最小公开通用组合；服务端直接委派同时上限 3。这些不再进入待确认列表。剩余事项是设计的执行验证：

1. registry 已可下载，安装依赖闭包、目标包兼容、单实例、Windows 实际落盘和 typecheck 未执行；历史 404 不再是当前阻碍。
2. 公开 TaskGroup/Card/Messages 路线已经存在，不再要求等待未发布 renderer prop；其实际 scope、公开内容与结果/动作唯一性待验证。
3. 标准 task 的 Send/异步执行器静态链支持 config 方案；Server 全入口/恢复规范、实际达到峰值 3、取消/审批/恢复不重执行待测，不能宣称生产并发已实现。
4. child interrupt 先验官方父响应，当前拒绝非空 namespace 不构成扩协议结论；既有权限/action source 的实际不足才补最小接线。
5. 多任务稳定来源键、后端最终引用校验/首 token 发布边界、私有视觉 context/清理替代与并发隔离尚未验收；官方能力的具体传递/退出缺口若仍存在，只留相应最小业务实现。
6. root 的首 AI 前 start、source association、logical/transport 身份、权威 terminal、异常/取消、branch/checkpoint/resume 仍需真实测试，Runtime 自动 complete 不代替 terminal。

迁移完成须有：可核验官方组件/依赖、唯一 runtime 下原生 task 与 root 标记、真实最大并发 3 的生产路径证据、多结果来源与保护、适用 owner 回归、旧专用 source/注册/推断/契约实际删除且无并行入口、长期文档一致。官方路径若实测有缺口，明确最小差异和阻碍，不扩大为调度/证据/通信框架。

本轮只交付本 spec 修订，等待审阅；不安装、改生产代码、执行迁移或自动进入实施计划。

## 12. 本轮审查与文档验证记录

2026-10-10 已完成 local/remote tree 核对、实际引用/调用链、官方页面/registry、published npm/Python 源码与本地 lock/source 的静态审查。下载只在仓库外临时目录；没有安装产品依赖、改生产代码、启动 prototype 或执行应用测试。读取 tests 不算测试通过，源码分析不算生产 runtime 验收。

本轮执行 `pwsh -NoProfile -File scripts/check-docs.ps1` 通过，仅有现有 status/testing 长文档提醒；受影响 spec 的 `git diff --check` 通过。第 10 节的 typecheck、unit/build/E2E、生产等价委派峰值/恢复、真实知识服务/模型、原生 Tauri 均未执行，不能外推为通过。

本轮重跑 `pwsh -NoProfile -File scripts/tests/check-docs.ps1` 失败：`Valid fixture exit code. Expected '0', got '1'.` 静态对照确认其 requiredDocuments/New-ValidFixture 只列至 ADR 0013，而 checker 要求 ADR 0014/0015/0016 及导航；此独立 fixture 不包含本 spec。本轮未修改该脚本，不声称全部文档测试通过。
