# 插件与技能目录及详情视图设计

状态：讨论初稿；页面与所有权基线已确认，本文尚待用户逐项审阅。本文描述目标行为，不证明当前已经实现。

日期：2026-09-26。范围：Desktop Frontend、Tauri Core、Agent Server、documentation/testing。现有 RFEM 与 Rhino Provider 的工具执行协议不在本次变更范围。

## 1. 目标与术语

用户点击主侧边栏“插件”进入能力目录。页面顶部有“插件”“技能”两个二级导航入口。两个目录均默认一行两项；插件目录项与技能卡片各按自己的参考图呈现，点击后打开各自的详情对话框。插件详情沿用“标题及操作／左侧概览／右侧工具”，技能详情沿用“标题及操作／左侧可折叠概览和文件树／右侧文件预览”。两列是共同的网格规则，不要求插件和技能共用卡片外观或产品级对话框组件。应用现有浅色、深色主题和窄窗口均须可用。

组件与无障碍术语采用 shadcn/ui 的 **Item**（插件目录项）、**Card**（技能卡片）、**Dialog**（模态详情对话框）、**Dialog Trigger**（打开详情的控件）、**Collapsible**（可折叠区域）与 **Alert Dialog**（不可逆操作确认）。上层“插件／技能”是可直达的**二级导航**，使用 Next.js `Link` 和 `<nav>`；它不是同一页面内的 `Tabs` 面板。视觉上保留参考图的横向下划线样式。

四张图片仅作为结构、密度和交互的视觉参考。用户指定的每行两张卡片优先于连接器截图中的多列网格；参考产品中的第三方连接器、营销文案、安装数量和权限状态不得当作 OpenDesign 的真实数据。

## 2. 当前事实与差距

- 当前 `/plugins` 由 `src/app/(plugin)/plugins/page.tsx` 组合 `PluginsPage`，以左侧插件列表和右侧常驻详情展示 Dlubal RFEM 与 Rhino。`?package=<id>` 可恢复选择；未选时自动展示首项。`PluginRuntimeProvider` 在 Root Layout 中维持 Tauri Host 快照和长任务投影。安装、凭据与进程状态来自 Tauri；实际工具和偏好来自 Agent Server。
- 当前插件详情有 RFEM 与 Rhino 专属操作，工具区是折叠列表。工具公开数据包含名称、标题、说明、`enabled` 和 `approval`；Agent 内部已有工具风险分类，前端尚未取得可直接用于参考图分组的权威分类。Host `PluginViewV1` 没有目录简述、能力清单、开发者、资料链接或品牌图标字段，签名发布目录也不提供这些展示资料。当前公开工具契约没有“新增”标记或发现版本差异字段。
- 当前唯一的真实技能包位于 `apps/backend/agent-server/skills/rfem-timber-engineering/`：根部 `SKILL.md`，以及 `references/` 下的 `task-routing.md`、`standards-evidence.md`、`rfem-execution.md`、`validation-and-reporting.md`。Agent Server 当前把仓库内整个 `skills/` 目录直接只读挂载到 `/skills/`，通过 `create_deep_agent(skills=["/skills/"])` 使用。当前没有技能目录、安装、启停、卸载、文件预览的 UI 与公开控制接口；Tauri `bundle.resources` 目前也只有插件目录文件，没有技能包。`deepagents` 当前锁定 `0.6.12`。
- 目标架构和 ADR 0013 已接受“Host 校验签名静态技能，用户预览与启用，Agent 只读挂载，仅影响新 run，技能不授予权限”的方向。这仍是目标，不能因为本 spec 而声称已落地。

## 3. 已确认的产品范围

1. 技能页展示 **OpenDesign Agent Server 可安装或已安装的技能**，不扫描 Codex、用户全局 `.agents` 或其他产品的技能目录。首个真实技能为 `rfem-timber-engineering`。
2. 本期包含技能的**安装、启用／停用、卸载、目录浏览和文件预览**。来源是随应用交付、可离线安装的受信任目录，以及用户通过原生文件夹选择器导入的本机技能目录。此期不增加在线技能市场、远程 URL 安装、技能编辑器、自动更新或用户编写技能的向导。
3. 插件目录本期只展示 Dlubal RFEM 与 Rhino 两张真实卡片；保留各自已有安装、配置、连接、进程与工具偏好语义。新插件日后仍需自己的 Provider、Host package、Agent attachment 和真实软件验证，卡片扩展能力本身不等于任意 Provider 已可运行。
4. 本期页面与技能管理是同一交付目标的两个 owner slice。不能以静态假数据展示“已安装”“已启用”，也不能用只读技能展示页代替已确认的安装／启停／卸载范围。

