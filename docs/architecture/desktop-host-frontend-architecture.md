# Desktop Host 前端架构说明

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-18
Scope: `apps/desktop-host/src`

本文档描述 `apps/desktop-host` 的 React 前端架构。前端负责界面、assistant-ui runtime、用户输入和 Tauri command 调用，不直接管理本地进程，也不直接读写 Tool Registry 文件。

相关文档：

- `windows-desktop-agent-core-loop.md`：主线闭环和跨层边界。
- `desktop-host-tauri-architecture.md`：Tauri / Rust 本地宿主边界。
- `agent-server-architecture.md`：LangGraph Agent Server 边界。

## 架构定位

前端是用户操作层，运行在 Tauri WebView 中，由 Vite 构建。当前技术栈：

- React
- TypeScript
- Vite
- assistant-ui
- `@assistant-ui/react-langgraph`
- `@langchain/langgraph-sdk`
- `@tauri-apps/api`

它负责：

- 启动时请求 Tauri 后端启动本地 Agent Server。
- 通过 Tauri command 启动 MCP provider 并刷新 Tool Registry snapshot。
- 用 assistant-ui 渲染线程、消息列表和 composer。
- 用 LangGraph runtime 连接本地 Agent Server。
- 生成 human-in-the-loop 审批 payload。

它不负责：

- 直接调用 `langgraph dev`、`python server.py` 或系统进程 API。
- 直接读写 `%APPDATA%/OpenDesign/tool-registry/current.json`。
- 直接调用模型 provider。
- 绕过 LangGraph runtime 调用 MCP tools。

## 目录结构

```txt
apps/desktop-host/src/
  App.tsx
  main.tsx
  assistant/
    RuntimeProvider.tsx
    ThreadView.tsx
    interrupts/
      ApprovalCard.tsx
      interruptPayload.ts
  lib/
    commands.ts
    toolRegistry.ts
  mcp/
    McpServerList.tsx
  settings/
    SettingsView.tsx
  test/
    approvalPayload.test.ts
    toolRegistry.test.ts
```

## 应用入口

`main.tsx` 只负责把 `App` 挂载到 `#root`：

```txt
ReactDOM.createRoot(...).render(<App />)
```

`App.tsx` 是当前前端编排层：

1. 初始化 `registry` state。
2. 首次渲染后调用 `startAgentServer()`。
3. Agent Server 启动请求完成后调用 `getToolRegistry()`。
4. 渲染 `McpServerList` 和 `ThreadView`。
5. 点击“启动 RFEM MCP”时调用 `startMcpServer("dlubal-rfem")` 并用返回 snapshot 更新页面。

当前 `App` 将所有视图放在一个 `main` 中，尚未引入路由、布局系统或全局状态管理。

## Runtime Provider

`assistant/RuntimeProvider.tsx` 是 assistant-ui 与 LangGraph 的连接点。

当前固定配置：

```txt
apiUrl: http://127.0.0.1:2024
assistantId: agent
```

数据路径：

```mermaid
flowchart LR
    UI["React / assistant-ui"] --> Runtime["useLangGraphRuntime"]
    Runtime --> Stream["unstable_createLangGraphStream"]
    Stream --> SDK["@langchain/langgraph-sdk Client"]
    SDK --> Server["LangGraph Agent Server :2024"]
```

这意味着：

- 前端不直接创建 Agent。
- 前端不直接加载工具。
- 前端只把用户消息交给 LangGraph runtime。
- LangGraph stream 负责消息流、运行状态和后续 interrupt 恢复语义。

后续如果 Agent Server 端口、assistant id 或连接策略变为可配置，应先从 Tauri settings 或 config command 读取，再传给 `RuntimeProvider`，不要在业务组件中散落硬编码 URL。

## Chat Thread

`assistant/ThreadView.tsx` 当前使用 assistant-ui primitives：

- `ThreadPrimitive.Root`
- `ThreadPrimitive.Viewport`
- `ThreadPrimitive.Messages`
- `ComposerPrimitive.Root`
- `ComposerPrimitive.Input`
- `ComposerPrimitive.Send`

当前实现是最小 UI：消息列表只显示 `message.role`，composer 提供输入框和发送按钮。

后续完善消息渲染时建议保持这些边界：

- 普通文本、reasoning、tool call、错误消息等分支在 `ThreadView` 内组织。
- 工具审批卡片作为消息 part 或 interrupt UI 插入，不放进 `App.tsx`。
- 样式和布局可以独立拆分，但不要让 UI 组件绕过 runtime 直接调用 Agent Server。

## Tauri Command Client

`lib/commands.ts` 是前端访问本地能力的唯一薄封装。

当前命令：

```txt
startAgentServer() -> start_agent_server
startMcpServer(serverId) -> start_mcp_server
stopMcpServer(serverId) -> stop_mcp_server
getToolRegistry() -> get_tool_registry
resumeInterrupt(decision) -> resume_interrupt
```

约束：

