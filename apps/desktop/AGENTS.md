# Desktop 作用域说明

适用于 apps/desktop/**。修改 runtime boundary 前阅读[Desktop 架构](docs/architecture.md)；新增或调整 AppShell、Route、Feature、navigation 或 Workbench boundary 前阅读[Frontend 目标架构](docs/frontend-target-architecture.md)；theme 或 shared component 工作阅读[Design System](docs/design-system.md)。

更近的说明会增加实现规则：修改 apps/desktop/src/** 时必须继续阅读 [Frontend 说明](src/AGENTS.md) 和 [Frontend 工程规范](docs/frontend-engineering.md)；修改 apps/desktop/src-tauri/** 时必须继续阅读 [Tauri 说明](src-tauri/AGENTS.md) 和 [Tauri 工程规范](docs/tauri-engineering.md)。本文件只保留两个容器共同的 ownership 与 boundary。

## 职责与边界

- React/Vite 拥有用户意图、UI composition、assistant-ui presentation 与 approval/resume submission。不得运行 model/tool、复制 LangGraph state、管理 Provider process 或直接访问工程软件。
- Tauri 拥有 window permission，以及已批准 local Agent/Provider lifecycle、readiness、log、control token 与已校验 MCP config write。不得拥有 Agent orchestration、MCP tool schema 或工程行为。

## Frontend、状态与 IPC

- 保持 app -> features -> shared 依赖方向。shared root 不得 import features/app；feature 不得 import app 或其他 feature；跨 feature 行为在 app 组装。
- component-local state 保持在组件内。assistant-ui 拥有 thread/message/run presentation，Agent Server 拥有 run/checkpoint/interrupt，Tauri 拥有 process state。Zustand 仅放真正的 application-wide client state。
- server client 与 request adapter 放在所属 feature 的 api/；shared component 必须 feature-agnostic。
- src-tauri/src/lib.rs 是 composition root 与唯一 command registration 点。command 必须是薄 adapter；lifecycle/configuration 放 services，稳定 local type/policy 放 domain。
- 只暴露窄 command。集中 frontend IPC declaration，使用 typed payload，并对所有不可信 input/response 进行 runtime validation；component 不得拼装临时 invoke payload。
- 在可信 Rust boundary 校验 identifier、path、endpoint 与 scope；不得向 webview 暴露通用 shell/process execution。
- 将内部 failure 映射为稳定安全的 IPC error，保留有用的错误归属，但不得返回 secret、command、path、environment value 或 control token。

## 验证

~~~powershell
cd apps\\desktop
npm run typecheck
npm test
npm run build
cd src-tauri
cargo check
cargo test
~~~

报告实际执行的命令和未解决的限制；当前 mcp_command_tests 的 Windows startup failure 不能被表述为 Rust suite 已通过。