## 4. 页面与交互

### 4.1 路由和目录

| 地址 | 内容 | 可恢复选择 |
| --- | --- | --- |
| `/plugins` | 插件目录，进入主侧边栏“插件”的默认地址 | `?package=dlubal-rfem` 或 `?package=rhino` 打开对应详情 |
| `/plugins/skills` | 技能目录 | `?skill=<skill-id>` 打开对应详情 |

目录页默认不打开对话框；无效、不存在或已卸载的 query ID 只显示目录和安全提示。打开详情更新 URL，浏览器后退关闭对话框，显式关闭回到对应目录 URL。侧边栏在两个地址均保持“插件”选中。两条静态路径均须由 Next.js `output: "export"` 产生，不使用动态 route segment、Route Handler 或 Server Action。

目录页顶部的二级导航在内容滚动时保持可见。插件页按连接器参考图采用图标、名称、简述组成的轻量 `Item` 列表，可按真实分类分组；技能页按技能参考图采用有描边的紧凑 `Card`，并有自己的标题、说明、搜索和筛选层级。两个目录各自排两列，窄窗口各自转一列，卡片高度、描边和内边距不强行相同。插件目录的主操作为“刷新”，技能目录的主操作为“导入本机技能”。**两种目录都遵守同一个安装标记语义：未安装显示「＋」，已安装显示「✔」。点击标记或条目其他位置均打开本类详情，不直接安装。** 整个条目作为一个可聚焦的详情触发控件，标记是触发区域内的视觉状态，不生成嵌套按钮；键盘与屏幕阅读器可获得“名称、已安装／未安装、查看详情”。安装中、需修复时在「＋／✔」旁显示真实进度或异常说明；状态未知时不猜测安装结果。技能启用状态另由详情开关表示，「✔」不等于已启用。搜索与筛选只针对当前 owner 返回的真实目录；无结果用明确的空状态，不保留无作用的分类控件。

首个具体技能条目是 `rfem-timber-engineering`：目标目录 `/plugins/skills` 从 Host 内置目录得到其 ID 和 `SKILL.md` 的真实描述，未安装时显示「＋」，点击后在技能详情左侧列出 `SKILL.md` 与四份 `references/*.md`，右侧默认预览 `SKILL.md`；安装成功显示「✔」，Agent 确认启用后详情开关才显示“已启用”。未来的内置技能包和经用户导入的本机技能由同一目录契约增列，不逐个新增前端卡片组件。当前页面尚无该技能目录条目。

### 4.2 两类独立的详情对话框

插件和技能详情分别组合现有 shadcn/Base UI `Dialog` 基础组件，不建立共用的产品级详情外壳。两者都遵循模态焦点、遮罩和键盘关闭规则，都有左侧名称、右侧操作与唯一关闭按钮；各自决定标题内容、宽高、侧栏比例、分隔线和滚动方式。现有 `DialogContent` 的默认关闭按钮应关闭，各自标题栏使用官方 `DialogClose`。打开时焦点进入详情，Esc／关闭后返回原目录项或卡片；带未提交输入的表单关闭时先确认丢弃。卸载用现有 `AlertDialog` 二次确认。

插件详情左侧按参考图先展示简短的能力概览，再展示安装／进程／Agent／工程软件各自状态、版本与适用条件、RFEM 密钥或 Rhino 连接信息、安装进度和安全错误；底部留“链接／开发者”信息区，仅为有真实来源且能打开的官网、文档、支持链接及真实发布者显示项目。标题栏含图标、名称、简述与右侧操作：根据包和状态呈现安装、更新、启动／停止、重试、端口重分配或卸载；链接按钮仅在有可用目标时显示，不把两种软件的动作伪装成相同能力。概览文案和链接由 Host 管理的受信任插件展示元数据提供；目录项复用同一份简述，不从工具名推断、不在前端另建静态映射。缺失字段隐藏对应项目并保留状态区，不使用样例连接器的文案。

