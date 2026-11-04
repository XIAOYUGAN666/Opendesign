# 官方运行过程迁移联合验收

核对日期：2026-10-13。当前分支 `005-desktop-agent-product`，本轮在原会话逐项执行，没有子智能体、分支切换或部署。

当前结果（2026-10-13 单版本清理）：旧知识引用、版本 metadata 镜像、旧 Thread 只读 UI/props 与专属测试已删除；旧运行兼容／切换验收开发阶段明确不适用。Frontend focused **65 passed**、full **93 suites / 444 passed**；Agent 配置/运行准入/权限 unit **32 passed**；typecheck、受影响 ESLint、presentation 生成检查、Python 语法、文档和 diff 检查通过。聊天/审批/运行过程合成浏览器 **22 passed**，知识标准任务 **11 passed**。dedicated knowledge 的两轮冷启动在字体下载超时处未开始测试；相同代码与夹具使用已有 canonical test:e2e:knowledge 入口通过，未修改 SDK、字体或安全配置。此前浏览器修复的两轮 55 passed 是清理前证据，不能替代本轮结果。

第一处丢失已经按同一消费者证明。纯对照 task `44d03741-86f7-4b60-b409-5995b4673a07`、namespace `tools:24cc0db9-ba43-33d6-c86f-c537b78a1b21` 的自动 transcript 消费者实际读取 values seq **12/20/21 → 10 → done**；child tool `9da321a1-a100-4d6a-8df8-43a170bba241` 与真实 ToolMessage `d16d2362-3b5d-45cb-94c9-4177618cd264` 已在完整状态出现，随后旧快照只剩 human。生产 knowledge task `b0c5bb47-6c0d-4675-ae87-dfbc6d8caa92`、namespace `tools:11b48abc-d5b9-fbe7-0993-16ad7db07aaf` 的订阅首次读取即 done，附加数组为空。触发是暂缓模型输出的快速任务在订阅 ready 前 terminal 暂停，以及订阅扩展重放与已有 live 快照交错；消息不是后端未产生，10秒写盘不是发布门槛。观察只包装公开 subscribe/iterator，未新增订阅，随后移除；原始安全合成 JSON 保存在忽略的 `.superpowers/sdd/2026-10-10-official-assistant-ui-run-activity/`。

纯官方对照已重新审计：官方 ChatOpenAI（只有HTTP模型I/O double）、标准 Deep Agents dictionary SubAgent、锁定 Runtime、公开 primitives，无应用 imports/Provider/Thread adapter/auth/业务middleware/测试观测；child disable_streaming 时 **4 passed / 1 failed / 15未运行**（maxFailures=1）。只改官网支持的 scoped 详情入口，同依赖、相同后端 **20 passed**。这证明不应继续把自动附加数组当唯一详情打开门槛；没有修改 SDK、加 seq过滤/transport/cache 或取消答案保护。

生产实际消费者：MyAssistant.AssistantMessage → RootAssistantMessage → Segment → TaskGroupContent → 官方 TaskCard 基础组件 → TaskTranscript/ScopedTaskMessages。最高层 TaskGroup 注册被 override 绕过的错误主张已撤回。Card 已被官方发现即可打开，真正记录仍等待真实工具到达；展开时按原 task call ID 查官方 snapshot，useMessages/useValues 读取同一根 useLangChainStream。转换使用公开 convertLangChainBaseMessage/useExternalMessageConverter，ReadonlyThreadProvider/ThreadPrimitive.Messages/Parts 保留现有 renderer。消息通道的 ToolMessage 重建没有 status，工具样式按同一 scoped values 中对应 tool call ID 的真实 ToolMessage.status；不从安全回答或知识 schema 推断。Context只传官方引用，不存储或累计消息。其他adapter／既有附加记录的Messages入口与scoped详情互斥；每次委派一个完整详情，父正式结果另行保留。

额外修正：专用 knowledge Playwright 以 E2E 模式却只填 Browser URL，曾错误连2024；现显式填 E2E Agent/API URL。模型fixture补公开 `_stream`，原生task/inspector chunks测试先RED后GREEN；生产发布guard不变。合成 HTTP hold/release 每次消费后复位，重复历史用唯一标题并核验原task ID。全部诊断入口与配置已移除。一次并行 next build 清理测试dev缓存导致42条后中断，已重启串行跑出的55 green替代该无效结果。

