# OpenDesign 仓库说明

本说明适用于整个仓库。更近的 AGENTS.md 会为所在目录增加规则；跨越多个作用域时，必须阅读并遵循所有适用文件。

## 产品基线与事实源

OpenDesign 是面向工程垂直领域的本地优先智能体工作台，将工程意图转为可审查、可恢复、可验证的权威工程软件操作。产品不由单一学科、厂商、Provider 或当前 framework 选择定义；RFEM 是首个验证领域，不是永久边界。

| 问题                                                          | 事实源                                                                                                                                                   |
| ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 产品为何存在、哪些内容不在范围内？                            | [产品](docs/product.md)                                                                                                                                  |
| 当前哪些能力已实现、接通、部分实现或缺失？                    | [当前状态](docs/status.md) 及其代码、configuration、test 链接                                                                                            |
| 哪些 runtime unit 通信、状态归谁？                            | [架构总览](docs/architecture/overview.md) 和最近的模块架构文档                                                                                           |
| 最终系统希望演进成什么结构？                                  | [目标架构](docs/architecture/target-architecture.md)；它不证明当前已经实现                                                                               |
| 当前独立 Business API 的边界、已实现 slice 与后续目标是什么？ | [当前状态](docs/status.md)、[api-server 架构](apps/backend/api-server/docs/architecture.md) 与 [目标 API Server](docs/architecture/target-api-server.md) |
| 如何安装和启动当前仓库？                                      | [开发环境](docs/development/setup.md)                                                                                                                    |
| 各 deployable unit 如何验证？                                 | [测试](docs/development/testing.md)                                                                                                                      |
| 文档如何分类、更新和淘汰？                                    | [文档治理](docs/governance.md)                                                                                                                           |
| 其他维护文档在哪里？                                          | [文档地图](docs/README.md)                                                                                                                               |

当前 code、configuration 和新近执行的 test 是实现主张的证据；产品和 roadmap 描述方向；ADR 记录长期决策。Spec、Plan、Changelog 和历史材料只能提供背景，不可取代当前证据或架构。

## 品牌与运行接口

`OpenDesign` 是产品、窗口、安装包和用户可见文本的名称。保留 Tauri `productName`、`mainBinaryName`、现有 application identifier、产品提示和展示品牌；不要把这条规则理解为删除产品名称。

运行时字段、事件、环境变量、Store namespace、storage key、route 和内部 sentinel 不以品牌命名。优先直接采用 framework 的官方 contract；框架留给应用命名的位置使用职责名称。Cargo/npm/Python distribution 可使用职责名称，但不得改变最终安装产物的 OpenDesign 品牌或现有 application identifier。

## 修改前

1. 将每项职责归类为 Desktop Frontend、Tauri Core、Agent Server、MCP Provider 或 documentation/testing。
2. 阅读最近的 AGENTS.md、相关当前架构文档，以及拥有行为的 source/configuration/test。
3. 在设计前确认允许的 communication protocol、权威 state owner、error owner 与 verification command。
4. 分开记录观察到的当前行为与期望行为；能力未实现前必须表述为缺失。
5. 将无关 tracked/untracked worktree change 视为用户所有；不得覆盖、删除、stage、format 或 commit。

新增 capability、runtime unit 或长期 boundary 前，还要阅读目标架构；实现尚不存在的 Business API 前，必须先阅读目标 API Server。目标文档约束方向，但任何实现主张仍须回到当前 code、configuration 和 test。

若请求需要长期例外，应在实施前说明范围与代价，并在适当架构文档或 ADR 记录已批准的决策。

## 仓库级边界

