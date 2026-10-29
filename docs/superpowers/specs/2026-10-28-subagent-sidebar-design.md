# 子智能体统一展示、只读侧栏与证据回传链路退役设计

日期：2026-10-28。状态：已按当前会话授权实施；focused 验证与未执行门槛见对应 Plan 的实施交付记录。

本次实施涉及 Desktop Frontend、Agent Server 与 documentation/testing，包括共享过程展示及专用证据回传链路退役。Agent Server 继续拥有调用、消息、checkpoint、运行与审批事实，Tauri Core、Business API 和 MCP Provider 不因这些调整获得新职责。

## 1. 最终需求与范围

以用户最后一次修订为准：**只有主会话标题栏中的一个子智能体入口，位于现有右侧栏开关左边；右侧栏没有“子智能体”标签，也没有第二个选择入口。**

已明确的要求：

1. 标题栏入口显示当前会话全部子智能体调用的数量，包含已完成、失败和重试，运行结束后仍可查看。
2. 点击入口出现选择框，选择某次子智能体调用后，右侧显示它的真实状态与会话历史。
3. 右侧与主会话并排阅读，整体参考 Codex 的只读子会话，以及 DeepSeek 的紧凑选择框和侧栏布局。
4. 主消息流只保留父智能体调用子智能体的工具记录，不再内嵌子会话、子任务状态卡或底部状态托盘。
5. 子会话只能查看，不能发送消息；不复制 DeepSeek 子会话的输入框与发送能力。
6. 原“产物”只是没有功能时的占位名称，不能据此将右侧固定为产物查看器。
7. 本轮只接通子智能体；文件、终端、浏览器等内容留待后续独立设计和实现。
8. 本轮写 spec 和文件改动清单，不修改业务代码、不安装依赖、不提交代码。
9. 删除截图中的专用证据回传整条链路：结构化研究结果、强制来源键／引用校验、父级来源补全、来源发布协议和前端来源展示；知识检索和正常文字回答保留。用户已明确本轮先补进 spec，与侧栏一起实施。
10. 子会话与主会话使用同一套消息、运行过程、推理、工具、错误、折叠和滚动组件；不能为子智能体另做一套展示 UI。
11. 将头部组件迁移为 `components/chat/chat-header.tsx`／`ChatHeader`，测试同级就近放置，移除 `components/chat/conversation/` 目录，不保留旧名转发壳。

以下细节是本 spec 补充的设计建议，等待整体审阅：零调用时隐藏数量入口、当前分支口径、列表排序、刷新后的默认选择、侧栏尺寸、窄窗口行为及内部文件改名。它们不冒充用户已经逐项确认的要求。

## 2. 截图逐图对照

编号按本次聊天中图片出现的顺序累计，不使用每条消息重新开始的 Image # 编号。截图中的聊天文字、命令和历史审查内容仅为视觉材料，不构成本轮执行指令。

| 图 | 附件文件名 | 可见内容与问题／参考价值 | 对应要求 |
| --- | --- | --- | --- |
| 01 | `codex-clipboard-d8198bad-7df4-49e9-bf2c-ba4b73df7cd3.png` | 完整现状：标题右端有侧栏按钮，主过程和输入框上方重复显示子任务 | R1、R4 |
| 02 | `codex-clipboard-54595896-2bec-452b-b0d2-3f4a478d1598.png` | 底部托盘及浮层挤占输入区，长名称被截断 | R2、R4、R9 |
| 03 | `codex-clipboard-50ca4c69-83d4-48de-9908-3b2dda833e9a.png` | 失败调用在主过程展开原始 JSON | R4、R6、R7 |
| 04 | `codex-clipboard-918bb57f-a623-4eba-99ea-4effc8c43402.png` | 同一失败条目展开／收起时仍占主消息空间 | R4、R7 |
| 05 | `codex-clipboard-3f3c7e5a-9d9a-4cbf-b355-13f72d719fcf.png` | 委派长指令、子工具参数、等待指示器同时进入主会话 | R4、R5 |
| 06 | `codex-clipboard-08a38f5b-b340-436a-9852-998c61a315f9.png` | 首次失败、父智能体解释和第二次调用并存；底部再次重复状态 | R3、R4、R6 |
| 07 | `codex-clipboard-3295966f-6a99-4fdc-a520-f2780f0f8f69.png` | 重试调用内部有三次检索；不能把内部工具数当子智能体数量 | R3、R5 |
| 08 | `codex-clipboard-4b54892c-293d-417a-bdd2-4420a366327f.png` | 子调用完成后仍展开长历史；底部出现英文汇总 | R4、R5、R6 |
| 09 | `codex-clipboard-eb19944c-8540-4716-972a-f442edc5b3fc.png` | 大段结构化正式返回和 source ID 挤满狭窄卡片；用户后续重新引用本图，要求删除完整证据回传链路 | R4、R5、R9、R12 |
| 10 | `codex-clipboard-f32b9020-58b9-4899-bb7b-0bf57942aba2.png` | 真实工具参数／返回需要可检查，但应放到子会话详情 | R4、R5 |
| 11 | `codex-clipboard-45100fe7-72a1-4962-8e2b-4a3f8c892343.png` | 正式返回和后续调用并存；主区阅读被打断 | R3、R4、R5 |
| 12 | `codex-clipboard-850620d0-2518-4c41-8900-2f085e95849d.png` | 主区展示长 JSON/HTML；底部列表出现五条调用及隐藏更多 | R2、R4、R9 |
| 13 | `codex-clipboard-fe76a004-2cd2-49b9-bbe2-e34c996939dd.png` | 父答案已经出现，底部任务浮层仍遮挡阅读；文字计数与 UI 计数需区分来源 | R3、R4、R6 |
| 14 | `codex-clipboard-89608a2e-e702-4427-b788-f9b62ee51693.png` | “2 个子智能体”紧凑入口 | R1 |
| 15 | `codex-clipboard-040ba1c1-7f6c-4eaa-9b5e-57050c1578ac.png` | 选择框包含名称、任务摘要、状态、时长和打开箭头 | R2、R6 |
| 16 | `codex-clipboard-d8af33cc-7d4f-48a7-ad78-ae72fc7fc4ce.png` | hover 行和“在侧边栏打开”的明确动作 | R2、R8 |
| 17 | `codex-clipboard-08f16ad0-b2b9-4f83-b34c-d046ab2ec334.png` | Codex 只读历史，独立标题、状态、工具过程 | R5、R8；顶部子智能体标签不采用 |
| 18 | `codex-clipboard-de354ae8-10c1-42bb-84e3-e73f705aa50a.png` | DeepSeek 主会话与通用右侧工作区域并排；原“产物”命名被纠正 | R5、R10；文件／终端／浏览器本轮不接通 |
| 19 | `codex-clipboard-f5082772-fcb1-4fe1-902a-d2acec2c8470.png` | Codex 主会话与子会话同时阅读，右侧无输入框；后续重新引用，明确过程展示应与主区共用 | R5、R8、R11；顶部标签不采用 |
| 20 | `codex-clipboard-c2dafcb0-e78d-4bac-8a55-6e175c61e63a.png` | DeepSeek 子会话与主会话使用相同消息和过程组织；后续重新引用，强调不做专用子智能体 UI | R5、R11；其子会话输入框、发送按钮明确排除 |
| 21 | `codex-clipboard-f9ef9c1e-22a9-4b74-93bf-775c7e1cff6a.png` | 紧凑调用选择框样式补充 | R2 |
| 22 | `codex-clipboard-953faf7b-6937-4498-b19c-be11aed42bbe.png` | Codex 用列表定位不同子会话，已完成记录仍可查 | R2、R3；不另建侧栏列表页或侧栏标签 |
| 23 | `codex-clipboard-a492a487-7aca-4dc4-8e70-ba669670ccdb.png` | 选中后完整只读会话和独立滚动 | R5、R8 |
| 24 | `codex-clipboard-6599541e-0076-40a2-b21a-0ba641ae2d33.png` | 从数量入口展开同一选择框 | R1、R2；最后修订后此入口仅保留在主标题栏 |

图片中的 token 用量、模型、可继续对话、多标签加号、全屏及返回列表等控件，不因参考图片存在就自动成为本轮功能。

## 3. 当前实现证据与问题边界

本节来自本轮只读源码核对，没有运行新的 UI、原生或真实模型验收。

