# 当前架构

最后核实：2026-09-01

OpenDesign 是由 Desktop Host、Agent Server 与 MCP Providers 协作的本地多进程系统。产品方向见 [产品](../product.md)；本页只记录当前职责和通信边界。未实现的完整系统形态见 [目标架构](target-architecture.md)。

## 运行单元与所有权

| 单元                     | 拥有                                                                                                          | 不拥有                                                             |
| ------------------------ | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| Next.js Desktop Frontend | 用户意图、App Router/UI composition、assistant-ui presentation、approval/resume submission                    | model/tool 执行、LangGraph state、Provider process、工程软件 state |
| Tauri Core               | Windows/webview permission、已批准的 local process lifecycle、readiness、log、control token、MCP config write | Agent orchestration、checkpoint、tool schema、工程 workflow        |
| Agent Server             | LangGraph graph、model run、Runtime Context、thread/checkpoint、middleware、tool selection、interrupt/resume  | Provider package/process lifecycle、工程软件 state                 |
| MCP Provider             | 单个工程软件 API 的 typed tool contract、validation、session 与外部软件 error                                 | Agent orchestration、业务数据、Desktop UI、应用级 lifecycle        |

跨单元只使用 runtime-validated Tauri IPC、LangGraph SDK/HTTP 与标准 MCP。禁止跨 project import、私有文件通信、重复 schema 或复制权威 state。

## 当前工作路径

```text
Tauri v2
  └─ Next.js App Router static export (out/)
      └─ / Workbench
          └─ assistant-ui useStreamRuntime
              └─ LangGraph SDK/HTTP → Agent Server
                  └─ runtime MCP discovery → Provider
```

Tauri 在 development 启动 Next dev 与本地 Agent Server，validated ready 后把 loopback connection 交给 Frontend。Frontend 不知道 launcher command、credential 或 process path。应用退出时由 Tauri 清理其拥有的 process tree。

当前 Next 配置使用 `output: "export"`，production 不运行 Node server。因此 Route Handler、Server Action、Middleware 与 server-only session/data layer都不属于当前 Desktop 能力。

## Frontend composition

`RootLayout → DesktopClientRoot → AppProviders → AppShell → page` 是长期组合。当前唯一 route `/` 显示 Workbench；Workbench 组合 Chat 和 ArtifactPane。Chat 使用官方 `useStreamRuntime({ apiUrl, assistantId }) → AssistantRuntimeProvider → Thread`，runtime 只在 Desktop lifecycle ready 后创建。

当前没有多会话、Thread List、Frontend 恢复/reload bridge、自定义 Message/Composer 或完整 tool/approval UI。ArtifactPane 只有 empty surface。

## 状态与错误边界

- UI layout/theme/presentation 归 Next/React/assistant-ui。
- thread/run/checkpoint/model/tool/interrupt 归 Agent Server/LangGraph。
- process/readiness/port/log/control token 归 Tauri。
- tool schema、software connection/session/error 归 Provider。

错误由实际 owner 表达并转换为安全边界 DTO。不得泄露 secret、raw command、environment value、control token 或不必要 local path。timeout、disconnect 或 unknown result 后向 owner 重新查询，不用本地推测重放操作。

## 当前 MCP 链

Tauri 将已校验 loopback endpoint 以官方 `mcpServers` 结构写入 Agent Server `.mcp.json`。Agent Server 通过 `langchain-mcp-adapters` 在 runtime 发现工具。Provider 以 FastMCP/Pydantic 声明 schema、description、annotation 和软件 error。

当前只有 Dlubal RFEM Provider。自动测试验证 contract/guardrail，不构成真实 RFEM E2E。

## 已知缺口

- Settings、Plugins、Projects 与 project workspace 未实现。
- tool/approval 产品 UI 与真实 Artifact data/preview 未实现。
- production packaging、installer、update 与 recovery 未实现。
- 真实 model/Tauri/RFEM smoke 尚未验证。
- Business API 仍是目标单元，没有当前 implementation。

详见 [当前状态](../status.md)、[Desktop 架构](../../apps/desktop/docs/architecture.md) 和 [目标架构](target-architecture.md)。