本轮按用户范围只执行受影响静态/类型、单元与现有合成浏览器，不运行 build、真实 Windows Tauri、Provider、知识服务、长期 checkpoint 或版本切换。此前全量 format / 非 presentation 生成检查的限制是历史结果，本轮未扩大清理范围或弱化门禁。现有 ToolInvocationTracker argsText 过渡告警仍未屏蔽，真实参数/返回断言通过。原生子会话 ReadonlyThreadProvider、唯一审批 owner 与服务器当前 schema 权限准入保留；不改真实用户记录。旧运行兼容／切换已从 Task 11 必需门槛中移除，其他延期验收不据本轮合成测试冒充完成。

以下 2026-10-11/12 记录为历史证据，不覆盖上面的本轮结果。
下表为 2026-10-11 的基线记录；2026-10-12 的当前结果见后面的架构与逐层证据。

| 层次                      | 实际证据                                                                                                                              | 结论与限制                                                                                                                                            |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend Runtime          | 93 个 Jest 套件、449 项通过；typecheck 与 presentation generation check 通过                                                          | 包括原始子会话 scope、正式返回独立保留、TaskTray、来源、只读审批和旧 schema 禁写；不等于跨网络挂接通过                                                |
| 实际 Deep Agents / Server | 标准直接委派峰值 3、第 4 个延后、后续波次、父恢复、成功 pending writes、失败传播测试；stream/wait/native SSE 的私有图像和拒绝候选测试 | 合成模型与真实框架/Server；不等于真实 Provider。续验最终全量 729 passed / 49 skipped，2 条官方 beta 告警；初轮 Windows 10013 绑定失败未在此次全量复现 |
| 浏览器                    | 标准最终 46 passed；browser 配置续验 24 passed；知识最终 7 passed / 1 failed                                                          | 普通回归全量通过，非知识原生过程通过；知识子会话原生过程仍缺失，SDK 独立复现仍失败，不能据此放行                                                      |
| Windows Tauri             | 只检查了隔离启动条件                                                                                                                  | 未运行 WebView：初轮 Docker 不可连接，续验 Docker 29.6.1 已可连接；本轮未建立 test-mode 自有 PostgreSQL 或执行原生验收，没有使用日常数据库            |
| 真实知识 / Luna           | 检查 opt-in 与凭据可用性                                                                                                              | 当前进程 `OPENAI_API_KEY` 与 `RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS` 未设置；未读取/输出秘密，未执行付费测试。已有 live 门禁继续有效               |

## 2026-10-12 架构替换与逐层证据（历史）

| 旧职责                          | 官方接口／最终位置                                                         | 实际删除／必要保留                                                                                         |
| ------------------------------- | -------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| 整个子图 invoke/ainvoke 包装    | definition.py 的 create_agent / CompiledSubAgent 原生图                    | 删除 PrivateVisualRunnable、private_visual_invocation、wrapped_graph 及消费者；无兼容导出                  |
| 每个定义注入的 cache 与退出接线 | 现有 KnowledgeCitationsMiddleware.awrap_tool_call → 官方 handler → finally | 删除 tool/cache 返回对、middleware cache 参数；保留 ContextVar 容器仅存私有字节，不含任务状态或 transcript |
| 并发测量 Runnable               | 测试 InvocationProbe 的官方 wrap_tool_call                                 | 删除测量图包装与 TaskIdentityProbe；真实 Server 10 项证明峰值 3、后续委派、审批和恢复                      |
| 检索、来源和私有请求            | 原业务工具/client、AgentMiddleware、ToolMessage artifact、ToolStrategy     | 保留 authenticated HTTP、snapshot/source 校验、预算、请求副本保护；未新增前端业务查询                      |

2026-10-12 原生编译图后端全量 **733 passed / 49 skipped**，2 条官方 beta 告警；focused 36 项及实际 Server 并发 10 项通过。私有视觉测试覆盖三个同名标准 task 的字节隔离、取消/中断/异常释放，以及取消一个真实运行不清理其他运行；原生工具流验证实际 search 参数/返回及结构化工具回执。Frontend 本轮 93 套件/449 项、typecheck、生成检查、production build 与标准浏览器 46 项通过；全量 lint 为 0 errors/4 既有 warnings。

先修正旧浏览器硬编码 1 tool call 的定位：旧包装链路的普通成功过程实际通过，故撤回其原失败等于 SDK 产品根因的结论。随后增强参数、返回、错误、公开 reasoning、完成／刷新和同名三任务记录断言；运行中用现有测试 API fixture 控制合成 HTTP 业务响应的完成，不延长 SSE、不增加生产查询链路。

