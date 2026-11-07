# 目标架构

状态：已接受的目标形态；不表示所有目录或能力已经实现。

最后复核：2026-09-24

## 文档职责

本文描述 OpenDesign 最终希望收敛的运行单元、所有权和通信协议。当前已经实现什么仍以[当前状态](../status.md)、[当前架构](overview.md)、代码、配置和新近测试为准。未实现的目标不得因目录或 mock 存在而被写成当前能力。

## 目标运行单元

以下是目标 ownership，不是当前完整实现清单。Phase 1 当前让 Tauri 管理开发态 `apps/backend/api-server`、`apps/backend/agent-server` 与独立官方插件仓库发布的签名自包含 connector 制品。[ADR 0013](adr/0013-use-tauri-hosted-plugin-runtime.md) 的 Host 托管方向已由首个 Dlubal RFEM 插件落地；技能交付和 staged update/revocation 仍是后续阶段。

| 单元                                                 | 目标职责                                                                                                                                   | 明确不负责                                                                         |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------- |
| Desktop Frontend（Next.js App Router static export） | 用户意图输入、UI composition、assistant-ui 呈现、模型/connector 状态展示、HITL resume 提交                                                 | model/tool execution、Agent state、业务规则、connector process、Next server runtime |
| Tauri Core                                           | window/local permission、Agent/API lifecycle、插件签名安装、exact-build 检测、凭据、端口、connector process tree、统一软件连接状态与120秒协调器、Host snapshot/lease/drain | Agent orchestration、业务规则、MCP tool schema、tool-call proxy                    |
| api-server（FastAPI）                                | OpenDesign business data、database ORM/CRUD、business rule、authentication/authorization、cache、rate limit、async task、admin             | LangGraph stream、Agent checkpoint、MCP tool execution、connector lifecycle        |
| agent-server（LangGraph）                            | Deep Agents composition、model call、Runtime Context、thread/run/checkpoint、HITL、MCP runtime discovery                                   | business database/CRUD、connector process lifecycle                                |
| plugins/<package-id>（MCP connector）                | 真实工程软件 API adapter、typed tool、validation、session、risk annotation、execution journal、software error                              | Agent orchestration、business data、user authentication、process policy            |

## Desktop 目标目录

插件页面位于 `src/app/(plugin)/plugins/page.tsx`，URL 为 `/plugins`。Frontend 只表达安装、配置与生命周期意图；Host 经 typed IPC 返回安全状态。Tauri 直接监督自包含 connector，并由单一 Host 协调器定时确认软件连接；Agent 通过 MCP 直连可用 connector。启用状态只控制 Agent 工具入口，连接状态只说明 connector 与本机工程软件是否已通信。不新增插件 FastAPI 服务或 Business API 插件模块。Dlubal RFEM 密钥只由用户手动输入，经 Credential Manager 和一次性匿名管道传递；允许未修改的官方 SDK 在直接传值路径内部读取 `config.ini`，不新增 Host/UI 导入入口，也不在缺少手动密钥时回退至 INI。详见 [connector 目标边界](plugin-delivery.md)。

```text
apps/desktop/
├── public/                              # 用户真实静态资源
├── src/
│   ├── app/                             # routing-only
│   │   ├── layout.tsx                   # 唯一 Root Layout
│   │   └── (chat)/                      # Route Group
│   │       ├── layout.tsx               # children + @sidepanel
│   │       ├── page.tsx                 # `/` chat page
│   │       └── @sidepanel/              # Parallel Route slot
│   │           ├── layout.tsx
│   │           └── page.tsx
│   ├── components/
│   │   ├── MyAssistant.tsx              # 唯一 assistant-ui runtime/provider + Thread composition
│   │   ├── app-title-bar.tsx            # 全局窗口标题栏
│   │   ├── app-sidebar.tsx              # 全局主导航与 Thread List
│   │   ├── chat/                        # 对话区域
│   │   ├── chat/sidepanel/             # 只读子会话区域
│   │   ├── assistant-ui/elements/       # 官方 registry source
│   │   └── ui/                          # shadcn registry source
│   ├── hooks/
│   └── lib/agent-server/
└── src-tauri/
```

