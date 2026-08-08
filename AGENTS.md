## 项目说明与约束

OpenDesign 是基于桌面宿主与分布式后端协作的 Windows 桌面端 AI 工程应用，而非单一 FastAPI Web 应用或纯前端桌面壳。当前系统主线由 React/Vite 前端 UI、Tauri v2 Rust 本地宿主与控制面、LangGraph Agent Server 和 FastMCP Provider 协作组成；目标形态另设独立的本地 FastAPI 业务 API（api-server）。

### 本准则的适用范围与执行方式

本文件是 OpenDesign 项目级长期开发准则，适用于新增功能、修改功能、修复缺陷、重构、测试、配置、依赖、迁移、文档和验证等任务；除非用户明确批准架构例外，否则不得因任务规模小、代码暂时性或实现方便而绕过这些规则。

- **先判定职责归属**：开始任何实际改动前，先识别任务影响的层（Desktop Frontend、Tauri Core、业务 API、Agent Server、MCP Provider、文档/测试），读取相关事实源，并确认允许的通信方式、状态所有权和验证命令。
- **规则等级**：`必须`、`不得`、`严禁`表示硬性约束；`应`、`优先`表示默认工程路径；`可`表示允许但不是要求。未明确授权时，不得把默认路径自行解释成架构例外。
- **当前事实与目标形态分离**：当前代码、配置、测试结果和运行验证用于判断“已经实现什么”；产品定位与架构事实源用于判断“应该遵循什么”。目标目录、目标能力和预留设计不等于已实现能力，文档和回复不得把它们描述为已完成。
- **架构例外必须显式**：如果用户明确要求或批准暂时偏离本文件，必须在实施前说明偏离的范围、原因、影响和回退/收敛方式；如果该例外会长期保留，必须同步更新对应架构文档或 ADR。不得静默跨层、复制状态、绕过官方协议或修改未获批准的启动脚本、配置和验证流程。

### 能力归属判定与三大底线原则

处理本项目任何需求、修改、修复、重构、测试、配置、依赖、迁移或文档工作前，**必须首先按职责判定能力归属**（Desktop Frontend、Tauri Core、业务 API、Agent Server、MCP Provider、文档/测试），严禁因方便实现而破坏架构分层：

- **Desktop Frontend (React/Vite)**：只负责用户意图输入、UI 渲染、assistant-ui 状态展示与 HITL resume 提交。
- **Tauri Core (Rust Control Plane)**：只负责窗口权限、本地 Agent/Provider 进程生命周期监督、健康检查与官方 MCP 配置写入。
- **api-server (FastAPI)**：只负责 OpenDesign 业务数据、数据库 ORM/CRUD、业务规则、认证授权与异步任务。
- **agent-server (LangGraph)**：只负责 Deep Agents 主线编排、模型调用、Agent checkpoint/state、HITL 恢复与 MCP 动态适配。
- **mcp-providers (FastMCP)**：只负责对真实工程软件 API 进行 FastMCP 适配、Tool 暴露与输入校验。

**三大底线原则**：

1. **严禁跨层混写**：前端不跑模型/工具，Tauri 不写业务规则与 Tool Schema，后端不包揽进程生命周期。
2. **严禁复制状态**：状态只由实际知道它的层拥有，禁止手写重复状态机或压缩为通用 `OpenDesignError`。
3. **严禁绕过官方协议**：必须严格通过带校验的 Tauri IPC、明确的 HTTP API、LangGraph SDK 或标准 MCP 协议通信。

### 目标项目结构

OpenDesign 的目标形态由前端桌面宿主（Desktop Host）与后端三大独立可部署单元组成。以下是组合桌面端（React/Vite 前端 + Tauri Core 宿主）与后端（api-server、agent-server、mcp-providers）的目标项目布局和迁移约束，不表示所有路径、服务或能力当前都已实现；实际实现状态以当前代码、配置、测试和明确标注的文档为准：

```text
apps/
├── desktop/                         # React/Vite + Tauri v2 Desktop Host 宿主项目
│   ├── src/                         # React 19 / Vite 前端源码
│   │   ├── app/                     # 应用层：routes/pages、顶层组件、providers、router
│   │   ├── assets/                  # 全局静态资源
│   │   ├── components/              # 跨 feature 共享基础组件（ui/）与 AI 交互组件（assistant-ui/）
│   │   ├── config/                  # 环境变量导出和全局配置
│   │   ├── features/                # 按业务能力隔离的功能模块垂直切片
│   │   │   └── <feature>/
│   │   │       ├── api/             # request declarations、fetchers、query/mutation hooks
│   │   │       ├── assets/          # feature 私有资源
│   │   │       ├── components/      # feature 私有组件
│   │   │       ├── hooks/           # feature 私有 hooks
│   │   │       ├── stores/          # feature 私有状态
│   │   │       ├── __tests__/       # feature 单元测试与集成测试
│   │   │       ├── types/           # feature 私有类型
│   │   │       └── utils/           # feature 私有工具
│   │   ├── hooks/                   # 真正跨 feature 的共享 hooks
│   │   ├── lib/                     # 为应用预配置的第三方库和基础客户端
│   │   ├── stores/                  # 真正全局的应用 Zustand 状态
│   │   ├── testing/                 # 测试 setup、fixtures、mocks 与公共工具
│   │   ├── types/                   # 真正跨 feature 的 TypeScript 类型
│   │   └── utils/                   # 真正跨 feature 的纯工具函数
│   └── src-tauri/                   # Tauri v2 / Rust 本地宿主与控制面
│       ├── Cargo.toml               # Rust 依赖与 lint 配置
│       ├── Cargo.lock               # 可复现依赖锁定
│       ├── build.rs                 # tauri_build 与 application command manifest
│       ├── tauri.conf.json          # 窗口、bundle、CSP 与静态 Tauri 配置
│       ├── capabilities/            # 按 window/webview label 授权的 capability
│       ├── permissions/             # 按需定义本应用 command 的最小权限与 scope
│       ├── icons/                   # 应用图标
│       ├── binaries/                # 仅放需要随包分发的已审核 sidecar
│       ├── src/
│       │   ├── main.rs              # 仅调用 opendesign_desktop_host::run()
│       │   ├── lib.rs               # 唯一 composition root 与 run() 入口
│       │   ├── app/                 # Builder、插件注册、managed state、生命周期
│       │   ├── commands/            # 薄 Tauri IPC command 适配层
│       │   ├── services/            # 本地控制面 use case 与 ports
│       │   ├── domain/              # 纯本地控制面类型、策略、状态模型
│       │   ├── infrastructure/      # 进程、文件、端口、日志、HTTP/OS 适配
│       │   └── error.rs             # 面向 IPC 的安全错误映射
│       └── tests/                   # Cargo integration / control-plane tests
└── backend/                         # 后端可部署单元的组织目录（不是共享 Python 项目）
    ├── api-server/                  # 本地 FastAPI 业务 API（目标形态，尚未实现）
    │   ├── pyproject.toml           # 项目元数据、依赖和 Ruff/mypy/pytest 配置
    │   ├── uv.lock                  # 可复现依赖锁定
    │   ├── Dockerfile               # 多阶段开发、生产和迁移镜像
    │   ├── alembic.ini              # Alembic 迁移配置
    │   ├── .env.example             # 环境变量参考
    │   ├── migrations/              # Alembic 数据库迁移目录 (env.py, script.py.mako, versions/)
    │   ├── scripts/                 # 一次性初始化和运维脚本
    │   ├── src/                     # 三层架构（interfaces -> modules -> infrastructure）
    │   │   ├── interfaces/          # 接口层：main.py 入口、api/v1 路由聚合、admin/ SQLAdmin 管理端
    │   │   ├── infrastructure/      # 基础设施层：config, database, auth, cache, rate_limit, taskiq, security, logging
    │   │   └── modules/             # 业务领域垂直切片：<feature>/(models, schemas, crud, service, routes, enums), common/
    │   └── tests/                   # 单元与集成测试 (conftest.py, unit/, integration/)
    ├── agent-server/                # LangGraph + Deep Agents Agent Server（已实现）
    │   ├── pyproject.toml           # 项目元数据与依赖
    │   ├── uv.lock                  # 可复现依赖锁定
    │   ├── .env.example             # 环境变量参考
    │   ├── .mcp.example.json        # 官方 MCP 配置示例
    │   ├── langgraph.json           # 本地 Agent Server graph 配置
    │   ├── app/
    │   │   ├── settings.py          # 运行时配置
    │   │   └── agent/
    │   │       ├── agent.py         # 已编译 agent 的唯一主入口
    │   │       └── params/          # create_deep_agent(...) 官方参数适配层
    │   ├── skills/                  # Deep Agents SKILL.md 指令资源
    │   ├── memories/                # Agent memory 资源
    │   └── tests/                   # Graph export, Context, HITL & MCP adapter 测试
    └── mcp-providers/               # FastMCP 软件适配包组织目录（已实现）
        └── <provider>/              # 独立 FastMCP Provider 包
            ├── pyproject.toml       # 独立依赖配置
            ├── uv.lock              # 可复现依赖锁定
            ├── .env.example         # 环境变量参考
            ├── <provider_package>/  # FastMCP 适配代码包
            │   ├── __main__.py      # CLI 执行入口
            │   ├── server.py        # FastMCP composition root
            │   ├── tools.py         # MCP Tool 声明
            │   ├── settings.py      # 配置加载
            │   ├── lifecycle.py     # 服务生命周期
            │   ├── session.py       # 软件 API 会话
            │   └── adapters/        # 真实工程软件 API 适配器
            └── tests/               # FastMCP tool contract, adapter & lifecycle 测试
```

