# 故障排查

最后核实：2026-08-28

以下诊断用于区分 process、environment 与 configuration failure，不跨 runtime boundary 复制状态。

## Desktop 启动后 Agent Server 不可用

**现象：**Desktop 能打开，但 Agent Server readiness、thread loading、message submission 或 streaming 失败。

**检查：**先确认 Desktop bootstrap 的公开状态；它由 Tauri lifecycle control plane 负责查询、启动和等待 Agent Server。单独诊断 server 时探测实际 loopback endpoint：

~~~powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
~~~

浏览器 E2E 使用 deterministic control-plane seam；这不代表生产 Tauri lifecycle 状态。React 通过 typed IPC 消费 connection，不直接启动或监督 server。

**下一步：**

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\backend\\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
~~~

保持 process 运行后重试 readiness probe；不要修改已移除的 `VITE_LANGGRAPH_*` 配置。若 Tauri bootstrap 仍失败，继续检查 [开发环境](setup.md)、[当前状态](../status.md) 和 [测试](testing.md) 中对应的 lifecycle/configuration evidence。

## Project .venv 缺失或不同步

**现象：**uv run、Python import 或 test command 报告 interpreter/package 缺失，或 lock/environment mismatch。

**检查：**

~~~powershell
$OpenDesignRoot = git rev-parse --show-toplevel
Test-Path (Join-Path $OpenDesignRoot 'apps\\backend\\agent-server\\.venv\\Scripts\\python.exe')
Test-Path (Join-Path $OpenDesignRoot 'apps\\backend\\mcp-providers\\dlubal-rfem\\.venv\\Scripts\\python.exe')
~~~

**下一步：**

~~~powershell
cd (git rev-parse --show-toplevel)
.\\scripts\\sync-python-environments.ps1
~~~

不要创建根目录 .venv，也不要让一个 project 使用另一个 project 的 interpreter。

## RFEM Provider port 与 Agent MCP config 不一致

**现象：**Agent runtime MCP discovery 无法列出 RFEM tool，或 .mcp.json 指向没有 Provider 监听的 loopback endpoint。

**检查：**从 .mcp.json 读取精确 URL，再测试 URL 对应 host/port：

~~~powershell
$OpenDesignRoot = git rev-parse --show-toplevel
$McpConfigPath = Join-Path $OpenDesignRoot 'apps\\backend\\agent-server\\.mcp.json'
$McpServers = (Get-Content $McpConfigPath -Raw | ConvertFrom-Json).mcpServers
$McpServers.PSObject.Properties | ForEach-Object {
    [pscustomobject]@{ ConnectorId = $_.Name; Url = $_.Value.url }
} | Format-Table
$RfemMcpUrl = Read-Host 'Paste the RFEM MCP URL shown above'
$RfemMcpUri = [uri]$RfemMcpUrl
Test-NetConnection -ComputerName $RfemMcpUri.Host -Port $RfemMcpUri.Port
~~~

手工启动时，派生 port 必须与启动 PORT 一致。Provider 仅在 PORT 未设置时使用 8765；不要与默认 9000 的 DLUBAL_RFEM_API_PORT 混淆。

**下一步：**停止不匹配 process，在 connector 预期 endpoint 启动 Provider；UI 接通后使用 Tauri control plane 写入经校验 .mcp.json。仅作终端诊断时，让手工 PORT 与 loopback MCP URL 一致；不要把该文件视为权威 process-health state。

## 无法 import 本地 Dlubal schema

**现象：**RFEM Provider import/startup 在 dlubal.pydantic_schema 或生成的 google.protobuf.*_p2p module 失败。

**检查：**

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\backend\\mcp-providers\\dlubal-rfem
.\\.venv\\Scripts\\python.exe -c "import dlubal.pydantic_schema, google.protobuf.any_p2p"
~~~

**下一步：**不使用 SkipDlubalSchema 重跑同步脚本。若 RFEM 位于非默认位置，向 scripts/install-dlubal-pydantic-schema.ps1 提供已核实的 RFEM site-packages 和 Provider .venv path；不要复制来源或版本未知的 schema file。

## Tauri test binary 以 0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND 退出

**现象：**在 2026-08-28 审计的 Windows machine 上，cargo test 已 compile，但 mcp_command_tests 在报告 Rust assertion 前的 startup 阶段以 0xc0000139 退出。

**检查：**

~~~powershell
cd (git rev-parse --show-toplevel)
cd apps\\desktop\\src-tauri
cargo check
cargo test --test mcp_command_tests
~~~

记录精确 exit status、rustc -Vv 和 cargo -V，供单独诊断。通过 cargo check 不会把失败的 test run 变成通过。

**下一步：**继续将该失败标为 unresolved，并单独调查 Windows test-binary startup environment。本次文档治理未确定入口缺失来自 toolchain、native runtime dependency 还是其他 machine-specific component，因此不得套用推测性修复。
