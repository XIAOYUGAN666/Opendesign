# 官方运行过程迁移联合验收

核对日期：2026-10-13。当前分支 `005-desktop-agent-product`，本轮在原会话逐项执行，没有子智能体、分支切换或部署。

当前结果：知识浏览器回归已修复，Task 11 尚未完成。无观测的完整 11 例各重复 5 次，串行两轮均 **55 passed**，后一轮覆盖最终小修订；运行中、完成、刷新后真实工具参数/返回、safe error、公开 reasoning、三同名任务、来源与取消均覆盖。Agent focused **69 passed**、owner **654 passed**、full **737 passed / 49 skipped / 2 beta warnings**；Desktop focused **33 passed**、full **93 suites / 450 passed**、typecheck、static build通过，lint **0 errors / 4既有warnings**；标准 E2E **46 passed**、browser E2E **24 passed**。标准 E2E 首轮因 fonts.gstatic.com 超时未启动测试，未改配置的重跑通过。真实Tauri/Provider/知识服务、子审批UI、长期checkpoint与旧运行切换未由fixture证明，不能勾选迁移完成。

第一处丢失已经按同一消费者证明。纯对照 task `44d03741-86f7-4b60-b409-5995b4673a07`、namespace `tools:24cc0db9-ba43-33d6-c86f-c537b78a1b21` 的自动 transcript 消费者实际读取 values seq **12/20/21 → 10 → done**；child tool `9da321a1-a100-4d6a-8df8-43a170bba241` 与真实 ToolMessage `d16d2362-3b5d-45cb-94c9-4177618cd264` 已在完整状态出现，随后旧快照只剩 human。生产 knowledge task `b0c5bb47-6c0d-4675-ae87-dfbc6d8caa92`、namespace `tools:11b48abc-d5b9-fbe7-0993-16ad7db07aaf` 的订阅首次读取即 done，附加数组为空。触发是暂缓模型输出的快速任务在订阅 ready 前 terminal 暂停，以及订阅扩展重放与已有 live 快照交错；消息不是后端未产生，10秒写盘不是发布门槛。观察只包装公开 subscribe/iterator，未新增订阅，随后移除；原始安全合成 JSON 保存在忽略的 `.superpowers/sdd/2026-10-10-official-assistant-ui-run-activity/`。

纯官方对照已重新审计：官方 ChatOpenAI（只有HTTP模型I/O double）、标准 Deep Agents dictionary SubAgent、锁定 Runtime、公开 primitives，无应用 imports/Provider/Thread adapter/auth/业务middleware/测试观测；child disable_streaming 时 **4 passed / 1 failed / 15未运行**（maxFailures=1）。只改官网支持的 scoped 详情入口，同依赖、相同后端 **20 passed**。这证明不应继续把自动附加数组当唯一详情打开门槛；没有修改 SDK、加 seq过滤/transport/cache 或取消答案保护。

生产实际消费者：MyAssistant.AssistantMessage → RootAssistantMessage → Segment → TaskGroupContent → 官方 TaskCard 基础组件 → TaskTranscript/ScopedTaskMessages。最高层 TaskGroup 注册被 override 绕过的错误主张已撤回。Card 已被官方发现即可打开，真正记录仍等待真实工具到达；展开时按原 task call ID 查官方 snapshot，useMessages/useValues 读取同一根 useLangChainStream。转换使用公开 convertLangChainBaseMessage/useExternalMessageConverter，ReadonlyThreadProvider/ThreadPrimitive.Messages/Parts 保留现有 renderer。消息通道的 ToolMessage 重建没有 status，工具样式按同一 scoped values 中对应 tool call ID 的真实 ToolMessage.status；不从安全回答或知识 schema 推断。Context只传官方引用，不存储或累计消息。其他adapter／既有附加记录的Messages入口与scoped详情互斥；每次委派一个完整详情，父正式结果另行保留。

额外修正：专用 knowledge Playwright 以 E2E 模式却只填 Browser URL，曾错误连2024；现显式填 E2E Agent/API URL。模型fixture补公开 `_stream`，原生task/inspector chunks测试先RED后GREEN；生产发布guard不变。合成 HTTP hold/release 每次消费后复位，重复历史用唯一标题并核验原task ID。全部诊断入口与配置已移除。一次并行 next build 清理测试dev缓存导致42条后中断，已重启串行跑出的55 green替代该无效结果。

限制：全量 format 最终仍有 **273 文件**不符合格式，未批量改写无关/官方源；本次详情源码、knowledge E2E、Jest 与 dedicated config 的定向 Prettier 检查通过。presentation 生成检查通过，approval/attachments/plugins/skills 的原始 check 因 CRLF 比较报 stale；只读重新生成比较确认 LF 规范化后相同，未改写这些无关契约或弱化 check。fixture 日志仍出现官方 ToolInvocationTracker 的 argsText 过渡告警，未屏蔽；真实参数与返回断言通过，不宣称零 console 告警。最终代码 full Jest 450 passed、原始 Next 配置下 typecheck、static build、lint、文档与 diff 检查通过；graphify AST 更新完成，未调用 LLM。Next 自动改动的两个类型配置文件已恢复到原内容。未执行真实 Provider/知识服务、Windows WebView、长期 checkpoint 与旧运行盘点/切换。Task 1–10 已实施，Task 11 保留未完成。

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

## 旧运行切换

新版 schema 为 `agent-sources-20261012`。旧 20261010、缺失、未知版本只读；Server 在真实 run/resume/state write owner 拒绝，Frontend 常量由后端生成，镜像禁用发送、编辑与审批，保留历史和复制。旧版本拒绝测试先 RED 后 GREEN，不以旧历史可显示推断旧 checkpoint 可执行。

本轮没有可用的日常 Server 连接来盘点用户的 active/待审批/失败待恢复 Thread；该盘点未执行，也没有取消、删除或改写任何用户运行、历史和 checkpoint。切换前由原版本及原权限 owner 逐项结束或取消旧执行并确认临时资源清理；无兼容恢复证据时不跨版本续跑。只读旧来源解释集中于 `source-contract.ts` 的私有 reader，不保留旧发现、执行和展示体系。

## 整体自审

当前执行者按 spec/plan 对依赖方向、生产准入、并发、来源归属、模型发布、私有资源和展示/审批 owner 做单独自审；用户明确禁止子智能体，没有独立 reviewer 证据。SDK 挂接为 Important 未关闭项；普通聊天／待办／审批等浏览器回归已定向修复并复验，原生/真实 Provider 为未执行门禁。审批槽误传工具属性到 DOM 的本轮问题已以 RED→GREEN 修正，12 项任务展示测试与最终 449 项 Frontend 测试通过。架构事实与测试记录必须维持这些限制，当前结果不可部署放行。
