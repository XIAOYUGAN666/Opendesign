# 当前状态

Desktop ADS 基础及现有页面采用为**已实现并接通**：实际 [Foundations](../apps/desktop/docs/design-system-foundations.md)、[Components](../apps/desktop/docs/design-system-components.md)与[项目采用](../apps/desktop/docs/design-system.md)关联同源生成资产和逐文件审计。现有前端消费共享基础，暂未进入业务的适用控件明确登记“已实现但未接通”；续验已恢复本机数据库依赖，原生 IME／剪贴板与一条真实文本聊天通过；隔离原生实例完成官方签名安装、静态技能信任导入、刷新后的精确审批恢复及三种决定。官方 ApprovalCard 保持 registry 源码，通过共享样式接入 ADS。审批运行使用受控模型／E2B 边界，不代表真实工程软件事务；整进程重启缺失冻结 scope 时仍拒绝恢复。最新验收层级见[原生清单](../apps/desktop/tests/e2e/official-assistant-ui-tauri-checklist.md#ads-设计系统接入的原生复核2026-11-04)。

2026-11-03，插件与技能统一目录为**已实现、部分验证**：共享卡片/筛选/分类、固定返回栏、详情菜单、对应 shimmer 骨架与有界内存缓存已接入现有 provider；官方技能安装/更新使用 Host operation，取消按发布/清理事实结算，新安装默认停用，更新保留偏好。API Key 已配置时留空保存不写/删凭据。自动测试、浏览器与原生证据分别见[目录测试](development/testing.md#插件与技能统一目录)和 [RFEM](../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md)/[Rhino](../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md) checklist。隔离原生已验证官方 RFEM 签名安装／取消清理／默认停用／正常重启、可信技能导入和卸载，以及 WebView 100%／125%／150% zoom；该 zoom 不是 Windows 全局 DPI。已配置 Key 空保存、旧版更新取消的原生分支及当前签名制品真实软件连接仍未验证，不能用 fixture 或历史连接结果替代。

2026-11-02 知识库 UI 与分块修订为**已实现、部分原生验收**：卡片目录、库文档表、主侧栏右侧完整原文/分块双栏，七类管理合同、不可变候选 CAS、目标级 pending、scoped assets/Range、批量结果和窄原生保存已落地，PDF 自动处理替代确认门。证据见[管理服务](../apps/backend/api-server/src/modules/knowledge/service.py)、[修订发布](../apps/backend/api-server/src/modules/knowledge/revisions.py)、[reader](../apps/desktop/src/components/knowledge/reader/document-reader.tsx)及[测试](development/testing.md#知识库管理与分块修订验证)。实际开发知识测试数据已不备份清空并升级到 0010；真实 MinerU/向量存储、修订后检索及 Tauri MCP 的预览/编辑/启停/新增/取消重试/重启恢复已验证。Windows 原生文件选择和保存对话框仍未取得本轮实际操作证据；范围外完整测试失败保留，不能表述为全部验收通过。

分类工具 UI **已接通**：内置工具在唯一 provider 使用官方 toolkit 注册，同类复用；动态 MCP 与未知工具分别使用专属和通用 Fallback。图标、语义组摘要、运行闪光与手动折叠接入原消息流。实现与浏览器证据见 [toolkit](../apps/desktop/src/components/assistant-ui/elements/tool-ui/toolkit.ts)、[工具活动 E2E](../apps/desktop/tests/e2e/tool-activity.spec.ts)。

真实编辑 diff **已接通，原生联合验收未完成**：受授权操作通过官方 backend 执行一次，前后像进入标准 artifact/checkpoint；冲突、超限和捕获失败不改变原结果。真实 E2B 合成文件验证包含 CRLF、全部替换、连续编辑、外部写入冲突、符号链接和超限拒绝；权限与 checkpoint 另由[集成测试](../apps/backend/agent-server/tests/integration/test_file_change_roundtrip.py)验证。它不证明本机写回或工程软件结果。Windows/RFEM/Rhino 门禁见[原生清单](../apps/desktop/tests/e2e/tool-activity-tauri-checklist.md)。

2026-10-30，Composer 增加 GPT-6.1 Terra 选择，Agent Server 使用 OpenAI Responses API，并与 GPT-6 Luna 一样支持直接图片/PDF 输入和工具图片输入。当前接线见 [模型目录](../apps/backend/agent-server/app/agent/params/model/catalog.py)和[附件能力](../apps/backend/agent-server/app/attachments/model_capabilities.py)；模型、附件及 Responses 定向测试 47 项、推理流测试 11 项和浏览器模型选择 fixture 通过，全量门禁仍有其他失败。真实 Provider 请求与原生 Tauri WebView 尚未针对 Terra 复验。

2026-10-30 推理显示回归已修复：DeepSeek 使用官方 SDK Responses 流和 LangChain 官方模型扩展点，直接产出标准 reasoning 内容；GPT 使用官方 ChatOpenAI 并显式请求 detailed 推理摘要，none 仍关闭摘要。主会话和知识子 Agent 使用同一 Responses 参数合同。缓冲模式已移除，Desktop 沿用官方消息转换和 Reasoning 展示。运行中、完成后与刷新回放证据见[测试说明](development/testing.md#responses-与-mcp-工具图片)。

2026-10-30 本次验证：最终 Agent focused `64 passed`；真实 Provider 六项分批通过（Pro 工具参数错误与恢复的完整记录见测试说明）；真实 Provider 浏览器完整链路与工具回归 `10 passed`，验证运行时推理增量、完成后查看及刷新恢复。全量 Agent `1252 passed / 60 skipped / 9 failed`，全量 Desktop Jest `709 passed / 1 failed`，全量格式检查有 12 个既有文件失败；类型、契约、lint 和构建通过。完整范围及真实 Provider gate 记录见[测试说明](development/testing.md#responses-与-mcp-工具图片)。本轮没有 Windows Tauri 原生验收。

2026-10-29 MCP 工具图片路径已实现并通过离线请求契约、LangChain MCP 合成往返、checkpoint、中间件、组件与标准浏览器验证：GPT-6 Luna、DeepSeek Flash/V4 Pro 走 Responses；该次验收中 Luna 与 Flash 向模型交付工具图片。工具图片交付失败保留原工具结果和图像 artifact，经 assistant-ui 官方 ToolFallback 显示错误，并允许 Agent 继续调用后续工具。真实 GPT/DeepSeek Provider、Windows Tauri WebView 与 Rhino 视图识图本轮未执行，不能由 fixture 结果替代；详见[测试说明](development/testing.md#responses-与-mcp-工具图片)和[Agent 架构](../apps/backend/agent-server/docs/architecture.md#聊天附件边界)。

2026-10-29 本次验证：Agent Responses/媒体及 MCP focused pytest 更新后为 `60 passed, 1 warning`；`uv lock --check` 通过，live Provider gate 默认 `3 skipped`。全量 Agent pytest 的一次运行为 `1245 passed, 57 skipped, 11 failed`；其中两个失败是本次依赖升级后仍断言旧 `langchain-core`/LangSmith 精确版本，更新断言后在 focused pytest 中验证通过；其余失败涉及 system prompt canary、Composer 引用 fixture、通用子 Agent 断言、skills 虚拟目录及 SDK Store integration，本次媒体路径无失败。Desktop 类型检查、契约生成检查、lint（0 errors / 4 warnings）、静态构建、媒体组件 Jest（4 suites / 43 tests）通过；全量 Jest 为 `106 suites passed, 1 failed`（既有 Conversation layout 缺少 `SidePanelProvider`）。标准 Playwright 全量 `64 passed, 1 skipped, 7 failed`，失败涉及 Artifact 按钮、Composer skill fixture/选择与插件取消提示；最终媒体图片/交付失败用例在标准和 browser-mode 各 `2 passed`。全量 Prettier 检查仍有 12 个文件失败，未格式化无关/起始 dirty 文件。上述确定性证据不包含真实 Provider、Tauri 或 Rhino 验收。

2026-10-28 子智能体侧栏改动已进入当前源码：唯一主标题栏入口、共享只读会话和普通文字返回；旧 TaskTray／内嵌子历史及知识来源机器核验协议退役。验证范围与限制见[本次状态](#子智能体只读侧栏与知识返回协议)；下文带日期的旧来源卡验收记录仅为历史。

线程切回性能为**部分达标**：Agent lifespan 复用 HTTPX 与 SDK 连接资源，Thread 展示树共用纯派生、缩窄消息订阅，并修复取消首次 hydration 后切回的读取证明。真实 Windows Tauri 的同模式复测确认耗时下降；生产前端的小线程已低于 150 毫秒，中等线程仍有 Markdown/React 呈现长任务与后续权威核对等待，不能宣称所有已访问线程无加载页。完整产品原生 fixture 的功能、审批、后台更新及取消恢复检查与性能断言分别报告；当前 200 条消息数据集仍未通过 150 毫秒切回目标。

统一线程读取与原生 Agent HTTP 为**已实现并接通**：[唯一 Runtime 内的加载协调](../apps/desktop/src/components/MyAssistant.tsx)、[页面展示](../apps/desktop/src/components/chat/thread-load-view.tsx)、[原生 IO](../apps/desktop/src-tauri/src/agent_server/http_transport.rs) 和 [Agent inspection cache](../apps/backend/agent-server/app/agent/inspection.py) 已进入当前产品路径，并有就近单元与隔离浏览器/原生验证。复用官方保留的已访问 Runtime，不增加消息缓存或常用线程判定；超过 150 毫秒才显示加载页，十秒读取期限与失败重试保持统一。原位重读保留草稿及附件，不取消或重放任务。原生 fixture 的 IO 延迟不等于真实 Agent、完整产品或任意历史数据的切换性能；范围和命令见[原生测试说明](../apps/desktop/tests/native/README.md)及 [ADR 0017](architecture/adr/0017-use-scoped-native-agent-http.md)。

2026-10-20，插件正式发行与市场为**已发布并接通**：经明确批准，官方插件仓库公开 RFEM 0.1.1、Rhino 0.1.15，正式 Marketplace 序号 1 使用发行流程生成的 `published/` 签名视图。两份公开 ZIP 与收据匿名下载、当前 Host 公钥验签及完整制品复验通过；真实 Host 市场刷新固定同一 Git commit，并可重新打开已验证离线缓存。对应源码和四项 CI 见[正式市场提交](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/af517f7007d40622f40f2338194ed1a43b10cd1a)。这项发行证据不替代工程后条件验收，T36 旧实现退役与最终复验已于 2026-10-21 完成（检查限制见下文）；下方带任务编号的测试数字是各阶段历史证据。

统一插件维护、配置与前端为**已实现并接通**：[Manager](../apps/desktop/src-tauri/src/plugins/manager.rs)／[Installer](../apps/desktop/src-tauri/src/plugins/host/installer.rs) 沿原 Agent 维护 authority 完成可信 staging、最终许可、更新／卸载及精确 ACK；默认保留配置与凭据，purge 要求真实卸载结算。未结／unknown 继续保护资源，不自动重放工程动作。[通用配置面板](../apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx) 使用 Manifest、签名配置 Schema、V3 typed clients 和独立 secret API，安装／开启／激活／工程连接分离，保存 Key 不等于认证。真实默认 Host 安装、缺 Key 引导、更新／卸载与原生生命周期证据见本页插件边界和 [Host 规范](../apps/desktop/docs/tauri-engineering.md#通用插件契约与当前兼容边界)。

插件软件连接已在源码中统一到 Host connector 协调器：插件启动后立即确认，成功后每 120 秒确认一次；临时故障使用有上限的退避，软件未启动、凭据无效等硬条件暂停自动请求，用户点击“重新连接”后再试。列表和详情读取同一 Host 状态，Agent 启用状态不参与软件连接判断。RFEM 新适配器只使用 `Service.get_application_info` 与 `Service.close_connection`；本次 Tauri MCP 操作未向 RFEM 发送任何 API 请求。当前安装的 RFEM 0.1.1 仍不支持 startup v3：点击后 Host 返回“当前插件不支持此操作”，没有证明软件已连接。该源码尚未重建为签名 Stable 制品；Tauri 实机验收仍未完成。

逻辑 Run 冻结与审批结束为**已实现并接通**：[Run scope](../apps/backend/agent-server/app/agent/plugin_runtime/run_scope.py)、[审批 coordinator](../apps/backend/agent-server/app/security/approval_resume.py) 与 [Workspace owner](../apps/backend/api-server/src/modules/workspaces/service.py) 使用原官方 Runtime／SDK。普通配置、权限和 Skills 在下一新逻辑 Run 生效；审批恢复保留原快照。半成功结束、unknown 或 owner 尚未结算时保留引用；实际凭据失效、断连与硬限制不会被快照掩盖。真实软件与 A/B/C、Stop／Respond 联合证据来自 T32–T34，未执行组合仍保留为限制。

插件 Skills 为**已实现并接通**：Host 从签名 inventory 提取有界原文件，与本机导入的技能包合并到同一个 Skills snapshot；Agent 冻结来源和 revision，关闭只撤销新任务来源，旧任务资产及引用继续保护。Composer 复用官方 assistant-ui attachment presentation 与唯一运行时；本机技能导入由统一包管理器处理。声明与自动化生命周期证据不等于任意真实模型已选择并执行某个 Skill。

2026-10-13，开发阶段明确只维护当前官方架构：已删除旧知识引用 reader/renderer、旧 Thread 只读展示、前端版本 metadata 镜像及其测试；服务器当前 graph schema 标记、严格运行准入、权限和审批保留，原生子会话 ReadonlyThreadProvider 不属于兼容代码。Task 11 的旧运行兼容／切换验收明确不适用，不再作为迁移完成门槛。此前 scoped views 浏览器修复、唯一 Runtime、TaskCard/TaskTray/RunActivity、并发 3 和安全来源校验保留。本轮只进行受影响的静态/类型、单元和合成浏览器验证，结果见[联合验收清单](../apps/desktop/tests/e2e/official-assistant-ui-tauri-checklist.md)；真实 Tauri/Provider/知识服务、子审批 UI 与长期 checkpoint 暂不执行，不用本轮合成结果替代。未修改真实用户数据或部署。

此前旧过程界面的验证记录（不作为此次官方迁移证据）：typecheck、static build、全量 Jest（97 suites / 437 tests）、lint（0 errors / 3 warnings）、文档检查与 diff 检查通过；过程专项标准/browser 两套各 4 项通过。Agent focused 为 578 passed，最终 full pytest 使用独立状态目录为 662 passed / 49 skipped，新增夹具 2 项验证真实消息 chunk 与普通聊天路径隔离。标准 E2E 为 38/44，browser 为 23/24，知识引用为 8/9；剩余失败涉及产物区、复制按钮、旧同名定位与已不存在的 Refresh 预期，不能声称全量 E2E 通过。全量 format check 的未改动文件问题仍开放。Windows Tauri 已实测历史渲染、内层详情和真实运行的处理锁定、回复自动收起及展开保持；该运行仅执行只读目录／技能查询，当前未挂载 Rhino 工具，不能作为真实 Rhino 读取或 Provider 验收证据。验证入口见 [测试](development/testing.md) 与 [过程 E2E](../apps/desktop/tests/e2e/tool-activity.spec.ts)。

项目编辑与 Workspace 统一身份已实现：UI 统一称“项目”，业务代码、路由、metadata、附件/审批 scope 和数据库统一为 Workspace。侧边栏提供悬停/聚焦菜单、重命名与删除弹窗；删除仅隐藏列表入口，原会话进入未分组并保留目录绑定。创建/重加同一目录复用原 ID。完整路径通过 Tauri 专用 IPC 展示。职责和结构见 [Desktop 架构](../apps/desktop/docs/architecture.md#项目目录与编辑)。

本机正式数据库已升级至 `0008_unify_workspace_identity`，原 22 张表的数据字段和关系一致；2 个空闲历史会话完成 owner 内迁移，旧消息字节不变，真实 Tauri 已验证历史读取、继续回复、重命名、移除/恢复、浅深主题悬浮卡片及完整路径。临时迁移脚本和编译缓存已删除，仅保留正式 Alembic 链；不提供常驻旧契约兼容。确定性测试和全量门禁限制见[项目目录验证](development/testing.md#项目目录编辑与-workspace-身份)。

最后核实：2026-09-27

聊天附件为**部分实现，主链路已接通并验证**：官方 AttachmentAdapter 接本地 API 原件/封存/引用，Agent 官方 middleware/只读 backend 接模型与文件工具，MarkItDown 为独立于 Knowledge 的受限文本提取；现有 UserFilePart 组合官方 File/Image。真实 PostgreSQL 附件测试 38 项与额外 multipart 超限测试、Agent 附件测试 14 项、Chrome 选择/纯附件发送/历史按需下载通过；历史 OpenAI 图片/PDF 合成探针与 E2B 原件 round-trip 通过。真实 Tauri 文件选择、TXT 阅读、DOCX 提取/官方 read_file、下载 hash 和 Agent 正常关闭后的 checkpoint 恢复已有[原生验收记录](../apps/desktop/tests/e2e/chat-attachments-tauri-checklist.md)。本段其余测试数字与限制是 2026-09-27 的历史验收记录：当时 Frontend Jest 96 套件/439 测试、typecheck 及静态构建通过；当时 API/Agent suite 与 Desktop 全量 lint/format/Playwright 仍有失败。系统剪贴板/拖放等 native 条目、安装包和任意硬杀持久性仍未通过；测试没有迁移日常数据库。边界见 [ADR 0016](architecture/adr/0016-use-local-chat-attachments.md)，命令见 [测试](development/testing.md#聊天附件专项)。

2026-10-24 模型目录更新：当时 Composer 可选 DeepSeek Flash、DeepSeek V4 Pro 与 GPT-6 Luna；Agent Server 当时的目录、默认模型、审批复核、知识研究子 Agent 与附件能力已同步新模型 ID。Agent Server 完整 pytest 为 1299 passed / 54 skipped；Desktop Jest 94 套件/603 测试、typecheck、lint（0 errors / 4 warnings）、format、静态构建通过。标准 Playwright 首轮为 58 passed / 1 skipped / 1 failed，唯一失败是尚未更新的 DeepSeek Flash 文案断言；更新后模型选择场景定向复验 1 passed。Browser-mode Playwright 未能启动应用，Next/Turbopack 的 Google 字体模块解析失败并发生字体下载超时。GPT-6 Luna Responses API 与 DeepSeek 新模型尚未经过真实 Provider 请求或原生 Tauri WebView 复验；历史原生记录不证明新模型路径。

Composer 技能／插件引用现为部分实现：主输入和编辑框已使用官方 Lexical、Trigger Popover、DirectiveText；`/` 只列可用技能，`@` 只列可用插件，引用随原始消息经现有 SDK 发送。Agent 使用官方模型中间件临时追加选择说明，技能继续由官方 `read_file` 读取。实现与边界见 [Frontend 工程规范](../apps/desktop/docs/frontend-engineering.md#composer-引用组合与兼容边界)、[Agent 架构](../apps/backend/agent-server/docs/architecture.md)；专项确定性测试和浏览器 fixture 已接通，真实 Tauri／模型／Provider 路径尚未验收。用户确认保留粘贴后显示 directive 文本的官方行为；完整读屏关联、Markdown 材料保护和大目录虚拟化仍有限制。

引用实施后的新增证据：Jest 93 suites／429 tests、Agent focused 59 项、引用专项 Playwright 4 项通过；50 条内部滚动与高亮可见已实测。typecheck、static export 通过；全量 format 仍有 9 个未改动文件失败。Agent full 为 616 passed／16 failed／15 errors／46 skipped，Windows 子进程与生命周期 fixture 未过；完整 Playwright 首轮 29 passed／7 failed，本功能相关三项已调整并定向复验，原有产物、复制按钮及两个时间线失败仍开放。以下权限线路段落保留该次独立验收记录。

引用接线的首次 full lint 为 17 errors，新增循环依赖两项与测试 require 一项已修正；原有 14 项仍开放，后续重复扫描中止，不能声称 full lint 通过。连接参数修正后，Jest、typecheck 和引用／技能管理页 Playwright 5 项再次通过。

2026-09-27 当前权限线路已改为版本化新运行默认策略与官方 HITL：设置不等待资源回收，旧审批保留冻结上下文；HTTP boundary 校验标准 decisions 和独立 grant_requests，执行前保留硬性禁止、身份/permit/attempt 检查。旧全局 admission/transition、旧审批响应和无版本 action/grant 读取已删除。实现依据见 [Agent 架构](../apps/backend/agent-server/docs/architecture.md) 与 [ADR 0012](architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)。

本轮 Desktop Jest 为 91 suites / 422 tests passed，typecheck、契约生成漂移检查、static build、本次修改文件 lint/format、Rust fmt/Clippy/test/check 均通过。Playwright 为 29 passed / 4 failed：审批与权限设置 10 项全部通过，失败在产物区、消息复制按钮及工具时间线。全量 lint 仍有未改动消息/时间线文件的 14 个错误，全量 format check 有 11 个未改动文件失败。Agent 权限/审批 focused 55 项通过。

Agent 广泛定向运行有 547 passed、1 个 Windows 子进程超时；full pytest 首轮未通过，复测在 Windows 子进程测试中运行约 10 分钟后中止；缺少隔离 API 测试库的 9 个审批集成用例跳过。

真实 Tauri 已验证 Auto→Full→刷新→Auto，后端 revision 69→70→71 与界面一致，无旧切换阻塞提示，最终恢复 Auto 和 OpenDesign 项目；该实测未发送模型请求，不能证明真实 MCP/E2B 执行或生产持久恢复。旧 Phase 4–6 记录不追认新实现。

本页只描述当前代码、配置和实际验证结果。目标架构、设计稿、Spec/Plan、deterministic fixture 与一次性 smoke 不能替代当前证据。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                                     | 状态           | 当前证据                                                                                                                                                                                                   | 限制                                                                                                                                           |
| ---------------------------------------- | -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend                 | 部分实现       | `apps/desktop/src/app/layout.tsx`、`next.config.mjs`、静态构建脚本                                                                                                                                         | 当前公开 URL 为 `/`、`/knowledge`、`/plugins` 与 `/plugins/skills`；Tauri 只加载 `out/`                                                        |
| Root Layout 与全局导航                   | 已实现并接通   | `src/app/layout.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`、Jest                                                                                                                                         | Chat、知识库与插件入口共用唯一 Root Layout、SidebarProvider、ApiServerProvider 和 MyAssistantProvider                                          |
| Chat nested/parallel layout              | 已实现并接通   | `(chat)/layout.tsx`、conversation/artifact tests                                                                                                                                                           | 产物仍是 Empty 占位                                                                                                                            |
| assistant-ui LangGraph runtime           | 已实现并接通   | `src/components/MyAssistant.tsx`、component tests                                                                                                                                                          | 单一官方 runtime 同时服务 Thread 与 Thread List                                                                                                |
| Agent Server lifecycle                   | 已实现并接通   | `src-tauri/src/lib.rs`、`src-tauri/src/agent_server/`、lifecycle Jest/Rust tests                                                                                                                           | API ready 时只接收经校验的 `API_SERVER_URL`；production packaged sidecar 未实现                                                                |
| Phase 1 API child lifecycle              | 已实现并接通   | `src-tauri/src/api_server/`、`lib.rs`、Rust live smoke                                                                                                                                                     | 仅开发态固定 `uv` child；没有 installer/production deployment evidence                                                                         |
| Tauri MCP bridge（开发态）               | 已实现并接通   | `src-tauri/Cargo.toml`、`lib.rs`、`tauri.conf.json`、`minimal_ipc_surface`、Phase 3 Tauri checklist                                                                                                        | 仅 debug/localhost；不进入 release，也不拥有 Agent/MCP/Provider lifecycle                                                                      |
| Native Workspace folder intent boundary  | 已实现并接通   | `src-tauri/src/workspace/`、`src/lib/desktop/workspace.ts`、Rust tests、Phase 3 Tauri checklist                                                                                                            | 真实 WebView 选择使用一次人工原生 dialog 操作；WebView 只收到安全 display data                                                                 |
| Workspace catalog/selection/preflight UX | 已实现并接通   | `components/chat/workspace-*`、Workspace Jest/Playwright、Phase 3 Tauri checklist                                                                                                                          | 当前只支持单一 managed/linked WorkspaceBinding；对话开始后隐藏 Workspace footer                                                                |
| Workspace-bound Thread metadata          | 已实现并接通   | Agent Auth/workspace tests、runtime-binding integration、adapter tests、Phase 3 Tauri checklist                                                                                                            | Workspace 与 binding version 不可重指派；readiness 按当前 Thread 查询；日常 E2B 生命周期控件已移除                                             |
| 独立完整浏览器开发模式                   | 已实现并接通   | `dev:browser`、browser lifecycle Jest、CORS config test、browser-mode Playwright                                                                                                                           | 仅开发态；需手工启动固定 `127.0.0.1:2024` server，且不提供原生窗口能力或 Tauri IPC                                                             |
| 确定性流式、取消与再次发送               | 已实现但未接通 | `tests/e2e/chat.spec.ts`（本轮 1 条行为用例通过）、deterministic fixture                                                                                                                                   | 仅验证确定性 LangGraph fixture；不等同于真实 model/Tauri smoke                                                                                 |
| Light/Dark/System theme                  | 已实现并接通   | `theme-provider.tsx`、`mode-toggle.tsx`、Jest；浏览器持久化由 E2E 覆盖                                                                                                                                     | 无设置页或跨窗口同步                                                                                                                           |
| Desktop Typography                       | 已实现并接通   | `src/app/layout.tsx`、`globals.css`、Jest/Playwright                                                                                                                                                       | Next/Tauri runtime self-host；build time 仍需访问 Google Fonts                                                                                 |
| 对话/产物 Resizable                      | 已实现并接通   | shadcn `Resizable`、`ConversationHeader`、route tests                                                                                                                                                      | 初始空 Thread 隐藏产物区域；非空时对话 40%–80%、产物 20%–60%；只有基础 resize/可见性开关，无业务产物数据                                       |
| 多会话与 Thread List                     | 已实现并接通   | `app-sidebar.tsx`、`thread-list-adapter.ts`、Jest/Playwright                                                                                                                                               | 已支持新建、分页、切换与基于 `metadata.title` 的持久化标题；归档/重命名 UI 尚未实现                                                            |
| 前端恢复桥接                             | 未实现         | 当前没有私有 hydrate/reload bridge                                                                                                                                                                         | lifecycle retry 不自动重发消息                                                                                                                 |
| 主 Composer（官方 Runtime composition）  | 已实现并接通   | `thread.aui.tsx`、`tests/e2e/chat.spec.ts`                                                                                                                                                                 | 居中响应式宽度为理想最小 20rem、最大 48rem；附件与听写仍等待 Runtime adapter                                                                   |
| Conversation Map（assistant-ui）         | 已实现并接通   | `conversation-map*.tsx`、`thread.aui.tsx`、focused Playwright `chat.spec.ts`                                                                                                                               | 仅在实际 Thread 容器达到 `@4xl`（56rem）时显示；复用现有 message/viewport state                                                                |
| Composer 模型与 Thinking 选择            | 已实现并接通   | `MyAssistant.tsx`、`thread.aui.tsx`、MyAssistant Jest、浏览器实测                                                                                                                                          | 前后端暂时各自静态维护同一模型/effort 表；仅以 remote thread ID 本机持久化，不跨设备同步                                                       |
| Todo 计划浮窗                            | 已实现并接通   | `todo-list.tsx`、`ThreadViewportControl`、Todo Jest、`test_todos.py`、`todo-list.spec.ts`                                                                                                                  | 只读当前根 graph 的 `todos`；确定性流式、交互与恢复验证通过，真实 model/Tauri smoke 未验证                                                     |
| Tool/approval 产品 UI                    | 已实现并接通   | Approval Card、checkpointed tool activity、官方 Timeline/Tool Call/Thinking、Jest/pytest、deterministic Playwright、Phase 6 与工具活动真实 Tauri 部分验收                                                  | 真实 WebView 已观察工具轮与单次审批恢复；完整实时视觉矩阵、拒绝路径、任意硬杀 durability 和外部 Provider 仍未闭环                              |
| Runtime MCP discovery                    | 部分实现       | Agent plugin-runtime tests；RFEM 生产 8-tool Agent attachment；Rhino final-artifact/BridgeTestHost→真实 Agent `MCPAdapter` 70-tool discovery                                                               | Rhino integration 尚未由真实 Tauri snapshot/真实 Rhino 验收；完整 approval/fault matrix 尚未验收                                               |
| Dlubal RFEM connector                    | 部分实现       | [独立官方 RFEM 源码](https://github.com/XIAOYUGAN666/opendesign-plugins/tree/main/plugins/dlubal-rfem)、8 个工具、统一 startup v3 连接控制与 Service-only 软件检查                                         | 本地源码变更尚未重建为新的签名 Stable 制品；历史 signed Release 不会运行新协议；真实 Host 安装与 RFEM MCP 连接待验收                           |
| Rhino connector                          | 部分实现       | [独立官方 Rhino 源码](https://github.com/XIAOYUGAN666/opendesign-plugins/tree/main/plugins/rhino)、70 项声明、统一 startup v3 连接控制与已认证 Bridge 事件                                                 | 本地源码变更尚未重建为新的签名 Stable 制品；历史 signed Release 不会运行新协议；真实 Host 安装与 Rhino MCP 连接待验收                          |
| Desktop 插件管理                         | 已实现并接通   | [通用插件 UI](../apps/desktop/src/components/plugins/plugins/plugin-detail-page.tsx)、[Host](../apps/desktop/src-tauri/src/plugins/manager.rs)、签名 Stable 市场、配置／凭据引导、权限、Run 冻结与安全维护 | 完整浏览器及全仓格式存在已记录的无关失败；默认 Host 已完成最终复验                                                                             |
| Desktop 技能目录与启用                   | 部分实现       | `src-tauri/src/plugins/local_skill_package.rs`、`/plugins/skills`、Agent `skill_runtime.py`、Rust/Agent/Jest                                                                                               | 包级列表、单／多目录本机候选、整包信任、偏好和 Agent 快照有代码及定向测试。官方市场支持签名纯技能包；新流程的真实 Tauri WebView 验收尚未完成。 |

| Windows production packaging | 部分实现 | RFEM frozen private CPython 双构建/独立验证、SBOM、publisher-v1 签名、公开 fixed-HTTPS GitHub Release；Rhino v0.1.2 双构建/独立验证、`rhino-publisher-v1` 签名、[公开固定 HTTPS Release](https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/tag/plugin-rhino-v0.1.2)、匿名下载摘要复验及 bundled catalog 信任测试 | 发布与匿名复验已通过；Rhino v0.1.2 本机工具操作、更新与完整生命周期证据仍开放；RFEM 的生产与 live 证据不外推到 Rhino |
| Business API | 已实现并接通 | `apps/backend/api-server/`、Alembic `0006` head、PostgreSQL integration、API/Tauri smoke | 已覆盖 Workspace 与 Phase 3 Workspace sync；user/account/RBAC、Approval Card 仍缺失，permission profile 由 Agent Server 所有 |
| Knowledge Desktop UI | 已实现并接通 | 静态 `/knowledge`、typed client/hooks、catalog/detail/intake/progress/delete UI、Jest/Playwright/real Tauri | native picker、公开 URL、恢复、发布、分段确认与删除已实测 |
| Knowledge ingestion pipeline | 已实现并接通 | catalog/local+URL intake、MinerU、normalize/chunk、三 embedding、coverage publication、recovery/deletion | fake-provider + 真实 PostgreSQL 全管线与 live provider suite 已通过；本机 fake-IP DNS 仍需 test-only CDN resolver |
| Knowledge Qdrant index | 已实现并接通 | 单一 `knowledge` schema、三 named vectors、tenant indexes/IDF、bounded upsert、verification/scoped delete、native filtered RRF | Qdrant 1.19.1 隔离双 PDF 发布→27/27 scoped search 通过，25 个标注页出处中 22 个页级命中；不等于 point 级/答案质量验收 |
| Agent Knowledge retrieval | 部分实现 | API internal search route、普通/Workspace parent 单一 `knowledge-researcher`、grounding/citation UI、隔离双 PDF API 评测及原生 Tauri Workspace 传输路径 | 新原生手册单题已验证 [E3]→PDF 第 24 页与正确答案；开发态审批状态读取超时/会话回放不稳定，point/视觉答案 gold、provider 成本与生产运行仍缺失 |
| Phase 3 offline Workspace execution | 部分实现 | Thread task/overlay API、Agent lazy backend/reconciler、Desktop selected-Thread readiness；API/Agent/Desktop deterministic tests | 缺少本轮真实 PostgreSQL、完整离线 Workspace 执行与 Tauri WebView 验收；有效测量 policy 未配置；无 host fallback |
| Phase 5 Full Access online generation | 部分实现 | Agent transition/recovery tests、live offline+online E2B（先前 lifecycle）、permission E2E、Phase 5 real Tauri checklist；2026-09-24 当前 Thread task 真实 E2B 完成清理与网络姿态验收 | Full Access 仅是在线 E2B 与已注册工具范围；新 Thread-scoped 在线完成清理已过真实 E2B；完整 profile transition 与真实 Tauri 未复验；approval presentation 由 Phase 6 提供 |

| Thread-scoped sandbox lifecycle | 部分实现 | Agent `test_lazy_workspace_backend.py`/`test_task_sandbox_reconciler.py`、control/recovery tests、Desktop readiness/send tests；2026-09-24 真实 E2B 联网任务完成清理和旧实例回收 | live cold/warm/two-Thread、真实 PostgreSQL crash recovery、native Tauri 与 production persistence 未验证；已验证的 E2B 网络姿态和清理使用测试 API/内存 Store |

插件／技能统一包改造进行中：页面、包级开关、本机整包候选和信任流程已接入代码。旧示例技能已从正式市场序号 8 移除；Host 发布授权已撤销，本机安装经 Tauri IPC 卸载。序号 3–7 的精确历史证明仅用于升级时重验信任日志，不提供安装或运行授权。真实 Tauri／Provider 验收尚未完成，不能据定向测试推断生产能力已经验证。

2026-10-27 提交前检查：Desktop 的 `pnpm run format:check` 在 15 个文件报告格式差异，Tauri 的 `cargo fmt --check` 也报告多处格式差异；未为提交批量格式化既有工作。两项结果不应表述为通过。

## Knowledge ingestion Phase 1 当前边界（部分验收）

api-server 已拥有 global knowledge catalog、Tauri-only 本机文件 intake、公开 HTTPS URL
intake、可恢复 MinerU/normalize/chunk/三 embedding/Qdrant/coverage publication pipeline
及 journaled verified deletion。Desktop 已提供静态 `/knowledge` 中文目录、详情、披露、
确认、进度、重试与删除 UI；本机来源只通过窄 `pick_knowledge_files` Rust command 进入，
raw path、完整 URL、token、artifact key 与 provider body 不进入 WebView contract。拖放仍按
Task 2 NO-GO 保持禁用；Agent-facing hybrid retrieval route 与 `knowledge-researcher` 已在开发工作树中接通普通和 Workspace parent。先前同 SHA 手册的隔离 MinerU 产物以 `coverage_incomplete` 安全终止，另一个哈希不同的桌面任务显示九条跨页续表和四条跨页续段；代码现在只根据 `layout.json`/`middle.json` 的严格 owner 标记合并，不伪造空表正文，跨页 `page_range` 已传到子代理文字、父 AI 引用消息与 Frontend 卡片。2026-09-16 在一次性 PostgreSQL/Qdrant 1.19.1 和云 MinerU/OpenAI/OpenRouter 上重跑两份原始 SHA 不变的 PDF，均完成发布；27/27 个限定知识库查询可用，25 个已核对出处页中 22 个在融合检索返回结果命中，双文档选定范围结果含两个知识库。五种检索组合各做三次本地 Qdrant 页级代理对比；单独 text dense 的页命中 0.96，当前三路 RRF 为 0.88，但这不证明 point/视觉答案质量或可选定 release profile，三次 Qdrant 测量复用 embedding 且没有 provider 成本。该证据和 [评测基线](../apps/backend/api-server/tests/evaluation/knowledge_retrieval/baseline-v1.json) 分开记录。另一次隔离原生 Tauri Workspace 运行使用这两份 PDF：`knowledge-researcher` 卡片在父 AI 消息内显示已完成，`search_knowledge` 返回证据，父代理回答普通房屋和构筑物为 50 年并引用 GB 55001-2021 PDF 第 13 页表 2.2.2-1，关联 Workspace lease 已完成。这验证了一个真实前后端闭环，不替代多题真实 Luna 答案、视觉单元格 gold、版本 churn、生产部署或持久会话验收。旧 Neo4j 子代理、专用测试、直接依赖与示例凭据已从开发工作树删除；上一轮 Agent/API/Desktop deterministic 结果见其各自测试记录，Agent 全量存在未改动 Phase 0 grant 重启测试的间歇失败，Desktop 全量 Prettier 存在未改动文件的失败，不将其说成通过。

旧原生单题的引用正确性未通过：正文把 PDF 第 54 页写作 `[E2]`，但末尾 `[E2]` 卡片实际对应第 3–4 页，`[E3]` 才是第 54 页。旧“闭环”仅指真实传输与展示路径。child 与 parent 后来加入真实 ledger 驱动的邻近显式 PDF 页及 0-based `page_index` fail-closed 校验；以下新运行另行核对，不能倒推旧回答正确。

2026-09-16 后续隔离实测：已发布手册的 PDF 第 24 页对应原文点在 Qdrant 中存在，五种排序分支对短问句的默认前八条都漏掉该页；将未知答案以外的构件、受力和计算术语加入检索问句后，默认三路 RRF 前八条即命中该页及正确点。单独 text dense 放宽到前 30 条亦能命中原短问句，但三路放宽结果仍漏掉；故没有凭单题切换全局融合或发布检索 profile。子代理提示现按用户原意检索，不相关时在既有预算内改写已知术语，禁止把未知规范编号预填进 query。同一点跨改写查询的 `retrieval_branches` 与按需水合 MIME 不再误判为原文冲突，其文档、版本、摘录与页码仍严格校验。使用现有隔离库和测试专用 API 的真实 Luna 子代理测试返回 GB/T 50708-2012 与手册 PDF 第 24 页证据。随后原生 Tauri Workspace 手册单题从用户消息经父代理委派、子代理/API/Qdrant，到父 AI 消息内的完成卡片和最终答案均已观察到：[E3] 指向手册 PDF 第 24 页正确原文，[E5] 是该页另一段，[E4] 属于 GB 55001-2021 PDF 第 61 页且明确不作为此题依据；Workspace lease 为 completed。旧错页场景的回归测试通过，新的这一题出处核对通过，尚不是多题引用准确率或 production readiness。开发态 `langgraph_runtime_inmem` 首次审批状态自读偶发超时、重启后历史消息回放缺失，另有一次已完成 lease 的 UI 只留用户消息；不能把本次成功概括为持久会话稳定。前端在权威活动完成边界缺失时停止无期限计时并标注“状态未确认”，不伪称运行已结束。

2026-09-16 审批读取补充：前述开发态偶发超时是在改动前观察到的。首次扩展只覆盖 `ReadTimeout`，原生复测虽再次得到手册 PDF 第 24 页正确答案与子代理卡片，但仍记录一次非读取类 `transport_timeout`；因此当前对幂等官方 Thread state GET 的任一 `httpx.TimeoutException` 最多做一次有界的新鲜重读，两次超时仍闭锁，非超时错误不重试。读取、连接超时和非超时错误的确定性注入测试已通过。扩展后的单次原生冷启动实测有 `connect_timeout`→同一请求新鲜官方 state GET 200→真实子代理成功→父代理再次回答 GB/T 50708-2012 并引用手册原始 PDF 第 24 页；只证明该样本恢复，不因此提升持久会话状态。

2026-09-13 fresh evidence：api-server full suite 为 `407 passed, 8 skipped`，Ruff、mypy
与 lock 通过；Desktop Jest 为 71 suites / 273 tests，TypeScript、全量 lint、受影响文件
Prettier、static build 及 knowledge Playwright 通过；Rust format/test/Clippy 通过。fake-provider

- disposable PostgreSQL 全管线 E2E 与真实 provider/store matrix 均通过，后者为
  `70 passed, 1 skipped`，唯一 skip 是产品 20 文件上限以外的 200-file vendor
  characterization。本机 DNS 对 MinerU CDN 返回 fake-IP；API Server 可显式使用无凭据 loopback
  HTTP proxy，或使用刚经权威 DNS 核验的公网 CDN 地址，同时继续校验 official hostname/SNI/TLS。
  真实 Tauri 已验证 native picker 取消/选择、冷启动恢复、38 block/19 chunk/21 point 发布、1001 页
  PDF 的 6-segment 确认门、文档/待确认文档/知识库删除与 Qdrant 清零。公开 URL 使用只针对合成
  验收域名的 Mihomo fake-IP 例外通过，SSRF gate 未放宽；该链发布 2 block/3 chunk/3 point，并在
  删除后核对 live point count 为零。全量 Desktop Prettier 还只因未改动的
  `apps/desktop/AGENTS.md` 与 `src/hooks/__tests__/use-api-server-lifecycle.test.tsx`
  失败，未改写这些文件。

## 统一插件当前边界（实现已进入源码；制品更新与实机验收未完成）

官方源码唯一 owner 为 [opendesign-plugins](https://github.com/XIAOYUGAN666/opendesign-plugins)，RFEM 与 Rhino 保持独立项目、环境、版本和密钥。主程序消费自包含签名制品；connector 不 import Agent／API，Agent 不 import connector，安装后的应用不依赖两个源码 checkout 的互相路径。

用户已最终批准 RFEM 0.1.1、Rhino 0.1.15、市场序号 1。两 Stable Release 采用原获批字节公开；正式 `published/` 视图与签名市场绑定一致，匿名下载、生产 Host 验签、正式来源刷新及离线缓存重开已复验。未发布开发源码不改变 Stable；后续版本仍需最终发布确认。

2026-10-29 的 Tauri MCP 源码应用检查显示：本机 RFEM 进程存在，但 debug Host 读取到的已安装记录 RFEM 0.1.1 不支持统一 startup v3；点击“重新连接”后 Host 明确返回“当前插件不支持此操作”。本次没有调用 RFEM Service API。Rhino 源码 manifest 为 0.1.17，但同一 debug Host 的已安装记录是 0.1.15；点击“重新连接”同样被 Host 以旧协议拒绝，且检查时没有 Rhino 进程，因此 Rhino 实机连接与重连未验收。两个插件的新统一源码尚未构建为签名 Stable 制品或安装；上述交互证明了按钮与 Host 错误路径，不代表任一工程软件已连接。

当前通用 UI／Host 支持安装默认开启、配置、凭据状态、逐工具权限、更新和卸载。真实默认 Host 复验中，RFEM 安装完成、首次密码框为空并选择稍后设置，状态为缺 Key，8 项预览可见，工程调用不可用；Rhino 0.1.15 安装与 Yak 处理完成，软件未运行时如实等待激活，70 项预览可见。密钥保存在 Credential Manager，保存与真实只读认证分别结算；认证失败、软件不可用和 API 授权／额度限制不得混报。

新逻辑 Run 的冻结配置、审批恢复、跨 Thread 资源保留、当前 Stop／Respond／结束任务及维护互斥已接入官方 LangGraph／Deep Agents、MCPAdapter 和唯一 assistant-ui Runtime。源码证据：[Agent plugin runtime](../apps/backend/agent-server/app/agent/plugin_runtime/)、[Host manager](../apps/desktop/src-tauri/src/plugins/manager.rs)、[通用详情](../apps/desktop/src/components/plugins/plugins/plugin-detail.tsx)。安全回归位于 [Host 事务与安装测试](../apps/desktop/src-tauri/src/plugins/manager_installed_tests.rs)、[Run 测试](../apps/backend/agent-server/tests/integration/test_plugin_graph_factory.py)和[插件前端测试](../apps/desktop/src/components/plugins/__tests__/)。

指定 RFEM `6.14.0013.249`、Rhino 8 `8.26.25349.19001` 已在新链路完成工程验收。RFEM 实际建模、计算与结果后条件已经核实；Rhino 实际工具与工程对象／图层后条件已经核实。Rhino 三个高风险泛执行入口仍默认禁用。T35 本身未新增工程调用，制品／UI 安装复验不能充作另一轮真实工程测试；详细软件证据继续保留在既有验收记录。

T35 修复后 Rust 529 通过／31 忽略、Clippy、前端 602 项 Jest、类型及静态构建通过；完整浏览器重跑有 1 项无关任务历史定位失败／1 专用 fixture 跳过，全量格式仍有既有失败，均未记为通过。T36 已移除主仓库 Provider 旧源码、固定注册及旧控制入口；独立审查发现的外部凭据删除后状态失真已修复，新增三项测试分别先失败后通过。最新完整 Agent 1296 passed／54 skipped、Desktop Jest 602 passed、Rust 499 passed／31 ignored；Clippy、类型、静态构建及当前契约检查通过。完整 Playwright 为 58 passed／1 skipped／1 无关 Todo 历史定位失败，全仓格式仍有 220 个既有文件失败。2026-10-21 用户精确删除已核实无当前安全引用的10份旧schema2终结UI日志后，默认Host冷启动通过，API／Agent ready；安装revision8与RFEM0.1.1／Rhino0.1.15保持不变，缺Key／待激活如实展示，Agent工具预览8／70及空活动引用读回成功，测试应用正常关闭。本轮没有工程调用或付费认证，启动同步完整性校验约3分钟。T36在批准的开发范围内完成；既有完整浏览器／格式失败仍为检查限制，不声明全仓全绿。工程 journal、unknown 证据、Thread／checkpoint、独立 Skills 和工程模型不因退役而删除。

2026-10-21 后续修复：Todo 新建会话的服务端创建时间未水合时保留官方 Runtime 新项优先顺序，避免超过20项时被时间0排序挤出预览；新增回归先失败后通过，完整浏览器59通过／1专用fixture跳过，Jest603通过，类型与静态构建通过。Prettier配置改为可自动识别的 `.prettierrc.json`，保留平台换行和Markdown人工断行，修复8处排版后全量格式检查通过；原有用户修改未格式化。Host原有生命周期已接入jitter和滚动十分钟最多五次崩溃重建，晚退出／首次身份绑定竞争均由负例覆盖；冻结源码完整Rust508通过／31忽略／0失败，Clippy、fmt、cargo check通过，未新增调度器。以上确定性测试与浏览器结果不替代新的实机恢复证明。现有检查命令见[测试](development/testing.md)，边界见[插件架构](architecture/plugin-delivery.md)。

## Phase 6 当前边界（已实现并接通）

当前代码已接通严格的 `approval_required` 投影、`deny | once | thread` response
校验、同进程重复提交保护和冻结离线 session 精确重连。Frontend 使用既有单一 runtime
的官方 interrupt/respond hooks，在待审批时替换 Composer 交互区；不保存授权状态。
protocol-v2 `input.respond` 本身没有 durability 参数，Agent-owned auth-first boundary 在
核验当前 interrupt/identity 后把 approval resume 转为官方 runs contract，并固定
`durability="sync"`。`useStreamRuntime` 的 bearer headers 按 token memoize，避免 Ready
rerender 重建 StreamController 而丢失已 hydrate 的 checkpoint presentation。

2026-09-13 的真实 Tauri follow-up 使用 debug-only、严格校验的临时 Agent state seam，
未读写仓库 `.langgraph_api`；Ask deny/once/thread、受控关闭/重启后的 pending card 与
transcript hydration、generation 1 精确 reconnect、服务端 Thread grant、第二个相同 action
自动允许以及同 tick 重复点击单提交均通过。最终 Agent full suite 为
`488 passed, 40 skipped`，Desktop/Tauri owner gates 通过，测试容器、数据库、临时目录、
child 与端口均清零。Phase 6 于 2026-09-14 按受控生命周期边界完成。任意硬杀、断电或
主机崩溃时，本地开发 in-memory runtime 依赖十秒后台 file flush 与 graceful shutdown，
不能保证终止前最后一次 checkpoint 已落盘；Store-seam 与受控重启证据不能替代该 crash
guarantee。该保证属于后续 production-persistence 范围，需要 PostgreSQL-backed、
production-like Agent Server persistence/lifecycle 与独立验收，不再阻塞 Phase 6。
下方 Phase 3–5 的历史验收记录不构成 Phase 6 完成证据；最新范围与缺口见
[Phase 6 执行记录](superpowers/plans/2026-09-12-project-approval-presentation-durable-resume-phase-6.md#phase-6-execution-outcome)。

## Assistant 工具活动展示当前边界（已实现，确定性接通）

2026-09-14 当前代码由 Agent Server middleware checkpoint 每 turn 的 v1 activity，并通过官方 `ui` reducer、LangGraph SDK 和唯一 `useStreamRuntime` 投影到 assistant-ui。Frontend 保留原 part 顺序：一个 Timeline 只收纳匹配工具，最终答案在外；消息内 Thinking 状态处于内容与 action bar 之间，审批操作仍仅来自独立 Approval Card。严格 parser 对未知数据 fail open，只读 fallback 不包含 approval/resume action，取消或不确定边界不显示伪造完成耗时。

2026-09-14 确定性直接证据为 Agent Server full pytest `514 passed, 41 skipped, 1 warning`、Desktop Jest `81 suites / 332 tests`、typecheck、lint、static build、approval compatibility `6 passed`、标准 Playwright `30/30` 和 browser-mode Playwright `18/18`。2026-09-15 在真实 Tauri WebView 和已启动的持久 PostgreSQL 中，受限 `write_todos` 工具轮的 checkpoint 有 completed activity 与稳定 UI boundary，折叠 Timeline 外保留最终答案，展开后工具出现一次；同一测试对话的风险命令暂停在独立 Approval Card，工具行无审批按钮，`允许一次` 后完成并写入第二个 boundary。历史轮原先因只读取最新 state 退回默认分组，已由测试先失败、修复后通过，实机重载复验两轮各有一个 Timeline 与固定服务端耗时。首次 `允许一次` 曾返回 422 并显示提交失败；重开对话后的单次重试返回 200，因此不能宣称无间歇失败。拒绝、完整实时 loader/live-region 矩阵、任意硬杀 persistence 和外部 Provider 活动仍未验收，不能由 browser fixture 或这次局部实测代替。

## 当前 Frontend 基线

Desktop Frontend 使用 Next.js App Router static export、Jest 和 Playwright。`src/app/layout.tsx` 是唯一 Root Layout；`(chat)/layout.tsx` 用 `children` 和 `@sidepanel` 组合主对话/只读子会话；全局产品组件位于 `src/components/MyAssistant.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`，route 叶子位于 `src/components/chat`，官方 registry source 位于 `src/components/ui` 和 `src/components/assistant-ui/elements`。`src/app/layout.tsx` 直接定义 Noto Sans SC Variable 与 Geist Mono Variable，并应用其 CSS variables；Tailwind CSS v4 提供 `font-sans`、`font-heading`、`font-mono`。`out/index.html`、`out/_next/` 与本地字体只有在实际 `next build` 后才构成产品 self-host 证据。

`next-themes` 是主题状态 owner。`MyAssistant.tsx` 统一组合一个 `useStreamRuntime → AssistantRuntimeProvider`，并在其中维护 Composer 的静态 model/reasoning 选择；Root Layout 使用其中的 `MyAssistantProvider` 覆盖侧边栏与 route content，对话页将该选择传给官方 Thread。Agent Server 的正常启动在 Tauri `Builder::setup` 发生，React 只观察 lifecycle 并提交显式 retry。`pnpm run dev:browser` 是独立的开发态浏览器路径：它只在已运行的固定 loopback Agent Server 通过 `/ok` 和 SDK assistant query 后创建同一个 runtime，不会调用 Tauri IPC 或接管进程。Permission selector 现在消费同一 authority snapshot，Full Access 通过可取消、presentation-only warning 后显示持久高风险视觉；它不把 profile、revision 或 generation 写入 `runConfig`/浏览器存储。Figma 不作为当前实现或验收事实源。

## Phase 1 Workspace Business vertical slice

`apps/backend/api-server` 现在是独立的 Python 3.12/uv/FastAPI/Alembic deployable unit。它在 operator-managed PostgreSQL 18 上实现 managed Workspace 的 create/list/detail/rename/sort/archive，Tauri-only WorkspaceFolderIntent 的短 TTL、单次消费与跨 principal 隔离，以及 linked Workspace create/relink、不可用 managed Workspace 的恢复迁移、binding version、失联/恢复状态和 Agent runtime-binding validation。Workspace sync owner 提供 immutable base snapshot、按 Workspace/Thread/binding 唯一的 `WorkspaceTask` 与私有 overlay、Thread 内 active run lease、staged WorkspaceChangeSet、conflict export/abandon 与 durable apply journal/recovery；不同 Thread 的更改可并行准备，本机 apply 按触及路径基础 hash 冲突检查。snapshot/changeset bytes 只通过有界 raw-byte route 往返。canonical root、selected raw path 和 private blob root 不进入公开 API、OpenAPI、IPC DTO、普通日志或 Agent Server。

Tauri 在 setup 中先启动 API child，经精确 loopback readiness 成功后把受限 API URL/agent principal 注入 Agent child；Agent ready 后，Tauri 以独立 memory-only runtime principal 调用固定 reconcile route，失败即不发布 ready。API data directory、`DATABASE_URL` 与原始 Workspace path 不跨到 Agent/WebView。`pick_workspace_folder` 仍是仅 Rust 侧调用原生 picker 的窄 command，WebView 只能收到安全 intent summary。

## Phase 2 Frontend UX 与 Workspace-bound Thread

Phase 2 已完成实现主线：Desktop 通过 public API catalog 选择 Workspace，初始空 Thread 的白色 Composer 下方显示低强调的 `WorkspacePreflightBar`，它只保留项目选择、类型和紧凑恢复操作；对话开始后不再显示项目选择器。managed/linked create 与 relink 由 `components/chat/workspace-*` 组合，Thread adapter 创建/重试时写入并验证不可变 `workspace_id`/`workspace_binding_version`。Workspace picker 使用 Base UI Combobox，只有“新建项目”入口；它保持 catalog 原顺序，选中项只在原位高亮，项目多时列表可滚动，且不会定时关闭。创建 dialog 在提交前以零或一个 folder intent 决定默认位置的 managed create 或 linked create，managed create 需要项目名称，linked create 使用所选文件夹的安全 display name 且不再要求重复输入名称，整个流程不支持多文件夹。New 会将 draft selection 重置为空；inactive、unavailable、stale 或 busy 状态以可访问的中文原因禁用 Send。sidebar 仍投影同一个 assistant-ui Thread store，不创建第二个 history/cache/runtime。

Agent Server 由 Auth hook 强制 Workspace-bound Thread 和 runtime binding；Workspace/binding/profile admission 后，普通回复不等待 E2B。首次工作区工具调用才打开该 Thread 的 task/lease、连接 thread-keyed E2B generation 并同步 Thread overlay。Thread task 提交由 api-server 按逐路径 hash 冲突检查。readiness 只反映当前 Thread 的 binding、busy、冲突或 apply recovery，不将另一 Thread 的内部 E2B 状态泄露到 UI。Tauri 每个 app lifetime 只在受控环境保存五类 memory-only token：API public、Tauri internal、API agent、Agent UI 和 Agent runtime；只有 API public 与 Agent UI token 可通过受控 connection DTO 到达 WebView，token 值和 raw workspace path 不进入文档、日志或 UI。

## Phase 3 有界 Workspace 同步与离线 E2B（旧实现基线）

以下是 2026-09-11 Tauri 验收时的 Phase 3 行为记录，当前生命周期已由 [ADR 0015](architecture/adr/0015-use-thread-scoped-execution-environments.md) 修订。旧验收使用有界 offline E2B run 和 API-owned ChangeSet apply，不证明现在的多 Thread overlay、background retention 或最新 migration。

2026-09-11 的 real Tauri run 在一次人工 native picker 之后由 debug MCP bridge 完成交互，两次有界运行分别将测试文件从 `41\n` 写为 `42\n`、再写为 `43\n`，`workspace_revision` 从 1 递增到 3；详见 [验收清单](../apps/desktop/tests/e2e/workspace-execution-tauri-checklist.md)。

## 对话级执行环境与自动生命周期（部分实现）

Agent Server 在 LangGraph admission 阶段校验 Workspace/binding/profile，使用预构造的 Deep Agents backend instance；只有首次访问 Workspace 目录的文件或 shell tool 才创建 Thread task、snapshot 和 lease，本地 `/skills`、`/memories` 等挂载读取直接走 CompositeBackend。E2B mapping 以 Workspace、Thread、binding、profile/network posture 与 Template fingerprint 约束。同一 Thread 后续轮次可复用匹配的实例；不同 Thread 不共享活实例。已配置 E2B Template 时只共享预装环境，不含 Workspace 文件或秘密；未配置时使用 SDK 默认环境。

api-server 将本机 Workspace 保持为事实源，并以 Thread overlay 保存未提交改动。Agent 先将变更封存到 API，再由短期写锁、逐路径 hash、ChangeSet 和 apply journal 写回。LangGraph checkpoint 只保留 approval draft 引用和动作身份；后台 reconciler 只回收已安全结算的精确 generation。Frontend 按选中 Thread 读取 actionable 状态，不呈现远端环境清理、关闭或恢复入口。

前轮 Agent full pytest 为 `632 passed, 44 skipped, 1 warning`；API full pytest 为 `435 passed, 87 skipped, 1 warning`；Desktop full Jest 为 `88 suites / 404 tests passed`，typecheck 与 static build 通过。Workspace execution/preflight 的 3 个 Playwright case 通过；Desktop 全量 Playwright 为 `21/31`，10 个失败位于 approval、assistant-ui、permission profile、plugin progress 与 tool timeline 流程。全量 lint 在当时工作树的 assistant-ui/session-timeline 路径报告 14 个错误；全量 format check 有 11 个文件未通过，Thread lifecycle 变更文件的定向 lint/format 检查通过。Agent focused control/recovery 为 `11 passed, 15 skipped`。本次回归修复让本地挂载读取不启动 E2B；缺少有效 `TASK_SANDBOX_RETENTION_POLICY_JSON` 时，E2B 仍可创建，但不设置额外空闲宽限期或应用侧并发上限，后台在安全结算后的下一轮调和回收。Agent focused suite 为 `562 passed, 1 warning`；full pytest 为 `633 passed, 44 skipped, 7 failed, 1 warning`，7 个失败均因当前运行中 Agent 持有默认状态目录锁，改用独立测试状态目录后同组 `7 passed, 1 warning`。该轮未运行 live E2B，真实 PostgreSQL migration/并发提交/硬杀、Tauri WebView 和 production persistence 仍未验收；该能力保持部分实现。

2026-09-24 的后续修复与真实 E2B 验收：联网 Thread task 经当前 session/lifecycle 创建、执行命令后正常完成，即使上层传入 keep-alive 也 kill-confirm；无保留策略时，旧版 `cleanup_required` generation 通过身份核对后回收。离线/联网创建姿态、离线 DNS 禁止、在线 HTTPS、secret 不注入与在线 kill-confirm 另通过现有 live E2B 测试。三条 live 测试均通过，专属 marker 查询无残留。Agent full suite 在独立状态目录为 `644 passed, 46 skipped, 1 warning`；focused suite 首轮 `565 passed, 1 failed`，唯一失败的 Windows 0.2 秒子进程启动竞态单独复跑及全量复跑均通过。测试 API、内存 Store 和测试同步器不能证明真实 PostgreSQL、profile transition、native Tauri 或 production persistence。

2026-09-27 已退役沙箱 schema-v1/v2 兼容 model、读取、回收及旧状态别名；运行时仅接受当前 v3 mapping。审批恢复仅接受当前 v2 冻结上下文及 Task draft/惰性路径，旧驻留实例恢复分支已移除。约束由 [sandbox repository tests](../apps/backend/agent-server/tests/agent/test_workspace_sandbox_repository.py) 和 [approval resume tests](../apps/backend/agent-server/tests/agent/test_workspace_approval_resume.py) 验证。该轮清退时仍采用全局清理/admission；后续已由本页开头的默认策略与官方 HITL 线路替代。 本次最新 Agent focused contract 为 `559 passed`；清退期间 full suite 为 `645 passed, 46 skipped, 3 failed, 4 errors`，失败和错误输出指向测试辅助程序的 Windows 进程树查询 5 秒超时，全量门槛未通过。当前开发环境已清退 10 条 v2 mapping，两个无 ChangeSet/Task 的中断租约经 API service 终止，对应 10 个远端 ID 均确认不存在。重启后的真实 Tauri 完成 `auto_review → full_access → auto_review`，最后 revision 69、transition ready；这只验证无活动任务时的权限切换，不证明工具审批、远端执行或生产持久恢复的完整闭环。

## Phase 5 Full Access 与 online E2B

Agent Server 以 profile/revision 冻结的 admission context 决定网络姿态：Ask/Auto 固定
`allow_internet_access=false`，Full Access 固定 `allow_internet_access=true`。当前 schema-v3
reservation/correlation 与 Workspace、Thread、binding、generation、network mode、profile revision
及 Template fingerprint 匹配。默认 profile 通过版本比较更新，不触发全局资源清理；
已开始的 run 和待审批动作保留冻结权限。online generation 在所属 run 结束、异常、取消、
unexpected interrupt 与 startup reconcile 后 kill-confirm，不进入 idle/approval retention。
Full→Ask 只改变新 run 的默认网络姿态，不表示正在运行的联网操作已被撤销。
Full Access 仍受 hard deny、normalization、action-bound permit、execution-attempt claim 和
Workspace scope 约束。

2026-09-12 的 live E2B 与 Tauri WebView 证据覆盖旧 schema-v2 Workspace-keyed lifecycle，不能
替代当前 schema-v3 Thread-keyed 验收。由于尚无经真实运行测量的
`TASK_SANDBOX_RETENTION_POLICY_JSON`，当前不启用额外空闲宽限期或应用侧并发上限；本轮只验证确定性路径。Frontend
不接收 sandbox id、credential 或 raw path。Windows host execution、通用 MCP/RFEM production
execution 与 installer 不由上述 E2B 证据证明。旧验收命令见[测试](development/testing.md)与
[Phase 5 checklist](../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md)。

## 验证限制

2026-09-09 Phase 0B 兼容性闭环为 **GO**。后端精确锁定行保持 `langgraph-cli 0.4.31` / `langgraph-api 0.10.0` / `langgraph-runtime-inmem 0.30.0`；`uv lock --check`、focused Agent Server 回归（52 通过）和完整非 live 回归（289 通过、9 跳过）均通过。公开 JS SDK 的原始 Thread 协议测试在该行一直通过（2 case），因此没有把未被因果证明的 `0.13.4` / `0.33.4` 写入 lock。

Gate 10 的真实失败位于旧前端行 `@langchain/react 1.0.26` / `@langchain/langgraph-sdk 1.9.25` 的 submit/hydration 与快速 interrupt replay 竞态。RED 复测为原始协议 2 通过、assistant-ui hook 4 失败；精确锁定上游已修复的 `@langchain/react 1.0.32` / `@langchain/langgraph-sdk 1.9.31` 后，同一 `pnpm run test:compatibility:approval` 为 6 通过（exit 0）。`@assistant-ui/react-langchain 0.0.28`、生产 `MyAssistant.tsx`、单一 runtime owner 和审批 UI 均未修改。

Gate 8 已转为 `PASS`：2026-09-09 UTC 的已认证 dashboard 证据记录 Hobby/Free、hosted compute 可用、最大 session length 1 小时和最大并发 20；E2B opt-in core probe 为 3 通过、2 deselected，network update 诊断为 1 通过，两个显式 offline sandbox 接受 `timeout=300`。Dashboard 没有单列 pause entitlement，因此使用 `REQUIRE_E2B_BETA_PAUSE=1` 严格复测并取得 1 通过（未跳过）；随后按 `owner=phase0-compatibility` 确认无 running/paused 资源。

| Gate | 最终结果 | 主要证据                                                                                      |
| ---- | -------- | --------------------------------------------------------------------------------------------- |
| 1    | PASS     | exact dependency contract、`uv lock --check`、import/signature 与完整 pytest                  |
| 2    | PASS     | graph factory execution/introspection access-context 与 teardown integration                  |
| 3    | PASS     | public Store/custom `http.app`、auth bypass rejection 与 single-writer/admission tests        |
| 4    | PASS     | public Thread metadata create/read/update integration                                         |
| 5    | PASS     | AsyncE2BSandbox file transfer、partial failure、cancel/timeout tests 与 live file plane       |
| 6    | PASS     | E2B create/connect/is_running/kill、generation recovery 与严格 pause probe                    |
| 7    | PASS     | explicit offline/online creation、network diagnostic、rotation 与 cleanup                     |
| 8    | PASS     | dated authenticated account limits、two-concurrent timeout probe 与 zero residue              |
| 9    | PASS     | conditional HITL、durable grant checkpoint、restart、tamper/replay 与 zero-execution failures |
| 10   | PASS     | public protocol 2 case + assistant-ui hook 4 case，合计 6 passed                              |

Desktop `typecheck`、Jest（26 suites / 102 tests）、focused ESLint、全量 Prettier、static build、browser-development Playwright 和 Gate 10 通过；广泛 `lint` 仅保留既有 `MyAssistant.tsx:192` hook 规则错误，`test:e2e` 为 11 通过、2 个既有失败（model-selector 重复文本、缺少用户提供的 public 资源）。测试结束后 3000、3001、8123 无监听。Phase 0B GO 已接受 ADR 0003–0006，并只授权另写 Phase 1 business vertical-slice plan；上述结果不构成生产 E2B、Workspace / WorkspaceBinding、全局权限配置或审批 UI 已实现的证据。

2026-09-11 Phase 3 fresh evidence：所有自动化均在隔离测试资源上执行，未迁移或写入 operator 的正式 `opendesign` database。API full suite 为 `111 passed, 2 skipped`，Ruff（`src tests`）、mypy（42 source files）和 `uv lock --check` 通过；Agent full suite 为 `378 passed, 27 skipped`，另一次显式 billable offline E2B smoke 为 `1 passed in 55.06s` 并验证 owner 零残留。Tauri fmt、Clippy、test（library `28 passed, 1 ignored`，所有 integration target 通过）和 check 通过。Desktop typecheck、Jest（44 suites / 186 tests）、全量 lint/format、static build、标准 Playwright（15 passed）和 browser-mode Playwright（4 passed）通过，构建产物未包含 fixture marker 或 runtime/credential 名称。

同日 real Tauri development acceptance 使用独立 PostgreSQL 18.6 容器/数据库、Tauri app-local private data dir、真实 API/Agent child、真实 model 与 offline E2B。一次人工 Windows native picker 选择带 owner marker 的 OS 临时目录后，MCP bridge 完成 Workspace/Thread 选择和两次发送；本机精确 bytes/hash、revision `1 → 2 → 3`、两个 completed lease/两个 applied ChangeSet、空/非空 Workspace footer 条件及零远程资源均已核对。三次实现诊断 run 留下的 aborted lease 仅存在于随后删除的隔离验收数据库；成功清理后 private data dir 中无 `workspace-sync` 测试残留。完整命令、匿名测试 ID、安全 hash、人工边界与清理结果记录在 [Phase 3 real Tauri checklist](../apps/desktop/tests/e2e/workspace-execution-tauri-checklist.md)。这些证据不实现 Phase 4–6 的 permission profile、Approval Card、online generation、MCP/RFEM execution、production packaging 或 installer。

2026-09-11 Phase 4 fresh evidence：Ask/Auto application-global profile、冻结 admission/effective context、normalizer/policy、checkpointed permit、execution-attempt claim、Thread grant 和 reviewer terminal result 已接通；Tauri 仅无状态代理三个固定 profile command，Desktop 只呈现同一 authority mirror。Agent full pytest 为 `393 passed, 29 skipped`；隔离 PostgreSQL API full 为 `111 passed, 2 skipped`，Ruff format/check、mypy（42 source files）和 `uv lock --check` 通过；Tauri fmt/Clippy/test（`33 passed, 1 ignored`）/check、Desktop typecheck/Jest（`48 suites / 199 tests`）/lint/format/static build、标准 Playwright（`15 passed`）、browser-mode Playwright（`4 passed`）与 compatibility（`6 passed`）通过。真实 reviewer 为 `1 passed`，真实 offline E2B permission + Workspace execution 为 `2 passed`；所有 test-owned E2B、database role/database 与 app-private temp data dir 均已清零。真实 Tauri WebView/MCP 证明 Ask revision 1、Ask→Auto→Ask、stale conflict、Auto complete restart persistence 与 disabled Full Access；详见 [Phase 4 checklist](../apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md)。Approval Card/user resume 仍未实现（Phase 6）；online generation/Full Access transition 仍未实现（Phase 5）；MCP/RFEM production execution 仍未实现。api-server 与 Phase 3 offline Workspace owner 未改变。

2026-09-12 Phase 5 fresh evidence：Agent full pytest 为 `422 passed, 30 skipped`；显式 live offline/online E2B 与 permission gate 为 `3 passed`，独立 live reviewer 为 `1 passed`。隔离 PostgreSQL API 回归为 `111 passed, 2 skipped, 2 warnings`，Ruff format/check、mypy 与 `uv lock --check` 通过；Tauri fmt/Clippy/test（`33 passed, 1 ignored`）/check 通过。Desktop typecheck、Jest（`50 suites / 206 tests`）、全量 lint、production build、标准 Playwright（`16 passed`）、browser-mode Playwright（`5 passed`）和 approval compatibility（`6 passed`）通过。真实 Tauri WebView 已验证 Full warning/Cancel 零 mutation、确认后风险视觉、Workspace+HTTPS 在线 E2B、正常 eager-kill、同一 Workspace 的第二次 generation、restart persistence 与 Full→Ask；匿名验收记录见 [Phase 5 checklist](../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md)。真实 busy transition 未强制（无 production-safe lease hook），由 deterministic integration tests 覆盖；完整 `pnpm run format:check` 仍只因未改动的 `apps/desktop/AGENTS.md` 失败，受影响源码/测试/清单均已单独通过 Prettier。Approval Card/user resume、MCP/RFEM production execution、host execution、installer 与 Windows production packaging 仍缺失；api-server ownership/schema 未改变。

2026-09-09 Phase 1 fresh evidence：`alembic upgrade head/current` 在 operator-managed PostgreSQL 18 得到 `0002_workspace_unavailable (head)`；API unit `39 passed`、integration `10 passed`、full `49 passed`（两条第三方弃用 warning），Ruff、mypy（36 source files）和 `uv lock --check` 通过。Tauri `cargo fmt --check`、Clippy、`cargo test`（18 passed、1 ignored）和 `cargo check` 通过；显式 live smoke 使用 Tauri production launcher、临时 app-data、真实 PostgreSQL 和内部 intent client 为 `1 passed`，并在退出后未发现该测试拥有的 Python/Uvicorn child。`pnpm tauri build --no-bundle` 生成 `OpenDesign.exe`；Desktop typecheck、Jest（26 suites / 102 tests）、Prettier 与 browser E2E（1 passed）通过，普通 E2E 仍是 11 passed / 2 known failures（model selector duplicate text、missing user public resource）。全量 `pnpm run lint` 连续两分钟无输出后仅中断本轮任务进程，未取得可报告的 lint 结论。Agent Server focused 为 `254 passed`，full 为 `289 passed, 9 skipped`。这不证明 production PostgreSQL delivery、installer、真实 WebView picker、真实 model、snapshot/E2B run、全局 permission profile 或 Approval Card；Phase 2 仍需单独计划。

2026-09-10 Phase 2 fresh evidence：当前变更已移除完成后不再需要的一次性 Thread Workspace 迁移 runtime、principal、状态轮询、sidebar 状态及其目录。Desktop `typecheck`、static build、全量 Jest（41 suites / 156 tests）、受影响文件 ESLint/Prettier 通过；全量 ESLint 两分多钟无输出后中断，未取得结论。Agent full 为 `296 passed, 11 skipped`；API full 为 `44 passed, 10 skipped`，其中 PostgreSQL integration 因未提供本轮 shell-only maintenance URL 而跳过；Tauri fmt、Clippy、test（library `24 passed, 1 ignored`，integration targets 通过）和 check 均通过。真实浏览器在 1376 × 872 下验证 Workspace Combobox 等待 3 秒仍保持展开、7 项列表可滚动、选中第 4 项后仍位于第 4 项、Escape 正常关闭且无页面错误。native picker secrecy、完整 create/link/relink 持久化、直接 forged run 与真实 send 仍未在本轮验证，因此 Gate 12 不宣称全量 `GO`。

2026-09-10 Tauri MCP bridge smoke：debug `OpenDesign` 通过 `127.0.0.1:9223` 连接已配置的 `@hypothesi/tauri-mcp-server`，应用回报 plugin `0.13.0`；bridge 成功读取 backend state、main window 和 WebView accessibility snapshot。smoke 后已停止 Tauri/MCP session，3000、2024、9223 无残留监听；这只证明开发态 bridge wiring，不证明完整产品 WebView 交互或 release capability。

2026-09-10 Workspace UX follow-up fresh evidence：同一 debug Tauri WebView 已通过 MCP 验证各 Workspace folder 可独立展开/关闭；Workspace picker 在 `focus-out` 后保持打开、在 outside press 后关闭，且操作区只显示“新建项目”。创建 dialog 显示项目名称与单一 folder selector；真实 Windows folder picker 已打开并按精确窗口 handle 取消，取消后 dialog 恢复可用，未选择 folder intent、未创建 Workspace。Desktop `typecheck`、全量 Jest（42 suites / 159 tests）和受影响文件的 Prettier 通过；`pnpm run lint` 及受影响文件的 ESLint 均持续无输出且高 CPU，已只中断本轮检查进程，未取得 lint 结论。真实选择 folder、create/relink 持久化、New 和有效 Workspace send 仍未在本轮写入性 Tauri 验证，因此 Gate 12 仍为部分 `UNVERIFIED`。

2026-09-10 Composer/linked Workspace follow-up fresh evidence：完成后续 Jest（42 suites / 159 tests）、`pnpm run typecheck` 与受影响文件 Prettier 检查；Tauri MCP bridge 连接 debug OpenDesign 后，accessibility snapshot、DOM 结构和截图确认初始空 Thread 的 `WorkspacePreflightBar` 是白色 Composer 下方的独立、低强调承托层，背景无边框、无阴影，非操作性 gate 不再输出可见文字。选择已有 linked Workspace `新建文件夹` 后，项目栏显示项目名和“本地关联”；对话开始后不再显示该 footer。全量 `pnpm run format:check` 仅因未改动的 `src/AGENTS.md` 报格式问题，受影响文件 Prettier 通过。该结果确认当前 UI 位置和 linked selection 展示，不等于 Gate 12 全量 `GO`；native picker secrecy、完整 create/link/relink 持久化、重启幂等、直接 forged run 和真实 send 仍待验证。

2026-09-14 Phase 0–6 final audit：Phase 2 的上述 point-in-time `UNVERIFIED` 由后续 [Phase 3 real Tauri checklist](../apps/desktop/tests/e2e/workspace-execution-tauri-checklist.md) 中的真实 native picker、linked create/select、empty/nonempty preflight 和两次 Workspace-bound send 关闭；已完成并退役的 one-shot startup migration 没有当前进程可供重启实测，因此按 owner tests 与验收对象退役关闭，不倒推为后续实机观察。Phase 5 的 live offline+online E2B、kill-confirm、持久 Full Access 视觉和零残留已在 2026-09-12 实机记录，真实 busy transition 按原计划保留 deterministic integration evidence，不增加 production bypass。当前最终非 live 回归：Agent Server `490 passed, 41 skipped, 1 warning`；disposable-PostgreSQL api-server `407 passed, 8 skipped, 2 warnings`；Desktop typecheck、Jest `71 suites / 276 tests`、lint、static build、standard Playwright `27/27`、browser-mode `15/15`、approval compatibility `6/6`；Tauri fmt/Clippy/test/check。Phase 0/0B–6 因此在原 Spec 的开发环境范围内全部完成；production release readiness、任意硬杀 durability 和 Spec 外能力继续单独判断。

2026-09-06 开发基线验证：Desktop `typecheck`、全量 Jest（22 suites / 87 tests）、`lint`、`format:check` 和 Next static build 通过；production `out/` 不包含 `http://127.0.0.1:2024`。独立 browser-mode Playwright 通过，验证真实 browser lifecycle client 与 deterministic LangGraph fixture 的历史加载、Composer 和流式回复。标准 `pnpm run test:e2e` 的 5 条 Chat/Typography 用例通过；仅 `apps/desktop/public/` 没有用户提供的真实资源这一既有门禁失败。主 Agent Server CORS 真实预检允许 `http://localhost:3000`，并拒绝 `https://example.com` 与 `Origin: null`；Agent Server focused pytest 为 224 通过，完整 pytest 为 240 通过、4 跳过。真实双终端 `dev:browser` smoke 已加载实际历史并显示可用 Composer，真实 `pnpm run tauri dev` smoke 启动 `desktop.exe` 与 Tauri 管理的 Agent Server，`/ok` 返回 200；两次 smoke 停止后无残留监听。真实 model 消息、完整 Tauri WebView 对话、RFEM instance 和 production installer 未在本轮验证。文档检查与最终 `git diff --check` 在本轮收尾时执行。

2026-09-07 Todo 接入验证：Desktop `typecheck`、全量 Jest（26 suites / 102 tests）、`format:check` 和 Next static build 通过；Agent Server focused pytest 为 225 通过，完整 pytest 为 241 通过、4 跳过，包含 Todo 工具与进程重启后的 checkpoint 恢复。4 条 Todo Playwright 通过，覆盖状态流、悬停/点击/键盘、会话切换、刷新、取消/失败、定位、窄窗口和长列表滚动。

为保留用户正在运行的 3000 服务，Playwright 在忽略目录中的源码副本与 3100/8123 独立服务运行；测试副本仅调整开发 asset origin、Turbopack root 和 Tailwind 扫描 base。全量 13 条用例为 10 通过、3 失败：模型选择用例的精确文本断言、缺少真实 public 资源，以及 Typography 固定要求 3000 origin；使用任务开始时的 Thread 源码复测，模型选择断言同样失败。默认 `lint` 的依赖图预计算长时间未结束，使用官方性能选项 `--rule 'import/no-cycle: [error, {ignoreExternal: true, disableScc: true}]'` 后，全量检查报告已有 `MyAssistant.tsx` 的 `react-hooks/set-state-in-effect` 错误；本次涉及文件的 focused ESLint 为 0 error、2 条官方 Thread 原有图片 alt warning。上述既有代码、门禁和仓库 lint 配置保留，真实 model 与 Tauri WebView Todo smoke 未验证。

详见 [当前架构](architecture/overview.md)、[开发环境](development/setup.md)、[测试](development/testing.md) 和 [Desktop 架构](../apps/desktop/docs/architecture.md)。

## 子智能体只读侧栏与知识返回协议

2026-11-01，子智能体会话与实际起止时间、complete/error/cancelled 展示事实由 Agent Server 写入官方 Store；Frontend 使用官方 discovery、scoped messages 和 ReadonlyThreadProvider，共享现有聊天 UI。记录按 Thread／logical run／原 AI 消息与 tool-call ID 关联；类型由 Python 导出，UI 只有绑定 Thread 的读取权限。进程重启恢复由 [实际 Server 重启测试](../apps/backend/agent-server/tests/integration/test_subagent_process_restart.py) 覆盖；本地 dev Store 的周期落盘不等同于断电 fsync，真实 Tauri/生产数据库与付费 Provider 仍为独立验收。

当前源码已接入主标题栏唯一子智能体入口与右侧只读会话，主子共享聊天展示；旧主区任务托盘、嵌入历史及知识证据 JSON／Sources 发布消费链路已移除。原生 task 返回普通文字，检索权限、snapshot、预算与私有视觉隔离继续保留。执行格式更新为 `agent-chat-20261028`，历史数据不迁移；机器核验引用不再是当前能力。具体职责见 [Desktop 架构](../apps/desktop/docs/architecture.md) 与 [Agent 架构](../apps/backend/agent-server/docs/architecture.md)。本轮使用 focused pytest/Jest 和确定性浏览器 fixture 验证；未运行全量 suite，真实 Tauri、Windows 缩放矩阵与付费模型验收未执行。

## DeepSeek 内置联网工具

2026-11-07：已实现、部分验证。独立 Search/Fetch、冻结联网意图、现有三档审批和 typed 来源/正文 UI 已接通。确定性本地官方 HTTP/SDK 矩阵、浏览器来源/审批/取消审计及相关界面回归通过。标准 Playwright 全量为 145 passed / 3 failed / 5 skipped，剩余为未改动的引用交互与 Toast 用例，不能声称全量通过。按用户最新要求，收尾仅执行相关测试：Agent 337 passed，Desktop 七套 72 passed；live 组件 3 skipped。此前 Agent 全量为 1575 passed / 69 skipped / 3 setup errors（测试进程树捕获），不算全量通过。真实计费 Provider 和 Windows Tauri 尚未验收；Docker 后续复验因接口不可用未启动。证据：[工具](../apps/backend/agent-server/app/agent/params/tools/web.py)、[真实链路测试](../apps/backend/agent-server/tests/integration/test_web_tools_roundtrip.py)、[UI](../apps/desktop/src/components/assistant-ui/elements/tool-ui/web-read-tool-ui.tsx)、[原生清单](../apps/desktop/tests/e2e/web-search-tauri-checklist.md)。
