# 当前状态

最后核实：2026-09-21

本页只描述当前代码、配置和实际验证结果。目标架构、设计稿、Spec/Plan、deterministic fixture 与一次性 smoke 不能替代当前证据。

## 状态图例

| 状态           | 含义                              |
| -------------- | --------------------------------- |
| 已实现并接通   | 当前产品路径使用，且有可执行验证  |
| 已实现但未接通 | 代码/测试存在，但不在当前用户路径 |
| 部分实现       | 仅覆盖部分边界，或存在实质限制    |
| 未实现         | 没有可验证的当前实现              |

## 能力矩阵

| 能力                                    | 状态           | 当前证据                                                                                                                                        | 限制                                                                                                                             |
| --------------------------------------- | -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| Next.js Desktop Frontend                | 部分实现       | `apps/desktop/src/app/layout.tsx`、`next.config.mjs`、静态构建脚本                                                                              | 当前公开 URL 为 `/`、`/knowledge` 与 `/plugins`；Tauri 只加载 `out/`                                                             |
| Root Layout 与全局导航                  | 已实现并接通   | `src/app/layout.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`、Jest                                                                              | Chat、知识库与插件入口共用唯一 Root Layout、SidebarProvider、ApiServerProvider 和 MyAssistantProvider                            |
| Chat nested/parallel layout             | 已实现并接通   | `(chat)/layout.tsx`、conversation/artifact tests                                                                                                | 产物仍是 Empty 占位                                                                                                              |
| assistant-ui LangGraph runtime          | 已实现并接通   | `src/components/MyAssistant.tsx`、component tests                                                                                               | 单一官方 runtime 同时服务 Thread 与 Thread List                                                                                  |
| Agent Server lifecycle                  | 已实现并接通   | `src-tauri/src/lib.rs`、`src-tauri/src/agent_server/`、lifecycle Jest/Rust tests                                                                | API ready 时只接收经校验的 `API_SERVER_URL`；production packaged sidecar 未实现                                                  |
| Phase 1 API child lifecycle             | 已实现并接通   | `src-tauri/src/api_server/`、`lib.rs`、Rust live smoke                                                                                          | 仅开发态固定 `uv` child；没有 installer/production deployment evidence                                                           |
| Tauri MCP bridge（开发态）              | 已实现并接通   | `src-tauri/Cargo.toml`、`lib.rs`、`tauri.conf.json`、`minimal_ipc_surface`、Phase 3 Tauri checklist                                             | 仅 debug/localhost；不进入 release，也不拥有 Agent/MCP/Provider lifecycle                                                        |
| Native Workspace folder intent boundary | 已实现并接通   | `src-tauri/src/workspace/`、`src/lib/desktop/workspace.ts`、Rust tests、Phase 3 Tauri checklist                                                 | 真实 WebView 选择使用一次人工原生 dialog 操作；WebView 只收到安全 display data                                                   |
| Project catalog/selection/preflight UX  | 已实现并接通   | `components/chat/project-*`、Project Jest/Playwright、Phase 3 Tauri checklist                                                                   | 当前只支持单一 managed/linked WorkspaceBinding；对话开始后隐藏 Project footer                                                    |
| Project-bound Thread metadata           | 已实现并接通   | Agent Auth/project tests、runtime-binding integration、adapter tests、Phase 3 Tauri checklist                                                   | Project 与 binding version 不可重指派；恢复操作仍只覆盖 Phase 3 session/ChangeSet                                                |
| 独立完整浏览器开发模式                  | 已实现并接通   | `dev:browser`、browser lifecycle Jest、CORS config test、browser-mode Playwright                                                                | 仅开发态；需手工启动固定 `127.0.0.1:2024` server，且不提供原生窗口能力或 Tauri IPC                                               |
| 确定性流式、取消与再次发送              | 已实现但未接通 | `tests/e2e/chat.spec.ts`（本轮 1 条行为用例通过）、deterministic fixture                                                                        | 仅验证确定性 LangGraph fixture；不等同于真实 model/Tauri smoke                                                                   |
| Light/Dark/System theme                 | 已实现并接通   | `theme-provider.tsx`、`mode-toggle.tsx`、Jest；浏览器持久化由 E2E 覆盖                                                                          | 无设置页或跨窗口同步                                                                                                             |
| Desktop Typography                      | 已实现并接通   | `src/app/layout.tsx`、`globals.css`、Jest/Playwright                                                                                            | Next/Tauri runtime self-host；build time 仍需访问 Google Fonts                                                                   |
| 对话/产物 Resizable                     | 已实现并接通   | shadcn `Resizable`、`ConversationHeader`、route tests                                                                                           | 初始空 Thread 隐藏产物区域；非空时对话 40%–80%、产物 20%–60%；只有基础 resize/可见性开关，无业务产物数据                         |
| 多会话与 Thread List                    | 已实现并接通   | `app-sidebar.tsx`、`thread-list-adapter.ts`、Jest/Playwright                                                                                    | 已支持新建、分页、切换与基于 `metadata.title` 的持久化标题；归档/重命名 UI 尚未实现                                              |
| 前端恢复桥接                            | 未实现         | 当前没有私有 hydrate/reload bridge                                                                                                              | lifecycle retry 不自动重发消息                                                                                                   |
| 主 Composer（官方 Runtime composition） | 已实现并接通   | `thread.aui.tsx`、`tests/e2e/chat.spec.ts`                                                                                                      | 居中响应式宽度为理想最小 20rem、最大 48rem；附件与听写仍等待 Runtime adapter                                                     |
| Conversation Map（assistant-ui）        | 已实现并接通   | `conversation-map*.tsx`、`thread.aui.tsx`、focused Playwright `chat.spec.ts`                                                                    | 仅在实际 Thread 容器达到 `@4xl`（56rem）时显示；复用现有 message/viewport state                                                  |
| Composer 模型与 Thinking 选择           | 已实现并接通   | `MyAssistant.tsx`、`thread.aui.tsx`、MyAssistant Jest、浏览器实测                                                                               | 前后端暂时各自静态维护同一模型/effort 表；仅以 remote thread ID 本机持久化，不跨设备同步                                         |
| Todo 计划浮窗                           | 已实现并接通   | `todo-list.tsx`、`ThreadViewportControl`、Todo Jest、`test_todos.py`、`todo-list.spec.ts`                                                       | 只读当前根 graph 的 `todos`；确定性流式、交互与恢复验证通过，真实 model/Tauri smoke 未验证                                       |
| Tool/approval 产品 UI                   | 已实现并接通   | Approval Card、checkpointed tool activity、官方 Timeline/Tool Call/Thinking、Jest/pytest、deterministic Playwright、Phase 6 与工具活动真实 Tauri 部分验收 | 真实 WebView 已观察工具轮与单次审批恢复；完整实时视觉矩阵、拒绝路径、任意硬杀 durability 和外部 Provider 仍未闭环                 |
| Runtime MCP discovery                   | 部分实现       | Agent plugin-runtime tests；RFEM 生产 8-tool Agent attachment；Rhino final-artifact/BridgeTestHost→真实 Agent `MCPAdapter` 70-tool discovery | Rhino integration 尚未由真实 Tauri snapshot/真实 Rhino 验收；完整 approval/fault matrix 尚未验收                                      |
| Dlubal RFEM 插件 Provider               | 部分实现       | `apps/backend/plugins/dlubal-rfem/`、8-tool contract、managed bootstrap、真实 RFEM 八工具验收                                                   | 固定 `dlubal.api==2.14.13`；制品/Agent 已接通真实 RFEM，native 拒绝/read-once 已验证，批准 mutation 与 Windows trace 待验收      |
| Rhino MCP 插件 Provider                 | 部分实现       | [flat `rhino_mcp/`](../apps/backend/plugins/rhino/rhino_mcp/)；70 tools / 4 resources / 2 prompts；Provider `386 passed`；Ruff/mypy/lock；native `net48;net8.0` build + 45 tests；双构建 capability digest 一致并由 signed-manifest verifier 接受；独立 `rhino-publisher-v1` v0.1.0 公开发行、匿名复验；Agent final full `579 passed, 43 skipped, 1 warning` | 真实 Tauri 安装、Rhino/Grasshopper 加载与操作、native trace 仍未验收；逐项见 Rhino checklist |
| Desktop 插件管理                        | 部分实现       | [`/plugins` RFEM/Rhino discriminated details](../apps/desktop/src/components/plugins/plugin-detail.tsx); [Tauri shared Host 与 Rhino 生命周期](../apps/desktop/src-tauri/src/plugins/manager.rs); [Rhino lifecycle tests](../apps/desktop/src-tauri/tests/plugin_rhino_lifecycle.rs); production-signed Rhino catalog entry | RFEM live evidence 仍按其历史记录；Rhino 的真实 WebView/Yak/Bridge/Agent acceptance 尚未执行/验收，不能由 fixture、签名 fixture 或端口测试替代；当前 `cargo test` 通过（unit 55 passed / 1 ignored；独立 opt-in 集成测试保持 ignored），实机仍按 checklist 开放 |
| Windows production packaging            | 部分实现       | RFEM frozen private CPython 双构建/独立验证、SBOM、publisher-v1 签名、公开 fixed-HTTPS GitHub Release；Rhino v0.1.0 双构建/独立验证、`rhino-publisher-v1` 签名、[公开固定 HTTPS Release](https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/tag/plugin-rhino-v0.1.0)、匿名下载摘要复验及 bundled catalog 信任测试 | 发布与匿名复验已通过；Rhino 真机兼容性和 Tauri 安装/生命周期证据仍开放；RFEM 的生产与 live 证据不外推到 Rhino |
| Business API                            | 已实现并接通   | `apps/backend/api-server/`、Alembic `0005` head、PostgreSQL integration、API/Tauri smoke                                                        | 已覆盖 Project 与 Phase 3 Workspace sync；user/account/RBAC、Approval Card 仍缺失，permission profile 由 Agent Server 所有       |
| Knowledge Desktop UI                    | 已实现并接通   | 静态 `/knowledge`、typed client/hooks、catalog/detail/intake/progress/delete UI、Jest/Playwright/real Tauri                                     | native picker、公开 URL、恢复、发布、分段确认与删除已实测                                                                        |
| Knowledge ingestion pipeline            | 已实现并接通   | catalog/local+URL intake、MinerU、normalize/chunk、三 embedding、coverage publication、recovery/deletion                                        | fake-provider + 真实 PostgreSQL 全管线与 live provider suite 已通过；本机 fake-IP DNS 仍需 test-only CDN resolver                |
| Knowledge Qdrant index                  | 已实现并接通   | 单一 `knowledge` schema、三 named vectors、tenant indexes/IDF、bounded upsert、verification/scoped delete、native filtered RRF                 | Qdrant 1.19.1 隔离双 PDF 发布→27/27 scoped search 通过，25 个标注页出处中 22 个页级命中；不等于 point 级/答案质量验收 |
| Agent Knowledge retrieval               | 部分实现       | API internal search route、普通/Project parent 单一 `knowledge-researcher`、grounding/citation UI、隔离双 PDF API 评测及原生 Tauri Project 传输路径 | 新原生手册单题已验证 [E3]→PDF 第 24 页与正确答案；开发态审批状态读取超时/会话回放不稳定，point/视觉答案 gold、provider 成本与生产运行仍缺失 |
| Phase 3 offline Project execution       | 已实现并接通   | cross-service tests、live E2B test、`project-execution.spec.ts`、real Tauri checklist                                                           | 固定离线、无 host fallback；Phase 5 online generation 不改变 Phase 3 owner，approval presentation 由 Phase 6 独立拥有            |
| Phase 5 Full Access online generation   | 已实现并接通   | Agent transition/recovery tests、live offline+online E2B、permission E2E、Phase 5 real Tauri checklist                                          | Full Access 仅是在线 E2B 与已注册工具范围；真实 busy UI 由 deterministic integration 覆盖，approval presentation 由 Phase 6 提供 |

