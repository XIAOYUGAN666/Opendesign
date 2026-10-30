# 工具活动 UI 设计

日期：2026-10-30。

状态：用户确认的设计基准；工具类型图标、尺寸、描边及分类展开样式由图标选择和 Tool Detail Study 02 交互预览确定。后续用户已授权在 005 分支当前会话实施；实施和门禁记录见[配套计划](../plans/2026-10-30-tool-activity-ui.md#执行记录2026-10-31)，当前能力及原生限制以[当前状态](../../status.md)为准。下文的“设计前现状”和原规划范围保留其形成时语境，不替代当前代码证据。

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
9. 不同类型工具使用各自适合的详情内容；命令采用 Shell 面板，文件采用内容/变更面板，搜索采用查询结果面板，MCP 采用统一 JSON/媒体面板。输入与结果仍同时可见，不要求都渲染成两块原始 JSON。
10. 第一版包含 `edit_file` 成功操作的真实修改前后 diff，优先使用 assistant-ui 官方 Code Diff。只有替换参数、成功文字或当前磁盘文件不足以证明该次调用的实际 diff，必须补齐对应操作的事实。
11. 设计讨论阶段先完善 spec；用户随后明确要求按已确认方案编写 plan。本轮不安装组件、不修改产品或测试代码，不把写 plan 当作执行授权。
12. 已知内置工具通过官方 toolkit 注册只负责显示的 renderer，同类工具复用组件；动态 MCP 工具经 Fallback 入口使用统一的 MCPToolUI，未知工具保留通用 ToolFallback。分类 renderer 集中在 `components/assistant-ui/elements/tool-ui/`，统一命名为 `类别-tool-ui.tsx`；TerminalBlock、CodeDiff 等官方基础内容组件放在 `components/assistant-ui/elements/`，既有 ToolFallback、ToolGroup 保留原位置。
13. 展开后的视觉采用用户查看并要求写入 spec 的 Tool Detail Study 02：15 类可见工具的内容顺序和面板形式按第 10.2、10.5 节固定，完成/运行中/失败/空结果使用相同详情位置切换；不把设计页的类别导航、状态模拟器或评审按钮加入产品。
14. 运行中的单次工具行标题与运行中的工具组摘要都使用官方 shimmer 闪光文字效果，保持类型图标不变。完成、失败、取消、待审批及状态未确认的历史不持续闪光；减少运动设置下停止动画但保留运行文字。此项是用户在编写 plan 时追加确认的要求。

图标选择和展开预览中可见的布局、信息顺序与状态表达已确认，不再留给实施者另选一套样式。未在预览中实际展示的取消/审批细节、旧历史回退、数据补齐方式及容量界限仍是本设计提出的默认值，供用户随本文一起审阅；不能将视觉确认扩大为逐项指定技术实现或授权实施。

## 2. 范围与职责

主要职责属于 Desktop Frontend：工具展示分类、行头、分组摘要、展开选择、分类详情，以及通过官方内容组件呈现参数与结果。Agent Server 补充按调用冻结的 MCP 安全展示事实，以及其文件执行 owner 捕获、验证和持久化的真实文件变更事实；后端不决定 UI 文案、图标或布局。

Tauri Core、MCP Connector 的运行职责不变；不为此修改 RFEM、Rhino 的执行 schema、进程管理或工程软件操作。不新增 runtime、独立工具状态库、工具执行代理或前端执行器。

本设计沿用现有 Run Activity 的时间、过程说明、最终回答与审批位置。子智能体继续使用已有调用入口和只读会话，不重新建设任务面板。计划继续使用已有 Todo 呈现，不在工具组里再复制一个计划列表。

用户的“来源”截图用于说明 MCP 图标、工具名称和展开详情的视觉，不在本轮新增来源目录、来源侧栏、引用系统或附件管理功能。第一版新增的是只读真实文件 diff 和基于真实 diff 的增删行统计；不新增应用/撤销补丁、接受/拒绝修改、交互终端或 MCP Apps。没有真实变更数据时不展示 `+9 −0` 等统计。

真实 diff 的必选范围是主会话及具备相同文件工具的子会话中的 `edit_file`。`write_file` 在同一捕获机制能够确认新建或覆盖及真实前后内容时也采用变更视图，否则仍采用写入内容与结果面板。`execute` 或 MCP 工具造成的任意工程模型/文件副作用不自动扩展为逐文件 diff；Shell/MCP 仍展示实际调用输入和返回内容，不推测未提供的变更。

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
| [现有 Workspace backend](../../../apps/backend/agent-server/app/agent/params/backend/lazy_workspace.py) / [E2B 适配](../../../apps/backend/agent-server/app/workspace_runtime/sandbox/e2b.py) | 通过官方 `SandboxBackendProtocol` 惰性委托给 `AsyncE2BSandbox`；尚无逐工具调用的真实 diff 记录 | 在现有 backend/middleware 扩展点捕获文件变更，不替换文件工具 schema 或重写官方执行器 |

本轮另核对了安装依赖的文件工具：官方 `edit_file` 将 `EditResult` 的成功结果转为替换成功文字，结果对象只提供 path/occurrences/error，没有完整前后文件；`execute` 的 `ExecuteResponse` 提供合并输出、可空退出码及截断事实，官方工具使用 artifact 携带已知退出码。它们尚未等同于前端已经拥有 diff、独立 stdout/stderr 或每行实时输出。

当前 `elements` 目录已有 ToolFallback、ToolGroup、Markdown、图片和文件组件，尚未安装本设计需要的 Terminal Block、Code Diff 或专属文件查询组件；官方站点提供组件不代表项目已经接通。

assistant-ui 官方文档确认：ToolGroup 默认收起，支持受控展开；自动展开/收起是应用通过该接口组合出的策略，并非官方现成默认行为。工具 UI 可只提供 renderer，复用已有 LangGraph/MCP 后端，无需把执行逻辑移到前端。

参考：[Tool Group](https://www.assistant-ui.com/elements/tool-group)、[Tool UI](https://www.assistant-ui.com/docs/tools/tool-ui)、[Terminal Block](https://www.assistant-ui.com/elements/terminal-block)、[Code Diff](https://www.assistant-ui.com/elements/code-diff)、[Tool Timeline](https://www.assistant-ui.com/elements/tool-timeline)。Tool Timeline 仅作图标、动作、对象的视觉参考，不用它替换已有 Run Activity 或新建平行步骤数组。

## 4. 实现路线与取舍

讨论过的两条路线：

| 路线 | 做法 | 取舍 |
| --- | --- | --- |
| A：官方组件上的展示定制 | 已知工具用官方 toolkit 的 backend `render` 注册，同类复用内容组件；动态 MCP/未知调用分别用 MCP/通用 Fallback；复用官方 ToolGroup、Terminal Block、Code Diff | 沿用现有状态、动画和审批；需要在唯一 provider 接入 toolkit，并完成真实 diff 数据接线 |
| B：后端声明整套 UI | 后端统一定义全部图标、中文动词、状态文案及分组标题，前端按声明绘制 | 增加展示契约与版本负担，将前端文案职责推入 Agent；第一版收益有限 |

采用 A，并按用户后续要求进一步收紧为“官方组件优先”。不为展示定制复制 ToolGroup、ToolFallback 或创建第二套折叠基础组件。确需两个以上 owner 共享分类和摘要纯函数时，才增加小型共享模块，理由是共享职责，而非对官方组件套一层包装。

已知工具采用官方 toolkit 注册，Fallback 只处理未匹配的动态 MCP/未知调用。官方 Toolkit API 可用于普通 backend renderer 对象，不要求 `"use generative"` 编译或更换现有 LangGraph runtime；参考 [Tool UI 的已有后端工具章节](https://www.assistant-ui.com/docs/tools/tool-ui#2-ui-only-for-existing-tools)与 [defineToolkit](https://www.assistant-ui.com/docs/api-reference/tools/toolkits#definetoolkit)。

后端的补齐限于插件来源、工具名称及与实际文件操作绑定的前后内容/变更事实，不承担文案、图标、分组或展开状态。真实 diff 可以在前端用成熟差分库从已验证快照派生，再映射到官方 Code Diff 的公开 props；这只是展示计算，不生成文件执行动作或第二份文件权威状态。

## 5. 信息结构与视觉

```text
用时 24 秒 ▾                         ← 已有整轮运行区

助手的过程说明……

[终端] 运行了命令、搜索了网页 ▾       ← 工具组摘要
  [终端] 已运行 检查依赖 ▸           ← 单次调用
  [终端] 已运行 检查依赖 ▾
      Shell
      $ 安全命令展示
      实际输出……
      实际结束状态

  [编辑] 已编辑 model.py ▾
      model.py                       +实际新增行数 −实际删除行数
      实际修改前后形成的 unified diff……
      本次编辑的参数摘要与执行结果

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
| `running` | 动作文案或 MCP 标题使用官方 shimmer，独立位置显示“运行中”；其所属运行中工具组摘要也使用 shimmer，减少运动时保留文字 | 参数按已有流式能力更新；结果区域显示“等待返回结果” |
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

## 10. 分类详情、参数和返回内容

### 10.1 统一交互与官方组件组合

不同工具共享外部行头、状态和 disclosure；展开内容按操作类型变化。“输入与返回结果同时可见”指语义上的信息完整，不要求重复绘制“参数 JSON / 结果 JSON”两块。Shell 的命令行是输入，下面是输出；文件面板的文件名/读取范围是输入，正文是结果；MCP 的参数与结果仍采用有标签的两段内容。必要的额外参数以紧凑说明或 JSON 补充，不能因美化丢失 `replace_all`、读取范围等会改变调用含义的参数。

本项目实施路径采用官方 `defineToolkit`、`Tools({ toolkit })` 和 `AuiConfig`：在现有唯一 `AssistantRuntimeProvider` 上注册已知内置工具的 backend renderer，继续使用同一个 `useStreamRuntime`。toolkit 条目仅声明后端工具身份与展示 renderer，不重复 Python 工具参数 schema、不设置前端 `execute`、不改变模型可用工具；使用普通 TypeScript toolkit，不增加 `"use generative"` 编译器或 Next 服务端 route。

显示选择顺序为：官方已注册工具 UI（包括 toolkit 的已知内置工具 renderer）→ 未注册工具的 Fallback router → 有验证过来源的 MCP 使用统一 MCP Fallback，其余使用官方通用 ToolFallback。不能把已知内置工具也塞进 Fallback 的工具名 switch。缺少 MCP 身份证据的旧历史仍按既有安全回退规则处理，不从名称猜插件来源。所有组件在原有 ToolGroup 内以 inline 方式显示，不用 `standalone` 绕过组折叠。

按名称注册的是条目，不是要求每个工具各建一个文件：`ls/glob/grep` 共用 QueryResultsToolUI；`read_file` 的普通文件、技能和记忆共用文件内容组件；`write_file` 使用同文件中的写入适配与共享内容视图；`execute/edit_file/web_search/search_knowledge` 各用其有独立内容职责的 renderer。`task/write_todos` 的 toolkit 展示适配仍委托已有委派/Todo owner，原分组、侧栏和状态读取路径不变，不为注册而复制一份计划或子会话。原有特殊 UI 的注册/分组优先级须在真实 Runtime 测试中验证。

原始 schema、工具可用性与执行状态仍由 Agent/官方 runtime 提供；前端 renderer 的类型和 runtime validation 只保护公开展示输入，不成为第二份工具定义或权限表。

`ToolFallback.Root/Trigger/Content/Error/Approval` 继续作为可复用的官方组成部分，保留通用 disclosure、错误与审批能力。官方 ToolFallback 本体保留原通用参数/结果排版，承担未知工具回退；不把 Shell、Diff、搜索等产品分类逻辑搬进该文件。为已确认图标、标题配置所需的最小官方组件扩展保留默认行为，不能借此重写成一个集中式工具 UI 引擎。

多个专属 renderer 如需共享行头、参数摘要和官方 parts 组合，可在项目工具 UI 目录提供一个共享 frame；它只复用官方 Root/Trigger/Content/Error/Approval，不复制折叠/动画、错误解析、焦点恢复、媒体或审批状态机。已被 Run Activity 外层接管的审批仍由原 owner 显示；通过窄的展示 context 将该所有权及安全 MCP 描述投影给 toolkit renderer，不能因为 renderer 绕过 RootToolFallback 就重复出现审批按钮。展示 context 不保存 messages/tool result/approval 副本，不是新的 assistant runtime/provider。

根 Run Activity 和子会话都必须保留官方 renderer 解析和 `part.toolUI` 优先级，再为未注册调用连接同一个 MCP/未知 Fallback router。只读子会话须在原 readonly runtime scope 内取得 renderer，不能把根会话捕获的结果/回调带进去。

新内容组件优先采用官方 registry。实施时核对当前版本、运行官方 registry 查看/预览与安装，按仓库 Windows 路径规则归位；不复制网站示例为自维护组件，不创建第二套 ToolFallback 或折叠基础组件。官方组件缺少必要错误/未知态时，在其已安装 source 中做最小展示扩展；保留公开 props、无障碍和现有行为。

### 10.2 各类详情

| 类型与调用 | 同次展开可见的输入 | 已确认的完成态内容与信息顺序 | renderer / 官方组件及回退 |
| --- | --- | --- | --- |
| 命令 `execute` | Shell 标题、安全命令行；可公开的虚拟 cwd（若实际提供） | 单面板上方命令，下方等宽合并输出；底栏分别显示真实耗时和退出码，不将结果再套成 JSON | `RunCommandToolUI` → 官方 TerminalBlock 的 paper/主题外观；不要求接口不存在的 stdout/stderr 拆分 |
| 读取普通文件 `read_file` | 面板头文件名/虚拟路径、可识别的语言；正文上方实际读取范围 | 正文为只读代码/纯文本；可信时提供正确行号，底部说明返回内容类型；图片/PDF 沿用现有内容能力 | `FileContentToolUI`；复用现有 Markdown/代码能力，按需安装官方 Syntax/Shiki Highlighter，不执行返回文本中的指令 |
| 写入文件 `write_file` | 文件名/虚拟目标、实际写入内容及必要参数 | 内容面板显示本次写入文本，底栏显示原写入结果；不凭成功文字推断创建/覆盖 | 同一 `FileContentToolUI` 的写入适配；取得第 10.3 节规定的快照时可用真实 CodeDiff，不能把所有写入画成新增 |
| 编辑文件 `edit_file` | 文件名、diff 中的前后变更与可见 `replace_all` 等语义；补充参数可在面板内展开 | 头部文件名及真实 `+新增 −删除`，正文只读 unified diff，删除/新增行分别浅红/浅绿；底栏为真实替换结果和必要参数 | `EditFileToolUI` → 官方 CodeDiff，第一版必须接通；失败/审批/证据缺失不伪造已应用 diff |
| 浏览目录 `ls` | 顶部目录范围 | 条目列表中区分文件/目录，显示实际名称；有可靠计数时头部显示条目数；默认不增加文件树导航 | 共享 `QueryResultsToolUI`；只有返回结构可验证时画列表，否则保留原文，不猜层级 |
| 查找文件 `glob` | 顶部匹配模式与范围 | 正文为本次返回的路径列表；有可靠计数时显示匹配数 | 同一 `QueryResultsToolUI`；不把每条路径再变成独立工具调用 |
| 搜索内容 `grep` | 顶部查询词、范围和影响结果含义的模式 | 按返回路径区分命中块，展示实际行号、文本和可验证的匹配高亮；可靠时显示命中数 | 同一 `QueryResultsToolUI`；格式化文本不推断行号，截断/分页结果不声称总数完整 |
| 搜索网页 `web_search` | 上方紧凑查询词标签及本次必要参数 | 下方轻量结果列表：标题、来源域名、摘要、真实链接；不强制使用与代码面板相同的灰底大容器 | `WebSearchToolUI`；官方 Web Search 合适时组合，安全文本/JSON 为数据不匹配时的回退，不猜链接或 favicon |
| 检索知识库 `search_knowledge` | 面板头查询词 | 下方为已有证据文本与原工具提供的文件/页码/段落定位，分条轻分隔；实际可靠时显示返回段数 | `KnowledgeSearchToolUI`；紧凑现有内容组件，不新增来源侧栏、引用系统、推测的评分或私有读取 |
| 读取技能 `read_file` 的 `/skills/` 路径 | 技能虚拟路径与实际范围 | 与普通文件相同的只读正文面板，行头保留 Boxes 图标和技能标题 | 复用 `FileContentToolUI`，不另建技能详情 renderer |
| 读取记忆 `read_file` 的 `/memories/` 路径 | 记忆虚拟路径与实际范围 | 与普通文件相同的只读正文面板，行头保留 Brain 图标和记忆标题 | 复用 `FileContentToolUI`，不复制权威记忆或新增管理入口 |
| 更新计划 `write_todos` | 本次实际计划项与状态；必要额外参数可补充展开 | 沿用现有 Todo owner 的计划项，区分已完成、进行中与待处理；可由实际项派生已完成数 | toolkit 复用原 Todo UI，仅按共同视觉协调，不在详情中再复制已显示的计划列表 |
| 子智能体 `task` | 原委派身份与任务输入 | 沿用原 owner 展示返回摘要和现有只读子会话入口；阅读位置可按原交互进入侧栏 | toolkit 复用原 Task UI；预览的行内子会话示意不替换实际既有入口或创建另一套子消息列表 |
| 全部 MCP 工具 | 头部为可公开插件/工具身份；上段有标签的格式化参数 | 同面板下段有标签的结果，按实际返回类型呈现 JSON、文本或媒体；参数与结果由细分隔线区分 | `MCPToolUI`；复用代码高亮、媒体/图片查看器，不为 RFEM/Rhino 分别硬编码结果 schema |
| 未知工具 | 已公开参数，保持“调用参数”区 | 官方通用“返回结果”区及真实错误/媒体内容 | 原 ToolFallback 保持通用排版，不因为前面各类有专属布局而丢失回退能力 |

表中的语言、范围、耗时、计数、行号、定位、退出码、替换数和增删数都以本次公开且可验证的数据为前提。未提供时省略对应装饰或说明未知，不能照抄预览中的样例数字。分页/截断的已返回条目数可显示为“已返回 N 项”，不能伪称全部结果数。

Shell 输出只有结束时一次返回时就一次展示，不用定时动画伪造实时逐行输出；只有实际增量输出才增量渲染。`exit_code=None`、取消、审批或未确认时不得让 Terminal Block 的默认 `exitCode=0` 生成成功勾号；显式传入真实事实，必要时在官方组件 source 增加未知状态的最小表示。合并输出不标成独立 stdout/stderr，真实截断/输出卸载不标成完整输出。

MCP 对象使用 JSON 格式化与高亮；普通文字按文本显示；复用已有 `MediaDeliveryArtifactV1` 的原内容恢复和媒体检查，不把 envelope 或 base64 打成 JSON。参数和结果即使放在同一个视觉容器内也有清晰分隔和可访问名称；不以空对象代替实际缺失的数据。

预览页的 JSON/文本/媒体切换是同一 MCP 样式的样本选择器，不是将一个真实返回任意转换为另两种结果。产品按实际内容类型渲染；同次返回确实包含多种内容时全部保留，只有有助于浏览真实内容时才提供内容切换，不凭标签制造模型图、结果文字或另一份 JSON。

参数尚未完整时展示当前公开的流式参数文本，不抛 JSON 解析异常；无参数显示“无调用参数”。运行中没有结果显示“等待返回结果”；成功无内容显示“无返回内容”。返回错误时保留安全参数与实际错误，运行/审批中的编辑若展示 old/new 参数，必须标为“待执行的替换内容”，不能冒充已应用 diff。

### 10.3 第一版真实文件 diff

**含义与范围。** diff 对应一次确切 `edit_file` 在本 Thread 的 `/workspace` 执行环境内实际造成的文件内容变化。它是执行环境中的变更证据，不等于本机项目已经提交/同步成功；现有 Workspace seal、ChangeSet、apply/conflict 仍是本机写回事实源。整轮 base snapshot 到最终文件的差异不是单次工具 diff。

**内容来源。** 使用同一次已授权文件操作前后的完整、未加行号的文件内容。不能把 `read_file` 的分页/截断文本当完整前像，不能把 `old_string/new_string` 当完整文件，也不能在用户展开历史时读取“现在的文件”回填旧 diff。`replace_all` 的所有实际替换、上下文、行号和增删统计都来自该操作的已验证前后内容。

**官方扩展点内的捕获。** 在现有 `LazyWorkspaceBackend` / `SandboxBackendProtocol` 与标准 `AgentMiddleware.wrap_tool_call` 扩展点组成捕获机制：关联真实调用身份，取得精确字节前像，调用既有官方 backend 的编辑方法恰好一次，取得成功后的精确字节后像，验证后发布展示事实。读取用官方受限 backend 下载/读能力或现有执行环境 owner，不访问 Windows host，不修改依赖包、不复制工具 schema、不替换为模型可调用的新工具，也不直接使用官方私有编辑 helper。

**授权顺序。** 捕获位于既有审批、permit 与立即执行 gate 允许的执行边界内；拒绝/待审批时不得为 diff 提前打开 Workspace、读取文件或消耗执行权限。所需内部只读捕获不能成为绕过文件读取权限的入口：按现有允许的文件范围及公开展示边界处理，不可公开时仅记录不可展示原因。对技能、记忆和附件的只读挂载不尝试捕获写入。捕获的内部读不另生成模型工具调用或污染用户可见调用计数。

**并发与真实性。** 同一执行环境、同一规范化文件的受控编辑/写入由现有执行 owner 的操作级互斥串行捕获，并在成功后验证后像与前像、实际替换语义及执行结果一致。同文件后续操作等待当前前后像捕获结束；异文件不施加不必要的全局串行。实际写入仍委托给官方 backend，捕获不替代它的匹配、拒绝或 `replace_all` 行为。与命令或后台进程可能发生的外部写入不能仅靠应用锁排除；若前后像、文件身份、变更语义或执行结果不能排除混入其他修改，则标明证据冲突、不给出冒充该次调用的 diff。实施计划必须证明正常 UTF-8 文本编辑可获得一致证据，而不能把整个功能实现为恒定不可用。

**身份与持久化。** 按 Thread、logical run、分支、task/source/tool-call ID 及执行环境 generation 绑定该次捕获；结果使用标准 `ToolMessage.artifact` 承载有版本、受大小约束的文件变更展示事实，并随现有 checkpoint 持久化和回放，不另开文件查询 API。调用局部关联/互斥只服务正在执行的操作，不成为第二份远端状态库；持久事实以对应 ToolMessage 为准。schema 来自 Python owner，纳入现有 presentation contract 导出/生成链；与既有 `exit_code`、其他 artifact 和媒体 envelope 组合，不能覆盖或丢弃原 artifact。不得把完整快照附加到模型可见 content、额外发模型请求或重复存入 source annotation。

**展示。** 首选官方 Code Diff 的只读 unified 形式：文件名、真实新增/删除行数、上下文与增删行着色；参数语义与原执行结果在同一次展开内可见。差分计算使用完整已验证文本，统一处理行末换行、LF/CRLF 和空文件，不用简单参数行数相减。行号只能来自真实前后像；若安装版本的官方组件没有行号 seam，可省略行号而不能用文本伪造行号。刷新及同文件下一次编辑不能改变既有调用的 diff。

**可用性与限制。** 正常、大小范围内的 UTF-8 文本成功编辑是第一版必须通过的场景。设计默认每个前/后像分别不超过 256 KiB，单调用新增文件变更展示事实的序列化上限为 1 MiB；该上限不用于截断或覆盖原有媒体及其他 artifact，后者继续遵循原 owner 的限制。差分上下文默认前后各三行，长 diff 以官方折叠/滚动展示。大小以 UTF-8 bytes 计算，持久事实不能通过截断一半前像/后像伪装完整。完整证据超限、二进制/编码不支持、旧历史缺少快照、捕获失败或冲突时保留真实工具结果，并显示“此调用的差异不可用”及安全原因，隐藏总增删统计。展示失败不回滚、不重放、不把已成功的修改改判成失败；无操作或可验证零差异显示“无内容变化”。常规可验证场景不能使用该降级逃避第一版验收。

不在第一版展示任意 shell 脚本或 MCP 内部写文件的完整变更，不追踪完整文件系统，不建设编辑器。若 `write_file` 获得受同一规则验证的缺失前像和真实新文件后像，可以正确显示新增；否则不声称文件原先不存在。

### 10.4 内容尺寸、只读与错误

内容组件沿用官方复制、展开及主题能力。组内容建议最大高度为 `min(360px, 45vh)`，单个代码/输出/diff 区域建议最大高度为 `min(280px, 35vh)`；超出时内部滚动，必要时横向滚动保留代码列，不横向撑开会话。局部折叠、分页或明确摘要不得默默丢掉真实参数和结果。具体 CSS 可按真实渲染调整，不能把必要审批控件困在不可达滚动区。

`task`、`write_todos` 及其他已有专属 UI 保持官方注册优先级。委派继续进入原有只读子会话；其中普通调用采用相同分类详情和 diff。只读会话展示参数、结果、变更和审批历史，不获得批准、重试、应用补丁、回滚或重新执行能力。

查看详情、计算展示 diff、折叠、复制和回放均不触发工程工具或恢复。所有工具返回内容按不可信数据呈现，不因富文本、URL 或文件内容执行嵌入代码。

### 10.5 已确认的展开视觉基准

用户确认以 2026-10-30 的 **Tool Detail Study 02 / 展开之后，应该看到什么** 交互预览继续完善 spec。预览覆盖上述 15 类可见工具，并展示完成、运行中、失败、空结果和浅/深主题。本文的表格与下列规则是可独立实施的基准，不依赖本机预览服务长期在线。设计稿文件为会话可视化目录内的 `tool-details-preview.html`，生成稿为 `tool-details-study.cjs`；它们不是产品 source、官方 Runtime 截图或真实工程软件调用证据。

**共同层次。** Run Activity → 操作摘要 ToolGroup → 单次工具行 → 缩进的详情。保持已确认的类型图标、紧凑行头与独立状态；详情在本次调用下方原位展开。说明文字仍在组前后，不能被包进工具输出。预览为查看样式而默认展示展开态；产品仍遵守第 9 节的组自动/手动行为和单次详情默认收起，不因视觉确认改成全部默认展开。

**内容面板。** 命令、文件、diff、查询、知识与 MCP 默认采用低对比的浅灰/深灰背景、细边框、圆角、紧凑头部，不加类型彩色背景或装饰性大图标。网页结果保留预览中的轻量列表形式。桌面详情随会话内容列可用宽度伸缩，不用每种工具不同的固定宽度；左侧对齐本次工具标题的正文位置。设计参考为约 12px 圆角、12–16px 内边距，工具行约 28–32px 高；实现映射到现有 design token 与官方 className seam，不为这些数值另造组件。代码保持等宽，标签与补充信息使用弱化文字，标题与正文有清楚层次；长内容遵守第 10.4 节的内部滚动。

**头部与底部。** 面板头显示内容身份（Shell、文件名、查询结果、插件/工具名），必要且有数据时补充语言、条目数或增删统计，右侧提供官方复制能力。底栏仅放本次真实结果、耗时、退出码、必要参数或只读提示，缺失项不填示例值。复制只包含对应公开展示内容，沿用官方复制成功/失败反馈，不加入 Host 原始数据或隐藏字段。代码面板已有复制时不再另叠一套相同按钮。

**输入与结果。** 核心输入随主面板直接可见：命令行、文件名/范围、查询词/模式、任务说明或 MCP 参数。完整的补充原始参数可以放在同一详情内的小型 disclosure；不让它替代默认可见的核心语义。编辑面板直接显示真实 diff、必要参数和执行结果，额外的 `old_string/new_string` 等完整参数可补充展开；参数展示与 diff 证据的权限/体积限制保持一致。计划和子智能体复用原 owner，优先避免重复内容，不能为了套统一面板复制已有专属 UI。

**状态内容。** 运行中在同一详情位置保留已有输入，尚无输出时显示“等待返回结果”；已有真实增量输出时保留输出，不清空后改成等待。失败保留输入和实际错误，错误区使用克制的红色文字/图标；工具行的操作类型图标保持不变。失败、运行中、取消、待审批不带“已编辑/已写入”等完成文案或成功增删统计。成功无内容显示“无返回内容”；查找/搜索的实际空集显示“没有找到匹配结果”，与尚未返回区分。取消、审批、断流沿用其真实官方/原 owner 语义，不因预览状态选择器只有四项而折成失败或成功。

**运行闪光。** 单次调用的动作标题/MCP 标题与工具组的操作摘要均复用现有官方 `shimmer` / `tw-shimmer`，采用文字高光流动效果。组是否展开都不影响运行中摘要的闪光；某个调用已完成而同组其他调用仍在运行时，已完成行停止闪光，组摘要继续。只按对应 scope 的有效实时运行事实启用，不为断流/旧历史中未确认的 running 字段继续播放。保留官方 `motion-reduce:animate-none` 等减少运动能力与可见状态文字；不自建动画计时器、不用明暗频闪，也不把类型图标换回转圈图标。

**主题与范围。** 深色版本保留相同信息顺序和密度，使用语义主题色；diff 的浅红/浅绿在深色下对应低饱和背景，并同时保留 `−/+` 标记。内容在窄窗口可滚动，长路径不撑宽会话。预览中的类别导航、“全部对照”、状态选择器、深色预览按钮、“认可/调整”与意见框都属于设计工作台；不进入聊天产品。示例模型、路径、输出、网页、证据文本和 JSON 均不进入生产 fallback 或被当成真实历史。

## 11. MCP 展示事实、文件变更与安全边界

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

MCP 的调用名称仍放在上述 source 展示注释；文件变更是操作完成后才产生的结果事实，按第 10.3 节放在对应 `ToolMessage.artifact`。两者不混装：前者没有 args/result 或文件内容，后者不重新定义工具执行状态。前端需要同时验证 artifact 版本、调用身份、路径范围、大小和前后像完整性；无效的展示 artifact 不影响原始安全工具结果和原审批事实。

标题、参数和返回结果只消费已有公开消息或新增安全展示字段。Frontend 不读取 Host 私有安装文件、后端原始参数、secret 或本机工程目录；不将本机完整路径、raw command、environment、URL 凭据、控制 token 放入新标题、日志、tooltip、ARIA 或持久化。需要遮蔽的信息由知道它的现有 boundary owner 提供安全表示；不把前端正则脱敏当作授权或安全边界。

## 12. 组件与文件职责

### 12.1 新工具 UI 放置位置

工具 UI 的确定目录是 `D:\AI\Opendesign\apps\desktop\src\components\assistant-ui\elements\tool-ui\`，按用户选择集中存放分类 renderer、注册映射和 MCP 展示组合。TerminalBlock、CodeDiff 等官方基础内容组件放在上级 `assistant-ui/elements/`，既有 ToolFallback、ToolGroup 等官方通用交互组件保留原路径。以下是实施目标结构，本轮不创建或移动这些代码文件。

官方 Terminal Block 文档示例使用 `run-command-tool-ui.tsx` / `RunCommandToolUI`，其中 import `terminal-block.tsx` / `TerminalBlock`；Code Diff 示例使用 `edit-file-tool-ui.tsx` / `EditFileToolUI`，其中 import `code-diff.tsx` / `CodeDiff`。前者是工具调用 renderer，后者是 renderer 使用的基础内容组件，两层名称不能混用。本项目沿用这两个 renderer 示例名称，分别适配已有 `execute` 和 `edit_file`，不重命名后端工具。参考：[Terminal Block](https://www.assistant-ui.com/elements/terminal-block)、[Code Diff](https://www.assistant-ui.com/elements/code-diff)。

统一命名规则：分类 renderer 使用 `类别-tool-ui.tsx` 与对应 PascalCase 导出，例如 `run-command-tool-ui.tsx` / `RunCommandToolUI`、`edit-file-tool-ui.tsx` / `EditFileToolUI`、`mcp-tool-ui.tsx` / `MCPToolUI`。官方页面展示这一命名示例，本项目将其确定为目录内所有分类 renderer 的约定，不把它描述成官方强制规范。`terminal-block.tsx` / `code-diff.tsx` 保留官方基础组件名称及上级 elements 路径；它们不另改名为 renderer，也不替代对应 `*-tool-ui.tsx`。toolkit、context、frame、router 等支持模块按职责命名，不伪装成某类工具 renderer。

“官方 Tool UI”包含官方注册/渲染机制和可组合组件；本项目的 RunCommandToolUI、EditFileToolUI 等是使用这些能力编写的应用 renderer，并不因此成为 registry 自动生成或由上游维护的文件。官方示例将 renderer 放在 elements 根层；本项目仅将应用 renderer 及其支持模块归拢到 `tool-ui/` 子目录。TerminalBlock、CodeDiff 按官方 registry 安装在 elements 根层，实施时核对实际 registry target 与仓库 Windows 路径规则，保持单份 source，不在子目录复制。后续 CLI 更新应核对 source 路径并保留局部定制，不能假设应用 renderer 会被自动维护。

```text
D:\AI\Opendesign\apps\desktop\src\components\
├─ MyAssistant.tsx                         现有唯一 runtime/provider；挂载 toolkit
├─ assistant-ui\
│  └─ elements\                            既有通用交互组件保留原位置
│     ├─ tool-fallback.aui.tsx              通用 Fallback + 官方可组合 parts
│     ├─ tool-group.aui.tsx                 工具组 Root/Trigger/Content
│     ├─ terminal-block.tsx                拟安装的官方基础命令内容组件
│     ├─ code-diff.tsx                     拟安装的官方基础 Diff 内容组件
│     ├─ 其他官方工具内容组件              仅按实际需要安装，不复制 source
│     └─ tool-ui\                          分类 renderer 及支持模块
│        ├─ toolkit.ts                     已知工具名 → 只负责展示的 renderer
│        ├─ tool-presentation.ts           共享图标、动作、摘要与安全展示派生
│        ├─ tool-ui-context.tsx            原审批 owner/安全描述的窄展示投影
│        ├─ tool-call-frame.tsx            多个 renderer 复用的官方 parts 组合
│        ├─ run-command-tool-ui.tsx        execute → RunCommandToolUI + TerminalBlock
│        ├─ file-content-tool-ui.tsx       read_file/write_file → 共享文件内容视图
│        ├─ edit-file-tool-ui.tsx          edit_file → EditFileToolUI + 真实 CodeDiff
│        ├─ query-results-tool-ui.tsx      ls/glob/grep → 共享查询结果视图
│        ├─ web-search-tool-ui.tsx         web_search → 网页搜索内容
│        ├─ knowledge-search-tool-ui.tsx   search_knowledge → 既有证据内容
│        ├─ mcp-tool-ui.tsx                所有已确认 MCP → MCPToolUI，统一 JSON/媒体
│        ├─ tool-fallback-router.tsx       未注册调用 → MCP/通用 Fallback
│        └─ __tests__\                     各 owner 的就近测试
└─ chat\
   ├─ run-activity-presentation.tsx         根运行区及工具组组合
   └─ task-presentation.tsx                 既有委派/子会话呈现
```

这是按实际职责拆分，不是每个工具一份 UI：文件、技能、记忆读取共用文件内容组件，三种查询共用结果组件，所有 MCP 共用一个 MCPToolUI。`file-content-tool-ui.tsx` 可导出读取/写入两个薄适配并复用同一内容视图；已有 Todo/委派 renderer 由原 owner 提供给 toolkit，不复制到新目录。共享 frame/context 只有发生这里已明确的多 renderer 复用时才落实，不创建空壳 barrel、空适配层或另一个 provider 文件。

目录间保留明确的职责边界：分类 renderer 知道应用工具身份、公开 artifact、参数语义及展示策略；上级 TerminalBlock、CodeDiff 和 ToolFallback 负责通用内容/交互。子目录 renderer 单向组合上级基础组件，基础组件不反向 import renderer、toolkit 或 router。`MyAssistant`、Run Activity 与子会话 owner 只接线并提供窄展示投影。既有 Todo/委派 renderer 由原组合点传入 toolkit，避免 toolkit 反向 import `MyAssistant`、Run Activity 或 TaskPresentation 形成循环依赖。目录布局不改变来源或职责，也不允许复制官方组件。

### 12.2 注册、Fallback 与组合职责

已知工具的 toolkit 仅提供 `type: "backend"` 和 `render` 等必要展示设置；通过 `MyAssistant.tsx` 的现有唯一 provider 配置安装 `Tools({ toolkit })`。同一个 toolkit 在根/只读子会话的既有 runtime/client scope 中可用；如果子会话建立独立的 readonly client scope，在其现有 scope 配置相同展示资源并验证 capability，不为工具 UI 新建第二个 assistant runtime。

MCP 不做逐工具静态注册，也不维护 RFEM/Rhino 工具字典。`tool-fallback-router.tsx` 只处理官方 renderer 未匹配的调用：可靠 MCP 来源 → `mcp-tool-ui.tsx` / `MCPToolUI`；否则 → `elements/tool-fallback.aui.tsx`。MCP 的接入机制仍是 Fallback 分流，但分类展示组件统一以 `-tool-ui` 命名，不用 `mcp-tool-fallback.tsx` 作为组件名。未知工具保持官方通用参数/结果布局，按已确认 Wrench 图标等必要展示配置接入；MCP 统一使用 Waypoints 和 JSON/媒体内容。ToolFallback 不 import router 或任何项目专属 renderer。

| Owner | 预期职责 |
| --- | --- |
| `elements/tool-group.aui.tsx` | 保留官方 Root/Trigger/Content；通过最少展示 props 接受由产品 owner 派生的摘要/图标，受控展开，不 import 产品分类模块 |
| `elements/tool-fallback.aui.tsx` | 保留官方通用 Fallback 样式、参数/结果布局、错误、媒体、审批及公开 parts；只做必要的图标/标题等兼容扩展，不负责工具类别 switch |
| 官方新增 `elements/terminal-block.tsx`、`elements/code-diff.tsx` 及按需采用的工具内容组件 | 按官方 registry 安装在 `assistant-ui/elements/`，由子目录 renderer 引用；保留基础组件名与单份 source，不预先手写替代品 |
| `assistant-ui/elements/tool-ui/toolkit.ts` 与各分类 renderer | toolkit 按工具名注册 backend renderers；分类 renderer 共用官方内容组件和 frame，不执行工具或重复维护后端 schema |
| `assistant-ui/elements/tool-ui/tool-fallback-router.tsx` / `mcp-tool-ui.tsx` | router 将已验证动态 MCP 交给 MCPToolUI，其余保留通用回退；不拦截已有按名称注册的 UI |
| `assistant-ui/elements/tool-ui/tool-call-frame.tsx` | 为多个 renderer 复用官方 parts 组合，读取实际 part/capability；不复制官方交互内部实现 |
| `assistant-ui/elements/tool-ui/tool-ui-context.tsx` | 将原 owner 的审批归属及安全 MCP 描述以窄只读投影供 renderer 使用；不复制权威状态或执行回调到错误 scope |
| `assistant-ui/elements/tool-ui/tool-presentation.ts` | 主/子会话及组摘要共享的图标/动作/安全对象文本派生；无 store，不维护第二份工具 schema |
| `chat/run-activity-presentation.tsx` | 保留官方工具 UI 优先级；设置窄展示 context、派生组摘要，并为未注册调用连接 router；不重建消息列表或替换已注册 renderer |
| `chat/task-presentation.tsx` | 保留既有委派 UI，子会话使用相同 toolkit/回退组合；保持 task 作用域与只读 capability |
| `thread.aui.tsx` / `MyAssistant.tsx` | 前者只连接已有 Thread/Parts 公共工具渲染 seam；后者在唯一 provider 挂载官方 toolkit，不承载内容转换或名称规则、不另建 runtime/provider |
| `run_activity.py` 及其现有工厂调用点 | 只发布最少 MCP 描述事实，沿用官方 middleware 和既有 UI 注释路径 |
| `app/agent/params/backend/lazy_workspace.py`、`factory.py` 及 `app/workspace_runtime/sandbox/e2b.py` 的现有适配点 | 以官方 backend 协议连接受限快照读取、一次实际编辑和证据验证；保持惰性 Workspace、权限及官方执行器 |
| 现有 middleware 工厂/受控工具调用扩展点及必要的同职责捕获模块 | 把真实 tool-call 身份传入执行 owner，合并已验证文件变更 artifact，保留原 result/status/artifact；不成为 workflow router |
| `app/agent/params/assembly.py`、子智能体工厂（仅接线需要时） | 让实际拥有同一文件能力的主/子会话共享捕获入口，保证各自身份隔离，不授予新的工具或权限 |
| 现有 presentation contract 导出、生成及解析文件 | 从 Python owner 生成 source 注释与变更展示 artifact 类型并做 runtime validation |
| 前后端对应 owner 的 `__tests__` / `tests`、`tests/e2e/tool-activity.spec.ts` | 分类详情、真实 diff、状态、只读、历史和权限/执行一次性验证 |

通用交互/内容能力的扩展优先在已安装 registry source 内完成；工具语义与注册集中在用户已确认的 `assistant-ui/elements/tool-ui/` 子目录，官方基础内容组件保留在上级 elements，不把应用语义反向塞入官方通用文件。不得复制官方组件。实施前核对当时安装版本的公开接口；如果需要新通用组件，先检查官方 registry 和现有同职责 owner，再决定是否安装。更新 registry 时保留已接受的最少局部定制，核对路径/import，并区分 CLI source 与项目 renderer，避免覆盖或创建副本。

## 13. 验收要求

以下是未来实施需要通过的验收，不是本轮已执行的测试。

| 场景 | 必须观察到的结果 |
| --- | --- |
| 内置文件、命令、网页、知识检索调用 | 对应图标和动作摘要；详情确实按类型不同，不全部回到两个原始 JSON 块；没有伪造的创建或执行事实 |
| 已确认的 15 类展开视觉 | 第 10.2、10.5 节的信息顺序与面板密度一致；文件/技能/记忆共用内容视图，三种查询共用 renderer，MCP 统一；计划/委派沿用原 owner，不额外复制一套 |
| 预览控件与真实内容 | 类别选择、模拟状态和评审控件不进入产品；MCP 按实际返回呈现，不生成样例媒体/JSON；无耗时/行号/计数/定位时不照抄示例值 |
| toolkit 注册与共享组件 | 已知内置调用命中官方 toolkit renderer，同类复用；不会再次进入 Fallback 的静态工具名 switch；不为显示而复制 schema 或启用前端执行 |
| Fallback 分流 | 新增 MCP 工具无需逐条注册即进入统一 MCP Fallback；未知调用保持官方通用回退；已注册工具 UI 不被 router 覆盖 |
| 主/子会话与原审批 owner | 相同展示资源在正确 runtime/client scope 可用；只读子会话无动作能力；注册 renderer 后不重复显示审批，也不遗失原有审批焦点恢复 |
| RFEM、Rhino 及未知新 MCP 工具 | 相同 MCP 图标；按官方标题顺序回退；无逐插件工具硬编码 |
| 同名 MCP 工具来自不同插件 | 可区分来源，原始身份在详情可查 |
| 多种类型、重复调用与中间 commentary | 摘要有序去重；全部实际调用保留；不跨说明或 source 合组 |
| 并行完成顺序不同 | 类型图标稳定；组状态覆盖全部调用；非最后一条的失败不会消失 |
| 运行、完成、失败、取消、待审批 | 类型图标不切成状态图标；状态语义真实且可访问 |
| 详情状态切换 | 同一展开位置保留核心输入；真实增量输出不被等待占位覆盖；失败/取消/审批不残留成功标题或增删统计；空集与无返回内容准确区分 |
| 工具与组运行闪光 | 运行中的单次标题和组摘要均有官方 shimmer；组收起后运行摘要仍闪光；部分完成只停止对应行；终态/审批/未确认历史停止闪光；减少运动时保留状态文字 |
| 自动及手动展开 | 未手动时运行展开/完成收起；手动展开和手动收起都能抵抗后续流式更新 |
| 流式追加调用、审批恢复、同一历史重读 | ID 稳定，无折叠闪动、重复调用或选择串组 |
| Shell 详情 | 安全命令和真实合并输出同面板；有真实退出码才呈现对应状态；未知退出码/断流/取消不因组件默认值成功 |
| 文件/查询/搜索详情 | 路径/范围/查询与内容同次展开可见；结构化数据按权威 schema 验证；格式化文字不被误解析成虚构目录或搜索结果 |
| 编辑成功 | 真实前后文件的 unified diff 与本次参数、结果可见；增删统计对应快照，不是 old/new 参数的估算 |
| 多次替换、连续编辑 | `replace_all` 显示全部实际变更；同文件第二次编辑不改变第一次历史 diff |
| 同文件并发、shell 外部写入 | 捕获串行且身份正确；无法排除混入其他操作时标明证据冲突，不给出错误归因的 diff |
| 文件变更与本机写回 | diff 只说明本次执行环境内的变化；后续提交冲突或未同步不能被显示成已修改本机项目 |
| diff 的异常/边界 | LF/CRLF、末尾换行、空文件、零变化、创建/覆盖、超限、非 UTF-8/二进制和捕获失败准确处理；不伪造总增删数 |
| 审批/拒绝/失败/重试 | 允许之前没有为 diff 提前访问 Workspace；失败不画成功 diff；捕获错误不重放已执行修改；每次实际操作有独立记录 |
| 详情展开与历史 | 参数和结果语义同时存在；部分 JSON、空结果、错误、媒体、超长输出可读；刷新不重新执行/读取当前文件补旧 diff |
| artifact 组合 | 原 `exit_code`、其他 tool artifact、媒体 envelope 和 file-change 展示事实均保留；模型输入不包含额外文件快照 |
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

新增 toolkit 注册、Fallback 分流、ToolGroup/共享展示/分类详情 renderer 与官方组件组合测试，与 owner 就近放置并加入 focused 集合。`assistant-ui/elements/tool-ui/` 的测试放在其自身 `__tests__/`，现有官方组件/运行区/子会话测试仍就近保留，不集中搬家。Code Diff 验证正确变更事实和正常/异常交互，不重复测试官方内部差分着色细节。若实现涉及插件 public contract，另跑 `pnpm run check:plugin-contracts`；没有此变化不扩大契约修改范围。

Agent 展示注释和真实文件变更捕获按本设计补齐时，从 `apps/backend/agent-server` 运行 backend、approval/execution gate、run activity、artifact/media 及 checkpoint 历史的 focused tests、contract 生成检查，以及作用域要求的完整 `uv run python -m pytest -q`；具体 focused 文件由实施计划确定。真实 E2B 文件前后像、同路径并发和历史回放另作为受控集成/live gate，不能用纯函数 diff 单测代替整个工具链路。只读检查、fixture、真实 Provider、MCP/RFEM/Rhino 和原生 Tauri 验收分别报告，不互相替代。

代码变更后按仓库规则运行 `graphify update .`；文档变更从根目录执行 `pwsh -NoProfile -File scripts/check-docs.ps1` 并检查受影响 path 的 `git diff --check`。只修改本任务文件，不修复或提交其他并行工作的失败。

## 14. 文档影响、实施前提及留给实施者的选择

用户已授权按确认的分类详情、图片样式、真实 diff 和新增运行闪光要求编写实施计划；并未授权实施。本轮交付本文修订与 [配套 plan](../plans/2026-10-30-tool-activity-ui.md)，不安装官方组件、不修改产品/测试/依赖/生成文件、不运行付费或真实工程软件调用；后续代码执行仍须有明确授权。

以下是实施阶段需要评估和更新的完整文档范围，不是本轮已修改清单：

| 项目文档位置 | 预期更新 |
| --- | --- |
| [本 spec](2026-10-30-tool-activity-ui-design.md) 与 [配套 plan](../plans/2026-10-30-tool-activity-ui.md) | 本轮仅这两份规划文档：分类、已选图标、组摘要、已确认的展开视觉、运行闪光、真实 diff、边界、实施任务和验收 |
| [Desktop Design System](../../../apps/desktop/docs/design-system.md) | 稳定的行头、图标、Shell/文件/diff/JSON 内容规则和主题/可访问性 |
| [Frontend Engineering](../../../apps/desktop/docs/frontend-engineering.md) | 官方 toolkit/renderer/registry seam、elements 根层官方内容 source 与 `tool-ui/` 应用 renderer 的来源划分、`类别-tool-ui` 命名、registry 更新方式和单向依赖、单一 runtime、根/子会话共享及测试 owner |
| [Desktop 架构](../../../apps/desktop/docs/architecture.md) | 当前真实接通后的 toolkit 注册、MCP/未知 fallback 组合、source 和 tool artifact 消费边界 |
| [Agent Server 架构](../../../apps/backend/agent-server/docs/architecture.md) | MCP 展示注释、受授权文件捕获、工具 artifact 与执行环境/本机写回的区别 |
| [Changelog](../../CHANGELOG.md) | 实施后实际用户可见变化 |
| [当前状态](../../status.md) | 按实际代码和本轮测试证据记录成熟度，未验收的真实 diff/原生/E2B 检查明确保留限制 |
| [测试](../../development/testing.md) | 测试入口、生成契约检查或人工验收变化时更新；不为本任务复制一套相同命令手册 |

不因本设计改动 AGENTS、target 架构或目标 API Server，不新增永久 feature 文档，也不修改独立 RFEM/Rhino 插件仓库；若实施证据表明确实需要超出这些范围，先说明新增边界与原因。

实施者可以决定：现有 owner 内纯函数/捕获模块的命名、schema 字段名、合适的成熟差分库、官方内容组件的具体安装组合、符合真实布局的最终滚动高度及 focused tests 新增文件。项目 renderer、toolkit 与 MCP fallback 统一落在第 12 节确定的 `assistant-ui/elements/tool-ui/`，不另选集中目录；内部文件可按实际复用合并，不能为每个工具复制同一组件。图标名称、16px 尺寸和 1.75 描边、分类展开的信息顺序与视觉层次按已确认基准实施；真实 diff 的每次操作归因、授权顺序、证据持久化与异常可见性不能省略。其余选择不得引入新 runtime、复制 schema 或扩大权限。

本设计仍需整体审阅的默认值是：未在预览展示的取消/审批等状态细节、组内失败在无人手动操作时自动收起但摘要显示异常、手动开闭不跨真正卸载/刷新保存、MCP 同名时补插件名、为可靠历史展示补充最少安全注释，以及真实 diff 的 256 KiB 前/后像和 1 MiB 展示 artifact 界限。分类展开样式、只读 unified diff 的视觉、第一版真实编辑 diff、修改范围及已选图标已经确认，不再当作未决定的功能范围；该确认不代表批准安装、实施或真实模型/工程软件调用。