| 当前事实 | owning source | 设计影响 |
| --- | --- | --- |
| 会话标题与 `PanelRight` 开关位于 `ConversationHeader` | [conversation-header.tsx](../../../apps/desktop/src/components/chat/conversation/conversation-header.tsx) | 新入口应放在此处，不是全局含窗口控制的 `app-title-bar.tsx`，也不是左侧主导航开关 |
| 右侧为 `@artifact` slot，目前只是 Empty 占位 | [(chat)/layout.tsx](../../../apps/desktop/src/app/(chat)/layout.tsx)、[@artifact/page.tsx](../../../apps/desktop/src/app/(chat)/@artifact/page.tsx) | 没有真实产物功能需要搬迁，但必须明确更新命名、布局和回归断言 |
| 真正的主消息消费者是 `RootAssistantMessage → Segment → TaskGroupContent` | [run-activity-presentation.tsx](../../../apps/desktop/src/components/chat/run-activity-presentation.tsx) | 仅更改 registry 的默认 TaskGroup 不会完成产品迁移 |
| `RunActivityHost` 单独挂载底部 `TaskTray` | 同上 | 必须移除这处产品挂载，不能只隐藏主消息卡片 |
| `task-presentation.tsx` 已能按官方 task call ID 获取 scoped 子会话 | [task-presentation.tsx](../../../apps/desktop/src/components/chat/task-presentation.tsx) | 迁移现有详情 reader，不重造消息累加器或额外 child runtime |
| 已使用 `useMessages`、`useValues`、官方 converter 与 `ReadonlyThreadProvider` | 同上 | 保留真实子工具参数、返回、error、原始历史与内容 renderer |
| TaskTray 读取官方 `thread.tasks`；它来自带嵌套会话的工具，并包含嵌套 task | [agent-status.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/agent-status.aui.tsx)；已安装 core 的 `store/scopes/task.ts`、`store/clients/thread-tasks.ts` | 不把数组长度无条件当作全部真实子智能体数量，也不依赖有缺失风险的自动附挂 transcript 才发现调用 |
| 单一根 runtime 已覆盖会话 header、页面和右侧 slot 的上层 | [MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx) | 可以共用同一数据源，仅上移必要的展示上下文 |
| 当前子消息使用专用 `TaskMessage` 和较小字号，没有走主区完整过程 composition | [task-presentation.tsx](../../../apps/desktop/src/components/chat/task-presentation.tsx) | “主子过程共用 UI”当前尚未实现，不能只搬动 TaskCard 就声称完成 |
| 当前 Run Activity 中间件明确跳过嵌套 graph namespace | [run_activity.py](../../../apps/backend/agent-server/app/agent/params/middleware/run_activity.py) | 需要同源 scoped 运行事实，不能复用父记录冒充 child 的过程和计时 |
| 子研究员强制 `ToolStrategy(KnowledgeResearchDraft)`，专用校验生成 `KnowledgeResearchResult` | [definition.py](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py)、[middleware.py](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/middleware.py) | 截图 JSON 来自实际结构化输出，不是单纯的前端格式问题 |
| 父 `KnowledgeCitationsMiddleware` 补 `verified_sources`、校验父答案并发布 `sources` UI 消息 | [knowledge_citations/middleware.py](../../../apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/middleware.py) | 完整退役需同步删除子／父／协议／前端消费者，而不是仅隐藏 result |

锁定依赖核对：`@assistant-ui/react=0.15.27`、`react-langchain=0.0.36`、`@langchain/react=1.0.32`、JS SDK `1.9.31`。本轮不升级这些依赖。

本地 SDK 已有 checkpoint 消息发现、历史 namespace 解析和 scoped selectors；这证明有官方读取接口，不证明所有多轮、重试、嵌套和重启场景已通过本设计的验收。发现记录中的时间可能在 hydration 时生成，不能直接当作真实历史耗时。

截图中的失败与重试不能只凭界面认定根因。按新增要求，专用证据输出、校验及对应 prompt 将退役；这不会证明知识检索算法、服务或模型正确性已经修复。检索算法、请求重试、scope、预算和工具权限继续属于既有 owner。

## 4. 方案选择

| 方案 | 取舍 | 结论 |
| --- | --- | --- |
| 把子会话接入现有右侧区域，使用主标题栏唯一选择入口 | 保持主会话与详情并排，复用布局和官方 scoped reader；需要调整现有占位命名 | 采用 |
| 为子智能体再增加第三列 | 同时占用左导航、主会话和两个右侧区域，窄窗口阅读受损 | 用户选择共用右侧栏，排除 |
| 在右侧保留“子智能体”标签及选择框 | 形成两个入口或多标签管理；与用户最后修订冲突 | 排除，不能作为隐藏后备方案实现 |

右侧将按通用侧栏命名；本轮只有所选子智能体的详情内容，不建立通用 session 管理器、工具注册平台、文件浏览器或终端框架。

## 5. 界面与交互要求

以下为结构示意，数量和名称仅是设计示例：

```text
┌──────────────────────主会话────────────────────┬──────────右侧栏──────────┐
│ 会话标题                [3 个子智能体 ▾] [侧栏] │ 知识库研究员 · 调用 2  [×] │
├───────────────────────────────────────────────┼──────────────────────────┤
│ 用户消息                                      │ 只读 · 运行中            │
│ 父智能体过程                                  │ 本次委派指令             │
│   调用子智能体 · knowledge-researcher          │ 子智能体消息与工具过程   │
│ 父智能体回答                                  │                          │
│                                               │ 独立滚动                 │
│ [主会话输入框]                                │ 无输入框                 │
└───────────────────────────────────────────────┴──────────────────────────┘
```

数量入口展开的是调用选择框；右侧标题是普通标题，不能点击打开另一份选择框。关闭按钮只收起右侧栏。

### R1. 主标题栏唯一入口

非空会话的排列：`会话标题 … 项目恢复控件（如需要） | N 个子智能体 ▾ | 右侧栏开关`。子智能体入口必须紧邻右侧栏开关左边，项目恢复控件不能插入二者之间。

- 保持现有会话标题栏 `h-12`，不把入口放到带最小化／最大化／关闭按钮的原生窗口标题栏。
- `N > 0` 显示入口；建议 `N = 0` 隐藏。hydration 未完成不先显示假“0”，更不能显示上一会话数量。
- 入口仅显示数量和展开箭头；不在这里轮播某个任务名称、耗时或失败汇总。
- 计数表示调用实例数量，Tooltip／选择框说明为“当前会话的子智能体调用”。短文案仍保留用户要求的“N 个子智能体”。
- 标题可缩短；右侧两个操作保持可见、可聚焦，文本 flex 路径设置正确收缩约束。

### R2. 选择框

- 点击、Enter 或 Space 展开同一 Popover；在主标题栏入口下方、向右对齐，不再从输入区上方弹出。
- 每行显示状态图标、子智能体名称、任务摘要、同名调用的稳定序号、必要的轮次提示与打开箭头。状态同时有可读文字，不能只靠红绿点。
- 名称一行、任务摘要最多两行；长文本在选择框内截断，选中后右侧能查看完整任务指令。不存在任务摘要时显示“任务描述未提供”。
- 整行都是“在侧栏查看此调用”的单一动作，箭头不创建另一个嵌套 button。
- 当前选中行有明确选中样式与可访问语义。点击当前选中行同样重新打开侧栏并定位该会话，不重复读取或启动运行。
- 列表按主会话消息顺序排列，同一消息内按原工具调用顺序；嵌套调用在父项下缩进。状态变化不重排，不抢走正在阅读或键盘操作的行。
- 超出可用高度时列表内部滚动，所有记录都可到达；不保留“只显示 4 个”的不可见截断，也不伪造更多数量。
- 选择成功后收起 Popover、打开右侧栏并显示对应会话。点击外部／Escape 收起选择框并归还焦点。
- Popover 中允许显示该调用的状态，属于显式展开的选择界面；主消息流不再显示独立子运行状态。
- token 用量、模型、推理档位、真实时间未由当前官方数据源可靠提供时，直接省略，不能从父模型或字数估算。

### R3. 数量与身份

- 用户确认统计当前会话全部调用，跨轮次保留，不随本轮结束清零。
- 本 spec 建议“当前会话全部”定义为官方 runtime 当前选中分支可达历史中的所有真实子智能体调用，不跨会话、不扫描已经离开的历史分支。切换分支后重算对应历史的数量；不把另一个分支的选择带过来。
- 同类型子智能体调用三次就是三条记录，包括失败后的第二次、第三次委派。内部三次 `search_knowledge` 仍只属于对应的一次子智能体调用。
- 同一调用先收到工具流、后收到 discovery／history／hydrate 数据，仍只计一次；运行状态更新不是新调用。
- 身份由连接、Thread、原始调用 owner／父链和真实 tool-call ID 共同限定；namespace 使用官方解析出的值。不能使用名称、任务文字、数组位置或本地生成 UUID 替代调用身份。
- namespace 在官方解析后更新，只更新同一调用的读取目标，不能因此增加数量或丢失选中项。
- 嵌套子智能体只在官方当前历史已经可达时计入；总数包含已确认的各级真实调用，层级提示避免误认普通工具。不能为了补全计数而遍历订阅所有子会话。
- 发现／历史读取失败显示“子智能体记录暂不可用”等准确状态，不能伪装为空列表或从模型文字补出调用。大规模历史未完整可达时不得把部分数量标为全部；此为验收门槛。

