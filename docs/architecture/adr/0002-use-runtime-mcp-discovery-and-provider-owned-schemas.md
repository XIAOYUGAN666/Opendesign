# ADR 0002：使用运行时 MCP discovery，并让 Provider 拥有 schema

## Context

启用的工程 connector 和可见 tool 会在 Desktop 与 Agent Server 运行期间变化。Agent 必须使用 Provider 实际暴露的当前 tool，包括名称、input/output contract、description 与 risk annotation。

在 Desktop 或 Agent Server 中维护第二份静态 tool catalog/schema 会与 Provider 实现漂移，绕过 MCP 的 discovery 语义，也会让 tool visibility 产生另一份事实源。当前代码已有正确链路：Tauri 写入已校验的 mcpServers connection；Agent Server 通过 langchain-mcp-adapters 发现 tool；RFEM FastMCP Provider 注册自己的 typed tool surface。

## Decision

在 Agent runtime 中发现 MCP tool，并保持 Provider 为 schema authority。

- Tauri 只写 connection data：稳定 connector instance ID、支持的 loopback transport 和 endpoint；不写 tool manifest 或 input/output schema。
- Agent Server 读取 runtime MCP config，使用官方 multi-server MCP adapter，在运行时获取 Provider 的当前 tool。
- adapter-facing tool name 以稳定 connector instance ID 为前缀；空 native name、错误 prefix 以及 native/Provider tool collision 必须显式失败。
- discovered registry 仅属于 Agent run；外部执行前按需刷新。Provider 不可用时如实报告不可用，不能由缓存的私有 catalog 重建其 tool。
- Provider 拥有 tool name、description、tag、annotation 及 input/output contract。FastMCP 从 Python type annotation、Annotated/Pydantic field/model 和紧邻的 docstring/description 导出 protocol schema。
- Desktop 的 server-level visibility 决定 Provider 暴露什么；Agent Server 的 approval 决定 discovered call 能否执行。两者都不是第二份 schema registry。

这是一项 connector-contract 决策，不以 MCP 或当前 RFEM tool set 重新定义 OpenDesign。未来协议只有在新决策保证单一 schema owner 与 runtime truth 时才能取代 MCP。

## Consequences

收益：

- Agent 使用 Provider 当前 tool surface，而非过期 manifest。
- schema、validation、documentation 与 risk metadata 在 Provider package 中一同演进。
- 多个 Provider instance 可暴露同名 native tool 而不丢失 connector identity。
- tool availability 反映真实 Provider visibility 与 connection state。

成本：

- discovery 增加 runtime I/O；Provider 关闭或缓慢时 tool 可能缺失。
- schema 变更会立即影响新的 discovery，需要 compatibility discipline 和 contract test。
- 稳定 connector instance ID 与明确 collision handling 成为运行要求。
- run-scoped registry 与 approval check 增加 middleware complexity，需覆盖 discovery、resume 与 execution。

## Status

Accepted — 2026-08-28

## 当前实现范围（2026-09-03）

本轮 Desktop 清理暂不由 Tauri 写入 MCP config，也不由 Tauri 管理 Provider process。Agent Server 自己读取并验证标准 MCP configuration，继续在 runtime 发现 Provider schema；本节是当前落地范围，不改变“Provider 是 schema authority、Agent Server 负责 discovery”的长期决策。
