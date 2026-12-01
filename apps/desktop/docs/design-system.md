# 设计系统项目采用（Adoption）

OpenDesign Desktop 使用 ADS 的设计基础和组件指导，以现有 Next.js、Tailwind、shadcn/ui Base UI 和 assistant-ui 实现。本文只拥有项目如何组合、采用及维护这些基础；不再维护独立色板、字号表或另一份基础组件目录。

规范顺序：[Foundations](design-system-foundations.md) → [Components](design-system-components.md) → 本文。前两层同时包含文档和实际代码；新增功能先采用现有基础，缺少能力时先完善所属层，再接入业务。项目现状的事实源仍是代码、配置和实际验证；设计目标和目录收录不能代替运行证据。

## 产品界面与信息层级

保留当前布局 A：一个左侧主导航及项目／会话树，右侧主内容，聊天按需打开右侧栏。保留现有知识库卡片／文档表／双栏阅读器、插件目录／详情／技能及聊天的组成形式。不会因为 ADS 示例采用另一种布局就改变这些形式，不新增设置页面或顶部产品导航。

| 入口              | 当前组合和内容                                                 | 权威 owner                                                             |
| ----------------- | -------------------------------------------------------------- | ---------------------------------------------------------------------- |
| `/`               | 对话、Composer、引用、附件、工具、审批；按需右侧栏和只读子会话 | assistant-ui 唯一 Runtime 与现有呈现组件；运行状态来自 Agent Server    |
| `/knowledge`      | 知识库总览、库内文档、处理记录及阅读器；URL 恢复同一库内选择   | API public contract 与 Knowledge hooks；本机文件通过窄 Tauri adapter   |
| `/plugins`        | 发现／已安装、分类、详情、配置、工具和技能                     | Host、Agent attachment、签名安装及实际软件状态分别确认                 |
| `/plugins/skills` | 技能包及内容、导入／删除／信任相关流程                         | 原有技能包与 Host owner                                                |
| 项目树            | 项目分组、会话、展开和更多操作                                 | Workspace API 与官方 thread-list adapter；隐藏项目不停止运行或解除绑定 |

主聊天页面是 `(chat)/page.tsx`，右侧并行路由为 `(chat)/@sidepanel`；`(chat)/layout.tsx` 将隐式 `children` 与命名 `sidepanel` slot 组合为并列区域。路由只负责组合，不把数据、权限、安装或消息状态迁入基础组件。标题栏保留 OpenDesign 品牌、主题选择和原生窗口操作。

页面级操作、对象操作、选择后批量操作、行内编辑各留在现有分组。层级统一通过标题、表面、文字和公共控件变体表达；不将所有动作升级为主按钮。搜索、筛选、刷新和添加保持原来的关系与行为。长名称允许截断时，完整名称和更多操作仍须可达。

## 来源与目录

- [Foundations](design-system-foundations.md)拥有字体、完整语义 token、颜色、间距、网格、运动、图标、内容、表面、边框、圆角和可访问性。
- [Components](design-system-components.md)拥有共享基础控件的部位、样式、变体、状态、API 选择、误用及官方阶段。普通控件源码位于 `src/components/ui`，修改该层会传播到所有实际复用的调用。
- `design-system/source.json` 冻结官方发布包、字体资产、许可和公开指导的来源；`coverage-inventory.json` 保留已批准的 C／S／M 目录基线；`components.catalog.json` 逐项映射本地 owner、规范锚点和验证。
- `design-system/adoption.json` 按真实前端文件登记采用、无视觉修改原因和有依据的例外。它是静态审计清单，不是运行时配置或第二份组件 API。

公开目录含工具、组合、弃用、品牌专属和实验条目。完整登记不等于引入全部 Atlaskit 依赖，也不要求为每条 metadata export 创建 wrapper。Rovo／AMP 的适用指导进入目录；品牌角色、logo 和不适用机制保留明确去向，不变成假能力。

## Tokens 与主题

