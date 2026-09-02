# 目标架构

状态：已接受的目标形态；不表示所有目录或能力已经实现。

最后复核：2026-09-01

## 文档职责

本文保存 OpenDesign 的长期完整架构目标，回答“系统最终应收敛成什么”。当前已经实现什么仍以[当前状态](../status.md)、[当前架构](overview.md)、代码、配置和新近测试为准。

目标技术并不定义产品本身。OpenDesign 的产品是面向工程垂直领域的本地优先智能体工作台；Next.js/React、Tauri、FastAPI、LangGraph 和 FastMCP 是当前已接受的实现路径，可由正式 ADR 替换，但不得在没有架构决策的情况下静默改变职责所有权。

## 目标运行单元

OpenDesign 最终由 Desktop Host 与三个独立后端单元组成：

| 单元                                                 | 目标职责                                                                                                                       | 明确不负责                                                                         |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------- |
| Desktop Frontend（Next.js App Router static export） | 用户意图输入、UI composition、assistant-ui 呈现、模型与 connector 状态展示、HITL resume 提交                                   | model/tool execution、Agent state、业务规则、Provider process、Next server runtime |
| Tauri Core（Rust Control Plane）                     | window/local permission、Agent/Provider/api-server process lifecycle、readiness、port、log、official MCP config write          | Agent orchestration、业务规则、MCP tool schema                                     |
| api-server（FastAPI）                                | OpenDesign business data、database ORM/CRUD、business rule、authentication/authorization、cache、rate limit、async task、admin | LangGraph stream、Agent checkpoint、MCP tool execution、Provider lifecycle         |
| agent-server（LangGraph）                            | Deep Agents composition、model call、Runtime Context、thread/run/checkpoint、HITL、MCP runtime discovery                       | business database/CRUD、Provider process lifecycle                                 |
| mcp-providers（FastMCP）                             | 真实工程软件 API adapter、typed tool/resource/prompt、validation、session、risk annotation、software error                     | Agent orchestration、OpenDesign business data、user authentication、process policy |

## 三条不可破坏的底线

1. 严禁跨层混写：Frontend 不运行 model/tool；Tauri 不承载 business rule 或 tool schema；Agent Server 不管理 Provider process；Provider 不拥有 Agent state。
2. 严禁复制状态：状态只由实际知道它的单元拥有，不手写第二套 remote state machine，也不把不同 failure 压成通用 OpenDesignError。
3. 严禁绕过官方协议：跨单元只通过 runtime-validated Tauri IPC、明确 HTTP API、LangGraph SDK/HTTP 或标准 MCP contract 通信。

## 目标目录

```text
apps/
├── desktop/
│   ├── src/
│   │   ├── app/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── config/
│   │   ├── features/
│   │   │   └── <feature>/
│   │   │       ├── api/
│   │   │       ├── assets/
│   │   │       ├── components/
│   │   │       ├── hooks/
│   │   │       ├── stores/
│   │   │       ├── __tests__/
│   │   │       ├── types/
│   │   │       └── utils/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── stores/
│   │   ├── testing/
│   │   ├── types/
│   │   └── utils/
│   └── src-tauri/
│       ├── Cargo.toml
│       ├── Cargo.lock
│       ├── build.rs
│       ├── tauri.conf.json
│       ├── capabilities/
│       ├── permissions/
│       ├── icons/
│       ├── binaries/
│       ├── src/
│       │   ├── main.rs
│       │   ├── lib.rs
│       │   ├── app/
│       │   ├── commands/
│       │   ├── services/
│       │   ├── domain/
│       │   ├── infrastructure/
│       │   └── error.rs
│       └── tests/
└── backend/
    ├── api-server/
    │   ├── pyproject.toml
    │   ├── uv.lock
    │   ├── Dockerfile
    │   ├── alembic.ini
    │   ├── .env.example
    │   ├── migrations/
    │   ├── scripts/
    │   ├── src/
    │   │   ├── interfaces/
    │   │   ├── infrastructure/
    │   │   └── modules/
    │   └── tests/
    ├── agent-server/
    │   ├── pyproject.toml
    │   ├── uv.lock
    │   ├── .env.example
    │   ├── .mcp.example.json
    │   ├── langgraph.json
    │   ├── app/
    │   │   ├── settings.py
    │   │   └── agent/
    │   ├── skills/
    │   ├── memories/
    │   └── tests/
    └── mcp-providers/
        └── <provider>/
            ├── pyproject.toml
            ├── uv.lock
            ├── .env.example
            ├── <provider_package>/
            │   ├── __main__.py
            │   ├── server.py
            │   ├── tools.py
            │   ├── settings.py
            │   ├── lifecycle.py
            │   ├── session.py
            │   └── adapters/
            └── tests/
```

没有实际内容的目录不提前创建。尤其是 <code>apps/backend/api-server</code> 当前不存在；其完整目标约束见[目标 api-server](target-api-server.md)，只有在明确开始该单元的实现任务时才创建目录和最近的 <code>AGENTS.md</code>。

## 通信边界