后端与 Desktop 目录迁移均已完成，当前运行、验证和上下文文档的事实路径是 `apps/desktop`、`apps/backend/agent-server` 与 `apps/backend/mcp-providers`；`apps/backend/api-server` 尚未实现。不得把尚未实现的目标路径描述为已完成，也不得在没有单独批准的架构变更中修改启动脚本、配置或验证命令。

处理本项目代码时，应以 `docs/PRODUCT_POSITIONING.md` 作为产品方向事实源，以 `docs/architecture/windows-desktop-agent-core-loop.md` 作为当前架构事实源；`docs/architecture/current-architecture.md`、`docs/architecture/*.md`、`docs/development/DEVELOPMENT_TESTING.md`、`docs/development/python-environments.md` 和 `docs/architecture/adr/` 作为补充事实源。`docs/superpowers/specs`、`docs/superpowers/plans` 和历史 changelog 可作为背景，但不得优先于正式产品定位、当前代码和当前架构文档。

### 架构边界

#### 1. 跨层协作与协议边界

各单元之间的协作只能通过明确指定的通信通道进行，严禁跨层混写或绕过官方协议：

| 协作方向                           | 允许方式                               | 禁止方式                                      |
| ---------------------------------- | -------------------------------------- | --------------------------------------------- |
| Desktop Frontend → Tauri Core     | 集中、带类型且有运行时校验的 Tauri IPC | 组件直接拼装原始 IPC payload / 复制后端状态机 |
| Desktop/Tauri →`api-server`     | 明确的本地 HTTP API                    | 直接访问业务数据库                            |
| Desktop/Tauri →`agent-server`   | LangGraph SDK / HTTP                   | 在前端或 Tauri 执行模型工具                   |
| Tauri → Provider                  | 进程生命周期与官方 MCP config 写入     | 在 Tauri 定义 Tool schema 或业务规则          |
| `agent-server` → Provider       | 官方 MCP /`langchain-mcp-adapters`   | Python 直接导入 Provider                      |
| `agent-server` ↔ `api-server` | 经批准的 HTTP 或 SDK 契约              | 共享 Python 包、数据库或环境文件              |

- `apps/backend` 只是后端可部署单元的组织目录，不是共享 Python 项目；不得在其中创建跨 `api-server`、`agent-server` 和 Provider 的统一 `pyproject.toml`、`uv.lock`、`.venv`、运行时或公共包。
- 每个后端单元只读取自己的环境变量和秘密；不得把 API、模型、MCP 控制或工程软件凭证写入源码、普通配置、日志或其他后端单元的环境文件。

#### 2. Desktop Host 前端 (React/Vite) 边界

- **职责界限**：只负责用户意图输入、assistant-ui 线程/消息/运行状态展示、模型与连接器状态展示，以及 HITL resume 提交。
- **严格禁止**：不得在前端执行模型工具、维护自定义 Agent 状态机、私自替代后端工具策略，或承载 LangGraph checkpoint/thread/run/interrupt/resume / FastAPI 业务规则。
- **前端架构规则**：
  - 单向依赖方向：共享层 (`components/`, `hooks/`, `lib/`, `stores/`, `types/`, `utils/`) 不得导入 `features/` 或 `app/`；`features/` 不得导入 `app/` 或直接跨 feature 导入；`app/` 可以导入 feature 和共享层。
  - 状态分流与所有权：不得把所有状态放入单一全局 store。Zustand 只承载应用级 client state；组件私有状态留在组件内；Server cache 统一由 query 方案管理；表单状态由表单库管理；URL 状态由路由管理；assistant-ui 会话状态由其官方 runtime 和 hooks 管理。
  - 安全分界：客户端认证/RBAC/PBAC Guard 仅用于 UI 呈现与交互控制，不能替代服务端/IPC 可信执行边界的最终授权与输入校验。

#### 3. Tauri Core (Rust) 本地控制面边界

- **职责界限**：负责窗口和本地权限，作为 Agent Server、受审核 MCP Provider 以及目标 `api-server` 的本地宿主与生命周期控制面（负责进程安装、启动、健康检查、停止、端口/进程管理、日志采集与官方 MCP 配置写入）。
- **严格禁止**：不要把模型推理、工具执行、Agent 编排、业务规则、LangGraph 状态或 MCP 工具 schema 放到 Tauri 层。React 前端不得获得通用 shell/进程执行能力，Tauri 仅监督审核目录下的受控二进制。
- **Core 架构规则**：
  - 依赖方向：`app -> commands -> services -> domain`，以及 `app -> infrastructure -> services::ports / domain`。
  - Command 层：薄适配层，只负责 IPC 参数反序列化、校验、调用 service、映射结果和安全错误，在唯一的 `invoke_handler` 集中注册。
  - State 管理：Tauri managed state 只能保存进程注册表、child handle、健康状态、停止信号和日志句柄，不能保存 React UI state、业务数据或 LangGraph 状态。

#### 4. `api-server`（本地 FastAPI 业务 API）边界

- **职责界限**：独立的本地 FastAPI 业务 API（目标形态），拥有 OpenDesign 业务数据、业务规则、业务数据库、认证授权、管理后台、缓存、限流和异步业务任务。
- **严格禁止**：不代理 LangGraph stream、MCP 工具调用或 Provider 生命周期；不拥有 Agent checkpoint、thread、run、interrupt/resume 语义；不管理本地 Agent 或 Provider 进程。
- **后端 API 架构规则**：
  - 三层架构与依赖方向：`interfaces -> modules -> infrastructure`。接口层不承载业务逻辑；基础设施层不了解具体业务功能；模块之间除受限 `modules/common` 外不得直接导入。
  - 垂直切片：每个业务功能使用 `src/modules/<feature>/` 垂直切片，集中拥有完整堆栈，不得把同一功能拆散到全局 `models/`、`schemas/`、`crud/`、`services/`、`routes/` 目录。
  - 基础设施集中接入：认证、授权、限流、缓存、任务队列和管理后台都必须通过 infrastructure 既有入口接入，不得在路由内临时创建客户端或连接。

#### 5. `agent-server`（LangGraph Agent Runtime）边界

- **职责界限**：唯一的 LangGraph 应用边界，负责 Deep Agents 主线、LangChain 工具、MCP adapter 工具、Runtime Context、模型调用、checkpoint、interrupt/resume 与 LangGraph run 生命周期。只消费官方 MCP 配置。
- **严格禁止**：不拥有 OpenDesign 业务数据库，不实现 FastAPI 业务 CRUD，不管理 `api-server` 进程，也不安装、启动、停止或监督 MCP Provider 进程。
- **后端 Agent 架构规则**：
  - 参数适配：`app/agent/params/` 只是 `create_deep_agent(...)` 的官方参数适配层，不得演变成自研配置框架、Agent runtime、业务 connector、domain selector 或 workflow router。
  - 官方扩展点：通过官方 LangGraph、LangChain、Deep Agents 和 `langchain-mcp-adapters` 扩展点工作，不得以业务 API、Tauri 状态或静态 Provider 工具清单替代其运行时机制。

#### 6. `mcp-providers`（FastMCP 软件适配包）边界

- **职责界限**：每一个独立的 Provider 包负责对一个真实工程软件 API 进行 FastMCP/MCP 适配，提供 Tool、Resource、Prompt、输入输出 schema、风险 annotations 和真实软件错误。
- **严格禁止**：Provider 不拥有 OpenDesign 业务数据、业务数据库、用户认证、Agent 编排、Agent checkpoint、thread、run 或 interrupt/resume 状态；不决定 Provider 的生命周期控制策略。
- **后端 Provider 架构规则**：
  - 纯粹适配：`server.py` 只作为 FastMCP composition root；不创建与真实软件 API 无关的产品 workflow 层。
  - Schema 自动导出：MCP schema 必须来自类型标注、Pydantic 与 docstring；不得维护自定义 MCP manifest、tool-contracts、私有工具协议或重复 schema 系统。