- Desktop Frontend 拥有用户意图、UI composition、assistant presentation 与 approval/resume submission；经窄、typed、runtime-validated IPC 与 Tauri 通信，经支持的 LangGraph SDK/HTTP 与 Agent Server 通信。不得执行 model/tool、监督 process、直接访问工程软件或复制权威 Agent state。
- Tauri Core 当前拥有 Windows/webview permission、开发态 `apps/backend/agent-server` 与 Phase 1 `apps/backend/api-server` 的固定启动、loopback port、readiness、生命周期状态和退出清理，并通过原生目录选择器向 API 内部 intent route 提交路径；它不管理 `apps/backend/mcp-providers`，不写 MCP config、不持有 Provider control token、也不暴露通用 process API。Tauri 不拥有 model reasoning、Agent orchestration、business transaction、工程 workflow 或 Provider tool schema；API token、data directory、database URL 和原始路径不进入 WebView 或 Agent Server。
- Agent Server 拥有 LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection 与 interrupt/resume；通过已校验标准 MCP config discovery Provider capability；不 import Provider package，也不管理 Provider process。
- MCP Provider 适配一个真实工程软件 API，拥有 typed tool contract、validation、risk annotation、session 与外部软件 error；不拥有 Agent orchestration、产品数据、UI state 或 Desktop 管理的 process lifecycle。
- deployable unit 之间只用明确 Tauri IPC、LangGraph SDK/HTTP 或标准 MCP contract 通信；不得用 cross-project import、共享 runtime state、重复 schema 或直接访问私有 file 替代。
- state 与 error 保持在实际知道它的层；保留有意义的 error category，只暴露安全 boundary representation；不得泄露 secret、credential、raw command、environment value 或不必要 local path。
- apps/backend 只是组织目录，不是 shared Python project。Agent Server 和每个 Provider 独立维护 dependency、lock、virtual environment、configuration、secret 与 test；不得创建 repository-root Python environment 或 shared backend runtime。
- 优先使用官方 framework protocol 与 extension point。structured contract 必须来自权威 typed source，不能手工维护重复 reference。

## 作用域说明与验证

| 工作区域                                        | 必读本地说明                                                                                                                         | 本地架构                                                                                                 |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------- |
| apps/desktop/** 的共同边界                      | [Desktop](apps/desktop/AGENTS.md)                                                                                                    | [Desktop 架构](apps/desktop/docs/architecture.md)                                                        |
| apps/desktop/src/** 下的 Desktop Frontend       | [Frontend](apps/desktop/src/AGENTS.md)                                                                                               | [Frontend 工程规范](apps/desktop/docs/frontend-engineering.md)                                           |
| apps/desktop/src-tauri/** 下的 Tauri Core       | [Tauri](apps/desktop/src-tauri/AGENTS.md)                                                                                            | [Tauri 工程规范](apps/desktop/docs/tauri-engineering.md)                                                 |
| apps/backend/agent-server/** 下的 Agent Runtime | [Agent Server](apps/backend/agent-server/AGENTS.md)；修改 memories 时继续阅读 [Memory](apps/backend/agent-server/memories/AGENTS.md) | [Agent Server 架构](apps/backend/agent-server/docs/architecture.md)                                      |
| apps/backend/api-server/** 下的 Business API    | [api-server](apps/backend/api-server/AGENTS.md)                                                                                      | [api-server 架构](apps/backend/api-server/docs/architecture.md)                                          |
| apps/backend/mcp-providers/** 下任一 Provider   | [MCP Provider](apps/backend/mcp-providers/AGENTS.md)                                                                                 | [Provider 架构](apps/backend/mcp-providers/docs/architecture.md)                                         |
| apps/backend/plugins/** 下的新插件包            | [Plugin Provider](apps/backend/plugins/AGENTS.md)                                                                                    | [新 Provider 边界](apps/backend/plugins/docs/architecture.md)；ADR 0013 接受的目标，当前能力仍须逐项验证 |

跨作用域改动遵循每个匹配本地说明，并验证每个受影响 owner；本地规则只细化边界，不转移所有权。

- 运行适用作用域说明和[测试](docs/development/testing.md)要求的 focused/full command；只报告实际执行项，并把失败或跳过的 external check 明确列为限制。
- 文档改动必须在仓库根目录运行 pwsh -NoProfile -File scripts/check-docs.ps1，并在受影响 path 运行 git diff --check。
- runtime boundary、public contract、setup、verification 或 user-visible behavior 变化时同步更新长期文档；不得为每个 feature 创建实现流水账。
- 不得将 target、roadmap、计划目录、mock result 或一次成功 tool invocation 表述为当前已验证能力；使用[当前状态](docs/status.md)的状态用语与证据规则。
- framework 或 toolchain 的版本敏感工作先读取当前会话中相关官方 skill，并在需要时核对官方文档；不要把容易过期的完整 API 手册、版本矩阵或 skill 清单复制进 AGENTS.md。
- commit 前检查 git status --short 和 staged diff；只 stage 预期 file。相关检查未运行或限制未记录前不得声称完成。

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, invoke the `skill` tool with `skill: "graphify"` before doing anything else.

Rules:

- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Browser Automation

Use `agent-browser` for web automation. Run `agent-browser --help` for all commands.

Core workflow:

1. `agent-browser open <url>` - Navigate to page
2. `agent-browser snapshot -i` - Get interactive elements with refs (@e1, @e2)
3. `agent-browser click @e1` / `fill @e2 "text"` - Interact using refs
4. Re-snapshot after page changes
