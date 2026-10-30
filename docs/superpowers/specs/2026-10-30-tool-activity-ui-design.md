# 工具活动 UI 设计

日期：2026-10-30。

状态：待用户审阅的设计稿；工具类型图标及其尺寸、描边已按用户的图标对照页选择确认。本文描述期望行为，不表示功能已经实现或通过运行验收。当前任务只交付 spec；整体批准后再编写实施计划。

## 1. 目标与已确认决定

将普通工具调用的通用状态图标与原始工具名，改为接近用户提供的 Codex 截图的简洁工具记录。用户应能快速看出做了什么，按需展开查看调用参数与返回结果。

用户已确认：

1. 第一版覆盖全部已接入的内置工具及 MCP 插件工具，包括 RFEM、Rhino；后续新 MCP 工具自动获得相同的默认展示。
2. 图标表示操作类型；运行、成功、失败等状态另外表达，不再用转圈、打勾、叉号替换左侧类型图标。
3. 所有 MCP 工具共用一个类型图标；标题采用 `Search documentation` 这样的可读工具名称，不要求逐个翻译为中文业务动作。
4. 单次调用展开后同时展示调用参数和返回结果。
5. 保留运行区内部的工具组折叠层；将 `4 tool calls` 改为“读取了文件、运行了命令”等操作摘要。
6. 工具组运行时自动展开，完成后自动收起；用户手动展开或收起后，该组保持用户选择。
7. 尽量使用 assistant-ui 官方组件、官方分组与公开扩展点，只定制需要改变的展示部分。
8. 使用第 6 节列出的已选 Lucide 图标；类型图标统一为 16px、`strokeWidth={1.75}`、单色线框、圆角端点、无底色圆片。该选择由用户在图标对照页选择并以截图确认。

下文中的具体状态文案、文本容器尺寸、旧历史回退和数据补齐方式仍是本设计提出的默认值，供用户随本文一起审阅；不能将其记为用户逐项指定。类型图标的名称、尺寸和描边已确认，不再留给实施者另选。

## 2. 范围与职责

主要职责属于 Desktop Frontend：工具展示分类、行头、分组摘要、展开选择、参数与结果的呈现。Agent Server 只在既有公开消息不能提供可靠 MCP 身份时，补充最少的安全展示事实。

Tauri Core、MCP Connector 的运行职责不变；不为此修改 RFEM、Rhino 的执行 schema、进程管理或工程软件操作。不新增 runtime、独立工具状态库、工具执行代理或前端执行器。

本设计沿用现有 Run Activity 的时间、过程说明、最终回答与审批位置。子智能体继续使用已有调用入口和只读会话，不重新建设任务面板。计划继续使用已有 Todo 呈现，不在工具组里再复制一个计划列表。

用户的“来源”截图用于说明 MCP 图标、工具名称和展开详情的视觉，不在本轮新增来源目录、来源侧栏、引用系统或附件管理功能。文件增删行数、可交互 diff、终端模拟器及 MCP Apps 不属于第一版；没有真实数据时不展示 `+9 −0` 等统计。

## 3. 当前行为与官方能力

以下是本轮检查代码得到的当前事实，不是目标能力：

