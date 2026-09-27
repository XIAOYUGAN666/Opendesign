# Agent Server 架构

最后核实：2026-09-26

作用域：`apps/backend/agent-server`。本文只记录当前 Agent Server 的 LangGraph 实现；目标系统形态见仓库级 [目标架构](../../../../docs/architecture/target-architecture.md)。

## 责任与组装

Agent Server 拥有 LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection、interrupt/resume，以及 Phase 3–5 Thread-scoped offline/online E2B lifecycle、profile transition 与后台 reconciliation。`langgraph.json` 从 `app/agent/agent.py:agent` 导出 graph；`app/agent/params/assembly.py` 是 `create_deep_agent(...)` 参数的唯一聚合入口。参数 package 按官方 extension point 组装 model、tools、system prompt、middleware、skills、memory、permissions、backend、context schema 和 subagents。

Agent Server 不安装、启动或监管 MCP Provider，不拥有 Desktop UI 或 Provider process lifecycle。它通过受 runtime credential 保护的 Host snapshot 接收插件描述，用官方 `langchain.mcp.MCPAdapter` 与 FastMCP 4 单连接 ClientGroup 消费经校验的 loopback Streamable HTTP endpoint；Provider 的 tool schema 和外部软件 error 仍由 Provider 拥有。首个签名 Dlubal RFEM artifact 已通过真实 Host attachment，后续插件仍须分别提供发布和真实工程软件证据。

## Phase 4 permission boundary（已接通）

[ADR 0012](../../../../docs/architecture/adr/0012-gate-model-tools-with-action-bound-permits.md) 规定 Phase 4 的 Agent Server owner：application-global profile、冻结的 admission ticket/effective run context、normalized action identity、reviewer terminal result、Thread grant、single-use permit 与 execution-attempt claim。profile 只位于 `("application", "permission-profile")/current`；run-scoped effective context、pending approval、evaluation、permit、grant 与 review attempt 只位于 Thread checkpoint；execution-attempt claim 只位于 Agent Server Store。api-server 继续拥有 snapshot、lease、ChangeSet 和 apply journal，Provider 继续拥有实际 tool schema 与外部 side effect。

当前实现使每个 model-visible action 依次经过 normalization、hard deny、policy、human/automatic review、checkpointed permit 和 immediate execution gate；副作用会先写 execution-attempt claim。Tauri 只能以私有 control credential 代理固定 profile routes，Frontend 只能呈现同一 authority mirror；二者都不保存 profile、grant、permit 或 Store state。2026-09-12 的 full suite、real structured reviewer 与 real Tauri acceptance 是 schema-v2 Project-keyed lifecycle 的历史证据；当前 schema-v3 的真实 E2B 验收范围见下文，真实 Tauri 尚未复验。

## Phase 5 online generation 与 profile transition

`app/project_runtime/sandbox/` 将 `ask_user`/`auto_review` 映射为 offline generation，
将 `full_access` 映射为 online generation。当前 schema-v3 reservation/correlation 按
Project、Thread、binding、generation、network mode、profile revision 和 Template fingerprint
校验；ambiguous create 只按精确 marker 发现，不扫描或接管无主资源。online generation
在正常完成、异常、取消、unexpected interrupt、退出 Full Access 和 startup reconcile 后
kill-confirm，绝不进入 idle/approval retention。

涉及网络姿态的 profile transition 由单进程 admission coordinator 先关门，并在清理确认后
才提交新的 Store record。Store/远程状态不确定时保持旧 profile、进入 recovery-required
并阻止新 run；Tauri/Frontend 只收到严格 transport snapshot，不获得 generation id、credential、
raw path 或 control state。API server 的 Workspace/lease/ChangeSet ownership 与 MCP Provider
discovery 边界不变。