临时挂载官方 useLangChainSubagents/useLangChainStream 与 useMessages/useToolCalls，观察原生 discovery、selector 和 adapter 的 part.messages，并用官方原版 TaskGroup 对照 DOM；采样代码和临时配置已撤除。快速任务存在 native tools 可见而消息／attached transcript 部分或为空的情况；有的 useMessages 已含 ToolMessage，part.messages 尚无对应返回。首个可确认差异在官方 scoped 投影／挂接区间，不能仅凭这些数据定位其内部准确根因；应用 TaskGroup 没有另一份完整记录可渲染。

正确原生编译图另试最新 SDK 1.12.3 / React 1.2.3，11 项中 **9 passed / 2 failed**，失败为快速安全服务失败和普通 inspector 的原生详情；运行中、知识完成／刷新、同名三任务记录隔离已通过。没有经过验证的完整修复，产品依赖升级已撤回。一次 dev 冷缓存运行因 Google 字体超时未启动测试；静态 production 测试构建被现有浏览器权限 gate 正确阻断，未作为 Task Card 证据或修改安全边界；后续使用开发态原缓存继续执行。最终恢复原测试配置，不保留额外框架。

固定依赖最终严格浏览器为 **6 passed / 5 failed**：运行中详情、完成时检索返回、安全服务失败详情、非知识详情、三个同名任务详情仍有缺失；历史恢复单独用例通过。最新版本候选的 9/2 不能当固定版本结果，也不能当完整修复。恢复最后一次临时 cache 路径配置；未增加任务通信／补查／消息转换。

本轮全量 format:check 实际报告 277 个文件未通过，包含大量本轮未修改文件；没有批量重格式化。受影响 TypeScript 文件已通过单独 Prettier/ESLint，文档使用根检查与 diff 检查；保留原有未修改文档排版。

## 历史独立 SDK 复现（不替代产品验证）

以下为 2026-10-11 历史证据，不能替代上文的 2026-10-12 当前结果：Agent owner 644 passed、完整 pytest 729 passed / 49 skipped；Frontend production build、Jest 449 项与 typecheck 通过。当时 lint 的复现脚本告警已修正，另有四条既有告警；当时未顺带修改七个格式差异文件。当前全量格式失败范围以上文新执行结果为准。

初轮标准浏览器的六个失败已定向修正：产物用例按现有契约显式展开过程、取消后再手动打开产物；复制用例等待两条真实答案，夹具回复 ID 按当前 Human ID 隔离，避免框架消息 reducer 覆盖上一轮；“新对话”只定位顶层动作，不与同名历史条目混淆。新增两轮答案／来源身份及中断后新运行的夹具测试均先 RED 后 GREEN（4 项 fixture 测试通过）；新 START 创建新运行，checkpoint resume 的后续节点仍保留原运行标记。最终标准全量 46 passed，并明确验证旧中断运行不被新运行的完成覆盖；没有修改生产 UI 默认行为、删除有效断言或延长 SSE 夹具来掩盖 SDK 竞争。

固定版本：`@assistant-ui/react-langchain=0.0.36`、`@langchain/react=1.0.32`、`@langchain/langgraph-sdk=1.9.31`。

失败浏览器请求实际包含 root 和 `tools:<execution id>` 的完整 `values.messages`：Human、检索 AI、ToolMessage、经校验 AI 和结构化输出工具返回。部分运行的官方 `part.messages` 最终只剩 Human，另一次观察到完整挂接，因此不能将其归为静态 renderer 不支持或后端未输出。

[scoped-values-replay.mjs](compatibility/scoped-values-replay.mjs) 只使用 SDK 公开 `ThreadStream`、`ProtocolSseTransportAdapter` 和 `messagesProjection`，以无业务数据的模拟 SSE 重放复现：新 scoped subscription 已注册、第二条 SSE 尚未就绪时，旧连接送出完成快照；新连接再重放初始快照，完成事件被 per-subscription 去重，最终消息数由 2 退回 1。执行：

```powershell
cd apps/desktop
node tests/e2e/compatibility/scoped-values-replay.mjs
```

