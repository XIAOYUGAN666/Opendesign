# 官方运行过程迁移联合验收

核对日期：2026-10-11。当前分支 `005-desktop-agent-product`，本轮在原会话逐项执行，没有子智能体、分支切换或部署。

## 当前结论

Task 1–10 已实施；Task 11 尚未完成，禁止将本记录作为迁移放行。真实 Server 输出完整子会话，但浏览器原生挂接在重放竞争中可能丢失过程。唯一根 Runtime、官方组件、并发 3 和必要业务校验不以兼容缺口为理由退回旧展示链。

| 层次                      | 实际证据                                                                                                                                                                                            | 结论与限制                                                                                                                                                              |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend Runtime          | 93 个 Jest 套件、449 项通过；typecheck 与 presentation generation check 通过                                                                                                                        | 包括原始子会话 scope、正式返回独立保留、TaskTray、来源、只读审批和旧 schema 禁写；不等于跨网络挂接通过                                                                  |
| 实际 Deep Agents / Server | 标准直接委派峰值 3、第 4 个延后、后续波次、父恢复、成功 pending writes、失败传播测试；stream/wait/native SSE 的私有图像和拒绝候选测试                                                               | 合成模型与真实框架/Server；不等于真实 Provider。全量最终运行 726 passed / 49 skipped / 1 failed，失败为 Windows 10013 端口绑定；对应工厂用例与过程夹具单独复跑 3 passed |
| 浏览器                    | browser 配置 23 passed / 1 failed，失败定位修正后 focused 1 passed；标准配置 40 passed / 6 failed；知识配置最终全量 6 passed / 2 failed，两个原生记录用例修正展开定位后 focused 1 passed / 1 failed | 非知识子会话最后通过，知识子会话仍缺失过程，SDK 独立复现未通过。全量浏览器未重新达到绿色，不能用 focused 结果替代                                                       |
| Windows Tauri             | 只检查了隔离启动条件                                                                                                                                                                                | 未运行 WebView：Docker Linux 引擎不可连接，无法提供现有 test-mode 所要求的临时 PostgreSQL；没有改用日常数据库或启动用户服务                                             |
| 真实知识 / Luna           | 检查 opt-in 与凭据可用性                                                                                                                                                                            | 当前进程 `OPENAI_API_KEY` 与 `RUN_KNOWLEDGE_RESEARCHER_LUNA_LIVE_TESTS` 未设置；未读取/输出秘密，未执行付费测试。已有 live 门禁继续有效                                 |

## 原生挂接阻碍及最小复现

其余已执行检查：Agent owner 回归 `tests/agent tests/test_langgraph_config.py tests/settings` 为 644 passed；Frontend production build 通过。全量 lint 为 0 errors / 5 warnings，其中本轮复现脚本的未使用参数告警已随后修正，并复查受影响文件；另外四项为现有文件告警。全量 format check 未通过，生成的 `next-env.d.ts` 已恢复；其余七个格式差异文件本轮没有实际内容修改，未顺带格式化。受影响文件另行检查，不把全量结果写成通过。

标准浏览器的六个未关闭失败分别是 `chat.spec.ts:220` 的产物区域、`:338` 的复制动作，以及 `chat.spec.ts:402/:476`、`todo-list.spec.ts:14/:138` 的“新对话”按钮定位冲突。没有执行旧提交对照，不宣称这些已被证明是既存失败；仍属本轮回归的未关闭项。

固定版本：`@assistant-ui/react-langchain=0.0.36`、`@langchain/react=1.0.32`、`@langchain/langgraph-sdk=1.9.31`。

失败浏览器请求实际包含 root 和 `tools:<execution id>` 的完整 `values.messages`：Human、检索 AI、ToolMessage、经校验 AI 和结构化输出工具返回。部分运行的官方 `part.messages` 最终只剩 Human，另一次观察到完整挂接，因此不能将其归为静态 renderer 不支持或后端未输出。

[scoped-values-replay.mjs](compatibility/scoped-values-replay.mjs) 只使用 SDK 公开 `ThreadStream`、`ProtocolSseTransportAdapter` 和 `messagesProjection`，以无业务数据的模拟 SSE 重放复现：新 scoped subscription 已注册、第二条 SSE 尚未就绪时，旧连接送出完成快照；新连接再重放初始快照，完成事件被 per-subscription 去重，最终消息数由 2 退回 1。执行：

```powershell
cd apps/desktop
node tests/e2e/compatibility/scoped-values-replay.mjs
```

本轮实际失败：`Expected 2 scoped messages; received 1.`；保留 assertion，不能删除它或以放慢 fixture 作为修复。比较 npm 发布的 SDK 1.12.3 后，其 `messagesProjection` 无差异，共享 SSE rotation/dedup 路径未见对应修复；这是源码比较，不是新版本运行验收，不据此升级或宣称新版本也已实测。

官方 `transport: "websocket"` 也不作为此项目的替代：公开实现不支持浏览器携带当前 Bearer `defaultHeaders`，试验未通过后已撤回。没有新增 token URL、认证协议、可写 child Runtime、应用 converter、消息存储或检索过程补查。

修复门槛：使用满足现有鉴权边界的官方能力消除竞争，然后连续验证快速完成、活动中展开、重新选择 Thread 与刷新后的完整子会话。Task Card 的原始过程和正式返回仍分别保留，不以文字相同猜测隐藏。

## 原生与真实环境仍待执行

- [ ] 为现有 test-mode 提供测试自有 PostgreSQL、隔离状态目录和配置，运行 Tauri dev；不访问日常数据库。
- [ ] WebView 验证浅深主题、折叠选择保持、键盘与焦点、唯一审批提交、切换/恢复和真实已输出的文件/图片；确认 console 无本次接线错误。
- [ ] 依据现有 live opt-in，在已授权环境验真实知识服务/Luna、私有图片和拒绝候选的全部公开渠道；禁止把合成模型结果表述为真实模型验收。
- [ ] 关闭 SDK scoped replay 门禁、知识浏览器子会话失败与全量浏览器回归失败；非知识原生过程 focused 已通过，仍需联合全量验证。

## 旧运行切换

新版 schema 为 `agent-sources-20261010`。旧/缺失/未知版本只读；Server 在真实 run/resume/state write owner 拒绝，Frontend 镜像禁用发送、编辑与审批，保留历史和复制。实际 Server 与真实 Runtime 测试覆盖，不以旧历史可显示推断旧 checkpoint 可执行。

本轮没有可用的日常 Server 连接来盘点用户的 active/待审批/失败待恢复 Thread；该盘点未执行，也没有取消、删除或改写任何用户运行、历史和 checkpoint。切换前由原版本及原权限 owner 逐项结束或取消旧执行并确认临时资源清理；无兼容恢复证据时不跨版本续跑。只读旧来源解释集中于 `source-contract.ts` 的私有 reader，不保留旧发现、执行和展示体系。

## 整体自审

当前执行者按 spec/plan 对依赖方向、生产准入、并发、来源归属、模型发布、私有资源和展示/审批 owner 做单独自审；用户明确禁止子智能体，没有独立 reviewer 证据。SDK 挂接和全量浏览器回归为 Important 未关闭项，原生/真实 Provider 为未执行门禁。审批槽误传工具属性到 DOM 的本轮问题已以 RED→GREEN 修正，12 项任务展示测试与最终 449 项 Frontend 测试通过。架构事实与测试记录必须维持这些限制，当前结果不可部署放行。