右侧工具区按照参考图包含“工具”标题、搜索、可折叠的风险分组、分组内逐行的工具名称、说明和偏好控制；长说明完整换行，工具信息提示解释来源与风险。“新增”标记只在 Agent 有可验证的新旧目录版本差异时显示。只由 Agent 的权威风险分类显示“只读／写入／未知”等分组，未取得分类时统一列为“未分类”，不能由前端工具名猜测。每项工具继续保持 `enabled` 与 `approval` 两个独立状态，界面分别呈现启用开关与“阻止／始终询问／允许”的审批偏好；参考图的三项排布用作视觉依据，不能合并、丢弃或误写现有两个字段，并说明“允许”不绕过执行期权限及审批。分组级偏好操作采用同一批工具的单次 revision 校验更新；现有 Agent `update_preferences` 已接受工具列表并一次持久化，实施时需验证冲突、部分失败和跨组语义后再开放分组操作。不可用时说明是未安装、未连接、发现中还是 Agent 不可用。

技能详情左侧分别用 `Collapsible` 展示“关于”和“文件”，以分隔线区分；默认展开两者和文件根目录，文件树可逐层折叠。右侧默认打开 `SKILL.md`，所选文件在左侧有明确的高亮、`aria-current` 状态；点击其他文件后显示其内容、名称与类型。`SKILL.md` 的正文默认排版预览，frontmatter 在预览顶部以“查看前言区”单独折叠，正文可长距离独立滚动。Markdown 作为不执行的预览渲染，不解释原始 HTML、脚本或嵌入内容，也不自动加载外部图片；外链只经受限 opener 打开。JSON 和其他受支持文本以等宽、转义后的文本显示；二进制文件只显示名称、类型和大小，不在 WebView 中执行或内联打开。文件树只使用后端给出的不透明 ID 和相对显示名，不接收或拼接本机绝对路径。

技能标题栏包含图标、名称和按状态显示的操作。未安装时显示“安装”，点击后仍需在详情中确认；已安装并与 Agent 同步后，以带有“已启用／已停用”文字的 `Switch` 控制启停。同步中或失败时禁用开关并显示原因，不能提前显示“已启用”。卸载等较少使用的操作放在右侧 `DropdownMenu`，卸载再经 `AlertDialog` 确认；有真实目标时可显示链接按钮。来源徽标明确区分“应用内置”与“本机导入”。可信目录的安装与启用是两个步骤。本机导入先显示来源、文件清单、内容摘要与提示，明确确认后由 Host 复制为受管理快照；初始保持停用，用户预览并对当前内容 digest 显式信任后才能启用。卸载只移除应用管理的安装副本，不删除用户选取的原目录或应用内置资源。正在进行的 run 保留其开始时的技能快照；变更只对后续 run 生效，页面清楚说明此时序。参考图的“在聊天中试用”本期不显示，后续有真实对话预选技能能力再设计。

### 4.3 参考图到 OpenDesign 的视觉映射

| 参考图 | 逐图核对的可见元素 | 本产品的实际呈现 |
| --- | --- | --- |
| 1：连接器目录 | 顶部横向导航、居中内容、搜索与筛选、分类标题及展开箭头、右侧“查看全部”、轻量图标／名称／简述条目、纵向滚动 | 标题为“插件”，只显示 Dlubal RFEM 与 Rhino；`Item` 按已确认的两列排列，尾部按安装状态显示「＋／✔」。真实分类可折叠；仅在分类下有更多内容和真实目标时显示“查看全部”，两项都已在当前组时不造一个空链接 |
| 2：技能目录 | 标题和说明在上、搜索靠右、筛选条与创建入口、有描边的紧凑卡片、两行摘要、右侧「＋／✔」、纵向滚动 | 标题为“技能”，使用独立的双列 `Card` 样式。插件和技能两处的「＋／✔」只表示未安装／已安装，点击均打开各自详情。本机导入入口代替“创建技能”；筛选用真实安装和启用状态，不照搬“示例技能” |
| 3：插件详情 | 背景遮罩、大尺寸模态；标题行有图标／名称／简述、右侧主操作／链接／关闭；左侧能力概览和底部链接／开发者；右侧工具标题／搜索、可折叠只读与写入分组、分组级操作、工具名称／信息／说明／逐项偏好、“新增”标记 | 插件专属 Dialog 左栏保留这些信息区并补入真实安装、连接与包专属设置；缺失的资料项不伪造。右栏用 Agent 发现的工具及权威风险分组；工具偏好仍按真实 `enabled` 和 `approval` 契约执行，分组操作经原子更新验收后展示 |
| 4：技能详情 | 背景遮罩、大尺寸模态；标题行有图标／名称、已启用开关、链接／更多／关闭；左侧“关于”和“文件”各自可折叠并以分隔线区分、所选文件高亮；右侧前言区折叠控件、文件标题与长文滚动 | 技能专属 Dialog 的文件树来自受管理快照，默认选中并预览 `SKILL.md`；已安装时开关反映 Agent 确认的真实启用状态。截图中的“在聊天中试用”按本期决定省略；链接及更多操作只显示有实际功能的项 |