### R4. 主会话只保留委派工具记录

- 在原工具调用所在位置保留紧凑记录，例如“调用子智能体 · knowledge-researcher”。这是同一个父工具调用的呈现，不追加假助手消息。
- 该记录不展开子会话，不呈现子运行 spinner、成功／失败图标、耗时、子工具列表或正式返回 JSON。
- 可按原工具详情机制查看本次父调用的输入参数；不将 child result 再次作为大段主消息输出。右侧只通过同源消息 renderer 展示 child 的正常最后答复，没有独立正式返回面板。
- 按用户最新“只保留主标题栏入口”的决定，本 spec 不额外在工具记录中放“打开子会话”按钮，选择查看对象统一经过标题栏。
- 移除 `RunActivityHost` 中产品使用的 TaskTray，主会话输入区上方不再出现“tasks done”“failed”或某个子调用的浮层。
- 根 Run Activity、父智能体自己的推理／说明／普通工具、Todo、审批和最终回答仍按各自原有 owner 呈现。知识专用来源卡和引用增强按 R12 退役；普通 Markdown 链接不受影响。父智能体自然语言中提到某个子调用的结果，不通过文本过滤器删除。
- 普通工具仍可按其现有契约显示工具状态；本条限制针对子会话状态展示，不把所有工具降级为无状态文本。

### R5. 右侧只读详情

- 右侧没有“产物”标题、子智能体标签页、数量入口、下拉选择框、加号、返回列表页或每个子调用单独的 tab。
- 顶部为选中调用的实际名称／任务标题、只读说明、真实状态，以及本侧栏的关闭按钮。完整任务指令可在正文首部阅读，不用长 prompt 填满标题。
- 正文使用与主页面同一套 transcript 和 Run Activity：真实委派输入按同一用户消息组件展示，过程、reasoning、内部普通工具、错误和最后答复按同一消息与过程组件展示。见 R11。
- 删除“返回给主智能体的结果”额外折叠区，不用另一块 JSON 或结果卡重复展示最后答复。知识子智能体最终给父智能体的是正常文字，不再是证据结果封装。
- 普通内部工具参数／结果保留在共享工具详情中按需展开；不再创建独立子智能体 result renderer，也不生成后端未公开的推理或中间消息。
- 长 Markdown、表格、代码和长 ID 由右侧内容容器局部滚动，不能撑宽整个窗口；不把 JSON／HTML 字符串未经许可作为 HTML 执行。
- 主区与右侧独立滚动。右侧在底部时跟随流式追加；用户上滚后保持阅读位置，出现“回到最新消息”控件。切换子会话恢复同次打开期间的阅读位置，不影响主区位置或草稿。
- 选择框外不再提供切换子会话的第二入口。用户想看另一个调用，返回主标题栏入口选择即可。

### R6. 状态与耗时

| 展示状态 | 必须有的事实 | 文案／行为 |
| --- | --- | --- |
| 正在加载会话 | 详情读取尚未完成 | Skeleton/Spinner 与加载说明，不能把空数组直接显示为“无历史” |
| 运行中 | 当前匹配调用有权威运行证据 | 显示运行中；存在可信起点时才走时钟 |
| 等待处理 | 匹配的官方 interrupt／requires-action | 显示等待主会话处理；不在右侧批准或 resume |
| 已完成 | 当前调用有真实 terminal 成功事实 | 固定终态，不再累计耗时 |
| 运行失败 | 当前调用的官方工具错误／incomplete error | 展示安全原因；不从 JSON 中某个业务字段猜运行状态 |
| 已取消 | 匹配调用有明确取消事实 | 显示已取消；只有父流停止不足以认定每个 child 已取消 |
| 状态未确认 | 运行流中断、状态冲突或终态缺失 | 停止无期限计时，保留已确认历史，允许安全重新读取 |
| 会话读取失败 | scoped 读取失败 | 错误与运行状态分开显示；“重新读取会话”只读、不重跑 |

执行完成不等于答案已验证。新的知识子调用不再产生专用 `outcome` 结构；正常文字可以说明未找到内容或服务不可用。前端不以文字或 JSON 业务字段判定运行状态，也不能只凭 discovery 的 `complete` 忽略同一调用实际的 ToolMessage error。

同一次调用的父 task 记录、官方 discovery 与 scoped tool state 按真实身份关联；有冲突或缺少可判定依据时显示未确认，不以到达顺序或父 Run 完成覆盖 child 失败。源码已经按 call ID 补读 `ToolMessage.status` 的行为必须保留。

只显示有可信原始计时的耗时。没有历史起止时间时省略耗时，不能用重开侧栏时的时间或 SDK hydration 生成的 `Date.now()` 计算出假执行时长。运行终止后不继续跳秒。

### R7. 选择、关闭、切换与恢复

| 用户动作／事件 | 期望行为 |
| --- | --- |
| 第一次主区出现子调用 | 更新标题栏数量，不自动打开侧栏、不抢焦点 |
| 从选择框选 A | 关闭选择框，打开右侧，读 A 的详情 |
| 从选择框选 B | 同一侧栏切到 B，不叠加窗口或标签，不修改主消息与草稿 |
| A 失败、B 仍运行 | A 保留失败，B 仍显示运行；总数不变 |
| 关闭侧栏 | 只关闭展示和本侧栏详情订阅，不发送 cancel／END／resume，不清除记录 |
| 再点右侧栏开关 | 当前会话仍有合法选中项则恢复它；否则显示“从标题栏选择一个子智能体查看会话”的 Empty |
| 关闭 Popover | 不关闭已打开的侧栏，不修改选中项 |
| 父运行结束 | 侧栏维持用户当前开闭选择，数量和记录仍可查看 |
| 切换到另一 Thread | 立即隔离旧详情与选择框；读目标 Thread 的官方历史，不展示旧 Thread 的消息或计数 |
| 同次应用生命周期切回原 Thread | 内存中仍有效的 UI 选择可恢复；所有状态与消息仍从官方 runtime 读取 |
| 刷新／受控重启 | 从官方当前格式 checkpoint/hydration 恢复调用列表及详情可读性；选中项本轮不持久化，默认重新从标题栏选择 |
| 切换分支、连接代次改变或所选记录消失 | 清除不匹配的选择，卸载旧 scoped view；不得自动跳到其他同名调用 |
| 详情迟到 | 校验当前连接、Thread、调用与 namespace；旧目标的结果不能替换当前内容 |

刷新后的“历史可读”是验收要求，不等于承诺本地开发服务在断电／任意硬杀下保存最后 checkpoint；持久化保证仍属于 Agent Server deployment scope。

### R8. 只读与审批

- 子会话没有 Composer、发送、编辑、重新生成、继续对话、独立停止、改变模型或推理档位的操作。
- 既有只读复制／展开能力可以保留；复制不能变成执行命令、重试工具或再次调用子智能体。
- 主会话现有 Composer 是唯一用户发消息入口；主会话 Stop 继续遵循现有根运行契约，侧栏不改变其语义。
- 审批仍由 `ApprovalPresentation` 的唯一可操作入口处理；右侧子工具即使携带 approval prompt，也只能展示等待信息，不能渲染第二套可提交控件。
- 不从只读子树调用 `respond`、`respondAll`、`addResult`、`resume`、END 或新 run。主会话的合法审批／恢复不得因移除原 TaskCard 而失联。

### R9. 尺寸、主题与可访问性

- 风格延续现有 Design System：semantic tokens、字号、图标、边框、焦点态、浅色／深色／系统主题；不照搬参考产品品牌与固定颜色。
- 主会话保持现有内容最大宽度与 Composer 尺寸规则。建议对话内容可用宽度至少 `56rem` 时双栏，初始主区 60%、右区 40%，主区至少 `24rem`、右区至少 `22rem`，允许拖动但不得互相挤压到不可读。按当前 Resizable 官方 props 实现并验收，不抄不匹配版本 API。
- 内容区小于 `56rem` 时建议使用现有 Sheet 从右侧展示详情，宽度不超过 viewport；不把两个狭窄 transcript 强塞并排。折叠的左导航仍按现有规则工作。断点以实际聊天内容容器为准，不只看包含左导航的窗口总宽。
- 模态窄屏中先关闭详情再从主标题栏切换查看对象，避免增加第二个入口。宽窄切换不能出现两个相同详情或重复的本侧栏订阅。
- 选择框建议宽 `24rem`、最大不超过可用 viewport；最大高度取 `24rem` 与可用高度较小值。侧栏 header 沿用 `h-12`。
- 验收 1440×900、1024×768、1920×1080、390×844，以及 Windows 100%／125%／150% 缩放；390px 是响应式回归，不代表移动端产品承诺。
- 状态具备文字与图标，输入入口有可访问名称，菜单和关闭操作可用键盘完成。当前选择正确标记，焦点归还来源明确；动态消息不逐 token 重复朗读。
- 关闭侧栏后焦点返回主标题栏右侧栏开关；选中菜单项后的焦点放到侧栏会话标题。宽屏侧栏不抢焦点、不圈住主会话，窄屏 Sheet 遵循组件原有焦点管理。