所有普通界面角色从实际 `foundations.generated.css` 及 `globals.css` 的语义桥接消费；不按截图采色，不在页面建立另一份浅深 palette。完整逐项用途、值、官方阶段及限制见 [token 参考](design-system-foundations.md#token-reference)。生成文件由脚本维护，源版本变更时一并复核中文说明及引用。

next-themes 是唯一 Light／Dark／System 主题 owner。页面、Portal、菜单、弹窗和通知共同继承它；工程图纸、PDF、图片、真实品牌和有语义的图表数据分别判断，不对原文内容强制套用界面反色。

选中、hover、pressed、focus-visible、invalid、disabled 和 read-only 分别表达，焦点可以和选中同时存在。更多菜单和拖柄使用各自独立命中区、可访问名称和键盘路径；不隐藏唯一操作入口。

侧边栏项目名与会话标题采用用户指定的局部例外：长标题以末尾渐隐代替省略号，指针进入标题后按 40 px/s 阅读，末尾最多 24 px 平滑减速并停留，指针进入该行即显示更多操作，不等待阅读结束；离开整行复位，不循环。短标题同样悬停即显示操作。该阅读时长取决于溢出距离，不套用普通 hover 的短过渡时间。键盘焦点进入行时直接显示操作，触屏保留可见入口，减少动态效果时直接定位末尾。复用 shadcn Sidebar/Menu 的行为，跨项目名与会话行共享 `features/chat/components/sidebar-title.tsx`，不改变任何业务状态。浏览器回归见 `tests/e2e/sidebar-title.spec.ts`；Windows WebView 的本次视觉验收仍待执行。

## Typography

界面与代码字体使用 [官方字体方案](design-system-foundations.md#typography)，本地资产及许可从同一入口加载。正文、说明、标题、数字和代码使用 Foundations 的实际角色；不在页面恢复旧字体或另定 13px／19px 体系。HTML heading 层级与视觉字号分别选择。

界面文字和编辑中的普通说明使用正文；代码、命令、标识符及真实结构化数据采用 code／mono。assistant-ui 富文本、代码高亮、数学式、PDF 和工程内容的必要比例以实际 owner 为边界，逐项登记例外，不通过全局覆盖破坏其滚动或编辑机制。

## 组件组合

页面直接复用共享 Button、Input、Select、Card、Badge、Table、Dialog 等公开 export。常规动作使用对应公共变体；主按钮仅代表当前主要提交，危险操作明确命名并沿现有确认流程。图标资源使用 Lucide，选用、语义、可访问性及管理准则引用 [Iconography](design-system-foundations.md#iconography)。实际插件品牌保留原资源。

对象数量、分类标签与状态分别用适合语义的 Badge 变体。状态来自实际 owner，文字不能只靠点颜色表达。连接成功、安装成功、已启用、可调用及工程操作成功是不同事实，不能互相代替。空列表、无匹配、读取失败、处理中和禁用不能共用一个泛化空态。

表格保留实际列和操作。排序、选择、分页由调用方控制，必要二维数据保留内部滚动；普通表单和页面不因此免除重排。新通用 DataTable 等暂未进入业务的能力登记“已实现但未接通”，不能将拥有实现误写为全产品正在使用。

### 知识库

总览保持原卡片，卡片打开、拖柄与更多菜单各自独立；名称换行不挤掉更多操作。库内保留文档表、原筛选分组和批量动作。阅读器双栏各自滚动，中央分隔条可拖动或用方向键调整栏宽。顶部放视图选择、筛选和分块显示方式，底部固定对齐的导航栏。底栏中间放页码和翻页，左右放下载、总量、缩放或每页条数。原始分块和分块结果共用 20、50、100、150 条每页的选项，默认 20 条。原文预览、原始分块和编译产物一直可切换。定位保持真实 bbox、页码及版本关系，缺少定位依据时不伪造定位和引用。

来源接收、处理完成、索引可用、分块更新和文件保存分别等待实际回执；原生 picker 取消不报告成功。处理中可展示确定状态，不根据等待时间伪造百分比。失败时保留输入和明确下一步；返回库不擅自停止后台 ingestion。

### 插件与技能

保留原目录卡片、详情面板、搜索／tabs／分类和配置弹窗。RFEM、Rhino 等真实图标不替换为装饰性资源。安装、停用、软件未就绪和 Agent attachment 状态继续由各实际 owner 给出。配置秘密、原始路径和签名／信任结果不进入通用设计系统。

### 工具行与展开内容

聊天工具、思考和任务保留现有 assistant-ui Elements 及其组合。文字／表面／状态／边框／适用圆角映射到共同基础；显示内容及展开机制由现有 owner 控制。保留实际工具类型图标、运行信息、commentary 分隔、手动选择、默认开合和原有滚动，不为了模仿 Rovo 改变这些行为。

所有子智能体任务行共用现有 ToolFallback 的展开、名称微光、运行指示和错误状态，查看子会话的按钮独立固定在行末。往来记录只呈现服务端已记录的行为，交接使用“图标与发送方、动作上置的方向箭头、图标与接收方”，本地处理行为使用简短动作行。记录区省去时间和任务正文；右侧子会话中的回传提示复用同一呈现。角色名称、来源和事件由任务提供，完成时隐藏状态文字。

模型回答、推断、软件返回、检索依据和已执行修改分别呈现。生成结束不等于软件操作成功；没有真实 source、进度、重试或撤销能力时，不显示装饰性引用和按钮。减少动态效果停止非必要 shimmer 等运动；加载 Spinner 按 ADS 的明确例外继续转动并保留文字名称。

### Composer 技能／插件菜单

继续使用现有 assistant-ui Composer、官方匹配与键盘流程，保留引用、附件、IME、发送／停止和草稿机制。菜单展示当前真正可用的内容，权限和发送 gate 优先于一般表单建议。不在页面增加第二份消息、引用、运行或审批状态。

主 Composer 右侧的发送、暂停、继续和补充指令共用一个位置。运行中默认显示暂停方块，暂停确认后原位显示继续。可提交的文字补充覆盖暂停或继续，清空补充草稿后恢复对应动作。暂停期间提交补充会带着新指令继续原任务，等待回执时暂禁重复提交。本轮结束后，原位恢复普通发送并保留未提交草稿。

## 界面状态与反馈

侧栏「新对话」始终可进入对话页。启动等待和历史会话读取使用消息布局的骨架。加载失败时，中央显示「对话加载失败」和适用的「重新加载」操作，技术错误分类仅用于恢复逻辑。启动失败后切页再返回，仍可看到该失败状态。服务就绪后，「新对话」调用现有会话工作流。

启动应用、切换页面或会话、读取页面内容时，使用共享 Skeleton，按目标区域的消息、输入区、卡片或表单结构占位；保留已可用的导航和页面框架。加载界面不显示“初始化连接”“等待 Agent Server 就绪”等实现细节，也不以可见“加载中”文字替代结构占位。该无可见文字要求是本项目的产品决定；形状与尺寸、token 和动效遵循 [ADS Skeleton Usage](https://atlassian.design/components/skeleton/usage)。加载区域使用简洁的可访问名称及 `aria-busy`，占位本身不可聚焦，减少动态效果时停止 pulse。加载结束由实际 owner 的 readiness／读取结果决定，不延长等待来展示动画，不修改原有 runtime、恢复和交互 gate。

读取失败、无权限、状态未知与真实空态分别使用必要说明和实际可用动作，不能永久显示 Skeleton。保存、安装、生成、执行与审批提交属于操作过程，沿各自 owner 的真实反馈机制，不用 Skeleton 隐去重要结果或用户需要处理的信息。

消息内容和分类优先遵循 [ADS 消息指导](design-system-foundations.md#content)及[反馈组件](design-system-components.md#feedback)。上下文提示用 InlineMessage／Popover，区域持续说明用 Section message，全局重要提示按适用 Banner。短通知使用 Auto-dismiss toast，需要保留以供查看或处理的通知使用 toast group。

全应用共享一个 Toaster 和同一个公开 manager，宿主在 Root Layout 主题内；页面不重复挂 Provider。位置为已批准的中上方适配，其他生命周期、类型、动作、分组和可访问性继续遵守官方指导。

- 默认通知使用 Base UI 的 5 秒计时，进行中通知等待结果。调用者可以指定时长或使用 timeout: 0 保留通知。Base UI 管理堆叠和计时暂停。
- `timeout: 0` 表示保留通知。Loading 等待结果，确认完成后可用 `timeout: undefined` 恢复默认计时。
- 同一操作使用稳定 id 更新；迟到响应先核对当前适用身份，不能更新另一对象。进度变成功等待权威回执；部分完成、失败及未知保持真实含义。
- 使用官方测高、堆叠索引、位移、缩放、展开、退出和滑动状态；每条可见通知都有自己的原生 Close。超出显示数量的通知沿官方 `data-limited`／`inert` 处理，不自行删除或把所有历史消息展开成滚动列表。F6 与减少动态效果分别验证。
- 默认采用中性表面，appearance 支持信息、成功、警告和错误强调色及折叠详情。顶部居中进出场采用短位移及淡入淡出。Promise 通过同一 id 更新状态。详见 [Components](design-system-components.md#feedback)。

审批明确目标、动作、范围和当前适用状态。使用[官方 ApprovalCard](https://www.assistant-ui.com/elements/approval-card)，按官方 registry 命令导入；通过公开的 `title`、`subtitle`、`command`、label 和三个 decision callback 接回当前 LangGraph 审批 owner。卡片占用 Composer 区域，保留可浏览的对话，不使用全屏 modal、遮罩或额外的结束任务、稍后处理、关闭／重开和批量提交按钮。单项直接提交；同批多项逐项选择，选齐后沿既有协议一次有序提交。Escape 不隐式作出任何决定。

官方 Card 源码保持导入版本；共享 `surfaces.tsx` 与 `globals.css` 的 `data-slot` 桥接负责 ADS 字体、色彩、圆角、焦点和窄窗换行。`design-system/adoption.json` 登记 registry URL、规范化源码 SHA-256 与桥接文件，检查拒绝未审阅的本地改写。此处采用官方受控展示方式，不把示例的本地 `setState` 当作批准成功；等待期间禁用实际按钮，运行／完成状态等待权威回执，不复制 Runtime 或后端审批状态。

失败工具的错误由相应工具位置呈现。没有明确工具关联的运行或传输错误放在该轮消息的运行记录中，不放在输入框上方、不伪造工具归属；未知执行结果不能包装成失败后可安全重试或成功通知。

## 表单、错误与草稿

字段使用稳定可见标签、邻近说明和真实 invalid 状态；placeholder 不代替标签。失败保留当前输入，明确原因及下一步，不仅弹全局通知。modal 的焦点遵其既有语义，不用“所有表单首输入 autofocus”覆盖审批和弹窗。

普通非敏感名称草稿可由实际字段 owner 提供刷新保护；秘密、原始路径、来源内容和 credential 不进入通用持久化。Composer 继续使用既有官方草稿 owner。保存、取消、关闭和丢弃含义分别处理，关闭不能等同保存或批准。

## Portal 层级与插件交互

沿现有 `DialogLayerProvider`／`useOverlayMenuLayer` 和全局层级角色。普通菜单、Dialog、Dialog 内菜单与通知分别有实际层级；Portal 仍沿 React context 获得所属层级，不靠 DOM 继承猜测。Select 保留已确认的稳定下方定位和窗口避让；长列表内部滚动，筛选计数为滚动条保留空间。

焦点必须看得见、可进入浮层并返回触发器。弹窗内选择器、通知 F6 路径、关闭按钮、遮罩、长内容和键盘操作分别验证；不能仅凭 z-index 数字或 jsdom 属性声称真实可达。

## 布局与可访问性验收

具体标准、阈值和适用例外引用 [Accessibility](design-system-foundations.md#accessibility)。页面检查普通文字 4.5:1、必要非文字及适用大字 3:1、Light／Dark／System、长中文、键盘、200% 文字缩放和 320 CSS px reflow；必要二维数据仅在其区域例外。真实图片／工程内容颜色不当作界面控件颜色机械替换。

测试组件示例只存在于自动化测试，导入真实产品 export 并消费实际 CSS，不提供预览站点。浏览器 fixture、原生 Tauri、在线 Provider、真实 connector 和工程模型写入是不同证据层级，互不外推。

## 设计到实现的工作流

1. 从 Foundations 找用途和角色，再从 Components 选已有能力；查实际源码的 typed props，避免复制第二份 API schema。
2. 新增共享变体先补该 owner 的实现、状态、文档、来源、主题／键盘和真实渲染验证，再由页面采用。无必要不新建同名 wrapper。
3. 更新 catalog、采用清单及明确的适用性／例外。新前端文件未登记、旧字体、未解释的独立皮肤、失效 export／文档锚点由 checker 报错。
4. 核对上游版本、官网阶段、许可、弃用和迁移；升级生成器与中文逐项说明同时审查，生成产物不得手改。破坏性 API 变化先迁移所有调用并验证。
5. 验证当前 owner、真实 CSS 与相关交互，再运行所需全量门禁和文档检查。普通页面通过不代表 Tauri／工程软件操作通过。

## 官方 CLI

组件继续使用已安装 shadcn Base Nova 和 assistant-ui 官方 registry seam。添加组件前查当前官方文档和本地 API；Windows 嵌套 registry 路径归位遵 [Desktop 说明](../AGENTS.md#官方组件-cli-的-windows-路径归位)。CLI 更新须审查本地 token 定制、状态和公开调用，不能用默认样式覆盖设计基础。

## 验证与当前缺口

Foundation 生成、来源与文档检查已建立；623 个参考记录中 586 个当前启用，其余实验／品牌／UNSAFE 记录的限制见第一层。52 个共享 UI owner、334 条官方目录去向及真实 import 可静态对账；这些数字不代表官网所有未来内容或全产品原生验收。

三层文档、独立基础代码、共享组件和现有前端接入已落地，`adoption.json` 登记 273 个当前前端／验证文件；route import 图核对了主目录中 32 个基础 UI 家族的 owner 已有实际消费者，子条目与 metadata 采用状态保持保守，不据此推断所有变体都已进入页面。当前最终单元检查：Jest 138 个套件 907 项、TypeScript、lint（4 条既有 warning）及生产静态构建通过；来源／生成检查与浏览器套件按当前来源记录分别核对。来源／生成 Node 检查 29 项通过；共享组件的真实 Chrome 用例 28 项通过，最终 browser-mode 58 项全部通过，知识库专用 fixture 22 项全部通过。最终标准套件 127 项通过／2 项 live Provider 用例按配置跳过。此前失败命令保留为中间记录；旧契约、瞬时文本断言和回执颜色问题已分别定位并修复，最终整套结果不覆盖历史失败事实。

实际 Windows Tauri 已验证插件目录／详情／技能弹窗、字体／主题、窗口操作、窄窗、Unicode 搜索输入与原生选择器关闭后的无虚假成功状态；取消自动化调用曾报告 geometry 错误，后续独立枚举确认窗口关闭。续验已恢复本机原有 PostgreSQL／Qdrant 容器，API 与 Agent ready，既有知识库恢复读取；原超时由数据库未启动引起，无需放宽 timeout 或改迁移。搜索框和 assistant-ui 聊天框已通过真实拼音候选／composition 及系统剪切粘贴；当前模型完成一条禁止工具／文件操作的文本验收消息。详见[原生清单](../tests/e2e/official-assistant-ui-tauri-checklist.md#ads-设计系统接入的原生复核2026-11-04)。随后隔离原生验收完成官方 RFEM 0.1.3 签名安装和静态技能包信任导入，均保持停用、无 Key，正常重启状态保留。新官方 ApprovalCard 完成拒绝／一次／会话授权、刷新后精确恢复、重复点击单提交、一次执行后拒绝余项；真实 API／Agent 配合受控模型和 E2B 边界，只写入精确的合成测试文件。窄窗 871×611、WebView 100%／125%／150% zoom、系统主题媒体及减少动态效果已复核；CDP 媒体模拟不代表修改 Windows 全局设置。整个 Agent 进程重启后缺失冻结 scope 时必须拒绝恢复，不能将历史回放当作可续跑。未新增 MinerU／Qdrant 业务或真实工程软件写入验收。

具体逐文件例外在 `design-system/adoption.json`，必须有原因、来源和退出条件；不得用“暂未使用”跳过适用基础控件实现，不得用 blanket 例外绕过审计。