四张参考图的示例品牌、目录类别、开发者名称、链接目标、工具数量及“新增”徽标都不是本仓库的数据源。图 1 和图 3 的截图偏白导致部分文字不可辨，验收以可见结构和本产品真实文案为准，不承诺逐字或逐像素复制不可读内容。

为复刻这些区域，本期数据契约需补齐以下来源，而不是在 React 中另存一份事实：

| 展示内容 | 当前可用数据 | 实施前提 |
| --- | --- | --- |
| 插件图标、简述、能力概览、真实开发者与资料链接 | `PluginViewV1` 只有 `displayName`、版本和状态，发布目录没有展示元数据 | Tauri Host 以受信任的插件展示描述提供；两款插件各有经过核对的内容与本地资源图标。没有真实目标的可选链接不显示 |
| 插件尾部「＋／✔」 | Host `installationState` 已提供 | `notInstalled` 显示「＋」；`installed` 和已完成安装但等待 Rhino 激活的 `activationPending` 显示「✔」，后者另附“等待激活”；`repairRequired` 在当前 Host 判定安装文件缺失，显示「＋」并另附“需修复”。所有状态点击仍只打开详情 |
| 工具分组与分组级操作 | Agent 内部可分类风险，公开工具响应有名称、说明、启用及审批偏好；更新路由可提交工具列表 | 从 Agent 权威风险结果生成 typed 公开分类；分组批量更新需验证单次 revision 写入、冲突与失败时的界面回滚 |
| “新增”工具徽标 | 公开契约没有稳定的前一版本对比 | 只在 Agent 给出可验证的新旧目录差异时显示；本期没有来源时不显示伪造的“新增” |
| 技能卡安装标记、标题栏开关、文件列表和预览 | 当前 Agent 只读挂载单个技能，没有公开目录、安装状态或文件预览接口 | 由本 spec 的 Host 安装目录、Agent 激活 revision 和只读文件快照契约提供；「✔」只看安装，开关只看 Agent 已确认的启用 |

目录只复刻参考图的内容区，不另造一套侧边栏或窗口控制。两个目录各自以约 1120–1200px 的内容最大宽度为初稿目标，均为两列，列间距可从约 16px 起调；插件 `Item` 保留近乎无边框的图标列表密度，技能 `Card` 保留圆角描边和紧凑正文。两种条目各自决定高度和状态位置，长名称与说明在详情可完整阅读。标题使用现有 `text-xl` 层级，正文和控制使用 `text-sm`，辅助信息使用 `text-xs` 与 semantic tokens；不照搬图 1、3 中因截图呈现而偏浅的低对比文字。

两个详情都应是参考图那种占据大部分工作区的模态，但分别设定尺寸，上限可从约 1600×980px 起调并保留窗口边距。插件对话框左侧概览初稿约 330–380px，右侧按“工具名称／说明／控制”对齐，较长说明换行，分组标题与搜索保持清晰；技能对话框左侧简介／文件栏初稿约 260–300px，右侧 Markdown 正文保持约 80ch 的舒适行宽。两个对话框的标题栏各自固定；工具行或文件正文滚动时不带走标题，左栏过长时可独立滚动。内容区不足约 800px 时，各自将双栏转为适合其内容的单列；页内条目也改为单列。最终间距、比例与折行分别以真实 Tauri WebView 对照图 3、4 验收，不把初稿数值当作已经量测的产品尺寸。

插件可先提供由真实 Host 状态计算的“全部／已安装／运行中”筛选；技能可提供“全部／已启用／可安装”。没有匹配项时用 `Empty` 告知当前筛选和清除方法。来源分类仅在 Agent／Host 契约和实际条目足以支持时显示；不出现样例产品的“我的技能”“示例技能”或虚假的连接器分类。

### 4.4 官方组件与视觉验收

现有 `Button`、`Dialog`、`AlertDialog`、`Collapsible`、`Input`、`Badge`、`Progress`、`DropdownMenu`、`Skeleton`、`Separator` 和主题 tokens 直接复用。仓库尚无插件轻量条目所需的 `Item`、技能卡所需的 `Card`、技能启用所需的 `Switch`、`Scroll Area` 和用于筛选的 `Toggle Group`；实施时先通过官方 shadcn CLI 的 `info`／`view`／`--dry-run` 核对 Base UI registry，再安装并检查 Windows 目标路径。无结果状态优先使用官方 `Empty`。插件与技能在各自 owner 组件内独立组合这些官方基础组件，不复制一套基础组件，也不抽象出共用的产品卡片或详情框架。文件正文单独使用安全配置的 Markdown 渲染器，不依赖对话消息的 assistant-ui runtime。

