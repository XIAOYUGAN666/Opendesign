最后核实：2026-09-05

# MCP Provider 架构

作用域：apps/backend/mcp-providers

当前集合仅有 [dlubal-rfem](../dlubal-rfem/README.md)。它是独立 FastMCP 3.x package，通过 python -m dlubal_rfem_mcp 在 127.0.0.1:<PORT>/mcp 提供 HTTP MCP。本页描述已实现边界，不是未来 Provider 的静态产品模型。

## Provider 内部组成

RFEM Provider 请求路径：

~~~text
FastMCP /mcp
  -> server.py composition root
  -> tools.py typed MCP adapter
  -> script_runner.py validation, single-flight and worker deadline
  -> worker.py one-shot execution process
  -> session.py fresh Dlubal API connection
  -> RFEM 6
~~~

- server.py 创建唯一 FastMCP app，安装 audit middleware 并注册 tool；它不提供 Desktop 专用管理 route。
- tools.py 保留三个 tool 的 name、description、tag、官方 annotation 与薄 adapter。input schema 来自 function type 和 Field；run_rfem_script output schema 来自 Pydantic ScriptExecutionResult；没有第二份手写 schema/manifest。
- lifecycle.py 只生成不含 credential/local path 的 Provider/RFEM health snapshot，检查 configuration、installation、RFEM process、API connection 与 execution gate，不启动或停止 Provider/RFEM。
- session.py 为每次 worker call 创建 Dlubal Application connection，并 best-effort close。cleanup failure 以 connectionCleanupFailed warning 返回，不覆盖已完成结果。
- script_runner.py 先做 AST/input guardrail，再通过 single-flight gate 启动一次性 worker。parent deadline 为 120 秒，user stdout 上限 262144 bytes，worker stderr 上限 65536 bytes；timeout 会 terminate/kill/reap worker。
- worker.py 在私有 child process 中加载 setting、官方 Dlubal module、fresh session 与坐标方向，再执行已校验 code。worker IPC 是内部实现，不是 MCP tool。

AST/input check 与私有 worker 是减少误用、约束输出的 guardrail，不是 OS sandbox。没有 worker CPU/memory quota、RFEM transaction rollback 或 calculation cancellation。

## Tool contract 与跨进程职责

TOOL_DEFINITIONS 是 Provider 内部 registration metadata，不是 Agent static schema。FastMCP 从 typed registration function 与 Pydantic model 导出 MCP contract；tool risk 由 Provider annotation 表达。当前 tool 仅有 health_check、inspect_rfem_api、run_rfem_script。

FastMCP 原生 registration 与 tool visibility 能力仍由 Provider app 使用，但当前没有独立的 HTTP 管理 route、control token 或 Desktop/Tauri visibility controller。Agent Server 从标准 MCP discovery 得到 Provider 当时公开的 tool；run-level approval 仍归 Agent Server。

| 职责 | 所有者 |
| --- | --- |
| Provider process lifecycle、port、log | 当前没有 Desktop/Tauri 管理实现 |
| Agent MCP connection config | Agent Server 读取已校验的本地 config |
| tool schema/tag/annotation、软件 API error | Provider |
| tool discovery、naming、run-scoped registry、approval/HITL | Agent Server |
| RFEM model 与外部 state | RFEM 6 |

Desktop 不定义 tool schema；Agent Server 不读取 Provider command、cwd、env、PID 或 log；Provider 不拥有 LangGraph checkpoint/thread/run/interrupt/resume 或 OpenDesign 业务数据。错误也应保持归属：FastMCP/MCP 处理 protocol/input error，Provider 处理 RFEM/worker/cleanup error，Agent Server 处理 discovery/collision/approval/tool-run state。