- React 组件调用 `commands.ts`，不要直接散落 `invoke("...")`。
- command 的参数和返回值类型在 `commands.ts` 附近维护。
- 需要新增本地能力时，先设计 Rust command，再在这里补一个类型化函数。

## Tool Registry 前端模型

`lib/toolRegistry.ts` 定义前端读取 snapshot 所需的 TypeScript 类型：

- `ToolRegistrySnapshot`
- `ToolProviderSnapshot`
- `ToolSnapshot`
- `InterruptPolicy`

这些类型应与以下文件保持同构：

- `packages/tool-contracts/schemas/tool-registry.schema.json`
- `apps/agent-server/app/tool_registry/schema.py`
- `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`

当前还提供 `summarizeToolRegistry(snapshot)`，用于统计：

- revision
- running providers 数量
- enabled tools 数量

后续如果新增 registry 字段，不要只改前端类型。必须先改契约，再同步 Python / Rust / TypeScript。

## MCP Server List

`mcp/McpServerList.tsx` 当前是 MCP provider 管理入口的最小形态：

- 显示启动 RFEM MCP 的按钮。
- 显示 registry revision。
- 显示 provider id 和 status。

当前只支持 `dlubal-rfem`。后续扩展为多个 MCP provider 时，推荐让 Tauri 后端返回 provider catalog 或 manifest 列表，前端按数据渲染，而不是在组件中硬编码每个 provider 的按钮和端口。

## Human-in-the-loop UI

`assistant/interrupts/interruptPayload.ts` 负责构造审批决策 payload：

```json
{
  "decisions": [
    { "type": "approve", "tool": "dlubal_rfem.run_calculation" }
  ]
}
```

`ApprovalCard.tsx` 当前提供批准和拒绝按钮，并调用 `resumeInterrupt(...)`。

当前状态：

- payload builder 有 Vitest 覆盖。
- `ApprovalCard` 组件已存在。
- `ApprovalCard` 尚未接入 `ThreadView` 的消息 part / interrupt 渲染流程。
- Tauri 侧 `resume_interrupt` 当前是占位实现。

后续实现完整 interrupt 流程时，前端职责应是：

1. 从 LangGraph runtime / message part 识别 pending interrupt。
2. 渲染审批卡片。
3. 将用户决策传给 runtime 或 Tauri command。
4. 显示恢复后的 run 状态。

是否需要 Tauri 参与 resume 取决于最终 runtime 设计。如果 LangGraph SDK 已能直接 resume，前端应优先通过 runtime 恢复；如果需要本地审计、签名或策略校验，再通过 Tauri command 中转。

## 状态管理

当前前端状态很少：

- `App` 内部维护 `registry`。
- assistant-ui runtime 维护线程和消息状态。

短期不需要引入全局 store。后续出现以下情况时再考虑抽象状态层：

- 多页面共享 registry、settings、provider catalog。
- 需要轮询或订阅 provider health。
- 需要跨组件展示 Agent Server / MCP server 运行状态。
- 需要持久化 UI 设置。

## 错误处理

当前 `App.tsx` 对 `startAgentServer().then(...).catch(console.error)` 只打印错误，尚未显示用户可见错误。

建议后续增加统一错误模型：

- Agent Server 启动失败：显示端口、命令和日志位置。
- MCP server 启动失败：显示 provider id、命令和错误。
- Tool Registry 读取失败：提示 registry 路径和修复动作。
- LangGraph 连接失败：提示 `127.0.0.1:2024` 状态。

错误文案属于前端；错误原因和本地诊断事实应由 Tauri command 返回。

## 开发与测试

常用命令：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
npm run build
npm test
```

当前测试：

- `src/test/toolRegistry.test.ts`
- `src/test/approvalPayload.test.ts`

涉及完整桌面闭环时，使用仓库根目录的 smoke 脚本：

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-core-loop.ps1
```

## 扩展规则

### 新增页面

短期可以在 `src/settings`、`src/mcp`、`src/assistant` 按领域拆分。只有当页面数量和导航复杂度上升时再引入 router。

### 新增 Tauri command

1. 先在 Rust command 层实现。
2. 在 `src/lib/commands.ts` 增加类型化封装。
3. React 组件只调用封装函数。
4. 为纯数据转换补 Vitest。

### 新增工具 UI

工具调用状态、审批、结果卡片应优先挂到 assistant-ui message rendering 或 tool-call UI 体系里，不要做成独立于线程之外的临时面板，除非它确实是全局状态。

### 新增 provider 管理

从 Tauri 获取 provider catalog / registry snapshot 后渲染列表。前端只表达用户意图，例如 start、stop、configure；实际进程、端口、路径和 snapshot 写入由 Tauri 负责。

## 当前已知缺口

- 缺少应用级布局和样式。
- 消息内容渲染还是占位，只显示 role。
- `ApprovalCard` 尚未接入 assistant-ui runtime。
- `resumeInterrupt` 的真实恢复语义尚未完成。
- Agent Server URL 和 assistant id 仍硬编码。
- MCP provider 管理只支持 RFEM 的最小按钮。
- 启动失败、连接失败和 registry 读取失败缺少用户可见错误态。