视觉验收以四张参考截图的结构为基准，在浅色／深色、约 1280×900 与 1896×1142 的桌面窗口和窄窗口分别比对插件目录／详情与技能目录／详情：两列规则相同，但各自的条目样式、对话框宽高、侧栏比例、滚动、字体与状态层级以对应参考图为准。视觉相似性以真实 Tauri WebView 截图确认，浏览器 fixture 截图只证明浏览器渲染。

## 5. 技能的权威边界与数据流

| Owner | 本期职责 | 不拥有 |
| --- | --- | --- |
| Desktop Frontend | 目录、详情、文件预览、用户安装／启停／卸载意图、状态与错误呈现 | 原始路径、技能文件写入、Agent 技能状态、工具执行 |
| Tauri Core | 内置可信目录、签名／digest 校验、本机原生目录选择、安全导入、私有安装记录、原子安装／卸载、向 Agent 发布已验证内容 | 模型选择、技能是否参与 run、Agent checkpoint、技能赋权 |
| Agent Server | 技能激活 revision、实际可见目录与只读内容、run 开始时的技能快照、同 Thread 后续 run 的刷新、用户可见的 Agent 同步状态 | 本机目录选择、未经 Host 验证的安装、Provider 进程 |

Frontend 通过窄、生成类型且运行时校验的 Tauri IPC 读取目录／文件预览并提交安装、导入、卸载；通过现有校验后的 Agent loopback connection 与带 UI bearer 的固定 HTTP route 读取启用状态并提交启停。Tauri 使用内部 runtime principal 向 Agent 的固定 skill snapshot route 发送已验证的技能文件、相对文件 ID、digest、来源和单调 revision；WebView 与 Agent 均不接收用户原始导入路径。Agent 只接纳匹配当前 Host generation／revision 的快照，把内容写入自己拥有的内容寻址只读投影，通过 Deep Agents 官方 `CompositeBackend`／`StoreBackend` 和 `skills=["/skills/"]` 挂载。Agent 不 import 技能里的 Python 代码，也不把技能当 MCP 工具。

安装成功先成为 Host 的“已安装”；Agent 确认同一 digest 后才可启用。Agent 连接失败时页面分别显示 Host 安装状态与“Agent 同步待完成”，不显示“已启用”。停用／卸载先由 Agent 停止**新 run**的技能接纳并确认 revision，再由 Host 释放安装副本；若 Agent 不可用，Host 记录待协调状态并在启动 reconciliation 前阻止将旧快照作为可用技能。正在运行的轮次保留 immutable 内容直到完成。Agent Server 启动恢复时，Tauri 在发布 ready 前重新协调已安装快照与 activation state；本地文件损坏、digest 不符、来源撤销或名称冲突时 fail closed，并保留可解释错误类别。

Deep Agents 官方文档说明技能元数据在有 checkpointer 的同一 Thread 会保持，重新加载需要 `deepagents>=0.7.16` 的受支持方式；当前锁定 `0.6.12`。实施前必须先通过官方文档与真实当前版本验证升级兼容，再在 run 边界使用官方 reload 机制。验收必须证明：在同一 Thread 的下一次 run，启用、停用和卸载均反映新状态；当前 run 不被中途改写。若该 gate 失败，本期不能声称启停完成，也不以私有 state patch 规避。

技能不改变现有 permission profile、工具 enabled／approval、MCP 能力、E2B 网络姿态或 action-bound permit。技能内容始终视为可影响模型行为的高信任指令资源：应用内置项须有单独的技能发布身份和签名／digest，不复用 RFEM 或 Rhino Provider publisher key；本机导入项明确标为用户自选、校验文件树与大小并要求预览后启用。任何来源的技能都只能使用 Agent 原本可用且经过现有审批的工具。

## 6. 安装来源、身份与迁移

**真实技能包与页面组件是两层不同的文件。**应用内置技能的唯一可编辑源码放在 `apps/backend/agent-server/skills/<skill-id>/`，每个技能是一个独立目录，根部必须有符合 Agent Skills 规范的 `SKILL.md`，可有同目录下的 `references/`、`assets/`、`scripts/` 等支持文件。首包就是现有 `rfem-timber-engineering/`；以后新增内置技能，在它旁边添加另一个 `<skill-id>/`，不在 `apps/desktop/src/components/plugins/skills/` 里新建卡片 TSX，也不把技能指令写进前端。