2026-09-12 的 live E2B/Tauri 验收覆盖旧 schema-v2 Project-keyed 路径。当前缺少有效实测
`TASK_SANDBOX_RETENTION_POLICY_JSON` 时仍可按需创建，但后台确认安全结算后立即回收，
不启用空闲保留或应用侧并发上限。2026-09-24 的真实 E2B 验收覆盖 schema-v3 联网
Thread task 的创建、命令执行、完成后 kill-confirm，以及无保留策略时旧版待清理实例的
身份核对和回收；离线/联网姿态与网络访问另经真实 E2B 验证。这些验收使用测试 API、
内存 Store 与测试同步器，尚未覆盖真实 PostgreSQL、profile transition 或 native Tauri。

## Phase 6 approval resume（已接通）

`app/agent/params/middleware/approval/interrupts.py` 是公开 schema-v1 的 typed source；
safe display 与 grant digest 不包含授权规则。response 只携带真实 interrupt id 与原序
`tool_call_id/option_id`。HTTP middleware 在读取 body 前验证 UI bearer，并通过内部
`ApprovalStateClient` 重新读取当前 Thread；拒绝 stale、重复、缺项及状态注入。官方
protocol-v2 `input.respond` 不提供 durability 参数，因此通过该入口且完成校验的 response
会在 Agent-owned boundary 内转为官方 `/threads/{thread_id}/runs` contract，并固定
`durability="sync"`；Frontend 仍只提交 interrupt target 与 ordered decision response。
决定请求最多 64 KiB；包含 transcript/tool results 的内部 state response 单独限制为
8 MiB，超限返回 `APPROVAL_STATE_UNAVAILABLE`，不降级为无审批或放行。
同进程 claim 是并发边界，不是分布式 CAS；checkpoint 与 ExecutionGate Store claim
仍是 durable decision/side-effect 边界。

`open_project_execution` 在 snapshot/create/seed 前识别 pending approval；
`ApprovalResumeResolver` 核对当前 binding、冻结 Ask/offline context、interrupted lease
及原 mapping 后仅允许 `ProjectExecutionSession.reconnect`，不创建替代 generation。
无效或缺失状态 fail closed。跨服务、live E2B harness 与真实 Tauri 用户审批路径均已
运行；真实 WebView 覆盖 Thread grant、受控重启 hydration/same-generation reconnect 与
快速重复提交。Phase 6 于 2026-09-14 按受控生命周期边界完成。任意硬杀、断电或主机
崩溃时，本地开发 in-memory runtime 的后台 file flush 尚不能保证最后 checkpoint 已落盘；
该保证属于独立的 production-persistence 范围，需要 PostgreSQL-backed、production-like
Agent Server persistence/lifecycle 与故障注入验收，不能从 Phase 6 受控重启证据推导。

## Turn activity presentation state（已实现）

`TurnActivityMiddleware` 是每个 user turn 的 activity identity、时间和 terminal state owner。
它在 approval middleware 之后运行，使用 middleware state channel 和官方 `ui` reducer 保存
运行态，并把稳定 boundary UI message 绑定到精确的最后一个 tool-calling `AIMessage`。审批
interrupt 前 checkpoint 已包含 activity；匹配的 resume 延续同一 activity，不接受 Frontend
提供 identity、时间或完成状态。tool observation 更新 server-owned call 状态，正常 graph
boundary 才产生 terminal `elapsedMs`；异常、取消、硬杀、stale 或 ambiguous slice 不伪造完成。

展示链为：Agent middleware state/checkpoint → 官方 ui reducer/boundary message → LangGraph
SDK/`useStreamRuntime` → assistant-ui data part/state hook → Desktop message partition → Timeline、
Tool Call 与 Thinking Indicator。审批 decision 仍由既有 `ApprovalPresentation` 和 Phase 6
resume contract 独占。当前 pytest 覆盖 contract、middleware 顺序、tool 状态和 terminal
boundary；真实 Tauri、production persistence 与外部 Provider 是独立验收门禁。

## Runtime Context 与 model

