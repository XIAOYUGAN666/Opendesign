# OpenDesign 权限管理重构讨论稿

状态为提案，未批准、未实施。本文同时保存当前目录盘点、两套上游的源码证据、备选方案和推荐方案的目标目录。目录树是职责和迁移映射，不是已存在的文件，也不是实施计划。

## 1. 先把三个问题分开

1. **允许做什么**。哪些文件、网络目标、已注册 MCP 工具和工程软件对象在此次运行范围内，哪些永远禁止。
2. **谁能决定例外**。硬规则直接允许或拒绝。可审批的动作再交用户或独立 reviewer。一次批准不是打开整个环境的开关。
3. **在哪里、怎样强制执行**。E2B 远端执行、Business API 本机提交和工程 MCP 调用是不同执行面。审批不是隔离，远端沙箱也不会保护在本机运行的工程软件。

目标是保留一个可理解的选择器，同时让切换审批人、改变联网范围、启用本机执行成为不同的产品决策。首版不开放任意 Windows shell，不做可编程命令前缀规则，不复制 Codex RPC，也不把工程软件调用搬进 E2B。

## 2. 当前 OpenDesign

| 截图档位 | Agent Server 当前策略 | 它不意味着什么 |
| --- | --- | --- |
| 请求批准 `ask_user` | 新运行使用 offline E2B。满足基线的文件操作和只读动作不逐次问，其他可审动作送人工 HITL。 | 不是每个调用都问，也不表示 Agent Server 或已注册 MCP 都断网。 |
| 帮我批准 `auto_review` | 与人工档共享 offline E2B。符合条件的动作给独立的结构化模型 reviewer。失败、超时等不自动放行，也不静默改走人工；显式规定人工的工具仍走人工。 | 不等于 DeepSeek Harness，也不等于 reviewer 可以执行动作。 |
| 完全访问 `full_access` | 新运行切换到 online E2B，已注册、已归一且在边界内的普通动作不走默认审批。插件 `block`、`prompt`、`writes`、工具身份、Web 开关和硬规则仍生效。 | 不解除 E2B，不授予 Windows 整盘、本机 PowerShell、额外 MCP 或凭据。 |

`ApplicationPermissionProfile` 保存在 Agent 的 Store，首次与 reset 是 `ask_user`。Tauri 经独立内存 control credential 只代理固定 GET/PUT/reset，无策略副本。Desktop 只持已确认的权威投影、风险提示和交互状态。保存版本影响新运行，进行中或待审批的运行使用冻结值。默认设置切低不等于实时撤销旧运行的联网能力。

当前主链为 `graph main → EffectiveRunContext → ActionNormalizer → PermissionPolicy → allow / human / review / deny → ExecutionGate → 对应执行面`。动态 MCP 在调用前另外复核实际安装、工具 schema 指纹及现行启用状态。模型不签发 permit。独立 reviewer 当前用 `deepseek-flash` 和 JSON 结构化输出，输入为经脱敏的用户意图与动作，结果不进入公开流。人工沿官方 LangGraph HITL interrupt/resume 提交，服务端核对完整、有序、本轮的 pending action 后才恢复。UI 同时展示单次允许、拒绝和服务端声明的“本对话允许”。后者当前签发的是有版本的精确动作授权，不是任意 `shell` 前缀。现行 schema-v2 按 Thread、Workspace、binding、profile/policy revision 和 descriptor 匹配，**不绑可回收的 E2B generation**。紧绑定恢复需要的环境身份仍由 Workspace 执行和 resume owner 校验。旧 ADR 0006 含早期 generation 语义，与现行 ADR 0012 和代码不一致，不能据其实现新版。

`ExecutionGate` 在副作用前验证 permit 并 claim，识别已完成的重复；调用后无法确定状态会记录 `unknown`，不得靠重放“确认”已经发生的操作。这不是对任意外部系统宣称 exactly-once。当前 shell 归一化对少数精确匹配的只读命令走只读分支，其他命令保守标为 `destructive`，不具备 Codex 命令规则那样的粒度。文件工具的路径校验和 Deep Agents 的只读挂载权限也不能外推成对任意 shell 命令的逐路径判定。工程写不随 E2B 或 Workspace 文件授权一起放行。见 [归一化](../../../apps/backend/src/agent/approvals/normalizer.py)、[策略](../../../apps/backend/src/agent/approvals/policy.py)、[执行门](../../../apps/backend/src/agent/approvals/gate.py) 和 [E2B 生命周期](../../../apps/backend/src/agent/workspace/sandbox/lifecycle.py)。

