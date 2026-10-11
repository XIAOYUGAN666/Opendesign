# 官方运行过程迁移联合验收

核对日期：2026-10-11。当前分支 `005-desktop-agent-product`，本轮在原会话逐项执行，没有子智能体、分支切换或部署。

## 当前结论

Task 1–10 已实施；Task 11 尚未完成，禁止将本记录作为迁移放行。真实 Server 输出完整子会话，但浏览器原生挂接在重放竞争中可能丢失过程。唯一根 Runtime、官方组件、并发 3 和必要业务校验不以兼容缺口为理由退回旧展示链。

| 层次                      | 实际证据                                                                                                                              | 结论与限制                                                                                                                                            |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend Runtime          | 93 个 Jest 套件、449 项通过；typecheck 与 presentation generation check 通过                                                          | 包括原始子会话 scope、正式返回独立保留、TaskTray、来源、只读审批和旧 schema 禁写；不等于跨网络挂接通过                                                |
| 实际 Deep Agents / Server | 标准直接委派峰值 3、第 4 个延后、后续波次、父恢复、成功 pending writes、失败传播测试；stream/wait/native SSE 的私有图像和拒绝候选测试 | 合成模型与真实框架/Server；不等于真实 Provider。续验最终全量 729 passed / 49 skipped，2 条官方 beta 告警；初轮 Windows 10013 绑定失败未在此次全量复现 |
| 浏览器                    | 标准最终 46 passed；browser 配置续验 24 passed；知识最终 7 passed / 1 failed                                                          | 普通回归全量通过，非知识原生过程通过；知识子会话原生过程仍缺失，SDK 独立复现仍失败，不能据此放行                                                      |
| Windows Tauri             | 只检查了隔离启动条件                                                                                                                  | 未运行 WebView：初轮 Docker 不可连接，续验 Docker 29.6.1 已可连接；本轮未建立 test-mode 自有 PostgreSQL 或执行原生验收，没有使用日常数据库            |
| 真实知识 / Luna           | 检查 opt-in 与凭据可用性                                                                                                              | 当前进程 `OPENAI_API_KEY` 与 `RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS` 未设置；未读取/输出秘密，未执行付费测试。已有 live 门禁继续有效               |

## 原生挂接阻碍及最小复现

其余已执行检查：初轮 Agent owner 回归 `tests/agent tests/test_langgraph_config.py tests/settings` 为 644 passed；续验最终完整 pytest 为 729 passed / 49 skipped；初轮 Frontend production build 通过；续验全量 Jest 449 项与 typecheck 通过，本轮未修改产品依赖或 UI 生产代码，没有重复构建。全量 lint 为 0 errors / 5 warnings，其中本轮复现脚本的未使用参数告警已随后修正，并复查受影响文件；另外四项为现有文件告警。全量 format check 未通过，生成的 `next-env.d.ts` 已恢复；其余七个格式差异文件本轮没有实际内容修改，未顺带格式化。受影响文件另行检查，不把全量结果写成通过。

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

修复门槛：使用满足现有鉴权边界的官方能力消除竞争，然后连续验证快速完成、活动中展开、重新选择 Thread 与刷新后的完整子会话。Task Card 的原始过程和正式返回仍分别保留，不以文字相同猜测隐藏。

## 原生与真实环境仍待执行

- [ ] 为现有 test-mode 提供测试自有 PostgreSQL、隔离状态目录和配置，运行 Tauri dev；不访问日常数据库。
- [ ] WebView 验证浅深主题、折叠选择保持、键盘与焦点、唯一审批提交、切换/恢复和真实已输出的文件/图片；确认 console 无本次接线错误。
- [ ] 依据现有 live opt-in，在已授权环境验真实知识服务/Luna、私有图片和拒绝候选的全部公开渠道；禁止把合成模型结果表述为真实模型验收。
- [ ] 关闭 SDK scoped replay 门禁及知识浏览器子会话失败；标准 46 项与 browser 24 项全量已通过，非知识原生过程也已在知识全量通过。

## 旧运行切换

新版 schema 为 `agent-sources-20261010`。旧/缺失/未知版本只读；Server 在真实 run/resume/state write owner 拒绝，Frontend 镜像禁用发送、编辑与审批，保留历史和复制。实际 Server 与真实 Runtime 测试覆盖，不以旧历史可显示推断旧 checkpoint 可执行。

本轮没有可用的日常 Server 连接来盘点用户的 active/待审批/失败待恢复 Thread；该盘点未执行，也没有取消、删除或改写任何用户运行、历史和 checkpoint。切换前由原版本及原权限 owner 逐项结束或取消旧执行并确认临时资源清理；无兼容恢复证据时不跨版本续跑。只读旧来源解释集中于 `source-contract.ts` 的私有 reader，不保留旧发现、执行和展示体系。

## 整体自审

当前执行者按 spec/plan 对依赖方向、生产准入、并发、来源归属、模型发布、私有资源和展示/审批 owner 做单独自审；用户明确禁止子智能体，没有独立 reviewer 证据。SDK 挂接为 Important 未关闭项；普通聊天／待办／审批等浏览器回归已定向修复并复验，原生/真实 Provider 为未执行门禁。审批槽误传工具属性到 DOM 的本轮问题已以 RED→GREEN 修正，12 项任务展示测试与最终 449 项 Frontend 测试通过。架构事实与测试记录必须维持这些限制，当前结果不可部署放行。