`AgentRuntimeContext` 是 strict schema，当前字段为 `model`、`reasoning_effort`、`web_search_enabled` 和 `user_time_zone`。Desktop 将 Composer 的 `runConfig.custom.model` 与 `reasoning_effort` 通过 assistant-ui LangChain transport 发送为 LangGraph configurable runtime context；permission profile 绝不属于这个 client-controlled context。model catalog 与 provider credentials 仍只由 `app/agent/params/model/` 和本项目 `.env` 管理，不提供模型目录 endpoint 或前端 snapshot。unknown model/unsupported reasoning effort 会 validation failure，不 silent fallback。

## Thread、checkpoint 与持久化

thread、message、run、checkpoint 的权威 state 由 LangGraph Agent Server runtime 管理，Frontend 只经 `@langchain/langgraph-sdk`/HTTP 和 assistant-ui runtime 访问。集成测试实际启动标准 LangGraph CLI，在进程停止后用相同工作目录重新启动，并验证原 thread、user message 和 deterministic answer 仍存在；持久化目录是 server-owned `.langgraph_api`。Frontend 不复制该 state，也不将 message store 写进浏览器 storage。

Runtime conversation boundary 采用官方 `@assistant-ui/react-langchain` 的 `useStreamRuntime`，由 assistant-ui 负责 thread/message/run presentation；Retry 后由 authoritative Agent Server state hydration 恢复，不自动重新提交用户消息。deterministic multi-chunk/fault/release 流程仅属于 E2E fixture，不是生产 graph 的 streaming protocol 改造。

## Phase 2 Project-bound Thread

`app/projects/thread_binding.py` 定义 `project_id` 与 `workspace_binding_version` 的严格 metadata contract。`app/security/auth.py` 在官方 Auth hook 中要求 UI 只能创建、搜索、读取和更新已绑定且经 api-server 重新校验为 active/available 的 Thread；Project 与 binding version 不可重指派。Agent 通过 `agent-internal` API route 验证 Project runtime binding，不直接访问 Project database 或 workspace path。

Phase 2 的 immutable metadata 与 authorization 继续作为 Phase 3 的 run prerequisite；binding inactive/unavailable/stale 或 metadata mismatch 均在远程资源创建前拒绝。

## Phase 3 offline Project execution

`open_project_execution()` 在 graph factory 创建图时验证 Project/binding、permission profile 和当前 Thread，但不创建 E2B、WorkspaceTask 或 run lease。`ProjectRunScope` 向 `create_deep_agent(...)` 传入一个实现官方 Deep Agents `SandboxBackendProtocol` 的预构造 backend 实例；第一次访问 Project 工作区的文件或 shell tool 才通过 `ensure_workspace()` 打开该 Thread 的 task/lease，并创建或连接它自己的 E2B generation。`/skills`、`/memories` 等 CompositeBackend 本地挂载读取不触发 E2B。纯回答与不需要文件环境的 MCP 工具也不等待 E2B。

新 generation mapping 以 Project、Thread、binding、permission revision、network posture 与 Template fingerprint 校验；同一 Thread 的后续消息可以复用匹配的热实例，不同 Thread 绝不连接对方的活实例。创建使用锁定的官方 `AsyncSandbox`；已配置有效 manifest 时使用版本化 E2B Template，否则使用 SDK 默认环境及固定内部映射标识。文件/命令仍委托给官方 `langchain_e2b.AsyncE2BSandbox`。安全姿态不兼容、binding/template 改变、credential 或 owner 缺失时 fail closed；测量 policy 缺失只关闭空闲保留和应用侧并发上限。

`WorkspaceSynchronizer` 将 api-server 的 snapshot 与 Thread overlay 增量同步到 `/workspace`，只接受受限相对路径及逐项 bytes/hash；Agent 永远不接收 canonical Windows root。完成时先停稳会写入 workspace 的命令，再将安全结果 seal 到私有 overlay，由 api-server 的 ChangeSet/journal 做路径级冲突校验和本机提交。跨 Thread 改动可以并行准备，不同文件可以提交；同路径冲突保留为可导出/恢复结果。