### R10. 通用侧栏与未来功能边界

本轮用“右侧栏”／“子智能体会话”的中性文案替换“产物”。内部建议将 `@artifact` 改名为 `@sidepanel`，对应组件归入 `components/chat/sidepanel/`，保持公开 `/` URL 和 App Router Parallel Route 机制。

只有本轮接通的只读子会话可交互。文件、终端、浏览器、更多工具、tab 加号、全屏、打开外部窗口均不放假按钮或可点击占位。以后增加内容类型时再设计真实功能与权限，本轮不为了未来工具新建通用注册表或可写子会话 session。

### R11. 主子会话共用展示，不做子智能体专用 UI

- 同一 `UserMessage`／助手消息 composition、Markdown、Reasoning、Run Activity、Tool Group／Tool Fallback、文件／图片、错误与折叠组件，分别在根 scope 与所选 child scope 使用。字号、间距、消息列、状态文案和过程折叠规则同源；不能复制样式后宣称共用。
- 在现有 `thread.aui.tsx` 和 `run-activity-presentation.tsx` 中提取／开放通用的 transcript 展示组合和只读参数，供主区和侧栏同时消费。不存在一份 child 专用的小字号 `TaskMessage`、child-only 思维链或第二套消息组件映射。
- 同一个消息与过程 renderer 以真实 scope 输入运行。主区读根事实，右侧读选中调用的真实消息、生命周期和同源 Run Activity 记录；root/child 不共享选中消息、计时、折叠选择或滚动位置。
- scoped 消息的官方转换负责格式适配；薄的 scope 适配器可以存在，但只能绑定数据源与只读 capability，不能成为独立的 child renderer、消息累加器或状态机。
- 右侧复用主页面的“处理中／用时”、过程／最终回答分离、reasoning／工具折叠及最新消息定位。只有真实对应的 child 事实才能驱动状态和耗时，不能用父运行开始／结束或本地挂载时间代替。
- 当前后端没有为 child 生产同源过程事实，因此本次需要扩展同一个 `RunActivityMiddleware` 的显式 scope 支持。根模式继续只管理根；child 模式由官方 task 调用边界赋予真实调用身份，输出相同 typed `RunActivityRecord`，通过原官方 `ui` reducer 与 scoped state/channel 传递。不得简单删去嵌套 guard 后让父记录流入所有 child。
- 在现有 `ActivityIdentity` 增加同源字段 `task_tool_call_id`（wire 为 `taskToolCallId`）：根记录为 null，子记录为实际委派的 tool-call ID；与官方 scoped namespace、Thread、logical Run、transport Run、分支及真实消息 ID 一起关联。logical Run 仍来自当前 server-authoritative context，不为展示另造 Run。字段从 Python authority 导出，生成器、前端 validator、facts provider 和测试同步更新，不手写另一份 child presentation schema。
- 真实 task 身份在现有官方委派 tool middleware 边界取得，经仅调用期间有效的 context 供同一 RunActivityMiddleware 的 child 模式读取；嵌套与并发按实际调用上下文隔离，finally 恢复 context。不能包装／替换 CompiledSubAgent runnable、改变 graph 返回协议，或仅凭模型文本指定 task identity。
- child `ui` 运行记录与 child messages 必须在同一 scope 转换／渲染，不只读取 messages 后丢弃 activity 分类；不能将 root `ui` 记录注入 child。所有已注册的子智能体都走同一展示契约，不为 knowledge-researcher 硬编码特殊 UI。
- 只读差异只影响 capability：不挂载 Composer、编辑／重新生成、反馈写入、单独 Stop、审批提交或模型选择。主区原有发送／审批仍属于根 runtime。复制、工具展开等纯查看操作使用同一组件。

### R12. 删除专用证据回传整条链路

新运行的数据通路收敛为：`search_knowledge 的安全检索内容 → 子智能体正常文字答复 → 官方 task 文字结果 → 父智能体正常汇总`。右侧显示真实子会话中的同一文字答复，不再新增一份结果封装展示。

必须退役的部分：

1. 子模型 `KnowledgeResearchDraft` 的 ToolStrategy、伪结构化输出工具、强制 `summary/cited_source_ids/limitations` 及 `KnowledgeResearchResult` 的 `outcome/sources` 封装。
2. `KnowledgeEvidenceValidationMiddleware`、引用键正则／引用顺序校验、`validate_research_result`、专用 `page_claims.py` 以及仅为回传来源构造的 source ledger。模型输出不再经过该证据验证器重写。
3. `source_id_for`／`KnowledgeSource` 这类专用于来源回传的二次 identity；检索工具不再向模型强制提供或要求逐字复述 `[snapshot_hash:evidence_key]`。必要文档名、真实页码和原文摘录可以作为正常检索内容。
4. 父 `KnowledgeCitationsMiddleware` 中的结果 JSON 解析、`verified_sources` 补全、引用／页码检查、专用来源错误替换，以及为引用校验强制的父回复 nostream。自然语言答复遵循原有 runtime 的流式契约。
5. `SourcePresentation`／`ValidatedSource` 的 Python 生产契约、`sources` UI 发布、对应生成 TS 类型、前端 source parser、`SourceDataUI`、`SourceTextPart` 和来源卡／长来源键替换逻辑。
6. 主／子 prompt 中必须返回稳定来源键、要求父模型解析证据数组／引用编号的指令；专用旧测试样本、断言和仅为该协议保留的兼容读取路径。
7. 通用展示层额外的“返回给主智能体的结果”折叠区。不能把被删除的内容改名“原始证据”后放到另一个位置。

这项删除的技术结果是：不再提供该专用的机器引用／页码核验和来源卡能力，也不再将正常文字包装成“系统已验证的引用”。知识检索仍按真实返回回答，缺内容／失败时准确说明，不以来源字段缺失将可用文字回答改写为“证据未通过验证”。

保留并在拆分时验证的职责：

- API 的摄取、索引、文档和图像数据、检索算法、业务 scope／snapshot 校验、身份认证与安全响应校验；不删除知识库文件、数据、数据库或用户历史。
- Agent 的唯一 `search_knowledge` 工具、官方 `create_agent → CompiledSubAgent` 注册、只读工具白名单、搜索与模型预算、截止时间、有限请求重试和真实工具错误。
- 检索请求必须保有的 snapshot／调用关联与受限 metadata，但将检索 artifact 减为内部必要信息，删除完整来源数组回传；不保留一套隐形证据 ledger。API 原有 evidence DTO 是检索输入契约，不等同于退役的 child→parent 输出协议。
- 图片临时缓存、图像与本次检索的真实关联、请求局部注入、禁写 checkpoint／trace／UI 的保护和 finally 清理。当前 `KnowledgeCitationsMiddleware` 同时持有 `private_visual_session()`：删除它之前，必须将这个独立生命周期职责拆回现有知识模块的窄官方 tool middleware；不能连带破坏图片检索或改为持久化图片字节。
- `KnowledgeDeadlineMiddleware` 的响应净化和错误脱敏与证据审核不是同一职责，继续保留并调整文案；不因删除 `KnowledgeResearchDraft` 顺便关闭秘密／图片字节保护。
- 服务端 UI／Run Activity、审批和客户端 state-write 的防伪／鉴权门禁。删除 citations contract import 不等于允许客户端写 `ui`、tool result、结构化状态或保留的 retired artifact 字段；在 auth owner 内保持准确拒绝，不为了常量引用保留生产证据模块。
- `SourceActivityRecord`、`sourceMessageId` 等表示消息归属的运行展示字段仍需要保留；它们不是知识来源证据，不能按字符串 `source` 机械删除。

在 `definition.py` 移除 `response_format`，让原生 child 最后正常 AI 消息通过官方 task 路径返回。本轮核对的已安装 Deep Agents 实现：存在 `structured_response` 时 JSON 序列化，否则读取最后非空 AI 文字；因此不需要另写父子通信 adapter。