## Knowledge ingestion Phase 1 当前边界（部分验收）

api-server 已拥有 global knowledge catalog、Tauri-only 本机文件 intake、公开 HTTPS URL
intake、可恢复 MinerU/normalize/chunk/三 embedding/Qdrant/coverage publication pipeline
及 journaled verified deletion。Desktop 已提供静态 `/knowledge` 中文目录、详情、披露、
确认、进度、重试与删除 UI；本机来源只通过窄 `pick_knowledge_files` Rust command 进入，
raw path、完整 URL、token、artifact key 与 provider body 不进入 WebView contract。拖放仍按
Task 2 NO-GO 保持禁用；Agent-facing hybrid retrieval route 与 `knowledge-researcher` 已在开发工作树中接通普通和 Project parent。先前同 SHA 手册的隔离 MinerU 产物以 `coverage_incomplete` 安全终止，另一个哈希不同的桌面任务显示九条跨页续表和四条跨页续段；代码现在只根据 `layout.json`/`middle.json` 的严格 owner 标记合并，不伪造空表正文，跨页 `page_range` 已传到子代理文字、父 AI 引用消息与 Frontend 卡片。2026-09-16 在一次性 PostgreSQL/Qdrant 1.19.1 和云 MinerU/OpenAI/OpenRouter 上重跑两份原始 SHA 不变的 PDF，均完成发布；27/27 个限定知识库查询可用，25 个已核对出处页中 22 个在融合检索返回结果命中，双文档选定范围结果含两个知识库。五种检索组合各做三次本地 Qdrant 页级代理对比；单独 text dense 的页命中 0.96，当前三路 RRF 为 0.88，但这不证明 point/视觉答案质量或可选定 release profile，三次 Qdrant 测量复用 embedding 且没有 provider 成本。该证据和 [评测基线](../apps/backend/api-server/tests/evaluation/knowledge_retrieval/baseline-v1.json) 分开记录。另一次隔离原生 Tauri Project 运行使用这两份 PDF：`knowledge-researcher` 卡片在父 AI 消息内显示已完成，`search_knowledge` 返回证据，父代理回答普通房屋和构筑物为 50 年并引用 GB 55001-2021 PDF 第 13 页表 2.2.2-1，关联 Project lease 已完成。这验证了一个真实前后端闭环，不替代多题真实 Luna 答案、视觉单元格 gold、版本 churn、生产部署或持久会话验收。旧 Neo4j 子代理、专用测试、直接依赖与示例凭据已从开发工作树删除；上一轮 Agent/API/Desktop deterministic 结果见其各自测试记录，Agent 全量存在未改动 Phase 0 grant 重启测试的间歇失败，Desktop 全量 Prettier 存在未改动文件的失败，不将其说成通过。