Agent state Store 中的 schema-v3 mapping 由单一 Agent 生命周期 owner 读取与更新；启动和周期 reconciler 按精确 mapping、Thread checkpoint 与 api-server lease 分类。活动任务、未决审批草稿、未知状态和安全姿态不匹配的实例不会被误杀。正常结束的 offline 实例进入 idle，有实测 policy 时达到对应 grace 后由后台 kill，否则在下一轮安全调和时 kill；online 实例不进入 idle 保留。清理失败只影响后台重试，不延迟已持久化的任务终态。旧 Project-keyed mapping 只由 legacy reconcile 精确处理，绝不转交新 Thread。

审批 checkpoint 使用同一 logical run/interrupt identity 引用 api-server 私有草稿；恢复前重验 Thread、Project binding、权限和动作身份。实例可被回收并从 Template 重建，但已 claim 的 MCP/工程软件副作用不自动重放。control API readiness 按所选 Thread 返回 binding 与 actionable workspace conflict/recovery；没有沙箱恢复、清理或放弃路由，provider 生命周期细节留在 Agent 内部修复。

## Todo 状态

`create_deep_agent(...)` 默认装配官方 `TodoListMiddleware`，无需在应用 middleware 列表重复添加。`write_todos` 整体替换 `state.todos`；官方 Todo 字段为 `content` 和 `status`（`pending/in_progress/completed`）。Todo 属于 thread/checkpoint state，出现在 graph 输出 schema 中，但不作为普通消息输入字段。

Desktop 通过现有 LangChain Runtime 的 `useLangChainState("todos")` 读取当前根 graph 的状态，不重建工具参数、不汇总 subagent 的独立计划，也不保存第二份 Todo。`tests/agent/test_todos.py` 用真实官方 middleware 和确定性 model 验证工具选择、流式状态、列表替换和 checkpoint；进程重启验证沿用 integration persistence test。确定性验证不证明真实模型一定会为每条请求创建计划。

## MCP 与 approval

`app/agent/plugin_runtime/` 拥有 process-local registry、30 秒 monotonic lease、Host revision/generation、drain/in-flight 和 immutable run catalog。旧文件发现与旧 middleware 已删除。Host routes 只接受严格的 `http://127.0.0.1:<port>/mcp` 与不序列化的 generation bearer；调用不使用环境 proxy 或 redirects。首次 attachment 使用 `cache_mode="refresh"` 校验完整工具摘要，实际 run 内用 `cache_mode="use"` 重新验证；每个 connector 单独失败、单独释放连接。introspection 不访问 Provider。

工具偏好使用官方 SDK Store namespace `("plugin-runtime", "tool-preferences")`，只有 runtime principal 可访问精确 connector key，UI 经固定 custom routes 使用它。generation、目录摘要、参数和偏好 revision 进入 action digest；已有审批通过后才进入 Plugin gate。drain 拒绝新调用，撤销中的在途成功结果降为 `resultUnknown`，不自动重放。`always_allow` 是偏好值，不绕过现有全局 action-bound policy/permit；`block` 优先拒绝。诊断仅提供 MCP fresh discovery、RFEM health 与 application-info 固定读操作，不暴露 raw Provider 结果。请求/响应使用 Pydantic authority，契约由 `scripts/export_plugin_runtime_openapi.py` 生成。

当前新插件测试包含真实 in-process FastMCP 与 loopback Provider process discovery、审批前零 dispatch、generation/selection/drain 边界；签名安装包、Tauri Host、真实 RFEM 工程操作及完整 Desktop UI 验收仍缺失。

