# Tauri Core 作用域说明

适用于 <code>apps/desktop/src-tauri/**</code>。修改前必须阅读[Tauri 工程规范](../docs/tauri-engineering.md)和[Desktop 当前架构](../docs/architecture.md)。

## 职责

- Tauri 是 window/local permission 与 approved Agent/Provider/api-server process lifecycle control plane。
- 不拥有 model/tool execution、Agent orchestration、business rule、LangGraph state 或 MCP tool schema。
- React 不得获得 general shell/process execution。

## 结构与依赖

- main.rs 只调用 library run entry；lib.rs 是唯一 composition root/command registration site。
- command 是薄 IPC adapter；lifecycle/config write 放 services；stable policy/value 放 domain；OS/process/file/network implementation 放 infrastructure。
- dependency direction 是 app -> commands -> services -> domain，以及 app -> infrastructure -> services::ports / domain。
- domain 不依赖 Tauri、Tokio、filesystem、concrete Provider 或 Agent/business model。

## IPC、state 与 async

- command 使用 explicit typed DTO 和 camelCase JSON；input/response 都在 trusted boundary validation。
- error 保留 category 并转换为 safe IPC representation；不泄露 command、path、environment、credential、control token 或 secret。
- slow I/O/process wait/log consume 使用 async；普通 lock guard 不跨 await。
- managed state 只保存 process/control-plane state，不保存 React、business、LangGraph 或 tool schema。
- event 只用于 small notification；critical operation 走 command，ordered log 走 Channel 或 bounded query。

## Process、permission 与 MCP

- 只启动 audited program、validated cwd/argument；定义 readiness、deadline、stop、tree reaping 与 exit cleanup。
- unknown start/stop/timeout 后先 query owner state，不 blind retry。
- capability/permission 使用 least privilege；remote URL 不获得 local IPC。
- official MCP config 只保存 connection data；不得维护 tool manifest/schema/approval list。
- secret 使用 reviewed secure adapter，不写 source、static config、IPC error 或 log。

## 验证

~~~powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
~~~

只报告实际结果；已知 mcp_command_tests startup failure 不得隐藏或由 cargo check 替代。