`src/app` 只保存路由文件、special files、global CSS 与就近测试；应用代码按使用位置归入同级 `components`、`hooks` 和 `lib`。根布局负责全局主题、标题栏和主导航；Chat Layout 负责对话/产物 named slot。真实实现继续采用 static export，由 Tauri 加载 `out/`。

## 三条不可破坏的底线

1. 严禁跨层混写：Frontend 不运行 model/tool；Tauri 不承载 business rule 或 tool schema；Agent Server 不管理 connector process；connector 不拥有 Agent state。
2. 严禁复制状态：状态只由实际知道它的单元拥有，不手写第二套 remote state machine，也不把不同 failure 压成通用 error。
3. 严禁绕过官方协议：跨单元只通过 runtime-validated Tauri IPC、明确 HTTP API、LangGraph SDK/HTTP 或标准 MCP contract 通信。

## 已接受的 Workspace、WorkspaceBinding、Sandbox 与权限方向

Phase 0B 接受了以下长期边界，当前实现成熟度见[当前状态](../status.md)：

- [ADR 0003](adr/0003-project-workspace-api-ownership.md)：独立 Business API 拥有 Workspace catalog、唯一 primary Workspace binding、本机私有路径、snapshot、lease、changeset 与回写事务。
- [ADR 0004](adr/0004-use-project-scoped-e2b-sandboxes.md)：保留 E2B 为 v1 唯一文件和 shell execution provider、禁止本机执行 fallback 的决定；Workspace-scoped generation 已由 ADR 0015 取代。
- [ADR 0005](adr/0005-use-workspace-snapshots-and-changesets.md)：本机 Workspace 是事实源；对话使用独立 snapshot/overlay，通过逐路径冲突校验和可恢复 journal 回写。
- [ADR 0015](adr/0015-use-thread-scoped-execution-environments.md)：活 E2B generation 按 Thread 隔离并惰性创建；同一 Thread 可复用匹配实例，idle grace 和容量上限必须来自有效实测配置，回收由 Agent Server 自动完成。
- [ADR 0006](adr/0006-use-an-application-global-permission-profile.md)：三档 permission profile 是 Agent Server-owned application-global record；`once` 与 Thread grant 仍受 action、Thread、Workspace、binding、sandbox generation 和 policy revision 限制。
- [ADR 0012](adr/0012-gate-model-tools-with-action-bound-permits.md)：所有模型可见 action 在 Agent Server 经 canonical normalization、hard deny、policy、durable permit 和 execution-attempt claim 后才可交给真实 tool/Provider；Tauri 只代理固定 profile control route，Frontend 只呈现 authority mirror。

当前 `apps/backend/api-server` 已实现并接入当前 Workspace path；Phase 4–6 的 application-global profile、permit gate、Full Access online generation 与 Approval Card/user resume 已有实现和分层验证。Thread-scoped E2B lifecycle 的 deterministic tests 已通过，但真实 PostgreSQL、当前 E2B Template/policy 和 Tauri acceptance 未完成；生产 MCP/RFEM execution 仍按各自证据分级。ADR 0012 的真实 provider/WebView evidence 仍以[当前状态](../status.md)为准。

[ADR 0009](adr/0009-enforce-project-bound-thread-metadata.md) 接受了 Phase 2 的
Workspace-bound Thread 方向：api-server 继续拥有 Workspace/binding validation，Agent
Server 通过官方 Auth 拥有 Thread authorization 与 legacy migration，Tauri 只负责
scoped token 分发和 startup trigger，sidebar 只是 assistant-ui Thread store 的
projection。Workspace/binding/profile 在 run admission 时验证；匹配 E2B generation 只在
首次 workspace tool 调用时创建或连接，纯回答不需要 E2B。当前 Phase 3 offline 与
Phase 5 profile-bound online generation 已接通，但
不得把后续 target Provider/host execution 方向当成已经实现的能力。

## 通信与状态所有权

