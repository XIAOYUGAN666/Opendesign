Last verified: 2026-08-28

# MCP Provider architecture

Scope: `apps/backend/mcp-providers`

当前集合只包含 [`dlubal-rfem`](../dlubal-rfem/README.md)。它是独立 FastMCP 3.x package，通过 `python -m dlubal_rfem_mcp` 在 `127.0.0.1:<PORT>/mcp` 提供 HTTP MCP。这里描述的是已实现边界，不是未来 Provider 的静态产品模型。

## Provider 内部组成

RFEM Provider 的请求路径是：

```text
FastMCP /mcp
  -> server.py composition root
  -> tools.py typed MCP adapter
  -> script_runner.py validation, single-flight and worker deadline
  -> worker.py one-shot execution process
  -> session.py fresh Dlubal API connection
  -> RFEM 6
```

- [`server.py`](../dlubal-rfem/dlubal_rfem_mcp/server.py) 创建唯一 FastMCP app，安装审计 middleware，注册 tools，并提供 Desktop 专用的可见性 route。
- [`tools.py`](../dlubal-rfem/dlubal_rfem_mcp/tools.py) 保存三个工具的名称、说明、tags、官方 annotations 和薄适配函数。输入 schema 来自函数类型与 `Field`，`run_rfem_script` 的输出 schema 来自 Pydantic `ScriptExecutionResult`；没有第二份手写 schema 或 manifest。
- [`lifecycle.py`](../dlubal-rfem/dlubal_rfem_mcp/lifecycle.py) 只生成无凭据、无本地路径的 Provider/RFEM 健康快照。它检查配置、安装、RFEM 进程、API 连接与执行 gate，但不启动或停止 Provider/RFEM。
- [`session.py`](../dlubal-rfem/dlubal_rfem_mcp/session.py) 为每次 worker 调用创建 Dlubal `Application` 连接并 best-effort 关闭。连接清理失败作为 `connectionCleanupFailed` warning 返回，不覆盖已完成结果。
- [`script_runner.py`](../dlubal-rfem/dlubal_rfem_mcp/script_runner.py) 先做 AST/input guardrail，再用 single-flight gate 启动一次性 worker。父进程执行 deadline 是 120 秒，用户 stdout 上限 262,144 bytes，worker stderr 上限 65,536 bytes；超时会 terminate/kill/reap worker。
- [`worker.py`](../dlubal-rfem/dlubal_rfem_mcp/worker.py) 在私有子进程中加载设置、官方 Dlubal modules、fresh session 与坐标方向，再执行通过校验的代码。worker IPC 是内部实现，不是 MCP 工具。

AST/input 检查和私有 worker 是降低误用及约束输出的 guardrails，不是 OS sandbox。当前没有 worker CPU/memory quota、RFEM transaction rollback 或 calculation cancellation。

## Tool contract 与可见性

`TOOL_DEFINITIONS` 是 Provider 内部注册 metadata，不是 Agent 侧静态 schema。FastMCP 从带类型的注册函数和 Pydantic 模型导出 MCP contract；工具风险由 Provider 的 annotations 表达。当前只声明 `health_check`、`inspect_rfem_api` 和 `run_rfem_script`。

`/opendesign/visibility/tools` 是 bearer token 保护的 Desktop 控制面 route，不属于标准 MCP tool contract。Tauri spawn Provider 时注入 `OPENDESIGN_MCP_CONTROL_TOKEN`，并通过该 route 获取快照或在当前进程中 enable/disable 工具。未配置 token 返回 503，错误 token 返回 401。禁用的工具会从 FastMCP `tools/list` 消失，Agent Server 下一次运行时发现因此不再取得它；可见性不是运行级 approval 的替代品。

## 跨进程责任

| 责任 | 所有者 | 当前行为 |
| --- | --- | --- |
| Provider install、spawn、readiness、stop、端口与日志 | Desktop/Tauri | 只监督受审核 Provider，保持本地 process/control state。 |
| Agent MCP connection config | Desktop/Tauri 写，Agent Server 读 | Tauri 把稳定 connector instance ID 和校验后的 `127.0.0.1` endpoint 原子写入 `apps/backend/agent-server/.mcp.json`。 |
| 工具 schema、tags、annotations、软件 API error | Provider | 通过 FastMCP 暴露，不复制到 Desktop 或 Agent。 |
| 工具发现、命名、run-scoped registry、approval/HITL | Agent Server | 从 `.mcp.json` 建立官方 MCP client，在运行时调用 `tools/list` / `tools/call`。 |
| RFEM 模型及外部状态 | RFEM 6 | Provider 必须查询真实软件；其他层不得维护权威副本。 |

Desktop 不定义工具 schema，Agent Server 不读取 Provider command、cwd、env、PID 或日志，Provider 不拥有 LangGraph checkpoint、thread、run、interrupt/resume 或 OpenDesign 业务数据。当前 Tauri runtime registry 仍专用于第一方 RFEM Provider；这不等于 Agent Server 存在静态 RFEM 工具列表。

## 错误归属

- FastMCP/MCP 负责输入和协议错误。
- Provider 负责 RFEM 配置、连接、API inspection、脚本、worker 和清理错误，并只隐藏不安全的内部细节。
- Tauri 负责安装、进程、端口、健康与配置写入错误。
- Agent Server 负责发现、名称冲突、approval、interrupt/resume 和 tool-run 状态。

不要把这些错误压成跨层通用状态；恢复前先向实际拥有状态的一层重新查询。

系统级事实见 [`docs/architecture/overview.md`](../../../../docs/architecture/overview.md)。
