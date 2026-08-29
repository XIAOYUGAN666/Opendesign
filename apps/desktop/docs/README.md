# Desktop Host

最后核实：2026-08-28

## 职责

apps/desktop 是 OpenDesign 的 Windows Desktop Host。React/Vite frontend 采集用户意图，并渲染 assistant-ui 的 thread、message、stream、tool call、attachment 与 approval interaction。Tauri v2 host 拥有 window permission，以及已批准 Agent Server 和 MCP Provider process 的本地 control plane。

frontend 不运行 model/tool，也不拥有 LangGraph checkpoint、run、interrupt 或 Provider lifecycle state。Tauri 不拥有 Agent orchestration、MCP tool schema 或工程软件行为。

## 当前入口

- src/main.tsx 挂载 React application。
- src/app/app.tsx 校验 Vite configuration，组装 application provider 与 route。
- src/features/chat/components/chat-runtime-provider.tsx 创建 assistant-ui stream runtime 与 Agent Server thread adapter。
- src/app/routes/app/root.tsx 与 workspace.tsx 组装当前 shell 和 chat workbench。
- src-tauri/src/main.rs 委托到 Rust library entry point。
- src-tauri/src/lib.rs 是 Tauri composition root，也是唯一 command registration 位置。

## 运行

安装 dependency，并在 apps/desktop/.env 中提供 VITE_LANGGRAPH_API_URL 和 VITE_LANGGRAPH_ASSISTANT_ID。当前 chat UI 要求 Agent Server 已可达。

~~~powershell
cd apps\\desktop
npm ci
npm run tauri dev
~~~

Tauri 通过 beforeDevCommand 启动 Vite；不要在 1420 端口启动另一个 Vite server。完整多进程步骤见仓库[开发环境](../../../docs/development/setup.md)。

## 验证

在 apps/desktop 运行 frontend check：

~~~powershell
npm run typecheck
npm test
npm run build
~~~

在 apps/desktop/src-tauri 单独运行 Rust check：

~~~powershell
cargo check
cargo test
~~~

当前机器状态与已知 Rust test startup failure 见仓库[测试](../../../docs/development/testing.md)。

## 当前限制

- React 直接连接 Agent Server，但尚未调用已注册的 Tauri Agent/Provider lifecycle command。
- 可见的 plugin 与 settings control 仍是 placeholder；管理 UI 和 settings flow 未完成。
- 仅 RFEM Provider 有注册的 Tauri runtime adapter。
- Tauri process launch 使用仓库相对的开发路径，tauri.conf.json 当前禁用 bundling；没有 packaged sidecar 和 production 安装/更新 flow。
- theme preference 仅存于 memory，不在 application run 之间持久化。

## 延伸阅读

- [Desktop 架构](architecture.md)
- [Frontend 目标架构](frontend-target-architecture.md)：未来完整页面模型、AppShell、Route、Feature、Workbench 与扩展边界。
- [Frontend 工程规范](frontend-engineering.md)：目标工程结构、依赖、状态、测试、安全与性能约束。
- [Tauri 工程规范](tauri-engineering.md)：目标 Rust 结构、IPC、process lifecycle、permission 与测试约束。
- [Desktop Design System](design-system.md)
- [系统目标架构](../../../docs/architecture/target-architecture.md)
- [系统架构](../../../docs/architecture/overview.md)
- [开发环境](../../../docs/development/setup.md)
- [测试](../../../docs/development/testing.md)
- [Desktop 作用域说明](../AGENTS.md)

`architecture.md` 和本页的“当前”部分只描述已有实现；`frontend-target-architecture.md` 描述具体长期 Frontend 结构；两个 engineering 文档描述通用长期工程规范。所有目标文档中的未实现项都不能作为当前能力证据。修改 src 或 src-tauri 时还要读取各自最近的 AGENTS.md。
