# MCP Providers

MCP Providers 是 OpenDesign 第一方 provider package 区域。每个 provider 通过 FastMCP / MCP 暴露工具，并在 provider 内拥有 schema、annotations、tags 和协议行为，而不是放到 Desktop Host 或 Agent Server。

## Language

**MCP Server**:
通过官方 MCP 协议暴露工具的 provider process。
_Avoid_: Agent plugin、frontend tool bundle、private RPC service

**First-Party Provider**:
本仓库内维护的 MCP server，路径为 `apps/mcp-providers/<provider>`。
_Avoid_: Built-in Agent Server tool、Desktop Host feature flag

**FastMCP Package**:
使用 FastMCP 构建 provider 的 Python package，并拥有 tool definitions、schemas、annotations、tags 和 tests。
_Avoid_: Manifest-only package、custom protocol package

**MCP Tool Schema**:
由 FastMCP / MCP 从类型标注、Pydantic models 和 docstrings 暴露出来的 schema。
_Avoid_: Desktop manifest schema、duplicated tool contract

**Tool Annotation**:
provider 拥有的 metadata，用于描述 read-only、destructive、idempotent 或其他安全属性，并参与 runtime HITL policy。
_Avoid_: UI permission、本地 allowlist

**Tool Tag**:
provider 拥有的 metadata，用于工具分组或描述，包括 visibility grouping。
_Avoid_: Product workflow category、Agent route

**Visibility Route**:
provider custom route，供 Desktop Host 查询或切换 server-level visible tools。
_Avoid_: Per-session policy、model authorization、MCP protocol replacement

**RFEM Provider**:
当前第一方 Dlubal RFEM MCP provider，用于显式本地 RFEM 集成和验证。
_Avoid_: 默认内置 workflow、generic MCP registry

**RFEM E2E Evidence**:
来自真实 RFEM 6 安装和授权环境的人类可验证证据。自动 mock 或 unit tests 不能替代它。
_Avoid_: Mock pass、smoke-only validation

## Boundary Rules

- 新第一方 provider 应位于 `apps/mcp-providers/<provider>`，作为独立 FastMCP package，并提供 package tests。
- MCP tool names、schemas、annotations、tags 和 call behavior 必须来自 FastMCP / MCP 机制，不维护私有 manifest 或重复 schema 系统。
- Desktop Host 可以管理本地 process lifecycle 和 server-level visibility，但不拥有 provider tool schemas。
- Agent Server 可以通过 MCP adapter 路径发现和调用 provider tools，但不管理 provider process lifecycle。
- 用户自管理任意 MCP servers、remote MCP endpoints、per-session visibility 和真实 RFEM E2E，除非当前代码和架构文档明确显示已完成，否则都不是已完成能力。

## RFEM hardening status

- 已完成：RFEM 脚本在 provider 私有 one-shot worker 中运行；父进程实施单飞、120 秒 deadline、bounded stdout/stderr 和结构化 MCP result/error。
- 已完成：health 区分 configured、installed、process、API、execution 与 visible tools；它是诊断，不等同于 Tauri readiness。
- 已完成：visibility custom route 由 Tauri 私有 control token 保护；token、worker PID 与进程树状态不进入 Agent Server 或 MCP config。
- 已审计：`run_rfem_script(code)` 是受进程边界约束的通用脚本工具；其 destructive/non-idempotent annotations 是准确行为提示，但不等于模型/对象前置条件强制。见 [RFEM 恢复前置条件审计](../../docs/architecture/dlubal-rfem-resume-precondition-audit.md)。
- 未完成：真实 RFEM E2E、worker CPU/memory quotas、RFEM rollback/calculation cancellation，以及 HITL Resume 后的模型/对象身份、任务前置条件和部分执行分类。AST validator 与 worker 都不得描述为完整 sandbox。
