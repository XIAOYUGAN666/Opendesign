最后核实：2026-08-28

# MCP Providers

apps/backend/mcp-providers 是工程软件 MCP adapter package 的集合。每个 Provider 都是独立 Python project，拥有自己的 pyproject.toml、uv.lock、.venv、configuration 与 test；它们不共享 Agent Server 的 Python environment，也不直接 import 对方。

当前只有一个真实 Provider：[dlubal-rfem](../dlubal-rfem/README.md)。目录结构和运行边界见[Provider 架构](architecture.md)，修改本目录还必须遵循 [AGENTS.md](../AGENTS.md)。

## 职责

Provider 负责：

- 将一个真实工程软件 API 适配为 FastMCP tool；
- 用 type annotation、Pydantic、docstring、tag 和官方 annotation 定义 tool contract；
- 校验 input，管理软件 API session，并保留软件自身有意义的 failure semantic；
- 在各自 package 验证 FastMCP contract、adapter、session、lifecycle 与 failure path。

Provider 不负责 Agent orchestration、LangGraph state、业务数据、用户授权策略或自身长期 process 的安装和监督。Desktop/Tauri 是本地 process 与 MCP config control plane；Agent Server 在每次 run 通过标准 MCP discovery 可见 tool。

## 新增 Provider

1. 在 apps/backend/mcp-providers/<provider> 创建独立 uv package、lock file、environment 示例与 test。
2. 以 FastMCP composition root 注册 typed tool；不得维护 custom manifest、重复 JSON schema 或 Agent 侧 static tool list。
3. 在 Desktop/Tauri 增加已审核 lifecycle adapter、health check 与 catalog integration。启动成功后由 Tauri 将已校验 loopback endpoint 写入 Agent Server .mcp.json。
4. 让 Agent Server 通过既有 MCP middleware 执行 tools/list / tools/call；无需将 tool name 复制进 Agent Server。
5. 在 Provider package 内验证 tool contract 与软件适配；跨层行为在所属 Desktop/Agent Server test 中验证。

## 验证路由

- Provider schema、validation、session、worker 和外部软件 adapter：在对应 Provider 目录运行 pytest。
- process install/start/stop、health、log、visibility 和 .mcp.json write：在 apps/desktop/src-tauri 运行 Rust test。
- MCP config validation、runtime discovery、naming、approval 与 call：在 apps/backend/agent-server 运行 Agent Server test。

RFEM Provider 命令见其 [README](../dlubal-rfem/README.md)；仓库级矩阵见[测试](../../../../docs/development/testing.md)。