构建流程从上述源码目录制作版本化、签名并带逐文件 digest 的只读目录资源，输出到拟定的 `apps/desktop/src-tauri/resources/skills/`，并通过 Tauri `bundle.resources` 纳入应用；该目录是生成的交付副本，不是第二份手工编辑的技能源码。签名私钥不入仓库。Host 从受信任资源目录产生“可安装”目录记录，因而 `rfem-timber-engineering` 在目标 UI 的 `/plugins/skills` 中即使未安装也有一张「＋」卡；点击进入详情，可预览资源中的文件并明确安装。安装时 Tauri 验证后复制到 `app.path().app_data_dir()/skills/installed/<skill-id>/<digest>/` 这一拟定的应用私有逻辑路径，卡片变为「✔」，目录仍从 Host 安装记录读取；Agent 确认且用户启用后，才把同一快照只读投影为 `/skills/<skill-id>/`。这些都是目标流程，当前代码尚未实现。

本机导入的技能不写进仓库源码或内置资源目录。用户选取一个技能根目录后，Host 校验、预览、确认并复制到同一私有安装区；它随后作为“本机导入”出现在 `/plugins/skills`，不要求手工创建 `skill-card.tsx`。未来增加内置技能时，发布构建必须检查源码包、签名目录和打包资源的一致性；只加源码目录而不交付资源，不算已进入可安装目录。离线目录不发起远程下载；在线市场与自动更新需要后续单独设计。

本机导入只接受用户经 Tauri 原生文件夹选择器明确选择的单个技能根目录，根部必须有符合 Agent Skills 规范的 `SKILL.md` 与 `name`／`description` frontmatter。Host 拒绝符号链接／重解析点、目录穿越、绝对或设备路径、同名技能、重复文件名、无效编码和超限内容；第一版上限为 256 个文件、8 MiB 总量、8 层目录、512 KiB 的 `SKILL.md`。导入只复制一个内容寻址快照，源目录之后的变化不会静默更新已安装版本。脚本文件可以作为受管理的只读资源存在，但导入／预览／启用不会在本机执行脚本；后续运行仍受 Agent 当前的执行环境和审批策略限制。

技能 ID 使用经过校验的 frontmatter `name`，目录记录另保留来源、发布身份（本机导入则为 `local`）、内容 digest 与安装 revision。同名不同来源不能由 Deep Agents 的“后者覆盖前者”规则静默覆盖；用户必须先卸载冲突的受管理安装副本，再导入另一份。内容 digest 变化后暂停启用并要求重新预览、确认。卸载保留最小历史身份与错误状态供重试，不删除原始文件或 Agent Thread／checkpoint。

现有 `rfem-timber-engineering` 作为首个应用内置技能进入受管理目录。升级已有安装与全新安装都先显示为可离线安装、未启用；用户须在详情中手动安装，再手动启用。迁移时必须移除 Agent 对仓库 `skills/` 的默认直接挂载，且不能把旧版默认可用状态推断为用户已同意安装或启用。升级后首次进入技能页明确说明这一变化。迁移只处理应用自己的技能状态，不改动用户原目录、Project、RFEM 模型或 Provider 安装。开发态和自动化使用同一 Host snapshot 契约及隔离 fixture，不把仓库文件直读作为发布运行时的隐式回退。

## 7. 拟定代码结构

下面前半是**真实技能内容和交付资源**，后半才是**页面与运行时实现**。现有文件与拟新增的构建产物分开标注，避免把 `components/plugins/skills/` 误认为技能包所在目录。

```text
apps/backend/agent-server/skills/                  # 现有：内置技能的唯一可编辑源码
└── rfem-timber-engineering/                        # 现有：首个真实技能包
    ├── SKILL.md
    └── references/
        ├── task-routing.md
        ├── standards-evidence.md
        ├── rfem-execution.md
        └── validation-and-reporting.md
apps/desktop/src-tauri/resources/skills/            # 拟新增：构建生成的随应用资源
├── catalog.v1.json                                 # 签名目录、版本和逐文件 digest
└── rfem-timber-engineering/                        # 从上方源码包生成，保留文件相对结构
    ├── SKILL.md
    └── references/...
```

未来内置技能作为 `apps/backend/agent-server/skills/<new-skill-id>/SKILL.md` 的同级新目录加入，再由构建生成同名的资源目录。运行时安装副本位于拟定的 `app_data_dir()/skills/installed/<skill-id>/<digest>/`；启用后 Agent 看到的是虚拟路径 `/skills/<skill-id>/SKILL.md` 及其支持文件。源码目录、交付副本、安装副本和 Agent 虚拟路径各有单一用途。当前 Agent 仍直接挂载源码目录；实施时必须改成仅从已校验且已启用的受管理快照挂载，并在开发态和发布态验证相同的状态语义。

