# 文档更新清单

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-28
Scope: Windows desktop agent mainline

当代码改动影响运行方式、架构边界、配置、工具策略、模型策略或用户可见行为时，按本清单更新文档。

## 1. 先确认代码事实

优先读取这些入口：

- `apps/desktop-host`：Tauri 桌面宿主、assistant-ui 前端、本地 MCP server 启停入口。
- `apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`：MCP server lifecycle registry。
- `apps/agent-server/langgraph.json`：本地 LangGraph Agent Server graph 配置。
- `apps/agent-server/app/agent`：Deep Agents mainline graph factory。
- `apps/agent-server/app/agent/params`：`create_deep_agent` 参数适配包、官方参数 coverage 和 MCP tools adapter。
- `apps/mcp-providers/<provider>`：第一方 FastMCP server。
- `scripts/smoke-mainline-local.ps1`：当前主线完整 smoke 验证。
- `scripts/smoke-core-loop.ps1`：核心闭环 smoke 验证。

## 2. 最小更新范围

- 架构或目录边界变化：更新 `docs/architecture/windows-desktop-agent-core-loop.md`。
- MCP server、工具策略或 runtime MCP discovery 变化：更新对应 `apps/mcp-providers/<provider>`、Agent Server、Desktop Host 和架构说明。
- Desktop Host 进程、权限、UI 或 Tauri command 变化：更新桌面宿主相关说明。
- Agent Server、Deep Agents、LangChain tools / middleware 变化：更新 Agent Server 相关说明。
- MCP server 新增或协议变化：更新对应 `apps/mcp-providers/<provider>/README.md` 和架构说明。
- 重要变更收口：追加 `docs/CHANGELOG.md` 的 `[未发布]`。

## 3. 自检

提交前至少确认：

- 文档中的路径仍存在。
- 当前态文档如果引用方案验收项，必须标明它在代码中是已完成、预留还是未完成。
- 当前态文档不再把根目录 `src/`、根目录 `src-tauri/`、根目录 `langgraph.json` 或 `backend/` 描述为当前主线。
- 当前态文档明确 Desktop Host 管本地 MCP server lifecycle 和 FastMCP visibility。
- 当前态文档明确 Agent Server 通过 runtime MCP middleware 连接第一方 MCP endpoint，并通过 Deep Agents mainline 执行。
- MCP server 说明明确第一方 server 位于 `apps/mcp-providers`。
- 高风险工具审批必须经过 LangGraph / Deep Agents interrupt-resume。
- 对应 evidence 文档要记录本轮实际验证命令；如果某项只剩历史记录或本机条件阻塞，必须写明。

## 4. 推荐验证命令

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test
cargo check

cd D:\AI\Opendesign
powershell -ExecutionPolicy Bypass -File scripts\smoke-mainline-local.ps1
```