| 协作方向                      | 允许方式                                                              | 禁止方式                                          |
| ----------------------------- | --------------------------------------------------------------------- | ------------------------------------------------- |
| Desktop Frontend → Tauri Core | 集中、typed、runtime-validated Tauri IPC                              | 组件拼 raw payload、复制 process state            |
| Desktop/Tauri → api-server    | 明确的 local HTTP API                                                 | 直接访问 business database                        |
| Desktop → agent-server        | LangGraph SDK/HTTP                                                    | 在 Frontend 或 Tauri 执行 model/tool              |
| Tauri → connector             | verified process lifecycle、anonymous startup pipe、bounded ready/log | tool proxy、tool schema、business rule            |
| Tauri → agent-server          | authenticated full Host snapshot、monotonic lease renewal、drain      | managed .mcp.json write、connector secret readback |
| agent-server → connector      | standard authenticated Streamable HTTP MCP、langchain.mcp.MCPAdapter  | Python import connector package、process supervision |
| agent-server ↔ api-server     | 经批准的 HTTP/SDK contract                                            | shared Python package、database、environment file |

状态归属为：assistant-ui/React 管理呈现，Tauri 管理 connector process、readiness、统一连接协调与 Host 投影，connector 管理工程软件 session/contract/error，api-server 管理 business transaction，Agent Server/LangGraph 管理 thread/run/checkpoint/Runtime Context/model/tool/interrupt，工程软件拥有外部工程 state。展示或引用不等于第二权威来源。

生产环境对任意 hard-kill、断电或主机崩溃后的最新 checkpoint 恢复保证属于 Agent Server deployment/persistence scope。该保证必须基于 PostgreSQL-backed、production-like persistence、明确的 lifecycle/worker topology 与独立故障注入验收，不能从 `langgraph dev` 的本地 file flush、Store seam 或受控 shutdown/restart 证据推导。

## 错误与诊断

api-server 负责 business validation/authorization/database error；Tauri 负责窗口、权限、connector process、port、本机文件以及连接调度/Host transport error；connector 负责工程软件 API 与软件自身错误；Agent Server 负责 run、checkpoint、policy、interrupt/resume 与 tool-run state。跨层只暴露安全 boundary representation，保留 owner/category，不泄露 credential、raw command、environment、control token 或不必要 local path。

## 其他单元

- `apps/backend` 只是 deployable unit 的组织目录，不是 shared Python workspace。api-server、agent-server 和每个 connector 分别维护自己的 `pyproject.toml`、`uv.lock`、environment、configuration、secret 和 test。
- Agent Server 目标使用 LangChain、LangGraph、Deep Agents 与 `langchain.mcp.MCPAdapter` 官方 extension point；当前旧 adapter 仅在迁移任务中删除。每个 connector 独立 auth/cache/failure，工具在 run factory 内发现并校验签名摘要；技能作为独立签名静态内容预览、启用、只读挂载，仅作用于新 run，不能授予权限。
- 每个 connector 只适配一个真实工程软件 API，schema 来自 type annotation、Pydantic 和 docstring，不维护 custom manifest 或 tool-contract 副本。

## 收敛规则

- 当前代码未实现的目标必须标为“未实现”或“目标形态”。
- 新实现必须遵守上述所有权和协议，不因旧代码方便而新增跨层依赖。
- 若目标需要改变 deployment、security 或 process ownership，先记录范围、代价、回退方式并更新 ADR/本文；能力落地且有 executable verification 后再更新当前文档。

相关事实源：[当前架构](overview.md)、[Desktop 架构](../../apps/desktop/docs/architecture.md)、[Frontend 工程规范](../../apps/desktop/docs/frontend-engineering.md)、[Tauri 工程规范](../../apps/desktop/docs/tauri-engineering.md) 和 [目标 API Server](target-api-server.md)。

通用联网读取保持 Agent Server 工具扩展点归属，使用现有审批、claim 和标准工具结果；不进入工程 MCP Connector 或 Business API，也不授予 E2B shell 全网权限。[决定](adr/0018-use-gated-model-independent-web-tools.md)与当前实现证据分别维护。