旧原生单题的引用正确性未通过：正文把 PDF 第 54 页写作 `[E2]`，但末尾 `[E2]` 卡片实际对应第 3–4 页，`[E3]` 才是第 54 页。旧“闭环”仅指真实传输与展示路径。child 与 parent 后来加入真实 ledger 驱动的邻近显式 PDF 页及 0-based `page_index` fail-closed 校验；以下新运行另行核对，不能倒推旧回答正确。

2026-09-16 后续隔离实测：已发布手册的 PDF 第 24 页对应原文点在 Qdrant 中存在，五种排序分支对短问句的默认前八条都漏掉该页；将未知答案以外的构件、受力和计算术语加入检索问句后，默认三路 RRF 前八条即命中该页及正确点。单独 text dense 放宽到前 30 条亦能命中原短问句，但三路放宽结果仍漏掉；故没有凭单题切换全局融合或发布检索 profile。子代理提示现按用户原意检索，不相关时在既有预算内改写已知术语，禁止把未知规范编号预填进 query。同一点跨改写查询的 `retrieval_branches` 与按需水合 MIME 不再误判为原文冲突，其文档、版本、摘录与页码仍严格校验。使用现有隔离库和测试专用 API 的真实 Luna 子代理测试返回 GB/T 50708-2012 与手册 PDF 第 24 页证据。随后原生 Tauri Project 手册单题从用户消息经父代理委派、子代理/API/Qdrant，到父 AI 消息内的完成卡片和最终答案均已观察到：[E3] 指向手册 PDF 第 24 页正确原文，[E5] 是该页另一段，[E4] 属于 GB 55001-2021 PDF 第 61 页且明确不作为此题依据；Project lease 为 completed。旧错页场景的回归测试通过，新的这一题出处核对通过，尚不是多题引用准确率或 production readiness。开发态 `langgraph_runtime_inmem` 首次审批状态自读偶发超时、重启后历史消息回放缺失，另有一次已完成 lease 的 UI 只留用户消息；不能把本次成功概括为持久会话稳定。前端在权威活动完成边界缺失时停止无期限计时并标注“状态未确认”，不伪称运行已结束。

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

## Desktop 插件与 Dlubal RFEM 当前边界（P1 runtime 已接通，native acceptance 部分完成）

新插件包位于 `apps/backend/plugins/dlubal-rfem`，保持 RFEM-only 与
`dlubal.api==2.14.13`，通过一次性核验的官方 `dlubal-mcp==1.0.14` 来源初始化。
managed mode 只接受 Host 通过匿名管道传入的手动密钥；Host/UI 不发现、导入、迁移或修改
Dlubal `config.ini`，官方 SDK 自身的 value-only 内部行为保持原样。Provider 的 8 个工具、
鉴权、一次启动 envelope、执行 journal 与自包含构建/验证均有自动化证据。

Agent Server 已用标准 MCP config/transport 建立 Host snapshot、lease、每 run tool catalog、
偏好和 action-bound execution gate。Tauri 已加入签名/反回滚校验、事务安装恢复、Windows
Credential Manager、RFEM 注册表与 Authenticode 只读检测、固定私有 Python bootstrap、Job
Object 回收和 14 个窄 IPC command；应用退出顺序是 Provider → Agent → API。`/plugins`
复用现有全局 shell 与唯一 `MyAssistantProvider`，普通浏览器只显示目录、发行包 8-tool
预览和“请在桌面应用中使用”，不会模拟生产 native mutation。