`ApprovalPolicyMiddleware` 对 Deep Agents built-in file/execute、application internal action 以及启用时的 runtime MCP tool 使用同一 normalizer。`("application", "permission-profile")/current` 是唯一 profile record；旧 `("approval", "settings")` 和 tool-wide policy/grant namespace 不被 runtime 读取。human decision 只接受 server-held action batch 的 `deny | once | thread`，而 automatic reviewer 的 denied/failed/timed-out/aborted outcome 不会降级为人工批准。`scripts/migrate_permission_profile.py` 默认 dry run，只有 `--apply` 才会为缺失新记录初始化 Ask；它不删除历史 Thread/message/checkpoint，也不迁移旧 mode 或 tool-wide grant。

## 参数与扩展边界

skills 和 memories 是只读 instruction resources，不是 Python callable tools；filesystem backend 禁止 Agent 修改其挂载内容。技能不再从仓库源码目录直接挂载。Tauri Host 以私有 runtime principal 向固定 `/skill-runtime/host-snapshot` 发布带 generation、revision、摘要和有界文件内容的快照；Agent 校验并拥有启用状态。UI principal 只能读 `/skill-runtime/status` 和提交指定技能的启用更新。每次新 run 捕获当时已确认启用的不可变 `/skills/` 内容根，同 Thread 后续 run 由官方 SkillsMiddleware 替换机制刷新技能元数据；旧 run 保留其旧快照。Agent 重启后在 Host 新快照到达前不采用旧启用内容。本机导入需要 Host 显式信任；Provider 的 tool/approval 权限不由技能扩大。当前 parent registry 只装配只读 `knowledge-researcher`；旧 Neo4j 子代理、专用测试和直接依赖已从当前工作树移除，没有运行时回退。新增能力应继续使用官方 LangChain/LangGraph/Deep Agents/`langchain.mcp.MCPAdapter` extension point，避免 custom workflow router 或 shared backend project。

`knowledge-researcher` 的独立构造已置于 `params/subagents/knowledge_researcher/`：固定 Luna model、LangChain `create_agent` runnable、一个仅向 model 暴露 `query` 的 search tool、server 注入的全局知识库 scope、180 秒期限和 child-local evidence/result validator。它只通过已认证 internal API 读取检索证据，不接收 Qdrant credential、collection 管理权或 artifact locator。检索证据的可选 `page_range` 按原始 0-based 页索引校验并显示完整跨页位置，parent citation UI data 传递同一页范围，旧单页引用仍兼容。视觉证据只在当前 child model call 的私有临时 message 中传递，不进入 tool/checkpoint/trace 的持久 payload；parent 使用真实 task result 的 evidence ID 校验引用并输出受限 citation UI data。Responses API 最终 text block 使用 LangChain message text 投影做引用校验，同一有效 ID 的多次正文引用只生成一张证据卡，未知或跨 snapshot ID 仍 fail closed。普通和 Project parent 已只注册此 child，旧 Neo4j 专用 source/test 与直接依赖已从开发工作树移除；真实 Luna 合成视觉及合成 parent→child fixture 已通过。API Server 对 GB/手册双 PDF 的隔离发布和 27 次 scoped retrieval 已通过；另一次隔离原生 Tauri Project 运行中，真实 child 完成 `search_knowledge` 后父代理根据 GB 55001-2021 PDF 第 13 页表 2.2.2-1 回答普通房屋和构筑物设计工作年限为 50 年，子代理完成卡片出现在父 AI 消息内。但复核发现正文把 PDF 第 54 页赋给 `[E2]`，UI 中 `[E2]` 实为第 3–4 页、`[E3]` 才是第 54 页；因此该原生运行证明传输/展示路径，不能算引用正确性的验收。child 与 parent 现按真实 ledger 对邻近 `[E<n>]` 的显式 PDF 页及 0-based `page_index` 做 fail-closed 校验；仍需在更新后的 native graph 上复测。这不证明多题答案质量、版本变更、生产部署或持久会话验收，闭环发布门槛仍未达到。