```text
apps/desktop/src/app/plugins/
├── layout.tsx                    # 二级导航和共享页面框架
├── page.tsx                      # 插件目录路由
└── skills/page.tsx               # 技能目录路由
apps/desktop/src/components/plugins/
├── catalog-nav.tsx               # 共用二级导航
├── plugins/                      # 插件目录、现有 runtime 与 RFEM/Rhino 专属详情
│   ├── plugins-page.tsx
│   ├── plugin-item.tsx             # 连接器式轻量目录项
│   ├── plugin-detail-dialog.tsx    # 左概览、右工具的插件对话框
│   ├── plugin-runtime-provider.tsx
│   ├── dlubal-rfem/
│   └── rhino/
└── skills/                       # 技能独立卡片、详情、文件树及只读预览
    ├── skills-page.tsx
    ├── skill-card.tsx
    ├── skill-detail-dialog.tsx
    ├── skill-file-tree.tsx
    └── skill-file-preview.tsx
apps/desktop/src/hooks/
└── use-skill-catalog.ts          # 合并 Host 安装与 Agent 激活的展示投影
apps/desktop/src/lib/skills/
├── host-client.ts                # 窄 Tauri IPC adapter
├── agent-client.ts               # Agent UI HTTP adapter
└── generated/                    # 从 Rust／Agent typed source 生成的 contract
apps/desktop/src-tauri/src/skills/
├── mod.rs                        # 组合入口
├── catalog.rs                    # 应用内置目录和可信发布身份
├── import.rs                     # 原生目录选择与有界校验
├── installer.rs                  # 原子安装／卸载与恢复
├── snapshot.rs                   # 向 Agent 发布已验证资源
└── commands.rs                   # 窄 typed IPC
apps/backend/agent-server/app/
├── control_api/skill_runtime.py  # 认证 UI／Host route
└── agent/params/skills/          # activation、受管理快照的只读 backend、run 装配
```

实施时将现有 `app/(plugin)/plugins/page.tsx` 移到 `app/plugins/page.tsx`，并在同一次改动中加入 `app/plugins/layout.tsx` 与 `app/plugins/skills/page.tsx`；不要让两份 `page.tsx` 同时解析为 `/plugins`。现有 `(plugin)` 是合法的 Next.js Route Group，不进入 URL；但它目前没有组级布局或其他同组路由，所以在本设计中多余。直接放在 `plugins/` 路由段下即可让 `layout.tsx` 共享二级导航，并保持 `/plugins` 与 `/plugins/skills` URL 不变。路由文件保持薄层。`components/plugins/` 根部只放二级导航；插件条目及对话框留在 `plugins/` 子目录，技能卡片及对话框留在 `skills/` 子目录。插件继续复用唯一 `PluginRuntimeProvider`，不增加第二套插件 store；技能数据只由 Tauri 与 Agent 权威返回组合。迁移现有插件组件时同步更新 Root Layout、页面和测试的 import，不留下旧路径的重复组件。新增 contract 从 Rust／Pydantic typed source 生成，避免再维护一份手写参考 schema。更细的函数名和迁移顺序在书面实施计划中确定。

## 8. 错误、验收与文档门禁

- 目录加载、Agent 不可用、Host 不可用、签名或 digest 不符、导入拒绝、名称冲突、activation revision 冲突、卸载待协调分别呈现，不压成单一“失败”。真实密钥、路径、控制 token、原始命令或脚本内容不出现在错误、日志及 URL 中。
- Desktop Jest 覆盖导航、查询参数、对话框焦点、两种目录中「＋／✔」及条目主体点击都只打开详情、安装需在详情明确触发、插件修复状态、技能启用与安装分离、文件选择与无效 ID；Playwright 覆盖两列／窄屏、滚动、浅深主题、浏览器历史与逐图列出的参考结构。fixture 只证明 UI 与契约，不证明本机导入或真实 Agent 激活。
- 构建与 Tauri Rust focused/full 验证真实 `rfem-timber-engineering/` 源码包生成并进入 Tauri resource、签名目录与逐文件 digest 一致、未安装时 Host 返回可安装条目和可预览文件、安装后保存受管理副本；同时验证原生选择取消、目录穿越／symlink／超限／重复名、原子安装和卸载、恢复与 Agent snapshot revision。Agent focused/full 验证只读挂载、同 Thread 新 run 的激活变化、重启 reconcile、工具与权限不扩大、冲突与损坏 fail closed。
- 真实 Tauri WebView 分别完成内置离线安装、本机目录导入、预览／启用／停用／卸载、重启恢复，以及 RFEM/Rhino 现有插件流程回归。真实 Agent run 检查技能元数据和资源可见性；真实工程软件行为另由对应 Provider checklist 验证。
- 实施时运行各 owner `AGENTS.md` 和 `docs/development/testing.md` 要求的 focused/full command，记录实际结果与未运行的 native/external gate。行为与边界落地后同步更新 `docs/status.md`、Desktop／Agent／Tauri 当前架构与用户可见变更说明；文档执行 `scripts/check-docs.ps1` 与 `git diff --check`。