生产 catalog 已固定到公开分发仓库的 `plugin-dlubal-rfem-v0.1.0` release。最终 artifact
通过两次相同摘要构建、隔离验证和 repository-external `publisher-v1` 签名；Rust 公钥
信任根与 Python signer/Rust verifier 固定 payload 互操作测试通过。
使用用户明确授权的临时密钥经匿名 stdin 启动自包含 Provider 后，八个工具按发布目录顺序
连接真实 RFEM `6.14.0013.249`，完成一次性模型写入、计算、脚本标记、journal 查询、结果
身份/哈希读取与无保存清理。真实 Agent `MCPAdapter` 还通过了完整目录摘要、error ToolMessage、
transport loss、drain 和 generation replacement gate。密钥未写入 repository、文件、环境、
命令参数或输出；测试结束后仍应按用户计划注销。

真实 Tauri WebView 已从最终 HTTPS asset 安装插件、手动保存 Credential Manager key、启动
Provider、附加 Agent 并显示八个运行时工具；当前 approval card 的 read-once 与 write/calculate
拒绝、端口占用后重分配、Provider crash、Agent restart/reattach 及 app-exit 进程树清理已实测。
解锁并重启单实例 RFEM 后，原生 Provider 诊断通过，且正式安装保持单 worker、单 listener、
Agent attachment 与八工具发现。新的 approval resume 在工具执行前因 E2B connect 断开而返回
`SANDBOX_SESSION_LOST`，因此批准后的 write/calculate/script、script 拒绝重试、busy/force-stop、
journal restart/no-replay 与 process-scoped 文件 trace 尚未完成，P1 最终 native gate 仍为部分验证。
一次提升权限的 Procmon 捕获覆盖了 Provider 诊断；对 trace 与 app-private state 的 19,142 个文件、
3,120,364,330 bytes 哨兵扫描未发现 Credential Manager value，但未过滤的系统级 trace 不能归因
其中的 `config.ini` 字符串，不能替代 process-scoped gate。
用户明确豁免 clean-user/VM 重装启动，该项保持未验证。旧实验 Provider tree 已删除，当前
source/runtime 只保留 `apps/backend/plugins/dlubal-rfem`。GitHub 当前方案不支持
required-reviewer Environment protection；P2 signed skills 与 P3 staged update、rollback、
revocation、GC 和诊断扩展仍未实现。

2026-09-17 安装失败根因与修复：分发仓库一度不可匿名访问，安装报 `artifactMismatch`
（下载器当时把私有仓库的 404 页面体当作资产比对长度）；仓库公开后真实资产与签名目录的
名称、`171713545` 字节长度和 SHA-256 `574da922…4691f2` 完全一致，但安装转为报
`downloadFailed`。原因不是包，而是下载器显式 `no_proxy()` 且 reqwest 未启用
`system-proxy`，在本机只能经代理访问 GitHub 的环境里无法建立连接。现在下载走操作系统
代理，信任边界不变：origin 仍由签名目录固定、只允许一跳 credential-free CDN 跳转、
请求不带凭据、解压前仍校验字节长度与 SHA-256。错误分类同时拆分为
`downloadFailed`（未取得可用响应）、`downloadRejected`（非 2xx、超长响应或不可接受的
跳转位置）与 `artifactMismatch`（长度可接受但字节不符），前端对全部公开类别给出中文
可行动提示（`src/lib/plugins/plugin-error-guidance.ts`，并有覆盖生成契约的 Jest 测试）。
确定性测试用 loopback fake origin 覆盖上述分支；真实代理链路的真实 171 MB 下载 /
摘要核验以 opt-in `PLUGIN_DOWNLOAD_NETWORK_SMOKE=1` 的 ignored test 取证，尚未在应用内
重新点按安装，因此"本机安装成功"仍未复验。

## Rhino MCP 插件当前边界（deterministic integration implemented；live acceptance open）

Rhino 是与 RFEM 并列的软件包：Provider 源码位于 `apps/backend/plugins/rhino/rhino_mcp/`，
没有 `provider/` 或 `src/` wrapper；Tauri 位于 `apps/desktop/src-tauri/src/plugins/rhino/`，
共享通用安装/信任/进程 Host 位于同级 `plugins/host/`；Desktop `/plugins` 的 Rhino UI 与
RFEM detail 分开。Tauri package owns Rhino identity、Yak install/recovery、authenticated Bridge
control 与单一 Provider lifecycle；Agent owns standard MCP discovery、70 tools 的实际 catalog、
preference、approval 和 execution admission；Provider owns MCP/Bridge tool contract、Rhino/GH
session 与软件错误。Tauri 不启动/关闭 Rhino，不绑定 Rhino 文件、Project 或多实例选择。

当前 deterministic / publication evidence（2026-09-21）：Provider `uv lock --check`、full pytest `386 passed`
以及 Ruff/mypy 通过；Rhino Bridge dual-TFM build/test 对 `net48;net8.0` 零 warning/error、
`45 passed`；capability digest 从两种实际编译的 Bridge registry 导出并要求一致，独立 verifier
将 manifest 值与 Yak 中两个 TFM 的程序集重算结果匹配；两个 release archive byte-identical，SHA-256 为
`6a363ffa98aeaa55645a3e1e27a07aeee09c054ae88bd75370b0b8c6ae8de494`，独立 verifier 接受
1,960 个文件与 70/4/2 MCP inventory。v0.1.0 使用独立 `rhino-publisher-v1` 签名并发布到
[中性公开仓库](https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/tag/plugin-rhino-v0.1.0)；匿名 GET 的 archive/catalog
分别重现发布前 SHA-256（catalog：`b31d215b029da2cb30b148efdda587abfb88e63742db9352e3dbbb0edc415915`），生产签名由 Tauri verifier 接受。
Agent Server final full `579 passed, 43 skipped, 1 warning`。
前一轮全量测试曾有一个 Phase 0 profile-persistence 用例失败；该用例单独复跑通过，随后全量复跑通过。Final-artifact + BridgeTestHost process integration 通过；Tauri `cargo fmt --check`、Clippy、
full Cargo suite、`cargo check` 通过；Desktop contract check、typecheck、Jest `86 suites / 397 tests`、
lint（0 errors / 2 warnings）、plugin-targeted Prettier 与 Next production build 通过。共享
`plugin-management.spec.ts` Rhino fixture case 在 full Playwright 中通过。