### E2B 当前怎样管理

1. 先验证已有 Thread/Workspace/binding 与默认策略。仅实际需要 Workspace 文件或 shell 时，获得该 Thread 的 Workspace task 和短 lease，再创建或连接 E2B。纯对话不需要先开 VM。Sandbox 模板包含基础工具，不是项目数据事实源。
2. Agent Server 按 Workspace、Thread、binding、profile revision、network mode、template fingerprint 约束 generation，持有私有映射、远端身份验证、按 owner 的锁和后台回收。创建时显式指定 `secure=True` 与 `allow_internet_access`。同一 Thread 才可复用匹配的 offline generation，普通空闲保活还依赖有效的 retention policy 与容量。online 不作为无任务的保活资源，终态或失败按照生命周期执行精确 kill/确认与补偿，绝不借清理重放工具。`secure=True` 不是对文件目录、任意工具或公网访问的笼统担保。
3. Business API 持有本机根路径、base snapshot、Thread overlay、changeset/apply journal 和文件写入锁。E2B 拿到的是受控传输的工作副本，不是 Windows 盘符挂载。“offline”是 E2B 无公网出站，不是项目文件不上传到 E2B、模型不调用远端或 Agent Server 完全离线。确认选材、同步、保留期和密级时要用这套含义。
4. 读取网页另走 Agent Server 的 gated web tool，不临时打开 shell 全网。MCP 是 Agent Server 与已注册 connector 的另一条链，受安装/身份/配置及工具 gate 约束，MCP 或工程软件失败由实际 owner 给出安全错误类别。