前述“仍需复测”是首次 GB 原生运行后的时间点结论。2026-09-16 更新后，子代理保留原问句→证据不相关时以已知文档、章节、构件和术语改写的 agentic retrieval，不向 query 预填未知答案；同一 Qdrant 点因查询不同造成的向量分支及水合 MIME 变化不会被误判为原文冲突，但 identity、摘录、版本和 PDF 页仍须一致。父代理只读知识库路径先直接委派，不运行本地命令，`cited_evidence_ids[i]` 与仅包含已引用项的 `evidence[i]` 一一对应，数组位置不是 E 编号。一次真实 Luna→测试专用 API→已发布隔离库的手册问答，以及随后真实 Tauri Project 父代理→子代理→API/Qdrant→Frontend 运行，均返回 GB/T 50708-2012；原生 [E3] 卡片来自手册 PDF 第 24 页，另一手册证据 [E5] 亦为该页，[E4] 来自 GB 55001-2021 PDF 第 61 页并明确不作为本题依据。这关闭了一个新样本的出处核对，不追认旧错页回答。`ApprovalStateClient` 的官方 Thread state 自读仍 fail closed，仅将开发态 cold graph 的读取超时有界延长；`langgraph_runtime_inmem` 首次 transport timeout、重启后历史回放及一次完成 lease 的消息缺失仍属未验证/不稳定，不能宣称持久会话或生产可用。

2026-09-16 冷启动审批读取补充：上段所述仅延长超时是改动前的运行证据。后续原生复测再次给出手册 PDF 第 24 页正确答案和父 AI 消息中的完成子代理卡片，但仍观察到一次非读取类 `transport_timeout`。当前 `ApprovalStateClient` 对官方幂等 Thread state GET 的任一 `httpx.TimeoutException` 使用新 HTTP client 最多重读一次当前 state；超时种类按固定类别安全记录，每次读取均有界，第二次超时或其他传输/状态错误继续闭锁，不使用缓存。读取、连接超时及非超时错误的确定性注入测试已通过。扩展后的单次原生冷启动实测记录同一请求先发生 `connect_timeout`，随即新鲜官方 state GET 返回 200，之后子代理成功，父代理再次回答 GB/T 50708-2012 并引用手册原始 PDF 第 24 页。这证明此样本的有界恢复，不证明多次冷启动或历史会话稳定。

## 验证

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
$env:RUN_PERMISSION_REVIEWER_LIVE_TESTS = "1" # opt-in; requires a configured reviewer credential
uv run python -m pytest -q -m live_permission_reviewer tests/live/test_permission_reviewer.py
Remove-Item Env:RUN_PERMISSION_REVIEWER_LIVE_TESTS
$env:RUN_E2B_LIVE_TESTS = "1" # 仅在 E2B_API_KEY 已存在时；会产生 hosted compute 费用
$env:RUN_E2B_ONLINE_LIVE_TESTS = "1" # Phase 5 online generation；会产生 hosted compute 费用
uv run python -m pytest -q -m "live_e2b or live_e2b_online" tests/live/test_e2b_project_execution.py tests/live/test_e2b_permission_gate.py tests/live/test_e2b_online_generation.py tests/live/test_task_sandbox_lifecycle.py
Remove-Item Env:RUN_E2B_ONLINE_LIVE_TESTS
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

集成 persistence test 位于 `tests/integration/test_agent_server_persistence.py`。Phase 3 deterministic integration 另覆盖不同 Project 并发、同 Project race、冲突、取消/partial failure、Agent/API crash recovery、relink invalidation 与 credential/provider failure；Phase 5 deterministic/live tests 另覆盖 online creation、generation rotation、correlation discovery、profile transition/recovery 与 eager kill-confirm。Project binding、Auth、Desktop/Tauri、online E2B 与人工 native picker 边界见仓库 [测试](../../../../docs/development/testing.md)。Approval Card/user resume 已由 Phase 6 接通；MCP/RFEM production execution 仍保留各自范围与证据边界。
