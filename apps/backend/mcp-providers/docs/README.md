Last verified: 2026-08-28

# MCP Providers

`apps/backend/mcp-providers` 是工程软件 MCP 适配包的集合。每个 Provider 都是独立 Python 项目，拥有自己的 `pyproject.toml`、`uv.lock`、`.venv`、配置和测试；它们不共享 Agent Server 的 Python 环境，也不互相直接导入。

当前只有一个真实 Provider：[`dlubal-rfem`](../dlubal-rfem/README.md)。目录结构和运行边界见 [Provider architecture](architecture.md)，修改本目录时还须遵循 [`AGENTS.md`](../AGENTS.md)。

## 职责

Provider 负责：

- 将一个真实工程软件 API 适配为 FastMCP tools；
- 用类型标注、Pydantic、docstring、tags 和官方 annotations 定义工具契约；
- 校验输入，管理软件 API session，并保留软件自身有意义的失败语义；
- 在各自 package 中验证 FastMCP contract、adapter、session、lifecycle 和失败路径。

Provider 不负责 Agent 编排、LangGraph state、业务数据、用户授权策略或自身长期进程的安装和监督。Desktop/Tauri 是本地进程与 MCP 配置控制面；Agent Server 在每次运行时通过标准 MCP 发现可见工具。

## 新增 Provider

1. 在 `apps/backend/mcp-providers/<provider>` 创建独立 uv package、锁文件、环境变量示例和测试。
2. 以 FastMCP composition root 注册带类型的 tools；不要维护自定义 manifest、重复 JSON schema 或 Agent 侧静态工具清单。
3. 在 Desktop/Tauri 增加经过审核的 lifecycle adapter、健康检查和 catalog 集成。启动成功后由 Tauri 把经过校验的 loopback endpoint 写入 Agent Server 的 `.mcp.json`。
4. 让 Agent Server 通过现有 MCP middleware 执行 `tools/list` / `tools/call`。新增 Provider 不需要把工具名称复制到 Agent Server。
5. 在 Provider package 内验证工具契约与软件适配；跨层行为分别在 Desktop 和 Agent Server 的所属测试中验证。

## 验证路由

- Provider schema、validation、session、worker 和外部软件 adapter：在对应 Provider 目录运行其 pytest 命令。
- 进程安装、启动、停止、健康、日志、可见性和 `.mcp.json` 写入：在 `apps/desktop/src-tauri` 运行 Rust 测试。
- MCP config 校验、运行时发现、命名、approval 和调用：在 `apps/backend/agent-server` 运行 Agent Server 测试。

当前 RFEM Provider 的完整命令见其 [README](../dlubal-rfem/README.md)；仓库级验证矩阵见 [`docs/development/testing.md`](../../../../docs/development/testing.md)。
