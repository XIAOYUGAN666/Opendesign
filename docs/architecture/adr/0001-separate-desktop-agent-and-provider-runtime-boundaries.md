# ADR 0001：分离 Desktop、Agent Server 与 Provider 的运行时边界

## Context

OpenDesign 同时处理 UI、本地进程、Agent 状态和外部工程软件。不同层对不同事实拥有权威知识：

- React/assistant-ui 知道用户意图和呈现状态；
- Tauri 知道本地权限、child process、readiness、端口、日志和配置路径；
- LangGraph Agent Server 知道 thread、run、checkpoint、Runtime Context、tool execution 与 interrupt/resume；
- 每个 FastMCP Provider 知道工程软件 API、session、tool contract 和外部软件 error。

把这些职责合并到一个 process，或跨层复制状态，会产生相互竞争的事实源；独立后端单元之间的 Python import 也会绕过 runtime 和 protocol contract。

## Decision

保持 Desktop/Tauri、Agent Server 与 MCP Providers 为独立的运行时和协议边界。

- React 通过 LangGraph SDK/HTTP streaming API 与 Agent Server 进行 thread、run 和 resume 操作。
- React 通过窄且经校验的 Tauri IPC 执行已授权的本地 lifecycle/control-plane 操作。
- Tauri 监督 Agent Server 与已批准 Provider 的 process，负责 readiness、日志和官方 MCP connection config；不拥有 model execution、LangGraph state、approval decision 或 tool schema。
- Agent Server 是唯一的 Agent application boundary，拥有 Deep Agents composition、model/tool execution、checkpoint 与 HITL interrupt/resume；不安装、启动、停止或检查 Provider 私有 process state。
- 每个 Provider 是独立 MCP server，拥有工程软件适配；不拥有 task state 或跨软件 orchestration。
- Agent Server 与 Provider 只经 MCP 通信；独立部署单元不 import 对方代码，也不共享私有 runtime state。

该决策保护职责边界，不以 Tauri、LangGraph 或 FastMCP 定义产品。未来技术可在保持所有权与协议属性的前提下替换，或通过新的 ADR 明确取代本决策。

## Consequences

收益：

- 每个状态和 error 都有权威所属层。
- Agent run 与外部软件 adapter 可独立演进和失败。
- Desktop 不能静默执行 model tool，Agent 也不能静默获得通用 process-control 权限。
- IPC、LangGraph 和 MCP 边界可通过 protocol-level test 验证。

成本：

- 本地启动和关闭需要协调多个 process。
- connection config、readiness 与临时不可用 Provider 必须显式处理。
- 跨边界 feature 需要 versioned contract 和 integration test，而不是直接 function call。
- 端到端诊断需要关联 Desktop、Agent Server、Provider 与工程软件日志。

## Status

Accepted — 2026-08-28

## 当前实现范围（2026-09-03）

后续 [ADR 0013](0013-use-tauri-hosted-plugin-runtime.md) 将插件安装、credential 与 Provider process lifecycle 明确交给 Tauri Host。首个 Dlubal RFEM package 曾迁入主仓库；统一插件重构后，其唯一源码归属为独立官方仓库的 `plugins/dlubal-rfem/provider`，由签名自包含 artifact 启动并经标准 MCP 向 Agent 暴露能力；原实验 Provider tree 已在新链路取得真实证据后删除。本变更保留本 ADR 的 deployable-unit ownership，不把 Provider schema 或工程状态迁入 Desktop。