当前实现和历史/现行验收边界见 [Agent 架构](../../../apps/backend/docs/agent.md)、[桌面架构](../../../apps/desktop/docs/architecture.md)、[当前状态](../../status.md)、[ADR 0012](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)、[ADR 0015](../../architecture/adr/0015-use-thread-scoped-execution-environments.md)、[Web ADR](../../architecture/adr/0018-use-gated-model-independent-web-tools.md)、[MCP ADR](../../architecture/adr/0019-use-agent-owned-plugin-runtime.md) 和 [E2B 出站网络文档](https://docs.e2b.dev/network/internet-access)。

### 当前项目结构盘点

范围包括应用默认策略、审批和恢复、实际 tool dispatch、工作区执行和写回、窗口及控制凭据、MCP 配置和执行校验、契约与验证。不包含无关 OS 文件 ACL、操作系统设置页和普通业务 CRUD。`*` 表示该目录内对应族文件。

```text
apps/backend/
├─ langgraph.json
├─ src/agent/
│  ├─ permission_profile/{types,repository,service,composition}.py
│  ├─ approvals/
│  │  ├─ {types,normalizer,policy,reviewer,grants}.py
│  │  ├─ {factory,middleware,interrupts,presentation,redaction}.py
│  │  └─ {gate,audit,state,state_client,web_dispatch}.py
│  ├─ runtime/{run_context.py,context/{schema,factory}.py}
│  ├─ graphs/{main,assembly,composition,coverage}.py
│  ├─ graphs/{backend,permissions}/factory.py
│  ├─ middleware/{factory,run_activity}.py
│  ├─ workspace/
│  │  ├─ {lazy_backend,resolver,session,approval_resume,thread_binding}.py
│  │  ├─ {environment,recovery,workspace_draft,types,timing}.py
│  │  ├─ {api_client,api_server_client,http_client,thread_client}.py
│  │  ├─ sandbox/{e2b,lifecycle,repository,owner_lock,policy,reconciler,discovery,template}.py
│  │  ├─ middleware/{factory,middleware}.py
│  │  └─ filesystem/{sync,manifest,helper,file_capture}.py
│  ├─ attachments/sandbox_inputs.py
│  ├─ tools/                                    # 模型工具和 Web 调用实现
│  ├─ subagents/{collaboration,knowledge_researcher}/  # 子任务及继承范围
│  └─ plugins/
│     ├─ {composition,service,run_scope,discovery_contract}.py
│     ├─ admission/{catalog,journal,run_scope,tools}.py
│     ├─ configuration/{model,package_settings,service,store}.py
│     ├─ mcp/{credentials,declaration,discovery,installed,oauth*,session_pool,transport}.py
│     └─ package/{manifest,trust,installed}.py + resources/
├─ src/interfaces/langgraph/
│  ├─ {app,auth,route_auth,lifespan,run_requests,approval_resume,thread_execution_contract}.py
│  └─ routes/{permission_profile,thread_execution,workspace_runtime}.py + plugin_management/
├─ src/modules/workspaces/                      # Business API owner
│  ├─ {internal_routes,routes,models,schemas,sync_schemas,service}.py
│  └─ filesystem/{snapshot,task_overlay,changeset,apply_journal,blob_store,path_policy,write_lock,limits,task_expiry}.py
├─ migrations/versions/                        # workspace tasks / overlays / leases
├─ scripts/{export_approval_contract,migrate_approval_store,export_plugin_runtime_openapi}.py
├─ schema/                                     # 生成契约
└─ tests/
   ├─ agent/test_{approval*,application_permission_profile,permission*,dynamic_plugin_approval,official_approval_compatibility,attachment_sandbox_inputs,workspace_approval_resume,workspace_sandbox*,sandbox*,task_sandbox*,e2b*,web_approval}.py
   ├─ integration/agent/test_{approval_execution_flow,permission_profile_restart,collaboration_approval,plugin_runtime_discovery,local_plugin_runtime,file_change_roundtrip}.py
   ├─ integration/workspaces/ + support/sandbox.py
   └─ live/test_{e2b*,permission_reviewer,task_sandbox*}.py

apps/desktop/
├─ src/features/permissions/
│  ├─ permission-profile-{client,contract}.ts + full-access-warning-preference.ts
│  ├─ hooks/use-application-permission-profile.ts
│  └─ components/{permission-profile-selector,full-access-warning-dialog}.tsx + 局部测试
├─ src/features/chat/
│  ├─ MyAssistant.tsx + approval-contract.ts + components/approval-presentation.tsx
│  └─ generated/{approval-contract,runtime-context}.*
├─ src/features/{plugins,workspaces}/            # 插件级选择、项目预检和恢复
├─ src/components/assistant-ui/elements/{composer,thread.aui,approval-card}.tsx
├─ src-tauri/
│  ├─ src/permission_profile/{mod,types,commands,client}.rs
│  ├─ src/{lib.rs,backend/agent/,workspace/}
│  ├─ build.rs + capabilities/default.json + permissions/autogenerated/*permission_profile.toml
│  └─ tests/{permission_profile_commands,minimal_ipc_surface}.rs
├─ scripts/generate-approval-contracts.mjs + playwright.config.ts
└─ tests/e2e/
   ├─ {permission-profile,approval-presentation,workspace-execution,workspace-preflight,collaboration}.spec.ts
   ├─ compatibility/{langchain-interrupts,langgraph-protocol}.spec.ts
   └─ {permission-profile-phase4,permission-profile-phase5,approval-phase6,workspace-execution,web-search,rhino-plugin,dlubal-rfem-plugin}-tauri-checklist.md
```

独立交付的 Connector 通过签名声明和标准 MCP 接入。操作 schema、risk 标记和工程接口错误由对应 Connector 提供。不要把已安装包、运行时发现、Tauri IPC ACL 和模型工具权限当成同一套配置。

独立 [插件仓库](https://github.com/XIAOYUGAN666/opendesign-plugins) 中的对应边界如下。这里是开发源入口，不能据此断言已安装的签名版本或本机工程软件状态。

```text
opendesign-plugins/
├─ plugins/dlubal-rfem/{plugin.json,mcp.json,connector/}
│  └─ connector/{dlubal_mcp/{core/{server,catalog,product_execution}.py,rfem/{tools,model_operations,execution}.py},tests/}
├─ plugins/rhino/{plugin.json,mcp.json,connector/,native/}
│  └─ connector/{src/rhino_mcp/{server,validation,tools/},tests/}
└─ schemas/                                 # 导入的 owner schema，不是权限事实源
```

## 3. Codex 源码对照

依据 `openai/codex` 公共源码 `9a8b299471fb645d2c2b6d6191d465bdfe4642e3`。开源 CLI/TUI、core 和 App Server 可核对，闭源 Desktop 的每个按钮实现不能凭公开源码反推。产品行为以 [权限 Profiles](https://learn.chatgpt.com/docs/permissions)、[审批与安全](https://learn.chatgpt.com/docs/agent-approvals-security)、[沙箱](https://learn.chatgpt.com/docs/sandboxing) 和 [Windows 沙箱](https://learn.chatgpt.com/docs/windows/windows-sandbox) 对照。

| 关口 | 源码机制与可借鉴点 |
| --- | --- |
| 配置和执行范围 | 把 `default_permissions` 选择的 profile 编译成 filesystem/network 能力，再受受管配置约束。新 profiles 与兼容用的 `sandbox_mode` 并非任意叠加。用独立的 `AskForApproval` 控制能不能问，用 `approvals_reviewer` 控制谁审。见 [权限配置](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/config/permissions.rs)、[profile 选择](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/config/permission_profile_selection.rs)。 |
| 命令规则和审批 | `ExecPolicyManager` 判允许、提示、强制人工或禁止。`ToolOrchestrator` 先决定是否需要审批，再准备首次 sandbox attempt。真实 sandbox 拒绝后只有满足条件才进入第二次尝试。`OnRequest` 不是任何失败都自动脱沙箱重试，特定网络拒绝另有流程。Guardian 的批准只覆盖所审权力，不能顺手覆盖扩大权限的 retry。见 [命令规则](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/exec_policy.rs#L345)、[执行编排](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/tools/orchestrator.rs#L114)、[批准路由](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/tools/approvals.rs#L551)。 |
| 短期额外权限与客户端 | `request_permissions` 请求结构化文件/网络权限，响应有 turn/session scope，和更宽泛的无约束运行不是一个概念。App Server 发送命令、文件更改和权限的不同 approval 事件。见 [权限请求模型](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/protocol/src/request_permissions.rs)、[App Server 事件](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/app-server-protocol/src/protocol/common.rs#L1956)。 |
| 独立 Guardian | 通常只对已有审批理由的可代审动作负责，严格模式等另有行为。请求是 typed action，review session 独立并受只读沙箱和 `approval_policy = never` 限制，结果经过解析和路由，不由执行模型自批。可复用 review session，不表示复用先前判定；读证据的能力仍受约束。见 [Guardian review](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/guardian/review.rs#L258)、[review session setup](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/core/src/guardian/review_session_setup.rs)。 |
| OS 强制执行 | `SandboxManager` 根据目标 executor 和实际 profile 选 backend。macOS Seatbelt、Linux/WSL2 Bubblewrap、Windows native MXC（设备与策略允许时）及 legacy `elevated` / `unelevated`。`elevated` 用低权限专用用户、ACL、防火墙等，后者用受限 token，网络隔离较弱，不支持 deny-read paths。网络还可单独由 managed proxy/域规则约束。见 [Sandbox Manager](https://github.com/openai/codex/blob/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/sandboxing/src/manager.rs)、[Windows 实现](https://github.com/openai/codex/tree/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/windows-sandbox-rs)、[网络代理](https://github.com/openai/codex/tree/9a8b299471fb645d2c2b6d6191d465bdfe4642e3/codex-rs/network-proxy)。 |

对应源码结构为 `codex-rs/{config,protocol,core,execpolicy,execpolicy-rules,sandboxing,exec-server,network-proxy,network-policy-types,linux-sandbox,mxc-sandbox,windows-sandbox-rs,windows-sandbox-service,guardian-context,app-server,app-server-protocol,tui}`。关键子目录是 `core/src/config/`、`core/src/tools/`、`core/src/guardian/`、`core/src/session/`、`app-server/src/request_processors/`、`app-server-protocol/src/protocol/v2/`；行为证据落在 `core/tests/suite/exec_policy.rs`、`app-server/tests/suite/v2/request_permissions.rs` 和 `permission_profile_list.rs` 等。此处列权限主路径，不把整个 Codex UI、执行服务或共享库都算成权限模块。

关键差别：Codex 默认 workspace 档让合规的本地读、改、执行走原沙箱，`auto_review` 通常仍是同一 sandbox，换的是审批接收者。`never` 只是不用交互审批，与危险的无沙箱运行是不同配置。危险本机 Full Access 可以解除进程沙箱，仍受当前账号的 OS 权力。OpenDesign 的三档把审批和 E2B 出站绑定，且本来运行的就是远程副本，两个 Full Access 不能相互翻译。

## 4. DeepSeek 有两层答案

**模型/API 与 OpenDesign reviewer。** DeepSeek API 的 function calling 返回调用意图，由接入方执行并返回结果。官方提供的部分服务端 Web 工具是另一个服务边界，不授予宿主机读写权。OpenDesign 的 `deepseek-flash` 只是 reviewer 的推理提供商，OpenDesign 自己做路由、绑定动作、验证决定和执行许可。官方网页聊天后端的内部隔离不由本次开源证据证明。见 [Tool Calls](https://api-docs.deepseek.com/guides/tool_calls/)、[DeepSeek 接入 Codex](https://api-docs.deepseek.com/quick_start/agent_integrations/codex/)。

**DeepSeek 官方开源 Harness。** 在 `deepseek-ai/deepseek-harness` 的 `841f76d3c51966375ebed9b25512ebce4ac02079`，`permission-presets` 是面向会话的选择层，通过 `sandbox/mode` 和 `approval/policy` 两个独立事件写入，不是执行者。注意包内 fallback 默认表与实际 bundle 不同。Base bundle 注册 `read-only + ask`、`workspace-write + ask`、`danger-full-access + never` 三种，默认是 workspace-write，可被部署覆盖。Unix 挂 confined Bash，原生 Windows 挂 confined PowerShell，文件工具有自己的 provider。`never` 拒绝需要交互的请求，不等于批准它。见 [Preset 源码](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/interaction/permission-presets/src/index.ts)、[审批服务源码](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/interaction/user-approval/src/index.ts)、[实际 Base bundle](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/bundle/base/cordis.patch.yml#L247)、[官方 Harness](https://deepseek.com/harness/)。

**实验 Auto 不等于 Codex Auto-review。** 可选集成在 Web/headless 默认关闭，必须挂载才有该选项。Auto 登记的是 `danger-full-access + ask`，用当前 Agent 的 provider/model 在工具 body 之前另外评估支持的调用。允许则以 Full Access 执行。显式拒绝在 `ask` 下可转人工，在 `never` 下是终态。技术失败或无效结果终止调用。它不包住 PTC 的外层 `run_code` 或其中的直接 Node 副作用。运行中卸载集成可将 live Auto Session 迁移到 Full Access，而退出后恢复 Auto 要求集成仍在。OpenDesign 可参考独立开关与明确披露执行边界，但不采用其 Auto 底层不隔离、卸载时迁移到 Full 或 deny 转人工的语义。见 [实验 Auto 源码](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/experimental/auto-review/src/index.ts#L735)、[实验 Auto 组合及限制](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/experimental/auto-review/README.md)。

**Harness 真的有沙箱，但不是 E2B。** `sandbox-policy` 按调用解析模式与工作根。`sandbox-local` 包装子进程，Linux 选 bwrap 或 Landlock、macOS 用 Seatbelt、Windows 用 ACL＋受限 token 并明确报告 `partial`；filesystem 工具另有受控 provider。`read-only`/`workspace-write` 这里约束的是文件效果，不承诺默认禁止网络、隔离进程可见性或拒绝工作区外所有读取。`danger-full-access` 跳过对应进程限制。当要求的后端不能执行时会报 `SANDBOX_UNAVAILABLE`，不会故障降级成裸跑。经审批的更宽模式针对单次调用。远端 SSH adapter 可把同类 policy 应用到远端，不代表获得独立 VM。见 [本机执行后端](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/sandbox/sandbox-local/src/index.ts)、[共享 policy](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/packages/sandbox/sandbox-policy/src/index.ts)、[沙箱实现说明](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/docs/subsystems/sandbox.md)。

## 5. 可选方向

| 路线 | 得到什么 | 代价或局限 |
| --- | --- | --- |
| A. 现有策略加清晰文案 | 最快解决“完全访问”和“离线”的误读，不更改数据契约。 | 开审批与开网络仍耦合，不能证明长期可组合。可单独先做文案止血。 |
| B. 保留 E2B，拆分策略、审批和执行（推荐） | 学 Codex 的分层，保留现有 Workspace 安全提交和 MCP 能力；为未来本机 executor 留明确接口。 | 需要新策略解析、版本与迁移，必须验证所有旧入口收敛到同一个 gate。仍有项目副本出机、云成本和延迟。 |
| C. 本机为默认，E2B 变可选或退出 | 为禁止项目内容出机的场景提供基础，可能降低传输成本。 | 仅改本地 executor 仍可能把内容传给远端模型/reviewer。还需本机数据、执行和模型三条通路的明确策略。Windows 不可把普通子进程、临时目录或环境变量等同于沙箱。是独立的许可和架构决策。 |

### 推荐 B 的初版行为

由 Agent Server 维护一个 revisioned 默认策略，将 UI preset 编译成结构化的 `execution_scope`、`approval_policy`、`approval_reviewer` 和独立 `network_policy`。规则优先级为硬性拒绝 → 必须人工 → 需要审批（选择用户或 reviewer，无审批即拒绝）→ 基线放行。拒绝包含越 Workspace/已注册工具边界、凭据、schema/身份不符、被撤销能力。工程写按 connector 声明和动作风险进行分类。不可逆、外部发布等要求精确人工，不能靠模型 reviewer、旧 grant 或无人值守覆盖。MCP 注解是输入，不是最终安全裁决。

| 建议展示 | 沙箱和网络 | 可审动作 |
| --- | --- | --- |
| 请求批准 | 同一项目沙箱，shell 公网出站默认关闭 | 用户审批 |
| 帮我批准 | 与请求批准相同 | 可代审项给 reviewer，人工专属项仍问用户 |
| 无人值守 | 与以上相同，不连公网、不扩大文件/工具权力 | 不弹窗。明确的用户预授权和基线项可运行，剩下的拒绝 |

首版不提供任意命令前缀、整目录越权 grant 或“关沙箱一次”。已有 gated web 入口继续处理最常见的联网读取。若确有依赖安装、指定目的域上传等需求，另做明确的网络能力提案，包括授权范围、允许目的地、副本、期限、日志和 provider 可执行性。不要把原 offline generation 改成 online，也不要让新权限复用已不相容的环境。

一个可验收的例子是把同一轮的动作分别列出来。读取已纳入的项目副本走基线。执行未白名单的计算脚本仍受 E2B 约束并依档位决定是否审批。请求发出项目文件的 shell 网络访问在首版不在能力内。修改本机 RFEM 文档走签名 Connector 的具体写工具，不能借前两个决定获得批准。项目副本最终影响本机磁盘时，只能经 Business API 的现有提交校验。每类拒绝的提示应能区分「未授权」「边界不支持」「已有副作用但结果不确定」。

### 推荐目标目录和迁移映射

单一新权限 domain，不新建 deployable，不建立两个执行 gate，不把 Business API 和 MCP 的 owner 搬进权限域。

```text
apps/backend/src/agent/
├─ permissions/                             # 拟新增唯一策略和授权域
│  ├─ types.py                              # typed scope / network / reviewer / policy / snapshot
│  ├─ profiles.py + repository.py            # 原 permission_profile 的版本、CAS、迁移
│  ├─ resolve.py + policy.py                 # 从运行前提解析，确定性评估规则
│  ├─ actions.py                             # 原 normalizer/types 的动作、散列和身份
│  ├─ grants.py                              # exact grant、expiry/revision/revocation
│  ├─ review/{reviewer,redaction}.py           # 独立、无工具、限时、无效即阻断
│  ├─ hitl/{interrupts,presentation,state,state_client}.py  # 继续官方 LangGraph envelope
│  └─ execution/{gate,attempts,audit}.py      # permit、唯一 claim、结果与 unknown
├─ middleware/permissions.py                # 原 approvals middleware/factory 的 graph adapter
├─ runtime/run_context.py                   # 冻结已解析策略；不重新解析默认值
├─ workspace/{session,lazy_backend,approval_resume}.py
├─ workspace/sandbox/                       # 保留 E2B provider 与 generation 生命周期
├─ workspace/filesystem/                    # 保留 sync、manifest、capture
├─ plugins/admission/                       # 保留工具身份与可用性终检
├─ plugins/{configuration,mcp,package}/     # 保留安装、偏好、会话、签名 owner
└─ tools/                                    # Web 等专用 dispatch adapter 就近归属，仍过 gate

apps/backend/src/interfaces/langgraph/
├─ {auth,run_requests,approval_resume,thread_execution_contract}.py   # 保留 HTTP / resume owner
└─ routes/{permission_profile,thread_execution,workspace_runtime}.py  # 同一入口，逐版迁移契约
apps/backend/src/modules/workspaces/filesystem/                        # 继续拥有本机提交
apps/backend/scripts/                                                  # Python typed source 导出权威 schema
apps/desktop/src/features/permissions/                                # selector、作用范围、只读决策摘要
apps/desktop/src/features/chat/                                       # 保留官方 Runtime 与 ApprovalPresentation
apps/desktop/src-tauri/src/permission_profile/                        # 保持同等范围 typed proxy
apps/desktop/src-tauri/{capabilities,permissions}/                    # 不授予新的 Host shell / FS ACL
apps/backend/tests/{agent,integration,live}/                          # 按权限关口验证，保留外部边界
apps/desktop/tests/e2e/                                               # 合并重复用户行为，保留协议与原生验收
```

渐进采用。先锁定当前行为和 side-effect 不重放的证据，再提取纯 resolver/policy，随后迁移 authority、类型和契约。已有合法冻结 run 只通过其已知版本完成或显式中止，不用新默认替换。候选旧值迁移为 Ask→请求批准、Auto→帮我批准、Full→提示旧含义并落到请求批准，旧 Full 不静默授予网络或迁移成裸跑。未知或缺失冻结状态拒绝恢复。记录能力撤销与普通改默认的差别。若启用紧急停止，必须以取消、阻断新增 dispatch、kill 确认与外部未知结果分别回执，不能把更新 UI 开关当成撤销。上线前决定 rollback 对旧数据的兼容与活动任务排空方式，不依赖双写权限记录。

批准只绑定已规范化且可安全展示的精确动作、call/run/thread、Workspace/binding、策略版本和实际执行面。已取得的许可不创造另一种执行权，调用前再校验 connector/tool fingerprint 或对应 sandbox/lease。可重建的 generation 与人给未来相同动作的长期 grant 分别建模。日志要能说清谁批准、为何拒绝、是否已经 dispatch，默认不记 credential、原始路径、原始命令或项目内容。

## 6. E2E 要不要留

**留测试 E2E，缩减重复。E2B 是另一项决定。** 目前 Playwright 默认用真实浏览器/官方 SDK 组件连接确定性 fixture，不能证明真实 E2B、真实 reviewer、Windows ACL、原生 IPC 或工程结果。UI 截图、菜单关闭和简单键盘检查以组件测试为主。必须保留以下跨边界证据。

| 层级 | 应保留的信号 |
| --- | --- |
| 单元、契约、Rust | 策略矩阵、默认与冻结、grant 失效、决策失败和脱敏、typed IPC ACL、生成契约漂移。大量参数排列不需要每次起浏览器。 |
| Agent HTTP 集成 | 改默认不能改变旧待审，批次有序，拒绝旧/重复/伪造归因，批准与结束竞争，拒绝时外部调用计数为零，允许时副作用仅派发一次，未知不重放，MCP 运行中撤销/身份变更受控。 |
| Playwright 关键流 | 默认/警告只写一次，通畅发送；确认、拒绝和一次完整批次走官方 SDK；刷新后恢复当前 interrupt、不重发原 run；切换 Thread、迟到和传输失败不让旧动作成为可批准；未知 interrupt 无操作入口。 |
| E2B live/native | 隔离合成项目验证端到端的实际出站、权限拒绝零副作用、创建/重连/回收、旧 run 语义及 Tauri control token/完整恢复。一条受控工程写验证 connector 调用次数、精确对象状态和不可重放。原生及付费探针为发布或触及对应边界时的验证，不让普通 UI PR 都花钱。 |

已有入口为 [测试说明](../../development/testing.md)、[浏览器批准流程](../../../apps/desktop/tests/e2e/approval-presentation.spec.ts)、[后端批准集成](../../../apps/backend/tests/integration/agent/test_approval_execution_flow.py)、[E2B 实际批准恢复](../../../apps/backend/tests/live/test_e2b_approval_resume.py) 和 [原生批准验收](../../../apps/desktop/tests/e2e/approval-phase6-tauri-checklist.md)。本讨论以 Playwright `--list` 核实三份核心文件当前合计收集 18 个用例，只确认收集，不执行这些产品测试，也不以历史结果替未来实现背书。

## 7. 首要待决项

第一版是否仍允许**合规项目**把有界工作副本上传到 E2B，还是必须首先支持项目内容完全留在本机？前者使路线 B 可优先实现。后者要求把文件、模型、reviewer 和遥测的数据出机范围一起重审，不能只换掉 E2B。此项确认之前，本文仅为讨论稿，不修改 ADR、运行代码或发布配置。