研究输出契约变化后，按现有 server admission 机制更新执行 schema 标记，当前格式只支持新契约；不删除或改写已有真实 checkpoint，不增加旧证据协议兼容层。历史只读与新运行验收分开记录。

### R13. 头部组件去除 conversation 目录

- 目标文件是 `apps/desktop/src/components/chat/chat-header.tsx`，导出 `ChatHeader`，内部 ready 组件也使用 Chat 命名。
- 测试迁移到 `apps/desktop/src/components/chat/__tests__/chat-header.test.tsx`，同步 describe、import 和引用；不是删掉原测试来使目录为空。
- `apps/desktop/src/components/chat/conversation/` 在完成组件／测试迁移和 import 更新后整体移除。旧 `ConversationHeader`、`conversation-header`、该组件目录和兼容 re-export 均不保留。
- `(chat)/layout.tsx` 改从 sidepanel context 获取开闭；当前 `(chat)/(conversation)/layout.tsx` 改为消费 `ChatHeader`。本次明确移除的是用户指定的组件目录，App Router Route Group 不因这次文件迁移擅自删除页面。
- 更新 owning AGENTS 与架构／目录说明里的组件位置；文档中的“当前代码路径”与“实施目标路径”保持区分。

## 6. 技术设计与边界

### 6.1 官方数据通路

```mermaid
flowchart LR
  Agent[Agent Server / checkpoint] --> Runtime[现有唯一 useStreamRuntime]
  Runtime --> Discovery[官方 subagent discovery 与原调用记录]
  Discovery --> Entry[主会话标题栏唯一入口]
  Entry --> Selection[本地 UI 选中调用身份]
  Selection --> Scoped[同一 stream 的 scoped selectors]
  Scoped --> Readonly[官方 converter + ReadonlyThreadProvider]
  Readonly --> Shared[主子共用的 transcript / Run Activity]
  Shared --> Panel[右侧只读历史]
  Runtime --> Root[主消息中的父调用记录]
```

- 顶层读取 `useLangChainSubagents()` 和现有官方 `thread.tasks`／原调用引用，建立**纯展示投影**。discovery 是真实子智能体的主发现来源，附挂 transcript 作为已有官方记录的读取补充；不把任意 MCP App／普通嵌套工具都强行当作子智能体。
- 以原始调用 owner 和官方 ID 关联现有消息位置、父链与 namespace，不解析任务文字或自行拼 `tools:<id>` 猜 execution namespace。
- 详情复用 `task-presentation.tsx` 已有 `useLangChainStream()`、`useMessages(stream, target)`、`useValues(stream, target)`、`convertLangChainBaseMessage`、`useExternalMessageConverter`、`ReadonlyThreadProvider` 和 `ThreadPrimitive.Messages`。
- 不只依赖 `part.messages`：当前仓库已记录快速完成和 replay 时自动附挂 transcript 缺失的风险。现有 scoped reader 的修复路径必须保留。
- 当前官方附挂记录不具备足够身份／namespace 时显示可解释的不可读状态；不得建立应用消息缓存、私有 checkpoint reader 或额外检索 HTTP 补查来掩盖缺口。
- 本轮新挂载的 scoped 详情只针对选中目标；选择框只读轻量发现和原始调用状态，不为了展示数量打开所有详情。上游 adapter 已有订阅不在本次擅自改写，因此不声称整个应用始终只有一条子订阅。
- 普通 Tool UI 与 MCP App 的官方优先级继续保留；不能为了识别子任务劫持所有 `task` 同名工具或自定义注册 UI。

### 6.2 owner 分工

| owner | 本轮职责 | 不得承担的职责 |
| --- | --- | --- |
| `MyAssistant.tsx` | 保留唯一 runtime；把现有内容 renderer 和必要展示上下文提供给主区／侧栏共同范围 | 创建第二个可写 runtime 或新的子会话服务 |
| `task-presentation.tsx` | 主区父调用记录、数量入口／选择框和薄 scoped 适配；侧栏消费与主区同源的消息／过程组合 | 维护 child 专用消息／过程 UI、根据知识结果字段推断任务成功或维护消息累计 |
| `thread.aui.tsx`／`run-activity-presentation.tsx` | 主子共用的 transcript、消息／过程、只读 capability 与 scoped facts 组合 | 为 child 复制另一套消息映射或借用 root 运行事实 |
| `(chat)/layout.tsx` | 组合两个区域；拥有／组合开闭和当前选择等 UI 状态 | 存储消息、执行工具或复制 checkpoint |
| `chat/sidepanel/sidepanel-context.tsx`（新） | 主标题栏与侧栏共享的窄 UI context：开闭、带 Thread 身份的选中调用、打开／关闭意图 | task registry、模型运行、审批、消息或全局 session store |
| `chat/sidepanel/*` | 可读标题、只读内容和 Empty/error/窄屏组合 | 执行命令、发送 child 消息或读取私有文件 |
| Agent Server | run／checkpoint／task／interrupt 权威；同源 scoped 运行事实；知识结果改为正常文字并退役证据回传链路 | 处理标题栏菜单的本地开闭或把退役的来源协议改名保留 |
| Tauri/API/Provider | 沿用既有协议与权限职责 | 新增用于 UI 的通用 process、文件或子会话控制接口 |

提取 UI context 的原因是两个独立区域需要共享选择与开闭；它不是另一个 runtime/provider 文件。现有 `ArtifactVisibilityProvider` 从 conversation header 移除，避免 header 同时成为全局消息或运行状态 owner。

可保留按 Thread 的侧栏开闭偏好；建议将原 helper 改为中性命名及新 key `chat.sidepanel-visibility.v1`，只保存 boolean。不保存调用状态、消息、完整任务输入、返回、namespace、token 或本地路径。无存储权限时继续正常使用。旧 `chat.artifact-visibility.v1` 不再读取，不扫描或删除其他本地存储。

### 6.3 组件选择

- 复用已安装的 shadcn/Base UI `Button`、`Popover`、`Item`、`ScrollArea`、`Empty`、`Alert`、`Skeleton`、`Spinner`、`Tooltip`、`Resizable`、`Sheet` 及现有 assistant-ui primitives。
- 当前项目经 `pnpm exec shadcn info --json` 确认为 `base-nova` / Base UI。不得照搬默认 Radix registry 返回或引入 Radix 作为本轮替代。
- 根据用户最终决定，本轮没有子智能体 tab，也不需要新增 `tabs.tsx`；不为了“以后可能有多个内容”安装 Tabs 或新 tab 管理库。
- 子会话继续使用 assistant-ui 的只读消息／viewport 组合，不能另写一套聊天消息协议或手工流式滚动系统。
- 主标题栏与侧栏外层读取根 runtime；`ReadonlyThreadProvider` 只包裹选中子会话的 transcript 子树。不能把根调用列表、计数、主 Composer 或审批 owner 一起放进 child scope，也不能让每次菜单开闭重挂载根 runtime。
- 主子共同使用现有默认 Markdown／消息内容 renderer；`MyAssistant.tsx` 移除 SourceDataUI／SourceTextPart 的专用注册，不能一边要求证据链退役一边把它们上移到公共装配。
- 本轮需要同步现有 typed presentation contract：移除 sources 并支持必要 scoped 运行 identity；从 Python authority 重新导出，不手工改生成 TS。还会调整知识 child 的输出配置和执行 schema 标记。不新增 Tauri IPC、Business API、数据库表、平行 Agent state store 或依赖升级。

## 7. 文件改动清单（实施预期）

以下路径相对仓库根 `D:\AI\Opendesign`。本 spec 是改动清单，不表示这些文件已修改。迁移以职责为单位，不全仓格式化；若出现清单外的 runtime owner 或 public contract 改动，先更新设计范围。

### 7.1 现有 Frontend 文件修改