#### 7. 错误归属与诊断边界

错误必须归属于实际产生与知道它的层，禁止用一个笼统的 `OpenDesignError` 压平跨层语义：

- 业务 API：处理业务规则、数据校验和 HTTP 错误。
- Tauri Core：处理窗口、本地进程生命周期与控制面错误。
- MCP/FastMCP 框架：处理连接、schema 匹配与工具调用协议错误。
- MCP Provider：处理工程软件 API 与外部软件连接错误。
- LangGraph / Agent Server：处理 model run、checkpoint、Runtime Context 与恢复错误。

## 后端开发架构准则

### 后端共享总则

- `apps/backend` 只是后端可部署单元的组织目录，不是共享 Python 项目；不得在其中创建跨 `api-server`、`agent-server` 和 Provider 的统一 `pyproject.toml`、`uv.lock`、`.venv`、运行时或公共包。
- `api-server`、`agent-server` 与每个 `mcp-providers/<provider>` 都是独立 Python 项目，分别维护自己的 `pyproject.toml`、`uv.lock`、`.venv`、`.env.example` 和测试。跨项目禁止 Python 直接导入；只能通过明确的 HTTP、LangGraph SDK 或 MCP 协议协作。
- Python 固定使用 3.12.10，使用 `uv` 管理各子项目环境。只使用各子项目自己的 `.venv`；不要创建或依赖根目录 `.venv`、`.venvs`。初始化 Python 环境优先使用 `./scripts/sync-python-environments.ps1`。

### `api-server`：FastAPI 业务 API 准则

> 状态：目标形态，当前尚未实现。以下规则仅在明确创建或修改 `api-server` 时适用；不得把目标目录或目标能力描述为已经存在，也不得以“尚未实现”为理由删减或弱化 FastAPI Boilerplate 的约束。

#### 职责边界

`api-server` 是独立的本地 FastAPI 业务 API，拥有 OpenDesign 业务数据、业务规则、业务数据库、认证授权、管理后台、缓存、限流和异步业务任务。

`api-server` 不代理 LangGraph stream、MCP 工具调用或 Provider 生命周期；不拥有 Agent checkpoint、thread、run、interrupt/resume 语义；不管理本地 Agent 或 Provider 进程。

#### 标准项目布局

```text
apps/backend/api-server/
├── pyproject.toml                 # 项目元数据、依赖和 Ruff/mypy/pytest 配置
├── uv.lock                        # 可复现依赖锁定
├── Dockerfile                     # 多阶段开发、生产和迁移镜像
├── alembic.ini                    # Alembic 迁移配置
├── .env.example                   # 环境变量参考
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── scripts/                       # 一次性初始化和运维脚本
├── src/                           # interfaces/infrastructure/modules 三层
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── infrastructure/
    │   └── modules/
    └── integration/
```

`api-server` 的配置、依赖、迁移、脚本和测试必须留在该项目内；不得把它们提升到 `apps/backend` 根目录。`Dockerfile` 使用多阶段构建，至少区分依赖导出、基础环境、开发/生产运行和迁移任务所需的阶段。

#### 三层架构与依赖方向

- `api-server` 采用三层架构：`interfaces -> modules -> infrastructure`。接口层负责 HTTP、管理界面、FastAPI app、路由聚合和 middleware；模块层承载业务领域；基础设施层提供数据库、缓存、认证、任务队列、配置、安全和日志等横切管道。
- 依赖方向固定为：`interfaces` 可以依赖 `modules` 与 `infrastructure`；`modules` 可以依赖 `infrastructure` 和受限的 `modules/common`；`infrastructure` 不得依赖任何具体业务模块。
- 接口层不承载业务逻辑；基础设施层不了解具体业务功能；模块之间除受限 shared module 外不得直接导入。每个模块都必须能够在最小上下文中被理解和测试。

#### `interfaces/` 规则

- `src/interfaces/main.py` 是 FastAPI 应用入口，负责 app instance、lifespan 和顶层 middleware 装配。`src/interfaces/api/__init__.py` 挂载 `/api`，`src/interfaces/api/v1/__init__.py` 挂载 `/v1` 并聚合每个模块的 router；聚合器是唯一知道各业务模块路由器的地方。
- `src/interfaces/admin/` 负责 SQLAdmin 管理界面，包括 `initialize.py`、`auth.py`、`mixins.py` 和 `views/`；管理端认证与视图不能混入业务模块。

#### `infrastructure/` 规则

- `api-server` 必须使用 Boilerplate 的默认核心依赖组合：FastAPI、Pydantic、Pydantic Settings、SQLAlchemy、Alembic、PostgreSQL、FastCRUD、crudauth、SQLAdmin、Redis/Memcached、Taskiq、Docker、uv、Ruff、mypy、pytest 和 Testcontainers。除非另有正式架构决策，不得替换或删除这些组成部分。
- `infrastructure/app_factory.py` 负责构建 FastAPI app；`middleware.py` 负责 CORS、GZip、缓存、安全 header 等通用 middleware。`infrastructure/config/` 使用 Pydantic Settings 集中加载 `.env`，按 `DatabaseSettings`、`CacheSettings`、`AuthSettings` 等关注点分组，并通过缓存的 `get_settings()` 提供设置单例。
- `infrastructure/database/` 负责 SQLAlchemy engine、session、Base model 和数据库依赖；`infrastructure/auth/` 负责 crudauth composition root、OAuth、当前用户/超级用户/可选用户依赖、认证路由和 HTTP 异常；认证属于结构性基础设施，不放入 `modules/auth/`。
- `infrastructure/cache/` 提供 Redis/Memcached cache backend 和 decorator；`infrastructure/rate_limit/` 提供按 tier 的限流 middleware 与 backend；`infrastructure/taskiq/` 提供 broker、worker entry point 和 task registry；`infrastructure/security/` 提供生产安全校验；`infrastructure/logging/` 负责集中式日志配置。
- 数据库默认使用 PostgreSQL；集成测试通过 Testcontainers 启动真实 PostgreSQL。SQLite 不再是该 Boilerplate `api-server` 的默认数据库，除非另有正式架构决策。

#### `modules/` 垂直切片规则

- 每个业务功能使用 `src/modules/<feature>/` 垂直切片；一个模块集中拥有该功能的完整堆栈，不得把同一功能拆散到全局 `models/`、`schemas/`、`crud/`、`services/`、`routes/` 目录。
- 模块默认文件职责如下：`models.py` 定义 SQLAlchemy ORM 表模型；`schemas.py` 定义 Pydantic 请求/响应模型；`crud.py` 定义 FastCRUD 实例；`service.py` 协调 CRUD 并实现业务规则；`routes.py` 暴露 APIRouter；`enums.py` 按需定义 StrEnum。
- `src/modules/common/` 允许存在，但只能保存跨模块稳定共享的 constants、domain exceptions、schemas 和纯 utils；不得把业务服务、数据库 session、认证流程或任意实现细节塞入其中。
- 新模块的标准数据流必须是：`HTTP request -> interfaces/api/v1 -> modules/<feature>/routes.py -> service.py -> crud.py (FastCRUD) -> infrastructure/database/session.py -> PostgreSQL`，响应方向反向经过 Pydantic schema。

#### 依赖注入、配置与错误处理

- FastAPI `Depends` 必须用于数据库 session、当前用户、超级用户、可选用户、Principal 和模块 service factory；模块路由通过 `get_<feature>_service()` 获取服务实例。
- 所有环境配置集中在 `infrastructure/config/settings.py`，由 Pydantic Settings 加载；设置按数据库、缓存、认证等关注点分组，并由一个 Settings 组合类和缓存的 `get_settings()` 提供。
- 域异常放在 `modules/common/exceptions.py`；HTTP 形态异常放在 `infrastructure/auth/http_exceptions.py` 或对应基础设施层；路由通过统一 error handler 将域异常翻译为 HTTP 响应。
- API 的认证、授权、限流、缓存、任务队列和管理后台都必须通过 infrastructure 的既有入口接入；不得在模块路由内临时创建客户端、数据库连接或认证机制。

#### 迁移、脚本、测试与新增功能流程