## 9. 设计依据

- [shadcn/ui Base UI Item](https://ui.shadcn.com/docs/components/base/item)、[Card](https://ui.shadcn.com/docs/components/base/card)、[Dialog](https://ui.shadcn.com/docs/components/base/dialog)、[Collapsible](https://ui.shadcn.com/docs/components/base/collapsible)、[Scroll Area](https://ui.shadcn.com/docs/components/base/scroll-area)：插件目录采用轻量 Item，技能目录采用描边 Card，两类详情各自组合 Dialog 与其他官方组件。
- [shadcn/ui Base UI Switch](https://ui.shadcn.com/docs/components/base/switch)、[Dropdown Menu](https://ui.shadcn.com/docs/components/base/dropdown-menu)：已安装技能的启停使用有标签的开关，较少使用且确实可执行的详情操作使用菜单。
- [shadcn/ui Base UI Toggle Group](https://ui.shadcn.com/docs/components/base/toggle-group)、[Empty](https://ui.shadcn.com/docs/components/base/empty)：筛选与空状态使用官方组合，不建立第二套基础控件。
- [Next.js Route Groups](https://nextjs.org/docs/app/api-reference/file-conventions/route-groups)、[Layouts and Pages](https://nextjs.org/docs/app/getting-started/layouts-and-pages)、[Link](https://nextjs.org/docs/app/api-reference/components/link) 与仓库内 Next.js static export 文档：只在需要额外路由组织或布局边界时使用 Route Group；两个可直达静态路由共享 `plugins/layout.tsx`，使用链接导航，数据在客户端从真实 owner 读取。
- [Next.js Project Structure](https://nextjs.org/docs/app/getting-started/project-structure)：框架不规定普通组件的目录层级；本仓库采用路由文件与组件分离的既有组织方式，将插件模块的共用组件与两个子页面组件归于同一个 `components/plugins/` 目录。
- [Deep Agents Skills](https://docs.langchain.com/oss/python/deepagents/skills)：技能目录、渐进加载、按上下文选择、只读 backend 和持久 Thread 的 reload 语义。
- [Tauri v2 Embedding Additional Files](https://v2.tauri.app/develop/resources/)：应用内置技能的构建副本通过 `bundle.resources` 交付，并由 Rust 在受信任边界定位和验证；不让 WebView 直接读取本机资源路径。
- [ADR 0013](../../architecture/adr/0013-use-tauri-hosted-plugin-runtime.md)、[目标架构](../../architecture/target-architecture.md)：签名静态技能由 Host 校验，Agent 负责激活与只读挂载；目标文档不构成现状证明。

## 10. 已确认的设计决策

已确认的组件目录：`components/plugins/` 根部只承担二级导航；其 `plugins/` 子目录持有连接器式目录项、插件详情和现有 Provider 状态组合，`skills/` 子目录持有描边技能卡片、技能详情和文件预览。两者仅统一为双列目录，分别组合官方基础组件，不共用产品级卡片或对话框。插件和技能目录的「＋／✔」都只反映安装状态，点击标记或条目均打开对应详情；安装在详情中由用户确认。技能详情本期不显示“在聊天中试用”。Tauri `skills/` 与 Agent `skills/` 各持有本层状态和契约，不建立跨运行单元的共享技能包。

1. **既有 RFEM 技能迁移**：升级已有安装后也须由用户手动安装、手动启用；全新安装同样从未安装、未启用开始。页面须清楚说明旧版默认挂载已停止，不能静默迁移为启用。
2. **本机导入信任边界**：用户明确选取的本机技能可以没有发行签名，但必须经过有界校验、内容预览和显式信任确认才能启用；界面持续标注来源，不把它冒充应用内置目录。