| 文件 | 具体改动 |
| --- | --- |
| `apps/desktop/src/components/chat/chat-header.tsx`（由旧 header 迁移） | `ChatHeader` 在 `PanelRight` 左边挂载唯一子智能体入口；更改侧栏文案；移出旧 ArtifactVisibility context |
| `apps/desktop/src/components/chat/task-presentation.tsx` | 主区父委派记录、选择框与薄 scoped 适配；移除专用 TaskMessage／child result 卡，消费共享 transcript，阻止 child 可写动作 |
| `apps/desktop/src/components/chat/run-activity-presentation.tsx` | 移除 TaskTray；开放主子共用过程／消息组合及 scoped facts，保持原索引和真实消息归属，不借用 root identity |
| `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx` | 在现有 registry 定制 seam 中提供共享 transcript／只读 composition，复用消息、viewport 与滚动，右侧不挂 Composer 或可写 actions |
| `apps/desktop/src/components/MyAssistant.tsx` | 使用共享展示组合与唯一审批 owner；移除 SourceDataUI／SourceTextPart 与知识专用内容映射 |
| `apps/desktop/src/app/(chat)/layout.tsx` | named slot 参数改为 `sidepanel`；组合开闭／选择 context、双栏和窄屏 Sheet；使用中性分隔条文案 |
| `apps/desktop/src/app/(chat)/(conversation)/layout.tsx` | 将旧目录 import 和 `<ConversationHeader />` 替换为 `@/components/chat/chat-header` 的 `<ChatHeader />` |
| `apps/desktop/src/lib/agent-server/run-activity-contract.ts` | 按同一 authority 的运行 scope identity 更新校验，保留消息归属字段，不与知识 source 协议混删 |
| `apps/desktop/src/lib/agent-server/generated/presentation-contract.ts` | 生成器重建：移除知识 sources 类型，更新同源 scoped Run Activity，禁止手改 |

### 7.2 迁移、新增与移除

| 当前文件 | 目标／动作 | 具体职责 |
| --- | --- | --- |
| `apps/desktop/src/components/chat/conversation/conversation-header.tsx` | 迁移为 `apps/desktop/src/components/chat/chat-header.tsx` | 改名 `ChatHeader`／`ReadyChatHeader`，旧文件和 re-export 退役 |
| `apps/desktop/src/components/chat/conversation/__tests__/conversation-header.test.tsx` | 迁移为 `apps/desktop/src/components/chat/__tests__/chat-header.test.tsx` | 保留有效 header 测试并更新新交互；原 conversation 组件目录随后移除 |
| `apps/desktop/src/app/(chat)/@artifact/layout.tsx` | 改名为 `apps/desktop/src/app/(chat)/@sidepanel/layout.tsx` | 右侧区域布局；只做 route composition，不复制选择或消息逻辑 |
| `apps/desktop/src/app/(chat)/@artifact/page.tsx` | 改名为 `apps/desktop/src/app/(chat)/@sidepanel/page.tsx` | 组合所选子会话视图／Empty |
| `apps/desktop/src/components/chat/artifact/artifact-header.tsx` | 改名为 `apps/desktop/src/components/chat/sidepanel/sidepanel-header.tsx` | 所选调用标题、状态、只读标记、关闭；没有 tab 或选择器 |
| `apps/desktop/src/components/chat/artifact/artifact-empty.tsx` | 改名为 `apps/desktop/src/components/chat/sidepanel/sidepanel-content.tsx` | 所选会话只读详情及未选择／读取错误状态；原“尚无产物”占位退役 |
| 无 | 新增 `apps/desktop/src/components/chat/sidepanel/sidepanel-context.tsx` | 共享窄 UI 选择／开闭意图，不复制 Agent state |
| `apps/desktop/src/lib/chat/artifact-visibility-preference.ts` | 改名为 `apps/desktop/src/lib/chat/sidepanel-visibility-preference.ts` | boolean 偏好 helper 和中性 storage key |
| `apps/desktop/src/components/chat/source-presentation.tsx` | 删除 | 来源卡、SourceDataUI／SourceTextPart、长来源键替换不再生产消费 |
| `apps/desktop/src/lib/agent-server/source-contract.ts` | 删除 | 来源展示专用 runtime parser 与类型入口退役 |

旧 `@artifact` route、`chat/artifact` 的上述自有叶子与旧 helper 完成迁移后移除，不并存两套侧栏。assistant-ui 官方通用 `TaskCard`、`TaskTray` registry 源码保留；本产品停止原位置挂载，不为了这次设计删除整个官方组件目录。

### 7.3 测试改动

| 文件 | 具体改动 |
| --- | --- |
| `apps/desktop/src/components/chat/__tests__/chat-header.test.tsx`（迁移） | 入口位置、真实数量、Popover、零记录和 loading、不再存在第二入口；没有旧 header 导入 |
| `apps/desktop/src/components/chat/__tests__/task-presentation.test.tsx` | 验证选择、薄 scoped 适配与共享 transcript、正常文字结论、只读、身份隔离、错误和注册 UI 优先级 |
| `apps/desktop/src/components/chat/__tests__/run-activity-presentation.test.tsx` | 根／child 相同 renderer，scope／消息／时间不串；主区无 TaskTray／子历史；工具与过程分离规则相同 |
| `apps/desktop/src/components/assistant-ui/elements/__tests__/thread.aui.test.tsx`、`thread-rendering.test.tsx` | 共享 transcript 的主／只读模式、无 child Composer／写动作、同源消息／viewport／折叠与滚动，使用现有同 owner 测试 |
| `apps/desktop/src/components/chat/__tests__/source-presentation.test.tsx` | 随生产 source renderer 删除；新的“无来源协议／正常文字展示”断言放在共同消息与装配测试 |
| `apps/desktop/src/lib/agent-server/__tests__/source-contract.test.ts` | 随来源专用 parser 删除，不保留孤立契约测试 |
| `apps/desktop/src/lib/agent-server/__tests__/run-activity-contract.test.ts` | 同一类型的 root／child scope、无效 identity 和来源消息归属校验 |
| `apps/desktop/src/components/__tests__/MyAssistant.test.tsx` | 装配范围、唯一 runtime、审批／内容注册不重复 |
| `apps/desktop/src/app/(chat)/__tests__/layout.test.tsx` | 新 slot、区域文案、开闭、当前选择、Thread 隔离与宽窄切换 |
| `apps/desktop/src/app/(chat)/@artifact/__tests__/layout.test.tsx` | 迁移到 `@sidepanel/__tests__/layout.test.tsx`，保留 route composition 验证 |
| `apps/desktop/src/app/(chat)/@artifact/__tests__/page.test.tsx` | 迁移到 `@sidepanel/__tests__/page.test.tsx`，验证页面组合 |
| `apps/desktop/src/components/chat/artifact/__tests__/artifact-header.test.tsx` | 迁移到 `sidepanel/__tests__/sidepanel-header.test.tsx`，验证只读状态及无第二入口 |
| `apps/desktop/src/components/chat/artifact/__tests__/artifact-empty.test.tsx` | 迁移到 `sidepanel/__tests__/sidepanel-content.test.tsx`，覆盖 Empty、详情、错误、单一读取 scope |
| 无 | 新增 `apps/desktop/src/components/chat/sidepanel/__tests__/sidepanel-context.test.tsx`，验证选择身份及关闭不取消 |
| `apps/desktop/src/lib/chat/__tests__/artifact-visibility-preference.test.ts` | 改名为 `sidepanel-visibility-preference.test.ts`，仅测试开闭偏好与无存储容错 |
| `apps/desktop/tests/e2e/chat.spec.ts` | 替换旧产物占位断言，保留开闭、宽度、主 Composer、切页和恢复流程 |
| `apps/desktop/tests/e2e/tool-activity.spec.ts` | 主区只有原调用记录、没有子任务状态托盘、普通工具和根过程正常 |
| `apps/desktop/tests/e2e/knowledge-subagent.spec.ts` | 标题栏选择→同源只读过程；保留真实搜索／返回、非知识 child、同名三调用、失败、刷新和安全断言；去除来源卡／ResearchDraft 预期，验证不再产生专用证据输出 |
| 无 | 新增 `apps/desktop/tests/e2e/subagent-sidebar.spec.ts`，覆盖唯一入口、跨轮累计、切换、窄屏、键盘、独立滚动和关闭不取消 |
| `apps/desktop/tests/e2e/official-assistant-ui-tauri-checklist.md` | 新增该产品流程的原生／真实服务验收项；历史证据不冒充本次结果 |

本次因 R11／R12 确实修改 Agent production 的展示事实与输出契约，不能继续将后端变化说成“最多改 fixture”。现有 knowledge fixture、publication fixture 和对应断言必须同步真实新契约，不通过放慢 fixture、弱化隔离／错误断言或移除安全测试取得通过。

### 7.4 长期文档与说明同步

仅在实施与实际验证后更新当前事实，不能在本设计阶段将“计划实现”写为“已接通”。