初轮实际失败：`Expected 2 scoped messages; received 1.`；保留 assertion，不能删除它或以放慢 fixture 作为修复。2026-10-11 续验重新查询 npm，最新发布仍为 SDK 1.12.3（React 1.2.3、assistant-ui adapter 0.0.36）。在本计划的 Git 忽略测试目录安装精确 SDK 1.12.3 与当前链路相同的 core 1.2.0，运行未修改的公开 API 复现，仍 exit 1、预期 2 条而实际 1 条；此次已有新版本运行证据，产品 package/lock 保持不变。该隔离复现不等于新版本完整应用兼容验收。

核对[官方发布记录](https://github.com/langchain-ai/langgraphjs/blob/main/libs/sdk/CHANGELOG.md)、已发布 `ThreadStreamOptions`／`UseStreamOptions` 和[官方 transport 文档](https://github.com/langchain-ai/langgraphjs/blob/main/libs/sdk/docs/transports.md)，未找到本缺陷的已发布修复或适用的 SSE 重放配置。重连次数／idle reconnect 只控制断线重连，不控制此次新 subscription 的交叠重放顺序。此结论限定于上述日期与实际核对版本，不推断所有未来发布。

官方 `transport: "websocket"` 也不作为此项目的替代：公开实现不支持浏览器携带当前 Bearer `defaultHeaders`，试验未通过后已撤回。没有新增 token URL、认证协议、可写 child Runtime、应用 converter、消息存储或检索过程补查。

修复门槛：满足现有鉴权边界的官方能力在真实标准 task 路径通过快速完成、活动中展开、切换与刷新后的工具记录验收；低层复现另行保留并报告，不能用它替代产品根因调查。Task Card 原始过程和正式返回分别保留，不以文字相同猜测隐藏。

## 原生与真实环境仍待执行

- [ ] 为现有 test-mode 提供测试自有 PostgreSQL、隔离状态目录和配置，运行 Tauri dev；不访问日常数据库。
- [ ] WebView 验证浅深主题、折叠选择保持、键盘与焦点、唯一审批提交、切换/恢复和真实已输出的文件/图片；确认 console 无本次接线错误。
- [ ] 依据现有 live opt-in，在已授权环境验真实知识服务/Luna、私有图片和拒绝候选的全部公开渠道；禁止把合成模型结果表述为真实模型验收。
- [ ] 关闭 SDK scoped replay 门禁及知识浏览器子会话失败；标准 46 项与 browser 24 项全量已通过，非知识原生过程也已在知识全量通过。

## 旧运行兼容／切换：开发阶段明确不适用

2026-10-13 用户确认 OpenDesign 未发布，只维护当前官方架构、当前 sources 与当前 Thread/checkpoint 执行格式。旧 reader、引用 renderer、版本 metadata 镜像、旧 Thread 只读 props/提示/动作分支及专属测试删除，不保留兼容壳。

当前 GRAPH_SCHEMA_VERSION 和服务器严格准入保留：客户端不能伪造标记，缺失/不匹配不能 run/resume/state write。正常读取、加载失败、Workspace 权限、审批以及原生子会话 ReadonlyThreadProvider 保留。不得为此清空数据库、取消任务、删除 Workspace/知识库/真实记录或改写 checkpoint。

本轮仅执行静态/类型、单元及现有合成浏览器验收；不执行真实 Windows Tauri、Provider、知识服务、长期 checkpoint 或版本切换验收。以下历史记录不再构成旧版本兼容的现行要求。

## ADS 设计系统接入的原生复核（2026-11-04）

本节只记录当前代码的设计系统采用证据，不取代上文运行机制、真实 Provider 和工程操作的独立验收。规范入口为 [Foundations](../../docs/design-system-foundations.md)、[Components](../../docs/design-system-components.md) 和 [项目采用](../../docs/design-system.md)。本次未创建产品预览或新路由。

- [x] 当前 `pnpm run tauri dev` 构建并运行实际 debug Desktop；Tauri MCP 验证窗口 OpenDesign 品牌、同源 Atlassian Sans 字体、标题栏与全局通知的共同高度角色。
- [x] 原生插件目录、真实 RFEM／Rhino 品牌与独立就绪状态、详情和技能弹窗；明暗主题、1280×840 与 820×620、最大化／还原／关闭；未执行安装、凭据更新或软件操作。
- [x] 实际 WebView Body 为官方 body 字体，弹窗标题采用 heading.small；通知 top 为 56px、标题栏为 40px；窄窗口无文档级水平溢出。
- [x] Computer Use 的实际 OS Unicode 输入“设计校验”、Ctrl+A 和 Backspace 在搜索框生效；这不代表已验证中文输入法候选／composition。
- [x] 技能上传打开真实原生“选择文件夹”窗口，没有选择或导入内容。取消输入的工具调用报告 geometry 错误；随后独立窗口枚举证实选择器关闭，页面无候选确认或虚假成功。此处保留工具返回错误，不冒称每个自动化调用成功。
- [x] 续验恢复现有 Docker Desktop 与 `postgres_opendesign`、`qdrant_opendesign` 容器后，API 和 Agent 均 ready。原超时原因是 PostgreSQL 5432 无监听；未修改 timeout、凭据、数据库内容或迁移版本。知识库刷新后恢复既有两项数据。
- [x] 依赖就绪后关闭本次 Desktop 并重新 `pnpm run tauri dev`，无手动 retry，API／Agent 自动 ready，空白对话显示正常，验证冷启动而非仅重试成功。
- [x] 搜索框与 assistant-ui 聊天框均以真实 OS `n`、`i` 按键出现中文候选并用空格提交“你”；实际 WebView 记录 compositionstart、compositionupdate 与 compositionend，聊天框保留中文草稿。搜索框合成文本与聊天框中文分别完成 Ctrl+A／Ctrl+X／Ctrl+V，清空及恢复结果符合预期；未读取用户原有剪贴板内容。
- [x] 选择既有测试项目后，原生聊天通过当前 DeepSeek Flash／High 配置发送一条明确禁止工具及文件操作的合成消息，实际返回“原生验收通过”。保留此验收会话；该结果只证明本次文本运行，不代表任意工具、审批恢复或工程操作成功。
- [x] 经用户明确批准，在一次性实例安装官方签名 RFEM 0.1.3（171,802,422 字节；SHA-256 `663ef65c1b45b994541210e0fbadb4e322bfc2144011e189e67848d3dcce30f1`），真实 operation 成功，安装后停用、无 Key，正常重启仍保留原成功回执和版本。静态无工具／脚本技能包经真实文件夹 picker、内容 hash 核对和信任确认导入，重启后摘要与公开读取内容一致。未改变日常包状态。
- [x] 新官方 ApprovalCard 使用生产静态页面、真实 Tauri／API／Agent 和隔离 PostgreSQL 0011：拒绝不写文件；一次允许后拒绝余项仅写一次 `approved\n`（9 字节）；会话内精确授权两次写入共 18 字节。刷新与切页保留精确 pending；同 tick 重复激活仅一次恢复；Card 位于 Composer 区域，3 个决定、0 全屏 dialog、0 多余控制。模型／E2B 为受控边界，不代表 live Provider 或工程操作。
- [x] 最终 Card 经官方 Computer Use 原生 Size 菜单和右边拖动，在 871×611 窗口无文档横向溢出，三个按钮换行后仍可达；随后最大化窗口，以允许的 Tauri WebView zoom 100%／125%／150% 验证实际 DPR 和几何。CDP 在实际 WebView 检查 System light／dark 和 reduced motion，恢复媒体与 zoom 后继续拒绝并验证无写入。没有改变 Windows 全局 DPI／主题。
- [x] 日常库在用户明确许可后由维护命令升级 0011；可空 stage lease 外键不猜测历史回填。当前整进程重启丢失冻结 scope 的 pending 只可读、恢复拒绝，是既有 fail-closed 边界；页面刷新恢复通过不外推为任意进程续跑。

MinerU ingestion／Qdrant 检索、MSI 安装器及真实工程软件运行不属于此次新增验收；数据库和 Qdrant 容器启动不证明这些业务事务。

本次真实壳层之外，Chrome 测试直接导入生产共享组件并消费实际 CSS，单独验证主题、对比、焦点、Portal、通知分组和排序键盘行为；这些结果不等于完整读屏／WCAG 或原生运行验收。

最终日常冷启动（2026-11-04）：默认 `ai.opendesign.desktop`，未启用测试环境变量，加载当前生产静态页面。Tauri metadata、原生 PID／binary 与 bridge 身份核对后，API／Agent 均自动 ready；实际知识库 2 项、既有 372 分块文档可读。body 为 Atlassian Sans 14px／20px／400，无文档横向溢出；真实更多菜单 Escape 后回到同一 trigger，console error 查询为空。该实例使用日常维护后的 0011，不复用隔离测试数据库。