下列仍未关闭的 gate，不由上述确定性或公开发行证据替代：

- 生产发行、签名目录、匿名 refetch 与应用内 bundled catalog 已完成；[真实 Tauri + Rhino checklist](../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md) 的 Case 1 仍仅为机器身份的部分盘点，Case 2–14 均 `OPEN / NOT RUN`。没有启动、关闭或控制 Rhino。
- 完整 `pnpm run test:e2e` 为 22 passed / 8 failed；失败在 approval、chat、permission-profile、tool-activity，不在 Rhino 插件管理用例。它们尚未独立证实为 pre-existing，当前保持显式失败，不归为通过。
- 全项目 `pnpm run format:check` 报 9 个非 Rhino plugin 文件格式差异；本轮只验证 Rhino/plugin-owned 文件的 targeted Prettier，不改写其它 owner 文件。
- 本机当前 Rhino 8 `8.26.25349.19001` 及 bundled Yak 做过只读安装身份检查；它不证明 Yak 安装、Bridge 加载或 Rhino/Grasshopper 操作。

Rhino 8 Windows native Bridge 使用 `net48;net8.0`，遵循 [McNeel 当前 multi-target 指引](https://developer.rhino3d.com/guides/rhinocommon/moving-to-dotnet-core/)；官方 Yak 指南说明安装/卸载变更在 Rhino 下次启动时加载，因此启动权继续属于用户。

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

Desktop Frontend 使用 Next.js App Router static export、Jest 和 Playwright。`src/app/layout.tsx` 是唯一 Root Layout；`(chat)/layout.tsx` 用 `children` 和 `@artifact` 组合对话/产物；全局产品组件位于 `src/components/MyAssistant.tsx`、`app-title-bar.tsx`、`app-sidebar.tsx`，route 叶子位于 `src/components/chat`，官方 registry source 位于 `src/components/ui` 和 `src/components/assistant-ui/elements`。`src/app/layout.tsx` 直接定义 Noto Sans SC Variable 与 Geist Mono Variable，并应用其 CSS variables；Tailwind CSS v4 提供 `font-sans`、`font-heading`、`font-mono`。`out/index.html`、`out/_next/` 与本地字体只有在实际 `next build` 后才构成产品 self-host 证据。

`next-themes` 是主题状态 owner。`MyAssistant.tsx` 统一组合一个 `useStreamRuntime → AssistantRuntimeProvider`，并在其中维护 Composer 的静态 model/reasoning 选择；Root Layout 使用其中的 `MyAssistantProvider` 覆盖侧边栏与 route content，对话页将该选择传给官方 Thread。Agent Server 的正常启动在 Tauri `Builder::setup` 发生，React 只观察 lifecycle 并提交显式 retry。`pnpm run dev:browser` 是独立的开发态浏览器路径：它只在已运行的固定 loopback Agent Server 通过 `/ok` 和 SDK assistant query 后创建同一个 runtime，不会调用 Tauri IPC 或接管进程。Permission selector 现在消费同一 authority snapshot，Full Access 通过可取消、presentation-only warning 后显示持久高风险视觉；它不把 profile、revision 或 generation 写入 `runConfig`/浏览器存储。Figma 不作为当前实现或验收事实源。

## Phase 1 Project Business vertical slice

`apps/backend/api-server` 现在是独立的 Python 3.12/uv/FastAPI/Alembic deployable unit。它在 operator-managed PostgreSQL 18 上实现 managed Project 的 create/list/detail/rename/sort/archive，Tauri-only WorkspaceFolderIntent 的短 TTL、单次消费与跨 principal 隔离，以及 linked Project create/relink、不可用 managed Project 的恢复迁移、binding version、失联/恢复状态和 Agent runtime-binding validation。Phase 3 又由同一 owner 提供 immutable WorkspaceSnapshot、单 Project 单写 WorkspaceRunLease、staged WorkspaceChangeSet、conflict export/abandon 与 durable apply journal/recovery；snapshot/changeset bytes 只通过有界 raw-byte route 往返。canonical root、selected raw path 和 private blob root 不进入公开 API、OpenAPI、IPC DTO、普通日志或 Agent Server。

Tauri 在 setup 中先启动 API child，经精确 loopback readiness 成功后把受限 API URL/agent principal 注入 Agent child；Agent ready 后，Tauri 以独立 memory-only runtime principal 调用固定 reconcile route，失败即不发布 ready。API data directory、`DATABASE_URL` 与原始 Workspace path 不跨到 Agent/WebView。`pick_workspace_folder` 仍是仅 Rust 侧调用原生 picker 的窄 command，WebView 只能收到安全 intent summary。

## Phase 2 Frontend UX 与 Project-bound Thread

Phase 2 已完成实现主线：Desktop 通过 public API catalog 选择 Project，初始空 Thread 的白色 Composer 下方显示低强调的 `ProjectPreflightBar`，它只保留项目选择、类型和紧凑恢复操作；对话开始后不再显示项目选择器。managed/linked create 与 relink 由 `components/chat/project-*` 组合，Thread adapter 创建/重试时写入并验证不可变 `project_id`/`workspace_binding_version`。Project picker 使用 Base UI Combobox，只有“新建项目”入口；它保持 catalog 原顺序，选中项只在原位高亮，项目多时列表可滚动，且不会定时关闭。创建 dialog 在提交前以零或一个 folder intent 决定默认位置的 managed create 或 linked create，managed create 需要项目名称，linked create 使用所选文件夹的安全 display name 且不再要求重复输入名称，整个流程不支持多文件夹。New 会将 draft selection 重置为空；inactive、unavailable、stale 或 busy 状态以可访问的中文原因禁用 Send。sidebar 仍投影同一个 assistant-ui Thread store，不创建第二个 history/cache/runtime。

Agent Server 由 Auth hook 强制 Project-bound Thread 和 runtime binding；Phase 3 readiness 为 ready 时，Project run 进入有界 snapshot → offline E2B `/workspace` → staged ChangeSet → API-owned apply 流程。busy、conflict、recovery required 或 credential/provider unavailable 均 fail closed。Tauri 每个 app lifetime 只在受控环境保存五类 memory-only token：API public、Tauri internal、API agent、Agent UI 和 Agent runtime；只有 API public 与 Agent UI token 可通过受控 connection DTO 到达 WebView，token 值和 raw workspace path 不进入文档、日志或 UI。

## Phase 3 有界 Workspace 同步与离线 E2B

Project graph 仅在官方 graph factory 的 run execution context 中创建 lease 与新的 E2B generation；普通 graph/schema/thread read 不产生远程资源。sandbox 固定 `secure=true`、`allow_internet_access=false`、1,800 秒且不注入环境变量，正常完成、取消、异常和 conflict staging 后都清理 exact generation。Agent 只处理 `/workspace` 相对路径与 bytes/hash，不接收本机 canonical root；api-server 在任何本机 mutation 前重新验证完整 staged result，并以 same-volume staging、single-file replace 与 durable journal 执行可恢复写回。crash/restart 只分类权威状态，不自动 resume、apply 或 replay；连接原 generation 或处理冲突必须经过显式 recovery action。

Desktop 的 `use-project-execution-readiness.ts` 通过 Agent Server 的认证 control API 读取安全 readiness/recovery DTO；生产 Send gate 不接受浏览器 fixture 标记。初始空 Thread 显示 Project 选择，已有消息后隐藏 footer，只在需要时呈现紧凑恢复操作。2026-09-11 的 real Tauri run 在一次人工 native picker 之后由 debug MCP bridge 完成交互，两次有界运行分别将测试文件从 `41\n` 写为 `42\n`、再写为 `43\n`，`workspace_revision` 从 1 递增到 3；详见 [验收清单](../apps/desktop/tests/e2e/project-execution-tauri-checklist.md)。

## Phase 5 Full Access 与 online E2B

Agent Server 现在以 profile/revision 冻结的 admission context 创建 generation：Ask/Auto
固定 `allow_internet_access=false`，Full Access 固定 `allow_internet_access=true`。每次
create 前写入 schema-v2 reservation/correlation，连接与恢复严格匹配 Project、binding、
lease、generation、network mode 和 profile revision；网络姿态 transition 先 quiesce、
kill-confirm 再提交 profile，cleanup ambiguity 保留旧 profile 并关闭 admission。online
generation 在 run 完成、异常、取消、unexpected interrupt、Full→Ask 与 startup reconcile
后都被 kill-confirm，不能复用或保留为 approval/idle generation。Full Access 仍受 hard
deny、normalization、action-bound permit、execution-attempt claim 和 Workspace scope 约束。

真实 live E2B 与 Tauri WebView 证据已通过；Frontend/Tauri 只显示严格 authority snapshot、
transition/recovery、warning 和风险视觉，不获得 sandbox id、credential 或 raw path。真实
busy UI 未强制（验收 harness 没有 production-safe lease hook），由 deterministic integration
tests 覆盖；Approval Card/user resume 后续已由 Phase 6 接通且不改变 Phase 5 owner。
Windows host execution、通用 MCP/RFEM production execution 与 installer 不由 Phase 5
证明。完整命令和限制见 [测试](development/testing.md) 与 [Phase 5 checklist](../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md)。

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

Desktop `typecheck`、Jest（26 suites / 102 tests）、focused ESLint、全量 Prettier、static build、browser-development Playwright 和 Gate 10 通过；广泛 `lint` 仅保留既有 `MyAssistant.tsx:192` hook 规则错误，`test:e2e` 为 11 通过、2 个既有失败（model-selector 重复文本、缺少用户提供的 public 资源）。测试结束后 3000、3001、8123 无监听。Phase 0B GO 已接受 ADR 0003–0006，并只授权另写 Phase 1 business vertical-slice plan；上述结果不构成生产 E2B、Project/Workspace、全局权限配置或审批 UI 已实现的证据。

2026-09-11 Phase 3 fresh evidence：所有自动化均在隔离测试资源上执行，未迁移或写入 operator 的正式 `opendesign` database。API full suite 为 `111 passed, 2 skipped`，Ruff（`src tests`）、mypy（42 source files）和 `uv lock --check` 通过；Agent full suite 为 `378 passed, 27 skipped`，另一次显式 billable offline E2B smoke 为 `1 passed in 55.06s` 并验证 owner 零残留。Tauri fmt、Clippy、test（library `28 passed, 1 ignored`，所有 integration target 通过）和 check 通过。Desktop typecheck、Jest（44 suites / 186 tests）、全量 lint/format、static build、标准 Playwright（15 passed）和 browser-mode Playwright（4 passed）通过，构建产物未包含 fixture marker 或 runtime/credential 名称。

同日 real Tauri development acceptance 使用独立 PostgreSQL 18.6 容器/数据库、Tauri app-local private data dir、真实 API/Agent child、真实 model 与 offline E2B。一次人工 Windows native picker 选择带 owner marker 的 OS 临时目录后，MCP bridge 完成 Project/Thread 选择和两次发送；本机精确 bytes/hash、revision `1 → 2 → 3`、两个 completed lease/两个 applied ChangeSet、空/非空 Project footer 条件及零远程资源均已核对。三次实现诊断 run 留下的 aborted lease 仅存在于随后删除的隔离验收数据库；成功清理后 private data dir 中无 `workspace-sync` 测试残留。完整命令、匿名测试 ID、安全 hash、人工边界与清理结果记录在 [Phase 3 real Tauri checklist](../apps/desktop/tests/e2e/project-execution-tauri-checklist.md)。这些证据不实现 Phase 4–6 的 permission profile、Approval Card、online generation、MCP/RFEM execution、production packaging 或 installer。

2026-09-11 Phase 4 fresh evidence：Ask/Auto application-global profile、冻结 admission/effective context、normalizer/policy、checkpointed permit、execution-attempt claim、Thread grant 和 reviewer terminal result 已接通；Tauri 仅无状态代理三个固定 profile command，Desktop 只呈现同一 authority mirror。Agent full pytest 为 `393 passed, 29 skipped`；隔离 PostgreSQL API full 为 `111 passed, 2 skipped`，Ruff format/check、mypy（42 source files）和 `uv lock --check` 通过；Tauri fmt/Clippy/test（`33 passed, 1 ignored`）/check、Desktop typecheck/Jest（`48 suites / 199 tests`）/lint/format/static build、标准 Playwright（`15 passed`）、browser-mode Playwright（`4 passed`）与 compatibility（`6 passed`）通过。真实 reviewer 为 `1 passed`，真实 offline E2B permission + Project execution 为 `2 passed`；所有 test-owned E2B、database role/database 与 app-private temp data dir 均已清零。真实 Tauri WebView/MCP 证明 Ask revision 1、Ask→Auto→Ask、stale conflict、Auto complete restart persistence 与 disabled Full Access；详见 [Phase 4 checklist](../apps/desktop/tests/e2e/permission-profile-phase4-tauri-checklist.md)。Approval Card/user resume 仍未实现（Phase 6）；online generation/Full Access transition 仍未实现（Phase 5）；MCP/RFEM production execution 仍未实现。api-server 与 Phase 3 offline Workspace owner 未改变。

2026-09-12 Phase 5 fresh evidence：Agent full pytest 为 `422 passed, 30 skipped`；显式 live offline/online E2B 与 permission gate 为 `3 passed`，独立 live reviewer 为 `1 passed`。隔离 PostgreSQL API 回归为 `111 passed, 2 skipped, 2 warnings`，Ruff format/check、mypy 与 `uv lock --check` 通过；Tauri fmt/Clippy/test（`33 passed, 1 ignored`）/check 通过。Desktop typecheck、Jest（`50 suites / 206 tests`）、全量 lint、production build、标准 Playwright（`16 passed`）、browser-mode Playwright（`5 passed`）和 approval compatibility（`6 passed`）通过。真实 Tauri WebView 已验证 Full warning/Cancel 零 mutation、确认后风险视觉、Workspace+HTTPS 在线 E2B、正常 eager-kill、同一 Project 的第二次 generation、restart persistence 与 Full→Ask；匿名验收记录见 [Phase 5 checklist](../apps/desktop/tests/e2e/permission-profile-phase5-tauri-checklist.md)。真实 busy transition 未强制（无 production-safe lease hook），由 deterministic integration tests 覆盖；完整 `pnpm run format:check` 仍只因未改动的 `apps/desktop/AGENTS.md` 失败，受影响源码/测试/清单均已单独通过 Prettier。Approval Card/user resume、MCP/RFEM production execution、host execution、installer 与 Windows production packaging 仍缺失；api-server ownership/schema 未改变。

2026-09-09 Phase 1 fresh evidence：`alembic upgrade head/current` 在 operator-managed PostgreSQL 18 得到 `0002_project_unavailable (head)`；API unit `39 passed`、integration `10 passed`、full `49 passed`（两条第三方弃用 warning），Ruff、mypy（36 source files）和 `uv lock --check` 通过。Tauri `cargo fmt --check`、Clippy、`cargo test`（18 passed、1 ignored）和 `cargo check` 通过；显式 live smoke 使用 Tauri production launcher、临时 app-data、真实 PostgreSQL 和内部 intent client 为 `1 passed`，并在退出后未发现该测试拥有的 Python/Uvicorn child。`pnpm tauri build --no-bundle` 生成 `OpenDesign.exe`；Desktop typecheck、Jest（26 suites / 102 tests）、Prettier 与 browser E2E（1 passed）通过，普通 E2E 仍是 11 passed / 2 known failures（model selector duplicate text、missing user public resource）。全量 `pnpm run lint` 连续两分钟无输出后仅中断本轮任务进程，未取得可报告的 lint 结论。Agent Server focused 为 `254 passed`，full 为 `289 passed, 9 skipped`。这不证明 production PostgreSQL delivery、installer、真实 WebView picker、真实 model、snapshot/E2B run、全局 permission profile 或 Approval Card；Phase 2 仍需单独计划。

2026-09-10 Phase 2 fresh evidence：当前变更已移除完成后不再需要的一次性 Thread Project 迁移 runtime、principal、状态轮询、sidebar 状态及其目录。Desktop `typecheck`、static build、全量 Jest（41 suites / 156 tests）、受影响文件 ESLint/Prettier 通过；全量 ESLint 两分多钟无输出后中断，未取得结论。Agent full 为 `296 passed, 11 skipped`；API full 为 `44 passed, 10 skipped`，其中 PostgreSQL integration 因未提供本轮 shell-only maintenance URL 而跳过；Tauri fmt、Clippy、test（library `24 passed, 1 ignored`，integration targets 通过）和 check 均通过。真实浏览器在 1376 × 872 下验证 Project Combobox 等待 3 秒仍保持展开、7 项列表可滚动、选中第 4 项后仍位于第 4 项、Escape 正常关闭且无页面错误。native picker secrecy、完整 create/link/relink 持久化、直接 forged run 与真实 send 仍未在本轮验证，因此 Gate 12 不宣称全量 `GO`。

2026-09-10 Tauri MCP bridge smoke：debug `OpenDesign` 通过 `127.0.0.1:9223` 连接已配置的 `@hypothesi/tauri-mcp-server`，应用回报 plugin `0.13.0`；bridge 成功读取 backend state、main window 和 WebView accessibility snapshot。smoke 后已停止 Tauri/MCP session，3000、2024、9223 无残留监听；这只证明开发态 bridge wiring，不证明完整产品 WebView 交互或 release capability。

2026-09-10 Project UX follow-up fresh evidence：同一 debug Tauri WebView 已通过 MCP 验证各 Project folder 可独立展开/关闭；Project picker 在 `focus-out` 后保持打开、在 outside press 后关闭，且操作区只显示“新建项目”。创建 dialog 显示项目名称与单一 folder selector；真实 Windows folder picker 已打开并按精确窗口 handle 取消，取消后 dialog 恢复可用，未选择 folder intent、未创建 Project。Desktop `typecheck`、全量 Jest（42 suites / 159 tests）和受影响文件的 Prettier 通过；`pnpm run lint` 及受影响文件的 ESLint 均持续无输出且高 CPU，已只中断本轮检查进程，未取得 lint 结论。真实选择 folder、create/relink 持久化、New 和有效 Project send 仍未在本轮写入性 Tauri 验证，因此 Gate 12 仍为部分 `UNVERIFIED`。

2026-09-10 Composer/linked Project follow-up fresh evidence：完成后续 Jest（42 suites / 159 tests）、`pnpm run typecheck` 与受影响文件 Prettier 检查；Tauri MCP bridge 连接 debug OpenDesign 后，accessibility snapshot、DOM 结构和截图确认初始空 Thread 的 `ProjectPreflightBar` 是白色 Composer 下方的独立、低强调承托层，背景无边框、无阴影，非操作性 gate 不再输出可见文字。选择已有 linked Project `新建文件夹` 后，项目栏显示项目名和“本地关联”；对话开始后不再显示该 footer。全量 `pnpm run format:check` 仅因未改动的 `src/AGENTS.md` 报格式问题，受影响文件 Prettier 通过。该结果确认当前 UI 位置和 linked selection 展示，不等于 Gate 12 全量 `GO`；native picker secrecy、完整 create/link/relink 持久化、重启幂等、直接 forged run 和真实 send 仍待验证。

2026-09-14 Phase 0–6 final audit：Phase 2 的上述 point-in-time `UNVERIFIED` 由后续 [Phase 3 real Tauri checklist](../apps/desktop/tests/e2e/project-execution-tauri-checklist.md) 中的真实 native picker、linked create/select、empty/nonempty preflight 和两次 Project-bound send 关闭；已完成并退役的 one-shot startup migration 没有当前进程可供重启实测，因此按 owner tests 与验收对象退役关闭，不倒推为后续实机观察。Phase 5 的 live offline+online E2B、kill-confirm、持久 Full Access 视觉和零残留已在 2026-09-12 实机记录，真实 busy transition 按原计划保留 deterministic integration evidence，不增加 production bypass。当前最终非 live 回归：Agent Server `490 passed, 41 skipped, 1 warning`；disposable-PostgreSQL api-server `407 passed, 8 skipped, 2 warnings`；Desktop typecheck、Jest `71 suites / 276 tests`、lint、static build、standard Playwright `27/27`、browser-mode `15/15`、approval compatibility `6/6`；Tauri fmt/Clippy/test/check。Phase 0/0B–6 因此在原 Spec 的开发环境范围内全部完成；production release readiness、任意硬杀 durability 和 Spec 外能力继续单独判断。

2026-09-06 开发基线验证：Desktop `typecheck`、全量 Jest（22 suites / 87 tests）、`lint`、`format:check` 和 Next static build 通过；production `out/` 不包含 `http://127.0.0.1:2024`。独立 browser-mode Playwright 通过，验证真实 browser lifecycle client 与 deterministic LangGraph fixture 的历史加载、Composer 和流式回复。标准 `pnpm run test:e2e` 的 5 条 Chat/Typography 用例通过；仅 `apps/desktop/public/` 没有用户提供的真实资源这一既有门禁失败。主 Agent Server CORS 真实预检允许 `http://localhost:3000`，并拒绝 `https://example.com` 与 `Origin: null`；Agent Server focused pytest 为 224 通过，完整 pytest 为 240 通过、4 跳过。真实双终端 `dev:browser` smoke 已加载实际历史并显示可用 Composer，真实 `pnpm run tauri dev` smoke 启动 `desktop.exe` 与 Tauri 管理的 Agent Server，`/ok` 返回 200；两次 smoke 停止后无残留监听。真实 model 消息、完整 Tauri WebView 对话、RFEM instance 和 production installer 未在本轮验证。文档检查与最终 `git diff --check` 在本轮收尾时执行。

2026-09-07 Todo 接入验证：Desktop `typecheck`、全量 Jest（26 suites / 102 tests）、`format:check` 和 Next static build 通过；Agent Server focused pytest 为 225 通过，完整 pytest 为 241 通过、4 跳过，包含 Todo 工具与进程重启后的 checkpoint 恢复。4 条 Todo Playwright 通过，覆盖状态流、悬停/点击/键盘、会话切换、刷新、取消/失败、定位、窄窗口和长列表滚动。

为保留用户正在运行的 3000 服务，Playwright 在忽略目录中的源码副本与 3100/8123 独立服务运行；测试副本仅调整开发 asset origin、Turbopack root 和 Tailwind 扫描 base。全量 13 条用例为 10 通过、3 失败：模型选择用例的精确文本断言、缺少真实 public 资源，以及 Typography 固定要求 3000 origin；使用任务开始时的 Thread 源码复测，模型选择断言同样失败。默认 `lint` 的依赖图预计算长时间未结束，使用官方性能选项 `--rule 'import/no-cycle: [error, {ignoreExternal: true, disableScc: true}]'` 后，全量检查报告已有 `MyAssistant.tsx` 的 `react-hooks/set-state-in-effect` 错误；本次涉及文件的 focused ESLint 为 0 error、2 条官方 Thread 原有图片 alt warning。上述既有代码、门禁和仓库 lint 配置保留，真实 model 与 Tauri WebView Todo smoke 未验证。

详见 [当前架构](architecture/overview.md)、[开发环境](development/setup.md)、[测试](development/testing.md) 和 [Desktop 架构](../apps/desktop/docs/architecture.md)。