| 文件 | 同步内容 |
| --- | --- |
| `apps/desktop/AGENTS.md` | `@sidepanel`、路由叶子和共用 UI context 的职责；不复制 API 手册 |
| `apps/desktop/src/AGENTS.md` | 新 slot／叶子目录、routing-only 和唯一 runtime 规则 |
| `apps/desktop/docs/README.md` | route／组件导航路径 |
| `apps/desktop/docs/architecture.md` | 侧栏 owner、scoped reader、主工具记录和 TaskTray 退役后的当前结构 |
| `apps/desktop/docs/frontend-engineering.md` | 文件目录、选择与 scoped 读取、一致性和只读边界 |
| `apps/desktop/docs/design-system.md` | 新入口、侧栏、窄窗口与焦点规则，替换固定产物占位说明 |
| `docs/architecture/overview.md` | route slot 名称与主区／侧栏关系 |
| `docs/architecture/target-architecture.md` | 对齐中性侧栏目录名称；不把后续文件／终端／浏览器写成当前能力 |
| `docs/status.md` | 按本次真实证据记录实现／接通／验证限制 |
| `docs/CHANGELOG.md` | 用户可见入口迁移、只读详情和不再重复显示子状态 |
| `docs/development/testing.md` | 新 focused 入口及原生验证流程；仅在命令或验证约定确有变化时调整 |
| `apps/backend/agent-server/docs/architecture.md` | 原生 child 正常文字输出、证据专用链路退役、同源 scoped Run Activity、保留的视觉／权限／预算边界与新执行格式 |
| `apps/backend/agent-server/app/agent/params/README.md` | 参数装配、共享中间件和 child-local construction 说明，删除 ToolStrategy／citation 链路的过期主张 |

本轮实际修改仍只有本 spec。预期无需修改 `app-title-bar.tsx`、左侧 `app-sidebar.tsx`、根 Root Layout、全局 CSS、package/lock、Tauri、Business API 或 Provider 业务源码。展示生成契约和 Agent 代码按下面两节修改；图缓存在后续代码修改后按仓库要求更新。

### 7.5 Agent 生产代码与契约生成

以下均为计划改动，不是当前已删除。

| 文件 | 动作与职责 |
| --- | --- |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py` | 移除 ToolStrategy／response_format 和 Draft import；保持原生 create_agent／CompiledSubAgent／工具白名单；加入同源 scoped activity middleware |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/prompts.py` | 普通文字研究答复；移除强制引用键、结构化输出和 evidence 数组指令；保留检索、权限和不编造要求 |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/schemas.py` | 删除 KnowledgeResearchDraft／Result、KnowledgeSource／source_id_for 等专用输出；缩减内部 search artifact；保留 API 检索 DTO 的严格验证和视觉关联校验 |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/tools.py` | 不再拼长来源键／完整来源回传；工具 content 只提供正常检索内容，保留 snapshot／scope／重试和安全错误 |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/middleware.py` | 删除 KnowledgeEvidenceValidationMiddleware、validate_research_result 和专用引用验证；调整内部必要 metadata；保留 deadline／预算／净化和图片请求保护 |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/page_claims.py` | 删除专用来源页码断言匹配器及其 imports |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/visuals.py` | 接回 private_visual_session 的窄调用生命周期 middleware；使用已有安全检索响应关联图像，不重建对父输出的证据 ledger |
| `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/middleware.py` | 拆出独立视觉生命周期职责后删除完整引用结果解析／校验／来源发布链路 |
| `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/contract.py` | 删除 SourcePresentation／ValidatedSource／生产 verified_sources contract |
| `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/__init__.py` | 随整个专用 middleware package 删除 |
| `apps/backend/agent-server/app/agent/params/middleware/factory.py` | 移除 citations 注册；仅保留确有需要的窄 visual invocation 注册和共享运行 facts，其他中间件顺序／权限职责不变 |
| `apps/backend/agent-server/app/agent/params/middleware/run_activity.py` | 同一 typed 记录与 middleware 增加明确 root／child scope；生成真实 child 消息分类和运行边界，保持 root 防串 scope guard |
| `apps/backend/agent-server/app/agent/params/subagents/__init__.py` | 在官方注册 seam 为适用的非知识子图接入同源过程事实；不为某个 child 编写独立协议 |
| `apps/backend/agent-server/app/agent/params/assembly.py` | 仅按原参数聚合职责调整必要 scoped middleware／invocation 依赖，不将 child 业务构造移出其模块 |
| `apps/backend/agent-server/app/agent/params/system_prompt/prompt.py` | 删除父模型强制解析来源键／证据数组／页码配对指令，改为根据正常子答复汇总与准确说明限制 |
| `apps/backend/agent-server/app/security/auth.py` | 去除退役 contract import；保留 server-owned 展示／工具输出／state 注入拒绝及所有既有身份／scope 授权 |
| `apps/backend/agent-server/app/agent/run_config.py` | 更新当前执行 schema 标记以隔离新输出／展示契约；不新增旧协议兼容或真实数据迁移 |
| `apps/backend/agent-server/scripts/export_presentation_contracts.py` | 删除 sources 导出，保留并更新同源 Run Activity authority |
| `apps/desktop/scripts/generate-presentation-contracts.mjs` | 继续从 Agent authority 生成；必要时调整导出说明，保留 `--check`，不手写输出 |

`client.py`、`scope.py`、`config.py`、`observability.py` 的检索／授权／限额／安全观测职责不因来源回传退役而删除；若必须调整 import 或最小 metadata，先在实施计划明确，不擅自删整个 knowledge_researcher 包。`security/run_requests.py` 继续调用原 authority 校验，不放宽 HTTP state-write／stream 边界。

### 7.6 Agent 测试与 fixture

| 文件 | 更新要求 |
| --- | --- |
| `tests/agent/test_knowledge_citations_contract.py`、`test_knowledge_citations_middleware.py`、`test_knowledge_researcher_result.py` | 删除退役功能专属测试；其中涉及真实隔离／视觉生命周期的必要断言迁至保留 owner，不只删测试使其通过 |
| `tests/agent/test_knowledge_source_boundary.py`、`test_knowledge_researcher_evidence.py` | 去除来源回传契约／引用编号断言；snapshot 混用、真实调用关联和错误脱敏移到工具／client 的现存测试，文件无有效职责后才删除 |
| `tests/agent/test_knowledge_researcher_definition.py`、`test_knowledge_researcher_tool.py`、`test_knowledge_researcher_prompt_security.py`、`test_knowledge_researcher_limits.py`、`test_knowledge_researcher_visuals.py`、`test_knowledge_researcher_compatibility.py` | 验证正常文字返回、工具白名单／预算、真实检索与空结果／失败、多调用隔离、图片可用及不进入 checkpoint／trace／UI；无 Draft tool 和证据 JSON |
| `tests/agent/test_knowledge_publication.py` | 从专用来源发布断言改为正常 parent／child 答复、共享过程 facts 的正确来源与无 sources 发布；文件名可在实施计划按剩余职责收敛 |
| `tests/agent/test_run_config.py`、`test_run_requests.py` | 执行新格式准入与 retained injection 拒绝；不能把移除 citations import 误作允许伪造工具或 UI 状态 |
| `tests/agent/test_run_activity.py` | 同源 root／child 事实、真实调用身份、分支／重试／取消与状态恢复隔离 |
| `tests/fixtures/knowledge_subagent_agent.py`、`tests/fixtures/knowledge_publication_server.py`、`tests/agent/test_knowledge_subagent_fixture.py` | fixture 不再创建 KnowledgeResearchDraft 或来源卡；输出真实普通 AI 答复与共享 scoped 运行记录，维持快速完成／并发竞争样本 |
| `tests/live/test_knowledge_researcher_luna.py`、`tests/live/test_knowledge_researcher_existing_corpus.py` | 按正常文字契约调整检查，保留真实检索与敏感数据保护；live opt-in 单独执行，未执行则明确标注 |

本表 `tests/...` 均相对 `apps/backend/agent-server/`。评测 corpus 和业务源文档不是临时 fixture，不为本次展示变更清空或改写；评测若耦合旧 result 解析，只修改相应 evaluator 读取逻辑并记录，不能伪造新评测成绩。

## 8. 验收标准

所有条目都是实施后的验收要求；本轮尚未执行产品功能测试。

| 编号 | 场景 | 必须满足的结果 |
| --- | --- | --- |
| A01 | 非空会话有子调用 | 主标题栏数量入口紧邻右侧栏开关左边；原生窗口标题栏和左主导航没有新增该入口 |
| A02 | 右侧打开 | 没有“子智能体”tab、下拉选择、调用列表页或第二查看入口；有当前调用标题与只读说明 |
| A03 | 零记录／加载 | 不显示旧 Thread 数量，不把 loading 当 0；无选择时有准确 Empty |
| A04 | 先后两轮共三次同名委派，一次失败后重试 | 数量为三，同名独立，下一轮不会清空前轮；普通内部工具不增加数量 |
| A05 | 快速完成、菜单首次在完成后打开 | 真实调用仍可选择；普通工具参数／返回和最后文字答复可读，不能只有 HumanMessage，也不额外显示结构化正式结果 |
| A06 | 主工具记录 | 原调用保留且次序正确，无 child spinner、失败图标、时长、嵌套历史和 result JSON |
| A07 | 输入区及父最终回答 | 无 TaskTray 或子任务状态浮层；Todo、根 Run Activity 和父正常答案可读，知识专用来源卡已经退役 |
| A08 | 选择 A 后切 B，A 的消息随后到达 | 右侧仍是 B；不同 Thread／namespace／同名调用不串历史、状态或结果 |
| A09 | 工具 error 与正常文字说明检索不足 | 正确保留真实运行错误和正常业务说明的区别；终态不再计时，不把所有 completed task 说成答案已验证 |
| A10 | 流中断／父取消 | 未确认 child 不伪装已完成或已取消；重新读取不重跑工具 |
| A11 | 侧栏只读 | 无 child Composer／发送／编辑／重新生成／独立 Stop；点击所有可见查看控件不产生 child submission |
| A12 | 子调用需要审批 | 主会话只有一个可提交 ApprovalPresentation；右侧仅提示等待，拒绝／批准／resume 仍走原 owner |
| A13 | 关闭／重开侧栏 | 不发 cancel、END 或新 run；原调用仍推进，主草稿与主滚动位置保持 |
| A14 | 切到其他 Thread，再切回 | 不闪现他人计数或内容；合法选择可恢复，迟到响应不会覆盖目标 Thread |
| A15 | 页面刷新／受控服务重启 | 当前格式官方历史恢复后能重新选择并读到同一调用的真实工具记录；不依赖前端消息缓存 |
| A16 | 切分支或所选记录不可达 | 清除无效选择，显示解释；不自动替换为同名调用 |
| A17 | 长列表、长 prompt、长 JSON／ID | 所有记录可达，关键按钮不挤出，全文在详情可读，整体页面不横向溢出 |
| A18 | 右侧流式输出且用户上滚 | 右侧不强拉底，主区不跟随跳动，回到最新控件有效 |
| A19 | 浅深主题、键盘、缩放、宽窄窗口 | 可读焦点与状态、正确 Popover／Sheet 焦点、无内容重叠；宽窄切换无双份本侧栏详情 |
| A20 | 非知识子智能体、注册 Tool UI、MCP App | 通用渲染仍工作；不绑定 knowledge-researcher 或专用业务 schema |
| A21 | 缺少耗时／token／模型元数据 | 省略未提供的数据，不显示估算值、父模型继承值或 hydration 假耗时 |
| A22 | 打开／关闭菜单及切换详情 | 不新增模型调用、run、业务 API 补查、Provider 进程动作或权限授予 |
| A23 | 相同消息／工具／reasoning 输入分别在主区和右侧渲染 | 消费同一组件和同一折叠／错误规则，字号、间距和过程组织相同；只读 scope 只减少可写动作，不出现 child 专用 TaskMessage／result UI |
| A24 | 父与两个 child 同时运行、完成顺序不同 | 各自过程、开始／结束时间、消息分类及最后回答关联真实调用；不共用父计时、不串 scope，child 缺事实时不伪造 |
| A25 | 知识子智能体正常完成／空结果／服务错误 | 官方 task 返回正常文字；不产生 KnowledgeResearchDraft、ResearchResult、verified_sources、sources UI／来源卡或强制长来源键，无额外结果折叠区 |
| A26 | 图片命中、三次同名并发、单次取消和模型异常 | 图片仍能按真实检索关联供模型读取；字节不进入 state/checkpoint/trace/UI，各调用缓存独立清理，证据链删除不破坏该生命周期 |
| A27 | 移除 citations 后提交伪造 state／tool result／ui／保留字段 | 原鉴权和 server-owned state 拒绝仍生效；客户端不能通过退役契约绕过保护 |
| A28 | 目录／导入与构建 | header 位于 chat/chat-header.tsx、导出 ChatHeader；测试已迁移，指定 chat/conversation 目录及旧 import／re-export 不存在 |
| A29 | authority 导出与执行格式 | TS 从同一 Python authority 生成，sources 类型不存在，同源 Run Activity 仍完整；新 run/resume 不接受不匹配旧执行格式，真实历史不被改写 |

## 9. 验证命令与证据分层

文档阶段在仓库根运行：

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- docs/superpowers/specs/2026-10-28-subagent-sidebar-design.md
```

