# Changelog

## 2026-12-02 — Windows 本机权限

- 发送区提供「请求批准」「帮我批准」「完全访问」。前两档共享同一个 Windows MXC 沙箱，项目外写和联网按当前档位审批。完全访问使用当前 Windows 用户权限和显式工具规则。
- 应用随包交付本机执行器。授权直接用于本机文件和运行中的联网请求，执行结果由持久回执记录。退役 E2B 执行、同步、相关数据库结构和测试。
- 在当前 Windows 主机安装测试包，用 OpenDesign 的 GPT-6 Luna 完成人工批准和拒绝、自动审核、完全访问、实际文件写入和联网，并在刷新后读回文件。 [本机验证](../apps/desktop/tests/native/README.md)

## 2026-12-01 — 聊天主动提问

- 智能体可用等待式提问确认下一步，或在继续当前工作的同时发出异步问题。
- 问题卡支持选项、自填、跳过及收起。待答期间原输入区切为单行，权限、上下文用量和模型控件仅显示图标。聊天记录保留问答，工具行可展开查看调用详情。

## 2026-11-22 — 知识库入库和知识子智能体重构

- Business API 完成 MinerU 解析、格式分派、发布及库级编译。Qdrant 正文点同时支持 BM25、语义和混合检索，编译产物使用专用工具。
- 固定知识子智能体通过官方 SDK 取证并经原生 `task` 交付原文证据。知识库增加检索诊断和编译产物入口，主聊天显示同条任务状态，子会话沿用主聊天渲染并支持恢复。
- 已用三份指定资料验证真实入库、发布、检索诊断及原文跳转。测量范围和剩余验收项目见[测试](development/testing.md#知识库重构验收)。
- 补测 GPT-6 Luna 单题与联合取证。精简正文候选的位置数据，在精读时取得原文坐标，并让主任务直接使用已核验的桌面引用，减少重复查证。

## 2026-11-04 — ADS 设计基础与共享组件

- 新增互相关联的 Foundations、Components 和项目采用规范；冻结官方 token 与字体来源、逐项中文说明及许可，支持生成和漂移检查。
- 共享 shadcn/Base UI 控件消费同一基础，现有知识库、插件和 assistant-ui 通过公开样式入口接入；保留页面组成、运行与审批 owner。
- 统一通知宿主、状态角色和焦点；自动化与实际 Tauri 验证的范围和限制分别记录在[项目规范](../apps/desktop/docs/design-system.md#验证与当前缺口)及[原生清单](../apps/desktop/tests/e2e/official-assistant-ui-tauri-checklist.md#ads-设计系统接入的原生复核2026-11-04)。
- ApprovalCard 从官方 registry 重新导入，保留公开接口与焦点行为；ADS 样式通过共享 surface 和公开样式入口接入。审批只占 Composer 区域，移除额外结束／稍后／批量提交控制，运行错误归属对应工具或消息记录。
- 修复审批恢复时物理 lease 与逻辑 run 身份混用、checkpoint 上下文发布，以及封存草稿提交的来源验证；0011 仅增加可空 stage lease 外键，不猜测历史归属。边界与证据见 API／Agent 架构和对应回归测试。

## 2026-11-03 — 插件与技能统一目录

- 统一目录卡片、分类筛选、详情操作和骨架加载；复用 shadcn/Base UI、共享反馈与层级 token。
- 官方技能安装/更新使用可查询、可取消的 Host 操作；新安装默认停用，更新保留偏好，取消按事务发布与清理证据结算。
- 软件状态移至名称后，设置和重连归入菜单；API Key 留空保留旧值，工具权限 owner 与审批语义保持。验证范围及原生限制见[测试](development/testing.md#插件与技能统一目录)。

## 2026-11-02 — 知识库管理与分块修订

- 卡片目录、库文档表及保留主侧栏的完整原文/分块阅读，统一返回、计数筛选、格式图标、弹窗、批量操作和堆叠反馈。
- 七类分块按实际字段新增/编辑/启停/删除，通过不可变候选版本发布；增加文档管理、安全资产及原件保存。
- PDF 自动分段/原页映射及取消/重试取代五段确认门。开发知识测试数据已定向删除，不备份、不兼容旧模型，Workspace/附件和其他内容保留；在线修订检索和 Tauri MCP 页面流程已验证，Windows 文件对话框及范围外测试限制见[测试](development/testing.md#知识库管理与分块修订验证)。

## 2026-11-01 — 工具展开箭头按交互显示

- 统一运行过程间距：顶层思考、说明和工具组之间留白一致，展开组内工具行采用紧凑排列。

- 思考栏改为无边框、12px 的简洁样式，箭头沿用工具行规则；运行时显示闪光的“正在深度思考”，完成后显示“已思考”。

- 工具行与工具组标题统一为 12px，展开箭头也统一为 12px。

- 工具与工具组的箭头默认隐藏，悬停或键盘聚焦时显示，展开后保持可见；沿用现有折叠状态与键盘操作。

## 2026-10-31 — 分类工具 UI 与真实调用差异

- 内置工具使用官方 toolkit 按类别呈现命令、文件、查询、网页、知识与任务内容；动态 MCP 工具共享独立 UI，未知工具保留通用 Fallback。类型图标与运行状态分开，工具组使用语义摘要，运行中行与组都有闪光，手动折叠选择优先。
- 编辑工具可回放同次受授权沙箱修改的真实前后 diff；捕获失败、文件超限或证据冲突时保留原结果并说明差异不可用。原审批、媒体预览、Todo 和只读子会话入口保持。Windows WebView 与真实 RFEM/Rhino UI 联合验收尚未执行。

## 2026-10-27 — 统一运行过程与人工审批呈现

- 发送后立即显示本轮处理计时与分界线，运行区固定在对应用户消息下方；运行及等待审批期间保持展开，确认完成后自动折叠并保留最终回答和耗时。
- 人工审批复用现有 Base UI Dialog、ApprovalCard 和官方 interrupt/respond 接口；关闭弹窗保留待审批状态。自动审查保持后台策略，通过官方流隔离避免内部审查内容混入聊天。

## 2026-10-25 — 统一线程读取与原生 Agent 传输

- 线程切回热路径复用 Workspace HTTP/SDK 生命周期资源，保留逐次授权核对；运行摘要与来源索引改为当前 Thread 单次派生，稳定组件引用，减少重复计算。加载、超时与错误反馈规则保持原有语义；真实产品耗时与简化 fixture 分别验收。

- Desktop 开发启动改为官方 `langgraph dev` 默认重载配置，删除禁用重载的产品启动参数与旧模式分支。当前锁定的 Uvicorn Windows 重载存在上游阻塞；未合并修复仅在隔离 overlay 中验证，尚未采用。

- 线程入口统一处理加载、失败与显式重读；有效空线程正常显示，重试不重放运行、审批或结束请求。复用官方已访问 Runtime，快速读取不闪现加载页，持续超过 150 毫秒才显示统一提示；原位刷新保留草稿与附件。
- Windows 官方 SDK 经连接和窗口绑定的原生 HTTP 适配器读取 Agent，后台实时流不再占用 WebView 的 HTTP/1 连接池。只读图在 Agent 启动预热并按进程共享，checkpoint 仍每次从权威持久层读取。边界及代价见 [ADR 0017](architecture/adr/0017-use-scoped-native-agent-http.md)。

## 2026-10-20 — 统一官方插件与 Stable 市场

- 已批准并发布 RFEM 0.1.1、Rhino 0.1.15 和市场序号 1；正式发现使用生成的 Stable 视图，Windows 安装使用独立签名制品。匿名下载、Host 验签、正式来源刷新和安装均有独立证据。
- Provider、Bridge、构建与独立测试迁入官方插件仓库，主程序保留通用 Host／Agent／UI 和必要 Windows 适配；退役重复 Provider 树、旧专属安装与控制入口。安装与业务 Key／工程连接分离，Run 配置冻结、审批及未知结果保护继续有效。
- 工程后条件、原生安装、组件检查与全仓检查限制分别见[当前状态](status.md)；未来 Stable 更新仍需最终批准。

## 2026-10-12 — 知识子智能体使用官方原生编译图

- 删除 PrivateVisualRunnable、private_visual_invocation、wrapped_graph 与测试测量 Runnable，保留官方 create_agent / CompiledSubAgent 原生图；私有字节生命周期改由已有业务 wrap_tool_call 的 finally 承担，没有新任务协议或消息链。
- 保持检索工具边界、并发 3、引用与隐私校验，执行 schema 更新为 agent-sources-20261012；旧运行只读，不改写历史。后端全量 733 passed / 49 skipped，实际 Server 并发 10 项通过。浏览器严格工具记录验收及真实／原生门禁仍有未关闭项，Task 11 未完成；最新 SDK 的完整产品试验未通过，不保留该升级。

## 2026-10-11 — 官方运行过程与原生子智能体接线

- 保留唯一根 Runtime，采用官方 Run Activity、Reasoning、Tool Group / Fallback、Task Card / Group 和 TaskTray；退役旧专属阶段推断、知识发现、过程外壳和重复展示。
- 标准直接委派并发限制为 3；来源通过稳定业务身份和后端唯一校验发布，私有视觉缓存按调用隔离；旧 checkpoint 不静默跨版本恢复。
- 真实 Runtime focused Jest 与实际 Agent Server 验证已执行；Task 11 暴露官方 SDK 子会话 SSE 重放竞争，保留公开 API 复现与失败验收；普通聊天／待办浏览器回归已修正夹具消息身份与旧断言；最新 SDK 1.12.3 的隔离复现仍失败。原生和真实 Provider 联合门禁未执行，当前不放行迁移，详见当前状态与联合验收清单。

本文件仅记录尚未发布、会影响用户使用或运维判断的显著变化。历史实现过程、内部重构和已过期计划应留在 Git 历史中。

## Unreleased

### Changed

- 修复 Responses 迁移后 DeepSeek 推理不可见：以官方 SDK 流和 LangChain 模型扩展点产出标准推理块；GPT 显式请求推理摘要，覆盖运行中、完成态和刷新回放。移除 DeepSeek 缓冲调用。

- GPT-6 Luna 与 DeepSeek Flash/V4 Pro 改用官方 Responses 传输，MCP 工具图片按模型的公开能力和限制交付。交付失败保留图片与工具错误，Agent 可继续处理；Desktop 复用 assistant-ui 工具错误与图片预览组件。真实 Provider、Tauri WebView 和 Rhino 验收状态见[当前状态](status.md)。

- 聊天附件接入官方 assistant-ui 适配器和现有 File/Image；原件保存在本地 API，Agent 可按模型能力读取图片/PDF或通过官方文件工具处理原件。MarkItDown 提供受限通用文本提取，保留 Knowledge/MinerU/Qdrant 边界；部署需更新数据库并构建提取 image。原生 WebView 验收与全仓回归限制见当前状态。

- 文档体系重构为中文优先的长期事实源：产品、当前状态、架构、开发操作与路线图互相分离。
- OpenDesign 的产品定位明确为工程垂直领域通用智能体工作台；RFEM 是首个验证领域，不是产品边界。
- Desktop Frontend 已由 Vite/React Router 全量迁移为 Next.js App Router static export；Tauri 加载 `out/`，当前唯一 Route 为 `/`。
- Workbench 继续由 AppShell、Chat 与可选 ArtifactPane 组成；Agent UI 重置为 assistant-ui 官方 LangChain runtime 与 CLI Thread，不再保留旧 Conversation、多会话或恢复 bridge。
- Desktop 开发启动改为由 Tauri-owned Agent Server lifecycle 自动启动、等待 readiness、报告安全状态并在退出时清理；模型与 Agent 配置仍由各自本地配置文件拥有。

### Added

- 新增文档治理检查：验证长期文档登记、内部链接、状态标签、AGENTS 指令链大小和未跟踪的 Graphify 缓存。
- 新增 assistant-ui LangChain React runtime 接入，以及验证流式中间态、取消、再次发送和单次 run cardinality 的 deterministic Workbench Playwright E2E。

### Fixed

- 助手消息改用官方 Chain of thought 的 GroupedParts：说明文字随后续思考／工具及时归入过程；处理时外层锁定展开，回复时收起一次，手动展开选择不被后续 token 重置。知识引用、附件和独立审批保留。

- 插件安装的 release 下载改为遵循操作系统代理，并把失败区分为"无法连接"（`downloadFailed`）、"来源返回不可用响应"（`downloadRejected`）与"字节与签名不符"（`artifactMismatch`）；插件页对每个公开错误类别给出可行动的中文原因，不再只显示错误码。
- 文档明确区分已接通的 Desktop/Tauri/Chat 路径、deterministic E2E 与尚未验证的真实 model/Tauri smoke。
- 文档已校正为当前事实：ArtifactPane 仍为空框架，Settings/Plugins/Projects、完整 tool/approval UI、真实 model/Tauri smoke 和 production packaging 仍未完成。

## 2026-11-07

新增跨模型 DeepSeek Search/Fetch 内置工具与加号菜单联网开关，按既有审批模式执行，显示来源和正文；可复用已有官方 Key。旧搜索供应商、字段和解析器退役。真实外部与原生证据以状态文档为准。