| Owner / 来源 | 当前事实 | 本设计变化 |
| --- | --- | --- |
| [ToolFallback](../../../apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx) | 左侧根据状态使用 Loader / Check / X 等；标题使用 `Running tool`、`Used tool`、`Failed tool` 和原始工具名；已有参数、结果、媒体、错误及审批呈现 | 定制行头和信息层级，保留内容及交互能力 |
| [ToolGroup](../../../apps/desktop/src/components/assistant-ui/elements/tool-group.aui.tsx) | `Trigger` 由 `count` 生成调用次数；`Root` 默认 `defaultOpen=false`，支持 `open/onOpenChange`；提供动画及 scroll lock | 局部扩展摘要和类型图标；通过受控接口连接展开策略 |
| [Thread](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx) | 使用 `MessagePrimitive.GroupedParts`；已注册的工具 UI 优先于 Fallback | 保留官方分组和工具渲染优先级 |
| [Run Activity 呈现](../../../apps/desktop/src/components/chat/run-activity-presentation.tsx) | 按来源分段，在分段内部组合 ToolGroup；有根调用专用 Fallback 组合 | 根会话与子会话采用一致规则，覆盖组合入口，避免只修改未实际使用的默认 Thread |
| [子任务呈现](../../../apps/desktop/src/components/chat/task-presentation.tsx) / [Todo](../../../apps/desktop/src/components/assistant-ui/elements/todo-list.tsx) | 委派与计划已有专属 UI | 协调类型图标与紧凑样式，保留独立职责 |
| [Agent 参数组装](../../../apps/backend/agent-server/app/agent/params/assembly.py) | 文件工具白名单为 `ls/read_file/write_file/edit_file/glob/grep/execute`；注入动态插件工具；原生工具和运行模式有关 | 只以实际调用记录展示，不虚构工具可用性 |
| [工具选择](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/tools.py) / [原生工具](../../../apps/backend/agent-server/app/agent/params/tools/native.py) | `web_search` 有配置、模式及 runtime 开关条件 | 不把源码存在等同于每轮均可调用 |
| [MCP catalog](../../../apps/backend/agent-server/app/agent/plugin_runtime/catalog.py) / [discovery](../../../apps/backend/agent-server/app/agent/plugin_runtime/discovery.py) | Agent 知道插件身份、原生名称、模型别名及 MCP metadata；模型别名可能经过裁剪和哈希 | 不从名称前缀猜 MCP 来源或逆向还原名称 |
| [Run Activity 注释](../../../apps/backend/agent-server/app/agent/params/middleware/run_activity.py) | `SourceActivityRecord` 当前记录来源与分类，尚无逐调用的 MCP 展示快照 | 必要的安全展示事实是拟新增内容，不能声称已接通 |

assistant-ui 官方文档确认：ToolGroup 默认收起，支持受控展开；自动展开/收起是应用通过该接口组合出的策略，并非官方现成默认行为。工具 UI 可只提供 renderer，复用已有 LangGraph/MCP 后端，无需把执行逻辑移到前端。

