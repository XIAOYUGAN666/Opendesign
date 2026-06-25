# Desktop Host 前端架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-25
Scope: `apps/desktop-host/src`

Desktop Host 前端是用户意图和运行态展示层。它使用 React、assistant-ui、LangGraph runtime 和 Tauri command，但不直接治理工具执行。最终裁决始终在 Agent Server 的 Governance Graph 和 middleware。

## 职责

前端负责：

- 渲染 assistant-ui Thread、Composer、消息和 run 状态。
- 连接本地 LangGraph Agent Server。
- 展示 Capability Manager、provider catalog、工具启用状态和最近调用历史。
- 通过 Tauri command 表达 install/start/stop/health/toggle 意图。
- 展示 LangGraph interrupt，并发送标准 resume command。

前端不负责：

- 直接读写 `%APPDATA%/OpenDesign/.../*.json`。
- 直接把 MCP 或 browser tool 注册进模型上下文。
- 绕过后端 policy 执行工具。
- 把 provider id 写死为某个工程软件。

## 目录结构

```txt
apps/desktop-host/src/
  App.tsx
  assistant/
    RuntimeProvider.tsx
    langGraphThreads.ts
    interrupts/
      GovernanceApprovalPanel.tsx
      interruptPayload.ts
  capabilities/
    CapabilityManagerProvider.tsx
    CapabilityManagerPanel.tsx
    ProviderConnectionDialog.tsx
  lib/
    capabilityRegistry.ts
    capabilityManager.ts
    commands.ts
    toolRuntimeState.ts
    toolHistory.ts
  plugins/
  tools/
    ComposerToolBar.tsx
    SearchToolButton.tsx
    ToolMenu.tsx
    HeadlessToolRunner.tsx
```

## Runtime

`assistant/RuntimeProvider.tsx` 使用 assistant-ui LangGraph runtime 连接：

```txt
apiUrl: http://127.0.0.1:2024
assistantId: agent
```

前端只发送用户消息和 resume command；分类、workflow、工具可见性和审批都由后端 graph 决定。

## Capability Manager

`CapabilityManagerProvider` 读取两类 Tauri command 返回值：

```txt
get_capability_registry
get_tool_runtime_state
```

展示模型由 `lib/capabilityManager.ts` 合成：

```txt
Capability Registry metadata
  + Tool Runtime State status/enabled/action/risks
  + local UI state
```

工具开关调用：

```txt
set_runtime_tool_enabled(providerId, toolName, enabled)
```

这只改变 Tool Runtime State。后端下一次 run 或执行前仍会重新校验 Harness Policy、runtime revision、provider 状态和 approval。

## Provider Actions

前端 provider 操作统一走泛化 command：

```txt
installProvider(providerId)
startProvider(providerId)
stopProvider(providerId)
refreshProviderHealth(providerId)
```

RFEM 只是第一个 provider adapter。UI 不应该依赖 RFEM 专用分支来判断 provider 生命周期。

## Search Tool

内置搜索工具使用 provider：

```txt
providerId: opendesign-system
toolName: web_search
action: search
risks: [external_effect]
```

`SearchToolButton` 只切换 runtime enabled 状态；它不决定搜索是否允许。天气这类实时查询是否可见由后端 `current_lookup` policy 和 capability detection 决定。

## HITL UI

`GovernanceApprovalPanel` 只接受符合 interrupt payload contract 的 payload，并根据 `allowedDecisions` 渲染：

```txt
approve
edit
reject
respond
```

发送 resume：

```ts
sendCommand({
  resume: {
    decisions,
    runtimeRevision: interrupt.runtimeRevision
  }
})
```

前端不得默认允许后端未声明的 decision，也不得在本地认为 approve 后直接执行工具。

## Headless Tools

浏览器能力必须白名单化，并作为 frontend capability 进入后端治理。禁止使用 `@assistant-ui/react-mcp` 或其他前端 connector 让用户连接的工具直接进入 frontend model context；所有工具都必须经过 Agent Server governance。

## 验证

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```