- Alembic 的 `migrations/env.py` 必须加载全部 ORM models；每个 schema 变化都通过 `uv run alembic revision --autogenerate -m "..."` 生成并人工审阅，再通过 `uv run alembic upgrade head` 应用。
- `scripts/` 至少提供 `create_first_superuser.py`、`create_first_tier.py`、`create_tables.py` 和 `setup_initial_data.py`；初始化脚本必须可单独执行，也必须可由统一初始化入口组合执行。
- `tests/conftest.py` 统一提供 Postgres Testcontainer、数据库 session、FastAPI client、认证和 mock fixtures；`tests/unit/` 不依赖外部服务，`tests/integration/` 使用真实 PostgreSQL 验证跨层协作。
- 验证命令固定为：`uv run pytest tests/unit`、`uv run pytest tests/integration` 和 `uv run pytest`；单元测试不启动 Docker，集成测试必须能通过 Testcontainers 启动真实数据库。
- 新增功能必须按以下顺序执行：创建 `src/modules/<feature>/`；定义 models；定义 schemas；创建 FastCRUD `crud.py`；实现 service；暴露 routes；在 `interfaces/api/v1/__init__.py` 聚合 router；生成并应用 Alembic migration；补齐 unit/integration tests。

### `agent-server`：LangGraph Agent Runtime 准则

> 状态：当前已实现，是唯一的 LangGraph 应用边界。

#### 职责边界

`agent-server` 负责 Deep Agents 主线、LangChain 工具、MCP adapter 工具、Runtime Context、模型调用、checkpoint、interrupt/resume 与 LangGraph run 生命周期。

`agent-server` 不拥有 OpenDesign 业务数据库，不实现 FastAPI 业务 CRUD，不管理 `api-server` 进程，也不安装、启动、停止或监督 MCP Provider 进程。

#### 标准项目布局

```text
apps/backend/agent-server/
├── pyproject.toml
├── uv.lock
├── .env.example
├── .mcp.example.json
├── langgraph.json
├── app/
│   ├── settings.py
│   └── agent/
│       ├── agent.py
│       └── params/
├── skills/
├── memories/
└── tests/
```

`langgraph.json` 是本地 Agent Server graph 配置；`app/agent/agent.py` 是已编译 `agent` 的唯一主入口。

#### 组装、配置、状态与测试规则

- `apps/backend/agent-server/app/agent/params/` 只是 `create_deep_agent(...)` 的官方参数适配层，不得演变成自研配置框架、Agent runtime、业务 connector、domain selector 或 workflow router。
- Agent Server 通过官方 LangGraph、LangChain、Deep Agents 和 `langchain-mcp-adapters` 扩展点工作；不得以业务 API、Tauri 状态或静态 Provider 工具清单替代其 runtime context、checkpoint、MCP discovery、HITL 或工具策略。
- 共享 MCP 配置只使用官方 MCP config 形态；Agent Server 不应读取 Desktop Host 的本地 process id、command、cwd、env、port 等私有生命周期状态。
- `skills/` 只保存 Deep Agents `SKILL.md` 指令资源；`memories/` 只保存当前允许的 Agent memory 资源。二者不是 Python 业务模块，也不是 MCP tools。
- Agent Server 只读取自己的环境变量与模型秘密；不得读取 `api-server` 或 Provider 的环境文件。checkpoint、thread、run、interrupt/resume、Runtime Context 与模型调用错误由 LangGraph/Agent Server 负责，不得复制到 Desktop、业务 API 或 Provider。
- 验证必须留在 `agent-server/tests/` 内，持续覆盖 graph export、Runtime Context、middleware、HITL、MCP adapter 与失败场景。

### `mcp-providers`：FastMCP 软件适配包准则

> 状态：当前已实现。每个 Provider 是独立、可部署的工程软件适配包。

#### 职责边界

每个 `mcp-providers/<provider>` 负责对一个真实工程软件 API 进行 FastMCP/MCP 适配，提供 Tool、Resource、Prompt、输入输出 schema、风险 annotations 和真实软件错误。

Provider 不拥有 OpenDesign 业务数据、业务数据库、用户认证、Agent 编排、Agent checkpoint、thread、run 或 interrupt/resume 状态。Desktop/Tauri 是 Provider 生命周期控制面，负责 Provider 的安装、启动、停止、健康检查、端口、进程与日志；Provider 本身只负责软件适配与 MCP 协议实现。

#### 单个 Provider 标准布局