参考：[Tool Group](https://www.assistant-ui.com/elements/tool-group)、[Tool UI](https://www.assistant-ui.com/docs/tools/tool-ui)、[Tool Timeline](https://www.assistant-ui.com/elements/tool-timeline)。Tool Timeline 仅作图标、动作、对象的视觉参考，不用它替换已有 Run Activity 或新建平行步骤数组。

## 4. 实现路线与取舍

讨论过的两条路线：

| 路线 | 做法 | 取舍 |
| --- | --- | --- |
| A：官方组件上的展示定制 | 在已安装的 ToolGroup、ToolFallback 和现有组合入口中调整展示；按官方工具 part 派生摘要；只补必要 MCP 展示事实 | 沿用现有分组、状态、动画和审批；需要局部扩展现有 Trigger 的标题与图标能力 |
| B：后端声明整套 UI | 后端统一定义全部图标、中文动词、状态文案及分组标题，前端按声明绘制 | 增加展示契约与版本负担，将前端文案职责推入 Agent；第一版收益有限 |

采用 A，并按用户后续要求进一步收紧为“官方组件优先”。不为展示定制复制 ToolGroup、ToolFallback 或创建第二套折叠基础组件。确需两个以上 owner 共享分类和摘要纯函数时，才增加小型共享模块，理由是共享职责，而非对官方组件套一层包装。

后端的补齐仅限插件来源、工具名称等事实，不承担文案、图标、分组或展开状态。

## 5. 信息结构与视觉

```text
用时 24 秒 ▾                         ← 已有整轮运行区

助手的过程说明……

[终端] 运行了命令、搜索了网页 ▾       ← 工具组摘要
  [终端] 已运行 检查依赖 ▸           ← 单次调用
  [网页] 已搜索 木结构节点 ▾
      调用参数
      { "query": "木结构节点" }
      返回结果
      ……

助手的下一段过程说明……

[MCP] 使用了 RFEM、Rhino ▸

最终回答……                           ← 保持已有位置
```

以上为结构说明，不是已实现截图。正文、工具组、工具详情保持三级关系；不将隔着过程说明的工具拼成一组，不跨原消息/来源边界重新分组。

组和工具行使用官方 `ghost` 的轻量视觉：默认无外框、无卡片背景，沿用主题中的 muted/foreground。左侧类型图标、单行标题、独立状态位置和末尾箭头保持稳定。标题超长单行截断，不挤走状态和箭头；键盘焦点能获得完整的安全标题。

工具行和组摘要的类型图标固定为 16 × 16px，采用 Lucide 的 24 × 24 viewBox 与 `strokeWidth={1.75}`，无填充、圆角端点及连接、无底色圆片。通过 `currentColor` 沿用当前主题和 muted/foreground 颜色，不按类别添加彩色背景。状态图标与展开箭头继续复用官方组件的相应样式，不将类型图标整枚旋转表示运行中。文字比例与间距沿用当前官方组件；窄窗口不横向撑开会话。参数、结果展开后使用现有主题的浅色代码/文本容器。其余 CSS 数值由实施者依据官方组件和真实渲染确定，不建立新字号或颜色系统。

## 6. 分类、图标与名称

下表是用户已确认的展示映射，图标列为已安装 `lucide-react` 的确切导出名，不是重复维护工具 schema。只对确切的内置工具身份匹配；MCP 分类先于同名内置映射。

| 调用 / 内容 | 已确认 Lucide 图标 | 运行中 / 成功文案示例 | 组摘要类型 |
| --- | --- | --- | --- |
| `ls` | `Folder` | 正在浏览 / 已浏览 `目录名` | 浏览目录 |
| `glob` | `FileSearch` | 正在查找 / 已查找 `模式` | 查找文件 |
| `grep` | `Search` | 正在搜索 / 已搜索 `搜索词` | 搜索内容 |
| `read_file` | `FileText` | 正在读取 / 已读取 `文件名` | 读取文件 |
| `read_file` 读取官方 `/skills/` 只读挂载 | `Boxes` | 正在读取技能 / 已读取技能 `名称` | 读取技能 |
| `read_file` 读取官方 `/memories/` 只读挂载 | `Brain` | 正在读取记忆 / 已读取记忆 `名称` | 读取记忆 |
| `write_file` | `FilePenLine` | 正在写入 / 已写入 `文件名` | 写入文件 |
| `edit_file` | `Pencil` | 正在编辑 / 已编辑 `文件名` | 编辑文件 |
| `execute` | `SquareTerminal` | 正在运行 / 已运行 `安全摘要` | 运行命令 |
| `web_search` | `Globe` | 正在搜索网页 / 已搜索网页 `搜索词` | 搜索网页 |
| `search_knowledge` | `Database` | 正在检索 / 已检索知识库 `搜索词` | 检索知识库 |
| `write_todos` | `ListTodo` | 沿用现有 Todo 的实际数据 | 保留专属呈现 |
| `task` | `Bot` | 调用子智能体 · `名称`，状态另示 | 保留已有委派分组与入口 |
| 已确认来源的任意 MCP 工具 | `Waypoints` | `Search documentation` / `Get document summary`；状态另示 | 使用插件 |
| 未知工具 | `Wrench` | 整理后的可读名称；状态另示 | 调用工具 |

所有图标直接采用已安装的 Lucide 图标，不自绘近似版本。所有 MCP 工具固定使用 `Waypoints`，不使用 RFEM/Rhino 软件 Logo，也不按读写风险切换图标。图标对照页中的 A/B 编号只用于选择过程，不进入产品界面。实施时以本表中的图标名为准，不根据截图里悬停时的灰色背景重新推断选中项。

`write_file` 可能覆盖已有文件，因此没有权威“新建”事实时文案使用“写入”，不一律声称“创建”。读取技能/记忆只根据官方虚拟挂载边界识别，不根据用户文件名含有 skill/memory 字样推断。附件读取属于文件读取，不创造新的附件处理能力。

对象摘要只读取已公开、允许展示的参数字段。缺失或尚在流式生成时省略对象，先显示动作；不解析残缺 JSON 去猜内容。文件采用相对或虚拟路径，优先简短文件名；不将本机项目完整路径放进标题、tooltip、ARIA 或存储。命令没有安全摘要时只显示“运行命令”，不为模仿截图暴露原始命令或环境值。

### MCP 名称规则

1. 有按调用关联的安全 MCP 展示事实时，按 MCP 的官方顺序选择 `title`、`annotations.title`、原生 `name`。来源：[MCP Tool schema](https://modelcontextprotocol.io/specification/2025-06-18/schema#tool)。
2. title 作为纯文本显示，不翻译、不执行、不解析为 HTML/Markdown。缺少 title 时，只整理原生名称的分隔符及空白，例如 `get_document_summary` → `Get document summary`；缩写不强制改大小写。
3. 不把模型别名中的包前缀或哈希当作工具标题拆解；不维护 RFEM、Rhino 的逐工具中文字典，不让模型临时生成 UI 标题。
4. 正常行头只显示工具可读名称。所属插件、原生名称在展开详情中显示；同组出现不同插件的相同标题时，行头补充 `· 插件名` 消除歧义。
5. 没有可靠历史来源时使用可读的完整已记录名称和通用图标；不能伪称已识别 MCP、去掉可能有意义的名称片段，或用当前安装版本替旧调用补标题。

## 7. 独立状态表达

类型图标在所有状态下保留，箭头只表示详情开闭。状态从官方 part、标准错误标记及既有审批呈现读取，不以返回文本含有 error/failed 推测。

| 事实 | 行头表现 | 详情表现 |
| --- | --- | --- |
| `running` | 动作文案或 MCP 标题，独立位置显示“运行中”；复用官方 shimmer，减少运动时保留文字 | 参数按已有流式能力更新；结果区域显示“等待返回结果” |
| `complete` 且无错误 | 内置使用“已读取/已运行”等；MCP 保留工具标题，成功状态进入可访问名称，不常驻成功勾号 | 同时呈现参数及实际结果；空成功结果显示“无返回内容” |
| `complete` 且 `isError=true` | 保留类型图标，独立错误标识和“失败”文字 | 展示已有安全错误和可用的原始结果/媒体表示 |
| `incomplete` 且取消原因 | 独立“已取消”文字 | 已返回的部分内容保留，不声称成功 |
| `incomplete` 且其他原因 | 按实际原因显示“失败”或“未完成” | 沿用安全错误类别，不把断流、无确认结果变成取消或成功 |
| `requires-action` | 独立“等待审批”或已有实际请求类型 | 沿用现有唯一审批入口与官方 resume/approval hooks |

失败/等待状态使用现有状态图标和颜色作为补充，不替换类型图标，也不只靠颜色。历史加载或传输暂时未知时不伪造执行中/完成状态；沿用现有未确认展示。

## 8. 工具组摘要

摘要只读取本组官方工具 parts 和已验证展示事实；按各类型首次出现顺序去重。例如五次 `execute` 和一次 `web_search` → “运行了命令、搜索了网页”。调用详情保持原顺序、原数量、原 ID，摘要去重不合并调用。

MCP 以插件身份去重，展示“使用了 RFEM、Rhino”；同一个 RFEM 插件十个工具只概括一次。身份相同但显示名不同，以调用快照中的稳定名称为准；同名不同身份不得合并，必要时补安全包 ID。确认 MCP 但插件显示名缺失时使用安全包 ID；完全缺少来源时归入“调用了工具”。

组摘要左侧使用首次调用的类型图标，不随运行中最后一个工具来回切换。同类型显示一项，多类型使用中文分隔；长摘要单行截断，并提供完整安全可访问名称，不按数量阈值丢掉调用。

完成态使用“读取了文件、运行了命令”等回顾语气。运行中采用“读取文件、运行命令”并在独立位置显示“运行中”，不提前宣称操作成功。含失败或取消的终态采用中性类别摘要，例如“编辑文件、运行命令”，另示“1 项失败”或“1 项取消”，避免用成功语气覆盖异常。

组状态必须聚合本组全部实际调用：不能只看最后一条，也不能仅凭 `group.status` 为 complete 就推断没有 `isError`。有运行中和等待审批并存时显示运行提示及待审批提示；没有运行中但存在待审批时仍视为未完成。完成/失败/取消数量用于必要的状态提示，不恢复以 `N tool calls` 作为主标题。

## 9. 展开策略与身份

采用官方 `ToolGroupRoot` 的 `open/onOpenChange`。以“尚无手动选择 / 手动展开 / 手动收起”的最少 UI 状态决定展开结果，不保存工具生命周期副本。

| 场景 | 默认行为 |
| --- | --- |
| 新组出现且含运行中的调用 | 自动展开 |
| 本组仍有运行中的调用 | 无手动选择时保持展开 |
| 本组所有调用均已确认进入终态 | 无手动选择时自动收起；失败/取消摘要仍在收起行可见 |
| 无运行中、但存在等待审批 | 默认保持展开；审批入口继续按现有 owner 呈现 |
| 用户手动展开或收起 | 优先采用该组的手动选择，后续参数、结果和状态更新不覆盖 |
| 同一组继续追加调用 | 保留该组身份和手动选择；尚无手动选择时根据新状态展开 |
| 读取已完成历史 | 默认收起，不播放伪运行过程 |
| 读取实际仍在运行的历史 | 官方状态确认后按运行中规则处理，不依赖本机计时器猜测 |

自动收起要求同时满足两个条件：本组每个调用均已确认终态（无 `running`、无 `requires-action`、无结果未知的未确认调用），且原始 source AI 的工具集合已经停止流式增长。状态检查覆盖本组全部 parts，结合标准 `isError`，不只读取最后一条或外层合并消息的状态。这里的“组完成”不是“整轮 Run 完成”，也不是第一条调用完成。

本轮检查的 `RunActivityMiddleware.awrap_model_call` 在模型响应形成完整有效消息后才发布 `SourceActivityRecord`；因此，收到身份匹配的 source record 即可确认该 source 的模型输出已结束，随后只需等待本组工具终态，无须等整轮 Run。工具执行完成之前收到 source record 也不提前收起。缺少 source record 的兼容/历史路径，使用官方 runtime 对原始来源消息流结束的确认；无法独立确认来源结束时保持保守展开，直到官方流结束或历史加载已确认完成，不用任意延时猜结束。存在 source record 的正常路径不能退化成等待整轮运行完成。

稳定组身份包含当前 Thread、`logicalRunId`、`branchCheckpointId`、子任务作用域（如有）、原始来源消息与本组首个 tool-call ID；复用 source record 已有的运行/分支身份，不新增另一套分支推导。增加调用、审批恢复、连接重建和同一历史重读不能把同一组当成新组；最新 transport run ID、数组序号和当前数量不参与稳定键。真正新分支、新重试调用及新 Thread 隔离选择。旧历史缺少运行/分支注释时，仅在当前官方消息/分支视图内保留选择，分支切换即丢弃这类无完整身份的临时选择，不能凭缺省值让不同分支共用键。

手动选择是当前已挂载会话的 UI 状态，不写入 checkpoint、后端 Store 或 localStorage。组件仍存活时保留选择；真正卸载或刷新后按历史/运行默认值重建，不在第一版增加跨卸载偏好缓存。外层 Run Activity 的开闭不会批量重置内部组选择。

单次工具详情默认收起，仅用户展开；需要动作的已有详情沿用现有自动揭示行为。组展开不自动展开所有工具详情，组收起不清空已展开详情的选择。若官方折叠内容卸载导致选择丢失，使用其公开保留挂载能力或在现有 owner 中保存最少开闭选择，不新增工具状态缓存。

## 10. 参数、结果与已有专属 UI

单次调用展开后顺序为：必要的插件/工具身份信息、调用参数、返回结果。参数和结果上下排列、同时可见，不采用二选一标签页。

对象/数组使用 JSON 格式文本；普通文字、命令输出沿用文本/代码展示；复用已有 ToolFallback 的媒体、图片缩放及 `MediaDeliveryArtifactV1` 处理，不把整个媒体 envelope 或 base64 当 JSON 展示。被隐藏的字段只展示安全占位，不向服务器索取原始副本。

参数尚未完整时展示当前公开的流式参数文本，不抛 JSON 解析异常；无参数显示“无调用参数”。运行中没有结果显示“等待返回结果”；已成功而没有内容显示“无返回内容”。有真实错误时同时保留参数与安全错误结果，避免只有红色提示而无法核对调用内容。

详情使用现有代码/文本组件及复制能力；没有现成复制入口时不强制新增。组内容建议最大高度为 `min(360px, 45vh)`，单个参数或结果文本区域建议最大高度为 `min(280px, 35vh)`；仅超出时内部滚动，不截断底层实际记录。小窗口减少高度，保留焦点可达。具体 CSS 可按真实渲染调整，不能把必要的审批按钮困在不可达滚动区。

`task`、`write_todos` 及其他已有专属工具 UI 保持官方注册优先级：已有专属 UI 不再叠加一个普通 Fallback 记录。委派继续进入原有只读子会话；其中的普通调用与根会话共享本设计。只读会话展示参数、结果与审批历史，不获得批准、重试或重新执行能力。

本设计不新增重试执行按钮；折叠、展开、复制与查看历史均不触发工具执行或恢复。

## 11. MCP 展示事实与安全边界

### 数据来源与拟新增部分

不能仅用当前插件目录装饰历史调用：插件可以改名、更新或卸载，别名也可能有哈希。采用按调用冻结的最小展示事实，以 Agent 已验证且本轮冻结的 `PluginToolCatalog` 为来源。

拟在既有 `SourceActivityRecord` 中增加可选的逐工具展示注释，经现有 `push_ui_message/ui_message_reducer` 路径持久化及回放。注释绑定原 AI 来源和 tool-call ID，包含足以表明 MCP 来源、安全插件身份/显示名、原生工具名及 MCP 可读标题的信息。它不包含 args/result、状态、计时、风险决策、权限、endpoint、token、命令或环境。

这是设计要求，当前代码尚无该字段。字段名、长度界限和 Python 类型放在现有权威 typed source 中，前端类型经 [presentation contract 导出](../../../apps/backend/agent-server/scripts/export_presentation_contracts.py)和[生成脚本](../../../apps/desktop/scripts/generate-presentation-contracts.mjs)产生；不在本文手写第二份 schema，也不修改 LangGraph 官方 tool-call 对象结构。

注释在该次模型响应形成有效 tool call 时生成，不以工具成功返回为前提，因此等待审批、执行失败和取消也能得到类型与名称。必须通过 handler 当前实际使用的冻结 catalog 确认；不为取显示名再次进行 MCP discovery，不触发健康检查或新权限。

根调用与拥有同一已验证 catalog 的通用子智能体均须接入该注释；无 MCP 能力的知识子智能体无需虚构 catalog。实施者应在官方 middleware/运行上下文扩展点传递同一只读引用，不用跨运行全局可变 map 或从父会话当前插件列表猜子调用。

### 流式、历史与校验

1. 流式名称早于展示注释到达时，先显示安全的记录名称和通用图标；有效注释到达后只更新标题/类型，不改变调用 ID、排序或开闭选择。
2. 历史有注释时，即使插件已经更新或卸载，也保留调用当时的身份和名称。不同 Thread、来源或子任务的注释不交叉使用。
3. 缺少注释的旧历史不回填、不执行 discovery；内置工具按确切身份展示，其余使用通用回退。此为旧数据的明确限制，不承诺恢复不存在的历史元数据。
4. 新注释字段可选，保证新客户端可读无注释的旧历史；前端严格解析器及生成类型同步更新。若更新既有 source UI 项，必须完整保留原分类、identity 等事实，不覆盖已有 timing 或 approval 数据。
5. 注释存在但身份冲突、重复 tool-call 归属或字段校验失败时，忽略该显示增强并安全回退，不阻塞原消息，也不将它当作授权信息。
6. schema 是公开 typed source 生成的结构；前端 runtime validation 使用它或对应权威验证逻辑，不维护另外一套松散 MCP 身份解析协议。

标题、参数和返回结果只消费已有公开消息或新增安全展示字段。Frontend 不读取 Host 私有安装文件、后端原始参数、secret 或本机工程目录；不将本机完整路径、raw command、environment、URL 凭据、控制 token 放入新标题、日志、tooltip、ARIA 或持久化。需要遮蔽的信息由知道它的现有 boundary owner 提供安全表示；不把前端正则脱敏当作授权或安全边界。

## 12. 组件与文件职责

| Owner | 预期职责 |
| --- | --- |
| `tool-group.aui.tsx` | 保留官方 Root/Trigger/Content；局部支持操作摘要与类型图标；通过受控接口实现最少展开选择 |
| `tool-fallback.aui.tsx` | 普通工具行头、独立状态、参数/结果层级；复用既有错误、媒体、审批内容 |
| `run-activity-presentation.tsx` | 将已有 source annotations、官方 group 和工具 parts 交给上述组件；覆盖根调用实际入口，不重建消息列表 |
| `task-presentation.tsx` | 共享普通调用展示；保留委派入口、独立作用域与只读 capability |
| `thread.aui.tsx` / `MyAssistant.tsx` | 仅在既有组合点连接必要 renderer/安全数据；不承载工具内部名称规则或另建 runtime |
| 小型共享展示模块（确有两个 owner 使用时） | 对现有 parts 派生分类、摘要和安全对象文本的纯函数；不持有远端权威状态 |
| `run_activity.py` 及其现有工厂调用点 | 只发布最少 MCP 描述事实，沿用官方 middleware 和既有 UI 注释路径 |
| 现有 presentation contract 生成及解析文件 | 从 Python owner 生成类型并校验新增可选字段 |

组件扩展优先在已安装 registry source 内完成；不得为项目定制复制官方组件。实施前核对当时安装版本的公开接口；如果需要新组件，先检查官方 registry 和现有同职责 owner，再决定是否安装。更新官方组件时保留这些已接受的局部定制。

## 13. 验收要求

以下是未来实施需要通过的验收，不是本轮已执行的测试。

| 场景 | 必须观察到的结果 |
| --- | --- |
| 内置文件、命令、网页、知识检索调用 | 对应类型图标和动作/对象摘要；没有伪造的创建、diff 或执行事实 |
| RFEM、Rhino 及未知新 MCP 工具 | 相同 MCP 图标；按官方标题顺序回退；无逐插件工具硬编码 |
| 同名 MCP 工具来自不同插件 | 可区分来源，原始身份在详情可查 |
| 多种类型、重复调用与中间 commentary | 摘要有序去重；全部实际调用保留；不跨说明或 source 合组 |
| 并行完成顺序不同 | 类型图标稳定；组状态覆盖全部调用；非最后一条的失败不会消失 |
| 运行、完成、失败、取消、待审批 | 类型图标不切成状态图标；状态语义真实且可访问 |
| 自动及手动展开 | 未手动时运行展开/完成收起；手动展开和手动收起都能抵抗后续流式更新 |
| 流式追加调用、审批恢复、同一历史重读 | ID 稳定，无折叠闪动、重复调用或选择串组 |
| 详情展开 | 参数和结果同时存在；部分 JSON、空结果、错误结果、图片、超长输出均可读 |
| 专属 UI / 子会话 | 不重复呈现 Todo/委派；子会话风格一致且保持只读 |
| 插件改名、更新、卸载后回放 | 有调用快照时标题保持历史事实；无快照时明确安全回退 |
| 缺失/冲突注释、哈希别名、未知工具 | 原始记录仍可展示，不猜来源，不抛整页错误 |
| 主题、窄窗口、减少运动、键盘 | 无横向撑开；焦点和展开名称正确；长内容可滚动；关闭动效仍能辨认运行状态 |
| 安全边界 | 新标题/详情/辅助名称不引入 Host 路径、secret 或控制字段；开闭不触发执行 |

测试重点是行为和边界，不逐个验证图标组件名称。需要 focused component tests、真实官方 Runtime 的浏览器交互与截图，以及适用的 Windows Tauri WebView 验收。deterministic fixture 不证明真实工程软件或模型链路通过。

从 `apps/desktop` 运行 owning tests 和现有命令：

```powershell
pnpm exec jest --runInBand --runTestsByPath src/components/assistant-ui/elements/__tests__/tool-fallback.aui.test.tsx src/components/chat/__tests__/run-activity-presentation.test.tsx src/components/chat/__tests__/task-presentation.test.tsx
pnpm exec playwright test tests/e2e/tool-activity.spec.ts
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
node scripts/generate-presentation-contracts.mjs --check
pnpm run check:media-result-contracts
```

新增 ToolGroup/共享展示测试与 owner 就近放置，并加入 focused 集合。若实现涉及插件 public contract，另跑 `pnpm run check:plugin-contracts`；没有此变化不扩大契约修改范围。

Agent 展示注释若按本设计补齐，从 `apps/backend/agent-server` 运行已有 owner 的 focused tests、contract 生成检查及作用域要求的完整 `uv run python -m pytest -q`；具体 focused 文件由实施计划从现有测试确定。只读检查、fixture、真实 Provider、MCP/RFEM/Rhino 和原生 Tauri 验收分别报告，不互相替代。

代码变更后按仓库规则运行 `graphify update .`；文档变更从根目录执行 `pwsh -NoProfile -File scripts/check-docs.ps1` 并检查受影响 path 的 `git diff --check`。只修改本任务文件，不修复或提交其他并行工作的失败。

## 14. 文档影响、实施前提及留给实施者的选择

spec 批准后才进入实施计划和产品代码修改。实施时同步更新最近的 Desktop frontend/design-system/architecture 文档，记录稳定的工具呈现规则；Agent 展示注释变更更新 Agent architecture；user-visible behavior 写入已有 Changelog，成熟度只依据实际验证更新 status，不把本 spec 写成已实现能力。

实施者可以决定：在现有 owner 内纯函数的命名、必要的 schema 字段命名与界限、符合真实布局的最终滚动高度，以及 focused tests 的新增文件。图标名称、16px 尺寸和 1.75 描边按已确认值实施；其余选择必须满足上述行为，不能引入新 runtime、复制 schema 或扩大权限。

本设计需要用户一起审阅的默认值是：独立状态位置的文案、组内失败也在无人手动操作时自动收起但摘要显示异常、手动开闭不跨真正卸载/刷新保存、MCP 同名时补插件名，以及仅为可靠历史展示补充最少安全注释。除此之外不依赖用户再逐个选择工具图标或逐条命名 RFEM/Rhino 工具。