| 协作方向                      | 允许方式                                                  | 禁止方式                                                 |
| ----------------------------- | --------------------------------------------------------- | -------------------------------------------------------- |
| Desktop Frontend → Tauri Core | 集中、typed、runtime-validated Tauri IPC                  | component 拼 raw payload、通用 shell、复制 process state |
| Desktop/Tauri → api-server    | 明确的 local HTTP API                                     | 直接访问 business database                               |
| Desktop → agent-server        | LangGraph SDK/HTTP                                        | 在 Frontend 或 Tauri 执行 model/tool                     |
| Tauri → Provider              | process lifecycle、health、log、official MCP config write | 在 Tauri 定义 tool schema 或 business rule               |
| agent-server → Provider       | official MCP、langchain-mcp-adapters                      | Python import Provider                                   |
| agent-server ↔ api-server     | 经批准的 HTTP/SDK contract                                | shared Python package、database、environment file        |

<code>apps/backend</code> 只是 deployable unit 的组织目录，不是 shared Python project。api-server、agent-server 和每个 Provider 分别维护自己的 <code>pyproject.toml</code>、<code>uv.lock</code>、<code>.venv</code>、configuration、secret 和 test。

## 状态所有权

- assistant-ui/React：thread、message、composer、attachment 和 run presentation。
- Tauri：child process、readiness、port、log、stop signal、control token 与 local config path。
- api-server：business entity、user/account、authorization、business task 与 database transaction。
- Agent Server/LangGraph：thread、run、checkpoint、Runtime Context、model call、tool registry、interrupt/resume。
- Provider：engineering-software session、tool contract、adapter state 与真实软件 error。
- 工程软件：model 和外部工程 state 的权威副本。

一个层可以展示或引用另一层的 state，但不能成为第二权威来源。timeout、disconnect 或 unknown result 后，必须向实际 owner 重新查询，不能依靠本地推测重试。

## 错误与诊断所有权

- api-server 负责 business validation、authorization、database 与 HTTP error。
- Tauri Core 负责 window、permission、process lifecycle、port、local file 与 control-plane error。
- MCP/FastMCP 负责 protocol、schema matching、discovery 与 tool-call transport error。
- Provider 负责 engineering-software configuration、connection、API、worker 与 cleanup error。
- Agent Server/LangGraph 负责 model run、checkpoint、Runtime Context、policy、interrupt/resume 与 tool-run state。

跨层错误只能转换成安全边界表示，不能丢失 owner/category，也不能泄露 credential、raw command、environment value、control token、script body 或不必要 local path。

## Desktop 目标边界

Frontend 的单向依赖为 <code>app -> features -> shared</code>。shared root 不 import feature/app；feature 不 import app 或其他 feature；跨 feature composition 在 app。组件私有 state 保持局部；Zustand 只承载真正的 application/feature client state；server cache、form、URL 和 assistant-ui state 分别由对应机制拥有。

Desktop Frontend 目标 deployment 继续采用 Next.js App Router `output: "export"` 并由 Tauri 加载 `out/`。Route Handler、Server Action、Middleware、动态 server rendering 或其他依赖 Next Node/edge runtime 的能力不属于当前目标边界；若未来确有需要，必须先通过架构决策重新定义 deployment、security 与 process ownership。

Tauri 依赖方向为 <code>app -> commands -> services -> domain</code>，以及 <code>app -> infrastructure -> services::ports / domain</code>。command 是薄 IPC adapter；service 实现 local control-plane use case；domain 不依赖 Tauri/OS；infrastructure 实现 process、file、port、log、HTTP/OS adapter。

Frontend 的具体页面模型、AppShell、Route、Feature 与 Workbench 组合见[Frontend 目标架构](../../apps/desktop/docs/frontend-target-architecture.md)；通用实现规则分别见[Frontend 工程规范](../../apps/desktop/docs/frontend-engineering.md)和[Tauri 工程规范](../../apps/desktop/docs/tauri-engineering.md)。

## Agent Server 目标边界

- <code>app/agent/params/</code> 只适配官方 <code>create_deep_agent(...)</code> parameter，不成为自研 configuration framework、runtime、domain selector、connector 或 workflow router。
- 只使用 LangChain、LangGraph、Deep Agents 和 <code>langchain-mcp-adapters</code> 的官方 extension point。
- MCP tool 在 runtime discovery，不维护 static Provider tool catalog。
- checkpoint、thread、run、interrupt/resume 与 Runtime Context 只归 Agent Server。
- skills/ 与 memories/ 是只读 instruction resource，不是 Python business module 或 MCP tool。

## Provider 目标边界

- 每个 Provider 只适配一个真实工程软件 API，并保持独立 package/environment/test。
- <code>server.py</code> 只作 FastMCP composition root；adapter、session、lifecycle 与 tool 按真实软件复杂度拆分。
- MCP schema 来自 type annotation、Pydantic 与 docstring；不得维护 custom manifest、tool-contract 副本或 private protocol。
- tool annotation、tag、risk 与真实软件 error 归 Provider；server-level visibility 不等于 run-level approval。

## 当前与目标的收敛规则

- 当前代码未实现的目标必须明确标为“未实现”或“目标形态”。
- 新实现不得仅因旧代码方便而违反目标所有权和协议边界。
- 若目标本身需要改变，先说明范围、原因、影响和收敛/回退方式；长期改变以 ADR 或本文更新记录。
- 当某一目标能力落地并有 executable verification 后，再更新当前架构与状态文档；不能仅因目录、mock 或 successful tool call 存在就宣布完成。
