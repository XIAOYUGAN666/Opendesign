最后核实：2026-08-28

# 当前架构

OpenDesign 是由 Desktop Host、Agent Server 和 MCP Providers 协作的本地多进程系统。产品方向见[产品](../product.md)；本页只记录当前已实现的职责和通信边界。经接受但尚未全部实现的系统形态单独记录在[目标架构](target-architecture.md)，不得反向写成本页的当前事实。

## 运行单元与所有权

| 单元 | 拥有 | 不拥有 |
| --- | --- | --- |
| React/Vite Desktop | 用户意图、UI、assistant-ui 呈现和 approval/resume 提交 | model/tool 执行、LangGraph 状态、Provider 进程或工程软件状态 |
| Tauri Core | Windows/webview 权限、已批准本地 process lifecycle、readiness、日志、control token、MCP config 写入 | Agent orchestration、checkpoint、MCP tool schema、工程 workflow |
| Agent Server | LangGraph graph、model run、Runtime Context、thread、checkpoint、middleware、tool selection、interrupt/resume | Provider package、Provider process lifecycle、工程软件状态 |
| MCP Provider | 单个真实工程软件 API 的 typed tool contract、validation、session 与外部软件 error | Agent orchestration、业务数据、Desktop UI 和自身长期 lifecycle |

各单元只能经窄而明确的协议协作：Desktop 到 Tauri 使用经校验的 IPC，Desktop 到 Agent Server 使用 LangGraph SDK/HTTP，Agent Server 到 Provider 使用标准 MCP。禁止跨项目 Python import、私有文件读写、重复 schema 或复制权威状态。

## 当前工作路径

~~~text
React Desktop
  -> LangGraph SDK / HTTP
Agent Server
  -> runtime MCP discovery
RFEM FastMCP Provider
  -> Dlubal RFEM 6 API
~~~

React 当前直接连接预先可达的 Agent Server。Tauri 已具备 Agent/Provider 生命周期、健康、日志、可见性和 MCP config 写入命令，但 React 尚未调用它们；因此它是已实现但未接通的 control plane，而非当前聊天路径的代理。

## 状态与错误边界

- thread、run、checkpoint、Runtime Context 和 interrupt/resume 只归 Agent Server/LangGraph。
- Provider 进程、端口、健康、日志和 control token 只归 Tauri。
- tool schema、annotation、软件连接和真实软件 error 只归 Provider。
- UI 呈现状态归 assistant-ui/React；不要把远端权威状态复制到 Zustand 或 Tauri managed state。

错误必须由实际拥有状态的层表达。Tauri 不能将 Provider 或 Agent error 压成通用错误；Provider 不能推断 Agent approval；Agent Server 不能用 Desktop 私有 process state 替代 MCP discovery。

## 当前 MCP 链

Tauri 将已校验的 loopback endpoint 以官方 mcpServers 结构原子写入 Agent Server 的 .mcp.json。Agent Server 仅接受 loopback HTTP 的 http/sse transport，并通过 langchain-mcp-adapters 在每次运行中发现工具。Provider 以 FastMCP 的类型、Pydantic 与 docstring 声明自己的 schema、description、tags 和 annotation。

当前只有 dlubal-rfem。其 AST/input guardrail 和私有 worker 用于减少误用、约束输出，并不是 OS sandbox；自动化测试也不构成真实 RFEM E2E 证据。

## 已知缺口

- Desktop 未接通 Tauri lifecycle UI。
- Tauri 尚未形成 production packaging、安装、更新和恢复流程。
- 仅验证了一个工程垂直领域。
- 缺少可重复的真实 RFEM 端到端证据。
- Business API 是目标目录，当前没有实现。

详见[当前状态](../status.md)、[目标架构](target-architecture.md)和[路线图](../roadmap.md)。