实施阶段在 `apps/desktop` 执行 focused tests，再执行本地说明规定的全量门禁：

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/chat/__tests__/task-presentation.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/chat/__tests__/chat-header.test.tsx
node scripts/generate-presentation-contracts.mjs
node scripts/generate-presentation-contracts.mjs --check
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:knowledge
```

新文件和迁移后的 route／context／sidepanel tests 必须随 `pnpm test` 执行；不只跑上述三个现有 focused 文件。`knowledge` browser fixture 可能使用 Agent／API 测试进程，必须使用测试自有环境，按现有 Playwright 的单 worker 约定执行；不要同时占用相同端口或改写日常实例。

Agent 实施后在 `apps/backend/agent-server` 执行其作用域要求的 focused 和 full suite；使用该项目自己的 uv environment：

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

针对保留和修改后的知识工具／视觉／预算、共享 Run Activity、执行准入以及 HTTP injection 保护先跑 focused tests，再跑 full；被删除功能的旧专属断言不能代替新正常文字契约和保留安全边界的验证。live tests 保持既有 opt-in，未执行不能报通过。

代码修改后在仓库根执行 `graphify update .`、`pwsh -NoProfile -File scripts/check-docs.ps1`，并在全部受影响 path 执行 `git diff --check`。文档测试自检按治理要求执行 `pwsh -NoProfile -File scripts/tests/check-docs.ps1`。不批量格式化其他工作。

验证结果分开报告：

1. 源码／类型／Jest：证明选择关联、装配和只读行为，不代表真实 Agent 运行。
2. 确定性 browser fixture：证明渲染、交互和标准协议下的重放，不代表真实模型或知识服务。
3. Windows Tauri WebView：验证真实窗口、原生传输、缩放、主题、关闭与切回流程。
4. 真实模型／知识服务：重跑截图中的查询类场景，逐项核对调用数、正常文字结果、真实检索、失败和后续重试；验证不再产生专用证据输出，不能以布局正确声称检索问题修复。

## 10. 实施前必须维持的边界

- 最新用户决定优先于任何截图：唯一入口在主标题栏，侧栏无子智能体标签或选择入口，子会话只读。
- 后续补充同样是本 spec 的强制要求：专用证据回传端到端退役；主子共用消息／过程组件；指定 conversation 组件目录移除、header 改为 chat-header。不能只追加章节而保留与这些要求冲突的旧实现目标。
- 现有 scoped reader 的快速完成／历史回放风险必须纳入 A05、A15，不能弱化原测试断言或刻意放慢 fixture 作为修复。
- 若当前锁定的官方接口不能提供要求的全历史身份或详情，明确记录缺口和候选官方修复；不静默引入平行 runtime、缓存或私有协议。依赖升级不包含在本设计中。
- 保留本轮开始时及过程中其他并行任务的 tracked/untracked 改动；只创建／修改本 spec，不 stage、commit 或覆盖其他设计、插件连接与 Host 工作。

## 11. 官方参考

- [LangChain：Subagent streaming](https://docs.langchain.com/oss/javascript/deepagents/frontend/subagent-streaming)：根会话与子会话分离，使用 discovery identity／namespace 和 scoped selectors；本设计的侧栏布局是产品选择，不是文档规定的唯一 UI。
- [assistant-ui 文档索引](https://www.assistant-ui.com/llms.txt)及本轮 assistant-ui MCP 文档：用于定位官方 runtime／renderer 扩展点；版本敏感接口最终以本仓库锁定依赖源码为准。
- [shadcn Base UI 组件文档](https://ui.shadcn.com/docs/components/base/tabs)：确认项目应使用 Base UI 分支；本轮最终没有 tab，不安装该组件。现有 Popover、Resizable、Sheet 与只读 assistant-ui 组合已足够承接本设计。


## 12. 实施适配说明

锁定版本的公开 scoped values/messages projection 在模型暂停点结束，且默认深度可混入 descendant values。实施保留官方 discovery target 和运行中原生 part.messages，终态使用公开 useChannel 的有界可续读 values 投影，只消费与 target namespace 完全相同的快照；protocol v1 contentBlocks 使用公开 assembledToBaseMessage 转换。未修改依赖、私有 SDK 或 transport，也未增加任务状态 registry。这是为满足实时／历史读取契约对 R11 的具体适配；主子 renderer 和只读边界不变。

用户最终执行约束优先：当前源码内执行，不使用子智能体或 worktree，只做相关 focused 检查；全量 suite、真实 Tauri／Windows 缩放矩阵和付费模型验证未执行，不能从 deterministic fixture 推导通过。
