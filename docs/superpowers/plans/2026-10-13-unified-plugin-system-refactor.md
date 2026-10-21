# OpenDesign Unified Plugin System Refactor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在当前 Windows 本地开发环境中，把 RFEM／Rhino 收敛为单一官方市场与统一插件契约，保留真实 MCP、审批安全和不可变逻辑 Run 配置。

**Architecture:** 采用 Agent Plugins 1.0.0 根 Manifest、官方 Skills 和最小 Windows native extension，复用 Tauri 的可信制品／安装／进程／凭据 owner。Agent 用官方 MCPAdapter、Graph Factory、middleware/checkpoint 和现有 ExecutionGate；同一 logical scope 冻结插件、工具、权限、普通非敏感配置及 revision、Skills，审批恢复保持引用。Frontend 保留唯一 assistant-ui Runtime；Provider 独立迁到官方插件仓库。

**Tech Stack:** Windows x86_64；Tauri Rust 2.11.2／JS 2.11.0；Next 16.3.3／React 19.2.8；assistant-ui react 0.15.27／react-langchain 0.0.36；JS LangGraph SDK 1.9.31、LangChain React 1.0.32；Python 3.12.10、LangChain[mcp] 1.4.2、Deep Agents 0.7.18、LangGraph 1.2.11、Python SDK 0.4.4、Agent API 0.14.0／inmem 0.34.0；RFEM FastMCP 4.0.3／MCP 2.2.0／dlubal.api 2.14.13。Rhino 当前仍是 MCP SDK Provider，不为统一而改写成另一 harness。

**Spec:** [设计文档](../specs/2026-10-12-unified-plugin-system-design.md)，2026-10-13 最终版本（含 API Key／Stable 契约）已正式批准；既有 writing-plans 已完成，直接实施。

**Status / Authorization:** 用户已正式批准并授权完整 T01–T36 实施；按当前 DAG、Superpowers 实施／TDD／验证及逐任务审查推进。每任务完成验收后独立 Commit、普通 fast-forward Push 并核实远程 SHA，不夹带无关修改或既有未经授权历史。T06 公开仓库创建、必要源码同步和 Actions 验证已授权；正式 Stable Release／市场收录必须等待最后确认。当前阶段任务证据见下表；历史文档轮次的未执行记录不作为当前进度。

### 实施记录（2026-10-13—19）

执行基线：`D:/AI/Opendesign`，分支 `005-desktop-agent-product`，HEAD `97d238637b6ae71054ee2c1c285092aadcebd33d`；工作区／index 干净，`origin/005-desktop-agent-product` 实际远程 SHA 相同。两份批准文档及五角色配置已经存在于该基线；没有新 worktree／分支。当前显式依赖表核对为 36 任务、113 条直接依赖、无环；此前实施记录的 95 是计数错误，依赖边未变，历史文档检查计数不替代当前 DAG。

| 任务      | 验收／审查状态                                                                                                                                                                                                                                      | Git 交付状态                                                                                                                                                                                                                                                                                                                  |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| T01 / P01 | P01 探针 Gate 已通过；11 项真实 HTTP 探针及 specified focused31 passed；final full749 passed/49 skipped/2既有beta warnings；准入别名负向控制真实失败并恢复，Sol High复审通过                                                                        | Commit `4e4ce172` 已普通 Push 到 `origin/005-desktop-agent-product`；实际远程 SHA 已核实                                                                                                                                                                                                                                      |
| T03 / P03 | 已通过组件可行性 Gate 和 Sol High 复审；RFEM focused13/full142+2skip，Rhino focused7/full393+14既有warning；Host stop及Windows树回收各1pass。固定只读验证全链仍须T14/T18/T20/T29接线，真实软件仍归T32/T33                                           | Commit `38afbb2d` 已普通 Push 到 `origin/005-desktop-agent-product`；实际远程 SHA 已核实                                                                                                                                                                                                                                      |
| T02 / P02 | 接口可行性验收及Sol High审查通过；full757 passed/49 skipped/2既有beta warnings。Workspace草稿放弃接点仍缺失，负向探针保留busy；T22必须补齐生产接线和owner结算，不能据此宣称产品终结路径已完成                                                       | Commit `910122e7` 已普通 Push 到 `origin/005-desktop-agent-product`；实际远程 SHA 已核实                                                                                                                                                                                                                                      |
| T04       | 静态契约验收通过；Manifest18/focused40 pass+1ignore/fullCargo215 pass+11ignore；fmt/Clippy/check/export及原签名Skills复验通过；Sol High两轮修复后Spec/qualityPASS                                                                                   | Commit `710540f8` 已普通 Push 到 `origin/005-desktop-agent-product`；实际远程 SHA 已核实                                                                                                                                                                                                                                      |
| T05       | 第一轮修复及Sol High复审通过；最终Agent779 passed/49 skipped，Rust221 passed/11 ignored；focused23/14、fmt/Clippy/check/生成/typecheck/lint通过。旧V1及Host默认V2保留，运行接线仍属后续任务                                                         | Commit `3f34466d` 已普通 Push 到 `origin/005-desktop-agent-product`；实际远程 SHA 已核实                                                                                                                                                                                                                                      |
| T06       | 本地16文件／5项RED→GREEN及4份schema验证、5owner byte对账通过，Sol High审查通过；Public/main独立仓库已创建，无Stable／Provider迁移／CI主张                                                                                                           | P Commit `cbd34995` 已Push到origin/main，metadata与远程SHA核实；M Commit `bb574eec` 已Push到既有005分支，远程SHA核实                                                                                                                                                                                                          |
| T09       | 内部fixture验收及Sol High审查通过；最终Agent785 passed/49 skipped/2既有beta warnings，Rust224 passed/11 ignored，P fixture4/root6；真实embedded startup2、MCP声明和隔离合成写入通过，正式Host接线／实机／Stable仍属后续任务                         | P Commit `7bf26379` 已Push到origin/main并核实远程SHA；M Commit `b66124f1` 已Push到既有005分支并核实远程SHA                                                                                                                                                                                                                    |
| T07       | 最终P root19 passed，526.912s；9源码冻结、Producer同源schema1 passed、真实重复build字节一致；Sol High fix1 Spec／quality通过；fixture-only候选，不代表真实Provider／Stable                                                                          | P Commit `eceed3d7` 已Push到origin/main并核实远程SHA；M Commit `1006dc15` 已Push到既有005分支并核实远程SHA                                                                                                                                                                                                                    |
| T08       | 最终本地完整49 passed／575.475s，13hash／Sol High fix1／YAML／actionlint通过；对应SHA远端Actions根49项、Windows fixture4项通过；真实Provider明确notPresent                                                                                          | P Commit `ce629fd5` 已Push origin/main并核实；Actions `38472222506` completed/success；M进度Commit `f64cd7ca` 已Push并核实                                                                                                                                                                                                    |
| T17       | 最终95 focused／完整817 passed49 skipped2既有beta warnings、677.68s；真实SDK Store／Auth、生成及12hash通过；Sol High fix1通过，Ruff新增0／既有17保留                                                                                                | M Commit `e6f48e8c` 已Push到既有005分支并核实远程SHA                                                                                                                                                                                                                                                                          |
| T18       | 最终59 focused／完整854 passed49 skipped2既有beta warnings，676.22s；11hash与Sol High fix1通过，Ruff新增0／既有13；中间4个CIM失败保留，原例4 passed                                                                                                 | M Commit `3ebf3ff2` 已Push到既有005分支并核实远程SHA                                                                                                                                                                                                                                                                          |
| T10       | 最终Rust258 passed/11既有ignored，marketplace31、catalog14+1ignored、download2；fmt/Clippy/check、冻结10hash、Sol High fix1通过；正常接线／完整安装与实机仍待后续任务                                                                               | M Commit `b8d95d1d` 已Push到既有005分支并核实远程SHA                                                                                                                                                                                                                                                                          |
| T11       | M完整Cargo265 passed/11 ignored、focused56，Root CLI1/生成/TypeScript、P导入6/完整49通过；27hash／Sol High Approved；真实执行与持久事实仍待后续owner                                                                                                | M Commit `194bb28b`、P Commit `f9699637` 均已Push并核实；Actions `38488263516` completed/success，根49／内部fixture4通过，两个Provider未迁入明确未执行                                                                                                                                                                        |
| T12       | 最终Cargo288 passed/11 ignored、focused77；fmt/Clippy/check、11hash、Sol High fix1通过；5项审查回归RED保留，原full282证据保留；无实机／WebView主张                                                                                                  | M Commit `c861d8a0` 已Push到既有005分支并核实远程SHA                                                                                                                                                                                                                                                                          |
| T13       | 最终Cargo306 passed／11 ignored、focused31；15hash／Sol High fix1、fmt／Clippy／check通过；Rust→TS→P owner5字节一致、TypeScript／CLI1、P6／完整49通过；无真实Key／SDK／资源归零主张                                                                 | M Commit `5fd6b39e`、P Commit `f58b80e3` 均已普通Push并核实远程SHA；Actions `38508300726` completed/success，根49／内部fixture4通过，真实Provider未迁入未执行                                                                                                                                                                 |
| T14       | 最终Cargo323 passed／11 ignored、46 summaries、零warning；11hash及fmt／Clippy／check通过；Sol High两轮scoped复审批准，owned child／descendant、HTTP候选发表与CAS回归通过；工程连接与维护生产接线仍待后续owner                                       | M Commit `a7a8d116` 已普通Push到既有005分支并核实远程SHA；产品联合验收仍保留未勾选项                                                                                                                                                                                                                                          |
| T19       | Agent876 passed／49 skipped／2官方beta；Rust323 passed／11 ignored、fmt／Clippy／check；27+9hash、生成／TypeScript及Sol High fix1批准；真实生产pin／准入／终结仍归T20                                                                               | M `408467ca54ca12558663aba41eff7b748b61e725`；P `3bb729c158f9ac93502e1f7745a593d9702d9607`，普通Push及远程SHA均核实；P49 tests PASS；Actions38540447501 completed/success（根49与独立fixture4；两个真实Provider尚未迁入，其测试未执行）                                                                                       |
| T20       | Agent955 passed／49 skipped／2官方beta；Rust354 passed／18 ignored、46 summaries、fmt／Clippy／check；签名fixture＋生产HTTP R1→R2 1PASS221.15s，V2父退出保留1PASS16.14s；Sol High范围审查批准                                                       | M 0e91541a13e3e260926617311c3ff3e7c94328cc；P 9dcc568fecdbe2f6fb04d5ae2fdcc21af6302e5f，普通Push与GitHub分支SHA均核实；P导入6／完整49通过（641.419s），Actions38602302740 completed/success（精确9dcc SHA），真实Provider未迁入，不声明软件验收                                                                               |
| T21       | 稳定 action/claim、真实 registry/MCPAdapter/官方恢复组件验证；focused155／最终 full977 passed、49 skipped、2既有beta warnings；五SHA冻结，Sol High复审批准                                                                                          | M Commit `6839192247f621e6926a882def513c2fddc996b4` 已普通 Push 到 `origin/005-desktop-agent-product`，实际远程 SHA 精确核实；本任务无 P 源码／契约变更                                                                                                                                                                       |
| T15       | 延迟原生激活及真实 BridgeSession 组件验证；focused10，最终Rust365 passed／18 ignored，fmt／Clippy／check及Sol High审查通过，五SHA冻结                                                                                                               | M Commit `c7b9413fb694f01a9d445556cefb60f001dc282a` 已普通 Push 到 `origin/005-desktop-agent-product`，实际远程 SHA 精确核实；本任务无 P 变更                                                                                                                                                                                 |
| T22       | 生产 task-end／整群审批／精确 owner 结算及双模式 API／PG 联验通过；最终 Agent `1058 passed, 49 skipped, 2 warnings in 1163.62s (0:19:23)`，API575／16skip；37源码测试SHA冻结，Sol High复审批准                                                      | M Commit `a7367e46184eb5f8c8240dd245666b12b2848559` 已普通 Push 到 `origin/005-desktop-agent-product`，实际远程 SHA 精确核实；本任务无 P 变更                                                                                                                                                                                 |
| T28       | 最终浏览器14 passed／49.5s、完整Jest94 suites／528 passed；typecheck／scoped lint／format／生产build通过，六文件摘要／Sol High Approved；fixture与实机边界见任务正文                                                                                | M Commit `253cd0a2` 已普通Push至既有005分支并独立核实远程SHA；无P改动                                                                                                                                                                                                                                                         |
| T29       | Provider159／2skip、P根55、Host427／21ignore、Agent标准1177／51skip通过；候选实际构建验真及Sol High审查通过，真实数据库限制和实机边界见正文                                                                                                         | M `51a4195b`、P源码 `877a0cd` 及CI修正 `0712b1c`／`2235ce9` 均普通Push并独立核实远程SHA；最终Actions `38771048982` 全部成功。此前两次CI失败保留；Rhino当时为notPresent，不属于Rhino验收                                                                                                                                       |
| T30       | Rhino Provider442／0skip、native46、P根70及两次完整PS构建／独立验证通过；两个开发ZIP逐字节相同，Sol High审查通过；T31／实机／Stable仍分别待验                                                                                                       | P 源码 `7b52b216`、CI修正 `4d6388b1`、Manifest字节绑定修正 `26c3f50f` 均普通Push并独立核实 `origin/main` 精确SHA；Actions `38779961600` 在 `26c3f50f` 全部成功：P根70、RFEM159／2skip、Rhino441／1skip／native46、内部fixture6。远端Rhino跳过可选本地候选竞态测试，本地442／0skip另有证据；早期两次CI失败保留，不冒充实机验收 |
| T32       | RFEM精确构建、当前制品八工具与工程后条件、原生安装／凭据／审批／结束／资源结算已验收；最新前端595、浏览器22及专用EndTask1通过，生产构建通过                                                                                                         | P `76ecaaf` 与 M `ba59fb3ba47dc4c59b32765d0dd2bdd7ed273563` 均已推送并精确核实；P原Actions四作业成功；M消费端CI旧输入失败的修复及最新结果另记，T33–T36仍开放                                                                                                                                                                  |
| T33       | 精确Rhino及正常Host更新／加载、累计67工具与3项禁用限制、混合审批及工程后条件验收；最新原生122、Provider498／4skip、精确SDK16、身份14、详情42通过；T34联合矩阵另验                                                                                   | P `9a0c047c40b7ab44da3941b267f52419d7894b43` 已普通推送并精确核实；M本任务提交及远程核验见ledger，不公开Stable                                                                                                                                                                                                                |
| T34       | A/B/C、结束审批／busy、原安装继续／同进程卸载重装、最新015只读工程及同Host重连、原生UI分层验收；Agent161定向／完整1295、Desktop600、Rust515等按实测记录，未执行组合明确保留                                                                         | P增量79b2225及四项Actions成功；M运行修复fd3072e0已推送，本任务验收文档Commit／Push核验见ledger；T35／T36开放                                                                                                                                                                                                                  |
| T35 | 已完成：RFEM 0.1.1、Rhino 0.1.15、正式市场序号 1 经用户批准公开；原字节匿名下载、生产 Host 验签、同 commit 市场及离线缓存、实际安装／配置入口复验通过 | P `af517f7007d40622f40f2338194ed1a43b10cd1a`、M `8ff46fa797eefc55125c8b26c52c37bd67335369` 均已普通 Push 并核实；P 四项 CI 成功；精确发行摘要见本任务正文 |
| T36 | 已完成代码退役与最终验收：旧 Provider 父目录删除，通用凭据／V3 操作为唯一当前入口；Agent1296、Jest602、Rust499通过，真实默认 Host 冷启动及8／70预览复验通过 | 既有格式220文件及无关Todo历史E2E1失败如实保留；两仓库提交／普通Push／远程SHA核验记入ledger，不改变已批准Stable字节 |

初始实施会话未暴露角色参数时，按已批准 TOML 显式派发模型／强度；当前接口已暴露 `agent_type`，直接使用已加载的 od_explorer／od_deep_analyst／od_implementer／od_reviewer／od_verifier 角色，不静默继承或回退。曾发生 pending_init 名额与模型容量限制，按实际 live 状态恢复任务，不据此声称任务完成。最多 3 子智能体，不含主智能体。

## 已定稿的执行方式与可执行拓扑

M固定 `D:/AI/Opendesign`、执行时已有分支；P固定 `D:/AI/opendesign-plugins`、独立Public仓库 `XIAOYUGAN666/opendesign-plugins` 的 `main`。不新增／切换功能分支，不创建额外Git worktree。用户已批准两文档并授权正式实施；按以下DAG及文件owner推进，不再重开设计／计划。

**任务编号只是身份标识，实际按DAG执行。** 以下是一份可直接采用的串行拓扑（允许在满足同样依赖且不同文件owner时并行）：

```text
T01 → T02 → T03 → T04 → T05 → T06 → T09 → T07 → T08
T10 → T11 → T12 → T13 → T14 → T17 → T18 → T19 → T20
T15 → T21 → T22 → T16 → T23 → T24 → T25 → T26 → T27
T28 → T29 → T30 → T31 → T32 → T33 → T34 → T35 → T36
```

每行承接上一行。T04→T05→T06（公开源码仓库建成）→T09（内部builder）→T07（通用制品）→T08（早期Actions）为明确串行链；T29/T30仅后续接入真实builder，无反向前置。T20先于T15/T16，T24真实client联验先等待T16/T22 handlers，生成schema成功不等于HTTP/IPC业务已经支持。

| 任务 | 必须先完成的任务                            |
| ---- | ------------------------------------------- |
| T01  | 无任务前置；先读当前规则／基线              |
| T02  | T01                                         |
| T03  | 无任务前置；先读当前规则／基线              |
| T04  | 无任务前置；先读当前规则／基线              |
| T05  | T04                                         |
| T06  | T04、T05                                    |
| T07  | T06、T09                                    |
| T08  | T06、T07                                    |
| T09  | T04、T05、T06                               |
| T10  | T04、T08、T09                               |
| T11  | T04、T05、T09、T10                          |
| T12  | T11                                         |
| T13  | T01、T04、T05、T12                          |
| T14  | T03、T11、T12、T13                          |
| T15  | T12、T14、T20                               |
| T16  | T12、T13、T14、T15、T20、T22                |
| T17  | T05、T07、T09                               |
| T18  | T03、T17                                    |
| T19  | T01、T13、T17、T18                          |
| T20  | T01、T03、T05、T14、T19                     |
| T21  | T02、T18、T19、T20                          |
| T22  | T02、T19、T20、T21                          |
| T23  | T19、T20                                    |
| T24  | T11、T13、T16、T17、T20、T22、T23           |
| T25  | T24                                         |
| T26  | T13、T17、T24、T25                          |
| T27  | T22、T24                                    |
| T28  | T24、T25、T26、T27                          |
| T29  | T06、T07、T14、T18、T19、T20、T21、T22、T23 |
| T30  | T15、T29                                    |
| T31  | T16、T24、T25、T26、T27、T28、T29、T30      |
| T32  | T31                                         |
| T33  | T31                                         |
| T34  | T28、T32、T33                               |
| T35  | T06、T08、T31、T32、T33、T34                |
| T36  | T31、T32、T33、T34、T35                     |

P01/P02/P03分别在T01/T02/T03，未通过对应probe不修改其关键路径；其余独立模块按表推进。T06早期创建及Push许可已定，T08即验证CI，不等T35。T35公开Stable／正式市场版本收录须用户最后确认；若仅候选通过，停在该确认点并保留相关旧链，T36待正式替代证据后执行，不能为完成清理绕过发布确认。各任务的Goal／接口说明细化行为，依赖表为唯一执行顺序权威。

## Global Constraints

- 开发期采用直接 Breaking Refactor：每任务在测试后检查并删除已完成替代验证、无有效调用者且无后续依赖的旧实现，再清理过期可再生产物、做必要回归、审查 diff、Commit／Push。T36 负责最终退役核查，不是唯一清理时间点；T32／T33 尚需对照验收的新旧工程实现继续保留。清理前核实绝对路径、reparse 边界、活动进程及引用，不删除未结 journal／unknown、当前候选与信任证据、用户源码或凭据；保留有效缓存，不无条件 clean／重装，不新增清理服务或任务阶段。
- 首批工程软件只支持 RFEM `6.14.0013.249` 与 Rhino 8 `8.26.25349.19001`；两包独立版本、锁、环境、构建与验收。
- 一个团队维护的公开 GitHub 插件仓库、一个官方 Stable 市场；P固定为 `D:/AI/opendesign-plugins` → `https://github.com/XIAOYUGAN666/opendesign-plugins`（Public、main、独立历史）。身份与创建权限已确定；T06已创建并核实Public/main源码仓库，不虚构插件发行／Stable结果。
- 正式Stable的source.path固定为同一main中生成的 `./published/<id>`；从批准制品生成完整根/Skills及静态资源，视图和market/snapshot同一Git tree发布、按提交标识读取。开发plugins根的新候选不更新正式视图，Host仍使用签名WindowsRelease；无第二人工身份、无新分支。
- 唯一人工插件身份来自根 `plugin.json`；native 协议第一版为 1，派生 release、市场、Provider build 和 Yak 信息由生成器验证；官方与项目字段不能混写。
- `com.openai` 可选；基础 name/version/author/description 来自标准根。分类按工程设计软件定位生成，不写死 Developer Tools，不重复维护展示事实。
- 包可信提交、原生激活和工程连接分开；安装后默认开启。软件缺失／未启动或缺业务Key不拒绝包安装；RFEM工程连接及八工具需要有效Key。必需secret来源于单一signedschema，普通配置用派生投影；secret只通过独立Host写接口。
- 显式安装成功且同详情仍可交互、缺必需secret才一次自动引导；稍后保持installed/enabled，Rhino无该必需slot不弹。保存Key不等于连接通过，只读验证真实分类、无工程副作用、无付费API高频轮询；busy更换/删除Key拒绝且零副作用。Host 不启动、关闭或重启用户工程软件。
- 所有影响 Agent 行为的普通非敏感配置及 revision 在新逻辑 Run 捕获；当前任务和 HITL 沿原值。凭据失效、断连、hard deny、真实失败仍按现状处理。
- 需要替换资源的普通配置只在旧资源引用结清后 apply。新配置资源尚未就绪时新任务明确准备失败，不套旧值、不进入等待队列、不为此开多个配置运行时。
- 更新／卸载有任务依赖即拒绝、用户结束任务后重试；逻辑引用、调用间隙、HITL、后台 execution 和未知写结果均计入；不自动排队。
- Host 管资产／secret／process；Agent 管 graph、快照、权限／审批；Provider 管声明／工程 API／执行结果；Frontend 管意图／投影。只用窄 typed IPC、认证固定 HTTP、标准 MCP；不跨项目 import。
- 业务密钥只手动输入到 Credential Manager／匿名启动管道；bearer、secret、原始路径／命令／environment 不进入模型、日志、普通 DTO 或 checkpoint。SDK 已获用户认可的直接传值行为保持。
- 独立本机 Skills 导入、Workspace／知识库／附件／子智能体和现有安全账本不退役；不修改知识库子智能体独立实现。
- 当前仅一个本地 Agent 进程的活动引用／短互斥；不新增任务数据库、持久依赖索引、reservation、tombstone、长期 fence 或自研 Runtime／审批／调度。
- 不包含正式生产部署、Docker／PostgreSQL／Redis 生产方案、多 worker、桌面退出后的 Run 恢复、第三方市场、子智能体插件化；许可证调查不是开发 Gate，团队已确认授权。
- 安装 journal、签名／哈希／来源／文件库存、已知撤销、工程 claim／journal 保留。模拟通过、工具成功和工程正确性分别取证。
- 写代码前按适用 AGENTS、当前官方 skill 与锁定源码复核。本计划不升级已选框架；任务 4／5 的小范围 Rust 验证／生成依赖是未来实施提案，批准后确有需要才添加。
- 当前 dirty work 属于用户。M固定当前工作区／当前已有分支，不创建或切换功能分支／额外worktree，不自动搬运、stash/reset/clean／恢复其他文件。任务完成后仅提交已验证的本任务差异；共享文件保留原修改、按hunk stage并审阅staged diff，不用git add -A、不Force Push／改历史。P/main必要Commit／Push和CI已预授权；M不能推送含无关提交的当前分支。本轮不Commit／Push／PR。

## Review Focus

- **配置别名与资源变更**：保存 R2 后 A 的嵌套非敏感值仍为 R1；重启配置不能杀旧服务，B 不调用错配置；更换/删除Key在busy时零副作用、旧Key真实失效不能被快照掩盖。归属 T01／T13／T19／T20。
- **并行待审批与结束半成功**：Stop／Respond／新消息竞争；第一次 state update 后不能越过“结束中”，第二次失败保留引用和安全账本。归属 T02／T22／T27。
- **安装后前置未满足**：缺Rhino/Key均先安装；一次配置引导与稍后正确、空普通配置不受required Key拒绝；未知native apply不虚报完成，保存或getTools不能证明工程认证。归属 T04／T12–T16／T18／T25／T26／T28／T29。
- **无 Codex 展示字段、分类和元数据冲突**：仅标准根仍能展示、安装；错误 client 扩展不篡改根身份、同名工具／Skills 不覆盖；语义工具别名的长名／规范化消歧不随目录成员变化。归属 T04／T11／T18／T23／T25。
- **Stable漂移、大预览与离线信任**：开发main下一候选不改变正式published，混合提交/签名失配拒绝；70工具不挤爆snapshot，预览不可执行、坏缓存不恢复撤销、generation不重复dispatch。归属 T05／T08／T10／T17／T21／T35。

---

## 当前基线、文件地图与命令约定

本计划编写日 2026-10-13，基于本轮实际读取的工作区，而非旧 GitHub checkout。HEAD `603e88ccc7a75a977db477289c55a659cd209979`、分支 `005-desktop-agent-product`；执行前重新查状态／代码，不盲用行号。现有源码确认：`set_plugin_config` 当前返回 InvalidContract；manager/InstallRequest/operation/presentation 仍有固定插件分支；installer 的 native callback 在包 commit 前；registry.replace 撤销旧 descriptor、drain 只看 inFlight；偏好以 connector/generation 绑定；factory/技能目录按物理生命周期重建。这些是目标任务，不是已完成能力。

当前 Rhino pyproject 为 0.1.2；[Provider 架构](../../../apps/backend/plugins/docs/architecture.md)与其他长期文档对历次实机证据有不同时间截面，迁移以当前代码／lock／构建输入和新验收为准，不引用旧计数证明新功能。

**路径前缀：** `M/` = 当前主仓库 `D:/AI/Opendesign/`；`P/` = `D:/AI/opendesign-plugins/`，T06已创建16文件源码骨架与契约副本。远程 `https://github.com/XIAOYUGAN666/opendesign-plugins` 已核实Public／main／独立Git历史，不是M的worktree。各Task的Create为该任务新增目标，是否已存在以实施记录和实际文件为准；Provider、构建器、市场和CI仍须各自任务实现，不能把路径列举当已实现接口。主仓库源码、远程仓库和本机已安装插件目录互不等同。

| 责任／当前已存在路径                                                                                                                         | 本轮核查的职责／计划新增位置                                                                                                   |
| -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| M/apps/desktop/src-tauri/src/plugins/{manager.rs,commands.rs,operation.rs,presentation.rs}                                                   | 包编排／IPC／操作／展示；T11–T16 通用化，保留 operation owner                                                                  |
| M/apps/desktop/src-tauri/src/plugins/host/{types.rs,catalog.rs,trust.rs,download.rs,installer.rs,snapshot.rs,process.rs,agent_connection.rs} | 复用验证／安装／process/HTTP；新增 manifest.rs、marketplace.rs、configuration.rs、secrets.rs、runtime.rs、routines.rs 各司一职 |
| M/apps/desktop/src-tauri/src/plugins/{dlubal_rfem,rhino}/                                                                                    | 当前软件识别、credential／Bridge/Yak；安全原生适配保留，通用职责迁入 Host                                                      |
| M/apps/backend/agent-server/app/agent/plugin_runtime/                                                                                        | types/composition/registry/discovery/catalog/preferences/run_scope/execution_gate；扩展现有模块，不开新 Runtime                |
| M/apps/backend/agent-server/app/security/{auth.py,run_requests.py,approval_resume.py}；app/agent/{agent.py,run_context.py,approval_state.py} | 服务端准入／恢复，冻结引用／结束 intent 接线；不改变 KB 子智能体                                                               |
| M/apps/backend/agent-server/app/agent/params/middleware/approval/；params/skills/                                                            | normalizer/permit/claim/HITL 与官方 Skills 挂载；保留现有安全路径                                                              |
| M/apps/desktop/src/lib/plugins/、src/hooks/use-plugin-lifecycle.ts、src/components/plugins/plugins/                                          | 既有 clients、根级投影、详情／工具页面；沿现有布局通用化                                                                       |
| M/apps/desktop/src/components/{MyAssistant.tsx,chat/approval-presentation.tsx}                                                               | 唯一 Runtime 和审批 owner；属于 dirty work，T27 只编辑已核实的本任务区域，无法区分冲突时停该文件操作                           |
| M/apps/backend/plugins/dlubal-rfem/、rhino/                                                                                                  | 实际独立 Provider、locks、tests、脚本、Rhino native/contracts；T29/T30 先复制验证再退役                                        |
| P/plugins/{dlubal-rfem,rhino}/{plugin.json,skills/,provider/}；P/plugins/rhino/{native/,contracts/}                                          | 目标源码包；Python import root 保持 dlubal_rfem_mcp／rhino_mcp，provider/ 只是 project 层，不是共享 Python 包                  |
| P/.agents/plugins/marketplace.json、P/published/、P/schemas/、P/scripts/、P/.github/workflows/                                               | 目标生成发现、固定 owner 契约副本、编排／CI；无第二人工名单或运行数据库                                                        |

**命令约定：** 每个 Run 明写 cwd，单条命令不串接。Agent 用自己的 `.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider` 或现有 `uv run --frozen`；各 Provider 在自己的 project 根 `uv run --frozen --extra test`。cargo 一次只传一个过滤器／integration target。Jest 使用 `pnpm test --runTestsByPath <files>`，标准 E2E 用现有 Playwright 配置。future tests 的文件由所属任务先创建；Step 1先使新增test/fixture可收集；必要时仅在本任务Files准备最小可导入／可编译签名stub，保留现有unsupported结果，不能用缺模块或缺函数编译错误取代目标断言。初始FAIL必须是指定缺失行为，collect／导入／编译、凭据、端口或依赖故障不算有效红灯。各Step 1代码只列关键断言；其变量是本任务test fixture采集的局部观察值，不是新增DTO字段／工具契约，也不是已经执行的结果。

未来coding固定在M及执行时已有分支；HEAD只记录基线，不checkout旧快照，不为干净状态改变用户文件。执行前与每任务前查status及目标diff；在共享dirty文件只编辑本任务必要区域，保留原内容，无法安全区分时停该冲突操作。其他独立任务可继续；同文件同一时间一个写者。必要Commit只含已验证path/hunk，若既有index含无关内容且无法安全隔离就不提交，不清理他人index。安装/native/live只隔离app data、Thread、工程模型与临时build输出，不隔离Git工作区、不删除日常资源。

## 阶段、依赖与并行边界

| 阶段                 | 任务    | 可验证出口／必要顺序                                                                   |
| -------------------- | ------- | -------------------------------------------------------------------------------------- |
| A 最小验证           | T01–T03 | P01/P02/P03 框架与当前约束证据；分别放行对应运行路径，其他独立模块不用等待全部 A       |
| B 契约与源码仓库准备 | T04–T09 | Host→Agent→消费者的生成链、标准根／独立P与早期建库、内部制品／测试包和CI               |
| C Tauri Host         | T10–T16 | 动态发现、可信包先安装、普通配置／凭据、自动连接、native、维护结算                     |
| D Agent/MCP          | T17–T23 | 未连接配置、真实 discovery、不可变 scope、HITL／Stop／并发／Skills；由相应 A gate 放行 |
| E Frontend           | T24–T28 | typed 客户端与既有单 Runtime／通用界面，确定性 browser 证据                            |
| F 两插件迁移         | T29–T31 | 先 RFEM 独立闭环，再 Rhino native 闭环，主程序脱离源码路径；旧源尚不删除               |
| G 真实验收／清理     | T32–T36 | 精确软件＋新全链、Stable 源切换、替代清理与各 owner 全量回归                           |

```mermaid
flowchart TD
 T01["T01 P01"]
 T02["T02 P02"]
 T03["T03 P03"]
 T04["T04 Host schema"]
 T05["T05 Agent→consumers"]
 T06["T06 公开P仓库/main"]
 T07["T07 通用制品"]
 T08["T08 早期CI"]
 T09["T09 内部builder"]
 T10["T10"]
 T11["T11"]
 T12["T12"]
 T13["T13"]
 T14["T14"]
 T15["T15 Yak"]
 T16["T16 更新/卸载"]
 T17["T17"]
 T18["T18"]
 T19["T19"]
 T20["T20 引用/维护"]
 T21["T21"]
 T22["T22"]
 T23["T23"]
 T24["T24 真实clients"]
 T25["T25"]
 T26["T26"]
 T27["T27"]
 T28["T28"]
 T29["T29 RFEM"]
 T30["T30 Rhino"]
 T31["T31"]
 T32["T32"]
 T33["T33"]
 T34["T34"]
 T35["T35 候选/最后确认/Stable"]
 T36["T36 替代退役"]
 T01 --> T02
 T04 --> T05
 T05 --> T06
 T09 --> T07
 T07 --> T08
 T06 --> T09
 T08 --> T10
 T10 --> T11
 T11 --> T12
 T01 --> T13
 T12 --> T13
 T03 --> T14
 T13 --> T14
 T20 --> T15
 T15 --> T16
 T22 --> T16
 T07 --> T17
 T03 --> T18
 T17 --> T18
 T13 --> T19
 T18 --> T19
 T14 --> T20
 T19 --> T20
 T02 --> T21
 T20 --> T21
 T21 --> T22
 T20 --> T23
 T16 --> T24
 T23 --> T24
 T24 --> T25
 T25 --> T26
 T24 --> T27
 T26 --> T28
 T27 --> T28
 T22 --> T29
 T23 --> T29
 T15 --> T30
 T29 --> T30
 T28 --> T31
 T30 --> T31
 T31 --> T32
 T31 --> T33
 T32 --> T34
 T33 --> T34
 T34 --> T35
 T35 --> T36
```

T01/T02 共用probe helper/fixture，写这些文件时串行；只在各自独立testcase文件可并行，T03 两 Provider 的纯声明审查也可独立。T04→T05→生成消费者及T06必须串行；T06先建已授权公开仓库→T09源fixture→T07自包含构建→T08早期CI/目录生成必须串行，正式Stable发布仍在T35确认。T10 下载/市场与 T17 preview 可在共享契约固定后独立；T11–T16 共享 manager/commands/operation 必须按任务串行，T19–T23 共享 registry/run_scope/approval state 按 owner 串行。UI 与 Provider 独立编码可依据执行时进度并行，但 MyAssistant、schema/generated、同一个 lock 或包版本同一时间只有一个写者。T29→T30→T31 是迁移顺序；两软件最终验收可在隔离环境独立，T35/T36 等相关证据齐备。没有固定子智能体数量或分工。

## 跨仓库契约与失败边界

1. 主仓库先导出 Host/native/config schema（T04），Agent 只导入 Host 配置 consumer，导出自己的 control/API（T05）。Rust consumer 从 Agent schema 生成，Frontend 从两 owner 生成 TS；P/schemas 只接收带摘要／owner 版本的发行副本（T06），不是手写权威或 runtime 跨 import。
2. P 的根身份与 Provider typed tool/config/startup 声明共同生成 release/inventory/preview（T07）；生成值与根交叉校验，不让两处人工维护版本。兼容版本区分 native extension、Host IPC、Agent control、Provider startup；现有 V1/V2 是当前类型，新增 typed DTO 命名见各任务，Spec 7.6 数值是设计示例，出货由当前 owner schema 严格匹配，不能默默借旧协议接受新字段。
3. P 的独立 build/verify、真实软件证据、receipt 签名和匿名复验完成后才能生成市场（T08/T35）；M 下载与安装只引用该可信 binding。无需 P 源码存在才能启动已安装制品（T31）。
4. 在当前分支及隔离测试数据目录上逐项接线，失败保留原完整安装、旧 UI 路径和未结证据；正常开发入口仅在新链验证后切换。临时开发接线不形成长期双市场、双人工 Manifest 或旧数据 fallback。
5. 未通过 P01/P02 时不换对应 Agent 行为；未通过真实构建声明模式／Key门槛验证时不开放对应连接与工程分发；native 不确定则 pending/repair，不提交虚假 ready；未知工程结果不释放保护。
6. 实机验收失败就不发布该包、不删其旧源。外部市场发布失败保留最近可信目录；配置／secret 清理失败读回逐项结果，不能把不可逆操作描述成已回滚。

## 验证命令与文件核对约定

本轮只读核对以下命令／路径，不执行T01–T36。未来fixture端口／用户进程冲突须保留用户进程，使用现有可配置测试端口或等条件满足；不杀用户进程、不把启动失败算红灯。各Task Command cwd和Step 2／4给出focused目标；多Cargo integration target分别执行，不拼接多个filter。新增test先在Files指定owner创建可收集的测试，引用前序Create的Modify均是未来修改，不是假称当前已存在；P下Modify必须有T06–T09生成或T29/T30复制来源。

| Owner与cwd                                           | 已核实命令／约束                                                                                                                                                                                                                                                                                                  |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop `M/apps/desktop`                             | `pnpm test --runTestsByPath <该任务列出的真实__tests__文件>`；pnpm直接传script参数，不额外插入`--`。Jest30/Next配置testMatch为src下__tests__；错误path／collect不算有效红灯                                                                                                                                       |
| Desktop browser `M/apps/desktop`                     | `pnpm exec playwright test tests/e2e/plugin-management.spec.ts tests/e2e/skill-catalog.spec.ts`；审批专项 `pnpm exec playwright test tests/e2e/approval-presentation.spec.ts`。当前playwright.config.ts workers=1/fullyParallel=false，并启动现有Agent/API fixture；不套knowledge专用配置                         |
| Agent `M/apps/backend/agent-server`                  | 每Task的`.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q <files>`；full=`uv run --frozen python -m pytest -q`。T34重复测试的三个integration文件分别由T19/T20/T22创建；T36源码独立性断言归 Agent 自有 tests/settings/test_plugin_retirement.py；工具别名 inventory 使用 tests/fixtures/approved-plugin-tool-names.json（已批准 Stable preview 的测试专用派生，非运行时目录）                                                                            |
| Tauri `M/apps/desktop/src-tauri`                     | `cargo test --test <该任务.rs去扩展名>`；owner full依次`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`、`cargo check`。共享dirty文件的fmt失败只定位，不全目录write格式化                                                                                                           |
| P根 `D:/AI/opendesign-plugins`（未来）               | stdlib unittest的-s tests／-p参数对应T06/T07/T08 Files；无根Python项目／共享venv。crypto验证通过T09独立fixture环境的工具CLI，后续真实Provider仍独立                                                                                                                                                               |
| RFEM Python `P/plugins/dlubal-rfem/provider`（未来） | `uv lock --check`；`uv run --frozen --extra test python -m pytest -q`；`uv run --frozen --extra test ruff format --check dlubal_rfem_mcp tests scripts`；`uv run --frozen --extra test ruff check dlubal_rfem_mcp tests scripts`；`uv run --frozen --extra test mypy dlubal_rfem_mcp`。T03此前在M当前RFEM项目验证 |
| Rhino Python `P/plugins/rhino/provider`（未来）      | `uv lock --check`；`uv run --frozen --extra test python -m pytest -q`；`uv run --frozen --extra test ruff format --check rhino_mcp scripts tests`；`uv run --frozen --extra test ruff check rhino_mcp scripts tests`；`uv run --frozen --extra test mypy rhino_mcp scripts`。T03此前在M当前Rhino项目验证          |
| Rhino native `P/plugins/rhino`（未来）               | `dotnet test native/tests/RhinoMcpBridge.Tests.csproj`；`dotnet build native/RhinoMcpBridge.csproj -c Release --locked-mode`。global.json与native/contracts同级，保持当前锁定SDK8.0.100/latestFeature和两TFM；不要错误放到provider/导致dotnet根找不到它                                                           |
| Contract owners                                      | Tauri export→Agent已有datamodel-code-generator生成Host consumer→Agent OpenAPI/JSON Schema export→Rust/TS消费者→P固定发行副本，按T04/T05/T06串行。T11或T23扩展owner后重生成/检查对应contract；不得手修generated                                                                                                    |
| 文档 `M/`                                            | `pwsh -NoProfile -File scripts/check-docs.ps1`、`pwsh -NoProfile -File scripts/tests/check-docs.ps1`，受影响path `git diff --check`；当前两文档untracked要另用NUL/no-index whitespace check。历史checker自测fixture问题不归插件任务修复                                                                           |

T24除了Jest还复用T17的authenticated control API测试、T16的Host IPC/operation tests及T22的task-end集成，确认client与真实handlers同contract；fixture/mock通过不冒充真实HTTP／IPC。T34的Agent focused命令为 `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_logical_scope.py tests/integration/test_plugin_maintenance_race.py tests/integration/test_plugin_task_end.py`（Agent cwd），native/live按T32/T33已验新制品执行。T36两项源码／第三名字断言分别归`M/apps/backend/agent-server/tests/integration/test_plugin_graph_factory.py`、`M/apps/desktop/src-tauri/tests/plugin_manager.rs`，命令沿上表，不能声称测试已存在或已执行。

## 公共接口命名与权威

下列是**本计划拟新增／替换接口**，不是当前存在声明。每个接口在标注任务定义；下游只使用同一生成／导入结果。

| 定义任务 | 权威文件与下游名称                                                                                                                                                                                                                                                                               |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| T04      | Host manifest.rs/types.rs：PluginManifestV1、NativeExtensionV1、VerifiedPluginManifest、PluginConfigurationV1、PluginViewV2／HostContractV3；主身份 String 经 valid_domain_id 校验                                                                                                               |
| T05      | Agent types.py：InstalledPluginPublicationV1、HostSnapshotV2/ConnectorDescriptorV2、PluginToolsV2、ToolPreferenceV2/ToolPreferencesUpdateV2、MaintenanceRequestV1/MaintenanceCompletionV1/MaintenanceDecisionV1、EndTaskRequestV1/ResultV1；PluginIdentityV2 包含稳定 source identity＋packageId |
| T05      | Agent 输出 schema/plugin-runtime.openapi.json 与新增 schema/plugin-runtime.schema.json；Host 的新 agent_contract_generated.rs 由 typify 导入该快照；Frontend 延用 generated/agent-contract.ts                                                                                                    |
| T13      | Host configuration.rs：get_configuration／save_configuration；PluginConfigurationV1 含 values、revision、effectiveResourceRevision、pendingApply；secret slots 独立且不返回值                                                                                                                    |
| T19      | Agent run_scope.py：FrozenPluginConfiguration、LogicalPluginScope、capture_logical_scope／resolve_logical_scope；FrozenPluginConfiguration 持有安全 ordinary_configuration/configuration_revision、工具／偏好与 release/Skills 引用                                                              |
| T20      | registry.py：acquire_scope／release_scope／begin_maintenance／finish_maintenance；release scope 删除活动引用，未结工程状态由已有 owner 提供                                                                                                                                                      |
| T22      | approval_resume.py：ApprovalResumeCoordinator.end_task；ApprovalStateClient 使用官方 SDK 受限更新／读回；客户端仅 Thread＋checkpoint＋interrupt IDs＋requestId，不传消息／goto                                                                                                                   |

Host 紧凑 snapshot 保持现有 64 KiB request 上界，安装资料按插件通过固定 host-only publication route 独立提交，单份 preview/config/签名身份资料上界 4 MiB、完整 canonical digest 校验。不把 Rhino 70 工具塞入 descriptor，也不传完整 tool schema 作为启动消息。UI 无发布 authority。Skills 内容沿现有 skill-runtime 的有界传输，不增加共享私有文件通信。T05/T17 包含边界测试，过量明确拒绝而非截断。

## 阶段 A：必要的最小技术验证

### Task 1 / T01：P01 官方准入、配置冻结与引用竞争探针

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** 无前置产品改动；证明锁定 Server/GraphFactory 能支持 A/B/C、普通配置深冻结、同 Thread reject 和维护竞争，产物只在 tests 中。

**Files:**

- Create `M/apps/backend/agent-server/tests/support/plugin_system_probe.py`
- Create `M/apps/backend/agent-server/tests/fixtures/unified_plugin_probe.py`
- Create `M/apps/backend/agent-server/tests/integration/test_plugin_snapshot_feasibility.py`
- Read `M/apps/backend/agent-server/app/{security/auth.py,security/run_requests.py,agent/agent.py,agent/run_context.py,agent/plugin_runtime/run_scope.py}`
- Reuse `M/apps/backend/agent-server/tests/support/agent_server_process.py`

**官方接点／Interfaces:** probe 只用 running_agent_server、官方 create_agent/AgentMiddleware、ServerRuntime、SDK runs.create/stream、Command(resume)、独立 InMemory state 与 MCP fixture。T01 在 support 定义 `async run_snapshot_probe(case: str) -> dict[str, object]`，case 限 A/B/C/reject/ordinary-config/pending-resource/maintenance-race/terminal-state；返回 admission/factory/checkpoint 的逻辑 ID、配置值/revision、工具选择、资源计数与 dispatch 观察，供 T02 与后续回归使用。test-only scope 是接口实验，不替代产品 Runtime。

- [x] **Step 1：编写 test_same_thread_next_message、test_hitl_resume_keeps_scope、test_concurrent_disable_retains_old_resource、test_nested_ordinary_configuration_is_frozen、test_resource_configuration_does_not_restart_active_provider、test_rejected_admission_releases_only_its_reference、test_terminal_success_error_cancel_and_hitl_release_correctly。** 采用事件 barrier 固定时序，不用 sleep 猜竞争；普通配置仅 synthetic `units=mm/m`，不是虚构真实 Provider 字段。核心断言：

```python
assert a["ordinary_configuration"] == {"units": "mm"}
assert resumed["logical_run_id"] == a["logical_run_id"]
assert b["configuration_revision"] == 2 and not b["has_disabled_plugin"]
assert observed["old_resource_stopped"] is False
```

- [x] **Step 2：Run（M/apps/backend/agent-server）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_snapshot_feasibility.py`。先保证probe可导入，初始应因上述冻结／引用行为断言失败；原产品 live-reload 行为不能记作符合目标。
- [x] **Step 3：实现 test-only run_snapshot_probe。** 用官方 Auth 原位 config.configurable reference→factory→middleware checkpoint；测试排队后保存、resume 新物理 run_id、descriptor disable、拒绝请求、缺资源；原位 dict 不用可变别名。先证明接口承载／受控互斥，再把需要落地的行为交给 T19/T20，零正式 runtime 模块或真实软件动作。
- [x] **Step 4：重复同命令并运行既有 test_run_requests.py、test_graph_factory_access_context.py、test_effective_run_context.py。** 预期目标断言 PASS、无外部动作／日常 state；所有允许入口与 reserved-field 注入都有记录。 Run（本任务Agent cwd）：`./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_snapshot_feasibility.py tests/agent/test_run_requests.py tests/agent/test_graph_factory_access_context.py tests/agent/test_effective_run_context.py`，预期PASS。
- [x] **Step 5：审阅证据并关闭 P01。** 实际证据（2026-10-13）：11项真实本地Server HTTP探针覆盖A/B/C、ordinary nested HITL resume、新消息、双job阻塞后的queued admission、schema/state/update无新引用或MCP连接、四允许HTTP入口及保留字段注入、确定409拒绝对账、维护互斥与success/error/cancel/HITL引用。指定focused命令31 passed/1既有MCP beta warning；最终Agent full `uv run --frozen python -B -m pytest -p no:cacheprovider -q` 为749 passed/49 skipped/2既有beta warnings（隔离临时state，live付费开关关闭）。删除准入deepcopy的负向控制真实触发nested9与冻结3不符，恢复后通过；Sol High复审通过。默认dev单job会阻塞跨Thread探针，因此已有test启动器仅新增可选jobs_per_worker，使用官方CLI2jobs参数，不改产品配置。此Gate仅证明框架接点，不证明T19/T20产品路径已实现；未知请求结果不得按分页空结果或超时释放。 写入测试结果的真实命令/锁定版本／case 观察；若官方排队拒绝无法判定接纳，保持引用并查询的方案须可证，不按超时释放。T19/T20 只能在该 gate 的接点可行后实施，probe 不宣称产品已实现。

### Task 2 / T02：P02 当前审批终结、Auth 与 Workspace 结算可行性

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T01 support；在真实本地 Server HTTP 上证明 approve/reject/cancel/END、并行审批及受限内部 state-write。当前 auth 的 runtime principal 只可读 Thread，不能直接调用普通 update_state；这是本任务必须覆盖的真实约束。

**Files:**

- Modify `M/apps/backend/agent-server/tests/support/plugin_system_probe.py`（T01计划新增）
- Modify `M/apps/backend/agent-server/tests/fixtures/unified_plugin_probe.py`（T01计划新增）
- Create `M/apps/backend/agent-server/tests/integration/test_plugin_end_feasibility.py`
- Read `M/apps/backend/agent-server/app/security/{auth.py,run_requests.py,approval_resume.py}`
- Read `M/apps/backend/agent-server/app/agent/approval_state.py`
- Read `M/apps/backend/agent-server/app/workspace_runtime/{session.py,approval_resume.py,workspace_draft.py}`

**官方接点／Interfaces:** support 定义 `async run_approval_probe(case: str) -> dict[str, object]`，case 为 approve/reject/stop-running/abandon-pending/parallel/stop-respond-race/partial-end/auth-write/workspace-draft。consume T01 隔离 fixture；produce 当前 writer node、checkpoint ID、完整 interrupt/tool-call 群、消息配对、scope ending、claim 保留及资源结算观察。as_node 由当前官方 graph inspection 确认，不猜 middleware node 名。

**必要回归范围：** `M/apps/backend/agent-server/tests/agent/test_knowledge_subagent_fixture.py` 的既有协议测试仅修正流监听完成条件：等待同一 tool call 的 native finished 和 child values 回执，保持所有原有身份／结果／计数断言；不修改知识库或子智能体实现。当前生产 UI ordinary state hook 的允许行为须作为负向现状记录；受限 ASGI fixture 的 UI 拒绝不冒充产品已修复。Workspace Task draft 缺少放弃接点时保持 ending/busy 和草稿，后续 T22 必须在真实 owner 补齐并验收，不能用 commit 代替放弃。

- [x] **Step 1：新增 test_cancel_does_not_consume_hitl、test_reject_can_continue_model、test_abandon_pairs_only_undispatched_tool_calls、test_parallel_stop_respond_is_serial、test_partial_end_blocks_new_message、test_runtime_cannot_write_arbitrary_state、test_end_preserves_workspace_draft_owner。** 先读当前 auth/请求边界，按 Root build_agent_graph 的真实 topology 做确定性 fixture；只读模拟 API，避免 E2B/模型费用。断言：

```python
assert observed["unrestricted_runtime_update_status"] == 403
assert abandoned["dispatch_count"] == 0 and abandoned["next"] == []
assert partial["scope_phase"] == "ending" and not partial["new_message_accepted"]
assert observed["execution_claims_deleted"] == 0
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_end_feasibility.py`。红灯必须指向消息未配对、pending 未消除、越权写或结束竞争；记录 HITL success/interrupt 状态，不能假定 cancel 支持它。
- [x] **Step 3：只在 fixture 实现官方受限结束实验。** 先 server-held cancel ToolMessage/status=error 更新，再 update_state(values=None,as_node=END)；用已有 coordinator 的 Thread 串行点保存 ending intent。探针验证 loopback request 的精确 Thread/checkpoint/阶段/patch digest 可经现有 ASGI boundary 标记、官方 Auth hook 放行该唯一内部写；普通 runtime／UI state update 仍拒绝，不能开放通用 runtime 写、worker 私有 API或客户端 goto。生产桥接归 T22。
- [x] **Step 4：同命令绿灯＋既有 test_approval_resume_boundary.py、test_workspace_approval_resume.py、test_approval_gate.py。** 断言两次 update 中间失败、重复 end、partial Respond 都不重复 dispatch；已完成 ToolMessage/claim/其他 Thread grants 不修改。END 绕过 after_agent 时，确认现有 Workspace draft/执行环境 owner 的安全结算接点；不能只清 plugin ref。 Run（本任务Agent cwd）：`./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_end_feasibility.py tests/agent/test_approval_resume_boundary.py tests/agent/test_workspace_approval_resume.py tests/agent/test_approval_gate.py`，预期PASS。
- [x] **Step 5：关闭 P02 的接口／权限可行性 gate。** 实际证据（2026-10-14）：真实Root图和公开SDK验证整群批准／拒绝、pending END、Stop/Respond竞争、partial end安全保留及Thread创建supersteps越权拒绝；当前success-HITL物理Run的官方cancel返回404，pending interrupt保留。工具ID复用的负向回归先发现0条新取消回执，按当前AI group配对后恢复2条且零额外dispatch；最终full `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q` 为757 passed/49 skipped/2既有beta warnings，指定focused47 passed、原协议回归1 passed、Ruff通过，Sol High审查通过。生产UI普通state写目前仍允许，与guarded fixture拒绝分开记录；Workspace真实seal_pending_draft后缺少公开Task草稿放弃接点，保持409 busy/ending/draft，未执行commit或END。T22必须补受限生产桥接及真实owner结算并再次验收；本Gate不把该缺口写成成功。审查Minor：cancel负向断言仍接受非403的其他错误码，T22应收紧为404/completed类别并纳入最终审查。真实App停止分支尚属T22；不可结算的外部动作继续busy/unknown，不私改framework，不阻独立市场工作。

### Task 3 / T03：P03 两 Provider 的 metadata 与 execution 观察探针

**Command cwd:** `RFEM=M/apps/backend/plugins/dlubal-rfem；Rhino=M/apps/backend/plugins/rhino；分别执行，不共享环境`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** 两包当前独立环境；分开证明声明注册能力、当前 managed bootstrap 的缺密钥／Bridge 约束和后台执行结算来源。

**Files:**

- Create `M/apps/backend/plugins/dlubal-rfem/tests/test_metadata_feasibility.py`
- Create `M/apps/backend/plugins/rhino/tests/provider/test_metadata_feasibility.py`
- Read `M/apps/backend/plugins/dlubal-rfem/dlubal_rfem_mcp/{core/config.py,core/server.py,core/operation_control.py,rfem/session.py,rfem/execution.py,managed_bootstrap.py}`
- Read `M/apps/backend/plugins/rhino/rhino_mcp/{server.py,bridge.py,managed_bootstrap.py,__init__.py}`
- Reuse `M/apps/backend/plugins/dlubal-rfem/tests/test_operation_control.py`
- Reuse `M/apps/backend/plugins/rhino/tests/provider/test_result_unknown.py`

**官方接点／Interfaces:** consume 当前 typed registrations、MCP Client/FastMCP、RFEM ExecutionManager.unfinished/status 与 Rhino BridgeResultUnknown；produce 每包的真实 Tool census/digest、Application/Bridge dispatch 次数、startup 缺条件失败与 running/unknown 事实。不 import sibling Provider；两包 test-only lazy registration fixture 保持真实 tool declaration。

- [x] **Step 1：test_tool_declarations_need_no_engineering_connection、test_missing_business_key_does_not_become_mcp_bearer、test_background_execution_is_busy_after_call_returns、test_unknown_write_is_not_settled、test_sdk_constructor_rpc_count_and_verification_timeout、test_vendor_access_restriction_is_not_invalid_key。** 声明 fixture 断言 SDK Application／Bridge 实际连接 spy 为零；独立认证 fixture 则用合成 gRPC 结果核锁定 SDK 构造请求计数、无显式 timeout 的同步 RPC、15秒响应预算与底层未取消时保留 busy；RFEM names=现有八工具、Rhino census=70/4/2（resource 与 template 分开统计），未结 execution 即使 MCP call 结束仍 busy；包含stdout ready后状态帧、重复/迟到sequence、reader EOF不可当idle的可行性实验。

```python
assert (rfem_tool_count, rhino_tool_count, rhino_resource_count, rhino_prompt_count) == (8, 70, 4, 2)
assert application_constructions == bridge_dispatches == 0
assert background_running_after_reply and unknown_blocks_maintenance
assert no_key_engineering_dispatches == 0 and verification_uses_no_mutating_tool
assert verification_timeout_keeps_busy and ambiguous_vendor_restriction_is_preserved
```

- [x] **Step 2：Run 各自 cwd：** RFEM `uv run --frozen --extra test python -m pytest -q tests/test_metadata_feasibility.py tests/test_operation_control.py`；Rhino `uv run --frozen --extra test python -m pytest -q tests/provider/test_metadata_feasibility.py tests/provider/test_result_unknown.py`。当前 strict envelope 拒绝缺 key/Bridge 是必须记录的负向现状，不改为假的通过。
- [x] **Step 3：在两包 test fixture 中验证 lazy engineering session＋真实 registrations。** list_tools/list_resources/list_prompts 不建 Application，不读 INI/default key；缺 Key 的 engineering 分发在调用前失败，SDK 构造及业务 API 请求为零；MCP bearer 不替代业务 Key。另用现有 SDK／诊断／process-tree 的 fixture 核只读验证清理，不把 asyncio.timeout 当底层 RPC 已停止，不新增正式验证 worker。用现有 journal/control/client 的 running/unknown 实验确定可查询、可结算事实；不增加脚本 worker／任务调度。
- [x] **Step 4：上述 probe 及既有 managed_bootstrap/MCP auth/catalog tests PASS。** 记录声明层可行与当前启动层缺口；测试替身 discovery 不算正式包 metadata 启动验收，T29/T30 必须再用实际 self-contained 制品验证构建声明模式无 Key／无软件；普通 UI 使用签名预览，不要求缺 Key 时启动工程服务；RFEM 工程 bootstrap 仍要求手动 Key。
- [x] **Step 5：关闭 P03 框架／适配可行性 gate。** 实际证据：2026-10-13 两包声明/执行/SDK/状态序列探针通过；RFEM 142 passed / 2 skipped，Rhino 393 passed / 14 既有 warnings。首轮 Rhino 原生测试宿主因陈旧 build 认证失败，重建自有测试产物后原例及 full 通过。另从 Tauri cwd 实际运行 `cargo test --locked --test plugin_lifecycle real_provider_bootstrap_is_idempotent_and_stops_owned_process -- --exact` 和 `cargo test --locked --lib process_tree::tests::closing_the_job_reaps_a_windows_descendant_tree -- --exact`，各1 passed。Sol High 复审通过；组件可行性不证明 fixed read-only 验证→超时→Host安全清理已经接线，后续 T14/T18/T20/T29 保留该完整验收。 若 Rhino 无独立持久 execution status，明确以当前 Bridge in-flight/unknown 和 Agent attempt 为依据，补的最小 lifecycle expression 归 Provider owner；禁止 inFlight=0 冒充未知结果已结算。未闭合结算不放维护。

## 阶段 B：统一格式与官方源码仓库准备

### Task 4 / T04：标准 Manifest、Host native/config typed authority

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** 批准 Spec；可以与 A 的独立 probes 并行。使最小标准根和 native extension 可独立验证、导出；com.openai 不成为必需依赖。

**Files:**

- Create `M/apps/desktop/src-tauri/src/plugins/host/manifest.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/{types.rs,mod.rs}`
- Modify `M/apps/desktop/src-tauri/src/plugins/commands.rs`
- Modify `M/apps/desktop/src-tauri/tools/export_plugin_contract.rs`
- Modify `M/apps/desktop/src-tauri/Cargo.toml`；`M/apps/desktop/src-tauri/Cargo.lock`
- Create `M/apps/desktop/src-tauri/tests/plugin_manifest.rs`
- Modify `M/apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`（仅新 Host 源文件的 reviewed inventory，不放宽 IPC 命令）
- Create `M/.gitattributes`（本任务新 schema 的逐文件字节保留规则；现有签名 Skills 资源仅保留原签名字节，已有文件则合并）
- Modify `M/apps/desktop/src-tauri/resources/skills/rfem-timber-engineering/{SKILL.md,references/rfem-execution.md,references/task-routing.md}`（既有签名资源的换行字节纠正；文本、catalog、签名与 Skills 实现不变）
- Modify `M/apps/backend/agent-server/skills/rfem-timber-engineering/{SKILL.md,references/rfem-execution.md,references/task-routing.md}`（对应 source 保留相同原签名字节，不改指令内容或独立导入能力）
- Modify `M/apps/desktop/docs/tauri-engineering.md`（静态 owner 契约、导出方式与未接线边界）
- Create `M/apps/desktop/src-tauri/resources/plugins/schemas/agent-plugins-1.0.0.schema.json`
- Create `M/apps/desktop/src-tauri/resources/plugins/schemas/host-contract.v3.schema.json`（typed exporter 生成）
- Create `M/apps/desktop/src-tauri/resources/plugins/schemas/native-extension-v1.schema.json`
- Create `M/apps/desktop/src-tauri/resources/plugins/schemas/plugin-configuration.schema.json`

**官方接点／Interfaces:** produce `parse_plugin_manifest(bytes: &[u8]) -> Result<VerifiedPluginManifest, PluginError>`、`validate_configuration(schema: &Value, values: &Value) -> Result<Value, PluginError>` 、`derive_configuration_rules(schema: &Value, slots: &[SecretSlotV1]) -> Result<ConfigurationRules, PluginError>` 和 NativeExtensionV1／PluginConfigurationV1；ConfigurationRules 的 ordinary_schema／required_secret_fields 从单一 Provider schema 派生，不是第二人工 schema。Host typed 定义 SecretSlotV1（fieldId/componentId）、SecretSlotStatusV1（关联字段、派生 requiredForEngineering、configured、revision、status）和 PluginConnectionStateV1；PluginViewV2.connectionSettings 只含这些安全投影，不含值；Rust typed source→schemars 输出 native/config/IPC及既有市场envelope扩展：StableViewInventoryV1（packageId/sourcePath、规范相对file path/length/sha256）和 SignedMarketplaceV1 的 views 列表；inventory从批准制品派生，不是第二身份清单。VerifyPluginConnectionRequestV1在此HostContractV3先声明，handler归T11/T14；P与T10均消费同一导出schema，不能在T08手写另一envelope模型。标准 schema 固定官方 1.0.0 原始字节及摘要；不把 extension 内字段说成官方支持。

- [x] **Step 1：test_standard_root_without_codex_extension、test_unknown_required_native_protocol_rejected、test_manifest_receipt_identity_must_match、test_schema_external_refs_rejected、test_required_secret_applies_only_to_engineering_phase、test_secret_requirement_matches_signed_schema、test_unsupported_cross_secret_condition_rejected。** 对比带／不带 com.openai 的 identity 一样；portable parser 按官方 1.0.0 正文报告并忽略未知根字段／非对象 extensions，不校验未实现 namespace 的值，未知扩展不授 native 权，根 `skills` 不获得发现语义。团队 Stable 构建／receipt 校验严格拒绝这些非规范原根；两种边界分别测试，原根仍保留供签名绑定，不修改官方 schema。根版本／inventory 对齐。

```rust
assert_eq!(with_codex.identity, without_codex.identity);
assert!(unknown_required_protocol.is_err());
assert!(external_reference_configuration.is_err());
assert!(ordinary_empty_object_valid && required_secret_fields == ["dlubal-api-key"]);
assert!(missing_secret_blocks_engineering && !missing_secret_blocks_package_validation);
```

- [x] **Step 2：Run（M/apps/desktop/src-tauri）** `cargo test --test plugin_manifest`。预期先因 parser/目标规范约束未实现 FAIL；不能用手写 fixture validator 宣称正式 native 已支持。
- [x] **Step 3：实现上述 signatures、NativeExtensionV1 与 HostContractV3 的 declared request/view types。** 将 Cargo 增量限定为未来必要的 `jsonschema = "=0.58.6"`（关闭默认 HTTP/file resolver），官方 validator 编译受信 bundled schema、拒绝外部 $ref／schema 网络 I/O，错误只传安全 category。复用平台／版本／入口／digest 类型，native routine kinds 仅 managed-provider/rhino-yak-bridge，未知要求准确不兼容。Provider configuration schema 仍是 Provider typed authority，Host 只验证／存储。保留 full required Key；derive 的普通投影移除 secret 及其 required、保留普通字段约束，拒绝 secret 输入普通接口；secret 类型/required 与 native slot 关联严格一致。不支持的跨 secret 条件在构建拒绝，不能临时忽略。密码注解不是安全存储实现；native 入口路径只在签名安装资产内解析，Stable 源码视图不作为启动根。
- [x] **Step 4：同 test PASS；** `cargo run --features build-tools --bin export_plugin_contract -- --v3` 输出 HostContractV3 并包含标准根 fallback／配置请求。默认无参数导出保留现有 HostContractV2，T05 显式消费 V3；既有客户端在 T24/T31 联验前继续工作。执行前核对 rustc/MSRV/lock，新增库不兼容时只暂停本任务依赖选择，不批量升级 Tauri／Agent 框架；校验者不打印输入 credential。
- [x] **Step 5：独立审阅导出文件和 lock diff。** native schema 与 typed source 一致，原 release/signature chain 未重定义；宏／生成契约的新文件纳入本任务验证，无第二插件规范。

### Task 5 / T05：Agent control authority 与生成消费者

**Command cwd:** `Agent=M/apps/backend/agent-server；Tauri=M/apps/desktop/src-tauri；Desktop=M/apps/desktop；各Run按owner切cwd`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T04 的 Host/config schema；固定安装预览、普通配置引用、maintenance 与 end intent 的跨 owner typed 边界，不先实现业务路径。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/types.py`
- Modify `M/apps/backend/agent-server/scripts/export_plugin_runtime_openapi.py`
- Modify `M/apps/backend/agent-server/schema/plugin-runtime.openapi.json`
- Create `M/apps/backend/agent-server/schema/plugin-runtime.schema.json`
- Create `M/apps/backend/agent-server/app/agent/plugin_runtime/host_contract_generated.py`
- Modify `M/apps/backend/agent-server/tests/agent/test_plugin_contract_schema.py`
- Modify `M/apps/desktop/scripts/generate-plugin-contracts.mjs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/mod.rs`
- Create `M/apps/desktop/src-tauri/src/plugins/host/agent_contract_generated.rs`
- Create `M/apps/desktop/src-tauri/src/plugins/host/secrets.rs`
- Create `M/apps/desktop/src-tauri/src/plugins/host/agent_contract_validation.rs`
- Create `M/apps/desktop/src-tauri/resources/plugins/schemas/agent-control.schema.json`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/types.rs`（仅配置／secret-slot revision 的同源安全整数上界）
- Modify `M/apps/desktop/src-tauri/resources/plugins/schemas/{plugin-configuration.schema.json,host-contract.v3.schema.json}`（typed exporter 重生成）
- Modify `M/apps/desktop/src-tauri/tests/{plugin_contracts.rs,minimal_ipc_surface.rs}`（消费者边界与实际源码 inventory）
- Modify `M/apps/backend/agent-server/{pyproject.toml,uv.lock}`（锁定既有 jsonschema-rs 的显式直接依赖，不更新已有包）
- Create `M/apps/desktop/src/lib/plugins/generated/{agent-contract.schema.json,host-contract.v3.ts,host-contract.v3.schema.json}`；Modify `M/apps/desktop/src/lib/plugins/generated/agent-contract.ts`（全部由官方生成链派生）
- Modify `M/apps/desktop/src-tauri/Cargo.toml`；`M/apps/desktop/src-tauri/Cargo.lock`

**官方接点／Interfaces:** consume T04 schema，当前 datamodel-code-generator 导入 config subset 为 Pydantic consumer；produce 前文 InstalledPluginPublicationV1/HostSnapshotV2/PluginToolsV2/ToolPreferenceV2/ToolPreferencesUpdateV2、RFEMDiagnosticV2（operationId/expectedGeneration/expectedRevision/expectedSecretRevision/kind=applicationInfo）和 DiagnosticResponseV2（安全status/failureCategory、匹配resource/secret revision，不含上游明文），固定既有 diagnostics/rfem 路径可接受Host认证的新只读意图；旧UI诊断facade在切换前保留，新字段来自同owner生成而非手写客户端；MaintenanceRequestV1/MaintenanceCompletionV1/MaintenanceDecisionV1、EndTaskRequestV1/ResultV1。fixed routes：host PUT /plugin-runtime/host-snapshot、PUT /plugin-runtime/installations/{package_id}、POST /plugin-runtime/packages/{package_id}/maintenance（begin）、PUT 同路径（finish，MaintenanceCompletionV1）；UI GET /plugin-runtime/packages/{package_id}/tools、PUT 相邻 tool-preferences、POST /plugin-runtime/threads/{thread_id}/end。续期、status 和鉴权沿当前入口；ConnectorDescriptorV2只提供安全secretRevision/工程状态引用，无secret值，新诊断role不是普通UI工具执行权限。publish body 4 MiB；compact snapshot 64 KiB；字段版本由 typed source 导出；本任务还定义PreferenceResponseV2（revision＋ToolPreferenceV2列表），消费者不手写另一选择类型。publication/schema/body边界测试在T05先验证模型/生成层；真实HTTP handler/角色/上界的绿灯归T17，不能把未实现route的404当T05失败。

- [x] **Step 1：test_generated_controls_preserve_owner、test_publication_over_limit_fails_closed、test_configuration_snapshot_contains_no_secret、test_control_consumer_matches_python_schema、test_required_secret_status_is_generated_without_plaintext、test_saved_secret_does_not_imply_engineering_ready。** 校验 package/source/release/config revision 必须一致，重复 ID／不安全 endpoint／用户注入 authority 拒绝；只声明 endpoint 本身不开放未实现调用。

```python
assert host_contract_digest == imported_contract_digest
assert not secret_values_in_publication_or_checkpoint
assert generated_required_slot == "dlubal-api-key" and stored_unverified_is_not_connected
assert publication_limit == 4 * 1024 * 1024 and snapshot_limit == 64 * 1024
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_contract_schema.py`；红灯应是新增 owner schema／边界不符合。生成漂移不能靠手修 generated/ 变绿。
- [x] **Step 3：扩展 export_plugin_runtime_openapi.build_openapi()，同时导出独立 JSON Schema bundle。** Host 的安全 ordinary/config/secret-status contract→Python import 模型→Agent API→Rust/TS 顺序生成，不使用 runtime cross-import。Rust consumer 用计划新增 `typify = "=0.8.0"` 的公开 schema import；用公开import_types! convert将type=string/format=password匹配到本任务定义 `SecretValue(Zeroizing<String>)`，Debug 脱敏，明文仅经专用写入 IPC 请求和受控启动管道传递，不进入 IPC 响应／日志；其存储服务归 T13。Host schema 导出不引用 Agent consumer，避免生成环。本任务以增量导出保留当前活动消费者仍引用的同owner旧类型；新接口先独立可测，默认客户端/入口在T24/T31联验后切换，T36再退役旧facade。不得靠新生成文件破坏未切换客户端、另写重复权威schema或增加持久旧数据兼容读取。
- [x] **Step 4：Run（Agent）** `uv run --frozen python scripts/export_plugin_runtime_openapi.py --check`；Run（Desktop）`pnpm run generate:plugin-contracts`、`pnpm run check:plugin-contracts`；Run（Tauri）`cargo test --test plugin_contracts`。预期生成可复现、Rust/Python/TS Round-trip 和 boundary validation 通过。
- [x] **Step 5：锁定 consumer snapshot 与 schema 摘要。** 明确 internal bearer 序列化仅供固定认证 HTTP／匿名管道，不可 Debug/log/public DTO。共享 schema/lock 的任务串行；业务 handlers 保留 unsupported，待各 owner 实现后再开放。

**已验证的生成器约束与最小适配：** typify 0.8.0 原始 serde 不完整执行 owner 的数值边界，必须使用同一 bundle 的官方 JSON Schema validator 校验私有 encode/decode；sealed model→Schema 名称和 `x-body-limit` 均由 exporter 派生，不能手工维护列表。const→等价 singleton enum、property Schema 泛 title 移除只在同源 consumer bundle 机械执行，原 Pydantic/OpenAPI 保留。普通 snapshot 配置与已验证 publication 的同 revision 有效值须按规范 JSON 比较，不能以空对象覆盖非空值；大小按实际 UTF-8 字节计算。测试覆盖负数／超过 JS 安全整数／错误类型、零与上界、64 KiB／4 MiB及非 ASCII边界。真实 publication context、HTTP body reader／codec 接线及旧资源保留仍归 T14/T17/T20，静态生成不证明这些生产路径已完成。

**实际验收（2026-10-14）：** TDD负向日志确认配置值／revision漂移、Rust整数边界和UTF-8计数问题，第一轮修复后Sol High复审Spec PASS／Quality Approved。最终冻结源码Agent focused23、full779 passed/49 skipped/2既有beta warnings（641.78s）；Rust focused14、full44组221 passed/11 ignored，fmt/Clippy/check全退出0。Desktop生成对账／typecheck及全量lint退出0（4既有warnings），前轮Jest444及静态build通过，后续只有未接线类型／生成契约变化，无fixture E2E或实机验收主张。全量format:check的265个既有路径仍失败，与任务owned/实际内容diff无交集，未格式化无关文件。最终bundle与Rust原字节mirror SHA256 `88e84148eba1d26688c8ed540253923c13557c1cf9d4947c739d51d9edde1f6e`。现有V1 handlers及Host默认V2导出保留；生产HTTP／publication context／codec接线、Run冻结、资源保留和真实软件仍待对应任务。

### Task 6 / T06：独立插件源码仓库结构、契约导入与早期建库

**Command cwd:** `P/（D:/AI/opendesign-plugins）`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T04/T05；先通过P可公开结构／安全检查，再在本任务创建已获授权公开仓库。T05已验收并核实远程推送后开始；整个P不是共享Python project。

**Files（本任务新建，已存在于独立P仓库）:**

- Create `P/AGENTS.md`；`P/README.md`；`P/.gitignore`
- Create `P/.gitattributes`（仅固定导入契约的原字节，避免Windows checkout改变摘要）
- Create `P/plugins/dlubal-rfem/plugin.json`；`P/plugins/rhino/plugin.json`
- Create `P/plugins/dlubal-rfem/README.md`；`P/plugins/rhino/README.md`
- Create `P/schemas/host-native.schema.json`；`P/schemas/agent-control.schema.json`
- Create `P/schemas/{host-contract.v3.schema.json,plugin-configuration.schema.json,agent-plugins-1.0.0.schema.json}`
- Create `P/schemas/owner-contracts.json`
- Create `P/scripts/import_contracts.py`；`P/tests/test_contract_import.py`

**官方接点／Interfaces:** `import_contracts(host_schema: Path, agent_schema: Path, destination: Path) -> dict[str, str]` 只导入已导出的 bytes＋owner version/hash；P root 无 pyproject/uv.lock/.venv。插件 name/现有版本/作者从已核实根输入，未来 Stable 号由发布者实际确定，remote目标已定稿，版本仍以实际根和未来验收确定。两个 provider/ 的 pyproject/lock/venv 在 T29/T30 各自迁入。

**实际owner映射：** `host-native.schema.json`只复制Host的`native-extension-v1.schema.json`；V3、配置及固定官方1.0.0 schema各自原字节复制，不能拼接或重序列化。`agent-control.schema.json`只复制Agent的`plugin-runtime.schema.json`，核对现有Tauri mirror相同摘要。导入函数保留两个原参数，为另外三个owner输入增加可选命名参数；`owner-contracts.json`自动生成owner／版本／文件摘要inventory，仅记录契约，不包含第二份手工插件身份。测试核对全部已导入字节，T07/T08消费这些同owner副本。

- [x] **Step 1：test_contract_import_is_byte_exact、test_no_root_python_environment、test_plugin_identity_has_one_human_source、test_public_tree_excludes_credentials_runtime_data_and_models、test_published_is_generated_and_not_development_source。** assertions 为导入 bytes digest=owner digest、root 无共享 Python 项目、不得另建人工 catalog/name-version 列表。

```python
assert imported_bytes == owner_schema_bytes
assert not (repository / "pyproject.toml").exists()
assert generated_identity == root_identity
assert not public_tree_contains_credentials_models_or_runtime_data
```

- [x] **Step 2：Run（P，Python 3.12 CLI工具）** `python -B -m unittest discover -s tests -p test_contract_import.py -v`；预期未实现 import/hash 核验 FAIL。P根tests使用unittest.TestCase、标准库；sign/verify需要包工具时以subprocess调用该包独立环境，不在P根创建Python项目/venv，CI由setup-python提供CLI工具。无 import M private runtime。
- [x] **Step 3：创建 local P skeleton，执行 import_contracts。** AGENTS 写 Provider/Host/Agent owner 与独立环境边界；.gitignore 排除 credentials/.venv/runtime/cache/dist/model data；标准根与 native extension 经 T04 schema。根展示可以完全不含 com.openai。README/AGENTS 固定开发 roots 在 plugins/、正式源在自动生成 published/；required Key 属于工程连接，不阻包安装，非 native 客户端只能加载其支持的标准部分。published 尚无批准 Stable 时不填虚假包；生成器归 T08、首次正式视图归 T35，不新建分支或手工身份文件。
- [x] **Step 4：上述测试 PASS；按 T04 schema 验证两根，比较 T05 API consumer hashes。** P/schemas 为固定版本副本，不能在其内独立改字段。同时核对git将提交的明确路径：无.env／Credential Manager资料／签名私钥／业务模型／运行数据／缓存／二进制；没有远程成功主张。
- [x] **Step 5：安全检查通过后完成已预授权建库、首次Commit／Push并只读核实。** 后续正式实施时在P创建独立Git：仅当该目录不是已有别的仓库时 `git -C D:/AI/opendesign-plugins init -b main`；按本任务已验证文件逐项stage、检查 `git diff --cached --check`／staged diff，再创建必要初始Commit。Run（M，仅执行时）：`gh repo create XIAOYUGAN666/opendesign-plugins --public --source D:/AI/opendesign-plugins --remote origin --push`。随后Run（P）`gh repo view XIAOYUGAN666/opendesign-plugins --json nameWithOwner,isPrivate,defaultBranchRef,url` 与 `git ls-remote origin refs/heads/main`，确认Public、main、远端HEAD等于本地、独立.git和正确origin。若目标目录／远端已存在，先核身份／历史再安全接续，禁止覆盖或Force Push；认证／权限失败记录实际阻塞，不重新问已确定owner/name。T08在这个真实仓库尽早Push并验证Actions，T35不再创建仓库。此步不授权Stable公开发布。

**实际验收／交付（2026-10-14）：** 16个公开文件，原始日志5项collectable assertion RED→完整unittest5 PASS；两标准根／两native声明经官方jsonschema_rs校验，五schema原字节与fresh owner摘要、Agent mirror及T05 config consumer一致；无根共享Python环境／Provider迁移／密钥或业务数据。Sol High Spec PASS／Quality Approved，root复验5 PASS。创建独立Git main及已授权Public仓库，P初始Commit `cbd349950b26a3b9d3fbb0a0d2d7f79c9d471004` 已Push，GitHub metadata核实owner/name/Public/main，origin/main远程SHA精确相同。未发布Stable或市场，未声称CI通过（真实Actions归T08）。主仓库仅本Plan进度及跨任务test移交，独立提交／推送；不把两仓库Push当原子操作。

### Task 7 / T07：同源制品、preview、inventory 与 receipt 生成

**Command cwd:** `P/（D:/AI/opendesign-plugins，T06已创建）`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T06/T09 契约与内部源fixture；当前两包 build/probe/verifier 源码经本轮核实，抽出小的发行编排，不把 Provider 共用成 Python runtime。

**Files（Create P/目标）:**

- Create `P/scripts/build_artifact.py`；`P/scripts/verify_artifact.py`；`P/scripts/sign_envelope.py`
- Create `P/tests/test_artifact_binding.py`
- Modify `P/tests/fixtures/fixture-engineering/provider/fixture_engineering/managed_bootstrap.py`、`scripts/build_fixture.py`、`tests/test_builder.py`，必要时`tests/test_fixture.py`（T09现有；真实typed配置／ready／官方MCP Tool预览及staged schema导出；原metadata／execution工具测试保持）
- Create `P/plugins/dlubal-rfem/packaging/release-input.json`
- Create `P/plugins/rhino/packaging/release-input.json`
- Read `M/apps/backend/plugins/dlubal-rfem/scripts/{build_plugin.py,verify_plugin.py,sign_catalog.py}`
- Read `M/apps/backend/plugins/rhino/scripts/{build_release.py,release_probe.py,verify_release.py,sign_catalog.py}`

**官方接点／Interfaces:** `build_artifact(plugin_root: Path, output_dir: Path) -> Path` 首先调用T09的build_fixture验证通用发行；真实包builder由T29/T30后续接入，不是本任务的前置，`verify_artifact(archive: Path, receipt: Path, schema_bundle: Path) -> dict[str,str]` 从实际 bytes 独立验证。同任务sign_envelope.py定义 `sign_envelope(payload: dict[str,object], signer: Ed25519PrivateKey) -> dict[str,object]`，使用现有cryptography 50.0.1官方Ed25519与canonical bytes算法，只有发行工具调用；标准库tests以subprocess在内部fixture独立环境调用签名/复验CLI，不在P根建venv或import Provider运行包。规范化 preview 版本由 generated contract 锁定；分页 Tool 的 name/title/description/input/output/annotations/_meta 保留。

- [x] **Step 1：test_root_identity_drives_release、test_tool_preview_is_exported_from_staged_provider、test_inventory_has_no_self_digest_cycle、test_archive_receipt_cannot_be_rebound。** 先由T09的独立fixture builder生成staged tree，T07产出同格式 test artifact 驱动 verifier；交换根/ZIP/preview 一项即拒绝。

```python
assert receipt_release == extracted_release
assert archive_digest == receipt_archive_digest
assert not accepts_swapped_root_or_preview and not inventory_self_digest_cycle
```

- [x] **Step 2：Run（P，stdlib unittest）** `python -B -m unittest discover -s tests -p test_artifact_binding.py -v`，预期绑定／独立 extracted 验证未实现 FAIL。
- [x] **Step 3：实现两函数。** Provider typed configuration/startup/lifecycle/tool source 生成configuration.schema.json/startup-envelope.schema.json/lifecycle.schema.json/tool-preview.schema.json/preview/风险审核绑定；根身份是唯一人工来源；批准的根、完整Skills及相对资源、README兼容说明、配置/预览等静态内容全部进入同一files inventory，以供T08派生Stable视图，不从后续main开发目录补文件。files.json 索引根／preview/Skills/runtime，排除自身/release.json；release.filesDigest 与 toolCatalogDigest 生成，receipt.release 比较包内 release，archive length/hash 来自最终 ZIP；沿现有 Ed25519 canonical signing，不加第二手工清单。原核实脚本算法复用，runtime 构建独立。
- [x] **Step 4：同测试 PASS；同一当前Git工作区下仓库外不同临时输出目录的两次 build 比较 inventory/规范化声明与实际 archive 字节。** 双 Bridge TFM/capability 一致性与 full package verifier 留给 T30，不用假空 runtime 宣称 Windows制品通过。
- [x] **Step 5：审阅 unsigned candidate 及 independently extracted 证据。** 未形成真实资产的 hash／版本不预填；签名用内部测试 signer 时明确不得授权 Stable。

**既有契约对齐：** 保持T09实际startup2及现有SignedReleaseV1形状；T04的VerifiedPluginManifest.verify_receipt已对实际native/release启动版本比对，再仅以内部clone沿旧common字段验证，不改签名字节。当前活跃Host legacy decoder尚未接新路径仍属T11/T14，不能降级artifact到1或新增另一receipt协议以掩盖。T07仅生成真实内部fixture资产、独立验签／提取及候选；不更新production trust或公开Stable。

**声明生成移交：** 内部fixture的配置、真实readyframe与完整preview由同一Provider typed源的ExactModel及官方MCP Tool生成；normalizationVersion为现有一致版本1。lifecycle schema此时仅描述fixture真实ready，不伪称正式后台execution状态已实现；后台协议接线归T14/T29/T30。真实包typed导出归迁移任务，Agent consumer以标准MCP及实际归一化authority复核，不能为静态验证新造Agent运行时或手工MCP schema。

**内部候选风险证据：** risk-review.json及同源schema仅绑定确切staged Provider源码摘要、build与完整preview；T07内部候选标pending-review/internal-fixture-only及无真实工程软件验收，不自动授工具allow或虚构人工审核。文件进入同一inventory、独立verify核关联；正式安全审核及实机证据归T29/T30/T35，候选结构验证不可作为Stable批准。

**实际验收／交付（2026-10-14）：** 通用工具先验证内部fixture；原4项有效assertion RED及后续schema/SBOM/路径负向RED均保留。Sol High首审四项Important（Windows设备名上标别名、可变ZIP重复打开、startup schema／真实envelope验证、必需secret声明误作空用户配置）经本任务fix1及定向复审全部解决，未放宽签名或required Key。最终P根 `python -B -m unittest discover -s tests -v`：19 passed、526.912s、exit0；Producer同源完整schema characterization：1 passed、6.58s；当前9源码hash复核一致。真实两次独立embedded build ZIP字节一致，33,767,988 bytes、SHA256 `feeb27b802313b982748d9d9911bb6ac1d0a6202ff2e457cc7ef99e7055a2cb3`；完整inventory4202项／SBOM70包、default签名复验及隔离metadata／execution合成后条件通过。原15项full及fixture4项仍为修正前历史结果；fix1未修改runtime源码或重用历史full作本轮验收。签名使用调用者受控内部测试key，无生产trust／Stable／真实工程软件主张。P仅9个源码／测试／generated release-input文件，M仅本Plan；P Commit `eceed3d7a684bd5c0bf7baa93379160386c4d4ae` 已普通Push并精确核对origin/main；M仅本Plan的独立提交／推送。

### Task 8 / T08：唯一市场生成与按插件独立 CI

**Command cwd:** `P/（D:/AI/opendesign-plugins，T06已创建）`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T06建库及T07内部制品binding后生成测试目录；正式条目只纳入已获最终许可的Stable；CI／Releases 配置与运行数据分开，无本轮外部发布。

**Files（Create P/目标）:**

- Create `P/scripts/generate_marketplace.py`；`P/scripts/sign_marketplace.py`；`P/scripts/generate_stable_view.py`
- Modify `P/scripts/verify_artifact.py`（复用官方FormatChecker验证导出整数宽度格式，统一当前压缩／展开／单文件界限供view生成复用；不复制字段schema）
- Create `P/.agents/plugins/marketplace.json`
- Create `P/tests/test_marketplace_generation.py`
- Create `P/.github/workflows/verify.yml`；`P/.github/workflows/release-plugin.yml`
- Create `P/docs/releasing.md`
- Modify `P/README.md`、`P/AGENTS.md`（准确记录合法空发现目录、无已批准Stable／snapshot及独立CI准备）
- Modify `P/.gitattributes`；`P/tests/test_contract_import.py`（T06结构测试收敛到合法市场／批准制品视图，保留公开安全断言）

**官方接点／Interfaces:** `generate_stable_view(artifact_root: Path, receipt: dict, output_root: Path) -> Path` 从 T07 已验证发行输入生成完整标准根／Skills及闭合资源、同源配置／预览／README；大型 runtime/Yak 仅属于 Release 安装资产。`generate_marketplace(bindings: list[dict], output: Path, *, view_root: Path) -> Path` 仅从与 bindings 匹配的生成 Stable 视图产生 `./published/<id>` discovery，`sign_marketplace(raw: bytes, bindings: list[dict], sequence: int, signer: Ed25519PrivateKey, *, views: list[dict]) -> bytes` 生成T04导出的 SignedMarketplaceV1 签名 envelope（views使用同一StableViewInventoryV1，consume T07的sign_envelope，CLI在内部fixture／实际包的既有独立工具环境运行；key只读匿名stdin、发行secret由CI受控注入，不作args/env日志或插件运行依赖）。正式 roots 只从已批准 binding 对应视图读取，不扫描 main 开发 roots；manifest 字节、静态 inventory 和发行身份逐项一致，不维护另一人工插件名单；Artifact 下载位置只有实际已确认 Release 才填写。

- [x] **Step 1：test_only_complete_stable_releases_are_discovered、test_plugin_versions_are_independent、test_engineering_category_is_not_fixed_to_developer_tools、test_failed_publish_keeps_previous_market、test_main_candidate_does_not_change_stable_view、test_published_paths_are_relative_to_repository_root、test_stable_view_has_complete_skills_and_native_boundary。** assertions：entry.version 不人工复制；未齐备资产不出现，两个包 release jobs/locks 各自执行。

```python
assert discovered_ids == complete_verified_stable_ids
assert root_versions == generated_entry_versions
assert failed_publish_keeps_previous_market and not category_is_fixed_developer_tools
assert development_version_changed and stable_manifest_bytes == approved_manifest_bytes
assert source_path == "./published/dlubal-rfem" and no_broken_portable_resource
assert native_entrypoint_only_resolves_in_signed_windows_asset
```

- [x] **Step 2：Run（P，stdlib unittest）** `python -B -m unittest discover -s tests -p test_marketplace_generation.py -v`，预期未完成版本被暴露／身份重复之类断言 FAIL。
- [x] **Step 3：实现生成／签名与 GitHub Actions。** tag/版本参数来自根真实版本，job 按 plugin path 选其 project，不启共享 venv；固定 action SHA，最小权限，test build先独立验证；release workflow 用环境审批和签名授权，workflow默认仅验证／build／draft候选，禁止tag/push自动公开Stable；审批后公开资产匿名复验通过才发布市场。正式marketplace路径首次仅提交合法空Stable目录；候选视图／目录／签名输出到 git 忽略 dist，不改变已存在正式条目或 published。正式 snapshot 绑定 market 原字节、receipt 和逐文件 Stable 视图摘要，从批准 inventory 生成；T35 最后确认、公开资产匿名复验之后才同一 main Git tree 发布视图及两市场文件。CI 检查开发根升级不改 Stable，published 不可手改或指向开发树；无额外分支／第二市场。category 示例 Engineering Design 可按实际包细分，不做新的全局分类框架。
- [x] **Step 4：纯生成／负向签名测试 PASS；在T06已创建的固定远端Push本任务已验证路径，并运行verify.yml；不再等待创建许可或T35。** 本地 workflow 语法／命令 dry review 与真正 GitHub job 成功分开；Run（P）`gh workflow run verify.yml --ref main`，再 `gh run list --workflow verify.yml --branch main --limit 1 --json databaseId,status,conclusion,headSha`／`gh run view <实际databaseId> --exit-status`；核headSha匹配本次Push且所有适用jobs成功，不把queued/skipped作通过。两真实Provider未迁入时各项目job明确notPresent，标准根／内部fixture的实际验证job必须成功；T29/T30再纳入真实项目。
- [x] **Step 5：发布顺序和失败保留已证。** 控制 signer/repository/plugin scope、序号、授权有效期和已知撤销；不开展许可证调查或正式 installer 签名工程。

**T06审查移交：** 原无Stable skeleton测试不可要求未来`published`字节永远等于当前开发根；T08须改为批准的不可变制品／receipt原字节，显式覆盖开发候选升级但旧Stable不变。只允许生成的官方marketplace结构，不把其`plugins`字段误认作第二人工身份；原“市场文件不存在”断言在本任务转为合法空Stable市场及未批准候选不收录。`published/**`须固定原字节checkout，避免Windows文本转换破坏已签名视图摘要，不能靠重签掩盖Git字节变化。

**CI／候选边界预检移交：** verify使用独立Windows fixture环境及标准库根检查，真实Provider尚无项目时显式notPresent；action full SHA经官方实际ref核实，不复制旧浮动tag。公开仓库Actions artifacts不能作为私有渠道，默认仅允许无密钥／业务数据的内部合成fixture证据；真实Provider预发行候选不经公开artifact自动分发。release workflow默认只校验／构建候选，不自动创建tag或GitHub Release、公开Stable／市场；T35核确切根版本、已批准发行输入和显式候选操作后才创建所需draft。签名secret仅保护配置确证后才进入受控job，environment名称本身不是审批保护；没有现成签名环境不伪称已配置。T08合法空market只是发现结构，无已签名Stable snapshot／视图或客户端空列表UI验收主张；正式信任与首次批准发布仍T10/T35。

**安全复审接点：** 签名snapshot的releases必须可以携带经原publisher／来源／历史发行binding验证的revoked-only回执；正式发现及views只纳入活动Stable，支持同一插件旧发行撤销与新发行活动并存，不能通过清空releases遗失真实撤销证据。不新增撤销清单／schema，T10沿同一签名资料单调接受撤销。生成端整数宽度／发行及展开大小必须与同一T07 verifier及Host接受范围一致；caller verified_context是读回摘要，不是豁免验证的授权证明。

**实际验收（T08）：** 最终本地完整49 passed／575.475s／exit0，13文件冻结摘要一致，Sol High fix1复审全部问题解决；工作流YAML和actionlint通过。P Commit `ce629fd57a7a7081051343dab28541f61cbdc3f9` 已普通Push并核实origin/main。该SHA实际push触发的 [Actions 38472222506](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/38472222506) 已completed/success，`gh run view ... --exit-status` exit0；日志根契约49 tests／350.626s／OK、Windows独立fixture4 passed／22.54s。两真实Provider作业明确dlubal-rfem=notPresent／rhino=notPresent，不作为真实Provider测试／构建通过；实际迁入验收仍T29/T30。当前正式市场合法空，无签名Stable snapshot／published或公开Release；没有配置签名secret／protected environment的主张，也未进行Stable发布。复用对应SHA的真实push运行，不重复触发相同workflow_dispatch。

### Task 9 / T09：通用内部插件 fixture

**Command cwd:** `Tauri=M/apps/desktop/src-tauri；Agent=M/apps/backend/agent-server；内部builder=P/tests/fixtures/fixture-engineering/provider（未来）`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T04/T05/T06；先交可用源码fixture与标准根，T07随后构建自包含资产。证明已有 managed-provider routine 能接入新名字，而非只把两个 enum 合成更大 enum。

**Files:**

- Create `M/apps/desktop/src-tauri/tests/fixtures/plugins/unified.rs`
- Modify `M/apps/desktop/src-tauri/tests/fixtures/plugins/mod.rs`
- Create `M/apps/backend/agent-server/tests/fixtures/managed_plugin_fixture.py`
- Modify `M/apps/backend/agent-server/tests/agent/test_plugin_discovery.py`
- Modify `M/apps/desktop/src-tauri/tests/plugin_manifest.rs`（T04计划新增）
- Modify `P/tests/test_contract_import.py`（公开内容检查面向tracked／明确公开候选，不禁止合法ignored的独立Provider环境或dist）
- Modify `M/docs/development/testing.md`；`P/README.md`（仅内部fixture的独立准备命令和证据边界）
- Create `P/tests/fixtures/fixture-engineering/plugin.json`（目标）
- Create `P/tests/fixtures/fixture-engineering/skills/fixture-workflow/SKILL.md`（目标）
- Create `P/tests/fixtures/fixture-engineering/provider/{pyproject.toml,uv.lock,fixture_engineering/managed_bootstrap.py,scripts/build_fixture.py}`（内部目标、独立test环境，永不发布Stable）
- Create `P/tests/fixtures/fixture-engineering/provider/{fixture_engineering/__init__.py,tests/test_fixture.py,tests/test_builder.py}`（同一独立项目的最小包与真实声明／构建检查）

**官方接点／Interfaces:** Rust fixture `prepare_unified_fixture(package_id: &str, directory: &Path) -> PathBuf` 准备同标准根／受控入口测试布局；真实自包含ZIP/签名由T07生成，格式负向测试可用现有synthetic archive但不得记为运行证据；Python Mfixture仅启动/观察已构建fixture；真实typed tool source在P内部独立fixture project，使用现有官方 MCP/FastMCP：typed read-only echo＋受批准的 synthetic write，工程软件产品 requirement 沿已支持 routine。本 fixture 仅测试流程，不模拟真实工程正确性或放开用户导入；自己的provider项目固定FastMCP4.0.3/MCP2.2.0，test/build extra沿现有包固定cryptography50.0.1，独立lock/venv，不建立P根环境。fixture项目的 `build_fixture(plugin_root: Path, output_dir: Path) -> Path` 在其scripts/build_fixture.py复用当前已核实Windows embedded CPython 3.12.10＋frozen wheel inventory构建算法，输出临时staged tree；T07打包签名，不import RFEM运行模块或构建一个空runtime。

**fixture启动一致性：** 最终staged native声明startup 2时，fixture自身唯一typed decoder也须真正接受2；V1启动只可记录为基线实验。内部`StartupEnvelopeV2`沿既有受控stdin、loopback、generation/bearer/build与FastMCP接点，明确metadata／execution模式；metadata可缺data/software、不建文件或软件会话、拒绝全部工具分发，execution只允许隔离的合成操作。`startup-envelope.schema.json`从同一fixture模型导出并进入staged inventory，ready frame同源且不含bearer。软件标识／build必须明确为fixture自身合成声明并与根一致，不以此声称RFEM/Rhino已连接；正式Host的新decoder接线仍属T14。不得用“Manifest写2、运行decoder只有1”冒充自包含可执行制品。

- [x] **Step 1：test_new_package_identity_uses_existing_routine、test_fixture_signature_never_authorizes_stable、test_fixture_tools_are_real_mcp_declared。** 稳定 package_id 为 fixture-engineering；本任务先验证Manifest解析、fixture metadata和已有routine kind，不改PackageRef/InstallRequest/presentation；真实manager接受新名字的绿灯归T11/T31。

```python
assert parsed_package_id == "fixture-engineering"
assert discovered_tools == typed_fixture_declarations
assert not fixture_signer_authorizes_stable
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_manifest`；Run（Agent）`./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_discovery.py`。初始通用 identity 断言应失败，框架连接错误单独修 fixture。
- [x] **Step 3：实现fixture source/layout helper。** 使用真实独立 managed loopback MCP、同一标准声明、受控入口和 existing routine，不加入 runtime“本地包导入”command、测试根或测试 token 到正式 trust root。将T07 tests输入切到本fixture source，其archive在T07完成后生成。
- [x] **Step 4：T04 Manifest测试＋Agent真实fixture discovery通过，记录两插件同名echo的区分。** source/schema负向试验生效；asset/签名tamper在T07闭合；production bundle没有fixture根/凭据/入口。
- [x] **Step 5：锁定 fixture 的职责。** 后续 Host/UI/维护测试使用其同一结构，真实 RFEM/Rhino 验收依然独立；不维护测试专属第二工具 schema。

**实际验收与限制（T09）：** 源码／测试15文件（M5/P10）及必要文档3文件；Agent最终全量785 passed/49 skipped/2既有beta warnings，654.42s，exit0；focused14 passed，Rust全量224 passed/11 ignored及fmt/Clippy/check通过，P独立fixture4项、根测试6项通过。真实embedded runtime的ready2、标准MCP metadata错误回执／零写入和隔离execution后条件已核实；默认临时staged目录在退出／构建失败时释放，显式外部staged目录保留。两connector的同名echo身份区分来自同一真实声明源，不代表两个独立安装包已被新manager接纳。曾有一次既有knowledge-publication协议用例退出清理TimeoutError：保留781 passed/1 failed记录，原用例复验1 passed，随后上述最终全量通过；未修改知识库／停进程代码、放宽断言或超时。签名负向测试仅现有synthetic legacy envelope，实际v2资产签名闭合仍归T07；没有真实RFEM/Rhino、正式Host新decoder、WebView或Stable验收主张。独立fixture环境准备及测试边界同步到长期测试文档和P README。

## 阶段 C：Tauri Host 通用化

### Task 10 / T10：动态可信市场与已安装离线信任

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T04/T08/T09；建立动态市场验签／缓存及离线接受验证，提供替换编译目录正常更新权威的唯一接点，保留签名验证和单一批准源。

**Files:**

- Create `M/apps/desktop/src-tauri/src/plugins/host/marketplace.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/{catalog.rs,trust.rs,download.rs,mod.rs}`
- Create `M/apps/desktop/src-tauri/resources/plugins/publisher-trust.v1.json`（Host typed scope加载的单一受保护编译数据；保留既有公钥／签名目的与来源／插件授权范围，不把软件身份写入Host执行代码，也不是第二插件清单）
- Create `M/apps/desktop/src-tauri/tests/plugin_marketplace.rs`
- Modify `M/apps/desktop/src-tauri/tests/{plugin_catalog_trust.rs,plugin_download.rs}`

**官方接点／Interfaces:** `MarketplaceClient.refresh(source: &OfficialSourceV1) -> Result<VerifiedMarketSnapshot,PluginError>`；`PublisherTrust.verify_installed(receipt: &SignedReleaseV1, acceptance: &InstallationAcceptanceV1) -> Result<VerifiedRelease,PluginError>`。T10 定义 OfficialSourceV1/VerifiedMarketSnapshot/InstallationAcceptanceV1，source 仅 Host 受保护配置；复用 Ed25519/canonical bytes/reqwest 与当前 origin/redirect/proxy 规则。

- [x] **Step 1：test_bad_market_keeps_verified_cache、test_known_revocation_survives_bad_refresh、test_expired_install_authorization_does_not_expire_accepted_package、test_expired_market_cannot_authorize_new_install、test_development_main_version_never_replaces_stable、test_mixed_market_tree_or_view_receipt_mismatch_rejected。** 目录回退、signer范围错、外域 asset、首次无cache、已知撤销分别断言；不是把expiry整体忽略。

```rust
assert_eq!(after_bad_refresh.digest, last_verified.digest);
assert!(known_revocation_still_blocks_execution);
assert!(accepted_install_can_start_offline && expired_market_cannot_install);
assert!(view_manifest_bytes_match_signed_release && candidate_main_is_ignored);
assert!(mixed_commit_or_modified_published_view_rejected);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_marketplace`；预期在 whole-market binding／离线接受记录缺失时 FAIL。
- [x] **Step 3：实现 refresh/verify_installed。** 先解析一次 main 提交标识，再以该标识读取 market／snapshot／published 文件，防止混读。验签market raw digest、原receipt bindings、Stable视图inventory及sequence/有效期，逐字节核已签名views与取得的portable文件，并核根发行字段／preview摘要后写既有snapshot；known trust revision/revokes先单调保存。T12下载完整资产后再核files.json与全部文件，并将资产根原字节与本快照根核对。安装／更新检查当前授权期和未被替代的cache，已接受安装验证原签名字节／acceptance身份／已知撤销；实际安装目录inventory和当前兼容由其运行owner重验。不使用最新网络成功作为离线启动条件，也不以目录自带新根扩trust。
- [x] **Step 4：运行 marketplace、catalog_trust、download 三个 integration targets（各单独命令）。** 预期 PASS；cache 标记如实，root/source未配置时市场不可用而已安装可用，不能使用虚构 GitHub URL fallback。
- [x] **Step 5：出口／失败：** 下载/解析/验签失败只保留良好缓存，初次失败不报空市场成功；执行信任被撤销则 hard block。T06远程身份已固定；T35才启用经最终确认的正式Stable条目及公开资产网络证据。

**当前owner接线边界：** 正常install／update目录选择实际在manager.rs，通用map接线归T11；既有安装记录的接受事实持久化归T12。T10先完成本节列出的真实验证／缓存接口及负向验收，T11再接入正常路径并移除编译目录的更新fallback，T12把InstallationAcceptanceV1接入原安装事务记录；这些交接不能被表述为T10已切换UI或真实安装链。不可为缓存或接受事实增设任务状态系统／数据库，也不可因分任务而在最终正常路径保留旧编译目录授信。

**完整性证明交接：** receipt只绑定filesDigest，没有单独inventory或根摘要字段。T08生成端已核该摘要及全部制品原字节；T10刷新独立验市场签名／views原字节／根发行字段／preview摘要。T12下载后须核完整files.json和每个制品文件，再比资产根与已验证Stable视图根的原字节，拒绝同身份却不同根的制品；离线启动仍由原接受记录和实际目录重验。没有完整制品inventory输入时，不虚报市场刷新取得独立完整资产证明，不新增第二清单。

**复审要求：** 已认证新序号已推进trust checkpoint但视图刷新失败时，旧缓存仍可展示、原接受安装仍可独立核验，却不能授权新的安装／更新。旧的已认证撤销回执不因其安装授权到期失去负向效力；有效签名／scope／时间来源先核，再单调保留撤销，后续目录回退或活动发行失败不清除。撤销匹配限定到已认证插件身份及制品摘要，不能由一个插件的签名者撤销另一个插件。仅市场cache损坏时保留已经独立认证的trust owner和明确市场错误，不回退到丢失已知撤销的裸production根；trust资料自身不可验证则安全拒绝。以上沿同一Host owner／原snapshot helper处理，不增加数据库或运行体系。

**实际验收与限制（T10）：** 原review两项Important及实际跨插件撤销问题已修复，Sol High scoped复审全部通过。最终冻结10个源码／测试／受保护policy文件，完整`cargo test -j1`为258 passed/0 failed/11既有ignored；marketplace31、catalog14+1ignored、download2及fmt/Clippy/check通过。原有两枚公钥逐字节不变，Host中立边界测试未经放宽。初次链接LNK1104和之后Host policy literal边界失败均保留，最终完整回归exit0；没有修改依赖、工具链或断言掩盖失败。真实GitHub刷新／Stable资产／WebView／Provider／软件未执行，正常manager接线与完整安装接受仍分别归T11/T12；不得将本任务的验证基础能力视为产品安装链已完成。

### Task 11 / T11：通用身份、presentation 与 typed IPC

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T04/T05/T09/T10；新增名字走数据，保留必要软件 routine，旧入口在替代验证前不批量删除。

**Files:**

- Modify `M/apps/desktop/src-tauri/src/plugins/{manager.rs,commands.rs,operation.rs,presentation.rs}`
- Modify `M/apps/desktop/src-tauri/src/plugins/mod.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/types.rs`（扩展同一Rust owner的通用view／presentation字段，不建立重复DTO）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/marketplace.rs`；`M/apps/desktop/src-tauri/tests/plugin_marketplace.rs`（仅新增已验证portable inventory中单插件相对文件的只读字节接点及负向测试；不改T10验签／cache／撤销语义）
- Modify `M/apps/desktop/src-tauri/tests/{plugin_manager.rs,plugin_contracts.rs}`
- Modify `M/apps/desktop/src-tauri/tests/{plugin_rhino_manager.rs,plugin_rhino_command_e2e.rs}`（仅兼容旧V1 facade调用名，保留原有断言／fixture）
- Modify `M/apps/desktop/src-tauri/tools/export_plugin_contract.rs`
- Modify `M/apps/desktop/src-tauri/{src/lib.rs,build.rs,capabilities/default.json,tests/minimal_ipc_surface.rs}`（仅新增已批准窄配置查询／连接验证command的composition、生成permission和精确测试清单；不扩大通用shell／process权限）
- Create `M/apps/desktop/src-tauri/permissions/autogenerated/{get_plugin_configuration.toml,verify_plugin_connection.toml}`；Modify `M/apps/desktop/src-tauri/gen/schemas/{acl-manifests.json,capabilities.json,desktop-schema.json,windows-schema.json}`（只接收Tauri官方build对应两command的生成变化；后两已有dirty文件仅暂存可明确区分的本任务增量）
- Modify `M/apps/desktop/src-tauri/resources/plugins/schemas/host-contract.v3.schema.json`；`M/apps/desktop/src/lib/plugins/generated/{host-contract.v3.ts,host-contract.v3.schema.json}`（同一Rust owner导出及既有generator生成，保留无关V2生成文件的原有修改）
- Modify `M/apps/desktop/src-tauri/resources/plugins/schemas/plugin-configuration.schema.json`（同一Rust --configuration导出；通用未验证状态不误称密钥已保存）
- Modify `M/apps/desktop/scripts/generate-plugin-contracts.mjs`（仅增加V3输出选择以保护当前dirty的V2生成文件；默认完整生成行为保留，使用同一官方编译器）
- Create `M/apps/desktop/scripts/__tests__/generate-plugin-contracts.test.mjs`（隔离CLI测试V3-only输出、旧V2／Agent原字节保留及stale检测，不覆盖真实dirty生成文件）
- Modify `P/schemas/{host-contract.v3.schema.json,plugin-configuration.schema.json,owner-contracts.json}`（M的新Host导出验收后，经既有import_contracts复制原字节／生成摘要并验收；先推送并核实M owner，再独立提交推送P消费者，不手工维护契约）

**官方接点／Interfaces:** `PluginManager.get(package_id: &str) -> Result<PluginViewV2,PluginError>`、`presentation_for_manifest(manifest: &VerifiedPluginManifest) -> PluginPresentationV2`；generic InstallPluginRequestV3/SetPluginEnabledRequestV1/SetPluginConfigurationRequestV1/PurgePluginRequestV1 和 PluginOperationV3 由同一 Rust owner 定义，request 仅 ID/expectedRevision/requestId/经声明配置值。T11 新方法与 T24 客户端一起切换，旧 facade 清理在 T36。 还在同一Host owner定义SetPluginSecretRequestV1/DeletePluginSecretRequestV1、VerifyPluginConnectionRequestV1（packageId/expectedRevision/requestId，仅验证意图）及窄 verify_plugin_connection IPC、UpdatePluginRequestV1/UninstallPluginRequestV2、RetryPluginRequestV2/PluginLifecycleHintV2，身份字段使用validated String，不复用固定enum的旧request。保留现有set_plugin_config IPC名称承接新的SetPluginConfigurationRequestV1，新增只读get_plugin_configuration；其他command严格由本owner生成注册。

- [x] **Step 1：test_unknown_name_with_supported_routine_is_installable、test_standard_manifest_is_sufficient_for_presentation、test_no_client_url_command_or_software_path、test_operation_revision_and_identity_are_generic、test_installed_enabled_missing_secret_is_not_failed、test_secret_status_is_write_only_and_not_ready。** fixture-engineering可以列出／获取并通过通用安装准入；真实包提交由T12验收，本任务不以准入成功虚报已安装。版本作者描述来自根；可选Codex字段不替代根facts，category非固定Developer Tools。

```rust
assert_eq!(view.package_id, "fixture-engineering");
assert_eq!(presentation.name, root_name);
assert!(client_cannot_supply_download_url_command_or_path);
assert!(installed_enabled && missing_required_secret && !engineering_ready);
assert!(secret_status_contains_no_value);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_manager`、`cargo test --test plugin_contracts`，先因 name enum/固定展示分支 FAIL。
- [x] **Step 3：用 verified market/installation map 替换目标 PackageRef/PackageRegistry 名称分支；实现 presentation_for_manifest。** 受控 routine 与软件探测按已支持 kind/requirement 调用，不按 plugin ID 注册新分支。connectionSettings 使用 T04 生成的必需 slot 安全状态与 8.3.1 分类，saved/mcpReady/engineeringReady 分开；验证 request 不接受任意工具／SDK 参数，实际连接实现归 T14/T18。operation ID/revision、journal 和 event owner保留；所有外部字段严格校验。图标用受信静态资产安全投影或现有通用图标，不加载插件 JSX/脚本。
- [x] **Step 4：上述 tests 与 export/check contract 通过。** 生成功能先可在 isolated module tests 使用；变更 active IPC/TS消费者按 T24/T31 联合验，不把中间分支视为可交付版本，日常用户 workspace/安装保持。
- [x] **Step 5：出口／失败：** 第三个名字没有新增安装请求枚举／详情／工具注册；暂不删除仍供旧用户运行的 facade，替代证据闭合后 T36 去除，禁止永久双名单。

**当前实现交接：** 旧get/list及内部生命周期精确保留为get_legacy/list_legacy，active旧IPC显式调用该facade；新的get/list从同一manager的verified market／安装事实投影V2，T24再切客户端。OperationRegistry内部使用通用V3身份，旧V2响应仅安全转换，不创建第二registry。新通用安装先完成真实签名市场／当前授权／受控routine／revision准入，T12才接startup2资产提交；执行接点缺失时返回已有UnsupportedOperation，不创建假queued记录、不写installed成功、不借用旧编译目录授权。配置持久化及实际认证仍归T13/T14，接口声明或metadata可读不等于工程连接就绪。

缺失的新配置／开启事实须明确为待接，不能用旧安装的进程状态或secret revision推断。无必需凭据且未取得配置／实际连接证明时，同一connection enum用Unverified；StoredUnverified只用于真实已保存凭据，MissingSecret只用于必需slot确实缺失。T12提交新可信安装才写default enabled=true，T13核Credential Manager实际存在状态，T14才验证工程连接；T11不得提前宣称这些owner已完成。

**实际验收与限制（T11）：** Sol High独立审查Spec／quality Approved，无待修项；冻结M27文件，完整Cargo265 passed/0 failed/11既有ignored（45结果汇总），focused56；官方export、fmt/Clippy/check、typecheck、V3-only生成／stale检测通过。Root独立CLI1项／生成检查／TypeScriptexit0；P同源字节导入6项及完整根49项通过，575.301s。通用第三名真实manager lookup／标准展示／签名准入及同registry持久恢复已验；完整startup2包提交／enabled与配置凭据事实／SDK认证仍待T12/T13/T14，active旧UI保持legacy facade。只新增两项窄command权限；34已有dirty权限无semantic diff且全部不提交，初次Cargo生成前未存raw baseline，不能宣称其原字节未变。M owner先提交推送并核实，P三项生成消费者随后独立交付，不能视为原子Push；远端CI状态另据实际记录，未进行Stable或实机验收。

### Task 12 / T12：可信包先提交与安装状态分层

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T11；复用 Installer 而非重写安装器，软件缺失不阻包提交。

**Files:**

- Modify `M/apps/desktop/src-tauri/src/plugins/host/installer.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/marketplace.rs`；`M/apps/desktop/src-tauri/tests/plugin_marketplace.rs`（同一Host私有接受事实分开包授权与实际软件兼容；缺软件不得伪造observed build来满足记录）
- Modify `M/apps/desktop/src-tauri/src/plugins/manager.rs`
- Read／复用 `M/apps/desktop/src-tauri/src/plugins/operation.rs`、`M/apps/desktop/src-tauri/src/plugins/rhino/state.rs`（T11 已具备通用 operation 身份；复用原生 journal，包提交／激活状态分离在同一 Installer 记录中处理，不重复修改状态 owner）
- Modify `M/apps/desktop/src-tauri/src/plugins/rhino/mod.rs`（仅让受控原生 routine 复用 startup2 的结构校验，保留原始签名 release 与现有 Yak／Bridge 约束；不伪造软件检测）
- Modify `M/apps/desktop/src-tauri/src/plugins/dlubal_rfem/{secrets.rs,mod.rs}`；`M/apps/desktop/src-tauri/tests/plugin_secrets.rs`（仅补现有凭据 owner 的安全存在状态查询：按已归属的 connector 引用读安全存储，在 owner 内丢弃 zeroizing 值；不读回明文、不按 revision 猜存在、不扫描／猜旧 target；通用 slot 写入仍归 T13）
- Modify `M/apps/desktop/src-tauri/tests/{plugin_installer.rs,plugin_manager.rs}`；Read／运行 `M/apps/desktop/src-tauri/tests/plugin_rhino_manager.rs` 原有回归，不改断言
- Create `M/apps/desktop/src-tauri/tests/fixtures/plugins/transactions.rs`（由实际需要的测试模块直接引用，共用真实签名 startup2 制品 fixture；旧 signed_archive 与断言保留，不依赖插件源码路径）

**官方接点／Interfaces:** `Installer.install_package(verified: &VerifiedRelease, bytes: &[u8], operation: &PackageInstallOperationContext) -> Result<InstallationRecordV2,PluginError>`；同一 Installer 的包事务 context 携带原接受时间、可信根字节与 expected revision，旧实际软件 context 只保留给尚未替换的旧调用。record 分开 package receipt、optional实际software_identity、native activation（notRequired/pendingSoftware/pendingStart/active/repair）；支持条件仍在发行声明。复用现有 safe_member_path/extract/verify_directory/copy/journal。

- [x] **Step 1：test_no_rfem_or_rhino_still_commits_package、test_native_failure_does_not_undo_trusted_package、test_cancel_after_commit_keeps_installed_fact、test_half_install_readback_never_invents_success、test_missing_key_does_not_rollback_successful_install、test_retained_secret_is_reconciled_without_plaintext、test_signed_asset_root_matches_verified_stable_view、test_same_identity_modified_asset_root_is_rejected。** exact软件目标仍检查在激活，不能伪 software identity；只有无资产变化才 cancelled。

```rust
assert!(package_installed && enabled);
assert!(software_identity.is_none());
assert!(native_pending && !engineering_connected);
assert!(missing_key_keeps_install_success_and_enabled && signed_preview_available);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_installer`；预期当前 mandatory software/native callback约束 FAIL。
- [x] **Step 3：复用 install() 的纯包路径拆分提交。** 去掉前置实际软件选择；从批准目录按平台/Host/native契约选正式 supportedBuilds 包，存完整 runtime/Skills/preview/Yak。提交前用receipt.filesDigest核完整制品inventory及每个文件，再通过T10已验证快照的只读root-bytes接点核资产plugin.json原字节一致；同身份／版本但不同根仍拒绝，不以字段相同替代原字节校验。record commit即 installed＋enabled默认true；其后投影必需 secret 存在状态，缺 Key 为需要配置，不 rollback，不读回明文。重装用保留 secret 的同一稳定归属安全核实，不能仅看 secret_revision 或旧缓存假称已配置／有效；native待办另记并调用现有 routine，不忽略 finish错误。旧半安装 journal先 observed再处理，不迁移旧插件配置成为新 authority。
- [x] **Step 4：installer＋manager＋rhino_manager tests PASS。** 安全解压、EFScopy、超过大小/库存/路径失败和导航/中断保留；误装software不兼容时包已装、连接不兼容分别显示。
- [x] **Step 5：出口／失败：** 已验证包不被 native失败误删，真正包提交失败repair；未知apply先核实。此处仅资产事务，不加退出Run恢复。

### Task 13 / T13：普通配置 revision 与通用 credential slots

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T04/T05/T12、P01配置资源实验；接通目前无效的 set_plugin_config，并去RFEM专属secret保存路径。

**Files:**

- Create `M/apps/desktop/src-tauri/src/plugins/host/configuration.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/mod.rs`（在既有 Host 模块声明中接入 configuration，不建立第二个配置 owner）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/secrets.rs`（T05新增）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/manifest.rs`（复用同一离线 validator 的 secret 标量校验，避免普通配置校验函数复制／序列化密钥）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/installer.rs`（同一 snapshot／journal 的私有普通配置与稳定 slot 引用，不新增数据库）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/types.rs`（配置 desired／effective／pending 的最小安全投影，使用原生成链）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/agent_connection.rs`（消费已生成的精确维护 Request／Completion／Decision；不在本任务实现 Agent handler）
- Modify `M/apps/desktop/src-tauri/src/plugins/dlubal_rfem/secrets.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/dlubal_rfem/mod.rs`（复用已持有的 native store／SecretService 的私有适配，不复制凭据后端）
- Modify `M/apps/desktop/src-tauri/src/plugins/manager.rs`
- Read/reuse `M/apps/desktop/src-tauri/src/plugins/commands.rs`（既有薄 typed adapter，实际保存／拒绝逻辑在 owner 内，不增加重复 command 校验）
- Create `M/apps/desktop/src-tauri/tests/plugin_configuration.rs`
- Modify `M/apps/desktop/src-tauri/tests/plugin_secrets.rs`
- Modify `M/apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`（只将已批准的 configuration 模块纳入精确源码白名单，保留命令／权限断言）
- Modify `M/apps/desktop/src-tauri/tests/plugin_host_boundaries.rs`（检查明确的软件域 import 与通用 native secret owner；不把 Host 同名模块当作业务耦合，不要求已撤销的未授权写入 dispatch）
- Modify `M/apps/desktop/src-tauri/tests/fixtures/plugins/transactions.rs`（保留原单 slot 默认，增加同一签名制品构建器的双 slot 测试输入）
- Regenerate `M/apps/desktop/src-tauri/resources/plugins/schemas/{host-contract.v3.schema.json,plugin-configuration.schema.json}`（Rust 唯一 owner exporter）
- Regenerate `M/apps/desktop/src/lib/plugins/generated/{host-contract.v3.ts,host-contract.v3.schema.json}`（原官方 compiler 的 `--host-v3-only`，保留旧 V2 dirty 输出）
- Import `P/schemas/{host-contract.v3.schema.json,plugin-configuration.schema.json,owner-contracts.json}`（同一 exporter 原字节与自动摘要；M 先交付，P 后同步）

**官方接点／Interfaces:** `get_configuration(package_id: &str) -> Result<PluginConfigurationV1,PluginError>`；`save_configuration(package_id: &str, expected_revision: u64, values: Value) -> Result<PluginConfigurationV1,PluginError>`；`SecretStore.set_slot(package_id: &str, field_id: &str, expected_revision: u64, value: CredentialValue) -> Result<SecretStatus,PluginError>`。values只有已验证Providerschema声明的普通非敏感字段；Host沿现有本地record/journal储存，无新配置DB。native `CredentialValue` 非 Clone／非 Serialize，T05 私有 HTTP `SecretValue` 保持原 typify 映射，二者不合并。secret status不给值。Credential target／opaque reference按稳定source/package/field归属确定，在已有Host record中保留，不随generation/卸装变化；当前已归属record的引用安全沿用，重装读取同一slot，不扫描凭据库、猜旧target或import INI。增加同 owner `SecretStore.delete_slot(package_id: &str, field_id: &str, expected_revision: u64) -> Result<SecretStatus,PluginError>`；连接验证意图沿 T11 request，实际 Provider/Agent 只读调用在 T14/T18实现，secret存储本身不认证。

- [x] **Step 1：test_nested_values_are_copied_and_revisions_cas、test_schema_rejects_unknown_or_secret_fields、test_restart_config_waits_for_old_resource、test_manual_key_has_no_ini_import_or_environment_fallback、test_required_secret_does_not_reject_empty_ordinary_config、test_save_returns_stored_unverified、test_active_or_unknown_resource_rejects_key_replace_and_delete、test_late_verification_cannot_validate_new_secret_revision。** R2保存后desired revision2/effectiveResourceRevision1/pendingApply=true；旧A服务／配置不变。

```rust
assert_eq!((desired_revision, effective_resource_revision), (2, 1));
assert!(pending_apply && old_resource_still_running);
assert!(unknown_fields_and_secret_in_ordinary_values_rejected);
assert!(empty_ordinary_config_saved_without_key && stored_unverified_not_connected);
assert!(busy_replace_and_delete_leave_key_and_old_resource_unchanged);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_configuration`、`cargo test --test plugin_secrets`；红灯应是set_config无效／硬编码slot或错误早重启。
- [x] **Step 3：实现 signatures。** 调用 T04 derive_configuration_rules；普通保存仅对 ordinary_schema 验证，full required Key 保留；secret仅对原字段约束验值，required slots与native关联交叉一致，普通输出不夹值。复用 Credential Manager／SecretService revision和pending journal；没有运行资源的首次保存可完成，有资源的更换／删除必须先调用 T05/T20 既有维护契约，busy/unknown拒绝且零secret副作用；T20 handler尚未实现就安全拒绝，不能提前替换，真实联验归T20/T24。字段需要改变已冻结运行资源时仅持久desired值，直到 T20授权无旧资源引用再apply；不用当前R2覆盖旧Resource配置。配置同步Agent引用确认前UI不报完成，unknown写回只read-back；SecretValue/Windows keyring继续零值泄露；安全替换后清除验证 revision、标 storedUnverified，禁止旧任务切新 Key；删除后 missingSecret，验证迟到结果必须匹配当前secret/resource revision。
- [x] **Step 4：上述测试PASS并验超长/控制字符/错误schema、secret删除不可逆与revision冲突。** 无业务字段的包合法空配置；不凭空给真实Provider增加synthetic units，fixture字段仅测泛化。凭据实际失效仍真实失败而非冻结旧密钥为有效。
- **安全 revision 的归属：** field revision 是单 slot CAS；资源引用的 `secretRevision` 代表整个凭据集合，沿同一 owner 对 slot revisions 作有界 checked sum 派生，空集合为 0，不另存重复计数。维护／应用／验证绑定集合 revision，不能要求所有字段计数相同。任一 slot pending 都使集合未结清，拒绝再次写删、应用或认证标记；仅明确 read-back 可结算观察到的存在性，不能据此宣称原写入成功或 API 已认证。T14 构造通用资源引用必须消费该集合 revision，不用 legacy installation 的单独 secret counter 代替。
- [x] **Step 5：出口／失败：** 保存与resource apply状态可分别读回；Agent不可达保留未确认，不强行重启/拆旧通道。供T19冻结values/revision、T26显示等待生效。 当前真实 status／drain 不能证明 logical Run、HITL、排队调用或 Provider 未知后台执行已归零；T20 维护 handler 接通前，首次 secret 保存、更换和删除均保持失败关闭。精确匹配 typed granted 的测试 fixture 只证明 Host 遵守维护决策，不算生产无资源证明；普通 desired 配置保存可独立验收，真实 secret／资源应用联验仍由 T20／T24完成。

**实际验收／交付（2026-10-14）：** 普通配置保存、exact granted fixture secret 保存与 legacy 写入／purge 拒绝均取得 compiled 行为 RED→GREEN；首审发现字段／集合 revision 混用及 pending 重放，两项经独立 RED、同 owner 最小修复和 Sol High 定向复审解决。最终冻结15个源码／测试文件，完整 `cargo test -j 1 --no-fail-fast` 实际 exit0：306 passed／0 failed／11 explicit native／external ignored、46 summaries、无 Rust warnings；focused五组31 passed／1 native ignored，fmt／Clippy `-D warnings`／check／diff及源码hash检查通过。前三次全量失败日志与首审301 passed／源码快照保留，不把历史边界清单或错误类别回归当架构 Gate 失败。Rust两项 owner exports、官方 V3 scoped compiler／check／CLI1／TypeScript通过，P导入6项及完整49项通过（590.169s），5份 owner契约原字节一致，旧 dirty V2输出与 Agent ABI不变。当前为组件／存储验收：没有真实 Credential Manager、Key、SDK／软件、WebView或生产维护HTTP／资源归零证明；真实 secret准入与resource apply仍待T20／T24，不能据此报RFEM已连接。M与P仅本任务明确路径分别交付；Git完成后记录实际SHA。

### Task 14 / T14：共同托管 process、必需凭据与自动连接

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T11–T13、P03；共享固定启动/端口/generation/匿名管道/恢复，保留工程连接owner与常规连接重建。

**Files:**

- Create `M/apps/desktop/src-tauri/src/plugins/host/runtime.rs`
- Create `M/apps/desktop/src-tauri/src/plugins/host/routines.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/{mod.rs,process.rs,agent_connection.rs}`
- Modify `M/apps/desktop/src-tauri/src/plugins/dlubal_rfem/lifecycle.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/rhino/lifecycle.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/manager.rs`
- Modify `M/apps/desktop/src-tauri/tests/{plugin_lifecycle.rs,plugin_host_boundaries.rs}`
- Modify `M/apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`（仅增加两个实际通用模块的精确内部路径／计数，不放宽用户命令权限）

**官方接点／Interfaces:** `ensure_provider(package_id: &str, configuration: &PluginConfigurationV1) -> Result<ConnectorDescriptorV2,PluginError>`；`reconcile_provider(package_id: &str) -> Result<PluginViewV2,PluginError>`。现有 owned process_tree、IPv4 loopback、safe generation bearer、bounded ready仍同一Host；receipt入口只能是受信包内固定python/module，不通用shell；T14在runtime定义 `observe_provider_status(package_id: &str) -> Result<ProviderExecutionViewV1,PluginError>`，仅解析已签名Provider lifecycle schema的有界状态帧（每帧≤16KiB，generation/递增sequence校验）；直到fresh状态被确认才把idle视为结清，丢帧/EOF/stale为unverifiable，不从错误字符串推断idle。native routines table按kind/version，实现已支持Windows适配；AgentPluginClient.consume T05 RFEMDiagnosticV2/DiagnosticResponseV2；T18已有只读primitive，实际维护借用／固定V2 handler联验归T20，不向仍为V1的diagnostics/rfem路径投V2请求。

- [x] **Step 1：test_install_default_enable_without_key_keeps_signed_preview、test_missing_required_secret_does_not_start_engineering_provider、test_read_only_verification_is_bounded_and_non_billable_probe_is_separate、test_unreachable_is_not_authentication_failure、test_disabled_plugin_keeps_retained_scope_transport、test_matching_transport_reconnect_does_not_change_configuration、test_recovery_is_bounded_and_never_replays_action。** 无依赖关闭才停服务，软件断连返回连接状态；metadata→软件就绪不更普通配置；错误bearer/endpoint拒绝。

```rust
assert!(installed_enabled_without_key && signed_preview_visible);
assert!(engineering_provider_starts_without_required_key == 0 && api_requests_without_key == 0);
assert!(disabled_but_retained_transport_alive);
assert!(reader_eof_is_unverifiable && dispatch_count <= 1);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_lifecycle`、`cargo test --test plugin_host_boundaries`；先因手动start/attach及早停旧资源断言 FAIL。
- [x] **Step 3：实现共同runtime/routines并从两lifecycle收敛通用过程。** 实现沿已有10秒Host调和周期进行本机transport准备，零Dlubal业务RPC；推荐5–30秒jitter及10分钟5次crash计数仅有独立策略primitive，尚未接入生产调和调用，不将其测试通过表述为真实节流生效（最终ruling见下）。启动工程模式前校验 required slots 和实际软件条件，无Key只发布安装/预览状态；保存不认证，工程session仍由Provider连接。新Key／显式验证／软件首次可达可触发一次只读验证，按既有operation/requestId与secret/resource revision合并；认证/授权/配额/不兼容停止自动RPC重试。consume T11 verify请求，在现有operation／维护保护下经固定Agent诊断／实际Provider验证，禁止任意工具代理；T18真诊断接线未完成时保持unverified/unsupported，不以list_tools充当认证。验证15秒预算、同步RPC尚未结束保留busy，确认纯只读且无其他依赖时才允许已有owned process-tree清理，不能杀RFEM或新增worker。把现有一次ready stdout reader续为单一bounded状态reader，ready/status schema来自Provider typed发行资料，Host不解释tool业务结果；RFEM从OperationControl真实摘要输出，Rhino不确定dispatch保持unknown。构建用 metadata-only 不作为正常缺Key启动策略，也不标工程ready；声明→真实连接采用P03确认的bootstrap/连接接点，状态区分storedUnverified/softwareUnavailable/verifying/authenticationFailed/authorizationRestricted/quotaRestricted/apiAccessRestricted/connected；同artifact/build/catalog/普通config可安全重建transport，先确认无未结调用／后台写，保留logical引用，T21重绑定；重启型普通R2不可借此绕过R1引用。
- [x] **Step 4：lifecycle/boundary tests PASS＋agent_connection目标测试。** 构造端口冲突/错误ready/owned tree失败；标准tool error与Hostprocess error区别，token不经proxy、不写MCP config，无软件无需全局Python。
- [x] **Step 5：出口／失败：** 共享process机制可用现有routine服务第三名字；无真实metadata包时只fixture验，T29/T30绿灯前不声称RFEM/Rhino无软件已接通。用户软件从不被停/重启。

**已执行的组件验收：** 2026-10-14 最终冻结11源码，官方VS环境单job `cargo test -j1 --no-fail-fast` 实际exit0，46 summaries／323 passed／0 failed／11既有ignored、零warning；fmt／Clippy／check／scoped diff-check通过，Sol High两轮scoped复审批准。保留原真实Provider bootstrap，第三内部插件使用原独立builder与真实embedded runtime、issued typed schema，零tool dispatch。已发表RFEM父退出仍保留Job／descriptor和descendant，拒绝新generation，actual shutdown回收；Rhino候选readiness通过后才提交／发表，CAS失败清除活动generation，旧owner不覆写。原319／fix1-v1 322各版本全量、所有行为RED及两次LNK1104环境失败独立保留，不套用到新源码。

**T14交付时未完成的生产接线（T20对应接线现已通过其独立验收）：** 本段记录T14交付当时的状态；真实维护、只读SDK诊断／合并、自动重连和生产状态输出当时尚未完成，未提前勾选。T20接通权威资源adapter、Host实际caller和V2固定验证；T21接通retained rebind；T29／T30随Provider唯一typed source提供真实bootstrap／状态decoder；T24联验IPC。T14交付时generic ensure为Unsupported、reconcile仅view、observe为Unknown；缺必需Key零工程启动／RPC，普通desired保存独立。未保存配置revision0不能伪造AgentResourceRef≥1，首次资源准备须先经同一snapshot/CAS保存已验证defaults。后续联合验收后才完成对应未勾选产品行为。

**最终联合关闭（2026-10-21）：** T20／T21／T24／T29／T30及T32–T35已分别完成实际接线和验收，T36完整Rust499（含生命周期／边界／连接与当前generic owner测试）及真实Host冷启动／缺Key预览补齐其交付时保留的产品接线项。复选框现按这些累计证据关闭，不将T14早期fixture追认为实机通过。T36原验收时，Spec8.3的推荐退避尚未接线，后台沿既有10秒周期；此历史限制由下文“追加修复”按用户授权处理。追加修复沿同一Host owner接入jitter／10分钟5次崩溃预算，仍保持原maintenance／unknown／retained-owner准入和零工程重放；最终状态以追加修复的实际验证记录为准，primitive测试单独通过不足以证明生产caller接线。

### Task 15 / T15：Rhino 延迟 Yak 安装、加载与 retry

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T12/T14、T20的维护接口（可先用typedfixture）；原生操作复用bundled Yak与既有peer验证。

**Files:**

- Modify `M/apps/desktop/src-tauri/src/plugins/rhino/mod.rs`；复用既有 `state.rs`／`yak.rs`／`software.rs`／`bridge_control.rs`，不重新开发安装器或 peer 协议。
- Modify `M/apps/desktop/src-tauri/src/plugins/host/installer.rs`（仅 native/software 不可变绑定的幂等 CAS）；Read `host/routines.rs` 的已有受控 routine。
- Modify `M/apps/desktop/src-tauri/src/plugins/manager.rs`
- Modify `M/apps/desktop/src-tauri/tests/{plugin_rhino_yak.rs,plugin_manager.rs}`（后者只适配 native retry 的 `.await`，原断言保留）；Read／回归 `plugin_rhino_manager.rs`／`plugin_rhino_stale_bridge.rs`；主要延迟激活／真实 BridgeSession fixture 测试位于现有 manager unit 模块。

**官方接点／Interfaces:** `PluginManager::reconcile_native` 复用 Host 的受控 native routine，consume exact SoftwareRequirementV1／owned pending operation／MaintenanceDecisionV1；produce磁盘native receipt与loaded Bridge的独立状态。通用安装后、既有 listener 与显式 async retry 使用同一入口；Yak安装本地包/list/uninstall，加载等待用户正常启动/重启。相同发行的认证加载观察不改变资产或 Provider generation，沿 native-only CAS；实际二进制变更仍须新 activate grant。

- [x] **Step 1：test_later_installed_rhino_advances_pending_native、test_yak_apply_needs_no_running_rhino、test_loaded_old_bridge_is_not_ready_for_new_provider、test_no_native_apply_uninstall_needs_no_yak。** apply未知/软件消失/归属冲突fixture不可reportactive；same发行正常handshake不被metadata scope阻止，二进制apply需无refs。

```rust
assert!(package_installed_before_software_exists);
assert!(disk_applied && waiting_for_normal_rhino_start);
assert!(!old_loaded_bridge_is_new_engineering_ready);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_rhino_yak`、`cargo test --test plugin_rhino_manager`；预期先因安装前must-have软件/取消语义 FAIL。
- [x] **Step 3：沿既有background reconcile/software probes自动推进。** 指定8.26.25349.19001存在且可信bundled Yak、无冲突operation/活动资源保护后apply/list/observe；没有软件为正常pending，不需修复包。磁盘已apply后等正常startup，package/version/ABI/capability/software handshake全核实才active；归属冲突／已知tamper不盲apply，重试先observe。
- [x] **Step 4：上两target＋`cargo test --test plugin_rhino_stale_bridge` PASS。** 首次安装、更新待重启、partialapply补提交/repair、软件移除和卸载各自结算；不新增standalone Yak下载或prepared-session框架。
- [x] **Step 5：出口／失败：** 包已装事实保持，native错误持续可见且可修复；不自动重启Rhino，不把存在旧receipt当新工程ready，真实Yak/Bridge证据在T33。

**本任务实际验收（2026-10-15）：** 软件后来出现、真实 native apply/recovery、认证 BridgeSession 加载／失联、归属冲突和旧版替换均复用 Installer／Yak／journal；native Active 与 MCP／工程 ready 分离，不推进 Provider generation 或资源 revision。审查发现纯临时维护拒绝后永久去重的 P2，真实 busy→结清同证据 RED 后修复为已有 pending 安装的两秒有界重检；每次重新验证并取得精确 grant，拒绝的用户更新不排队、unknown apply 不重发。修正后 native focused10 passed（9.54s）；冻结五文件最终 fmt／Clippy all-targets -D warnings／完整 cargo test／check 全部 exit0，46 个结果块共365 passed／0 failed／18 ignored，Sol High 最终 Spec／Quality 批准，原始 SHA 执行前后匹配。18 个忽略项未计为通过；真实 Rhino／Yak／Bridge／Tauri 属 T33，真实 V2 Provider startup／decoder 属 T30，通用资产更新卸载属 T16。本任务 Commit／Push／远程精确 SHA 另行核实后记录。

### Task 16 / T16：维护、更新、卸载与彻底清理

**Command cwd:** `M/apps/desktop/src-tauri`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T12–T15、T20/T22保护接线；有任务就拒绝，资产操作不抢引用。

**Files:**

- Modify `M/apps/desktop/src-tauri/src/plugins/{manager.rs,commands.rs,operation.rs}`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/{installer.rs,secrets.rs}`（复用现有 journal、Credential Manager adapter；不增加运行时）
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/registry.py` 及 `tests/integration/{test_plugin_maintenance_race.py,test_plugin_runtime_control_api.py}`（精确维护 ACK 重试、当前终态观察及新发行元数据过渡）
- Modify `M/apps/desktop/src-tauri/{src/lib.rs,build.rs,capabilities/default.json}`；生成三条窄 command permissions 与现有 ACL schema
- Modify `M/apps/desktop/src-tauri/resources/plugins/schemas/host-contract.v3.schema.json`、`M/apps/desktop/src/lib/plugins/generated/host-contract.v3.{schema.json,ts}`（仅 V3 owner exporter；不覆盖既有 V2 修改）
- Modify `P/schemas/{host-contract.v3.schema.json,owner-contracts.json}`（原字节导入与摘要，不手工维护消费者契约）
- Create `M/apps/desktop/src-tauri/tests/plugin_maintenance.rs`
- Modify `M/apps/desktop/src-tauri/tests/{plugin_installer.rs,plugin_secrets.rs,plugin_manager.rs,minimal_ipc_surface.rs}`
- Modify `M/apps/desktop/docs/tauri-engineering.md`、`M/apps/backend/agent-server/docs/architecture.md`、`M/docs/status.md`（实际维护／清理边界及组件验证限制）

**官方接点／Interfaces:** 实际窄入口为 async `update_generic(UpdatePluginRequestV1, now)`、`uninstall_generic(UninstallPluginRequestV2)`、`purge_generic(PurgePluginRequestV1)`，均返回 `Result<PluginOperationV3,PluginError>`；对应 IPC 为 `update_plugin_generic`、`uninstall_plugin_generic`、`purge_plugin`。consume T20 `AgentPluginClient.request_maintenance/complete_maintenance` 与生成 Decision；Host mutation lock、operation owner、安装/native journal 继续拥有资产事实。Installer 以不透明一次性 token 分离 `stage_package/commit_staged_package/discard_prepared_package`，不建立第二安装事务。

**T16 实际实现边界：** 更新先做短准入检查，可信 staging 后重新取得最终许可才发布资产；失败保留原 operation/grant，显式重试只核实已提交资产并补原 ACK 或补偿，不重放资产操作。默认卸载保留普通配置和凭据，彻底清理使用独立 intent、既有卸载 journal 及实际 Agent finish ACK。旧 physical resource 与最新 desired 配置/Key revision 分开，卸载仅允许同一签名发行版的单调 metadata revision，effective resource revision 不跨代放宽。新发行版启动承接旧资源的真实终态证明，不复用旧 descriptor，也不用新许可停止旧发行版。

- [x] **Step 1：test_paused_or_between_tools_is_busy、test_maintenance_and_new_capture_are_atomic、test_unknown_background_blocks_purge、test_reinstalled_revision_not_deleted_by_old_purge。** 拒绝时无队列、无secret删除；runtime/Data/native各项归属明确，未安装native直接跳过。

```rust
assert!(paused_scope_denies_maintenance && !operation_queued);
assert!(capture_wins ^ maintenance_wins);
assert!(unknown_execution_preserves_credentials_and_evidence);
```

- [x] **Step 2：Run（Tauri）** `cargo test --test plugin_maintenance`；预期当前只drain inFlight/先删除key等行为 FAIL。
- [x] **Step 3：实现verify/stage→受限维护→drain／背景结算→资产变更→observe/commit→owner确认。** 暂停/busy立即拒绝；permission绑定安装revision/operation/currentAgent身份。默认卸载保留configuration+credential；purge是独立intent按expectedrevision逐项结算，先移组件核实再删除secret，unknown证据保留。每次finish/drain错误处理，HTTP未知结果不假定解除。
- [x] **Step 4：上述target＋installer/secrets/agent_connection分别PASS。** 文件／Yakapply每个提交窗故障注入有补提交/补偿或repair；不承诺跨secret/filesystem原子rollback，不添加持久Agentmaintenance索引。
- [x] **Step 5：出口／失败：** 安全busy附当前会话引用，任务结束后用户重试才执行；等待native激活用Host现有状态，不长期占Agent维护锁；不删模型/软件/用户独立Skills。

**实际验证（2026-10-15）：** Agent 独立状态目录完整 suite `uv run --frozen python -B -m pytest -p no:cacheprovider -q --tb=short`：1107 passed / 49 skipped / 2 official beta warnings，exit 0，1419.70s；包含受控真实 API owner。Host `cargo test -j1 -- --test-threads=1`：404 passed / 0 failed / 18 ignored，47 个结果摘要，exit 0；`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo check` 均 exit 0。卸载 secret fixture 28 passed / 1 native ignored；P 的契约原字节导入与公开源码检查 6 passed。此前默认并行 Host readiness 失败、根 Manifest 篡改回归及 effective resource fixture 失败、Agent Windows 10055 setup 失败均保留原日志；修复后以上完整运行通过，未放宽权限或超时。实际源码哈希复核：Agent 370、Host 179、无关修改 41 均未变化；Sol High scoped reviews 无未结 P1/P2。生成 V3、文档、DAG 36/113、diff 检查通过，graphify AST 已更新。本任务证明确定性安装事务、受控 Agent HTTP 与 native fixture，不替代真实 Credential Manager、Rhino/RFEM 或通用前端验收；这些仍归后续任务。两仓库普通 Push 后分别以远程 ref 核实：M `1578408c4132ff2418952658fb7f92d02faf1538`、P `90ccdb46e994318a6501c64e4ef04e088576cd60`。正式 Stable 未发布。

## 阶段 D：Agent Server 与 MCP

### Task 17 / T17：已安装未连接的真实预览、稳定偏好与安全默认

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T05/T07/T09；Store只保存普通工具偏好，安装预览源于Host可信publication，实际工具仍真实MCP。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{types.py,preferences.py,registry.py,composition.py}`
- Modify `M/apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Modify `M/apps/backend/agent-server/app/security/auth.py`
- Modify `M/apps/backend/agent-server/tests/agent/{test_plugin_preferences.py,test_plugin_authorization.py}`
- Modify `M/apps/backend/agent-server/tests/integration/test_plugin_runtime_control_api.py`
- Modify `M/apps/backend/agent-server/tests/agent/{test_plugin_runtime_types.py,test_plugin_contract_schema.py}`（完整必需secret schema元数据验证／新增GET的同源生成对账）
- Modify `M/apps/backend/agent-server/scripts/export_plugin_runtime_openapi.py`；重新生成 `M/apps/backend/agent-server/schema/plugin-runtime.openapi.json`（仅新GET路由；不手工编辑生成文件）
- Modify `M/apps/backend/agent-server/docs/architecture.md`（仅已验证publication／稳定偏好及实际安全默认，Root单写者）

**官方接点／Interfaces:** `async PluginPreferences.read(identity: PluginIdentityV2, catalog: VerifiedToolPreviewV1) -> PreferenceSnapshot`；`async update(identity: PluginIdentityV2, catalog: VerifiedToolPreviewV1, expected_revision: int, changes: list[ToolPreferenceV2]) -> PreferenceSnapshot`。T17在types定义内部已验证视图VerifiedToolPreviewV1，consume T05的ToolPreferenceV2（三档disabled/ask/allow＋semantic fingerprint）；publication登记非执行清单，GET packages/<id>/tools无liveconnector也能工作。沿同一typed PreferenceResponseV2补GET /plugin-runtime/packages/{package_id}/tool-preferences并与PUT共享Agent权威偏好，不建第二Store或手工Frontend形状；T24消费同源生成client。

- [x] **Step 1：test_offline_preview_configurable_without_connector、test_stable_preference_survives_generation_and_unrelated_tool_change、test_changed_semantics_resets_only_changed_tool、test_large_signed_preview_separate_from_snapshot、test_missing_key_preview_has_no_callable_or_provider_start、test_required_secret_schema_metadata_is_not_secret_value。** 当前Rhino危险泛命令默认disabled，明确审核只读allow，write/unknown ask；MCPreadOnlyHint不能自己授allow。

```python
assert tools_visible_without_live_connector
assert missing_key_does_not_hide_preview and preview_creates_zero_callable
assert stable_tool_preference == previous_preference
assert changed_tool_preference == safe_default and large_preview_not_in_compact_snapshot
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_preferences.py tests/agent/test_plugin_authorization.py tests/integration/test_plugin_runtime_control_api.py`；预期connector-bound reset／未连接tools不可用 FAIL。
- [x] **Step 3：实现稳定 source/package/tool键、CAS/read-back和逐工具语义对账。** 已有Store adapter改验证稳定key；auth store namespace只允许生成规范的key、role原界线，不能放开任意Store。preview从host-only4MiBbody验证digest/identity，公开安全risk视图；required secret 缺项与工程ready状态只按Host安全投影展示，不能因可列工具认定工程已连接；新Snapshot引用该publication，不能从UI制造execution authority。
- [x] **Step 4：同测试PASS，错误source/digest/重复工具名/超量请求negativecontrol被拒。** 重连不清设置、移除工具不进入新任务；旧逻辑任务冻结旧prefs，卸载保留设置按新发行对账，不迁移旧connector记录为新真相。
- [x] **Step 5：出口／失败：** 普通配置revision仍Hostowner、此Store不存第二份配置；缺publication或过量失败不退回伪工具清单，preference写结果unknown只读回。

**完整配置schema接线注意：** 当前InstalledPluginPublicationV1.safe_publication的递归secret-key扫描同时覆盖configurationSchema，合法properties中的必需secret字段名会被误当明文值。T17接线前以真实required/writeOnly/password schema＋匹配secretSlots／ordinarySchema／无Key值验证有效RED并修正：配置schema是已验证元数据，不是secret值对象；仍拒普通values、普通schema和工具元数据中的实际secret注入，secret节点default/examples/const/enum等危险内容沿Host单一规则拒绝，不能通过删掉必需Key字段规避。

**风险证据的阶段边界：** T07目前只有pending内部fixture证据，没有已完成工程安全审核；此时即使声明readOnlyHint也默认ask，Rhino三个危险泛工具保持disabled。用户仍可选allow，不能越过ExecutionGate硬限制；内部安全默认函数只接受由后续真实发行验证接线确认的审核结果，不从MCP注解、UI或未验证额外元数据自己授信。T29／T30／T35必须以真实源码／声明／软件审核绑定验证已确认只读默认allow，进入G06前闭合；T17不得虚构审核清单或将暂时保守默认表述为最终全部默认已完成。

**实际验收／交付（2026-10-14）：** 初轮809 passed的证据及首审源码保留；secret schema／slot覆盖、raw JSON溢出数及15项新增lint经有效RED→最小修复与Sol High定向复审解决。最终冻结完整Agent命令 `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q --basetemp <本计划忽略临时目录>`：817 passed／49 skipped／2既有beta warnings、677.68s、exit0；focused95 passed、8.99s，包含真实官方SDK HTTP Store及生产Auth／控制接口。生成契约check、12源码hash及diff检查通过；Ruff完整命令仍exit1，当前17项与HEAD基线逐path/code一致，新增0，不宣称全量lint通过。当前V2登记与离线三档偏好不启动Provider或创造callable；V1执行保持原链，新Run／保留资源接线仍T19／T20，已审核只读默认allow仍待真实发行证据。M仅本任务12源码／测试／生成OpenAPI及直接对应架构／Plan进度文件；Git交付完成后记录实际SHA。

### Task 18 / T18：真实 MCPAdapter、稳定工具身份与冻结 wrapper

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T17、P03；复用当前discovery/canonical catalog/BaseTool，不用preview生成callable。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{discovery.py,catalog.py,connections.py,execution_gate.py,diagnostics.py}`
- Modify `M/apps/backend/agent-server/tests/agent/{test_plugin_discovery.py,test_plugin_execution_gate.py,test_plugin_connections.py,test_plugin_diagnostics.py}`
- Modify `M/apps/backend/agent-server/tests/integration/test_plugin_mcp_process.py`
- Modify `M/apps/backend/agent-server/app/control_api/plugin_runtime.py`（固定只读diagnostic的Host角色与生成V2类型接线；旧facade切换后T36退役）

**官方接点／Interfaces:** `stable_tool_name(identity: PluginIdentityV2, native_name: str) -> str` 在catalog.py，按Spec9.2映射版本1生成 `namespace__native_name`，普通名称无哈希；当前根产生dlubal_rfem__write_rfem_model／dlubal_rfem__calculate_rfem_model／rhino__create_layer。上限64、异常规范化／连续分隔／超长采用≤45字符语义词干＋__h＋canonical身份SHA256前16hex，词干namespace≤16、工具词干预算45-len(namespace)-2。规则完全在Spec9.2定义。新增同owner `validate_tool_aliases(entries: Sequence[PluginToolEntry], reserved_names: frozenset[str]) -> None`：在转dict前核唯一性，冲突抛toolAliasCollision；consume已有BaseTool集合／公开middleware.tools名称，不维护另一framework工具名单。原始native title/name/schema与实际client绑定保留在metadata/UI。 `discover_connector(descriptor: ConnectorDescriptorV2, *, expected_digest: str, cache_mode: str = "use", client_factory: Callable[[ConnectorDescriptorV2], Client] = create_plugin_client) -> AsyncIterator[DiscoveredConnector]` 保留现有asynccontextmanager/MCPAdapter/ClientGroup；固定只读 diagnose 继续经同一 adapter/canonical native identity 查询 applicationInfo，不能以旧generation前缀反找工具或把getTools当认证；T05导出的DiagnosticResponseV2只返回安全分类、当前secret/resource revision；`wrap_plugin_tool(tool: BaseTool, *, descriptor: ConnectorDescriptorV2, native_name: str, frozen_selection: ToolPreferenceV2, scope_ref: str, registry: PluginRegistry) -> BaseTool` 使用冻结选择＋实时registry安全准入，不再接latest preferences。DiscoveredConnector为discovery.py当前已有类型，替换descriptor consumer。

- [x] **Step 1：test_same_native_name_two_plugins_is_distinct、test_alias_stable_across_transport_generation、test_preview_is_never_callable_source、test_live_contract_mismatch_fails_closed、test_current_settings_do_not_change_old_wrapper、test_engineering_semantic_names、test_name_length_64_and_65_boundary、test_punctuation_unicode_and_double_separator_are_disambiguated、test_alias_unaffected_by_catalog_order_or_new_collision_candidate、test_suffix_or_reserved_name_collision_fails_closed、test_missing_key_or_metadata_mode_has_zero_engineering_dispatch、test_read_only_diagnostic_validates_actual_key_and_build、test_auth_and_quota_error_categories_remain_distinct_or_ambiguous。** 真实in-process/processMCP，output/annotations/_meta/input完整保留，UIpref变化旧callable不读latest拒绝。

```python
assert aliases["dlubal-rfem/write_rfem_model"] == "dlubal_rfem__write_rfem_model"
assert aliases["rhino/create_layer"] == "rhino__create_layer"
assert name_at_64_is_plain and len(name_at_65) <= 64 and "__h" in name_at_65
assert punctuation_alias != underscore_alias and not collision_overwrites_entry
assert alias_before_reconnect == alias_after_reconnect
assert adapter_discovery_called and preview_never_constructs_callable
assert no_key_application_constructions == no_key_engineering_dispatches == 0
assert saved_only_is_not_connected and unreachable_is_not_invalid_key
assert combined_auth_or_quota_reason_is_not_guessed and verification_has_zero_writes
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_discovery.py tests/agent/test_plugin_execution_gate.py tests/agent/test_plugin_connections.py tests/agent/test_plugin_diagnostics.py tests/integration/test_plugin_mcp_process.py`；预期旧generation前缀/每call读latest等目标FAIL。
- [x] **Step 3：按官方adapter得到BaseTool，在公开tool扩展点做稳定name/安全窄包装。** callable仍来自真实Tool和Client：在MCPAdapter的活动上下文内，通过公开adapter.client.list_tools取得一次真实MCP声明批次，用公开ClientGroup.resolve_tool核原始身份，完整校验该批次的signed canonical digest，再用官方公开as_langchain_tool转换同一批Tool对象。不得先验签一次list、再由adapter.list_tools重新读取另一批未完整验证声明；原始title/outputSchema/_meta与input/annotations同源。随后通过BaseTool.model_copy更新稳定name/安全metadata，保留官方coroutine、ClientGroup路由和native call绑定。即使原始工具名包含非法模型字符，也在模型注册前规范化，不能先把它发给模型。T19组合最终工具集合时调用同一validate_tool_aliases，已有base/公开middleware.tools名称直接采集，不按别名反解析native身份。scope内新连接可重新绑定相同契约callable，不能变集合/普通配置。普通工具调用在 MCP 分发前检查必需 slot／当前验证和软件条件，缺Key/declaration-only为零dispatch；已失效credential、断连、hard revoke每call校验。连接验证是固定只读意图的例外入口，要求已有Key/精确软件/API可达并有安全操作保护，通过实际Provider SDK获取认证及构建结果，不能调用写/计算/脚本；复用当前diagnostics/rfem路径及生成request/response；本任务先验证正常只读primitive和安全分类，Host operationId专用借用尚由T20接线前保持unverifiable/unsupported。T20在同一registry核准后才启用Host新role，不绕过维护禁用去用普通admit；本任务测试可注入现有fixture的受限admission，真正Host链归T20/T24，不新增工具协议／任意工具代理。同步RPC timeout仍busy，由T14已有Host安全清理核结算；Provider真实认证／访问限制类别完整安全投影，合并原因不猜。GraphInterrupt/取消正常传播，不把控制异常包装unknown；真实Provider resultUnknown类别/受验证标记必须传递给现有ExecutionGate，不能降成普通tool_error即释放。
- [x] **Step 4：上tests PASS并验证8/70真实工具声明的别名唯一性、64字符边界、Unicode／a-b与a_b／双下划线／长namespace、人工强制hash碰撞的fail-closed及final候选集合保留工具冲突；再验证freshdescriptor/lease、remote/stdio/query/header拒绝不变。** 不加自制MCPschema或工具HTTP代理，live discovery失败明确准备失败，不静默删冻结工具。
- [x] **Step 5：出口／失败：** 两插件工具身份相互独立且不随port变化；actualMCP未发现不执行。风险审核单独证据绑定release，不能仅hint允许工程写。

**实际验收与边界（T18）：** 最终59 focused passed／39.05s及完整854 passed／49 skipped／2既有beta warnings／676.22s／exit0；11文件冻结摘要一致，Sol High原审发现声明双读取漂移，fix1复审通过。真实MCP middleware复现3个两次读取失败并修复为同一批官方转换，另3个首批元数据失配拒绝用例通过；官方SDK／Provider源码不进入Agent。中间完整运行850 passed／4 failed为未修改Windows进程查询5秒Timeout，原失败记录保留；同查询0.403s，原4用例不改源码／helper／超时／断言重跑4 passed／22.27s，随后上述完整回归通过。Standalone Ruff实际exit1，既有13保留／新增0，未虚报lint全通过。当前V1 composition保留；scope及Host受限diagnostic借用仍归T19/T20，真实认证／工程软件归T29/T32；in-process只读响应不证明真实业务Key有效。8/70既有声明名称投影与语义别名核查不冒称两个真实Provider已经迁入或完成工程连接。Unicode目录投影已覆盖，但V2偏好原始名称旧限制须按T19移交先修正并同步消费者。

### Task 19 / T19：准入捕获 ordinary configuration 的 logical scope

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** P01、T13/T17/T18；替换物理factory重读配置，覆盖全部当前准入入口，不扩大public Runtime Context。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{run_scope.py,composition.py,catalog.py}`
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/types.py`；`M/apps/backend/agent-server/tests/agent/{test_plugin_runtime_types.py,test_plugin_preferences.py,test_plugin_contract_schema.py}`（T18移交的V2原始MCP名称消费者限制，V1保持原规则）
- Modify `M/apps/backend/agent-server/schema/{plugin-runtime.openapi.json,plugin-runtime.schema.json}`；`M/apps/desktop/src-tauri/resources/plugins/schemas/agent-control.schema.json`；`M/apps/desktop/src-tauri/src/plugins/host/agent_contract_generated.rs`；`M/apps/desktop/src/lib/plugins/generated/{agent-contract.ts,agent-contract.schema.json}`（既有单向生成命令输出，不手写）
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/host_contract_generated.py`（既有exporter先从当前Host配置schema生成Python消费者，再导出Agent契约，不能继续使用旧Host摘要／字段）
- Modify `M/apps/desktop/src-tauri/tests/plugin_contracts.rs`（同一生成消费者的现有配置fixture补齐Host已要求的effectiveResourceRevision／pendingApply，保留边界／字节／安全断言；不以旧fixture拒绝误称业务RED）
- Modify `M/apps/desktop/scripts/generate-plugin-contracts.mjs`；`M/apps/desktop/scripts/__tests__/generate-plugin-contracts.test.mjs`（为同一官方生成链提供`--agent-only`与`--check`，保留默认／`--host-v3-only`，避免覆盖用户dirty V2 Host输出；不新增生成器）
- Modify `P/schemas/{agent-control.schema.json,owner-contracts.json}`（同一import_contracts接点同步已验证Agent owner字节；主仓库先提交／Push核实，再独立同步P及CI，不复制人工schema）
- Modify `M/apps/backend/agent-server/app/security/{auth.py,run_requests.py}`
- Modify `M/apps/backend/agent-server/app/agent/{agent.py,run_context.py}`
- Modify `M/apps/backend/agent-server/app/agent/params/middleware/workspace_session/middleware.py`
- Modify `M/apps/backend/agent-server/app/agent/params/middleware/factory.py`
- Modify `M/apps/backend/agent-server/tests/agent/test_composer_references.py`
- Create `M/apps/backend/agent-server/tests/agent/test_plugin_logical_scope.py`
- Modify `M/apps/backend/agent-server/tests/agent/{test_run_requests.py,test_effective_run_context.py,test_graph_factory_access_context.py}`
- Modify `M/apps/backend/agent-server/tests/agent/{test_agent_export.py,test_run_config.py,test_workspace_approval_resume.py,test_phase5_interface_characterization.py}`；`M/apps/backend/agent-server/tests/fixtures/{workspace_execution_agent.py,knowledge_publication_server.py,subagent_concurrency_server.py}`（现有inspection／官方HTTP与Workspace审批fixture接通真实scope准入，纯fixture显式声明可信profile／无插件输入，保留原业务安全断言；不能用缺fixture导致的导入失败当作RED）
- Read／复用 `M/apps/backend/agent-server/tests/fixtures/phase6_approval_agent.py`（已导入同一Workspace fixture，无需重复接线）；Modify `M/apps/backend/agent-server/tests/integration/test_plugin_graph_factory.py`（inspection断言实际capture／borrow新接点均零调用，不保留已删除符号的空测）
- Create `M/apps/backend/agent-server/tests/integration/test_plugin_logical_scope.py`

**官方接点／Interfaces:** 在run_scope定义FrozenPluginConfiguration（深冻结values/revision/selection/release/Skills）和LogicalPluginScope（reference/Thread/logicalID、生命周期与实际资源引用）。`async capture_logical_scope(thread_id: UUID, logical_run_id: UUID) -> LogicalPluginScope`、`resolve_logical_scope(scope_ref: str, thread_id: UUID) -> LogicalPluginScope`；config.configurable仅server-onlyopaque reference，EffectiveRunContext增加安全optional引用，middleware checkpoint保存；Store不复制全部快照。

**物理借用接点：** composition内部`capture_scope_inputs(thread_id,logical_run_id,*,scope_ref)`只原子冻结可信publication／资源／选择并pin逻辑依赖，T20接通唯一registry owner；不把MCP／AnyIO Client或lock context跨任务保留。当前factory通过内部`borrow_logical_catalog(scope)`按冻结身份与expected digest重开官方MCPAdapter会话，取得真实callable，finally在同一任务关闭物理借用，继续保留逻辑scope。缺adapter或所需R2资源明确准备失败，不能读latest或借R1顶替。read/schema/update inspection复用现有middleware的惰性安全上下文保持拓扑／state schema一致，不捕获scope或创建Skills快照／工程资源。

**T18消费者移交，须先完成：** 当前ToolPreferenceV2.nativeToolName复用了V1 ASCII／128字符限制，而锁定官方MCP Tool.name为str。V2原始身份沿官方声明接受，模型可见名称仍严格用T18安全别名；保留body大小、工具数量、签名目录成员及fingerprint验证，不能用宽名称绕过身份授权。先以真实签名预览／偏好保存／冻结wrapper验证Unicode、标点及超长原名的RED→GREEN，再从唯一types.py导出和同步Rust／TS／P消费者；V1 legacy规则不变。T18已验证Unicode目录投影，尚不能据此宣称该旧偏好限制已解决。该修正不增加任务／DAG边，不得带着限制进入本任务的普通配置冻结路径。

- [x] **Step 1：将T01的快照/HITL/ordinary-config与拒绝准入断言接到真实productionfactory；跨Thread retained资源和维护barrier的完整产品接线在T20验，本任务资源adapter可用T01的fixture，不提前复制registry维护实现。** test_factory_finally_keeps_hitl_scope、test_next_message_captures_latest_configuration、test_all_public_inputs_reject_scope_injection、test_pending_new_resource_is_explicit_preparation_failure、test_composer_reference_survives_disable_in_old_scope。只加兼容server-state字段，不随意改现有source schema版本或KB/child实现。

```python
assert a.configuration_revision == resumed.configuration_revision == 1
assert b.configuration_revision == 2 and scope_injection_rejected
assert old_composer_reference_available and pending_resource_is_explicit_failure
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_logical_scope.py tests/integration/test_plugin_logical_scope.py tests/agent/test_run_requests.py tests/agent/test_effective_run_context.py tests/agent/test_graph_factory_access_context.py tests/agent/test_composer_references.py`。红灯应为真实App config漂移／scope缺失，不是prototype假通过。
- [x] **Step 3：Auth原位注入，existingfactory解析并保持logicalID。** 首次ID由server产生，Workspace lazy session用同一context.logical_run_id；HITL旧checkpoint引用原scope。现有 `create_composer_reference_middleware(plugin_catalog=...)` 不再读全局registry.eligible反向否定旧任务，而从本轮冻结catalog确认引用；实际配置消费者读取scope或匹配的旧Provider配置，不自动把全部配置文本注入模型。ordinaryvalues必须deepcopy/freeze，构建graph用同任务物理borrow的冻结catalog／scope Skills；read/schema/update factory无捕获/Provider启动且topology一致。需要R2资源而现有只R1时不获取R1 resource，准备失败后根据官方接纳事实释放本次scope，R1旧Run继续；不因R2逻辑intent阻住后续安全apply。
- [x] **Step 4：上述tests＋已有skills/access-context tests PASS。** 排队之后保存、resume不同物理run_id、其他Thread的快照隔离、注入config/context/command.update/初始state均验证；T20再核跨Thread真实资源保留、官方reject cleanup与unknown接纳读回；本任务验证candidate取消／失败清理，不冒充已接通该产品结算。existingWorkspace/permission/attachment/auth行为无越界变化。
- [x] **Step 5：出口／失败：** reference缺失/已释放resume安全拒绝；不重新捕获latest顶旧任务。scope仅当前进程，重启恢复非目标；旧Thread历史可读，新消息保持当前合法业务绑定。

**本任务实际验收（2026-10-14）：** 唯一类型owner的V2原始MCP名称限制已解除，Host Python／Agent JSON／Rust／TS从同一官方生成链同步，V1规则保留。最终Agent完整876 passed／49 skipped／2官方beta warnings，687.68s，exit0；151项生成后focused、修复focused23、真实Skills registry取消RED→GREEN均留有证据。初始完整12失败与Blockbuster阻塞诊断、Rust2旧fixture失败保留；没有修改KB／子智能体业务或削弱断言。最终Rust fmt／Clippy／check／完整323 passed／11 ignored、零warning，Sol High scoped复审批准。27实施source及9生成／支持／长文档hash冻结。生产capture adapter仍未接通，显式准备失败；真实pin、零插件生产准入、queued接纳／unknown／terminal结算、维护、跨Thread资源保护必须在T20完成；正式DB／HTTP在T22联验，实机不由本任务测试替代。M提交／Push后再独立同步P两个owner文件、测试和CI；P完成前不标记跨仓库交付完成。

### Task 20 / T20：活动引用、retained connector 与短维护互斥

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** P01/P03、T19、T05/T14；给C的关闭/重启配置/维护及Key变更提供权威结论，保留logical scope而非只inFlight。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{registry.py,run_scope.py,composition.py}`（在实际composition安装资源准入adapter并验证无插件路径；不能将T19缺adapter的失败关闭当作可用生产准入）
- Create `M/apps/backend/agent-server/tests/fixtures/plugin_control_http_server.py`、`M/apps/backend/agent-server/tests/integration/test_plugin_control_http_server.py`（仅测试进程，挂载真实control routes；匿名stdin传测试Host token，loopback端口0，EOF回收，用于Rust Host真实HTTP联验，不新增生产runtime）
- Modify `M/apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/diagnostics.py`（T18已有只读primitive的维护operation借用接线）
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/types.py`、`M/apps/backend/agent-server/app/security/auth.py`；Create `M/apps/backend/agent-server/app/agent/plugin_runtime/publication.py`、`M/apps/backend/agent-server/tests/agent/test_plugin_publication.py`（Host提交签名标准MCP声明，由Agent唯一owner派生声明指纹；完整目录摘要仍绑定展示内容，声明指纹不证明Provider处理函数等价）
- Modify `M/apps/backend/agent-server/scripts/export_plugin_runtime_openapi.py`及其既有生成消费者；新增完整安装inventory和安全执行观察由同一Agent typed source生成，不另建Provider协议
- Modify `M/apps/desktop/src-tauri/src/plugins/host/agent_connection.rs`
- Modify `M/apps/desktop/src-tauri/src/plugins/host/{installer.rs,secrets.rs}`、`M/apps/desktop/src-tauri/src/plugins/commands.rs`（独立Store CAS、可信原始声明校验，以及已有secret命令的最小真实保护接线；其余通用Client／事件／UI仍归T24）
- Modify `M/apps/desktop/src-tauri/src/plugins/manager.rs`；`M/apps/desktop/src-tauri/src/plugins/host/{runtime.rs,routines.rs}`（消费已核实的维护决定，接通T13凭据／T14资源apply、Stop及固定验证caller；不得把T14的Unsupported／Unknown组件边界当作已完成生产接线）
- Modify `M/apps/backend/agent-server/tests/agent/test_plugin_registry.py`
- Modify `M/apps/backend/agent-server/app/agent/approval_state.py`（复用官方SDK读回）
- Create `M/apps/backend/agent-server/tests/integration/test_plugin_maintenance_race.py`
- Modify `M/apps/desktop/src-tauri/tests/plugin_agent_connection.rs`
- Modify `M/apps/desktop/src-tauri/tests/plugin_contracts.rs`（完整 V2 inventory／executionObservations fixture 对齐唯一生成契约，保留数值、版本、UTF-8 字节上限及超限拒绝断言）
- Modify `M/apps/desktop/src-tauri/tests/{plugin_installer.rs,plugin_secrets.rs,plugin_manager.rs,plugin_lifecycle.rs,fixtures/plugins/mod.rs}`（既有验证调用改为 async，仅调整必要 await 并保留原安全断言）；Modify `M/apps/backend/agent-server/tests/agent/{test_plugin_contract_schema.py,test_plugin_diagnostics.py,test_plugin_logical_scope.py,test_plugin_execution_gate.py,test_run_config.py}`、`M/apps/backend/agent-server/tests/integration/{test_plugin_logical_scope.py,test_plugin_runtime_control_api.py,test_rhino_plugin_runtime.py}`（真实新边界回归，保留原工程及安全断言）
- Modify `M/apps/backend/agent-server/tests/fixtures/{knowledge_publication_server.py,subagent_concurrency_server.py,workspace_execution_agent.py}`，仅更新孤立无插件fixture的真实空inventory／生产准入接点，不修改知识库、子智能体或Workspace业务实现

**官方接点／Interfaces:** `PluginRegistry.acquire_scope(scope: LogicalPluginScope) -> None`、`release_scope(scope_ref: str) -> None`；`begin_maintenance(request: MaintenanceRequestV1) -> MaintenanceDecisionV1`；`finish_maintenance(completion: MaintenanceCompletionV1) -> MaintenanceDecisionV1`。Host同名固定HTTPclient消费T05生成types，Decision含granted/busy/unverifiable、safeThreadrefs、operation/revision；Completion绑定同一request并将observed限定为completed/compensated/repairRequired/pendingActivation。新增同owner `admit_verification(descriptor: ConnectorDescriptorV2, operation_id: UUID) -> AsyncIterator[None]`：仅Host角色、当前已授予且未finish的维护operation及固定applicationInfo验证，核发行/config/secret/generation/revision一致，借用同一inFlight计数；普通工具和新scope仍禁止。逻辑引用及后台工程写非零时不授此保护，未匹配operation拒绝，不开通用工具例外。logical scopes仍位于existingrun_scope，registry只维护引用/transport。run_scope定义 `async settle_logical_scope(scope_ref: str) -> Literal["retained","released","unverifiable"]`，消费官方runs.get／threads.get_state和Provider已验证状态；无未结图／队列／interrupt／attempt／后台写才release。

- [x] **Step 1：test_disable_does_not_revoke_retained_descriptor、test_two_threads_release_independently、test_capture_and_maintenance_never_both_win、test_background_unknown_stays_busy、test_r2_pending_capture_does_not_hold_r1_resource、test_key_replace_delete_and_verify_use_same_resource_protection。** 事件barrier模拟prefsave/disable/CAS/maintenance，inFlight=0/HITL仍busy；正常完成、工具错误、取消分别断言旧scope正确释放，after_agent/factory finally不能单独替代官方终结事实。

```python
assert old_scope_transport_retained and new_scope_has_no_disabled_plugin
assert released_scope_a_does_not_release_scope_b
assert not (capture_granted and maintenance_granted)
assert busy_key_mutation_has_zero_secret_changes and verify_timeout_keeps_protection
assert owner_verification_borrow_allowed and ordinary_tool_during_maintenance_rejected
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_registry.py tests/integration/test_plugin_maintenance_race.py`，红灯应当前replace撤旧或drain误准入。
- [x] **Step 3：在现有lock加入new候选／retained按release+config resource key区分和活动引用计数。** disable停止新scope获取、旧scope认证仍合法；maintenance短锁关闭newcapture并核logicalrefs，再经Host已验证generation/sequence的ProviderExecutionViewV1核inFlight/background/unknown；状态失联或不新鲜为unverifiable，不能以MCPcall已回复推断工程执行终结。未知不授许可；相同resource normal handshake/reconnect不需零scope。after_agent只标完成候选，factory finally只归还物理借用；在现有status/read-back/新消息准入/维护intent处调用settle_logical_scope，以官方runs.get和threads.get_state确认本逻辑任务无queued/running物理run、next/tasks为空且无interrupt，再核attempt/Provider后台结清后释放。checkpoint尚未提交或读回失败保留引用；Provider状态更新沿既有Host→Agent同步触发同一核实，不开新轮询服务。新配置apply只看需要替换的旧实际资源引用，不为无法准备的R2任务保留假旧资源。将T13更换/删除Key与T14/T18固定只读验证接入同一维护保护；diagnostic用operationId的专用只读借用，不能走维护期间被禁止的普通registry.admit形成死锁。Host guarded诊断实际role/handler在此启用，真正Agent/Host联验：活动或未知写时busy且零secret修改；验证timeout未清理不finish；首次无运行资源保存不受未来handler缺口阻塞。
- [x] **Step 4：Agent tests PASS；Run（Tauri）** `cargo test --test plugin_agent_connection`；结合T16 fixture维护成功/忙碌/失联/过期operation都准确。任何终结只释放本任务，HTTPunknown不误解除其他operation。
- [x] **Step 5：出口／失败：** 无持续reservation/fence/持久索引；Host ownoperation/pendingnative仍可阻不一致发行，Agent进程变动旧许可失效。活资源全部核实才允许更新卸载，不因error/success物理状态猜结清。

**实际验收（2026-10-15）：** Agent完整955 passed／49 skipped／2官方beta warnings（775.80s），Rust完整354 passed／0 failed／18 ignored（46 summaries），fmt／Clippy `-D warnings`／check均exit0，零Rust warning；Sol High对Agent与Host实现范围及最终增量批准，无未关闭P1/P2。37份实施源码／测试hash匹配，生成owner／TypeScript检查通过。真实签名内部fixture＋生产HTTP R1→R2联验1PASS221.15s；实际V2父进程退出后descriptor／generation保留、后代继续、维护拒绝和Job0／EOF清理1PASS16.14s；显式运行的真实HTTP凭据维护对照1PASS5.80s、缺Key准备补偿后可重新取得原维护许可1PASS4.98s。默认ignored包括4个子进程入口、3个独立fixture用例与11个外部检查，不将skip或受控native seam当真实Provider decoder／RFEM／Rhino／Credential Manager／WebView验收。

**范围与交接：** 同一registry owner已接入完整V2 inventory、逻辑资源准入／保留、维护和官方SDK终结读回；Host接入原grant、独立Store/config/slot CAS、fixed只读验证及受保护资源替换。未知候选在同一Manager有界volatile owner中保留，不新增持久索引、审批运行时或退出恢复。默认旧V1 transport不能建立V2配置绑定，旧测试保留generation／heartbeat／busy／树清理断言并明确拒绝未绑定publication，实际V2正向用例另行验证已发布资源保护。真实生产状态decoder归T29/T30、native资产维护归T16、完整Stop／任务结算归T22、插件Skills及非callable配置捕获归T23、真实Client/UI归T24以后。public `get`仍有三次完整资产校验；本期没有用缓存或延长观察期限掩盖该性能成本。

**T14移交的真实边界：** 当前两Provider仅输出ready，Host的有界连续reader与本地observation不另造wire schema。T20接通权威维护／诊断与Host实际caller；实际signed startup／lifecycle decoder及连续帧分别在T29／T30随各Provider唯一typed source联验。缺decoder、EOF、stale或未结背景结果仍是unverifiable，不能为了通过维护测试人工宣称idle。T24只负责真实typed IPC接线，不替代此处Agent／Host资源保护。

### Task 21 / T21：HITL 原 scope 与稳定 action/claim 身份

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** P02、T18–T20；审批恢复保留普通配置，transportgeneration不制造新attempt。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/params/middleware/approval/{normalizer.py,middleware.py}`；`gate.py`／`types.py` 的既有 ActionIdentity、ExecutionPermit 与 claim owner 保留，只读核对并回归。
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/catalog.py`；`execution_gate.py` 保留既有真实资源准入，只读核对并回归。
- Modify `M/apps/backend/agent-server/tests/agent/test_approval_action_normalizer.py`；回归已有 `test_approval_gate.py`／`test_plugin_execution_gate.py`。
- Modify `M/apps/backend/agent-server/tests/integration/test_plugin_approval_execution.py`

**官方接点／Interfaces:** 保留当前 `ActionNormalizer.normalize(tool_call: Mapping[str,object], *, mcp_registry: MCPRegistry | None = None, network_mode: Literal["offline","online"] = "offline") -> NormalizedAction`，内部新增 `plugin_action_binding(scope: LogicalPluginScope, native_tool_name: str, *, identity: PluginIdentityV2 | None = None) -> dict[str,object]` 产生稳定release/config/catalog/tool binding；跨插件同名时须传真实稳定身份，缺失或歧义拒绝。ExecutionGate继续当前 `ExecutionAttemptRepository.claim` 与 `ExecutionGate.dispatch(*, action, identity, permit, handler)` owner。不换logicalID、toolCallID、grant/permit/claim事实；连接校验单独live descriptor，NormalizedAction 仍保留实际 live ToolIdentity，不以摘要伪造连接身份。

- [x] **Step 1：test_preference_and_configuration_edits_do_not_change_pending_action、test_matching_generation_reconnect_preserves_action_hash、test_prior_claim_never_dispatches_twice、test_contract_or_hard_deny_still_rejects。** 断言同一logical/toolcall/action旧claim存在时dispatch总数1，permit上下文不符安全失败。

```python
assert pending_action_hash == resumed_action_hash
assert claim_key_before == claim_key_after
assert engineering_dispatch_count == 1 and hard_deny_still_enforced
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_approval_action_normalizer.py tests/agent/test_approval_gate.py tests/agent/test_plugin_execution_gate.py tests/integration/test_plugin_approval_execution.py`；预期当前generation/livepreference参与action使目标FAIL。
- [x] **Step 3：用plugin_action_binding替换livegeneration参与普通动作身份的部分。** canonical args/hardpolicy/permit/attempt原机制保持；mcp transport重新discovery且artifact/build/catalog/冻结普通config完全匹配才可重新绑定；身份漂移拒绝，已dispatch从不通过改hash/key恢复。软件busy、断连、credential真实性仍即时生效。
- [x] **Step 4：tests PASS＋approve/reject各自官方Command恢复与旧scope断言。** metadata notready故障不吞interrupt/取消，已claim unknown不重发，即使newphysicalrun。
- [x] **Step 5：出口／失败：** 新插件仍走原安全pipeline，首批无新elicitation审批系统；真实工程操作防重放证据T32/T33/T34补，fixture绿灯不称exactly-once。

**本任务实际验收（2026-10-15）：** 原 transport generation／live preference 参与 pending action 摘要的行为 RED 已修复；稳定 binding 来自原 scope，实际 live ToolIdentity 保留，缺失／歧义／disabled 与真实声明漂移拒绝。真实 registry＋两次 MCPAdapter discovery＋官方 checkpoint/Command 恢复覆盖 approve／reject、已完成／unknown claim 不重发及资源结算；这些是组件证据，不替代 T32–T34 工程验收。Sol High 审查发现的 annotations 字段别名 P2 经真实 MCP RED 3 failed／1 passed 后修正，wire hash 保持，指定及邻接十文件 155 passed（45.03s）。最终冻结候选完整 `uv run --frozen python -m pytest -q`：977 passed／49 skipped／2 既有官方 beta warnings，793.75s，exit0；五文件执行前后 SHA 一致，Sol High scoped 复审批准，无未结 P1／P2。未改变 public DTO、schema、ExecutionGate/claim owner、Workspace、知识库或独立 Skills。完整生产 Stop／放弃结算仍归 T22；真实软件和 UI 验收尚未执行。本任务 Commit／普通 Push／远程 SHA 另行核实后记录交付。

### Task 22 / T22：Stop／放弃整群审批与安全结算接线

**Command cwd:** `Agent=M/apps/backend/agent-server；API=M/apps/backend/api-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** P02、T19–T21；将接口实验落到既有coordinator/SDK/ExecutionGate，避免paused任务永久锁插件。

**Files:**

- Modify `M/apps/backend/agent-server/app/security/{approval_resume.py,run_requests.py,auth.py}`
- Modify `M/apps/backend/agent-server/app/agent/approval_state.py`
- Modify `M/apps/backend/agent-server/app/control_api/plugin_runtime.py`
- Modify `M/apps/backend/agent-server/tests/agent/{test_approval_resume_boundary.py,test_run_requests.py}`
- Modify `M/apps/backend/agent-server/tests/agent/test_run_config.py`、`tests/integration/test_plugin_end_feasibility.py`（后者相对 Agent cwd：只校准无 server-held end intent 的裸 state-write 拒绝断言及证据层级，其余冻结／审批／防重放断言保留；真实生产 HTTP 证明来自新 task-end 集成测试）
- Modify `M/apps/backend/agent-server/tests/support/agent_server_process.py`、`tests/agent/test_agent_server_process.py`（后者相对 Agent cwd：真实 SDK teardown 暴露的历史 PID 误归属；creation time／原 Popen handle 核验与同 handle 强制清理，禁止 taskkill `/T` 扩展到未核实进程，保留原进程树／端口／checkpoint 持久化测试）
- Create `M/apps/backend/agent-server/tests/integration/test_plugin_task_end.py`
- Modify `M/apps/backend/agent-server/app/workspace_runtime/session.py`（仅复用／暴露当前draft结算入口，禁止重构Workspace）
- Modify `M/apps/backend/agent-server/app/workspace_runtime/{api_server_client.py,types.py}`（现有typed HTTP边界，只增加精确draft放弃接点）
- Modify `M/apps/backend/agent-server/tests/agent/{test_workspace_runtime_session.py,test_workspace_runtime_clients.py}`
- Modify `M/apps/backend/api-server/src/modules/workspaces/{service.py,internal_routes.py,sync_schemas.py,models.py,enums.py}`（已有业务owner；不改知识库或通用Workspace语义）
- Create `M/apps/backend/api-server/migrations/versions/0009_allow_workspace_task_draft_abandon.py`（实施基线migration head为0008；实施时若其他工作占用序号，先核最新head，仅为本任务新增前向revision，禁止改历史migration）
- Modify `M/apps/backend/api-server/tests/unit/modules/workspaces/test_workspace_service.py`；`M/apps/backend/api-server/tests/integration/{test_workspaces_api.py,test_workspace_migrations.py}`
- Modify `M/apps/backend/api-server/src/infrastructure/app_factory.py`；Create `M/apps/backend/api-server/tests/integration/test_application_database_lifecycle.py`（实际 PostgreSQL 全量暴露的既有 app-owned engine 未释放；只在 lifespan 最外层 finally 调官方 dispose，正常／启动失败／退出失败均回收，不改服务 cleanup 顺序）
- Modify `M/apps/backend/api-server/tests/conftest.py`、`tests/integration/test_workspace_{apply_recovery,runtime_binding,sync_models,task_expiry,tasks}.py`、`tests/unit/modules/knowledge/test_retrieval_route.py`（均相对 API cwd：每例唯一临时数据库，校准当前 typed contract 与既有 Thread 粒度，保留工程后条件和精确断言；知识库仅 route unit fixture 使用官方无 lifespan ASGITransport，不改产品代码）
- Create `M/apps/backend/api-server/tests/support/plugin_task_end_server.py`、`tests/integration/test_plugin_task_end_fixture_cleanup.py`（后者相对 API cwd：独立 API 环境运行真实 App／HTTP／唯一临时 PostgreSQL，供 Agent 联验；Windows ready 文件删除失败仍须清理精确测试数据库并释放 engine，保留原错误，不读取或迁移日常应用数据库）
- Modify `M/apps/backend/api-server/docs/architecture.md`、`M/apps/backend/agent-server/docs/architecture.md`、`M/docs/status.md`（只更新真实owner接线和证据；未验证不报可用）

**官方接点／Interfaces:** `async ApprovalResumeCoordinator.end_task(request: EndTaskRequestV1) -> EndTaskResultV1`；`async ApprovalStateClient.update_for_end(thread_id: UUID, checkpoint_id: str, patch: dict[str,object] | None, as_node: str) -> dict[str,object]` 调官方SDK threads.update_state/get_state，角色沿runtime principal；end请求仅UIintent经当前Thread/binding授权。produce ending/ended/externalResultUnknown，非第二Runstatus。

- [x] **Step 1：将T02换为真实App boundary，新增 test_end_rejects_stale_or_partial_interrupt_group、test_two_updates_hold_ending_guard、test_runtime_state_write_requires_exact_server_end_intent、test_completed_results_and_claims_survive_abandon、test_workspace_draft_is_settled_by_its_owner。** Role/runtime直接任意state仍403，repeat点击不发生第二工程写，未知result不能取消成未执行。覆盖已打开 Task／overlay=0／无 DraftReference 的只读或无变化运行；session 的 `test_end_without_a_draft_settles_only_the_exact_frozen_lease` 与真实 App／SDK／API 联验验证原 lease 终结、引用释放、下一消息获准，以及其他 Thread 草稿保留。

```python
assert arbitrary_runtime_state_write_status == 403
assert partial_end_keeps_ending_guard_and_resource_refs
assert final_next == () and final_tasks == () and undispatched_calls_are_paired
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_task_end.py tests/agent/test_approval_resume_boundary.py tests/agent/test_run_requests.py`。预期App当前missing结束path／Auth拒绝导致目标FAIL，不能用syntheticprobe替代。
- [x] **Step 3：沿现有Thread coordinator串行claim结束intent，与new消息/Respond共享guard。** running用官方cancel并读回；paused先核精确checkpoint/全群/attempt，写只有未dispatch的status=error取消回执（稳定ToolMessageID），保留安全账本，再官方END。runtime写只在run_requests验证server-held ending intent的Thread/checkpoint/阶段/精确patch摘要后用请求Context标记让Auth允许该唯一state-write；不存在intent、其他字段/goto／客户端调用均拒绝，marker在finally清除。不从私有worker拿checkpointer。
- [x] **Step 4：两次update＋read-back成功才释放；中途失败ending保持、限制重试/消息。** 复用当前draft/执行环境owner结算；无草稿但已打开 Task 时，在环境清理确认后，用既有 typed lease GET／abort／读回核对冻结身份，仅结算原 interrupted lease，已 aborted 的精确重试可确认；completed／其他逻辑任务、旧 overlay／stage／内容保持，不伪造 DraftReference。Provider后台/unknown查现有execution事实，未结则仅停止图、不放维护、不deletecredential。同命令绿灯＋workspace_approval_resume/gate原测试。 Run（本任务Agent cwd）：`./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_task_end.py tests/agent/test_approval_resume_boundary.py tests/agent/test_run_requests.py tests/agent/test_workspace_approval_resume.py tests/agent/test_approval_gate.py`，预期PASS。
- [x] **Step 5：出口／失败：** 已停止与工程结果待核实准确区分，UI可继续同Thread新消息仅在结清后；不要删除checkpoints或改写未知结果，不开放通用“任务管理”路由，状态刷新仍官方Runtime。

**P02实际缺口的最小接线：** T02验收时seal_pending_draft只stage／seal并保留草稿，commit_pending_draft会实际apply，不可拿来结束；当时API尚无精确Task draft abandon。T22在已有Agent-principal internal Workspace模块增加精确task/logical_run/interrupt/expected_overlay_version的abandon操作，API owner锁定task和stage、拒绝stale/unsealed/active lease/commit/apply/recovery/unknown，清理本Thread当前未提交的累计overlay，不改已应用工程文件或另一个Thread。沿既有stage状态新增abandoned及前向constraint migration，保留受现有Task expiry限制的精确重试事实；只删除锁定旧版本拥有的blob keys，禁止锁外cleanup_prefix误删新任务。重复请求及清理失败安全重试，不复活旧草稿；旧stage-create遇abandoned明确冲突。Agent采用已有strict HTTP/typed边界，END与read-back、owner草稿ACK和自有执行环境结算全部成功前维持ending/资源引用；unknown工程结果继续待核实。无新任务系统、数据库或插件持久化索引。

**API验收：** 从API cwd运行 `uv run --frozen pytest tests/unit/modules/workspaces/test_workspace_service.py tests/integration/test_workspaces_api.py tests/integration/test_workspace_migrations.py -q`，以及适用API全量、Ruff/mypy/lock检查。必须通过已有shell-only API_SERVER_TEST_ADMIN_URL fixture创建唯一一次性PostgreSQL数据库，验证row-lock与commit竞争、旧引用重放、新overlay保留、blob cleanup失败重试及principal边界；不得迁移或写应用opendesign数据库，不以全部skip／SQLite替代通过。Agent上述focused并加入session/client测试，精确结束请求不开放任意runtime state更新。

**本任务实际验收（2026-10-15）：** 生产 App／Auth／官方 SDK 的 End、精确 server-held state-write、整群回执、并行已完成结果保留、两次更新／读回与 Stop／Respond 竞争已接线；未知工程结果继续保留引用，不自动重放。Workspace 草稿由既有 API owner 精确放弃，原 interrupted lease 在同一事务结算；只读／无变化 Task 的无草稿分支经真实 RED 后补齐原 lease GET／abort／读回，精确重试、下一消息与其他 Thread 草稿保留通过。pure154、真实双模式 API／临时 PostgreSQL 联验2、Windows 自有进程 helper25 的 scoped 检查与 Sol High 审查通过。API 冻结20文件完整575 passed／16 skipped／2既有 warnings，格式／Ruff／mypy／lock exit0；必要的原 app-owned engine dispose 和测试隔离修正保留旧工程断言。最终 Agent 完整命令 `uv run --frozen python -B -m pytest -p no:cacheprovider -q --tb=short`（独立 state，显式真实 API 联验）实际 `1058 passed, 49 skipped, 2 warnings in 1163.62s (0:19:23)`，直接 exit0；Agent17／API20与41个受保护用户文件执行前后摘要一致，修正复审无未结 P1／P2。前向 migration0009 只在测试唯一数据库验收，未迁移日常应用库；无 live E2B、真实 Provider／RFEM／Rhino、Tauri 或新结束 UI 验收主张。public 插件 DTO 未变。本任务 Commit／普通 Push／远程 SHA 另行核实后记录交付。

### Task 23 / T23：插件 Skills 来源与逻辑生命周期

**Command cwd:** `M/apps/backend/agent-server`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T19/T20；插件与独立导入同一officialSkills挂载，关闭只撤新任务来源。

**Files:**

- Modify `M/apps/backend/agent-server/app/agent/params/skills/{registry.py,reload.py}`
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{run_scope.py,registry.py}`（静态资产引用与既有 scope 关闭状态，同一 owner）
- Modify `M/apps/backend/agent-server/app/agent/params/middleware/factory.py`（Composer 按受信稳定 id 查找真实 mount，原导入 id 保留）
- Read `M/apps/backend/agent-server/app/control_api/skill_runtime.py`（复用原 host-snapshot route 与角色校验）
- Modify `M/apps/backend/agent-server/app/agent/{agent.py,composition.py,params/assembly.py}`（仅将冻结 snapshot 的可信 discovery sources 透传到原 middleware）
- Modify `M/apps/backend/agent-server/tests/fixtures/plugin_control_http_server.py`（同一个受控服务器挂载真实 Skills route 与临时 registry）
- Modify `M/apps/desktop/src-tauri/src/skills/{agent_connection.rs,snapshot.rs,manager.rs,commands.rs,mod.rs}`
- Modify `M/apps/desktop/src-tauri/src/plugins/{manager.rs,host/installer.rs}`（签名 inventory 静态投影、现有 enable CAS 与发布后的统一同步）
- Modify `M/apps/desktop/src-tauri/src/agent_server/lifecycle.rs`、`M/apps/desktop/src-tauri/src/lib.rs`（原 startup/bootstrap 与 composition 窄区，不前移 Provider 启动）
- Modify `M/apps/backend/agent-server/scripts/export_skill_runtime_openapi.py`、`schema/skill-runtime.openapi.json`；Create `M/apps/backend/agent-server/tests/agent/test_skill_contract_export.py`
- Generate `M/apps/desktop/src-tauri/resources/skill-runtime.schema.json`、`M/apps/desktop/src-tauri/src/skills/agent_contract_generated.rs`（待创建的同 owner 派生产物）；更新现有 `M/apps/desktop/src/lib/skills/generated/agent-contract.ts`
- Modify 对应 Host Skills／Installer／Manager 与 Agent Composer／maintenance 测试，保持原安全断言；同步 `tests/minimal_ipc_surface.rs` 精确源码白名单与 `tests/integration/test_plugin_logical_scope.py` 快照替身字段。
- Read `M/apps/backend/agent-server/tests/agent/test_skill_run_reload.py`（保留并运行原回归）
- Modify `M/apps/backend/agent-server/tests/agent/{test_composer_references.py,test_graph_factory_access_context.py}`、`tests/integration/test_plugin_maintenance_race.py`
- Create `M/apps/backend/agent-server/tests/agent/test_plugin_skill_scope.py`

**官方接点／Interfaces:** `SkillRuntimeRegistry.make_run_snapshot(sources: tuple[SkillSourceV2,...] | None = None) -> SkillRunSnapshot`；SkillSourceV2 在registry定义kind=imported/plugin、稳定source/package/version/skill/contentdigest；source及bytes经existing有界skill-runtime传输，冻结root归logical scope、factory onlyborrow。官方SkillsMiddleware、read_file只读backend/reload沿旧接点。

**T23 实际接线约束（已验收）：** 当前 Host→Agent Skills 的旧手写 DTO 改由同一个 Agent Pydantic 源导出 JSON Schema 并以既有 typify 生成消费者，不建立第二份 wire owner。插件原始文件只从签名安装 inventory 逐文件读取；普通导入保持自己的启用与旧稳定 id。插件采用受信 source／package 派生稳定来源 id、保留原始 native name 与内容，Composer 只按精确稳定 id 查找，禁止按显示名称或加载顺序替代。插件内部投影使用 `.plugin-sources` 子树与合法用户导入 id 隔离，discovery 只消费该冻结快照的可信来源清单，不按目录名称猜测插件来源。原 startup 先完成已有导入 bootstrap，ready 后沿原 configure_agent 成功发布插件，再用同一合并 builder 同步插件 Skills，不把 Provider 编排前移到 readiness 之前。所有 enabled 插件普通配置均冻结，缺 Key／无软件／全禁用／pending 配置不能伪造 callable；静态包引用在现有 registry 保护更新／卸载。终态证明后在同一 registry 锁内进入 scope closing，拒绝新 admission，Skills 清理成功后才释放引用；失败保留原 scope 与保护供精确清理重试，不新增任务运行时。

- [x] **Step 1：test_paused_scope_keeps_same_skill_content、test_plugin_disable_preserves_independent_import、test_same_name_skills_use_source_identity、test_read_factory_does_not_allocate_new_run_root。** 原始用户frontmatter内容不修改，重名不按加载顺序覆盖；composer名称与实际metadata/root来源一致。

```python
assert paused_skill_content_digest == resumed_skill_content_digest
assert imported_source_survives_plugin_disable
assert skill_roots_created_by_read_factory == 0
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/agent/test_plugin_skill_scope.py tests/agent/test_skill_run_reload.py`；红灯应为factorycleanup丢root/重名覆盖。
- [x] **Step 3：实现来源元数据与borrow/release。** 由来源生成稳定mount identity并使用当前官方Skills discovery进行冲突验证，不重写用户已导入包；插件skills内容只在scope引用归零后清理，普通imports独立enabled/state。Host仍只发送可信静态资源，scripts不是本机执行权限；不修改knowledge-researcher的skills/graph/harness。
- [x] **Step 4：tests PASS；Run（Tauri）** `cargo test --test skill_agent_connection`；Run（Desktop）`pnpm run check:skill-contracts`。若来源字段扩展，应同owner导出/消费再检测，不能手修schema；标准Skills名称/path解析实测，不只mock数组。
- [x] **Step 5：出口／失败：** 不同Thread互不早删root；插件卸载不删用户独立Skills。RFEM工程skill是否附带按T29来源清单决定，不因内容相同批量迁移／删除。

**本任务实际验收（2026-10-15）：** 可信插件 Skills 与独立导入沿唯一 snapshot owner／route 合并，官方 discovery／只读挂载与原 Composer 接点复用；逻辑 scope 冻结全部已开启普通配置和可信来源，静态维护引用、清理失败保留、两次取消与关闭竞争回归通过。Host enable CAS 等待真实发布 ACK，失败保留 desired 并返回错误，旧 owned Provider 保留。Agent 首轮完整测试实际 `1 failed, 1137 passed, 49 skipped, 2 warnings in 1518.26s`，唯一失败为既有测试替身缺少新增字段；仅补 fixture 并增强 identity 断言后，完整失败模块及相关 focused `181 passed, 1 warning in 40.64s`，Sol High 复审关闭该失败，未声称 fresh full 全绿。Host 首轮严格源码白名单遗漏新增生成 consumer，精确补齐一条路径后 focused2通过；新完整串行 `cargo test -j1 -- --test-threads=1` 为411 passed／0 failed／18 ignored（47 summaries），184文件及41受保护文件摘要一致。后续仅生成器输出宏的空白修正，契约测试3通过；fmt／Clippy all-targets -D warnings／cargo check exit0。实际 Host→Agent HTTP 的同名来源、禁用、wrong-source 和篡改拒绝通过；Desktop check:skill-contracts／typecheck及Skills Jest4通过。文档／DAG／diff检查通过，审查无未结P1/P2。未运行真实工程软件、原生UI或Stable发布。Commit／普通Push／远程SHA由交付窗口独立核实。

## 阶段 E：统一前端 UI

### Task 24 / T24：生成 typed clients 与单一操作投影

**Command cwd:** `M/apps/desktop`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T11/T13/T16/T17/T20/T22/T23契约与真实handlers；T05的生成消费者已有，所有install/update/uninstall/end入口owner先通过 focusedHTTP/IPC验证；只改插件clients/hooks，不新开authority store或Runtime。

**Files:**

- Modify `M/apps/desktop/src/lib/plugins/{client.ts,agent-client.ts,browser-fixture.ts,e2e-client.ts}`
- Modify `M/apps/desktop/src-tauri/src/plugins/commands.rs`、`M/apps/desktop/src-tauri/src/lib.rs`；`M/apps/desktop/src-tauri/tests/{plugin_contracts.rs,minimal_ipc_surface.rs,plugin_manager.rs}`（只将已验证V3请求／响应及现有operation event投影接到现有manager；T11保留的active legacy get/list与V2事件在此次客户端联合切换中转换，不新增运行行为或第二事件owner）
- Read `M/apps/desktop/scripts/generate-plugin-contracts.mjs`（现有 scoped 生成入口足够，不为任务另造生成器）
- Modify `M/apps/desktop/src-tauri/src/plugins/{host/types.rs,manager.rs,operation.rs}`（仅由现有 operation registry 投影可恢复的操作 ID 及确定性选择，未新增状态）
- Modify `M/apps/desktop/src-tauri/build.rs`、`capabilities/default.json`；Generate 单个 `permissions/autogenerated/set_plugin_enabled.toml`（其余用户修改权限文件受保护）
- Read `M/apps/desktop/src/lib/plugins/generated/{host-contract.ts,host-contract.schema.json,agent-contract.ts}`（旧 V2 用户修改受保护；当前 Agent 生成契约已有 package endpoints，不盲目覆盖）
- Modify `M/apps/desktop/src/lib/plugins/generated/{host-contract.v3.ts,host-contract.v3.schema.json}`（新客户端明确消费V3；按同一owner生成，不用默认legacy V2模型解释V3响应）
- Modify `M/apps/desktop/src/hooks/use-plugin-lifecycle.ts`
- Modify `M/apps/desktop/src/components/plugins/plugins/plugin-runtime-provider.tsx`
- Modify 现有插件页面、item／status／detail／dialog／tools／operation-progress、两款旧 detail 及 `M/apps/desktop/src/components/MyAssistant.tsx` 的插件窄接点（仅 V3 编译与操作接线，不改聊天 Runtime 或提前完整 UI 功能）
- Modify `M/apps/desktop/src/lib/plugins/__tests__/{client.test.ts,agent-client.test.ts}`
- Modify `M/apps/desktop/src/hooks/__tests__/use-plugin-lifecycle.test.tsx`

**T24 接线裁定：** `set_plugin_config` 保留现有已验证的 `PluginViewV2` 返回值；客户端显式 `getConfiguration` 读回普通配置，未知写入只读回、不重放。公开保存入口在现有 mutation 锁内完成校验、保存并等待真实 Agent publication ACK；发布失败保留 desired 配置并返回错误，避免成功响应后的下一逻辑 Run 捕获旧配置。原 storage helper 仍不依赖业务 Key／软件就绪。V3 公共类型切换要求既有界面最小字段／操作适配，与 clients 同任务完成以保持可编译；不提前实施 T25–T28 的完整 UI 能力，不建立 V1 镜像或第二状态 owner。现有测试配置不支持 mock WebView dispatch，本任务区分编译后的真实 handler／DTO、owner HTTP 联验与未来 T28／T34 原生 IPC 验收，不把源码注册断言称为实际 WebView 调用。

**官方接点／Interfaces:** PluginHostClient提供list/get/install/setEnabled/getConfiguration/setConfiguration/update/uninstall/purge/retry/getOperation/cancelOperation；输入T11生成request、输出PluginViewV2/PluginOperationV3。PluginAgentClient提供tools(packageId)/preferences(packageId)/updatePreferences/ endTask(EndTaskRequestV1)。端点仅已有validatedconnection＋T05固定paths，AJV验证Host/Agent生成schema，不传URL/path/goto。state owner仍PluginRuntimeProvider→usePluginLifecycle。

T24切换后的客户端签名如下，所有request/response来自T04/T05/T11生成；仅普通客户端接口，无UI任意URL或进程参数：

```typescript
interface PluginHostClient {
  list(): Promise<readonly PluginViewV2[]>;
  get(packageId: string): Promise<PluginViewV2>;
  install(request: InstallPluginRequestV3): Promise<PluginOperationV3>;
  setEnabled(request: SetPluginEnabledRequestV1): Promise<PluginViewV2>;
  getConfiguration(packageId: string): Promise<PluginConfigurationV1>;
  setConfiguration(
    request: SetPluginConfigurationRequestV1,
  ): Promise<PluginViewV2>;
  setSecret(request: SetPluginSecretRequestV1): Promise<PluginViewV2>;
  deleteSecret(request: DeletePluginSecretRequestV1): Promise<PluginViewV2>;
  verifyConnection(
    request: VerifyPluginConnectionRequestV1,
  ): Promise<PluginViewV2>;
  update(request: UpdatePluginRequestV1): Promise<PluginOperationV3>;
  uninstall(request: UninstallPluginRequestV2): Promise<PluginOperationV3>;
  purge(request: PurgePluginRequestV1): Promise<PluginOperationV3>;
  retry(request: RetryPluginRequestV2): Promise<PluginViewV2>;
  getOperation(operationId: string): Promise<PluginOperationV3>;
  cancelOperation(operationId: string): Promise<PluginOperationV3>;
  subscribe(
    listener: (hint: PluginLifecycleHintV2) => void,
  ): Promise<UnlistenFn>;
  subscribeOperations(
    listener: (operation: PluginOperationV3) => void,
  ): Promise<UnlistenFn>;
}
interface PluginAgentClient {
  tools(packageId: string): Promise<PluginToolsV2>;
  preferences(packageId: string): Promise<PreferenceResponseV2>;
  updatePreferences(
    packageId: string,
    request: ToolPreferencesUpdateV2,
  ): Promise<PreferenceResponseV2>;
  endTask(request: EndTaskRequestV1): Promise<EndTaskResultV1>;
}
```

- [x] **Step 1：test_generated_client_supports_generic_id、test_agent_preview_without_live_connector、test_late_response_revision_does_not_overwrite_current、test_page_navigation_preserves_owner_operation、test_configuration_unknown_write_reads_back、test_secret_save_then_verify_are_distinct_typed_requests、test_stale_verification_does_not_change_current_secret_status。** callback必须匹配connection/package/operation/revision，secret写后清表单。

```typescript
expect(lateResponseChangedCurrentRevision).toBe(false);
expect(navigatingCancelledOwnerOperation).toBe(false);
expect(unknownConfigurationWriteTriggeredReadback).toBe(true);
expect(savedKeyAloneShownConnected).toBe(false);
expect(secretPlaintextReadbackOrPersistence).toBe(false);
```

- [x] **Step 2：Run（Desktop）** `pnpm test --runTestsByPath src/lib/plugins/__tests__/client.test.ts src/lib/plugins/__tests__/agent-client.test.ts src/hooks/__tests__/use-plugin-lifecycle.test.tsx`；预期旧固定union/attached-only等FAIL。
- [x] **Step 3：从owner重新生成并切换clients/hook。** 固定typedIPC与SDK HTTP，schema验证role-safe投影；event是提示，root query/read-back归事实，导航不cancel安装。配置UI显示desired/effective revision和pendingApply，不把保存/包提交当工程ready。setSecret 成功先读回 configured/storedUnverified 和最新revision，再提交 verifyConnection；save失败零verify，verify失败保留已保存事实。首次引导仅消费由详情发起的install operation，不从全局rehydrate/event制造自动弹窗；connection/package/secret/resource revision校验迟到结果。
- [x] **Step 4：Jest PASS；** `node scripts/generate-plugin-contracts.mjs --host-v3-only --check`、`node scripts/generate-plugin-contracts.mjs --agent-only --check`、`pnpm run check:skill-contracts`、`pnpm run typecheck`。不同未授权fixture状态不能进入普通浏览器production/Tauri默认client。
- [x] **Step 5：出口／失败：** 请求失败可安全重试或read-back，旧响应不改变新页面；无另一个安装/消息store。activeconsumer与T11公共IPC联验，不手写修generated。

**T24 实际验收：** 公开 V3 handlers／DTO、现有 operation owner 的恢复指针及单一前端投影已接通；配置成功响应等待真实 Agent publication ACK。旧终态遮盖活跃 operation、迟到响应、未知配置写入、跨插件 pending／卸载确认串扰以及保存先于发布均有有效行为 RED 和修复回归。最终 Host `cargo test -j 1 -- --test-threads=1` 为 **419 passed、0 failed、18 ignored**（47 summaries），185 个冻结文件及41个受保护文件 hash 不变；fmt、Clippy all-targets `-D warnings`、cargo check 均 exit 0。客户端聚焦24项及界面聚焦35项通过；Desktop 全量 Jest **93 suites／433 tests passed**，typecheck／build exit 0，26个变更前端文件的定向 ESLint／Prettier通过。Next 构建只改写 `next-env.d.ts` 的开发／构建类型路径，验证包装器因此初次 exit 1；已核查并仅恢复该工具生成差异，361个冻结文件与41个受保护文件 hash 重新一致，未声称初次包装器通过。Host V3／Agent／Skills 生成检查、P契约检查6项、DAG36节点113边无环、文档检查及 scoped diff-check通过；graphify AST更新成功。Sol High完成各文件范围的 Spec／Quality 审查，配置发布P2与卸载确认身份P2已关闭。实际 Agent旧scope／下一消息新配置聚焦1项通过；本任务未修改Agent源码、不重复声称Agent全量通过。原生 WebView IPC、浏览器E2E及真实工程软件验收仍归T28／T32–T34，首次配置表单归T26；未发布Stable。

### Task 25 / T25：市场、通用详情与一个总开关

**Command cwd:** `M/apps/desktop`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T24；保持现有Perplexity风格目录一行两项／左概览右工具／详情对话框，不重设计框架。

**Files:**

- Modify `M/apps/desktop/src/components/plugins/plugins/{plugins-page.tsx,plugin-item.tsx,plugin-detail.tsx,plugin-detail-dialog.tsx,plugin-actions.tsx,plugin-status.tsx}`
- Modify `M/apps/desktop/src/components/plugins/__tests__/{plugins-page.test.tsx,plugin-detail.test.tsx}`
- Modify `M/apps/desktop/src/components/plugins/__tests__/{plugin-tools.test.tsx,plugin-preference-conflict.test.tsx}`（既有 typed fixture 补齐 required activeThreadIds）
- Modify `M/apps/desktop/src/lib/plugins/__tests__/agent-client.test.ts`
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{types.py,registry.py}` 与 `app/control_api/plugin_runtime.py`；Create `M/apps/backend/agent-server/tests/agent/test_plugin_maintenance_projection.py`
- Generate `M/apps/backend/agent-server/schema/plugin-runtime.{openapi,schema}.json`、`M/apps/desktop/src-tauri/resources/plugins/schemas/agent-control.schema.json`、Desktop `src/lib/plugins/generated/agent-contract.{ts,schema.json}`；Import `P/schemas/{agent-control.schema.json,owner-contracts.json}`
- Modify `M/apps/backend/agent-server/tests/agent/test_agent_server_process.py`（完整回归暴露的既有启动竞态：Windows 子进程准备握手后仍用原0.2秒真实超时及 Job Object 清理，不修改生产超时或清理断言）
- Read `M/apps/desktop/docs/{design-system.md,frontend-engineering.md}`

**接线裁定：** 既有安全错误与 Host 投影没有可用于导航的实际 Thread ID，故在 Agent 现有 package tools 读路由增加 required `activeThreadIds`（最多64、排序去重的导航提示），复用同一 registry 锁及完整插件身份／scope assets 引用计算，不新增任务索引或授权状态；closing／disabled 引用实际释放前仍显示。此列表为空不代表后台 idle，也不能授权更新卸载；没有可定位 Thread 时显示真实限制。UI 通过官方 assistant-ui threads().switchToThread 后再回聊天路由，不构造虚假 Thread URL。

**官方接点／Interfaces:** `PluginDetail({plugin,onClose}: {plugin:PluginViewV2,onClose:()=>void})` 沿现有组件；`PluginStatus({plugin}: {plugin:PluginViewV2})` 组合installation/native/connection/enabled/resourceBusy；复用已安装shadcn/Base UI/Dialog/Switch/现有tokens，不接收插件JSX或新runtime。在plugin-detail-dialog.tsx导出仅供type-only引用的 InitialConfigurationIntent（readonly packageId/installOperationId/requestId，三者为string），详情内存持有该意图及consume回调；详情从自身发起的成功install且仍可交互、必需slot未配置时只产生一次意图，T26的通用panel实际消费和渲染，T25不提前import未实现面板或依赖T26。

- [x] **Step 1：test_plain_standard_manifest_displays_correct_identity、test_installed_without_software_is_not_install_failure、test_disabled_with_active_task_is_explained、test_update_busy_opens_existing_thread、test_market_offline_cache_remains_visible、test_explicit_install_missing_secret_requests_configuration_once、test_navigation_rehydrate_update_and_reconnect_never_prompt、test_retained_secret_reinstall_and_rhino_do_not_prompt。** root-onlyfixture第三名字可正常显示category Engineering Design，title/version/author/description不被矛盾客户端ext覆盖。

```typescript
expect(displayedName).toBe(rootManifest.name);
expect(displayedCategory).toBe("Engineering Design");
expect(installedWithoutSoftwareShownAsFailure).toBe(false);
expect(promptIntentsForSameInstallOperation).toHaveLength(1);
expect(promptIntentsAfterNavigationRehydrateOrRetainedKey).toHaveLength(0);
```

- [x] **Step 2：Run（Desktop）** `pnpm test --runTestsByPath src/components/plugins/__tests__/plugins-page.test.tsx src/components/plugins/__tests__/plugin-detail.test.tsx`；初始因packageIdFor/专属detail和多开关FAIL。
- [x] **Step 3：移除目标渲染分支，descriptor/data驱动通用界面。** 单总开关已确认后才显示状态；安装/更新/native待激活与错误持续可见。在原 PluginDetailDialog 接入该临时意图和consume回调，离页／关详情／另一弹窗不可交互时丢弃、不后补。按operation/requestId去重，只对明确install成功，不在startup/rehydrate/update/reconnect产生；已保留必需slot或Rhino无该slot不提示。具体配置表单T26接线，不新增永久页面／凭据Store。现有线程导航用于busy处理，没有任务中心；市场/连接/工程重试分别对应意图，unknown写没有“一键重复”。
- [x] **Step 4：Jest PASS＋target lint/Prettier/typecheck。** 首版基本呈现不用com.openai也可工作；不另维护前端插件名单、不改路由布局/聊天风格。
- [x] **Step 5：出口／失败：** 保留专属旧leaf源码直到T36替代证据；E2E视觉/键盘/窄窗口T28验证，mock渲染不冒充native安装。

**实施验证（2026-10-15）：** 已完成标准身份／分类、分离状态、单开关、真实忙碌 Thread 导航及一次性临时配置意图；T26 表单未提前实现。Scoped Sol High 审查两项 P2（祖先 portal 不可交互与迟到错误 token）均有失败测试及修复。Desktop focused 45、完整 Jest 93 suites／465 tests、typecheck／生产构建通过；首次全量缺 required activeThreadIds 的旧夹具失败已补齐，构建产生的 next-env 两行差异单独核对并恢复自身生成内容。Agent 冻结373文件完整测试 1144 passed／49 skipped／2 warnings／1652.14秒，含显式真实 API owner 联验；首次完整测试的 Windows 子进程启动竞态已通过准备握手修复，仍执行原0.2秒超时及真实 Job 清理。全量后仅将测试延迟限定 Windows，最终该模块23 passed／6.44秒，Ruff check／format通过，不将前一全量冒充此后字节的全量。Agent generated checks、P contract import 6项、docs、36节点113边无环均通过；Cargo check通过（含同期T29增量，非Host全量）。41项受保护文件摘要不变。真实原生配置／工程验收及T28视觉键盘测试仍待对应任务。

### Task 26 / T26：通用连接配置、首次引导与三档工具权限

**Command cwd:** `M/apps/desktop`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T13/T17/T24/T25；一个Agent偏好owner、一个Host配置owner，真实无软件也可配置。

**Files:**

- Create `M/apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx`
- Modify `M/apps/desktop/src/components/plugins/plugins/{plugin-detail.tsx,plugin-detail-dialog.tsx,plugin-tools-panel.tsx}`
- Modify `M/apps/desktop/src/components/plugins/__tests__/{plugin-tools.test.tsx,plugin-preference-conflict.test.tsx}`
- Create `M/apps/desktop/src/components/plugins/__tests__/plugin-configuration.test.tsx`
- Modify `M/apps/desktop/src/lib/plugins/plugin-error-guidance.ts`

**官方接点／Interfaces:** `PluginConfigurationPanel({plugin,client,initialIntent,onInitialIntentConsumed}: {plugin:PluginViewV2,client:PluginHostClient,initialIntent:InitialConfigurationIntent|null,onInitialIntentConsumed:()=>void})` 消费T25临时意图，依据T04安全slot/ordinary投影和signedschema呈现；secret输入走独立setSecret，普通字段走setConfiguration。工具Select三值disabled/ask/allow映射T17；官方组件语义/validation/read-back，不建schema权威。

- [x] **Step 1：test_preview_configurable_before_connection、test_permission_control_has_exact_three_values、test_ordinary_config_saved_for_next_run、test_secret_is_write_only_and_cleared、test_conflict_reads_current_authority、test_first_install_dialog_copy_and_later_keeps_enabled、test_save_and_read_only_verify_report_distinct_states、test_replace_delete_busy_and_safe_retry、test_reinstall_or_rhino_requires_no_key_dialog。** 需要重启的配置显示等待现有任务，失联状态不能假设成功；nofield/schema不支持则准确提示，不猜表单含义。

```typescript
expect(permissionValues).toEqual(["disabled", "ask", "allow"]);
expect(ordinaryConfigurationSavedToHost).toBe(true);
expect(secretInputAfterSave).toBe("");
expect(dialogTitle).toBe("配置 Dlubal RFEM");
expect(dialogDescription).toBe(
  "RFEM 插件已安装。使用建模、计算和结果读取功能前，需要配置 Dlubal API Key。",
);
expect(laterKeepsInstalledEnabledAndPreview).toBe(true);
expect(plainConfigurationWithoutKeySaved).toBe(true);
expect(saveOnlyOrUnavailableShownConnected).toBe(false);
```

- [x] **Step 2：Run（Desktop）** `pnpm test --runTestsByPath src/components/plugins/__tests__/plugin-configuration.test.tsx src/components/plugins/__tests__/plugin-tools.test.tsx src/components/plugins/__tests__/plugin-preference-conflict.test.tsx`；预期attached-only／双权限歧义FAIL。
- [x] **Step 3：复用现有Input（type=password）/Select/Form/Button与Base UI Dialog，接T24clients及T25受控意图；不假定存在独立Password组件。配置标题/说明及指南从Provider typed schema的标准title/description注解投影，指南只呈现已验证HTTPS链接、无HTML脚本，不另维护RFEM页面文案表；首次标题/说明用Step1精确文案，按钮“保存并验证连接”“稍后设置”，指南固定 https://apidocs.dlubal.com/access_control.html；打开后消费意图，关闭/提交/失败清输入，不回显旧值。稍后保持installed/enabled/missingSecret及预览，不开放工程操作。连接设置共用同一面板，显示configured安全状态、提供更换/删除/验证；依次提交save、读新revision、verify。Key未保存不验证、不可达不标invalid；明确8.3.1所有真实分类和合并原因，busy保留旧任务与Key、结束后重试。不增RFEM永久leaf/Store。普通表单用ordinary投影，禁止full required Key拒绝空普通配置。** 版本/风险变化逐工具提示重判，稳定工具不清偏好；allow旁文案明确硬限制仍有效。snapshot值不从UIrunConfig传，配置保存在Host、偏好在AgentStore；表单只有临时值，保存结果owner read-back。
- [x] **Step 4：上述Jest＋typecheck PASS；失败路径验证过长/未知字段/schema冲突/部分secret清理。** 首次安装事件重复、离页／关闭／启动rehydrate／重连不弹，T25+T26联合组件验证；认证/版本/访问限制/SDKtimeout持续展示，保存成功不连接成功。clipboard/IME/焦点真实native另验；不把密码placeholder当现有密钥值。
- [x] **Step 5：出口／失败：** 配置/权限来源与生效时机清楚，旧Run冻结不被前端本地state替代。配置panel不新增业务API或通用JSON编辑器。

**实施验证（2026-10-15）：** 通用 Schema 表单、独立 secret 写入／安全状态、一次性安装配置引导和三档权限已接通现有 Host／Agent clients。保留安装／开启状态，保存、认证验证及真实连接分开显示；秘密输入不回显、不持久化。客户端／package 切换清临时输入，外部 revision 更新重读字段与 Schema，CAS 绑定配置读取 revision；自有 pending 操作不被自身事件提前取消，写后 view→configuration→view 必须同 revision，交错变化不继续验证。独立 Sol High 审查发现的旧表单＋新 CAS P2 已真实 RED→GREEN，并复审 Approved。最终 focused 5 suites／79 tests、typecheck、scoped ESLint／Prettier／diff-check 全通过。此前前端完整回归94 suites／509 tests通过，发生在这项 P2 修复之前；不作为修复后最终字节的全量证明。实际 WebView、Credential Manager、RFEM／Rhino 及浏览器联合验收仍由 T28／T32–T34 取证，不将组件 mock 当作实机验收。

### Task 27 / T27：唯一 Runtime 的暂停结束入口

**Command cwd:** `M/apps/desktop`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T22/T24、MyAssistant与审批文件dirty区域保护；只增结束intent和权威刷新，不改知识子智能体展示实现。

**Files:**

- Modify `M/apps/desktop/src/components/chat/approval-presentation.tsx`
- Modify `M/apps/desktop/src/components/MyAssistant.tsx`（仅已有Runtime seam）
- Modify `M/apps/desktop/src/lib/plugins/agent-client.ts`、`src/lib/plugins/__tests__/agent-client.test.ts`
- Modify `M/apps/backend/agent-server/app/security/approval_resume.py`、`app/agent/plugin_runtime/types.py`、`app/control_api/plugin_runtime.py`、`scripts/export_plugin_runtime_openapi.py`（仅既有结束意图的同 owner 只读投影）；Create `tests/agent/test_plugin_task_end_recovery.py`，Modify `tests/integration/test_plugin_task_end.py`
- Generate Agent／Host／Desktop 原有 Agent contract 消费端；Import `P/schemas/{agent-control.schema.json,owner-contracts.json}`（已由原 importer 同源导入；两个仓库分别交付）
- Modify `M/apps/desktop/src/components/__tests__/MyAssistant.test.tsx`
- Modify `M/apps/desktop/src/components/chat/__tests__/approval-presentation.test.tsx`
- Modify `M/apps/desktop/tests/e2e/approval-presentation.spec.ts`、`M/apps/desktop/playwright.config.ts`（仅选择既有隔离 fixture）
- Create `M/apps/backend/agent-server/tests/fixtures/task_end_browser_agent.py`；Modify `M/apps/backend/agent-server/tests/fixtures/{start_workspace_preflight_e2e.ps1,workspace_preflight_control_api.py}`（测试专属生产 authority 接线，不修改正式鉴权）
- Modify `M/apps/desktop/src/components/plugins/__tests__/plugin-preference-conflict.test.tsx`（客户端 mock 增加只读结束状态方法）

**官方接点／Interfaces:** `PluginAgentClient.endTask(request: EndTaskRequestV1): Promise<EndTaskResultV1>` 在T24client；审批卡按钮复用Button，批准/拒绝仍useLangChainRespond/respondAll；running Stop仍官方thread.cancelRun/useStreamRuntime取消。end后使用当前锁定core的公开 `runtime.threads.reloadMainThread(): Promise<void>`，在ReadyAssistantRuntime已有context暴露仅委派的refresh回调；当前LangChain adapter无in-place refetch hook时，官方runtime内部负责重建/hydration。测试同Thread、composer/attachment及late-response行为，不调用内部restart方法，不自行setMessages/伪造ToolMessage。

**已补齐的运行期恢复接线：** 仅组件内保留结束请求不能覆盖切换 Thread 后返回，且 END 可能已清除 interrupts 而资源尚未结清。沿既有 coordinator 锁／内存意图增加同 `/end` 路径的 typed GET，复用 POST 的 UI／Thread／版本／binding authority；只读不写图、不执行或续办任务、不分配新任务索引。`ending` 只返回已接受的原完整请求供用户主动继续；`externalResultUnknown` 不提供 continuation，不自动重放；`ended` 只经官方 Runtime hydration／必要的显式重读。前端导航后一次读回、迟到结果按连接与 Thread 隔离，读取失败诚实锁定恢复入口并允许显式重读；无轮询、新 Store 或退出恢复机制。已验证无 interrupt 的未结清任务仍可恢复、原请求身份不变及成功结束→官方 hydration→同 Thread 新消息的真实 HTTP 闭环。

- [x] **Step 1：test_paused_task_has_end_action、test_end_does_not_submit_reject_as_cancel、test_ending_disables_respond_and_new_message、test_native_parts_remain_single_approval_owner、test_switched_thread_ignores_late_end_result。** mock publicRuntime +真实adapter对照；ending状态仅从服务端response/interrupt读回投影，按钮点击不立即清空审批。

```typescript
expect(endRequest.interruptIds).toEqual(fullInterruptGroup);
expect(newMessageAllowedDuringEnding).toBe(false);
expect(lateEndResultAppliedToAnotherThread).toBe(false);
```

- [x] **Step 2：Run（Desktop）** `pnpm test --runTestsByPath src/components/chat/__tests__/approval-presentation.test.tsx src/components/__tests__/MyAssistant.test.tsx`；先因paused时Stop不可见/无endintentFAIL。
- [x] **Step 3：在同审批卡显示“结束任务”，传当前Thread/checkpoint/整群ID/requestId。** 已有批准/拒绝接线不换；EndTaskResult externalResultUnknown 显示真实核实提示，保持busy。刷新沿唯一Runtime，不增加fetch轮询、第二state store或官方生成元素手工改造；MyAssistant保留用户已修改的run activity/task/source composition。
- [x] **Step 4：Jest PASS；** `pnpm exec playwright test tests/e2e/approval-presentation.spec.ts`。验证runtime state/interrupt真的消失、新消息真实HTTP被接纳；网络unknown/read-back和repeat按钮安全，不能用UI mock完成代替P02App接线。
- [x] **Step 5：出口／失败：** 用户能结束长期待审批任务，再回插件详情重试卸载；跨Thread资源由server判定。官方Runtime未公开所需refresh接点时停该接线验证，禁止自研消息转换/运行轮询。

**实际验收及限制（2026-10-15）：** Sol High 后端与前端定向审查均 Approved。恢复回归真实 RED→GREEN，组件两组43项、前端完整94 suites／523 tests、typecheck、scoped ESLint／Prettier、生产静态构建通过；完整前端冻结之后仅修正 E2E 的 POST-only 网络拦截，产品 UI 字节不变。生产 Agent／官方 Runtime 浏览器闭环1项通过，已有审批浏览器回归10 passed／1独立环境用例 skipped；后者已在专用环境单独通过。官方 SDK GET／结束四模式4项通过。Agent 全量实际为1153 passed／49 skipped／2 failed：两项真实 API owner 在 readiness 前超时，当前本地开发 PostgreSQL 不可达，额外恢复既有开发引擎后发现 Secrets Engine 临时 socket 访问受拒，已停止修复，未修改权限、容器／卷／数据库／设置；该两项仍失败，不能计全量通过。T27 所需的真实生产 App／官方 SDK／浏览器闭环、组件与类型检查已通过；实库回归待本地前置恢复后补验，不据此声称 Workspace 实库最新候选已验收。375 Agent 输入与41用户保护项冻结未变；随后 fixture 仅空行／固定测试 graph 的 S102 注释修正，AST 一致、Ruff通过。原生 Host／工程软件不是这些浏览器夹具的证明范围。

### Task 28 / T28：插件／Skills 通用流程 browser 回归

**Command cwd:** `M/apps/desktop`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T24–T27；真浏览器的官方Runtime/typedclients流程，software仍fixture。

**Files:**

- Modify `M/apps/desktop/tests/e2e/plugin-management.spec.ts`
- Modify `M/apps/desktop/tests/e2e/skill-catalog.spec.ts`
- Reuse `M/apps/desktop/src/lib/plugins/browser-fixture.ts`（未修改生产 fallback）
- Modify `M/apps/desktop/src/lib/plugins/e2e-client.ts`（仅已有显式 E2E alias）
- Modify `M/apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx`
- Modify `M/apps/desktop/src/components/plugins/__tests__/plugin-configuration.test.tsx`
- Modify `M/apps/desktop/src/components/plugins/__tests__/plugin-operation-progress.test.tsx`
- Reuse `M/apps/desktop/playwright.config.ts`（不改全局并发/marker）

**官方接点／Interfaces:** consumeT09真实shape fixture和现有串行Playwright isolation；produce market/detail/install/navigation/config/三档/nativepending/Stop/busy/更新卸载/独立导入Skills的UI行为证据，不生成另一operation authority。

- [x] **Step 1：在E2E加入 test无软件先安装、同名native工具、关闭待审批旧任务、结束再卸载、乱序事件、配置冲突、缓存断网、同名独立Skills、无Key一次引导/稍后/后续更换、重装保留Key/Rhino不弹、已保存未启动与真实分类fixture。** assert持续状态和下一实际请求，不是只toast截图。

```typescript
expect(requestsAfterPausedUninstall).toHaveLength(0);
expect(endedTaskAllowsRetryUninstall).toBe(true);
expect(independentSkillStillListed).toBe(true);
expect(firstInstallConfigurationDialogCount).toBe(1);
expect(laterKeptInstalledEnabledAndPreview).toBe(true);
expect(noPromptAfterRehydrateOrRhinoInstall).toBe(true);
expect(savedKeyWithUnavailableSoftwareShownConnected).toBe(false);
```

- [x] **Step 2：Run（Desktop）** `pnpm exec playwright test tests/e2e/plugin-management.spec.ts tests/e2e/skill-catalog.spec.ts`；初始目标断言FAIL，启动/fixture错误单列。
- [x] **Step 3：只修目标组件/client/fixture的真实缺口。** 使用现有PluginRuntimeProvider操作投影，保持fixture显式启动/隔离、无生产test权限；用官方Browser skill进行当前页面/console/交互观察，截图放仓库外。
- [x] **Step 4：E2E绿灯＋1440×900/1024×768/1920×1080/390×844，light/dark/system，键盘搜索、Dialog focus、权限、密钥输入、取消、卸载。** 每状态对照DesignSystem/现有页面，不改风格；100/125/150%Windows缩放在T34native验证。
- [x] **Step 5：出口／失败：** 记录URL/title/console/交互及截图限度，fixture不得声称Yak或工程软件通过。计划发布前production bundle不包含fixturecredential/入口。

**实际验收（2026-10-16）：** 初始行为红灯2 failed／1 passed；浏览器进一步暴露自身 revision 确认导致表单重挂，新增组件3项真实失败后修复，配置组件35 passed。最终 Playwright 14 passed／49.5s，四视口三主题12张外部截图；Root复看390暗色及1440暗色无横向溢出。完整 Jest 94 suites／528 passed，typecheck及六文件lint／format通过，Sol High两处范围审查Approved。成功用例JSON附件持久化：无pageerror，唯一console error为冲突测试主动409，其余插件用例无warning/error。命令参数错误及中间失败保留，不计行为红灯。离线仅fixture目录保留、同名Skills仅内置来源身份、busy解除仅合成事实，不替代Host签名缓存／本机导入／真实结束任务；真实END另见T27，原生缩放及工程调用归T34。生产build与最终Git交付另记实施表。

## 阶段 F：两个 Provider 迁移

### Task 29 / T29：RFEM 首个迁移闭环与构建声明模式与真实 Key 连接

**Command cwd:** `P/plugins/dlubal-rfem/provider（未来复制的独立project）`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T06/T07/T14/T18–T23；先RFEM形成独立包，旧主仓库Provider暂只读保留，新增模式仍在本包owner。

**Files:**

- Modify `P/scripts/{build_artifact.py,verify_artifact.py}`（T07真实fixture路径已验证；本任务接入各真实Provider的独立public builder／标准MCP probe及风险／源码／SBOM闭合，保持同一发行工具）

- Copy `M/apps/backend/plugins/dlubal-rfem/{dlubal_rfem_mcp/,tests/,scripts/,pyproject.toml,uv.lock,README.md,packaging/}` → `P/plugins/dlubal-rfem/provider/`（目标；排除.venv/.env/dist/cache/model/journal；同时按git tracked清单保留ORIGIN/NOTICES/身份数据，禁止漏文件或复制secret）
- Modify目标 `P/plugins/dlubal-rfem/provider/dlubal_rfem_mcp/{core/config.py,core/server.py,core/operation_control.py,rfem/config.py,rfem/session.py,rfem/tools.py,managed_bootstrap.py,__init__.py}`
- Modify目标 `P/plugins/dlubal-rfem/provider/scripts/{build_plugin.py,verify_plugin.py,build-plugin.ps1,verify-plugin.ps1}`
- Modify目标 `P/plugins/dlubal-rfem/provider/tests/{test_managed_bootstrap.py,test_packaging_contract.py,test_operation_control.py}`
- Create `P/plugins/dlubal-rfem/provider/tests/test_metadata_startup.py`（目标）
- Create `P/plugins/dlubal-rfem/skills/rfem-workflow/SKILL.md`（目标）
- Read `M/apps/backend/agent-server/skills/rfem-timber-engineering/` 与 tests/agent/test_rfem_timber_skill.py（独立来源保留，不擅改内容）

- Modify `M/apps/desktop/src-tauri/src/plugins/{host/runtime.rs,manager.rs}`（真实 decoder observer、同一续租节拍及最终观察年龄）
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/{discovery.py,diagnostics.py}`（固定只读诊断复用实际 discovery client，保留标准 typed error）
- Create `M/apps/backend/agent-server/tests/agent/test_plugin_diagnostic_results.py`（真实 loopback MCP／原 registry 结算）
- Modify `P/tests/test_artifact_binding.py` 及内部 fixture 原 bootstrap／builder／tests（同一通用发行链生命周期证明）

**官方接点／Interfaces:** 现有build_mcp/create_asgi_app、typed registrations、RFEMSession.connection/ExecutionManager/OperationControl。拟在core/config定义StartupEnvelopeV2和ProviderLifecycleStatusV1，构建／测试metadata mode可缺业务Key/softwarebinding，但MCPbearer/build/port仍必需且所有工程工具不可分发；工程mode始终要求Host手动Key及软件条件，metadata不是正常无Key工程服务；StartupEnvelopeV2的schemaVersion及生成native.startupEnvelopeVersion均为2，不把现有V1decoder当已支持；状态帧只给Hostprocess安全事实generation/sequence/idle/running/unknown/inFlight，schema由本Provider导出，Host验证签名契约。`RFEMSession.connection()` 保留api_key_value直接传值、精确build检查；按P03核去掉对认证/授权/配额的构造重复尝试。8个工具（含health_check/get_rfem_execution）业务入口统一检查缺Key/已知失效/软件就绪；本地status不用新增API验证，后台安全结算另用同一OperationControl/journal owner路径；不读INI默认fallback。

- [x] **Step 1：复制后先原suite基线，再test_build_metadata_declarations_without_business_key_or_rfem、test_engineering_mode_requires_host_key、test_all_eight_tools_deny_missing_key_before_dispatch、test_official_sdk_uses_api_key_value_only、test_read_only_verify_counts_constructor_rpc_and_preserves_restriction_category、test_status_tracks_background_and_unknown、test_build_does_not_depend_on_main_repo。** Eight-toolnames/input/output与风险不删减；原skill静态内容若不能证明是附带来源，继续独立导入。

```python
assert metadata_tool_count == 8 and application_constructions == 0
assert missing_key_engineering_dispatches == 0 and engineering_bootstrap_without_key_rejected
assert api_key_value_from_host_pipe and not key_fallback_from_ini_env_or_workspace
assert verification_mutations == 0 and auth_or_quota_failure_not_automatically_retried
assert engineering_call_reports_actual_missing_precondition
assert emitted_background_state == actual_operation_control_state
```

- [x] **Step 2：Run（P/plugins/dlubal-rfem/provider）** `uv run --frozen --extra test python -m pytest -q tests/test_metadata_startup.py tests/test_managed_bootstrap.py tests/test_packaging_contract.py tests/test_operation_control.py`。应先因原strictkey／sourcepath绑定FAIL，不能用P03lazy fixture替代本次真实bootstrap。
- [x] **Step 3：实现typed 构建声明模式、Key门槛、工程session及有界lifecycle状态输出。** 标准MCP declarations来自原注册；build_mcp的声明路径不要求构造有Key的RFEMSession，metadata全部工具call拒绝而list可用，不造假callable。工程模式Key由StartupEnvelope.Credential→RFEMConfig→RFEMSession→Application(api_key_value=...)，Host-only匿名管道仍唯一输入。安全错误分类保留供应商实际gRPC／明确原因（检查SDK包裹异常链）；不能仅UNAUTHENTICATED判Key错，合并授权/配额则apiAccessRestricted。真实验证只读app-info，构造已有RPC需计数，15秒超时底层未结束保留busy并由现有Host安全清理；不加worker或SDKpatch。背景摘要来自同一个OperationControl.snapshot/journal，stdout ready/status连续有界读取由T14消费，不承载工具schema/工程结果或自研tool协议。状态事件由同一execution owner生成，不新建worker或execution数据库；错误写回/帧失联保持unverifiable，未知事件保持unknown；startup/type schemas/根声明/receipt生成对齐，密钥仍匿名管道。configuration.schema.json 从同一typed Credential字段/配置类型派生，required保留dlubal-api-key，schema title/description和字段指南注解使用Spec7.6准确文案；不人工另写展示清单或普通schema。根name/version生成pyproject/module版本副本并由CI拒绝失配；不再人工维护多个版本。build入口增加已定义 `--plugin-root` 读取P/plugins/dlubal-rfem的根／Skills，packaging仍从已复制的P/plugins/dlubal-rfem/provider/packaging读取；不从M源目录读取。
- [x] **Step 4：完整包checks：** `uv lock --check`、`uv run --frozen --extra test python -m pytest -q`、`uv run --frozen --extra test ruff check dlubal_rfem_mcp tests scripts`、`uv run --frozen --extra test mypy dlubal_rfem_mcp`；build wrapper保持OutputDirectory/CacheDirectory参数，临时绝对输出目录生成ZIP，独立verify-plugin.ps1 -Artifact实际产物。真实制品的构建声明模式无Key/软件list_tools=8、工程分发全拒绝；工程模式缺Key bootstrap拒绝、SDK请求为零，普通已安装UI仅签名预览；Application/INI无元数据前置副作用。
- [x] **Step 5：出口／失败：** P root/Provider/runtime独立通过，M源不动；构建声明模式／缺Key零工程分发／手动Key契约／safe状态全部验；不把元数据模式当RFEM工程连接或软件正确。RFEM附带Skill为上述新workflow，既有rfem-timber独立来源不强制迁走；新模型功能验T32。

**通用发行接线前置：** T07的实际验收对象仅内部fixture，verifier当前FastMCP版本断言及pending内部risk样式不能被当作两个真实Provider已支持。本任务以本Provider锁定运行依赖、官方MCP ClientSession/public bootstrap及真实typed schema接入同一verifier；Rhino继续现有MCP SDK，不为共享probe强加FastMCP harness或Provider共享环境。声明校验不要求用户提供必需业务Key；实际工程连接仍按其凭据／Bridge门槛。正式安全审核及实机证据必须真实绑定，不能把内部pending记录换文字冒称通过。 应在既有Agent安全默认接点以已验证风险绑定确认只读allow／写入与未知ask／危险泛工具disabled；缺失或矛盾审核不能用readOnlyHint独自授信，T17的保守阶段默认须在G06前完成此验收。

**实际验收（2026-10-16）：** P原复制基线142 passed／2 skipped，最终Provider159 passed／2 skipped；Ruff／format／mypy／lock通过。独立public wrapper生成171793207-byte RFEM候选并独立验真，SHA256 `5587c07504ac0c391494200113a8dc91829e21f74e32ccb7db750f67d13b59e4`；无Key声明8工具、全部工程调用拒绝，无真实软件连接主张。P根最终冻结55 tests／586.283s通过，109文件摘要一致，包含两次独立build字节一致；此前53项运行的单次probe失败及无持久退出的full03分别保留FAIL／UNKNOWN，不虚构根因。Host真实prepare两项／signed-owner两项显式通过，完整427 passed／21 ignored、Clippy／check／fmt通过；同一续租节拍与最终采样年龄两处真实RED→GREEN，未放宽租期／新鲜度。Agent实际loopback结构化结果24项及既有focused60项通过，最终标准完整1177 passed／51 skipped／4 warnings，376源码与41受保护文件摘要一致；两项真实API／PostgreSQL opt-in因本机数据库不可达未启用，此前显式全量1153 passed／49 skipped／2 failed仍记录为失败，不能据本次标准全量追认通过。Sol High Provider／builder／Host／Agent范围审查Approved。M旧RFEM源、独立timber Skills未改，真实Key／工程后条件归T32，未发布Stable。

### Task 30 / T30：Rhino Provider／Bridge／contracts 迁移闭环

**Command cwd:** `Python／PS包脚本=P/plugins/rhino/provider；dotnet=P/plugins/rhino（未来，根global.json由本任务复制）`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T29通用链已证、T15；保留真实70工具与NativeAPI，先目标路径成功，不先删旧树。

**Files:**

- Modify `P/scripts/{build_artifact.py,verify_artifact.py}`（T07真实fixture路径已验证；本任务接入各真实Provider的独立public builder／标准MCP probe及风险／源码／SBOM闭合，保持同一发行工具）

- Copy `M/apps/backend/plugins/rhino/{rhino_mcp/,tests/,scripts/,pyproject.toml,uv.lock,packaging/}` → `P/plugins/rhino/provider/`（目标；排除环境/产物/用户数据）
- Copy `M/apps/backend/plugins/rhino/global.json` → `P/plugins/rhino/global.json`（目标；保持native命令从此project根解析锁定SDK）
- Copy `M/apps/backend/plugins/rhino/native/` → `P/plugins/rhino/native/`（目标；排除bin/obj）
- Copy `M/apps/backend/plugins/rhino/contracts/` → `P/plugins/rhino/contracts/`（目标）
- Modify目标 `P/plugins/rhino/provider/rhino_mcp/{server.py,bridge.py,managed_bootstrap.py,__init__.py}`
- Modify目标 `P/plugins/rhino/provider/scripts/{build_release.py,release_probe.py,verify_release.py,build-release.ps1,verify-release.ps1}`
- Modify目标 `P/plugins/rhino/native/RhinoMcpBridge.csproj`
- Modify目标 `P/plugins/rhino/provider/tests/provider/{test_managed_bootstrap.py,test_result_unknown.py,test_mcp_census.py}`
- Create `P/plugins/rhino/provider/tests/provider/test_metadata_startup.py`（目标）
- Create `P/plugins/rhino/skills/rhino-workflow/SKILL.md`（目标）
- Create `P/plugins/rhino/provider/README.md`（目标；当前`M/rhino`没有该README，不假称复制）

**官方接点／Interfaces:** create_mcp_server/RhinoConnection/BridgeClient使用当前MCP SDK，不因统一迁入FastMCP重写；StartupEnvelopeV2的schemaVersion及生成native.startupEnvelopeVersion为2，可metadata-start、optional尚未就绪Bridge但分离MCP／Bridgecredentials，ProviderLifecycleStatusV1由该包typed导出。新Provider build增加 `--plugin-root`，native/contracts按该Root读取；supportedBuilds仅8.26.25349.19001，保持net48;net8.0与签名GUID/ABI/capability。

- [x] **Step 1：基线原suite后test_no_rhino_or_bridge_metadata_is_discoverable、test_late_bridge_connection_preserves_frozen_contract、test_result_unknown_is_not_completed、test_extracted_yak_and_provider_match、test_no_main_repo_import_or_path。** 实际tool census70/resource4（含templates）/prompt2保持，泛命令默认deny/ask风险不放开。

```python
assert (tool_count, resource_count, prompt_count) == (70, 4, 2)
assert bridge_connections_during_metadata == 0
assert unknown_write_blocks_release and extracted_native_matches_provider
```

- [x] **Step 2：Run（P/plugins/rhino/provider）** `uv run --frozen --extra test python -m pytest -q tests/provider/test_metadata_startup.py tests/provider/test_mcp_census.py tests/provider/test_managed_bootstrap.py tests/provider/test_result_unknown.py`；缺Bridge原启动路径应目标FAIL。
- [x] **Step 3：实现metadata/lifecycle与新布局参数。** 真实registrations/rawTool目录不伪造；工程调用在Bridge未就绪时现有safe错误。lateBridge用P03已证接点，若需相同artifact/config的安全transport重建必须T14/T21匹配且无未结调用，不变普通配置；Nativeapply仍受logicalrefs约束。Bridge未知dispatch状态向Host/Agent保守保留；T18/T21保留MCP安全unknown类别/标记并让ExecutionAttemptRepository.mark_unknown，不能仅ToolMessage.status=error当完成。根版本生成pyproject/RELEASE_VERSION/Bridge/Yak副本并交叉核验；构建输入只收敛指定软件build，不删除SDK适配。两包原sign_catalog.py在新发行路径仅转为调用T07统一release-tool signing的薄CLI或在T36退役，不保留第二份人工发行数据。
- [x] **Step 4：Run包完整pytest/Ruff/mypy/uv lock check；Run（P/plugins/rhino）** `dotnet test native/tests/RhinoMcpBridge.Tests.csproj`、`dotnet build native/RhinoMcpBridge.csproj -c Release --locked-mode`。provider/scripts/build-release.ps1仍接受OutputPath/PythonRuntimeArchive/DotnetExe/UvExe，目标仅加PluginRoot；两次build＋verify-release.ps1 -ArchivePath真实产物验证两个TFM与capability一致，构建不打包软件自带RhinoCommon/Eto等程序集。
- [x] **Step 5：出口／失败：** 目标构建／无软件metadata/工具contract通过；不沿旧v0.1.1/0.1.2的历史实机结论声称本轮工具已验。失败保留M旧源/原可信版本，真实Yak/软件T33。

**通用发行接线前置：** T07的实际验收对象仅内部fixture，verifier当前FastMCP版本断言及pending内部risk样式不能被当作两个真实Provider已支持。本任务以本Provider锁定运行依赖、官方MCP ClientSession/public bootstrap及真实typed schema接入同一verifier；Rhino继续现有MCP SDK，不为共享probe强加FastMCP harness或Provider共享环境。声明校验不要求用户提供必需业务Key；实际工程连接仍按其凭据／Bridge门槛。正式安全审核及实机证据必须真实绑定，不能把内部pending记录换文字冒称通过。 应在既有Agent安全默认接点以已验证风险绑定确认只读allow／写入与未知ask／危险泛工具disabled；缺失或矛盾审核不能用readOnlyHint独自授信，T17的保守阶段默认须在G06前完成此验收。

**本轮实际验收（T30）：** 已迁入独立 Provider／native／contracts 与静态 workflow Skill；旧主仓库源码未删除。现有 MCP SDK 的公开 `call_tool` 扩展点统一拦截 metadata 与未知工程结果，包括不带工具 Context 的 guidance；保留70工具、1资源＋3模板、2 prompts。V2 MCP资源代次与真实Bridge租约代次分别冻结，实际同进程 MCP代次2／Bridge代次1的鉴权通过，伪造代次／过期token零工程派发。Host接入真实session属于T31，不能根据native active虚构连接。

**实际命令与结果：** `P/plugins/rhino/provider` 的 `uv run --frozen --extra test python -m pytest -q` 最终442 passed、0 skipped、2条既有RefResolver warnings（49.90秒）；受控真实制品race fixture、已构建BridgeTestHost和native DLL以测试专用环境传入。完整Ruff check／format（105文件）、mypy（61源文件）、`uv lock --check`通过；native locked双TFM build零warning/error，46项native测试通过。P根完整`python -B -m unittest discover -s tests -v`为70项通过（578.026秒），后续公开契约7项及CI契约2项复验通过。初始布局收集错误、两项V1/path失败、格式失败、竞争时438／2fail／1skip均保留为失败证据，不计通过。

**实际制品：** 两次 `pwsh -NoProfile -File scripts/build-release.ps1 -PluginRoot <实际插件根> -OutputPath <独立候选> -PythonRuntimeArchive <固定CPython归档> -DotnetExe <实际dotnet> -UvExe <实际uv>`，各自再执行 `scripts/verify-release.ps1 -PluginRoot <实际插件根> -ArchivePath <实际候选> -ReceiptPath <配对receipt> -Unsigned -DotnetExe <实际dotnet> -UvExe <实际uv>`，四次均exit0；完整实参、cwd和输出保存在本地SDD `task-30-native-build/ps-final-*.json/log`。两ZIP均38,047,581 bytes，SHA256 `37291e9fbd19dddd708476ff8da2ca598961b68238690afaf7ca80e3450c1656`；全部member、Yak、canonical record、preview逐字节相同。receipt包含不同时间，不声称receipt字节相同。独立验证实际解包两个TFM程序集GUID/capability/ProviderBuildID，并拒绝RhinoCommon／Grasshopper／Eto等软件自带程序集。它们是未签名开发候选；未运行真实Rhino，不构成T33或Stable验收。

**安全自审修正：** 同一通用native-build-record验证器闭合冻结源码、部署Provider／contracts、锁定Windows wheel与原生记录，阻止Linux同版本wheel替换；验证先有界读取归档／receipt到私有快照，后续全部使用同字节；显式runtime路径无效立即失败，不回退下载。unknown保持在同一Bridge owner，重连／进程退出不清除。原失败证据保留；未增加第二发行格式、运行时或任务系统。

### Task 31 / T31：两仓库接线与主程序源码独立性

**Command cwd:** `Agent=M/apps/backend/agent-server；Tauri=M/apps/desktop/src-tauri；Desktop=M/apps/desktop；P根工具=P/`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T29/T30、T16/T24–T28；在隔离测试安装目录对新路线联合切换，源码尚不删除。

**Files:**

- Modify `M/apps/desktop/src-tauri/src/plugins/manager.rs`、`host/installer.rs`、`rhino/{bridge_control.rs,lifecycle.rs,mod.rs}`、`dlubal_rfem/{mod.rs,software.rs}`（该共同前缀下的实际 owner 文件）
- Create `M/apps/desktop/src-tauri/src/plugins/manager_installed_tests.rs`（仅测试 include；真实制品与受控 Bridge／诊断契约）
- Modify `M/apps/desktop/src-tauri/tests/{plugin_installer.rs,plugin_software_detection.rs,plugin_rhino_lifecycle.rs,minimal_ipc_surface.rs}`、`M/apps/desktop/src-tauri/tests/fixtures/plugins/transactions.rs`
- Read `M/apps/desktop/src-tauri/src/{lib.rs,plugins/mod.rs}`、`M/apps/desktop/src-tauri/build.rs`、`M/apps/desktop/src/lib/plugins/{client.ts,agent-client.ts}`（T24–T28 已有默认通用接线，不重复注册或改写）
- Modify `M/apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx`、`M/apps/desktop/src/components/plugins/__tests__/plugin-configuration.test.tsx`（实际诊断返回值与稳定读回）
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/run_scope.py`、`M/apps/backend/agent-server/tests/agent/test_plugin_logical_scope.py`、`M/apps/backend/agent-server/tests/integration/test_rhino_release_process.py`
- Create `M/apps/backend/agent-server/tests/integration/test_installed_plugin_artifacts.py`
- Read `M/apps/backend/agent-server/tests/integration/{test_plugin_graph_factory.py,test_plugin_approval_execution.py,test_rhino_plugin_runtime.py}`（现有回归）
- Modify `M/apps/desktop/docs/{tauri-engineering.md,frontend-engineering.md}`（当前职责与证据边界）
- Read `P/tests/test_artifact_binding.py`、`P/.github/workflows/verify.yml`（T07／T08 已有目标；T29／T30 真实独立 CI 已验证，本任务不制造重复修改）

**官方接点／Interfaces:** consume生成typedHost/Agent契约与两真实ZIP；安装只走same Installer/sourcebinding，Agent官方MCP、Frontend唯一Runtime；不把P代码路径作为运行依赖。旧fixedstart/attach/reassign control从normalUI撤出，必要原生routines仍在M。

- [x] **Step 1：test_installed_artifact_runs_with_source_tree_unavailable、test_both_plugins_share_contract_and_ui、test_new_fixture_name_requires_no_core_enum_change。** 在仓库外临时构建输入快照／隔离安装目录运行；该目录只是测试输入，不是Git工作区或分支，测试不移动/隐藏用户真实M源码；test-onlyfilesystem view不包含provider源码即可验证。

```python
assert installed_artifact_starts_without_main_repo_provider_sources
assert third_fixture_needs_no_new_core_plugin_name_case
assert no_cross_repository_runtime_import
```

- [x] **Step 2：Run（Agent）** `./.venv/Scripts/python.exe -B -m pytest -p no:cacheprovider -q tests/integration/test_plugin_graph_factory.py tests/integration/test_plugin_approval_execution.py tests/integration/test_rhino_plugin_runtime.py`；红灯应真实source依赖/固定分支，新包验证失败不旁路trust。
- [x] **Step 3：统一切换PluginManager的genericcomposition、command注册与T24activeclients。** 切默认入口前先按现有owner核清旧未结Run/审批/unknown与native journal，无法安全结清则保留相关旧链和证据；不清Thread/history或强杀软件。M只保留安装/软件探测/Yak/secret/process/Agent组件；P独立CI调用project，不M跨import。编译内置目录仅明确可信cache种子、T35切正式single来源；不增加第二长期更新市场或普通UI任意asset导入。
- [x] **Step 4：合同检查、Agent集成、Tauriowner focused、Desktop完整typecheck/Jest/build通过。** 目标P full suites已通过；安装后的所有依赖来自自包含artifact，当前源目录仅开发／测试目标。独立Skills原流程回归。
- [x] **Step 5：出口／失败：** 隔离候选路径完整可测试，但主仓库旧Provider/专属leaf直到T32–T35证据闭合后T36退役；任何失败不覆盖日常用户完整安装/Thread或未结journal。

**本轮实际验收（T31）：** 默认 composition／typed client 已在 T24–T28 接通，本任务复用而未重复注册。两包使用同一 Installer、PluginManager、通用页面和 MCP discovery；Host 在隔离临时安装根启动制品自带 Python，固定 `-I -s -B` 与清理后的环境不依赖 M／P Provider 源码。Agent 的 `test_installed_artifact_metadata_uses_generic_typed_contract_without_sources` 分别验证 RFEM 8／Rhino 70 工具与发行绑定预览摘要；第三名字 fixture、共享页面和独立 Skills 由对应 Rust／Jest 测试覆盖，不宣称存在三个同名端到端测试，也未移动真实源码树。原生 WebView 与工程软件后条件仍属于 T32–T34。

**实际命令与结果：** `M/apps/backend/agent-server` 的 `uv run --no-sync python -B -m pytest -p no:cacheprovider -q -rs` 最终1182 passed、50 skipped、4条框架 warnings（878.97秒）；包括显式传入两真实候选 ZIP／receipt 的 installed-artifact 测试。50项跳过为28项 PostgreSQL／API 与22项 live model／E2B／RFEM，未算通过。`M/apps/desktop` 完整 Jest 为94 suites／531 tests passed，typecheck 与生产 Next build exit0。`M/apps/desktop/src-tauri` 最终 `cargo test` 为451 passed、24 ignored、47组结果，`cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo check` 均通过；最后纯测试字符串借用修正再跑对应替换测试，1 passed。MSVC 库路径仅在命令进程中设置，未改全局环境或依赖。

**实际安装制品与安全交接：** 同一完整 RFEM 候选（SHA256 `5587c07504ac0c391494200113a8dc91829e21f74e32ccb7db750f67d13b59e4`）无 Key 安装／空普通配置回归1 passed（485.28秒），立即配置后 Verify／软件身份换代／软件消失证明撤回回归1 passed（1222.13秒）。Rhino 候选 SHA256 `37291e9fbd19dddd708476ff8da2ca598961b68238690afaf7ca80e3450c1656` 的私有 native context／真实打包 Provider／附着与 EOF 保护回归最终1 passed（133.17秒）。Host 测试只增加临时 publisher trust 并签名绑定同字节制品；诊断、软件观察、凭据与 Bridge 为明确受控输入，不代表真实厂商认证、Rhino 几何或 Stable 发行。生产保留原 journal 和独占锁，在已有维护授权与预检后取得旧进程严格终止证明再启动新代；跨发行只能沿用旧发行自身已取得的 terminal proof。对应跨发行三场景真实受控进程回归先复现 AttachmentRejected，再1 passed（2.17秒）；真实锁双进程探针也确认活 owner 拒绝竞争者、退出后继任者可获得锁，未调用工程 API。

**自审与限制：** 原先立即 Verify 不启动 Provider、RFEM 产品身份不匹配、大 inventory 被错误套1MiB上限、空普通配置省略导致不可复用、附着 ready 固定 false、旧软件证明未撤回、运行目录锁冲突均保留红灯记录后修复；无扩大超时／freshness、删除断言或绕过签名。Agent 冷 Skills 读取复用 `asyncio.to_thread`，不另建运行时；前端显示本次诊断结果而不覆盖 Host 实时状态。最终 Sol High 审查通过。原链接失败、Clippy 测试分配告警与中间借用编译失败均保留，不计通过。本地 SDD 保存实际命令、日志、制品参数和冻结哈希；41个原有修改文件哈希保持不变，未删除旧 Provider／Thread／日常 journal。T35 唯一正式来源及 Stable 最终授权、T36 退役条件继续有效。

## 阶段 G：真实软件验收、唯一发行切换与清理

### Task 32 / T32：RFEM 精确构建与八工具实机验收

**Native31 收尾（2026-10-19，Git 交付完成）：** 新 Host 正常重启后保留原132消息与 checkpoint。一次保存并验证完成 Key slot2→3、Provider generation4→5，普通配置／资源 revision 均保持1；只有原只读诊断及维护结算完成后，Host revision39 与 UI 才同时显示 Connected，密码为空、操作恢复可用。独立两次读回一致；保存自身准备导致的 CAS 冲突已在真实路径闭合。新增脚本审批正常拒绝，原 execution ID 在两个现有日志中均零记录，官方136消息／next/tasks/interrupts空。正常关闭再开启插件实际完成 revision40→41；既有官方终态核验释放全部 Thread 引用，无手工释放或状态清空。随后仅正常关闭本轮 OpenDesign 测试进程，官方 flush loop 退出、进程 exit0；RFEM／Rhino／TUN不变。最新补跑 Host四组集成54通过、RFEM216通过／2跳过、Ruff与mypy通过；此前 Host240通过／21忽略、Agent1283通过／54跳过、Desktop593通过仍分别记录。未人为耗尽配额或停掉用户工程软件；未触发的认证负例／软件不可用原生组合不计实机通过，以已有确定性分类／真实制品无软件测试补充。跨 Thread 全组合属T34，正式发行信任及Stable授权属T35。共用发行器的显式sequence参数必须与两个Provider的CLI适配配套交付，不能只推RFEM调用方；Rhino新版本／新Bridge实机验收仍属T33，不能据此勾选T33。

**2026-10-18 Native30 增量（T32 仍开放）：** 原 Thread 保留历史并继续新任务；同一当前候选完成十对象写入、计算、独立 SDK 输入读回、typed 结果读取和精确模型不保存关闭。模型 `7f00de40…86ad` 的 Node 2／LC901 `u_z=-0.199835404753685 m`；四项工程操作均 succeeded，未重放。另两项新待审批写入分别正常 Deny／结束任务，均有明确未执行回执及 Provider 零执行记录；结束后插件 activeThreadIds 为空。暂停期间删除 Key 被 pluginBusy 拒绝且凭据不变。后续更换 Key 保存 slot2 成功，但后台传输准备推进 CAS 导致认证前拒绝；正在修复并验证 Host 自身准备与最终返回版本的顺序，不放宽 UI CAS。最新 Agent 全库1283通过／54跳过、Desktop94套593通过；详见现有实机清单及任务 ledger。

**2026-10-18 Native29 增量（整体 T32 仍开放）：** 同一 `0.1.1`／序列2、ZIP `6bc365e8…32eaf` 完成无 Key 安装、默认开启、一次首次配置引导与稍后设置、8项签名预览、空普通配置保存；完整 Schema 的必需 Key 未移除。通过现有密码 UI 单次保存并只读验证，先 storedUnverified，原维护结算／快照 ACK 后才显示 Connected，TUN 全程开启。正常卸载 `e4dbd41c…29b0` 成功并取得 ACK、Provider 退出，Key slot revision1 保留；重装 `58a6fbf7…df64` 成功、默认开启、不重复首次弹窗、MCP就绪，新工程资源如实待验证。独立最新制品八工具驱动 574 退出0：模型 `a8911a1a…8083` 的输入／写／算／脚本读回、结果和不保存关闭校验通过，节点2／LC901 `u_z=-0.199835404753685 m`，四原执行 ID 均 succeeded。首次驱动567在任何工程派发前拒绝，失败证据保留；修复的是测试驱动等待原生命周期流的新 idle 样本，5秒／unknown／防重放门槛保留，未改 SDK 或产品运行模块。Provider 当前216通过／2跳过、驱动安全41通过、Ruff/mypy通过。正常 UI 的独立模型列表核查和剩余审批／生命周期组合继续验收，不把驱动通过等同全部原生 Gate 完成。

**Command cwd:** `包live脚本=P/plugins/dlubal-rfem/provider；真实UI=M/apps/desktop；工程模型使用隔离测试数据`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**消费端构建定位（2026-10-19，仍开放）：** 新消费端 Actions `39150618162` 在通用制品构建阶段失败，尚未进入Agent测试；没有改SDK或将其归因为上游缺陷。原入口丢弃具体失败阶段，先新增固定类别诊断，不输出命令、环境或子进程原文；Provider4项RED→GREEN，根类别过滤2项RED→GREEN，Provider新全量467通过／1跳过，根输入7项及公开源码9项通过。诊断源码已推送 `eb416d206134e67867c222e9c7517c78f2dba02f`，主仓库固定引用该提交再次取证；部署内容和build ID保持不变，不能据此声称构建失败已修复。

**消费端 CI 续验（2026-10-19）：** 主仓库原 Actions `39145398899` 在发现前因缺少 `RHINO_RELEASE_TEST_RECEIPT` 失败，旧发布作业跳过，不记为 CI 通过。已复用插件仓库通用构建器，改为固定提交的独立检出、真实 ZIP／receipt 配对及显式协议测试宿主；移除主仓库重复的旧发行路径，保留实际 MCPAdapter 集成断言与 Host 签名拒绝测试。0.1.4实际制品的消费集成1项通过，CI输入边界3项RED→GREEN，Host15项通过／1项忽略；随后新Agent全量1286通过／54跳过、Desktop94套595通过、类型与文档检查通过；新主仓库远端执行结果须另行核实。

**跨仓库交付：** P提交 `76ecaafcd5ecaee2fde9203f64658ec2fd44dd75` 已普通推送并独立核实 `origin/main`，Actions `39144043865` 的四个作业均已实际成功。50个文件包括RFEM实测修复、共用发行器及两个Provider的必要CLI适配；Rhino0.1.4身份、发行输入、新Bridge实现不在该提交中。暂存树验证445通过／1跳过／3项因快照缺少原生测试宿主、已安装自身版本不同及wheel环境条件而明确未运行；同一工作区既有完整Provider检查与实机证据分别保留，不把该快照称为完整环境。新增路径测试核验源码目录／构建目录各自较长的两种情况，未改变生产PathMap。M本任务提交与推送结果由当前ledger记录；完成条件不转移给T33或Stable签字。

**提交前浏览器回归修正：** 初跑17通过／1跳过／5失败如实保留；两个权限用例补齐真实“先安装再设置”的前置、两个凭据用例核对当前软件不可用分类文案，未删除断言或放宽凭据／执行门槛。剩余失败复现传输错误后无条件重建Runtime抹掉错误提示；新增两项RED后，删除重复的无条件恢复分支，统一使用已有官方checkpoint核对，权威审批相同时保留失败提示，状态变化或错误后投影清空才经原owner重新水合。组件60通过，完整Desktop94套595通过，普通浏览器22通过／1专用用例跳过，另用专用fixture实际运行production EndTask 1通过；类型、scoped ESLint／Prettier通过。没有重发审批或工程动作，没有新增Runtime／Store。失主的三天未变空index.lock在确认无写入者、独占打开成功后原样归档，内容和元数据保留，index字节未变；非清理或覆盖Git数据。

**目标／依赖：** T31；用户已具备真实RFEM6.14.0013.249；实施核实际身份/API可用条件、本轮临时凭据及当前本机开发态API/Agent。2026-10-16用户授权本机直接测试，不以独立Windows用户为前提；仍以专用新模型和精确ID读回记录本轮后条件。不部署新基础设施。

**Files:**

- Modify `P/plugins/dlubal-rfem/provider/tests/live/test_rfem_complete_contract.py`（目标T29复制）
- Modify `P/plugins/dlubal-rfem/provider/scripts/run-live-contract.ps1`（目标T29复制）
- Modify `M/apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md`
- Create `P/plugins/dlubal-rfem/provider/tests/live/test_unified_plugin_lifecycle.py`（目标）
- Modify `P/plugins/dlubal-rfem/provider/tests/test_metadata_startup.py`（仅适配受控 lifecycle 观察并补断言）
- Repair `P/plugins/dlubal-rfem/provider/dlubal_rfem_mcp/{core/config.py,core/server.py,managed_bootstrap.py,rfem/execution.py}`；Create `P/plugins/dlubal-rfem/provider/tests/test_lifecycle_observation.py`：无凭据状态观察仅打开原执行日志，不构造 SDK session；缺失或未知记录不能当作空闲。内部 fixture 的相同启动模式及其测试只验证 Host 协作，不替代 RFEM journal 或工程验收。
- Repair `M/apps/desktop/src-tauri/src/plugins/{host/marketplace.rs,host/installer.rs,host/trust.rs,host/agent_connection.rs,manager.rs,manager_installed_tests.rs,commands.rs}`、`M/apps/desktop/src-tauri/{src/lib.rs,build.rs,capabilities/default.json}` 与生成的 `permissions/autogenerated/refresh_plugin_marketplace.toml`：实机准备发现官方市场下载器尚无生产调用，接入同一可信 owner，不增第二市场；debug 复用既有有界、白名单控制错误类别日志，不记录响应正文或 token。
- Modify `M/apps/desktop/src-tauri/tests/{plugin_marketplace.rs,minimal_ipc_surface.rs}`：暂存安装遇撤销／过期必须在最终发布锁内拒绝，失败树保留已认证撤销。
- Modify `M/apps/desktop/src-tauri/{Cargo.toml,src/lib.rs,src/plugins/mod.rs,src/plugins/manager.rs,tests/minimal_ipc_surface.rs}`，Create `M/apps/desktop/src-tauri/src/plugins/acceptance.rs`：经 2026-10-16 用户授权，显式 debug／`plugin-acceptance` 构建从固定本地候选制品生成临时签名目录，复用正常 UI／IPC／安装事务。普通构建不启用；测试磁盘状态及 Windows Credential Manager 目标均与正式入口隔离，不增加路径／公钥 IPC，不以临时签名证明生产发行可信。
- Modify `M/apps/backend/agent-server/app/agent/plugin_runtime/registry.py`、`M/apps/backend/agent-server/tests/integration/test_plugin_maintenance_race.py` 与现有架构说明：硬撤销使用既有 drain，覆盖同 Host 的 retained scope；不把普通关闭等同硬撤销，不释放未知结果或另建审批／执行协议。
- Repair `M/apps/backend/agent-server/app/agent/plugin_runtime/execution_gate.py`、`M/apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py`，扩充 `M/apps/backend/agent-server/tests/integration/test_plugin_approval_execution.py`：仅将本地 MCP 派发前的类型化准入拒绝记录为明确未执行；handler／退出阶段失败继续为 unknown，不改历史记录或防重放。测试辅助 `tests/support/agent_server_process.py` 与 `tests/agent/test_agent_server_process.py` 固定 Windows 查询的 UTF-8 输出／解码，真实后台中文进程身份红绿验证；不修改系统编码或框架依赖。
- Modify `M/apps/desktop/tests/e2e/plugin-management.spec.ts`：区分当前状态与本次验证诊断的精确文本，保留两项独立断言。
- Repair `M/apps/desktop/src/components/plugins/plugins/plugin-configuration-panel.tsx`，扩充 `M/apps/desktop/src/components/plugins/__tests__/plugin-configuration.test.tsx`：复用现有 pending owner 显示保存／验证／删除期间的真实操作状态，不继续显示旧资源的已连接；保留严格 CAS 与未知结果不重放。
- Modify `M/apps/desktop/src/lib/plugins/{client.ts,e2e-client.ts,__tests__/client.test.ts}`、`M/apps/desktop/src/hooks/{use-plugin-lifecycle.ts,__tests__/use-plugin-lifecycle.test.tsx}`、`M/apps/desktop/src/components/plugins/{plugins/plugins-page.tsx,__tests__/plugins-page.test.tsx}`：显式刷新调用固定、无参数 Host command，离线保留已确认目录，不新增 Store 或轮询。
- Modify `M/apps/desktop/src/lib/plugins/{plugin-error-guidance.ts,__tests__/plugin-error-guidance.test.ts}`：共享错误不误指 Rhino／Dlubal，不建议不存在的强制停止；保留连接安全拒绝及未知工程结果禁止重放的提示。

**原生验证中的定向修复：** 实际安装及一次凭据保存后，Host 的串行 publication／reconcile 扫描导致维护完成返回 `leaseExpired`；保存状态为 `storedUnverified`，不能据此判断 API Key 无效。沿现有 Manager 为同一 reconcile future 维护续租，慢验真移出 async worker 并复核 CAS，不延长租期或执行观察期限。仅精确的 renew 过期响应允许准备完整新快照；同 Host 的精确 V2 transport／resource 恢复不得清除 scope、维护、未知结果或防重放状态。该修复及其原生复验归 T32，尚未完成的实机项目保持未勾选。

**官方接点／Interfaces:** existing secure interactive script＋真实Provider/MCPAdapter／Tauri IPC＋官方审批；`run-live-contract.ps1 -ArtifactRoot $verifiedRfemArtifactRoot -ArtifactArchive $verifiedRfemArtifactArchive` 显式绑定已验证解压目录与原始 ZIP，不是源码或秘密，也不以目录通配符猜测制品。live新增test用真实模型GUID、version和executionID核实际后条件。

- [x] **Step 1：列实机前置与隔离标记，按八工具逐项写后条件。** health/application/exactversion、typed inspect、写模型、计算、脚本、get_execution、结果读取；审批拒绝zero effect、批准exactone dispatch，临时模型留出baseline/readback，never覆盖用户模型。Key案例包括无Key安装默认开启/一次引导/稍后、八工具零分发、普通空配置保存、手动保存待验证、软件停止/API未开不报Key错误、只读验证无写/计算/脚本、Key更换不卸载及busy保护。错误分类实机仅用合法隔离凭据和真实可得响应，不能为配额场景耗尽团队额度；未触发明确未执行，用deterministic分类作为补充，不能代替真实工程验收。

```python
assert actual_software_build == "6.14.0013.249"
assert rejected_write_effects == 0 and approved_write_dispatches == 1
assert actual_model_postconditions_verified and background_execution_settled
assert saved_key_then_software_unavailable_is_not_invalid_key
assert read_only_verification_has_zero_engineering_effects and no_paid_api_polling
```

- [x] **Step 2：先运行T29所有deterministic package gates与T31集成PASS。** 未满足精确软件／本轮有效凭据／专用测试模型与未结操作保护则本 live gate 未执行，不把 skip 计通过；当前本机已获开发测试授权，不要求独立 Windows 用户。
- [x] **Step 3：用真实新制品在当前本机运行显式测试构建的Tauri dev，经现有UI／Host安全保存本轮Key；** Run（P/provider）`pwsh -NoProfile -File scripts/run-live-contract.ps1 -ArtifactRoot $verifiedRfemArtifactRoot -ArtifactArchive $verifiedRfemArtifactArchive`，不在命令/日志传key。通过真实UI开启／关闭／普通配置／权限／批准／拒绝／Stop／更新卸载；模型/计算结果独立读取验证。
- [x] **Step 4：逐工具、实际软件、实际后条件、permit/claim/后台settlement记录通过/失败/未执行。** running返回不等完成，get_execution确认后release；unknown保守核实，不换callID重发。版本不符不能临时扩大supportedBuilds。
- [x] **Step 5：出口／失败：** RFEM新完整链PASS才可退役/Stable；failed保留旧源与安装。真实模型/工程正确性限度分开记录，不让RFEM通过替Rhino签字。T32实际后条件与正常UI链通过；T34联合配置矩阵、T35正式发行授权、T36最终替代核查仍各自开放，不因本项勾选而自动发布或删除旧链。

**实施中记录（2026-10-16，未验收）：** RFEM live driver 已补原 execution ID 结算、因果空闲证明、结果未知时保留现场及安全交互输入；主智能体独立复跑 Provider 完整测试 194 passed／2 skipped，不能据此声称真实工程调用通过。市场刷新缺口的 UI 行为红灯与 Host 缺 command 红灯均已复现；主智能体复跑 UI 94 suites／539 passed、浏览器 14 passed、typecheck／build 通过。硬撤销保留 scope 的 Agent 源码通过全量 1184 passed／53 skipped／4 warnings；后补续租断言的维护文件独立复跑 107 passed。Host 最终发布撤销／过期、更新补偿、drain ACK 与共享市场短锁均有红绿证据；主智能体独立完整 Cargo 测试 463 passed／24 ignored／0 failed；随后仅修复 lint（大枚举装箱、冗余借用及测试类型格式化），通用事务重新运行 102 passed／7 ignored、Installer 40 passed，fmt 和 all-targets Clippy 均通过，Sol High 复审批准。正式市场按授权保持空目录；2026-10-16 用户确认当前本机及 OpenDesign 会话全部为开发测试环境，不要求独立 Windows 测试用户，并明确允许仅测试构建的候选入口。当前增加显式 debug／feature 双门、本地真实 ZIP 与临时测试签名，复用同一 UI／IPC／Host 安装链；不修改 production trust 或正式 Stable。用户已提供本轮临时凭据，值不进入文档／源码／环境／日志，仍经现有 UI 和 Host Credential Manager 使用。临时签名不能代替生产信任／正式市场／网络下载证据。原生 UI 与实际工程后条件尚须完成，本任务所有实机出口保持未勾选，未公开 Stable。

**本机实测补充（2026-10-16，T32 仍未验收）：** 当前应用数据库从已验收的 T22 前向迁移 `0008` 升至 `0009_task_draft_abandon` 并读回一致，未改迁移源码，真实 API／Agent 随后就绪。真实窗口安装 RFEM 候选成功，保持已安装、默认开启及缺少凭据；无 Key 时显示签名八工具预览，普通空配置保存及“稍后设置”均已实测。第一次安装期间窗口曾被导航，故自动首次弹窗仍不作为已通过证据；用户随后确认暂不操作。凭据通过正常通用密码 UI 单次提交，Host 读回 configured／revision 1／storedUnverified，输入框已清空，不记录或读回明文。保存后维护请求实际返回 `leaseExpired`，不能据此判断 Key 错误，也尚未取得 SDK 认证或工程读写证据。候选凭据与正式 Windows 凭据目标隔离已完成红绿测试及 Sol High 复审。

纯展示查询原先重复扫描整个 runtime，现已改为同源签名元数据定向校验，真实窗口查询约 326 毫秒；实际执行、配置修改与维护仍保留完整资产验真。随后发现后台串行 reconcile 的慢扫描阻止续租；33 秒真实控制服务回归先复现过期，修复后原维护请求可完成且 accepted revision 不变。过期后的精确同 Host／transport／resource 恢复另有真实进程 owner 回归，确认不更换 generation；未知执行和旧 idle 期限不因恢复而重置。该版本完整 Agent 回归 1199 passed／53 skipped／4 warnings，Host 串行 all-targets 回归 479 passed／24 ignored／0 failed；随后仅调整测试条件编译及测试模块位置，feature all-targets Clippy、fmt、三项租约响应分类、实际凭据控制回归及十项候选入口测试通过。默认并行九项子进程启动超时保留为失败记录，未修改断言或超时。

第四次原生启动保留已安装、默认开启及已保存未验证 Key，详情查询约 341 毫秒，但显式验证仍返回 `PluginBusy`，尚未进入 SDK 认证。根因是正 generation 的旧 Provider 缺少当前进程／状态观察，原 Agent 维护准入正确拒绝，启动观察又被放在该准入之后。T32 定向修复沿现有 Provider typed startup 增加无 Key、data-only 的 `observation` 模式，复用原独占锁、执行日志和状态帧；原日志缺失／不可读、未知未结写入均不证明空闲。Host 不发布该探针的 connector；仅取得 fresh idle、受保护停止、完整 EOF 和 owned tree 归零后，保存有界内存终态观察，再请求原维护许可。普通凭据读写、Agent scope、ExecutionGate 和工程连接门槛均不放宽；不引入退出 Run 恢复或终态数据库。旧候选不支持该模式时保持拒绝；测试候选归档重装仅属夹具准备，不能算产品恢复验收。Provider 的独立完整测试已通过 203 项、跳过 2 项；候选由真实构建器生成，尚未安装。Host 的真实私有观察／原 Agent 配置许可及缺失或未知记录保护测试通过，确认丢失故障测试先红后绿；安全审查发现的快照／回执并发排序、观察／租约超期恢复以及后台结算后原调用方重取精确回执均已先红后绿；最终 Host 冷观察组 5 项通过（446.05 秒），真实子进程与受控 Agent 路由证据不替代 RFEM 认证。Agent 的真实受控时钟覆盖观察与租约到期，最终维护文件通过 136 项；此前全量通过 1210 项、跳过 53 项，该全量早于最终 revision 边界 guard。新制品原生认证、工程后条件及完整生命周期仍待实测，T32 保持未验收。

**本轮原生与修复记录（2026-10-17，T32 仍未验收）：** observation05 候选在真实 UI 成功安装、默认开启，并在原详情仍可交互时自动出现首次 Key 引导；密码提交即清空，后续 Host 确认凭据 revision 1／storedUnverified，8 项签名预览可见。详情离开后共享 quick-action 未读回 Host 真相的问题已通过 hook 的成功／失败／客户端切换红绿测试修复，仍使用唯一 PluginRuntimeProvider。保存不是认证：一次验证 CAS 拒绝后，另一显式只读验证得到 resultUnknown，未分发建模、计算或脚本，也未重发诊断。审计发现 Host 丢失该原维护 owner；用户明确批准结束／重启本轮测试进程修复，同时保留 unknown 证据和 RFEM／Rhino 本体。正常关闭测试进程后，原请求不伪造补结算。修复沿现有 package_maintenance 保留原 grant／真实资源 Arc，冻结原完成回执，经原 publication 周期和 Agent fresh idle／sequence／in-flight 门禁完成；旧 cold observer 不接管新 generation。Host 的保留、无重放、running／unknown 阻断、原 ACK 重试及冷观察干扰均已先红后绿，Agent 侧相关测试由根复跑 149 项通过（1 项上游 beta warning），安全复审通过；完整 Host／Agent 回归和新实机认证正在验证，不能提前计通过。新增测试涉及既有 `M/apps/desktop/src-tauri/tests/fixtures/plugins/transactions.rs` 和 `M/apps/backend/agent-server/tests/agent/test_plugin_maintenance_projection.py`，无新运行模块、IPC、数据库或任务。

**后续验证（2026-10-17，仍未验收）：** Host 完整回归 491 passed／28 ignored，feature Clippy 通过；该结果早于随后只读诊断预算修正，最新 Host 全量正在重跑。Agent 全量实际为 1213 passed／53 skipped／7 failed，七项均在 Workspace 测试进入 HTTP 断言前与原生 Agent 的默认状态目录 owner 锁冲突；仅给测试子进程独立目录后，原七项全部通过，未修改 Workspace 测试、owner 或移除锁，原全量失败记录保留。独立目录的新全量待结果。新原生会话保留已保存 Key，单次显式 Verify 返回 attachmentRejected，观察到控制超时及维护完成拒绝，尚不能证明 SDK 分发或认证；没有重发原诊断。另一个确定性用例确认 Host 默认 10 秒提前截断 Agent 15 秒诊断预算内的响应，先红后仅固定只读请求改为 20 秒、无重试，直接控制客户端 5 项通过；此修复不自动解释前述原生失败。新增测试位于既有 `M/apps/desktop/src-tauri/tests/plugin_agent_connection.rs`，debug 固定阶段标记不含凭据或响应正文。T32 出口保持开放。

**验证补充（2026-10-17，T32 仍开放）：** 前述独立状态目录 Agent 全量已实际结束：1220 passed／53 skipped／4 warnings，原 owner-lock 失败保留；Host 在固定只读超时修正后全量 492 passed／28 ignored，该全量早于后补的结果保留和 connected publication ACK 门禁。延期诊断超过五秒观察窗口的回归先复现原维护拒绝，再通过原 publication writer 刷新真实生命周期观察后结算原请求；五种定向场景通过，未重复 SDK 诊断。原结果、负向错误分类和延期 ACK 结果恢复均绑定原资源及已存验证 revision，只有真实 connected 快照 ACK 才提升 engineeringReady；旧快照续租不能提升。Sol High 定向复审无新增阻断。原生会话的 SDK 认证、工程后条件和完整生命周期仍待新候选实测，未勾选任务。

**T32 最新原生结果（2026-10-17）：** 旧临时凭据的只读诊断保留 `apiAccessRestricted`，原维护请求结算成功；用户随后提供新临时凭据，经当前 Host 安全保存后，新只读诊断返回 `Connected`，原生 UI 与 Host 最终均为 connected／engineeringReady（revision12），无模型写入、计算或脚本。旧 unknown 证据不追认为已结算。显式固定 debug 原生复测 profile 将磁盘和 CM 分区一并隔离，在包恢复前注入；不读取原密钥、不清除旧unknown，不替代旧候选升级或新版真实重连证明。新逻辑 Thread 的实机发送另暴露 Workspace reader 缺少现有 Auth 的 `graph_schema_version` 字段：仅补元数据读取，Auth 版本准入和未知字段拒绝不变；真实六字段回归先红后绿，相关18项通过，完整 Agent 回归及原生复验在进行。T32 工程后条件与整体任务仍未验收。

**2026-10-17 候选更新修复（未完成 T32）：** 实际固定候选验证拒绝同发行序列的不同 ZIP（`ArtifactMismatch`），证明市场快照序号不能代替 package／variant 发行序列。保持 Host 防回退及不可变版本检查；发行工具改为必填 `--release-sequence`，同次生成根与 Provider 的派生输入，并在构建前拒绝漂移、验包时复核嵌入输入。RFEM root／项目版本升至 0.1.1，锁文件仅更新本地项目版本；新候选发行序列 2、调试市场序号 3，继续沿用现有测试凭据与信任历史。生成器、公共构建 CLI 及测试归本任务的实机更新缺陷修复；独立测试和候选构建通过后仍须实际 Host 更新与工程复验，不能将旧 ZIP 的八工具通过转记到新包。

**2026-10-18 checkpoint／原生增量（T32 仍开放）：** 先检查应用生命周期和真实存储，不从缓存消息重建 checkpoint。两条已确认缺少 checkpoint 的终态开发测试 Thread 经官方 DELETE 删除，其他存储、信任、凭据和工程证据保留。独立、无应用 import 的锁定运行库测试及实际 CLI 的 state/history 读取后周期写盘测试均先失败；经用户有条件授权，安装脚本仅对 `langgraph-runtime-inmem==0.34.0` 两行已证实缺陷作完整源码摘要校验的修补，不更新依赖、不替换官方 Runtime／存储格式，不增加兼容恢复层。新增 `M/apps/backend/agent-server/scripts/patch_dev_runtime.py`、`tests/integration/test_checkpoint_flush_registration.py`、`tests/settings/test_dev_runtime_patch.py`，修改原 `tests/integration/test_agent_server_persistence.py`、`M/scripts/sync-python-environments.ps1` 和开发／架构说明；安装环境验证实际 9 passed／1 Windows symlink-permission skipped，当前原生 Thread 在关闭前已写入三个 checkpoint 分片。原 Native16 退出超时原因仍未证实，不归因于官方缺陷；Native18 正常退出观察到官方 flush loop 停止和 exit 0。

应用侧另修复 `M/apps/desktop/src/components/chat/approval-presentation.tsx` 原 `hadPending` 标记跨用户轮次存活、误把后续发送错误当作旧审批恢复失败的问题；沿官方消息身份重置既有 ref，2 RED→55 focused passed，Desktop 全量 94 suites／577 passed。`M/apps/backend/agent-server/tests/integration/test_workspace_runtime_control_api.py` 的 TestClient fixture 原先使用实际开发 state directory；新增隔离断言先失败，再用每测试 tmp_path 修正，8 passed，不放宽运行 owner 锁。Agent 最终全量另按实际输出记录。

同一 RFEM 0.1.1／发行序列 2 候选、同一 Credential Manager slot revision 2、TUN 开启：Native19 新 Thread 真实批准只读核验全部模型输入后，新明确计算 `bd2282cd-4543-474e-aed5-116327d0e2f3` 成功，独立 Node 2／LC901 结果 `u_z=-0.199835404753685 m`，精确模型／软件构建一致、checkpoint next/tasks 为空。关闭原专用模型的调用已执行，但后置 `all()` 校验不在受限 builtins 内导致终态 failed；不重放关闭，另一次只读枚举成功返回空列表，RFEM 保持运行。原 live helper 改用显式循环，其测试改为真实 sandbox 执行，2 RED→38 passed。此为验收脚本修正，不扩大工程执行权限或改动已安装制品。原始失败和当前结果分别留证；完整 T32／T33 出口仍未勾选。

### Task 33 / T33：Rhino 精确构建、Yak／Bridge 与全部能力实机验收

**2026-10-20 当前T33验收（有限定范围）：** 精确Rhino构建8.26.25349.19001，最新0.1.14／序列13经正常Host更新成功并正常重启加载，真实MCP双方版本匹配。累计67项工具有真实成功回执及对应读取／后条件，三项泛脚本／命令保持disabled、未执行；不宣称70项均在014重新运行。最新1150–1154完整BOX混合审批批准属性、拒绝图层、明确未执行回执和独立几何读回审计通过；1140／1141确认命名R11只有一个球面、dirty=true，其他GH／Rhino状态保持。1143–1147正向环域96π及故意负例后无误Undo，原负例unknown不重试、不追认。1149实际打包静态MCP四类资源／两Prompt读取另列证明层次。当前清单已收敛九月份旧状态，全部原始工程／失败／安装证据、会话和独立保存模型保留。

当前源代码对应原生完整122通过／0跳过，Provider498通过／4跳过／2既有警告；实际候选竞争另3通过，三项opt-in重现构建未执行。最新精确SDK删除／端口／值及回滚16通过、身份14通过、详情42通过；详情测试有既有act警告。当前Host全库237通过／20忽略、44个集成目标273通过／7忽略，Clippy／check／fmt通过；未把忽略项、活跃资源冲突或旧TFM预条件失败算通过。T33按当前计划“执行或明确限制”出口收敛；完全无Rhino机器、最新014崩溃注入／安装取消等未做的实机组合明确归T34矩阵，不能据fixture宣称实机通过。正式签名／Stable仍归T35，旧源码完整退役归T36。

**2026-10-20 当前实机进度（仍开放）：** 0.1.13／序列12经正常Host更新成功，正常启动本轮Rhino后实际Provider／Bridge版本匹配；1105—1107核验原30对象、3层、BOX自定义属性及保存GH六组件三线。1111／1112新任务独立确认命名Radius设置替换为[9]、单一有效球面包围盒±9，原数学图与Rhino对象保持；1113／1117／1118确认仅本轮空层删除、其余两层及全部对象保持。1110为真实打包静态资源／Prompt的官方MCP内存传输读取证据，与Host工程调用分开计级。应用遗漏GH文档修改标记经1114精确SDK先红，现有事务仅对实际Undo记录补官方Modified调用，1116相关16项通过；0.1.14／序列13正常Host更新1135成功，正常重启后1136／1137确认双方版本及保存状态，1140／1141新任务独立确认Radius[11]、单一±11球面、is_modified=true及其他数据保持。原生1124全122通过／零跳过，Provider1128全498通过／4跳过／2项既有警告，身份1130有14项、候选竞争1134有3项通过；历史几何对账1133不是0.1.14全工具重新执行。原失败／unknown与工程文件保留，不重放、不改SDK、不绕过Gate；剩余平面负例及完整取证出口尚待，当前任务不勾选完成。

**2026-10-19 后续真实GH偏差（仍开放）：** 1075独立读取发现普通输入设置保留默认值1并追加5，实际得到两个球面；已保存失败状态及真实预览，不将成功回执当作单球后条件。1078真实SDK三项RED证明应用误用追加型官方重载，1082又复现非法值被静默丢弃；现有GrasshopperOperations最小修复保留原owner的官方Undo、替换持久数据、核对转换数量，失败仍经原事务回滚。1084相关13项通过（其中六项新设置／Undo／失败保留验证），最新1088全Provider495通过／4跳过／2项既有警告；发行工具1071全81项通过。第五处修复不覆盖已验证的0.1.12包；新0.1.13／序列12候选38,068,575字节、SHA256 `cd148415e202ecf492f583ad3d0f6ac8590fa4667d27d5abe5caeb3b169c1805`，1089独立unsigned-candidate验包通过，尚未正常Host安装。T33、后续联合验收与Stable出口仍未完成；不改SDK、依赖或工具协议。

**2026-10-19 Native41 增量（仍未完成）：** 1063原子图修改及1065独立读取确认A2／B3／Addition5／Panel5、画布5对象3线、图范围4对象3线、C保留且无出线，Rhino仍30对象／3图层。自有GH图经正常UI保存为独立证据，未覆盖原工程文件。第四处源码修复为命名端口选择不再携带会覆盖名称的默认索引0（1059两项RED，1060相关108项通过；MCP签名和Schema不变）；与前述三处修复合并进入新0.1.12／序列11候选。1064最新Provider全量489通过／4跳过／2项既有警告，Ruff、112文件格式及53源文件mypy通过；1066原生构建及1069独立unsigned-candidate验包通过，ZIP38,067,834字节、SHA256 `96bdf2638d209f744e53eeaed19818e1b7efe13129e328bef04e73bffe7a30c9`，工具目录摘要保持。候选尚未正常Host安装或实机复验，不据源码测试追认部署通过；旧unknown和不可变候选保留，T33复选框及Stable市场不变。

**2026-10-19 Native41 最新状态（仍开放）：** 0.1.11／序列10经正常Host操作`dc620739-6886-4d5e-9cb3-ff0aaec2ebb6`完成更新，Yak及双方真实版本匹配；1036／1037用另一新点验证删除回执与实际消失、原30对象不变，没有重放旧unknown。1048独立确认GH四组件三连线实际`2+3=5`，1052确认参数修改及正常求解后的数值10；后续组件、连线、预览与清理继续逐项取证。按名称查询Addition的歧义和给文本Panel请求不支持的preview如实保留为失败／unknown，分别通过新GUID读取及不同组件的合法新更新继续，没有放宽规则、修改SDK或清零结果。源码新增删除图层回执适配、创建图层Bridge错误传播、GH类型端口索引／独立参数预览三项修复；真实SDK及相关回归1044有14项通过，前序1030全量482通过／4跳过不包含最后的端口修复。三项源码修复均待下一不可变候选正常部署复验。Rust1016补跑44个integration目标273通过／7忽略，原生1017全套122通过。保持T33未完成、不提交／推送完成任务或发布Stable；会话、工程证据、当前工作区、TUN及清理规则不变。

**当前执行状态（2026-10-19，Native40）：仍开放。** 0.1.10／发行序列9已通过正常 Host 更新、精确维护 ACK、Yak 核对及正常 Rhino 重启，实际双方版本匹配。新增测试点、空事务失败后状态保留、显式 Undo／Redo、批量移动、属性修改和选择均有独立工程读回；原28对象保留。部分写入失败回滚仍仅有950 SDK 集成证据。后续 Sweep 曾在审批恢复前被 leaseExpired 拒绝，正常结束任务保留未执行回执；Host 精确 pending snapshot receipt 先于续租的最小修复985→986红绿通过。正常重启后原会话保留，新独立 Sweep 在等待审批超过30秒后执行一次，999独立读回确认有效闭合实体、6面12边、体积120／面积248、原29对象不变，逻辑 ID／scope 保持。Rust990全 library237通过／20忽略，Clippy993及check995通过；integration994因活动 desktop.exe 被 Windows 锁定而构建失败，未执行测试；正常退出后1016补跑44个目标273通过／7忽略，原生1017全套122通过。Native40随后删除自有测试点的一次调用返回 unknown；独立保存副本与 SDK 只读确认点已删除、原30对象保留，不重试原调用或更改历史 unknown。真实 SDK 回归1012三项先失败，修复 Native 删除前身份捕获及回执契约后1014通过。新0.1.11／序列10候选38067827字节，SHA256 c0b08388e07445c0994e1136fa471b5e327c7442a0f90237b7d1d2742e9397b4，1022独立 unsigned-candidate 验包通过；Provider1021全量477通过／4跳过，2项既有警告，Host 正常更新及新调用实机复验仍待完成。Provider961全量474通过／4跳过，原生954安全回归121通过（1个固定生产管道测试须正常释放后执行）。三项泛命令仍禁用，模型自述不作为绑定缺失证据，未新增运行框架。其余图层／几何／Grasshopper／Resources／Prompts及联合生命周期仍逐项验收；T33不勾选完成，未 Commit／Push／发布 Stable。会话、工程证据及清理规则保留，TUN开启、不操作其他大模型；详见 Desktop 的 [Rhino 验收清单](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md)。

**2026-10-19 Native35 当前结论（T33 仍开放）：** 原更新 `7b4a8985-a917-46e4-8d70-cae5a6159431` 已通过 typed Retry、真实 Agent 维护授权、原生安装及精确结算完成，Yak 独立确认0.1.6；正常重启精确 Rhino 构建并重新打开原保存测试文件后实际 MCP／工程连接就绪。原 Thread 两个新逻辑任务的5项只读调用均真实成功，147消息、next/tasks空；原 BOX／图层／属性／几何保持，Bridge自报0.1.6，Brep分析不再误报曲线闭合字段。`server_version`及双方版本匹配仍为null，不作已验证主张。脱敏证据为本计划工作目录 `native35-thread830.json`、`native35-readback831.json`、`native35-capabilities832.json`。Host修复旧观察会话错误使用新Store身份导致提前断连，以及探测失败却误报更新成功；两处均有实际RED→GREEN和只读安全审查。最新库236／集成273通过，0失败，27项条件忽略；Clippy、Cargo check、完整fmt及文档检查通过。临时诊断代码已删除，原会话、工程、凭据及安装证据保留；Native36继续验证同一Rhino进程重连及其余工具／生命周期。以上不证明全部70工具、Resource／Prompt或联合Gate全部通过，不勾选T33、不公开Stable。下方较早构建和实机条目保留其当时事实，以本段为当前状态。

**2026-10-19 最新候选及构建根因（T33仍开放）：** `39151344445` 的固定类别诊断确认 nativeBindingMismatch。实际构建仅改变调用方界面语言，两个RHP摘要变化、其余28文件一致；应用未固定MSBuild生成源码的语言。使用[官方支持的子进程语言设置](https://learn.microsoft.com/en-us/dotnet/core/compatibility/sdk/8.0/msbuild-language)固定en-US，3项实际SDK／Git上下文／双语言构建验证通过；没有修补SDK或改变机器设置。最新候选推进至0.1.6／发行序列5，保留原0.1.5及失败证据，不覆盖原摘要。两次完整ZIP均38,054,720字节、SHA-256 `05218370e407992ed22a6d401e4597874bc53f06258c3d2f96a1d80cc8f8ea29`；native摘要 `b9a601f445f06a5f1dce0a26eafc1b24af2116bcfa4f9de2c9f8694227f86716`。Provider468通过／1跳过、Ruff check／109文件format／mypy53文件通过，原生104通过（仅本机固定管道测试等待Rhino正常释放），新制品消费集成及CI边界4通过。六个本任务此前版本测试／打包脚本的格式问题已收敛，未改断言或MCP声明。源码已提交推送 `252aea80b9c2f14d6f71b7aa2e940f611572b205`，插件仓库Actions `39152293440` 四作业全部成功；主仓库代码提交 `718aef24d0517ace6c554b0afcbc8ad80d8d44ca` 的Actions `39152438142` 全部成功：真实通用制品在CI重建后匹配native摘要，独立验包及官方MCPAdapter通过，Host签名／拒绝路径15通过／1忽略。代码提交及远程SHA均已核实；原生安装、Rhino实际能力及后条件仍未完成，不勾选T33。当前旧Bridge仍加载于Rhino进程，需用户保存并正常关闭后继续，禁止强行替换或清空unknown。

**2026-10-19 构建及 CI 续验（T33 仍开放）：** 当时待验候选为0.1.5／发行序列4；0.1.4／序列3保留为先前证据，不覆盖同版本制品。两次完整通用构建生成同一 ZIP，SHA-256 `b05b21e860aad8bead9e775c1a52b55a2b4355e68a900921ca61485ba55f32dc`、38,054,690字节。确定性测试先复现隐式 Git 元数据影响 RHP，再在现有项目关闭未声明的 Source Link／SCM 查询；global.json 固定已安装8.0.425并禁用滚动，未修补 SDK。双 TFM 构建及原生104项通过；生产固定管道测试须待 Host／Rhino 正常释放后验证。已验证组件源码已提交并推送至插件仓库 `364437832219b80f987b465a1fdadff8942f4c20`，主仓库 CI 按该真实 SHA 消费；对应 Actions `39149521090` 的四个作业均实际成功（包括原生105项及Provider463通过／1跳过）；Provider新全量463通过／1跳过，新制品消费集成及CI边界4通过；这不勾选T33，不替代正常 Host 更新、用户正常启动 Rhino 后的全部工程能力和生命周期验收。

**2026-10-18 Native30／候选增量（T33 仍开放）：** 正常重开的 Rhino 精确构建不变，`测试文件.3dm` 的原 BOX／图层／颜色／属性独立读回保留；另六项只读调用真实成功，均已终态。源码审计和分类测试先复现三个同步只读 handler、再复现22个普通同步 handler 被错误留为 unknown；连同既有10项，35个 handler 逐项声明 Bridge 自身 callback 已返回。该声明不证明工程后条件或第三方事件的后继效果；脚本、泛命令和 GH 仍保守。Release 双 TFM 构建及53项生命周期测试通过，固定控制管道全套须在 Host／Rhino 正常释放后单独验证。Brep 分析不再输出曲线专属的假 is_closed=false，保留实际 is_solid；新 Bridge 实机复验尚未完成。0.1.4／发行序列3完整候选已构建、验包并绑定真实 native 摘要，Provider460通过／1跳过、仓库77通过；未替换当前已加载0.1.3／序列2或旧证据。发行文件名及 SBOM 的旧版本常量已移除，2 RED→11通过；公共构建器仅补回 .NET 实际必需的 ProgramFiles(x86) 环境项，禁止业务密钥继承的红绿测试保留。正常 Host 安装及用户正常启动后验证仍须单独验收。

**2026-10-18 Native29 最新增量（仍未完成全部 T33）：** 同一精确 Rhino 进程经正常 Host 重启真实 attached；正常 UI 卸载 `73ece9bb…2839` 成功，原 Installer journal 已有精确请求／资源的 settlement ACK，官方 Yak 独立列表确认 Bridge 包已移除，Agent 无连接且 leaseActive。同一候选 `dd2e1feb…ccc01f64` 正常重装 `3f3e255a…ebfc` 成功、默认开启、无凭据弹窗，随后真实工程连接 ready；没有将旧失败操作追认成功。新逻辑任务各调用一次 document summary／object info／object attributes，独立回读原 BOX 的 GUID、6 面12棱、体积约24000、面积5200、包围盒、图层、颜色及 user_strings 均保持，checkpoint `1f1caded-8a79-6886-8155-b2be5e2c4fae`／74消息／next/tasks空。这证明同一运行文档的后条件，不证明磁盘保存恢复或全部70项功能。原生安装后的 Store CAS 竞争只重采样发布，原维护授权保留至 ACK；已知终态重试不重放 Yak。卸载 ACK 后退役现有原生 admission，普通断连与 unknown 仍拒绝。Host 当前全库240通过／21忽略、前端94套588通过；其余真实能力、生命周期及依赖 Gate 继续开放。

**2026-10-18 Native27 最新状态（未完成）：** 原卸载 `0138e22f-f125-4975-bbec-1ca0b46db044` 已移除包与 Host 安装记录，但最终库存发布被严格 Agent 检查拒绝，维护未 ACK，操作仍为 failed，不追认成功。修复现有观察专用 native lease 的受控关闭证明，保留普通断连／unknown／Agent 更换的拒绝语义；不改 Agent 的库存安全门。临时开发数据 Repair 校正已退役，原失败 journal、Thread 和工程模型保留。使用既有 debug-only acceptance 的独立 `nativeRetirementV3` Host／凭据测试命名空间做后续验收，不清空或迁移原会话、模型和 Credential Manager。定向测试与真实原生复验分别记录，全部生命周期和工具覆盖仍须达到下列出口条件。

**2026-10-18 Native19 增量（T33 仍开放）：** 当前实际 Rhino 进程的文件构建为 `8.26.25349.19001`，新未保存文档基线为 0 对象／1 默认图层。真实并行审批两项各选 Once，再提交一次整组决定，创建专用图层及 BOX `bed29d35-a21f-45b0-99e3-4732b2755f2d`。新逻辑任务独立调用 object info／attributes／document summary，确认有效 solid BREP、6 面 12 棱、体积约 24000 mm³、面积 5200 mm²、包围盒 `[0,5,10]–[20,35,50]`、对象色 `[25,100,180]`、默认层保留、总对象 1／图层 2；终态 checkpoint next/tasks 为空。能力声明中的 `server_version` 和版本匹配仍为 null，不冒称已匹配；65 个 native command 也不等于 70 项 MCP 功能全部通过。证据在计划工作目录的 `native19-rhino-baseline361.json`、`native19-rhino-mutation366.json` 与 `native19-rhino-readback367.json`。

下一混合批准／拒绝意图被官方 Runtime 明确返回 `409: leaseExpired`，没有创建 Run，不是空 checkpoint 或等待中的工程任务，不重发该意图。现有 UI 未显示此普通发送错误，定向 2 RED→58 passed，Desktop 全量 94 suites／580 passed；复用官方 error hook 提示且不暴露原错误或重复执行。Host 续租中的精确 `leaseExpired`／`staleRevision` 及 pending publication 版本仍须实测定位；为此仅在现有 debug 构建补固定类别、版本数字和耗时日志，不增加 IPC、运行模块或绕过 CAS。特别注意 `PluginViewV2.revision` 是 Installer CAS，不能与 Agent registry 的快照 revision 直接对比。原生重启前确认当前 Thread 无 pending/running Run、next/tasks 为空；保留 Rhino 测试对象、工程软件进程和所有未决证据。该问题及剩余生命周期验收通过前，本任务保持未完成。

**最新实机增量（2026-10-17，Native13；T33 仍开放）：** ReadyV2 候选 Bridge 已在精确 Rhino 构建中加载，同一原生进程在 Host 正常重启后重连。真实 `get_document_summary` 返回默认图层、0 对象；旧逻辑 Run 等待创建测试图层时关闭插件，新 Thread 没有工具调用，批准旧 Run 后实际创建 `T33_APPROVE_20261017_N13`，后续真实 MCP 读回及 Rhino 原生图层面板均确认图层 ID `976a2b51-533b-4ed3-b55a-bc6f1dbad24b`，默认图层保留。新 Thread 的无调用尚不能独立证明其冻结 catalog 排除插件。另一个 pending task 经既有 EndTask 和同 request ID 的继续操作结清，官方 checkpoint 的 next/tasks 为空，保留“未执行”回执，原生文档没有两个 END 测试图层。同 Thread 下一次写入曾被 `ACTION_UNNORMALIZABLE` 拒绝而零派发；确定性双 Run 测试通过，但原生根因尚待安全类别诊断确认。结束后的只读新 Run 遇模型 API 连接错误，UI 还出现旧审批投影，均不计验收通过。几何、全部能力及完整生命周期保持开放，未完成本任务或提交。

**最新自动验证：** 前端全量 94 suites／556 tests、插件页面 E2E 12 项通过；全量 lint 0 错误／4 个已有警告。权限诊断缺日志的 2 项 RED 已转 GREEN，联合真实 MCP／官方 graph 定向 33 项通过；不记录原始工具参数或密钥。全量 format 仍有 225 个文件未通过，未格式化无关文件；当前 Agent 全量结果另按实际完成输出记录，不以旧全量替代最终改动验证。

**实施中记录（2026-10-17，未验收）：** 候选经原生 UI 安装默认开启、无 secret 引导；工具预览 70 项。旧 Bridge 无本轮安装 journal，Host 正确拒绝接管；按既有用户授权，经官方 Yak 移除旧 `rhino-mcp-bridge 0.1.2` 后，从新增通用“重试激活”入口调用既有 `retry_plugin`，Host 完成候选原生安装、journal committed。正常启动精确 Rhino `8.26.25349.19001` 后 Bridge 已加载，Host 读回 installed／MCP ready／engineering ready／connected。独立 Dlubal-plugin 的加载错误保留并单列，不改其源码或安装。通用入口先红后绿，详情 37 项、插件回归 152 项及 typecheck 通过；前端全量 94 suites／554 tests 通过。实际几何、审批和完整生命周期尚待，不勾选 T33。该修复涉及现有 `M/apps/desktop/src/components/plugins/{plugins/plugin-detail.tsx,__tests__/plugin-detail.test.tsx}`，复用 shared run／typed client，无新协议或 Store。

**重连缺陷（同日，未验收）：** 后续 Host 重启时安装 generation 大于零而旧 Provider owner 已不存在；现有 Bridge 认证没有旧回调结束的证明，Agent 正确拒绝 unknown／sequence 0 准入。当前在原 `P/plugins/rhino/native/BridgeController.cs` 的 executor 内补排队撤销与真实 callback 返回屏障，新增 `P/plugins/rhino/native/tests/NativeDispatchLifetimeTests.cs`；不引入任务运行时或退出 Run 恢复。屏障不能把未知结果改为成功，也不能证明脚本／泛命令／Grasshopper 后继任务结束。定向红绿覆盖取消先后、旧 session 迟到调用、scheduler 异常及固定空间摘要；子智能体原生 56 项通过，根复跑则遇到与发行构建共用 native 输出而生成 BuildID 不同的 1 项失败，尚未将其追认为通过。必须串行完成构建身份复核及 Host 状态证据接线，再做实机重连与几何验收；不清状态、伪造 idle 或重装绕过门禁。

**后续确定性验证（2026-10-17，T33 仍开放）：** 结束获授权的旧 OpenDesign 测试进程、保留 RFEM／Rhino 后，固定管道释放，native 全套实际通过 79 项、0 失败／0 跳过，net48／net8.0 同次构建，未修改前述失败断言。ReadyV2 的 prior-session evidence 仅经已认证私有 Bridge 进入现有 ColdResourceObservation；默认保守，仅 8 个经审计的闭合 handler 可证明旧插件 callback 已结束，脚本／泛命令／Grasshopper 的 unknown 不自动清除。Host 旧 generation 的精确资源观察与断连撤回定向测试通过（native 相关 24 passed／6 ignored），不将 callback 结束当成工程成功或第三方后继效果的证明。契约由 Host typed source 导出并经既有 P importer 逐字节复制；Schema 与 runtime 的消息类型／摘要约束差异已先红后修正，当前在完整 Host 回归核实。新 Bridge 尚未装入运行中的 Rhino，实机重连／几何及发布授权保持开放。

**Command cwd:** `包live脚本=P/plugins/rhino/provider；native=P/plugins/rhino；真实UI=M/apps/desktop；隔离Rhino测试文档`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T31；用户已具备真实Rhino8.26.25349.19001；实施核实际身份，正常启动测试Rhino并用新建未保存测试document记录本轮对象。2026-10-16用户授权本机开发环境直接测试，不要求独立Windows会话；不程序化强制关闭或重启Rhino。

**Files:**

- Modify `M/apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md`
- Create `P/plugins/rhino/provider/tests/live/test_unified_rhino_contract.py`（目标）
- Create `P/plugins/rhino/provider/scripts/run-live-contract.ps1`（目标）
- Modify `P/plugins/rhino/provider/tests/fixtures/expected_mcp_catalog.json`（目标T30复制；仅真实声明变化时更新并绑定风险）
- Repair `P/plugins/rhino/native/Functions/{GetCommands.cs,GetSelectedObjectsInfo.cs,Perception.cs}` 与既有 `native/tests/NativeDispatchLifetimeTests.cs`：仅按实际同步调用链扩充闭合分类，按几何类型报告指标；新增候选必须正常安装并在真实软件读回，不以编译替代。
- Repair `P/plugins/rhino/native/Functions/{UndoRedo.cs,_utils.cs}`，扩充 `native/tests/UndoPerceptionTests.cs`、新增 `native/tests/UndoRedoStepTests.cs`：复现并校验应用 Undo／Redo 及失败回滚的逆向记录收尾；只使用公开 SDK，拒绝外来序号／方向和未证实收尾，不清空历史。独立内存 SDK 证据与真实 UI／MCP 验收分别记录。
- Repair `P/plugins/rhino/provider/scripts/build_release.py`、扩充 `provider/tests/acceptance/test_plugin_root.py`：候选文件名及 SBOM 从已验证根身份派生；同步并校验根、Provider、双目标 Assembly／Yak 的派生版本及发行输入，不更新第三方依赖或正式 Stable 视图。

**官方接点／Interfaces:** 实际 MCP／native Bridge 调用经当前 Tauri Host 管理的插件、正常启动的 Rhino 和既有 Agent／UI Run 完成；Provider 的 native context、Bridge token 和 generation bearer 不导出给脚本。`run-live-contract.ps1 -ArtifactRoot $verifiedRhinoArtifactRoot -EvidencePath $verifiedRhinoNativeEvidencePath` 只编排已验证制品与该原生会话的安全取证校验，不另起未经 Host 授权的 Provider。新 test 按真实 MCP 声明与实际调用、几何/对象/layer 读回核验后条件，不 fake Bridge；只校验取证文件通过不能单独证明实机通过。Guid/ABI/capability/两TFM/software验证保持。

- [x] **Step 1：准备无Rhino环境／有Rhino未启动／已启动旧Bridge的三条真实生命周期清单。** 先包安装/preview，后兼容软件→Yak本地安装→用户正常启动/重启→真实连接；每tool执行或明确限制，70/4/2发现不是70项工程功能通过。

```python
assert actual_software_build == "8.26.25349.19001"
assert installed_before_rhino and native_loaded_only_after_normal_start
assert actual_geometry_readback_matches_write and unknown_write_not_replayed
```

- [x] **Step 2：T30 native dotnet/Provider full checks、T31全链先绿灯。** 精确构建缺失则live未执行；版本或旧response/capability不匹配不得据历史新版发布推断已修复。
- [x] **Step 3：先从真实 UI／Agent Run 调用 installed MCP，取证读写 geometry/layer/attributes/resources/prompts；再 Run（P/rhino/provider）** `pwsh -NoProfile -File scripts/run-live-contract.ps1 -ArtifactRoot $verifiedRhinoArtifactRoot -EvidencePath $verifiedRhinoNativeEvidencePath`。`ArtifactRoot` 本身不提供真实 Host 会话的认证能力，不能复制 FakeBridge 的测试 token 作为实机入口。危险泛命令先验证默认禁用，确需受控测试时审批且仅测试 doc。
- [x] **Step 4：验证对象ID/几何/计数/属性真实readback、批准/拒绝/Stop、副作用unknown不重放、更新待重启与uninstall磁盘/loaded分离。** NativeYakuninstall后下次用户正常启动生效；只删自有components与测试doc对象，用户应用/文件/独立包不删除。
- [x] **Step 5：出口／失败：** 每项支持范围有实证，失败包不Stable、不删旧源；unsafe/软件暂忙显式限制，不能修改fixtureexpected来覆盖实机错误。

**T33 后续实测（2026-10-17，仍开放）：** ReadyV2 候选已正常安装并载入精确 Rhino 构建；同一 Rhino 进程在 Host 重启后实际重连。Native11 真实只读、拒绝写零效果、暂停时关闭和 busy 卸载保护取得部分证据。批准恢复随后在 Graph Factory 因 leaseExpired 失败，未分发工程写；EndTask 又返回审批冲突，两个缺陷均不计通过。沿原 owner 修复 Host snapshot 的丢失 ACK：同一路径 Host-only POST 核验精确提交回执，负回执原子拒绝迟到旧 PUT，重新采样后才发更高 revision；不重放工程动作、不续旧观察、不增加运行时。新增 `M/apps/backend/agent-server/{app/control_api/plugin_runtime.py,tests/agent/test_plugin_maintenance_projection.py,scripts/export_plugin_runtime_openapi.py,schema/plugin-runtime.openapi.json}` 与原 Host manager/client 的接线及测试归本次定向修复。定向211项及 Rust HTTP 三分支通过、Clippy通过；新 Native12 已启动，最终实机与最新全套回归尚待。T32／T33 未完成，不进行完成提交／推送。

**本轮继续取证（仍未完成）：** Native12 两插件实际 attached、leaseActive；RFEM 经已保存 Credential Manager Key 的一次显式只读认证返回 Connected，最终 UI 工程连接 ready，不把保存凭据当作验证。Rhino 同一原生进程重连成功。针对审批恢复在 Graph Factory 执行前失败后的 EndTask 冲突，沿既有协调器绑定官方 Content-Location 物理 Run，仅在 error／quiescent／精确 checkpoint 和 attempt 证据成立时安全结束；保留 completed sibling、未知结果及 Respond 防重放。官方 Server 的单动作与 completed sibling 两种 factory-error 验证通过；审批 focused 77 项、相关 UI 54 项通过。旧意图结束后下一任务的绑定和旧 claim 清理已有回归；不增加任务运行时。Native13 已正常启动接着进行真实读写／审批后条件；最新完整回归、T32／T33 剩余验收仍开放，尚无完成 Commit/Push。

**2026-10-18 后续定向验证（未完成 T33）：** Native20 对 Native19 原 Thread 的实际 state/history 读回为46消息、原 checkpoint `1f1cab7f-8248-6d1a-80e2-29ae66e68d68`、next/tasks 空，未重建历史。Native19 正常关窗最终 exit0，但 Agent graceful shutdown 超时，不能记为优雅退出通过。应用侧同序号观察撤回冲突经6 RED 复现，registry 最小修复只允许降为 `unverifiable`、不延长原期限；同序或倒退序号恢复 idle 仍拒绝，更高 Provider 序号才可恢复。维护竞争144项、Host 样本老化1项及续租分类3项通过；新一轮完整 Agent 回归与原生发布复验仍在进行，未据此勾选任务、释放工程未知保护或推送完成 Commit。

### Task 34 / T34：A/B/C、配置资源、离线与失败的联合native验收

**2026-10-20 验收范围（T34分层验收完成，T32／T33已按各自范围提交并推送）：** Native44 实测 A 沿原 logical scope／资源在普通配置 revision2、权限 revision4和关闭插件后审批恢复；跨 Thread B 与同 Thread 下一消息 C 均无 Rhino 调用。Rhino 无非空普通配置字段，该深冻结仍由官方 Server fixture 证明。Native46 待审批卸载准确返回 pluginBusy；正常“结束任务”给同一调用“未执行”回执，独立 BOX／8图层未变，之后卸载成功。原 D 的 unknown、所有会话及工程证据保留，不重放、不以模型未变判其已结算。125%／150%原生 DPR、详情／连接弹窗可见性已检查并恢复100%；原生完整组合仍按 A01–A24 映射继续。

**已验证的应用修正与范围：** 上一消息终态 checkpoint 误取消新审批订阅、独立插件冷维护拒绝传播、重装时误绑定旧 connector/gen 的冷观察均已有先失败后通过回归。Native48 经现有“继续本次安装”使原 e635 安装操作成功；同一 Host／Agent 内正常卸载26b、同版本0.1.14重装465亦成功，未另建安装运行时或清理安全状态。Agent1273完整1295通过／52跳过（真实 disposable Business API owner 启用），Desktop1293为94套600通过、plugin浏览器1296为12通过，类型／构建／定向格式检查通过；lint0错误／4已有警告，完整格式检查223无关文件未通过并保留。Rust1297完整513通过／27忽略，Clippy1300通过；这些 Rust 结果早于下一段的新修正，不能代替其复验。测试持久化复制屏障修正只针对 disposable fixture，保留恢复断言，未新增依赖修补或清理真实数据。

**重连修正的最新实证：** Native48 同一 ResourceRef 的重复 generation 观测被 Agent 正确拒绝；生产控制 fixture1313先复现，Host仅修正投影并保留全部本地终止证明，1319重复重连／后续配置换代／卸载通过，1320证明旧 idle 不覆盖当前 unknown。最终 Rust1322为515通过／27忽略、Clippy1330通过。Native49同一 Host／Agent 内，正常 Rhino 重连使 Host144已连接→145撤回→147重新已连接，配置／资源仍为2，无422；正常聊天 H 只调用两次真实只读工具，各成功一次，独立确认1BOX／8图层／体积约24000／面积5200，终态 state/history 同一 checkpoint、6消息、next/tasks 空。原生拼音 ni 候选及 Enter 组合提交已实测，仅留草稿、不发送，之后清除本轮草稿；模型摘要未变。日志中的一次缓存载入警告保留，实际终态历史不为空，未据此新增依赖修补或删除数据。

**015候选与最新联合实证：** Provider Schema 唯一来源补充人类可读标题，实际配置弹窗现为“配置 Rhino”、无API Key输入。正常Host更新015／序列14的原操作c026c618成功；38,068,811字节 ZIP SHA-256 `537d396010739e466fc314ba5499fe42c53d69cccc6d1dcea2c2d8d6d5f3c8cc`，工程实现和70项预览与014相同。Native50等待激活日志仍作为限制保留；Native52正常Host启动认证Bridge6并连接，聊天I的两次真实只读调用成功，原BOX／8图层／几何保持；官方终态checkpoint、6消息及空活动引用读回。此后同一Host／Agent内正常Rhino重启，Bridge7重新认证、Host158→159→161撤回并恢复，配置／资源仍为2，无422。P提交79b2225及Actions39332444999四项成功；Provider482通过／20跳过、native122通过、根工具81通过，Ruff／mypy通过。临时诊断代码已精确移除，不增加兼容层；最终定向回归1368为161通过／2跳过／1项既有beta警告，221.19秒；保留两项真实API owner opt-in跳过，完整1273中对应两项已实际启用并通过。证据核对通过：两调用精确身份及原始几何结果、重连结算、不可变制品／模型摘要、41项受保护基线。最新候选全部故障／凭据组合与另一台无软件机器未实测，按确定性接口、历史实机和当前原生分层记录；T35／T36仍开放，不提前发布Stable或删除未结证据。

**Native23 最新增量（2026-10-18，T32／T33仍开放）：** Rhino0.1.3／序列2已正常加载，实机混合审批按原调用身份执行属性修改、拒绝图层创建；暂停期间关闭插件并禁用属性工具，原任务仍沿冻结配置完成，跨Thread新任务无Rhino调用，之后引用释放。独立只读任务确认属性／图层后条件、拒绝图层不存在及原BOX几何不变。完整模型工具请求未单独导出，普通非敏感配置修改的完整原生组合仍未据此宣称通过。Provider458通过1跳过；native80通过，固定生产管道1项未执行。原操作卸载仍失败且保留Prepared journal／原ID，应用层会话收尾发布和Store观察CAS问题正在修复及实机复验；未勾选完成，不进行完成Commit／Push。27个无引用旧编译目录已删除，唯一当前候选和未结工程／安装证据保留。详见当前Rhino原生清单及本计划ledger。

**2026-10-18 最新增量（T32／T33仍开放）：** Agent 完整回归1278项通过、54项跳过；保守同序撤回的当前定向144项通过。Native21 实际 Rhino 新只读任务回读原 BOX／图层及几何后条件；Native22 重启后官方 state/history 保留同一终态 checkpoint、51消息、next/tasks 空。Rhino0.1.3／发行序列2候选通过 Provider445项（1跳过）与 native身份／生命周期定向31项，正常 Host 更新已提交包与原生安装记录，最终 reconciliation 返回 resourceUnverifiable／attachmentRejected，更新操作为 failed，不能算生命周期通过。新版正常加载和更新结算仍待实测；保留唯一候选与失败证据。完整 native 固定管道测试与真实 Host 冲突仍须在正确条件下复验，不将定向绿灯替代全套或真实工程验收。T32／T33不勾选完成，不进行完成 Commit／Push；不改变既定 DAG、安全门或 Stable 最后确认。

**T32／T33 最新实证与剩余限制（2026-10-17，非完成）：** Native14 的 CAS 拒绝、`apiAccessRestricted` 与模型 TLS 失败保留为历史失败证据，不再据此推定当前 Key 无效或额度耗尽。Native15 保持同一 Key 与 Clash TUN 开启，显式只读 SDK 验证成功；未修改全局代理或路由。冻结 RFEM 候选 ZIP `4c6bb2e5…` 的真实8工具契约驱动退出0，精确构建 `6.14.0013.249` 下完成独立测试模型写入、计算、完整属性回读及结果读取（节点2/LC901 `u_z=-0.199835404753685 m`）；四个原操作ID均成功结算，测试模型不保存关闭。该路径不替代原生 UI／HITL 联合验收。Rhino 精确构建下实际批准创建一个 POINT，独立对象／文档回读确认 ID、`[12,34,56]`、颜色`[25,100,180]`和对象数1，终态 next/tasks 空。旧审批事件被 SDK 重放的呈现缺陷沿官方 checkpoint 读取与公开 runtime reload 修复：静止、无草稿及当前绑定门槛，不重放 Respond、不建审批 Store；定向63项、前端94套574项、审批浏览器10项及独立生产 EndTask 浏览器1项与类型检查通过。干净加载后 N15E 同 Thread 新只读任务已在原生界面正常呈现、无旧审批卡片，权威 next/tasks 空。RFEM 原生连接验证亦已成功；拒绝写入后的状态查询复现 MCP isError 语义缺陷，源代码修复及211项 Provider 回归已通过，新候选仍待替换及原生写入复验。详见两份当前 native checklist；T32／T33 的其余生命周期、原生审批与依赖它们的联合验收仍开放，不勾选完成或进行完成 Commit／Push。

**Command cwd:** `Agent=M/apps/backend/agent-server；Desktop=M/apps/desktop；两Provider各自己的P/project；只隔离测试数据`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T32/T33（可在各自测试机分批）；真实Tauri/Provider与官方Runtime，不添加退出Run恢复测试。

**Files:**

- Modify `M/apps/desktop/tests/e2e/{dlubal-rfem-plugin-tauri-checklist.md,rhino-plugin-tauri-checklist.md}`
- Modify `M/apps/backend/agent-server/tests/integration/{test_plugin_logical_scope.py,test_plugin_maintenance_race.py,test_plugin_task_end.py}`（T19/T20/T22计划新增）
- Modify `M/apps/desktop/tests/e2e/plugin-management.spec.ts`

**官方接点／Interfaces:** 复用T01/T02case顺序，live打真实工具／Bridge；测试只能故障注入自有Provider/安装worker／受控transport，不杀用户软件或修改日常Agent。结果证据包含logicalID/configrevision/artifact/Thread/claim与操作次数，不泄漏路径/token。

- [x] **Step 1：按SpecA01–A24写验收勾选映射。** 必含同Thread新消息、HITL改普通配置/权限、并发Thread关闭、调用间隙busy、pendingR2不早杀R1、结束待审批再卸载、背景返回running仍busy；包含A04/A06/A11/A21的新凭据子场景、一次弹窗与Rhino不弹、HITL/busy更换/删除零副作用，secret迟到验证不改变当前revision。

```python
assert a_revision == resumed_a_revision and b_revision == saved_latest_revision
assert old_thread_keeps_rhino and new_thread_has_no_disabled_rhino
assert paused_or_background_execution_blocks_uninstall
```

- [x] **Step 2：对应deterministic tests和T28浏览器先PASS。** live不具备软件或当前owner不能核结算时标未执行／待核实，不自动放资源。
- [x] **Step 3：真实场景执行（真实A/B/C、审批结束、安装／重装及重连；故障／无软件等剩余组合的fixture和未执行边界见上文）：** A保持旧revision，B用最新；B关闭无能力、A仍可用；parallel结束不再dispatch；providercrash同发行可重建且旧action不重发；离线坏市场保留已验cache/已安装；无软件先装→激活；资产commit/Yak失败observed修复。只验当前运行和安装事务，不验桌面退出后继续Run。
- [x] **Step 4：native100/125/150%缩放、light/dark、中文IME、Dialog焦点、“保存并验证连接”/“稍后设置”/后续更换与删除、密钥清理、busy会话导航与真实错误持续状态核查。** 记录真正通过与mock/native/live层次，已知撤销/损坏文件不能靠cache绕过。
- [x] **Step 5：出口／失败（本任务运行出口成立；G01正式发行及G06旧链退役仍由T35／T36闭合）：** Spec本期六Gate闭合或明确未支持范围；unknown写次数受控、无静默重放，owned测试资源结算读回。任何核心A/B/C失败则不切Stable/删旧代码，不重复整个测试直到有新改动／未解疑点。

**T34完成口径：** 当前真实工程、Run A/B/C、pending结束及资源保护已按上述证据验收，确定性测试没有被表述为未执行组合的原生结果；无软件机器、所有后台未知／凭据组合及最新候选全部故障注入不新增通过主张。生产签名／正式资产／Stable及相关旧链删除仍未完成，不纳入T34完成结论。清理仅移除本轮临时诊断代码；没有新增兼容层、数据清空或开发产物空间回收。

### Task 35 / T35：正式发行候选、签名资产／Actions验收与Stable最后确认

**2026-10-20 签名轮换与Breaking Refactor：** 用户确认原私钥不可用并授权分别生成两把独立Ed25519密钥。现仅使用 `rfem-publisher-v1`／`rhino-publisher-v1`、既有 `plugin-signing` Environment下的 `RFEM_PUBLISHER_V1_KEY_B64`／`RHINO_PUBLISHER_V1_KEY_B64`；Environment仍只有main部署分支规则，未更改规则。私钥在owner-only临时目录生成，经匿名stdin交给gh secret set，临时私钥已删除；无私钥值进入参数、日志、仓库或聊天。Host当前保护公钥策略SHA256为 `2e076c33ff6eb657748626c5fcea84f9d2e7b0bf6b5d68b851864d72bf6982ee`，P仅通过owner导入器取得原字节和摘要；不存在第二信任权威。旧RFEM ID／Rhino旧公钥、previousPublicKeys解析、签名旧ID fallback与兼容成功测试均已退役；原签名负例只用于验证拒绝，不构成兼容策略。

**正常卸载与清理：** 当前验收安装RFEM0.1.1与Rhino0.1.15分别通过现有 `uninstall_plugin_generic` 的 `34c0ee80-bab2-4db9-83b5-5b7155f3e66f`／`c2565f22-68c1-43aa-9860-30a6083bc8bc` 完成，operation succeeded/completed、journal uninstalled且维护settlement ACK存在。此前revisionConflict／pluginBusy未伪称成功，未绕过门。Rhino只正常关闭已保存71KB测试文档释放DLL；Yak list已无rhino-mcp-bridge，未强杀RFEM／Rhino或关闭TUN。默认目录的两条旧V1登记及两个停用验收profile属于无活动进程的旧残留，安装journal全部complete／aborted／uninstalled、operation全终态，实际原生组件已由当前Host移除后，离线逐项清理其旧登记／包／缓存；不假称这些孤立登记又执行了一次工程操作。共111个经路径／reparse／占用检查的旧目标已核实不存在，删除前大小合计4,586,349,546字节（4.271GiB）。保留工程模型、会话、Provider执行数据库、Credential Manager、两份当前候选及签名、两份T35卸载结算journal和必要失败证据；未删除其他来源的rhinomcp0.4.1.1。旧bundled catalog已无发行条目，不作为正式Stable来源。批量清理曾被自动审批拒绝；改为只读清单及具体路径逐项操作，实际删除结果均重新核对。

**签名工作流与证据边界：** main guard＋Environment＋串行签名窗口；默认／build token仍contents:read，GitHub draft只对push权限身份可见，因此仅signing job需要contents:write，token仅显式传给list/download GET步骤，checkout不持久化，工作流没有Release／tag／市场写操作。有写能力不等于获Stable发布许可。Secret仅签名step注入，入口移出环境并核对实际派生公钥，Provider子进程不继承Secret；tracked源码内出现真实私钥原字节／Base64／hex则拒签。真实密钥匹配Actions39389527609与移除fallback后的39392263660成功；两候选签名Actions39390100855／39390108909成功，仍绑定精确P57b787d输入与已核archive摘要。原ZIP和unsigned receipt未改，draft临时untagged URL不冒充正式地址；正式URL仍待最后批准发布后的匿名复核。Rust生产公钥对两原ZIP和真实签名收据验签已通过；公钥单一化、旧签名拒绝与兼容字段拒绝已先RED后GREEN，完整Rust单元257通过／21忽略、44个集成test binary共271通过／7忽略；新增实际市场候选opt-in后市场34通过／1忽略。fmt与clippy通过，当前两原ZIP生产验签再次1通过。默认无验收feature Host构建／冷启动完成：旧安装登记不存在、packages空；正式市场尚无批准snapshot，list_plugins如实catalogUnavailable且无旧catalog回退，不宣称市场可用。最新P CI及真实隔离市场签名继续验证，不据局部通过提前声称T35整体完成。原生与工程替代证据仍见T32–T34，后续Stable候选视图／市场签名准备及最后发布审批不被省略。

**T35 首次市场候选（2026-10-20）：** P `b53f9f3cda654075d8041c7052bcaeb1fe72592b` 的完整 Actions `39404033704` 四个 job 均成功；同源隔离市场签名 Actions `39404296119` 成功。两份既有 draft 均保持 draft=true、target为该SHA，签名receipt资产已验证；正式market仍空，无published或正式snapshot。隔离artifact包含11份静态文件＋两市场文件＋review，共14份，逐文件与两份原始ZIP比对一致；市场sequence1，market摘要 `b7ace5924034b15387f0d8fb8a847e83b357369221fc007243a481382b28c8ba`，snapshot摘要 `89fb191ac24c86632b7516eba87a4fada2776e0298f54ed55af675de630dc848`。真实artifact已通过当前Host生产公钥的完整MarketplaceClient验签／视图／cache验证；不等于已完成公开下载或正式市场安装。

**本轮实际修复与限制：** 首次真实市场签名失败，公开输入复现RFEM已签名README引用ORIGIN.md却被静态投影遗漏；新增回归RED→31生成测试通过，仅保留原制品根级Markdown。Host对应规则也先确定性RED，再与完整远端签名artifact联验通过；运行目录／二进制／篡改负例仍拒绝。一次draft元数据PATCH网络EOF后先读回，发现Rhino仍为旧target；早启动的签名重试被exact-commit门拒绝于Secret前；重新核实两draft一致后才成功。失败证据保留，不改原ZIP／工程实现／签名策略。最终Host全部44个集成binary为272通过／8忽略，市场35通过／1忽略、真实市场候选显式1通过，fmt与clippy通过；257个单元通过属于此前同轮完整回归，未在最后静态路径条件修改后重复。P完整CI根89通过，RFEM216通过／2跳过，Rhino485通过／17跳过、native122通过／0跳过，四job均成功；不是实机全量重跑。T35继续等待本候选最后Stable授权，T36未冒充完成。

**Command cwd:** `Git／gh／发行编排=P/；Host配置验证=M/apps/desktop/src-tauri；各Provider构建仍用各自P/project`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T31–T34、localP内容/制品全部审阅；远端在T06已创建，CI在T08开始验证；本任务核实际Release候选／签名／资产／Actions与完整真实验收报告，只在公开StableRelease／加入正式市场前等待用户最后确认。此前阶段不因此停建库／CI。

**Files:**

- Modify `P/.github/workflows/{verify.yml,release-plugin.yml}`（目标T08创建）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/trust.rs`、`M/apps/desktop/src-tauri/tests/plugin_catalog_trust.rs`、`M/apps/desktop/src-tauri/resources/plugins/publisher-trust.v1.json`、`M/apps/desktop/docs/tauri-engineering.md`（用户追加授权协调轮换；保护现有签名验证）
- Modify `M/apps/desktop/src-tauri/src/plugins/{manager.rs,dlubal_rfem/mod.rs}`、`M/apps/desktop/src-tauri/tests/fixtures/plugins/transactions.rs`（只改三个安全拒绝测试的独立fixture输入，保留安全断言；RFEM签名常量改为当前身份）
- Create `M/apps/desktop/src-tauri/tests/fixtures/plugins/{publisher-current.rfem.json,publisher-current.rhino.json,publisher-retired.receipts.json}`（当前真实公开签名及退役签名拒绝负例）；Delete `M/apps/backend/plugins/rhino/tests/fixtures/rhino_catalog_production_key_v1.json`（无调用者的旧正向生产根fixture）；Modify `M/apps/backend/plugins/docs/architecture.md`（明确当前根与历史证据边界）
- Modify `M/apps/desktop/src-tauri/tests/{plugin_contracts.rs,plugin_host_boundaries.rs,plugin_software_detection.rs,plugin_rhino_command_e2e.rs,plugin_download_network.rs,plugin_marketplace.rs}`、`M/apps/desktop/src-tauri/tests/fixtures/plugins/rfem_manifest_canonical.json`（旧catalog正向测试输入换为当前真实签名候选；保留安全断言；首个市场候选为显式外部证据测试）。
- Modify `P/AGENTS.md`、`P/tests/{test_artifact_binding.py,test_ci_contract.py}`（首次市场候选仅隔离输出；完整原ZIP／签名／静态视图／市场签名验证，不上传真实二进制）
- Modify `P/scripts/{publisher_signing.py,import_contracts.py}`、`P/tests/{test_publisher_signing.py,test_contract_import.py}`、`P/schemas/{host-publisher-policy.json,owner-contracts.json}`、`P/docs/releasing.md`（公钥单向导出、受控签名及验证）
- Modify `P/scripts/{generate_marketplace.py,sign_marketplace.py,generate_stable_view.py}`（目标T08创建）
- Modify `P/.agents/plugins/marketplace.json`（目标T08创建）
- Create `P/.agents/plugins/marketplace.snapshot.json`（目标，生成签名资料）
- Create `P/published/dlubal-rfem/`；`P/published/rhino/`（目标：批准制品生成的完整根／Skills及引用资源、configuration.schema.json/tool-preview.json/README；不是人工源码或runtime二进制目录）
- Modify `M/apps/desktop/src-tauri/src/plugins/host/marketplace.rs`（T10计划新增）
- Create `M/apps/desktop/src-tauri/resources/plugins/official-source.json`
- Modify `M/apps/desktop/src-tauri/resources/plugins/catalog.v1.json`（仅经验证seed/切换，旧更新出口T36删）

**官方接点／Interfaces:** GitHubActions/Releases/API与既有Ed25519信任；OfficialSourceV1来自**实际获批仓库身份**，签名批准plugin/source范围。Stable市场更新使用固定repo的main中完整published视图及两市场文件原子Git tree（官方discovery＋signedsnapshot），不要用混合插件tag仓库的releases/latest来猜市场最新asset。下载源区分批准的GitHub/raw origin和固定assetCDN，仍只一个来源。

- [x] **Step 1：准备具体审阅包。** localP源码/NOTICES/排除敏感扫描、两包确切版本/tag/构建hash/真实验收、signer公共身份与scope、市场序号/digest；没有新版本授权不复用旧immutabletag改bytes，不能填假值。

```python
assert anonymous_download_digest == signed_release_digest
assert configured_source == actually_approved_repository_source
assert stable_market_only_lists_anonymously_reverified_complete_releases
assert published_root_and_static_files_match_approved_artifact_inventory
assert unpublished_main_candidate_never_changes_stable_source_view
```

- [x] **Step 2：提交完整Stable候选与验收报告，等待最后确认。** 已确定XIAOYUGAN666/opendesign-plugins身份和建库/普通Commit/Push许可，不再申请。先运行实际verify/release candidate workflow（仅draft）、签名与安全检查、认证下载draft资产复验，并从实际已验制品预生成完整Stable视图与两market文件、签名视图inventory（全部只放忽略的候选输出，不提交正式published）；检查标准包相对资源闭合、无假mcp endpoint，native入口仍只在Windows安装资产内执行。报告视图逐文件hash、根与receipt一致、候选main不影响正式路径；批准后只公开这些字节；两软件及G01–G06逐项状态报告（G06退役子项待T36，不假称全部完成，不把它反向设成T35前置）；明确哪些公开下载检查只能在发布后完成。报告精确版本/tag、commit、签名身份、全部asset hash/length、拟市场sequence/digest及发布后验证方案。未确认前保持draft，不公开Stable，不把候选版本提交正式marketplace；CI环境批准只有在与用户本次具体候选确认绑定时才是发布许可。
- [x] **Step 3：取得候选最终确认后，公开同一StableRelease并核匿名资产，再提交正式市场。** 使用T06已创建远端、既有团队批准signer和candidate assets；不重复创建仓库、不重新生成不同bytes覆盖获批hash。匿名HTTPS复验通过后，核对预生成marketplace候选仍绑定同一制品根/receipt/有效签名，公开同一published视图及两市场文件、在P/main单commit正常Push；main上其他候选源码不自动进入Stable。M保护source只固定已批准仓库和正式main市场，tag只标独立发行、不新增开发分支。公开资产复验失败则不更新市场并报告真实状态，不伪称已回滚公开Release。
- [x] **Step 4：Run localP生成/签名/完整archive verifier；实际同一main提交下视图/market/snapshot读取与来源绑定、匿名HTTPS安装、独立更新、市场离线cache和Roottrust验证PASS；再修改开发根为未发布候选的隔离生成fixture，正式路径/内容保持已批准Stable，不能在正式发布中改动批准制品。** 包版本互相独立，signer变更沿已有受信链／必要宿主升级，不接受目录自带的新根。
- [x] **Step 5：出口／失败：** 目录最后发布，失败保留旧可信快照；report明确远程操作实际结果。早期建库／CI与Stable发布结果分别报告；用户最后确认未到则本任务停在已验证draft候选、T36相关旧链退役等待实际替代证据。旧远程repos仅退出正常更新来源，归档/删除需另行具体授权，本任务不删除历史Releases。

**T35 正式发布进展（2026-10-20）：** 用户已明确批准 RFEM 0.1.1、Rhino 0.1.15、市场序号 1。原 draft 原字节公开为 Stable，两个 tag 均固定 `b53f9f3cda654075d8041c7052bcaeb1fe72592b`，未重建或替换资产。匿名 GET 两 ZIP／收据、当前生产 Host downloader、Ed25519 验签及完整制品／metadata 复验全部通过。13 个已批准视图／市场文件原字节以 P `af517f7007d40622f40f2338194ed1a43b10cd1a` 单一 Git tree 发布，四项实际 CI 成功；真实生产 Host 同 commit 市场刷新、两个版本及离线缓存重开通过。市场摘要 `b7ace5924034b15387f0d8fb8a847e83b357369221fc007243a481382b28c8ba`，签名快照摘要 `89fb191ac24c86632b7516eba87a4fada2776e0298f54ed55af675de630dc848`。五步验收已完成；正常 Host 安装及最终回归证据与检查限制如下。T36 旧实现退役仍单独开放。

正式默认 Host 安装复验暴露 AppData 重定向造成的物理根不一致，严格删除边界正确拒绝操作。T35 定向修复将唯一存储根绑定到已取得的独占锁文件实际句柄；不放宽路径、签名、维护或防重放检查。完整制品的原卸载在当前 Agent 重新授权后完成；新签名 Rhino 0.1.15 正常下载／安装／原生处理并结算成功，Rhino 未运行时如实等待激活。RFEM 两次下载中断如实保留失败记录，未接受残缺包；后续复验继续使用同一正式 URL 及普通 Host 流程。旧 native journal 的缺漏已由正常卸载清除，不以手工删除活动事务解决。

RFEM 后续正式安装 `d35206a6-16f8-450a-82ee-fc08a1c72853` 已完成：默认开启、缺少 Key、不开放工程调用，真实首次密码框为空，选择“稍后设置”后安装保留。真实 Agent 返回 RFEM 8／Rhino 70 项预览、活动引用均为空。安装登记先于 Agent 声明发布时，详情曾保留一次失败的元数据提示；`plugin-detail.tsx` 沿原 operation ID／状态变化重新读取失败元数据，未增加 timer／Store 或重放安装。对应 `plugin-detail.test.tsx` 先红后绿，相关 60 项与 Desktop 完整 94 套／602 项通过，生产静态构建通过。最终修复后完整 Rust 529 通过／31 忽略，Clippy 全 targets、fmt、类型、scoped ESLint／Prettier、根文档检查通过；94 套／602 项 Jest 与静态构建通过。完整浏览器初跑 58 通过／1 专用 fixture 跳过／1 旧 Rhino helper 失败；helper 迁为当前通用安装和 package-v2 契约后 focused 4 项与完整重跑的全部插件／Composer 用例通过。完整重跑仍为 58 通过／1 跳过／1 无关任务列表历史定位失败；隔离重复首轮通过，后两轮因共享 fixture 同名历史严格定位失败，未修改断言、清空数据或改写 Workspace owner。全量格式检查仍有 223 个既有文件失败；文档 checker 自测 fixture 缺少三个既有必需 ADR，归 T36 文档退役接线时修正。上述限制不记为全仓通过。

独立安全审查发现 RemovingAssets 的完整包校验会阻断原维护授权下的部分删除续作，新增 README 缺失用例亲见 RED 后修复：仅实际原生 Store 投影归一化和重新获权要求完整签名制品，原 Store 精确不变时保留原授权并验证所有剩余资产。定向 1 项及上述最终完整 Rust 通过；复审无剩余 Important／Critical。旧失败日志、原卸载 ID 与结算证据保留。清理仅移除已校验原候选存在的两份重复匿名 ZIP，文件字节合计 209,862,048（200.14 MiB），未删除当前候选、凭据或会话。43 个受保护工作区文件哈希未变。

### Task 36 / T36：替代验证后退役旧源码／固定注册与长期文档

**开发期提前清理（2026-10-19，不代表T36完成）：** 引用检查确认四个旧专属UI叶子已无调用者，通用详情／配置界面已接线并有真实安装与配置证据；已删除下列原Remove列表中的RFEM／Rhino四文件。删除后完整Desktop94套595通过、typecheck通过；未修改Provider、安全门、审批或独立Skills。其余旧源码、发行链和文档仍按各自替代证据逐项处理，T36最终核查保持开放。

**Command cwd:** `M根文档；Desktop=M/apps/desktop；Tauri=M/apps/desktop/src-tauri；Agent=M/apps/backend/agent-server；P两个Provider各project及P/plugins/rhino native根`。本任务未另标cwd的命令用此位置；多owner命令分别运行。

**目标／依赖：** T31–T35全部相关替代证据（T35正式Stable最后确认／公开复验未完成则保留相关旧链，不假称完整迁移完成）；先核旧未结执行／审批／nativejournal，后删已替代实现。

**Files:**

- Retire 整个 `M/apps/backend/plugins/`（用户追加明确授权）：已迁往 P 的 Provider/native/contracts/build/test 源码、过期构建产物及旧说明；准确副本与替代路径须有验证证据，不保留空目录或旧开发入口。
- Create `M/docs/architecture/plugin-delivery.md`，承接有效的 owner／契约发行边界；更新根规则、文档地图和文档检查入口，不重建已退役的 `M/apps/backend/plugins/`。
- 已提前移除 `M/apps/desktop/src/components/plugins/plugins/{dlubal-rfem/detail.tsx,dlubal-rfem/credential-panel.tsx,rhino/detail.tsx,rhino/connection-panel.tsx}`（T36只复核无残留引用）
- Modify `M/apps/desktop/src-tauri/src/plugins/{manager.rs,commands.rs,operation.rs,presentation.rs}`（清固定名单/专属产品编排与旧控制，保留安全adapter）
- Create `M/apps/backend/agent-server/tests/settings/test_plugin_retirement.py`（源码／固定注册／旧凭据 facade 的退役守卫）；Modify `M/apps/backend/agent-server/tests/agent/test_plugin_discovery.py`，Create `M/apps/backend/agent-server/tests/fixtures/approved-plugin-tool-names.json`（保留已批准 Stable 的 8／70 工具别名断言，消除主仓库 Provider 源码测试依赖）
- Modify `M/apps/desktop/src-tauri/tests/plugin_manager.rs`（第三稳定名字的真实通用接入）
- Modify `M/.github/workflows/build-rhino-plugin.yml`、`M/apps/backend/agent-server/tests/settings/test_plugin_consumer_workflow.py`（CI必须引用真实存在的当前Host测试目标，独立P checkout固定到已验证的最终契约提交）
- Generate `P/schemas/host-contract.v3.schema.json`、`P/schemas/owner-contracts.json`（既有import_contracts导入M权威原字节，其他六输入摘要保持不变）；Modify `P/tests/test_contract_import.py`（禁止退役previous/fixed facade再次进入消费端）
- Modify `M/apps/desktop/src/components/plugins/__tests__/{plugin-detail.test.tsx,rhino-detail.test.tsx}`（替换旧入口断言，保留安全与回归case）
- Modify `M/docs/{status.md,development/setup.md,development/testing.md,architecture/overview.md,architecture/target-architecture.md,CHANGELOG.md,README.md}`
- Modify `M/apps/desktop/docs/architecture.md`；`M/apps/backend/agent-server/docs/architecture.md`（只编辑本任务区域并保护dirty改动）
- Modify `P/docs/releasing.md`、`P/plugins/dlubal-rfem/README.md`、`P/plugins/dlubal-rfem/provider/README.md`、`P/plugins/rhino/README.md`、`P/plugins/rhino/provider/README.md`（目标，来自T06/T29/T30）

**官方接点／Interfaces:** 没有新增运行API。删除前referencegraph/rg确认：M无Provider跨import/源码路径依赖、P不导入Mruntime；Native Windows软件检测/Yak/pipe/JobObject、Host trust/secret/installationjournal、Agent approval/claim/Skills/唯一Runtime全部仍被保留。当前RFEM-timber独立Skill与对应验证不按内容相同删除。

- [x] **Step 1：写 test_main_repo_has_no_provider_source_dependency、test_core_has_no_plugin_name_registration，并将固定leaf回归case迁成genericcase。** 未结oldexecution/unknown/审批先由现有owner结束并核实，用户数据/Thread/checkpoints/独立Skills不删；不能迁旧数据为新权威或删除未知证据。

```python
assert no_main_repo_provider_source_dependency
assert no_new_plugin_name_requires_core_registration
assert safety_and_independent_skill_regressions_pass
```

- [x] **Step 2：先运行T31源码不可见／T09第三名字／T32–T35替代证据。** 未通过相关软件不能删其旧树；旧Schema/currentdocumentation不一致先确认owner，而非批量format用户改动。
- [x] **Step 3：只删除已列且引用为零的旧源码/专属注册，更新最近长期文档与测试入口。** Windows递归删除前核实际绝对路径在已批准workspace内，用同一PowerShell LiteralPath处理；不删除apps/backend整体、用户安装数据、旧远程资源或运行进程。稳定长期决定若需ADR，按现有最大编号新增，不预占用户正在编辑编号，内容仅本期owner／singleformat与范围。
- [x] **Step 4：运行各owner要求的完整checks。** M/Desktop：check:plugin-contracts、check:skill-contracts、typecheck、pnpm test、lint、format:check、build、test:e2e；M/Tauri：cargo fmt --check、cargo clippy --all-targets -- -D warnings、cargo test、cargo check；M/Agent：uv run --frozen python -m pytest -q；P两个project各uv lock --check、fullpytest/Ruffformat/Ruffcheck/mypy、nativebuild/verifier；M根文档checker/selftests/diff-check和code修改后的graphify update .。环境/旧失败/skip逐项报告，不为“全绿”动无关模块。
- [x] **Step 5：整体review与停止。** SpecR01–R21（R19延后）/G01–G06/A01–A24有真实出口；新Provider源码只在P、单一市场、无固定名字新增分支，KB/child/Workspace业务无改。完成可审diff／验证后仅Commit本任务已验证hunks并核staged diff；P/main必要Push沿已定许可，无Force Push／历史改写／无关改动。PR不属本任务必要交付。不自动扩到生产部署、退出恢复或商业许可。

**T36 最终验收（2026-10-21）：** 整个旧 Provider 父目录已删除，P 为唯一源码 owner；保留通用 Host、必要原生适配、稳定凭据槽、安装／原生 journal、ExecutionGate、审批、防重放、Workspace owner 与独立 Skills。用户精确删除十份已核实无当前安全引用的 schema2 终结 UI 日志后，默认 Host 冷启动通过，API／Agent ready；现有安装 revision8 不变：RFEM0.1.1 已开启／missingSecret，Rhino0.1.15 已开启／activationPending。真实 Agent HTTP Bearer 接口返回工具预览8／70、活动引用均为空，RFEM详情及权限可见，无重复首次配置弹窗、工程调用或付费认证；测试 Host 随后正常关闭。启动同步完整性校验约3分钟，未省略检查。

完整回归：Agent1296通过／54跳过；Desktop94套602通过，类型、插件／Skills契约、lint（4既有warning）、生产构建通过；Rust499通过／31忽略，fmt、全targetClippy、check及Host构建通过；原生CM精确目标读写清理1通过。P根89通过，RFEM216通过／2跳过，Rhino482通过／20跳过，两个Provider锁/Ruff/mypy通过，Rhino原生122通过。文档checker及28个自测通过，graphify已更新。完整Playwright58通过／1跳过／1既有无关Todo历史定位失败；全仓格式220个既有文件失败，不修改无关模块或断言制造全绿。最后追加Agent退役与声明focused34通过。

独立最终审查无Critical／Minor，一项Important（外部删除凭据后缓存存在性仍可能就绪）已3项RED→GREEN并完整Rust499复验；审查者模型元数据未能核验，不声称SolHigh派发成功。原T32–T35工程／发行证据保持原证明层级，本轮预览不替代工程验收。当前分支普通提交／推送及精确远程SHA另记ledger；不合并、不创建PR、不删除保留的工程证据。

**跨仓库／CI补查修正：** P消费端旧HostV3副本由既有import_contracts原字节同步，根契约回归先RED后GREEN，完整P根90项通过；修正以 P `06178775c2f65ee4fdd9cd85b6df626aba38c009` 普通Push并核验，其他6份导出摘要不变。M首笔T36提交的CI因已删除Cargo目标失败；新增workflow目标存在性守卫RED→GREEN，改为当前trust／boundaries／agent-connection三个目标（本机19通过／1忽略），并固定消费上述P提交。追加完整Agent1297通过／54跳过／4warnings（1103.27秒）；P该修正提交四项CI实际成功，最终MCI状态见ledger，不将排队或运行状态记为通过；正式Stable与published字节未修改。

**T36 追加修复（2026-10-21，验证完成）：** 按用户追加要求，将既有 transport jitter／崩溃预算接入 Host 原有调和和原生会话准备入口，不新增调度器、兼容层或持久化状态。自动重试在原维护准入之前限流，未知结果仍保留原 owner；显式重试保留原 revision／mutation guard，正常卸载 ACK 后才清除预算。软件缺失／构建不兼容分别展示，只重查本机条件，不做业务认证轮询。新增重试策略5项及生产入口定向回归通过；晚退出和首次配置身份绑定竞争分别先失败后通过，首次观察不重复计数，失败的替代启动独立计数。冻结源码后的完整 Rust 44个测试目标合计508通过／31忽略／0失败，Clippy全targets／plugin-acceptance、fmt及cargo check通过；忽略项没有冒充实机恢复通过。

Todo 新会话在官方 Runtime 尚未水合创建时间时不再被当作时间0挤出20项预览；回归先失败后通过，完整浏览器59通过／1专用fixture跳过，Jest603通过，类型及静态构建通过。修正 Prettier 未自动加载的配置文件名，保留平台换行／Markdown人工断行，仅修复8处实际排版；全量 format:check 通过，lint零错误／4既有warnings。原35份已有修改摘要不变，P及已批准Stable字节未修改。自动审批拒绝删除新出现的0字节 index.lock 后，用户已手动删除，Host核验该锁不存在；本次只精确提交20个任务路径，按当前005-desktop-agent-product分支普通推送；提交与远程SHA核实记录见本轮ledger。会话、工程证据和TUN保持不变，未新增工程调用或Stable发布。

## 需求、Gate 与验收映射

下表指向负责实施及最终取证的任务。R19为本期非目标，没有实现任务。

| Spec需求                          | 实施／取证任务                    |
| --------------------------------- | --------------------------------- |
| R01 单一官方Stable市场            | T06–T10、T35                      |
| R02 独立版本／兼容更新            | T04、T07、T08、T10、T16、T35      |
| R03 独立官方源码仓库              | T06–T08、T29–T31、T35             |
| R04 精确工程软件                  | T04、T15、T29、T30、T32–T34       |
| R05 自包含组件／自动接入          | T07、T12、T14、T15、T29、T30      |
| R06 先安装、默认开启              | T12、T14、T15、T25、T32–T34       |
| R07 总开关／新旧任务              | T11、T14、T19、T20、T25、T34      |
| R08 合理自动重试                  | T14、T15、T21、T34                |
| R09 三档权限                      | T17、T18、T21、T26、T32、T33      |
| R10 持久偏好／语义对账            | T17、T21、T26                     |
| R11 未连接真实预览                | T03、T07、T17、T18、T26、T29、T30 |
| R12 下一逻辑Run／普通配置         | T01、T13、T18–T20、T26、T34       |
| R13 审批／并发引用                | T01、T02、T19–T23、T27、T34       |
| R14 安全更新／卸载                | T14–T16、T20、T22、T25、T34、T35  |
| R15 事务／取消／中断              | T07、T12、T15、T16、T24、T28、T34 |
| R16 保留／彻底清理                | T13、T16、T26、T34                |
| R17 既有UI／单Runtime／独立Skills | T23–T28、T31、T36                 |
| R18 离线市场／已安装              | T10、T25、T28、T34、T35           |
| R19 桌面退出后Run恢复             | 明确延后；无当前任务、Gate或阻断  |
| R20 迁移／替代清理                | T29–T36                           |
| R21 分层真实证据                  | T01–T03、T28、T32–T36             |

| Spec Gate                     | 负责任务／真实出口                     |
| ----------------------------- | -------------------------------------- |
| G01 根／native／发行信任      | T04–T11、T29–T31、T35                  |
| G02 不可变配置／资源捕获      | T01、T13、T18–T20、T23、T34            |
| G03 审批／Stop／结算          | T02、T03、T21、T22、T27、T32–T34       |
| G04 包／软件／native分离      | T12–T16、T29、T30、T33、T34            |
| G05 真预览／MCP／权限／Skills | T03、T07、T17、T18、T23、T26、T29、T30 |
| G06 精确软件／UI／清理        | T28–T36，T32／T33不能由fixture替代     |

| Spec场景                        | 负责任务                                            |
| ------------------------------- | --------------------------------------------------- |
| A01 市场／Stable视图／缓存      | T06、T08、T10、T25、T28、T35                        |
| A02 第三名字内部包              | T04、T09、T11、T25、T31、T36                        |
| A03 篡改／撤销                  | T04、T07、T10、T21、T35                             |
| A04 无软件／Key先装及引导       | T03、T11–T14、T24–T26、T28、T29、T30、T32、T34      |
| A05 迟装Rhino                   | T15、T30、T33、T34                                  |
| A06 分阶段配置／认证真实状态    | T03–T05、T13、T14、T18、T24、T26、T28、T29、T32–T34 |
| A07 取消／乱序／资产中断        | T12、T16、T24、T28、T34                             |
| A08 延迟native失败／无apply卸载 | T12、T15、T16、T33、T34                             |
| A09 待重启旧Bridge              | T15、T30、T33                                       |
| A10 同源声明／真实分页          | T07、T18、T29、T30                                  |
| A11 构建声明／签名预览／Key门槛 | T03、T07、T14、T17、T18、T29、T30                   |
| A12 权限对账                    | T17、T26、T28                                       |
| A13 安全默认／硬限制            | T17、T18、T21、T32、T33                             |
| A14 下一消息A／B与普通配置      | T01、T13、T19、T20、T26、T34                        |
| A15 HITL保留scope               | T01、T02、T19、T21、T23、T27、T34                   |
| A16 多Thread关闭                | T01、T14、T19、T20、T34                             |
| A17 捕获／维护竞争              | T01、T16、T20、T34                                  |
| A18 Stop／后台／未知            | T02、T03、T20–T22、T27、T32–T34                     |
| A19 整群放弃／Respond竞争       | T02、T22、T27、T34                                  |
| A20 generation重连防重放        | T14、T18、T21、T30、T34                             |
| A21 凭据替换保护／purge归属     | T13、T16、T20、T24、T26、T28、T32、T34              |
| A22 插件／独立Skills            | T23、T28、T29、T31、T36                             |
| A23 只读factory／保留字段注入   | T01、T05、T19、T22                                  |
| A24 新路径／旧退役              | T31–T36                                             |

## P01／P02／P03的放行点与剩余技术问题

| 最小验证 | 必须先确认的真实行为                                                                                                                                                                            | 对应实施前置                                                                                       |
| -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| P01／T01 | 当前Auth config承载、queued准入与factory、逻辑引用跨物理run、A/B/C和普通配置深冻结、正常/错误/cancel/HITL终结、捕获与维护互斥                                                                   | T13重启型资源apply、T19/T20运行路径；T04–T08不因此等待                                             |
| P02／T02 | runtime写Thread当前受限；受限server-held结束intent可通过官方Auth边界；两次update_state＋END、并行interrupt、Stop/Respond/new消息竞争、Workspace既有draft owner结算                              | T21/T22安全路径、T27真实App结束接线；失败保留既有批准／拒绝／Stop，不开放泛写入                    |
| P03／T03 | 两包真实构建declarations无Application/Bridge；RFEM工程仍必需Key。SDK构造RPC计数、15秒验证与同步RPC未取消时安全清理/分类；后台running/unknown由同一journal/status、无Key不启动工程Provider供预览 | T14运行状态/metadata接线、T18发现、T29/T30具体bootstrap；源码fixture只证可行，实际自包含包仍需再验 |

这些是应用接线与Provider缺口，尚未在本轮执行；官方Graph Factory／ServerRuntime／MCPAdapter／HITL方向保持，不意味着组合场景已通过。某一probe失败只停止依赖它的关键路径，先保存实际失败原因并在同一官方接点缩小验证；不转换成自研Runtime或新增基础设施。正式部署、应用退出后恢复及许可证调查不进入本表。

## 未来执行需要的授权与环境

- 当前授权止于此文档。执行任何T01–T36前，需要用户明确批准实施计划；执行方式与并行分工届时按文件owner／依赖确定，不自动触发页首技能。
- 已获明确实施授权后，常规可逆本地编码、现有tests和自有fixture按授权推进，不再逐项询问。同文件存在其他dirty工作时先按基线／diff保护其区域，只改本任务必要部分；无法安全区分就停该文件操作，不丢弃／搬运／格式化他人改动，不以干净workspace作前置。
- 仓库身份和后续T06创建、必要Commit／P/main普通Push／Actions验证许可已确定；本轮不执行，用户最终确认文档并授权实施后无需重复申请这些许可。T35只在完整候选之后等待正式StableRelease／市场收录最后确认，签名沿既有团队批准trust/signer，不虚构或擅自扩大签名权限。旧远程资源删除及PR不在必要交付。
- 用户已确认两精确软件构建具备，T32–T34不再询问拥有情况；执行时核软件身份/API、人工输入凭据和隔离模型／Rhino测试文档。用户正常启动／重启Rhino按真实待办进行，Host不代为关软件；不得写日常模型。缺条件标未执行，先完成可用的独立验证。
- 确需付费模型／E2B、用户软件升级或修改日常安装时，先说明具体对象／成本与必要性并取得对应授权。P01/P02优先确定性模型，包安装/fixture无需这些操作。

## 官方接口与本地证据索引

Spec第3／4／17节保存已审计证据；本计划重新读取当前source/config/test，历史源码只用于格式对照。执行时先读相应当前官方skill和锁定源码。

- [Graph Factory与ServerRuntime](https://docs.langchain.com/langsmith/graph-rebuild)、[LangGraph interrupt／Command](https://docs.langchain.com/oss/python/langgraph/interrupts)、[官方state更新](https://docs.langchain.com/oss/python/langgraph/persistence)：T01/T02的运行期原型和T19/T22接线；不增加桌面退出恢复目标。
- [LangChain官方MCPAdapter与连接](https://docs.langchain.com/oss/python/langchain/mcp/connections)、[Deep Agents HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop)：T03/T18/T21保留真实发现、官方middleware和审批。
- [assistant-ui LangChain Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)：T27。本轮另读安装版本core的ThreadListRuntime／RemoteThreadListThreadListRuntimeCore和react-langchain useStreamRuntime，确认公开reloadMainThread；仍需P02/真实App验证hydration与结束中行为。
- [Agent Plugins标准布局／扩展边界](https://agent-plugins.org/specification)、[官方Marketplace路径约定](https://developers.openai.com/plugins/build/plugins)：T04/T06–T08/T10/T35；source.path相对仓库根，published为生成的完整标准部分/静态视图、native仍仅由Host签名安装资产执行；com.openai可选。
- Dlubal：[认证／API访问限制](https://apidocs.dlubal.com/access_control.html)、[vendor MCP安装](https://apidocs.dlubal.com/installation_mcp.html)、[RFEM Application](https://apidocs.dlubal.com/source/rst_methods/rfem_methods.html)、[请求计费](https://apidocs.dlubal.com/pricing.html)：T03/T14/T18/T29/T32。项目自有Provider与vendor dlubal-mcp、SDK三者不同；本轮只读核本地SDK2.14.13的构造app-info RPC与无timeout签名，未请求业务API。
- [jsonschema官方文档](https://docs.rs/jsonschema/latest/jsonschema/)（本轮显示0.58.6）、[typify公开转换／替换接点](https://docs.rs/typify/latest/typify/)（本轮显示0.8.0）：jsonschema 0.58.6 已在 T04 通过当前 Rust/MSRV 编译、离线校验及全量回归；typify 0.8.0 仍待 T05 安装与 round-trip，不能由本任务结果推断其可用。精确版本文档URL本轮web工具不能读取，不把该错误当包不存在或已构建成功。
- [GitHub仓库创建CLI](https://cli.github.com/manual/gh_repo_create)、[GitHub draft／publish流程](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)、[pnpm script参数](https://pnpm.io/cli/run)：支持T06早期建库、T08实际Actions和T35最后确认；本轮只查文档，未调用远端创建／发布。工具名限制另核本地安装的OpenAI FunctionDefinition源和Spec9.2所链Claude官方约束。
- 主仓库真实验证入口：[测试文档](../../development/testing.md)、[Agent边界](../../../apps/backend/agent-server/AGENTS.md)、[Host边界](../../../apps/desktop/src-tauri/AGENTS.md)、[Frontend边界](../../../apps/desktop/src/AGENTS.md)、[Provider边界](../../../apps/backend/plugins/AGENTS.md)。这些路径已存在；P的所有文档／源码均为未来目标。

## Writing-plans自审与停止点

由本轮主代理按实际writing-plans的五项自审检查，未派发自审子代理，未调用executing-plans／subagent-driven-development。36任务各有5个未勾选步骤，共180；stage出口、跨仓库顺序、red/green命令、失败保留旧链及外部授权已写明。

1. **Spec覆盖：** R01–R21、G01–G06、A01–A24均已映射；R19明确非本期。补充的普通配置revision与可选Codex展示分别落实T01/T13/T19/T26及T04/T11/T25。
2. **步骤：** 每task有目标／依赖／Files／Interfaces、测试名称与核心代码断言、有效红灯、最小改动、验证出口。格式与fixture断言不冒充软件实测；测试代码仅观察断言，不预写整段产品实现。
3. **类型／接口：** 修正当前ActionNormalizer.normalize／ExecutionAttemptRepository.claim／ExecutionGate.dispatch的真实名称；Host→Agent→Rust/TS/P单向生成。T18接口列完整签名，ordinary/secret隔离、compact snapshot／preview上界分开，Provider status不变第二工具协议。
4. **Review Focus：** 五类均在所属test step有断言，包括嵌套配置、结束半成功、native未apply、无Codex根、70工具大publication／离线撤销／重连防重放；Composer旧任务eligibility与正常终结释放也纳入T01/T19/T20。
5. **比例与依赖：** 不按代码逐行转录；T09源fixture→T07制品→T08市场消除了构建环，完整DAG明确T20→T15/T16、T16/T22→T24实际接线跨阶段串行，未受阻模块可并行。P根不建立共享Python环境，两个Provider原独立环境保留；源文件只有真实现有或清晰标注拟新建/复制目标。

上一轮writing-plans实际检查（2026-10-13），保留历史记录，不作为本次最终修订的新通过主张；当时路径审计未正确捕获被Markdown破坏的测试目录完整token，本轮下方重审更正：

| 检查                                                        | 实际结果                                                                                                                                             |
| ----------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| 根 `pwsh -NoProfile -File scripts/check-docs.ps1`           | PASS；既有status/testing长文提示保留，未修改两文档                                                                                                   |
| `pwsh -NoProfile -File scripts/tests/check-docs.ps1`        | FAIL：首个Valid fixture预期0、实际1；源码对照确认fixture清单缺主checker要求的ADR0014/0015/0016。本轮仅允许两任务文档，未修改checker或fixture         |
| 两目标文档Prettier                                          | PASS                                                                                                                                                 |
| 旧结构／路径／依赖审计                                      | 旧36/180结构检查有效；路径通过结论撤销：审计截断了错误测试目录token。旧结果不证明完整路径正确；本轮重新核完整Files、Create/Copy来源、命令与DAG       |
| Markdown本地链接／JSON                                      | PASS：100个本地链接存在、3个Spec JSON块可解析                                                                                                        |
| RFEM标准根示例                                              | PASS：本地已缓存canonical与发布tag1.0.0两schema，带／不带com.openai均合法；非法根skills字段被拒。没有验证尚未生成的native schema、签名发行或软件执行 |
| 两文档 `git diff --check` ＋untracked新文件NUL/no-index检查 | PASS；不能仅凭普通diff对未跟踪文件宣称完整检查                                                                                                       |
| 产品tests／构建／P01–P03／native／真实软件／远程操作        | 本轮未执行；计划待审，不以此前Spec65个focused tests或旧软件验收替代本轮                                                                              |

所有实施、构建、runtime probe、native与真实软件验收步骤仍未执行。最终交付后停止等待用户审阅，不启动任何计划任务。

### 上一轮最终修订自审与实际检查（2026-10-13；历史记录）

这是既有Spec／Plan的精修，未重新开展brainstorming／writing-plans，未调用执行技能或运行T01–T36。主代理按已读取writing-plans的覆盖、步骤、类型、Review Focus、比例五项自审：当前工作区与P/main边界一致；早期建库和最后Stable确认分开；正常语义名／异常消歧定义一处；完整DAG和图可达关系一致；生成与活动消费者切换有先后，T35不反向要求T36先清理；旧安全／独立Skills／知识库子智能体范围保留。没有发现未安排的关键架构矛盾；P01/P02/P03仍是未来关键路径前置，不是本轮已通过结果。

| 本次检查             | 实际结果／边界                                                                                                                                                                                                                                              |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 根文档治理           | PASS：`pwsh -NoProfile -File scripts/check-docs.ps1`；status/testing既有长文提示保留                                                                                                                                                                        |
| Checker自测          | FAIL：`pwsh -NoProfile -File scripts/tests/check-docs.ps1`的首个Valid fixture预期0、实际1；重新对照源码确认缺ADR0014/0015/0016。未改脚本，不声称全绿，不作为插件开发Gate                                                                                    |
| 结构／DAG            | PASS：7阶段、36任务、180未执行步骤、36条cwd；113条直接依赖；图的46条约简边与完整表可达关系一致，给出的串行拓扑无环                                                                                                                                          |
| 完整文件来源         | PASS：256个M现有路径引用、10个M前序Create引用；34个M Create／40个P Create当前均待创建；31个P Modify复制来源存在、11个P Modify前序目标可追溯，无虚构现有路径。整token检查替代上一版的截断检查                                                                |
| 命令静态核对         | PASS：48条task测试命令引用与cwd／Files／前序Create/Copy对应，另核package.json、Jest、Playwright、pyproject与csproj/global.json；pnpm参数统一直传，Cargo单target，native根保留global.json。命令未实际执行                                                    |
| 工具名文档算例       | PASS：语义例、64/65边界、标点／下划线／连续分隔／Unicode／长namespace；当前冻结Rhino目录70条静态原名投影唯一且长度合规。这仅核对文档规则，不是T18正式test或MCP discovery证据                                                                                |
| 目标格式／链接／JSON | PASS：两文档Prettier、100个本地链接、3个Spec JSON块；canonical与发布tag1.0.0的标准根schema均通过，com.openai可删除，非法根skills被拒；不声称native schema／签名发行已验                                                                                     |
| 空白检查             | PASS：受影响path的git diff --check，并对两untracked文档独立NUL/no-index检查                                                                                                                                                                                 |
| 工具环境只读核对     | gh／pnpm／uv／cargo／dotnet／pwsh／Python命令可找到；dotnet SDK8.0.425存在，与当前global.json latestFeature范围相容；未更新依赖或构建产品                                                                                                                   |
| Git／其他工作保护    | 本轮开始记录23个非目标dirty文件摘要；后续核查20个相同、3个在会话中发生其他变动，另有新dirty文件。所有本轮写入只针对这两文档，不回退/覆盖/提交这些并行变化。主分支仍005-desktop-agent-product，HEAD仍603e88ccc7a75a977db477289c55a659cd209979；P目录尚未创建 |
| 产品／软件／远端     | T01–T36、产品tests、build、真实MCP／两软件／Actions／插件仓库创建／Commit／Push／公开Stable全部未执行。用户已确认软件具备，真正功能证据仍由未来Gate产生                                                                                                     |

文档层面已具备最终确认后直接实施的条件；当前授权仍只到审阅。最终确认后在当前工作区执行，复用已定仓库许可，按DAG／P01–P03／G01–G06逐项验收；Stable最后确认保留，未满足或未执行不得写成通过。交付后停止，不自动开始任何任务。

### 本轮 API Key 与 Stable 契约精修、自审和检查（2026-10-13）

本轮仅修改这两份现有文档，按已读取 Superpowers writing-plans 的覆盖／步骤／类型／Review Focus／比例要求自审，并按 verification-before-completion 重新验证；未重开设计或计划、未调用执行技能。修订 T03–T08、T10–T14、T17/T18/T20、T24–T26、T28–T30、T32/T34/T35；7阶段36任务、编号、113条依赖和原拓扑均不变。新增行为落实既有任务，无T37。

- **已澄清的契约：** 包安装／普通配置保存／独立secret写入／工程readiness分阶段，保留full required Key；显式安装后一次通用引导、稍后与后续更换/删除；缺Key签名预览可见但零工程分发；保存不是认证；真实认证/授权/配额及合并原因分别投影，transport探测不变付费API轮询。更换/删除busy零副作用，普通Run快照不掩盖真实失效。
- **Stable一致性：** main中的published完整标准部分／静态视图由批准制品生成，根原字节与receipt一致；Host typed views契约先由T04导出，T06导入，T08生成/签名，T10验证，T35最终确认后同一Git tree发布视图和两市场文件。候选开发根不会升级正式Stable，native运行资产继续只从签名Release安装。
- **自审补齐的接线：** 固定只读验证不能被自己的维护规则阻断；T18只读primitive先测，T20在同一registry按operationId提供受限验证借用并启用Host角色，普通工具/newscope仍禁止、无新计数系统，T24后联验完整链。T25只产生首次引导意图，T26消费真实表单，避免前向依赖；Provider包装材料归复制后的provider/packaging，Rhino contracts/global.json与native同级。
- **仍需实施取证：** P01/P02组合场景、P03无Key真实构建声明／后台settlement、SDK构造RPC计数和同步RPC超时后的现有process-tree清理，T29/T32真实手动Key认证与工程结果、T34真实UI；Stable生成／签名／原子视图发布仍需T08/T10/T35实现。当前没有这些产品新行为的通过主张，不把未来部署／退出Run恢复／许可证调查加入阻断。

| 本轮实际检查         | 结果与限制                                                                                                                                                                                                                                       |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 根文档治理           | PASS：根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1`；status/testing原有长文提示保留                                                                                                                                                  |
| Checker自测          | FAIL：`pwsh -NoProfile -File scripts/tests/check-docs.ps1` 首个Valid fixture预期0、实际1；源码确认fixture缺主checker要求ADR0014/0015/0016，未改脚本，不是插件开发Gate                                                                            |
| 两文档Prettier／空白 | PASS：仅目标两文件format/check；根目标git diff --check及两untracked文档NUL/no-index检查无诊断                                                                                                                                                    |
| 完整路径／命令／DAG  | PASS：36任务、180未勾步骤、36 cwd；113依赖无环、46图边与表的传递闭包一致。261个M现有引用、10个前序Create引用、34个M Create/43个P Create待创建（含生成目录）、32个P复制来源与12个前序目标可追溯；48条测试命令引用静态核对无缺路径，未运行这些命令 |
| 链接／JSON／官方根   | PASS：107个本地链接、3个JSON块；缓存canonical/tag1.0.0两官方根schema、带/不带Codex扩展及负向控制；新native/market typed schema尚未生成，不声称已通过                                                                                             |
| 配置Schema阶段／覆盖 | PASS：Draft2020-12检查示例；full schema拒绝缺Key，按声明派生ordinary投影接受空对象且拒secret/未知字段，required保持；18项凭据/Stable覆盖断言及章节编号唯一检查通过。仅文档规则算例，不是T04正式实现test                                          |
| 当前源码只读证据     | 验证UI的当前getTools不代表Dlubal认证；SDK2.14.13构造已有app-info RPC且方法无timeout参数；已核Key→Credential Manager→stdin→RFEMConfig→RFEMSession→api_key_value路径。未访问Credential Manager明文或调用业务API                                    |
| 工作区保护           | 起始24个非目标dirty文件摘要全部保持；会话中其他工作提交了7530453fececb39bc2d2b96f3a804947100b6496，当前仍005-desktop-agent-product，仅两目标文档untracked。本轮未创建Commit／切分支／stage／清理；不回退外部HEAD变化。P目录仍未创建              |
| 未执行               | T01–T36、产品tests/build、P01–P03运行probe、真实MCP/软件/原生安装、Actions、远程创建/Push/Stable发布均未执行                                                                                                                                     |

本轮文档行为与任务映射已闭合；实际实现必须通过所列probe/Gate，不能把文档检查替代技术验证。停止供用户审阅，未获得正式实施授权前不执行任务。
