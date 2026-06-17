# Desktop 壳层架构（src-tauri）

Owner: OpenDesign Team
Status: Active
Last Updated: 2026-06-17
Review Due: 2026-06-28
Scope: tauri

`src-tauri` 负责桌面容器、窗口、权限和 sidecar 生命周期。聊天协议、管理页面、Dlubal/RFEM 业务状态都在 Web 前端和 LangGraph Agent Server / Deep Agents runtime 中实现，Rust 层不复制业务逻辑。

## 1. 设计目标

- 在桌面端托管同一套 Web 前端。
- 启动并管理本地 backend sidecar 进程。
- 用最小权限模型开放 shell spawn/kill。
- 统一开发态与打包态加载路径。

## 2. 当前实现

关键文件：

- [src-tauri/src/main.rs](../../src-tauri/src/main.rs)
- [src-tauri/tauri.conf.json](../../src-tauri/tauri.conf.json)
- [src-tauri/capabilities/default.json](../../src-tauri/capabilities/default.json)

生命周期：

```mermaid
sequenceDiagram
    participant App as Tauri App
    participant Shell as Shell Plugin
    participant Backend as Sidecar backend
    participant Window as Main Window

    App->>Shell: init tauri_plugin_shell
    App->>Shell: sidecar("backend")
    Shell->>Backend: spawn()
    App->>Window: show web frontend

    alt CloseRequested
        Window->>App: close event
        App->>Backend: kill()
    end
```

## 3. 配置

开发态：

- `beforeDevCommand`: `npm run dev`
- `devUrl`: `http://localhost:1420`

打包态：

- `frontendDist`: `../dist`
- `bundle.targets`: `nsis`

窗口：

- 标题：`OpenDesign Assistant`
- 初始大小：1280 x 840

## 4. 权限模型

当前默认 capability：

- `core:default`
- `shell:allow-spawn`
- `shell:allow-kill`

这与 `main.rs` 中 sidecar 启停逻辑对应。除非明确需要新的系统能力，否则不要扩大权限集合。

## 5. 与 Web/后端边界

- `src-tauri` 只负责容器、窗口和 sidecar 进程。
- `src/features/chat/ChatLayout.tsx` 只负责 thread id 持久化并挂载 assistant-ui runtime；聊天 UI 位于 `src/features/chat/ui/*`，底层 LangGraph 流由 `@assistant-ui/react-langchain` 适配。
- `src/features/admin/*` 负责本机管理页面。
- `backend/app/agent/coordinator/*` 负责 Deep Agents coordinator、subagents、MCP middleware、HITL 和 backend memory routes。
- `backend/app/agent/capabilities/*` 负责共享 LangChain tool catalog、MCP/web tools 和通用 tool policy。
- `backend/app/modules/*` 负责附件、知识、连接器、会话等产品功能。
- `backend/main.py` 负责辅助管理 API。

## 6. 开发约束

1. 不在 Rust 层实现聊天、MCP、RAG 或审批业务逻辑。
2. sidecar 进程必须在窗口关闭时可回收。
3. 打包配置变更需同时验证 devUrl 与 frontendDist。
4. 密钥不写入前端资产；真实模型、MCP、Dlubal 配置通过后端 `.env`、MCP manifest 和 runtime settings 管理。

## 7. 参考

- Tauri v2 Book：https://tauri.app/
- Tauri Config v2：https://tauri.app/reference/config/
- Tauri Shell Plugin：https://tauri.app/plugin/shell/
- Tauri Capabilities：https://tauri.app/learn/security/capabilities/