```text
apps/backend/mcp-providers/<provider>/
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

每个 Provider 维护自己的依赖、锁文件、虚拟环境、环境变量示例与测试；不得共享 Agent Server 的 `.venv`、LangGraph/Deep Agents 依赖或业务 API 数据库。

#### MCP 协议、schema、错误与测试规则

- `server.py` 只作为 FastMCP composition root；按真实软件复杂度拆分软件 API adapter、session、lifecycle、tools 与测试，不创建与真实软件 API 无关的产品 workflow 层。
- MCP schema 必须来自类型标注、Pydantic 与 docstring；不得维护自定义 MCP manifest、tool-contracts、私有工具协议或重复 schema 系统。
- Provider 负责返回真实的软件连接、输入校验、schema 与工具调用错误；不得将所有错误压缩为通用 `OpenDesignError`。
- Tool annotations、tags 与风险描述属于 Provider；Desktop 只展示和控制 server-level visibility，Agent Server 只通过官方 MCP adapter 在运行时发现和调用工具。
- 验证必须留在对应 Provider 项目内，至少覆盖 FastMCP tool contract、输入校验、外部软件 adapter、lifecycle 与失败场景。

### 后端单元协作、数据与安全边界

| 协作方向                           | 允许方式                             | 禁止方式                             |
| ---------------------------------- | ------------------------------------ | ------------------------------------ |
| Desktop/Tauri →`api-server`     | 明确的本地 HTTP API                  | 直接访问业务数据库                   |
| Desktop/Tauri →`agent-server`   | LangGraph SDK / HTTP                 | 在前端或 Tauri 执行模型工具          |
| Tauri → Provider                  | 进程生命周期与官方 MCP config 写入   | 在 Tauri 定义 Tool schema 或业务规则 |
| `agent-server` → Provider       | 官方 MCP /`langchain-mcp-adapters` | Python 直接导入 Provider             |
| `agent-server` ↔ `api-server` | 经批准的 HTTP 或 SDK 契约            | 共享 Python 包、数据库或环境文件     |

- 每个后端单元只读取自己的环境变量和秘密；不得把 API、模型、MCP 控制或工程软件凭证写入源码、普通配置、日志或其他后端单元的环境文件。
- 错误必须归属于实际知道它的层：业务 API 处理业务和 HTTP 错误；Tauri 处理本地进程与生命周期错误；MCP/FastMCP 处理连接、schema 和工具调用错误；Provider 处理软件 API 错误；LangGraph 处理 run、checkpoint 和恢复错误。不得压缩为无法定位的通用 `OpenDesignError`。
- `api-server` 必须执行认证、授权、资源所有权和输入校验；认证不能只依赖 Desktop/Tauri 的呈现或 loopback 网络边界。短期凭证、OAuth、管理员会话和服务端权限检查必须通过 infrastructure/auth 的统一入口实现。
- Knowledge/RAG、长期记忆、用户自管理 MCP、真实 RFEM E2E 等尚未完成或需单独设计的能力，不要在代码或文档中描述为已完成能力。

### 开发与验证

- `api-server` 落地后，必须覆盖模块业务逻辑、FastAPI HTTP 边界、PostgreSQL migration upgrade、认证/授权、缓存/限流、Taskiq 任务和失败场景；在服务实际创建前，本文只描述目标约束，不得把能力描述为已完成。
- Agent Server 继续验证 graph export、Runtime Context、middleware、HITL 和 MCP adapter；Provider 继续验证 FastMCP tool contract、输入校验、外部软件 adapter 与 lifecycle。测试与验证都必须留在对应独立项目内。
- 常用验证命令：
  - `cd apps\backend\api-server; uv run pytest tests/unit`
  - `cd apps\backend\api-server; uv run pytest tests/integration`
  - `cd apps\backend\api-server; uv run pytest`
  - `cd apps\backend\api-server; uv run alembic upgrade head`
  - `cd apps\backend\agent-server; uv run python -m pytest -q`
  - `cd apps\backend\mcp-providers\dlubal-rfem; uv run --extra test python -m pytest -q`
  - `cd apps\desktop; npm test`
  - `cd apps\desktop; npm run build`
  - `cd apps\desktop\src-tauri; cargo test`
  - `cd apps\desktop\src-tauri; cargo check`
  - `.\scripts\smoke-mainline-local.ps1`

当修改运行时、架构边界、业务 API、Agent Server、MCP server/tool 策略、官方配置、模型策略、用户可见行为或验证流程时，应同步更新 `docs` 中的对应文档。文档必须区分“已完成能力”“目标形态”“预留能力”“未完成能力”，并记录实际执行过的验证命令或明确阻塞条件。

## Desktop 开发架构准则

### Desktop 共享总则与架构边界

本节是 `apps/desktop` 所有开发活动的长期架构准则，适用于新增、修改、修复、重构、测试、配置、依赖、迁移和文档工作。Desktop Host 由 `src/` 中的 React/Vite Renderer 和 `src-tauri/` 中的 Tauri/Rust Core 共同组成；二者通过经过验证的 Tauri IPC 契约协作，但不复制对方的状态、运行时或业务逻辑。现有目录、命名、依赖关系、状态归属和实现方式可以证明当前状态，但不构成本节规则的规范来源，也不得用来削弱或反向修改这些规则。所有新建、修改、修复和迁移的代码必须遵守本节；未触及的遗留代码可以继续存在，但不得作为新实现模板。

- Renderer 负责用户意图输入、assistant-ui 任务/消息/运行状态展示、模型与连接器状态展示，以及 HITL resume 提交；不得执行模型工具、维护自定义 Agent 状态机或替代后端工具策略。
- Tauri Core 是本地宿主与控制面，负责窗口和本地权限、Agent Server 及已审核 MCP Provider 的进程生命周期、健康检查、端口、日志和官方 MCP 配置写入；目标 `api-server` 落地后，也由它托管该本地进程。
- Renderer 只经集中、带类型且有运行时校验的 IPC adapter 调用 Tauri command；Tauri command 不得成为 React UI state、LangGraph state、业务数据或 MCP Tool schema 的副本。
- Desktop 不承担 Agent 推理、模型调用、工具选择、跨软件编排、LangGraph checkpoint/thread/run/interrupt/resume 或 FastAPI 业务规则；这些能力分别归属于 Agent Server、MCP Provider 和目标 `api-server`。
- Desktop 的状态、错误、日志和权限只由实际知道它的层拥有。禁止用一个笼统的 OpenDesign runtime、错误类型或状态机压平跨层语义。

### Desktop Frontend (React/Vite) 开发架构准则

本节完整吸收 [alan2207/bulletproof-react](https://github.com/alan2207/bulletproof-react) 的 Project Standards、Project Structure、Components and Styling、API Layer、State Management、Testing、Error Handling、Security 和 Performance 九组指南。采用的是可扩展、按功能隔离、单向依赖、就近放置和尽早发现问题的原则，而不是上游示例应用的业务代码。

#### 固定技术栈

前端核心技术栈暂时固定为：

- 桌面运行时：Tauri v2。
- UI 框架：React 19。
- 语言与构建：TypeScript、Vite。
- 样式：Tailwind CSS v4。
- 基础组件：shadcn/ui + Base UI。
- AI 交互组件：assistant-ui。
- Markdown 渲染：react-markdown（基于 `@assistant-ui/react-markdown`）。
- 状态管理：Zustand。
- 单元/集成测试：Vitest + Testing Library + jsdom。

未经明确的架构决策，不得替换上述技术、并行引入第二套同类框架，或以兼容遗留代码为理由增加新的 UI 框架、CSS-in-JS 体系、构建器、流式渲染器、全局状态库、单元测试栈或私有 AI UI runtime。表单、校验、server cache、E2E 和错误追踪等辅助库可以按下述规则选择，但必须解决明确问题，并避免同类方案并存。

#### 工程标准

- 使用 ESLint 统一执行 JavaScript / TypeScript / React 代码质量和架构规则，尽早发现常见错误、危险写法、无效依赖和非法导入。
- 使用 Prettier 统一格式；编辑器应启用 format on save，CI 必须校验格式。格式化失败通常意味着语法或配置问题，应修复根因。
- TypeScript 必须启用 `strict`。大型重构先调整类型和公共契约，再按类型错误推进实现；禁止用 `any`、无依据断言或关闭检查绕过问题。
- TypeScript 只提供构建期检查。网络、IPC、持久化、用户输入等运行时数据仍必须验证，不能因为声明了类型就信任数据。
- 使用 Husky 等 Git hooks 在提交前运行 lint、format、类型检查和必要的快速测试；hooks 用于前移反馈，CI 仍是最终校验。
- 统一配置并使用 `@/* -> src/*` 绝对导入，避免 `../../../` 等脆弱路径。Vite、TypeScript、测试工具和 Storybook 的 alias 必须一致。
- 文件和目录统一使用 kebab-case；React 组件导出使用 PascalCase；hooks 使用 `useXxx`。测试文件使用 `.test.ts(x)` / `.spec.ts(x)` 中间扩展名；单元测试与集成测试必须放在与最近代码作用域同级的 `__tests__/` 目录，禁止将测试文件平铺在生产源码目录中，也不使用普通 `tests/` 目录承载单元/集成测试。
- 命名规范应由 ESLint 等工具自动执行，而不是依赖人工记忆。
- 所有变更必须通过 lint、format check、类型检查、相关测试和生产构建；只报告实际执行过的验证。

#### 项目结构与依赖方向

目标 `src` 结构如下；没有实际内容的目录不应提前创建：

```text
src/
├── app/          # 应用层：routes/pages、顶层组件、providers、router
├── assets/       # 全局图片、字体和其他静态资源
├── components/   # 跨 feature 共享的组件
├── config/       # 环境变量导出和全局配置
├── features/     # 按业务能力隔离的功能模块
├── hooks/        # 真正跨 feature 的 hooks
├── lib/          # 为应用预配置的第三方库和基础客户端
├── stores/       # 真正全局的应用状态
├── testing/      # 测试 setup、fixtures、mocks 和公共工具
├── types/        # 真正跨 feature 的 TypeScript 类型
└── utils/        # 真正跨 feature 的纯工具函数
```

`app/` 只负责应用装配、provider、路由和跨 feature 组合，不承载具体业务实现。`components/`、`hooks/`、`lib/`、`stores/`、`types/`、`utils/` 只接受已经被多个 feature 稳定复用且不带单一业务语义的代码。

每个 feature 默认采用以下内部结构，并仅创建实际需要的子目录：

```text
src/features/awesome-feature/
├── api/          # request declarations、fetchers、query/mutation hooks
├── assets/       # feature 私有资源
├── components/   # feature 私有组件
├── hooks/        # feature 私有 hooks
├── stores/       # feature 私有状态
├── __tests__/    # feature 内的单元测试与集成测试
├── types/        # feature 私有类型
└── utils/        # feature 私有工具
```

- 代码默认放入最接近其使用位置的 feature；只有出现真实、稳定的跨 feature 复用后才提升到共享目录。
- feature 之间禁止直接导入。跨 feature 协作在 `app/` 层组合，或先提炼不带业务方向的共享契约。
- 强制单向依赖：共享层不得导入 `features/` 或 `app/`；feature 不得导入 `app/`；`app/` 可以导入 feature 和共享层。
- 使用 ESLint `import/no-restricted-paths` 等规则自动禁止跨 feature 导入和反向依赖。
- 默认直接从具体文件导入，不为 feature 建立大范围 barrel `index.ts`。barrel 会隐藏依赖、诱发循环并可能妨碍 Vite tree-shaking。
- API 默认与 feature 共置；只有存在大量真正跨 feature 的请求时，才建立共享 API 目录。
- `components/ui/` 存放项目维护的 shadcn/ui 基础组件；可复用的 assistant-ui 组合可放在 `components/assistant-ui/`。带业务语义的组件始终留在对应 feature。
- 测试按最近作用域共置：`app/`、`config/`、共享组件或共享库的测试放入各自的 `__tests__/` 子目录；feature 的跨组件/跨 API 集成测试放入 `features/<feature>/__tests__/`。`src/testing/` 只存放跨作用域复用的 setup、fixtures、mocks 和测试工具，不承载测试用例；E2E 统一放在子项目根目录的 `tests/e2e/`。

#### 组件与样式

- 组件、样式、状态、类型、测试和辅助函数尽可能与使用位置共置；测试用例统一置于最近作用域同级的 `__tests__/` 子目录，以提升可读性并缩小变更影响面。
- 避免巨型组件，也不要在组件内部堆叠多个 `renderXxx()` 渲染函数。能被视为独立 UI 单元的部分应提取为独立组件。
- 保持组件命名、props、variants、事件和样式组合方式一致；一致性必须由 lint、format 和共享组件 API 共同保证。
- 组件接收过多 props 时，优先拆分职责，或使用 `children`、slots 和 composition；不要让布尔 props 不断增长。
- 共享组件必须从真实重复中提炼，避免没有使用证据的错误抽象。
- shadcn/ui 组件是复制到仓库后由项目维护的源码，不是不可修改的第三方黑盒；统一在 `components/ui/` 中适配 design tokens、variants、可访问性和测试。
- Base UI 提供 headless、可访问的交互 primitives；业务组件不得绕过项目封装到处直接拼装不同风格的基础控件。
- assistant-ui 使用其官方 primitives、hooks、runtime 和 adapter 扩展点；不得复制一套聊天组件协议或私有 runtime。具体 API 以官方最新文档为准。
- AI 文本和 Markdown 的渲染统一使用 react-markdown，并通过 assistant-ui 官方 `@assistant-ui/react-markdown` / `MarkdownTextPrimitive` 接入消息 text part；禁止并行维护 Streamdown 等第二套 Markdown renderer。
- Markdown 渲染统一使用 `MarkdownTextPrimitive`；代码高亮、数学公式和 Markdown 扩展通过 remarkPlugins（如 remark-gfm、remark-math）和 rehypePlugins（如 rehype-katex）、`componentsByLanguage` 等插件配置与组件映射进行扩展。
- 样式统一使用 Tailwind CSS v4 和项目 design tokens / CSS variables。禁止并行引入 styled-components、Emotion 等运行时 CSS-in-JS，也不引入第二套 utility CSS。
- 尽量使用构建期或零运行时样式，减少高频渲染界面的运行时开销。
- 可访问性属于组件契约：键盘操作、焦点、ARIA、颜色对比以及 disabled/loading/error 状态必须同时实现和测试。
- 使用 Storybook 隔离开发、展示和检查共享组件；重要的共享组件和交互状态应提供 stories。

#### API 层

- 每种远端协议只维护一个预配置 client 实例，集中处理 base URL、headers、序列化、超时、认证和通用错误；组件内禁止临时创建 client 或散落裸请求。
- 在当前固定栈下，普通 HTTP 默认基于原生 `fetch` 封装统一 client。若未来引入 axios、GraphQL client 等，必须通过明确架构决策替换或补足协议能力，不能形成重复客户端。
- API 请求必须先声明再消费，不在组件事件处理器中即兴定义。
- 每个 request declaration 至少包含：请求类型、响应类型、必要的运行时 validation schema、调用统一 client 的 fetcher，以及基于统一 server-cache 方案的 query / mutation hook。
- 请求声明与对应 feature 的 `api/` 共置，使 endpoint、类型、schema、fetcher 和 hook 可以一起发现和维护。
- API 响应类型应向下游推导，避免重复声明和手写不一致的数据形状。
- Tauri IPC 也视为外部数据边界：command 名称、参数、返回值和错误必须通过集中、带类型且可验证的 adapter 暴露，React 组件不直接拼装原始 IPC payload。
- assistant-ui 的数据连接使用与所选后端匹配的官方 runtime / adapter，不以普通 API hook 复制其消息和 stream 协议。

#### 状态管理

先按状态用途分类，再决定所有者和工具。禁止把所有状态放入单一全局 store。

##### 组件状态

- 组件私有状态从 `useState` 开始，并尽量靠近使用位置。
- 一个 action 需要协调多个字段或状态转换较复杂时使用 `useReducer`。
- 只有多个实际消费者需要时才提升状态；可以通过 props 或 composition 解决时，不立即引入 Context 或全局 store。

##### 应用状态

- 全局 modal、通知、主题和用户信息等真正跨应用状态才进入应用级 provider/store。
- Zustand 是固定的应用状态管理方案；全局状态和确有必要的 feature store 使用 Zustand slices、actions 和细粒度 selectors 组织。禁止并行引入 Redux Toolkit、MobX、Jotai、XState 等第二套全局状态库。
- React Context 仅用于低频、树范围内的依赖注入或 provider 配置，不作为另一套应用状态容器。中高频 Zustand 状态必须使用 selector，避免订阅整个 store。
- Zustand 只承载真正的应用/feature client state，不吞并组件私有状态、server cache、表单状态或 URL 状态。
- assistant-ui 自身的会话 UI 状态通过其 runtime 和 hooks 使用，不复制进通用全局 store。

##### Server cache 状态

- 服务器数据缓存不同于应用状态，不手写进普通全局 store。
- 统一选择一种 server-cache 方案负责缓存、失效、重试、并发和 mutation。React Query / TanStack Query、SWR 可服务 REST 或 GraphQL；Apollo、urql 适用于 GraphQL；RTK Query 适用于已经采用 Redux Toolkit 的架构。
- 在方案正式选定前不得各 feature 自行引入不同缓存库；选定后所有普通 server data 遵循同一 query-key、失效和错误约定。

##### 表单状态

- 简单表单可以使用 React controlled / uncontrolled primitives。
- 复杂、多字段或高验证负载表单可从 React Hook Form、Formik、React Final Form 中统一选择一种方案。
- 采用表单库后，建立项目级 `Form` 和字段封装，统一标签、错误、可访问性、提交和样式。
- 客户端 validation 可以统一使用 Zod 或 Yup，但不能替代可信边界的服务端/IPC 校验。

##### URL 状态

- 可分享、可刷新恢复或可深链接的资源标识、筛选、分页和排序应放入 path 或 query params。
- URL 状态通过统一 router 方案管理，组件不自行解析和拼接地址栏。
- 不需要持久或分享的临时 UI 状态不应滥用 URL。

#### 测试

- 单元测试与集成测试不得平铺在 `src/`、`app/`、`components/`、`config/`、`api/` 或 feature 根目录；必须遵守上述共置 `__tests__/` 目录规则。测试目录结构应反映被测模块或 feature 的边界，而不是按全局 test type 集中堆放。
- 测试重点放在集成测试和关键 E2E，它们最能证明应用各部分能够正确协作；单元测试用于共享组件、纯函数和单组件中的复杂逻辑。
- 单元测试必须快速、隔离，不通过大量 mock 只验证实现细节。
- 集成测试以 feature 和用户行为为边界，验证组件、状态、API 和交互的组合。内部实现重构不应迫使行为测试重写。
- E2E 从用户视角自动化完整应用和高价值流程。
- 单元测试和集成测试统一使用 Vitest 作为测试运行器、jsdom 作为 DOM 环境，不并行维护 Jest 等第二套单元测试栈。
- React 组件和 feature 集成测试统一使用 Testing Library 和 `user-event`，按真实用户可见和可操作的结果断言，优先 role、label、visible text 和可访问状态，不读取组件内部 state。
- 使用 Playwright 编写 E2E；本地可使用可视浏览器调试，CI 使用 headless 模式。
- 使用 MSW 构建可复用的模拟 API、handlers 和数据模型。通过真实请求边界测试，不普遍 mock `fetch`，也不把假数据硬编码进组件。
- 测试至少覆盖与变更相关的成功、加载、空状态、错误、取消/重试、权限和并发场景。

#### 错误处理

- 在统一 API client / interceptor 中集中规范化 API 错误，并处理错误通知、未授权登出、token refresh、超时和可重试分类。
- 不吞掉原始错误 cause 和诊断上下文；用户提示与技术日志分离，敏感数据不得进入 UI 或日志。
- React error boundary 应分布在可独立恢复的区域，而不是只在应用根节点放一个边界。局部错误不应使整个应用不可用。
- 预期错误通过明确状态呈现；表单 validation、404、权限拒绝等正常控制流不依赖 error boundary。
- 生产环境使用 Sentry 等成熟服务追踪异常，并上传与 release 匹配的 source maps。
- 错误追踪必须配置环境区分、采样和敏感数据清洗。

#### 安全

- 客户端认证只改善用户体验，不能保护资源；可信后端必须再次执行 authentication、authorization、输入校验和资源所有权检查。
- Authentication 用于确认用户身份，Authorization 用于判断该身份能否执行具体操作。
- 短期 token 优先只保存在应用内存。必须持久化的 Web session 优先使用服务端设置的 `HttpOnly`、`Secure`、合适 `SameSite` cookie。
- 默认禁止把认证 token 放入 `localStorage` / `sessionStorage`，因为 XSS 可以读取并窃取它们。
- Tauri 中需要持久化的长期秘密使用经过审查的系统安全存储方案；普通前端存储、源码、日志和配置文件不得保存秘密。
- 用户信息可以作为全局状态供 UI 使用，但存在用户对象不等于拥有服务端权限。
- 所有用户输入、模型内容和不可信 HTML 在展示前必须使用可信 renderer、allowlist 和 sanitization；禁止将未经处理的内容交给 `dangerouslySetInnerHTML`。
- Markdown 渲染必须配置安全的 URL/图片协议和 sanitization；不得为了兼容模型输出关闭 link safety 或放宽为任意原始 HTML。
- RBAC 用角色控制粗粒度能力；PBAC / policy checks 用所有者、资源、动作和环境条件控制细粒度权限。
- 前端 RBAC/PBAC guard 只用于呈现和交互，不能替代可信执行边界的最终授权。
- 遵循 OWASP Client-side / Web Top Risks，重点防止 XSS、CSRF、注入、开放重定向、依赖供应链和敏感数据泄露。

#### 性能

- 先测量再优化，关注启动时间、bundle/chunk、主线程阻塞、交互延迟、内存和高频重渲染。
- 代码分割优先放在 route 层或明显的重型 feature 边界，使初始加载只包含必要代码。
- 避免过度拆分 chunk；过多请求和加载边界同样会降低性能。
- 不把所有数据放在一个 state 中；按使用范围拆分并保持状态局部，避免无关组件重渲染。
- 昂贵初始计算使用惰性 initializer：`useState(() => expensiveComputation())`，不要写成 `useState(expensiveComputation())`。
- Zustand store 按 feature/slice 拆分，通过细粒度 selector 只订阅组件实际使用的字段；禁止组件无必要订阅整个 store。优化前后必须有 profiler 证据。
- 谨慎使用 Context。先考虑 lifting state、composition 和拆分 provider；中高频共享状态使用 Zustand selector。
- 合理使用 `children` / slots 隔离与父级局部状态无关的子树，减少不必要的重渲染。
- Markdown 渲染使用 Memoization 组件（如 `unstable_memoizeMarkdownComponents`），避免每个 token 到达时重建整段富文本子树。
- 样式继续使用 Tailwind CSS v4 这类零运行时方案，不引入运行时生成样式的 CSS-in-JS。
- 非首屏图片使用 lazy loading；优先 WebP/AVIF，并使用 `srcset` / `sizes` 按设备显示尺寸加载。
- 使用 Lighthouse、PageSpeed Insights 和 Web Vitals 持续观察可量化指标，同时以真实桌面交互测量作为验收依据。
- 在用户很可能访问且收益大于网络与内存成本时预取数据。若统一采用 TanStack Query，可使用 `queryClient.prefetchQuery`。
- 性能优化必须提供可复现的前后测量或回归测试，不以牺牲正确性、类型安全、可访问性和可维护性换取未经证实的微优化。

### Desktop Core (Tauri/Rust) 开发架构准则

本节只适用于 `apps/desktop/src-tauri`。它是独立 Cargo 项目，应遵循 Tauri v2 的标准项目形态：`Cargo.toml`、`Cargo.lock`、`build.rs`、`tauri.conf.json`、`src/`、`capabilities/` 与 `icons/`。`main.rs` 只调用库入口，实际 Desktop Core 代码与 composition root 放在 `lib.rs` 和其模块中。[Tauri 项目结构](https://v2.tauri.app/start/project-structure/)

#### 固定技术栈与工程标准

- 固定使用 Tauri v2、Rust、Cargo、Tauri async runtime/Tokio、`serde`/`serde_json` 作为 IPC 序列化基础，并以 `thiserror` 等最小依赖表达可诊断错误。未经明确架构决策，不得并行引入第二个桌面运行时、IPC 框架、异步运行时、进程管理框架或秘密存储体系。
- `Cargo.toml` 是唯一的 Rust 依赖声明；`Cargo.lock` 必须提交，`target/` 不得提交。新增 crate 必须解决明确的本地宿主问题，说明安全、体积、维护与现有官方 Tauri plugin 的取舍。
- 使用 `rustfmt`、Clippy、Cargo test 与 Cargo check 作为基础质量门。Rust 模块、函数、变量和文件使用 `snake_case`，类型、trait 和 enum 使用 `PascalCase`；禁止为绕过所有权、并发或错误检查滥用 `unwrap()`、`expect()`、`unsafe`、`#[allow]` 或宽泛 trait object。
- 应用静态配置仅位于 `tauri.conf.json`、`capabilities/`、必要时 `permissions/` 和 `build.rs`；不得将秘密、运行时进程 ID、端口、日志、MCP Tool schema 或业务数据写入其中。

#### 项目结构与依赖方向

目标 `src-tauri` 结构如下；没有实际内容的目录不应提前创建：

```text
src-tauri/
├── Cargo.toml                     # Rust 依赖与 lint 配置
├── Cargo.lock                     # 可复现依赖锁定
├── build.rs                       # tauri_build 与 application command manifest
├── tauri.conf.json                # 窗口、bundle、CSP 与静态 Tauri 配置
├── capabilities/                  # 按 window/webview label 授权的 capability
├── permissions/                   # 按需定义本应用 command 的最小权限与 scope
├── icons/                         # 应用图标
├── binaries/                      # 仅放需要随包分发的已审核 sidecar
├── src/
│   ├── main.rs                    # 仅调用 opendesign_desktop_host::run()
│   ├── lib.rs                     # 唯一 composition root 与 run() 入口
│   ├── app/                       # Builder、插件注册、managed state、生命周期
│   ├── commands/                  # 薄 Tauri IPC command 适配层
│   ├── services/                  # 本地控制面 use case 与 ports
│   ├── domain/                    # 纯本地控制面类型、策略、状态模型
│   ├── infrastructure/            # 进程、文件、端口、日志、HTTP/OS 适配
│   └── error.rs                   # 面向 IPC 的安全错误映射
└── tests/                         # Cargo integration / control-plane tests
```

依赖方向固定为 `app -> commands -> services -> domain`，以及 `app -> infrastructure -> services::ports / domain`。

- `lib.rs` 只装配 Tauri Builder、plugins、managed state、生命周期与全部 command 注册；`main.rs` 不承载业务逻辑。
- `commands/` 只负责 IPC 参数反序列化、必要校验、调用 service、映射结果和安全错误；不得直接管理子进程、写入配置或承载业务规则。Tauri command 可放在独立模块，但名称在全应用仍必须唯一，并在唯一的 `invoke_handler` 中集中注册。[Tauri Commands](https://v2.tauri.app/develop/calling-rust/)
- `services/` 负责 Agent Server 与 Provider 的 install/start/stop/health/logs/config write 等本地控制面用例，并经明确 ports 使用系统能力。
- `domain/` 保持纯粹，不依赖 Tauri、窗口、Tokio、文件系统或具体 Provider 实现；不得存放 MCP Tool schema、Agent 领域模型或业务 API 规则。
- `infrastructure/` 实现进程、端口、文件、日志、健康检查、系统凭证和网络等具体适配；不得反向依赖 `commands/` 或 `app/`。

#### IPC、状态与异步

- 每个 command 使用显式请求/响应 DTO：输入实现 `Deserialize`，成功值与错误实现 `Serialize`，跨 IPC JSON 字段统一使用 `camelCase`。失败返回保留真实错误类别的 `Result<T, CoreCommandError>`，仅暴露安全消息；不得将全部错误压缩为通用 `OpenDesignError`，也不得将路径、命令行、环境变量或秘密暴露给 UI。[Tauri command 错误处理](https://v2.tauri.app/develop/calling-rust/)
- 耗时 I/O、健康检查、进程等待和日志消费必须使用 `async` command 或 `tauri::async_runtime::spawn`；同步 command 会在主线程执行，不得阻塞窗口或 Webview。
- 通过 `app.manage(...)` 注册有限的控制面状态；command 使用 `State<T>`，后台任务复制 `AppHandle` 后重新取得状态。状态只能保存进程注册表、child handle、健康状态、停止信号和日志句柄，不能保存 React UI state、业务数据或 LangGraph 状态。[Tauri State Management](https://v2.tauri.app/develop/state-management/)
- 锁的临界区必须短，严禁跨 `.await` 持有普通 `MutexGuard`；只有确实需要跨 await 保护 I/O 资源时才使用 async mutex。由 Tauri 管理的 `State<T>` 不再额外包一层 `Arc`。
- Event 只用于小型、无返回值的状态通知；不得用于关键命令、权限决定或高吞吐日志流。进程 stdout/stderr 等有序流使用 Tauri Channel 或由 Rust 侧收集后按需查询；前端订阅必须在组件卸载时注销。[Tauri Event 与 Channel](https://v2.tauri.app/develop/calling-frontend/)

#### 进程、Provider、权限与秘密

- Agent Server 和 MCP Provider 都由 Tauri service 监督：明确启动前置条件、健康探测、端口分配、超时、停止、进程树回收和有界退出清理。对结果未知的启动、停止或超时，不得盲目重试；先查询真实进程与健康状态。
- Tauri 只允许启动审核目录中的固定程序、固定工作目录和经过验证的参数；React 不得获得通用 shell/进程执行能力。生产包如需分发外部二进制，使用 `binaries/` 和 `bundle.externalBin`，按目标平台提供带 target triple 后缀的构件，并经官方 shell plugin 启动和监督。[Tauri Sidecar](https://v2.tauri.app/develop/sidecar/)
- 写入 Agent Server MCP 配置时只使用官方 MCP config 形态；不得创建私有 MCP manifest、tool-contract、工具白名单协议或复制 Provider schema。
- Capability 文件放在 `capabilities/`，按 window/webview label 和最小权限设计；不得使用无必要的 `*`、宽泛默认权限或重叠 capability。多个 capability 的权限会合并，应视为安全边界合并。[Tauri Capabilities](https://v2.tauri.app/security/capabilities/)
- 每个自定义 command 都必须在 `permissions/` 中声明最小允许范围，并由 capability 显式授予；`build.rs` 通过 `AppManifest::commands(...)` 维护可被前端调用的 command 清单。Capability 只是 Webview 到 Rust 的授权层，Rust service 仍必须验证 Provider 标识、文件路径、端口、参数、资源所有权和状态前置条件。
- 远程 URL 不得获得本地 IPC 权限。凭证、token、Provider 环境变量及日志脱敏规则由专门安全适配管理；不得写入源码、`tauri.conf.json`、普通配置、IPC 错误或日志。

#### 测试、验证与文档

- 纯 domain 与 service 策略使用快速 Rust 单元测试；`tests/` 验证 command/service/infrastructure 协作、进程监督、健康失败、端口冲突、日志隔离、权限拒绝与退出清理。单元测试通过 ports 或临时受控子进程替代真实 Agent Server、Provider 和工程软件。
- 使用 Tauri mock runtime 验证本地 Core 行为；关键跨 IPC、窗口与权限流程再采用官方 WebDriver E2E 路径。[Tauri Tests](https://v2.tauri.app/develop/tests/)
- Rust 变更至少执行 `cd apps\\desktop\\src-tauri; cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test` 与 `cargo check`；只报告实际执行过的验证。
- 修改本地进程策略、capability/permission、IPC 契约、Agent Server/Provider 生命周期、MCP 配置写入或用户可见行为时，必须同步更新对应 `docs`，并明确区分已完成、目标、预留与未完成能力。

## 项目开发文档治理准则

基于业界高星/成熟项目（Supabase、Backstage、Grafana、GitHub Docs、Kubernetes 及 Diátaxis 框架）的混合治理模式，OpenDesign 采用“文档即代码”(Docs-as-Code) 治理规范。

本节适用于技术文档的新增、修改、评审、迁移、归档和删除。只要代码、配置、架构边界、验证流程或用户可见行为发生变化，就必须判断是否需要同步更新文档，并明确记录无需更新的理由。

### 1. 核心架构与事实源（SSOT）体系

- **单一事实源 (SSOT) 阶梯约束**：
  - **产品方向唯一事实源**：`docs/PRODUCT_POSITIONING.md` (`ssot_level: primary`)。
  - **系统架构唯一事实源**：`docs/architecture/windows-desktop-agent-core-loop.md` (`ssot_level: primary`)。
  - **补充架构与开发测试指南**：`docs/architecture/current-architecture.md`、`docs/architecture/*.md`、`docs/development/DEVELOPMENT_TESTING.md`、`docs/development/python-environments.md` 和 `docs/architecture/adr/` (`ssot_level: secondary`)。
  - **阶段背景与演进参考**：`docs/superpowers/specs/`、`docs/superpowers/plans/` 和 `docs/CHANGELOG.md` (`ssot_level: background`)。历史文档与 Spec 不得优先于正式产品定位、当前代码和当前架构事实源。

### 2. Diátaxis 四向内容模型

所有技术文档必须明确其所属的 Diátaxis 内容类型：
- **Tutorials（教程/上手）**：学习导向，手把手引导完成快速搭建与冒烟测试（如 `docs/development/getting-started.md`）。
- **How-to Guides（操作指南）**：问题导向，解决具体场景的操作步骤（如 `docs/development/DEVELOPMENT_TESTING.md`）。
- **Reference（参考手册）**：信息导向，中立精准的字典与规范（如 `docs/development/python-environments.md`、ADR、自动生成的 API/Schema）。
- **Explanation（架构原理）**：理解导向，深入解释设计理念与分层约束（如 `docs/PRODUCT_POSITIONING.md`、`docs/architecture/windows-desktop-agent-core-loop.md`）。

### 3. Backstage + Supabase 代码就近原则 (Co-location)

- **全局工程/全栈架构文档**：存放在根目录 `docs/`（如 `docs/architecture/`、`docs/development/`）。
- **子模块私有实现文档**：坚决避免“根目录大杂烩”，采取就近原则下沉至各子项目下：
  - 桌面宿主（React 19/Vite + Tauri Rust）：`apps/desktop/docs/`
  - Agent Server（LangGraph Runtime）：`apps/backend/agent-server/docs/`
  - MCP Providers（FastMCP 适配包）：`apps/backend/mcp-providers/docs/`
- **历史归档隔离区**：已废弃或替代的历史文档一律移入 `docs/_archive/`，禁止留存在正规导航或根目录中。

### 4. Grafana + Kubernetes "Docs-as-Code" PR 门禁与责任制

- **功能代码与文档同 PR 演进**：修改架构边界、IPC 契约、配置、工具策略或依赖时，必须在同一个 PR 中提交对应文档的更新。
- **PR 影响度检查清单 (PR Checklist)**：开发者提交 PR 时必须在模板中明确声明文档影响范围或不需要更新的原因。
- **CODEOWNERS 责任人校验**：各目录文档由对应模块团队（`@team/architecture`、`@team/desktop`、`@team/backend`、`@team/mcp`）负责审阅维护。
- **YAML Frontmatter 元数据头**：所有 Markdown 文档头部必须包含规范的元数据（`title`, `owner`, `status`, `ssot_level`, `last_updated`），模板参照 `docs/templates/doc-header-template.md`。

### 5. Reference 自动生成禁令

- FastMCP Tool Schema、OpenAPI 接口字典、Tauri IPC 命令列表、数据库 ORM Schema 等结构化参考手册，**必须严格由代码/注解自动导出生成，严禁手写维护第二份 Markdown 副本**。

## 官方框架知识与架构策略

当任务涉及 LangChain、LangGraph、Deep Agents、LangSmith、assistant-ui 和 FastMCP 时：

- 优先使用 `D:/AI/Opendesign/.agents/skills` 中的本地工作区技能，而不是依赖记忆。同时遵守活动提示中的 “Skill roots” 表，因为技能位置可能随会话变化。
- 处理 LangChain、LangGraph 和 Deep Agents 工作时，请使用本地存在的相关技能，包括 `ecosystem-primer`、`framework-selection`、`langchain-dependencies`、`langchain-fundamentals`、`langchain-middleware`、`langchain-rag`、`langgraph-cli`、`langgraph-fundamentals`、`langgraph-human-in-the-loop`、`langgraph-persistence`、`deep-agents-core`、`deep-agents-memory`、`deep-agents-orchestration` 和 `managed-deep-agents`。
- 处理 LangSmith 工作时，请使用本地存在的相关技能，包括 `langsmith-trace`、`langsmith-dataset` 和 `langsmith-evaluator`。
- 处理 assistant-ui 工作时，请使用本地存在的相关技能，包括 `assistant-ui`、`setup`、`runtime`、`primitives`、`thread-list`、`tools`、`streaming`、`cloud`、`markdown`、`copilots`、`observability`、`react-mcp` 和 `update`。
- 处理 FastMCP 工作时，由于本项目没有本地 FastMCP 技能，所以直接使用已连接的 `gofastmcp` MCP 文档服务器。
- 获取框架知识时，优先使用已连接的 MCP 文档服务器，而不是通用网页搜索：
  - `assistant-ui`：用于 assistant-ui 文档和示例。
  - `docs-langchain`：用于 LangChain、LangGraph、Deep Agents 和 LangSmith 文档。
  - `gofastmcp`：用于 FastMCP 文档。
  - `reference-langchain`：用于 LangChain、LangGraph、Deep Agents 和 LangSmith 的 API 参考。
- 处理上述框架时，不按记忆、个人偏好或通用经验自研架构；必须先查阅对应本地技能和已连接 MCP 文档服务器，并采用该框架官方推荐的架构、职责边界、组合方式和扩展点。不同框架组合使用时，也以官方集成方式和官方职责分层为准。
- 如果官方技能或文档无法覆盖需求，先暂停改动和实现代码，说明官方路径的缺口、为什么不适用。

--- 项目文档 ---

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, invoke the `skill` tool with `skill: "graphify"` before doing anything else.

Rules:

- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
