# Desktop 架构

最后核实：2026-08-28

本文件描述 apps/desktop 下当前 React/Vite frontend 与 Tauri v2 host。跨容器职责和产品方向仍以仓库级架构和产品文档为准。未来完整 Frontend 的具体页面与模块结构见 [Frontend 目标架构](frontend-target-architecture.md)；通用长期实现规范见 [Frontend 工程规范](frontend-engineering.md) 和 [Tauri 工程规范](tauri-engineering.md)。其中的目标内容不代表当前已经实现。

## 容器边界

| Runtime | 拥有 | 不拥有 |
| --- | --- | --- |
| React/Vite webview | 用户输入、呈现、组件本地 UI state、assistant-ui rendering、approval/resume 提交 | model execution、tool、LangGraph state、Provider process 或工程软件 state |
| Tauri v2 host | window capability、已批准 local process lifecycle、readiness、local log、control token、已校验 Agent MCP config 写入 | Agent orchestration、checkpoint state、MCP tool schema 或 Provider business behavior |

frontend 直接与 Agent Server 进行 chat runtime operation。Tauri 是独立的 local control plane，不是 Agent Server proxy。

## Frontend 组装与状态

src/main.tsx 挂载 App；src/app/app.tsx 读取两个必需 Vite setting，并在不合法时显示 configuration error。AppProviders 安装 ThemeProvider 与 ChatRuntimeProvider；AppRouter 当前渲染一个 application root 与 workspace route。

依赖方向为 app -> features -> shared。application route 可组装 feature 和 shared layout/component；feature 可使用 shared component、type、utility 与 application-configured client。components、lib、stores、types 等 shared root 不得 import feature 或 app；跨 feature 组装归 app，不可互相直接 import。

ChatRuntimeProvider 用 createAgentServerClient 创建官方 LangGraph SDK Client，并用 useStreamRuntime 管理 assistant stream runtime。thread adapter 将 Agent Server 的 thread create/search/fetch/metadata/archive/delete/pagination 适配为 RemoteThreadListAdapter；frontend 不建立第二套 selected-thread 或 run state machine。

assistant-ui 拥有 thread、message、composer、attachment 与 run presentation；Agent Server 拥有 remote thread、run、checkpoint 和 interrupt；Tauri 拥有 Provider process、health、log 和 control token。Zustand 只用于真正的 application-wide client state，不能成为 server-state 或 Agent-state container。

## Tauri control plane

src-tauri/src/main.rs 只调用 opendesign_desktop_host::run()；src-tauri/src/lib.rs 是 composition root，并通过一个 tauri::generate_handler! 注册所有 command。commands/ 是薄 async adapter；lifecycle/configuration 在 services/，稳定 process/Provider value type 在 domain/。

当前 command 包括 Agent Server start，以及 Provider install/uninstall、start/stop、health refresh、tool listing/visibility、log retrieval/clear。主要 service：

- process_supervisor.rs：child handle、process tree、readiness probe 与 control token。
- mcp_server_runtime_registry.rs：已注册 Provider adapter 的 lifecycle/readiness 与 snapshot。
- mcp_server_logs.rs：内存 Provider log buffer 和 event emission。
- connector_instance_registry.rs：application data 中稳定的 connector instance ID。
- agent_mcp_config.rs：校验 connector ID 与 loopback HTTP endpoint，并原子更新 Agent Server MCP configuration。

当前仅注册 RFEM runtime adapter。registry abstraction 不等同于通用安装或 packaging system。

## MCP config、IPC 与缺口

Tauri 会为第一方 RFEM connector 写入官方 mcpServers.<connector-instance-id> HTTP entry。写入会校验 ID、要求 127.0.0.1、保留无关 config key，并原子完成。config 表达 connection intent；process health 仍归 Tauri，runtime tool discovery 仍归 Agent Server。停止 Provider 当前不会移除 MCP entry。

Rust command 已注册，但 React 当前未调用 lifecycle command；唯一使用的 Tauri API 是 TitleBar 的窄 window API。未来接入必须集中 typed command declaration，并对 payload/response 做 runtime validation，不得在 component 内拼装 raw invoke。

当前 command 常以 error.to_string() 返回内部 failure，这是已知缺口。面向用户的 IPC error 应稳定且安全，不暴露 command、path、environment value、control token 或 secret。domain/tool_manifest.rs、domain/permission_policy.rs 与 services/secret_store.rs 目前无 active caller，不能视为已实施 capability。

## 当前集成与 packaging 缺口

- tauri.conf.json 的 bundle.active 为 false，未声明 bundle icon 或 packaged sidecar。
- Agent Server 与 RFEM Provider command 使用仓库相对 path 和开发者已安装 runtime；production install/update/migration/recovery 不存在。
- React 不发起或呈现 Agent/Provider lifecycle、health、log、install、tool visibility。
- plugin/settings button 没有完成的 management route/workflow；auxiliary pane 有 placeholder。
- control plane 只有一个 built-in Provider adapter，未验证第二个 Provider 的 packaging path。
- Tauri suite 有 machine-specific、尚未解决的 mcp_command_tests startup failure。
