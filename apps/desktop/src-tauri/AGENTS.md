# Tauri Core 作用域说明

适用于 <code>apps/desktop/src-tauri/**</code>。修改前必须阅读[Tauri 工程规范](../docs/tauri-engineering.md)和[Desktop 当前架构](../docs/architecture.md)。

## 职责

- Tauri 当前是 window/local permission 与开发态 `apps/backend/agent-server` lifecycle host：只启动固定的 `uv run langgraph dev`，分配 loopback port，探测官方 `/ok` health check，保留 bounded 脱敏日志，并在退出时回收自己拥有的 process tree。
- 本轮暂不管理 `apps/backend/mcp-providers`，不写 MCP config，不持有 control token，不暴露通用 shell/process API。Provider lifecycle 仍是目标架构中的后续能力，不可写成当前实现。
- 不拥有 model/tool execution、Agent orchestration、business rule、LangGraph state 或 MCP tool schema。
- React 不得获得 general shell/process execution。

## 结构与依赖

- `main.rs` 只调用 library run entry；`lib.rs` 是唯一 composition root、managed state 和 command registration site。
- `agent_server/commands.rs` 是薄 IPC adapter；`agent_server/lifecycle.rs` 编排状态和单次启动；`launcher.rs`、`port.rs`、`readiness.rs`、`process_tree.rs` 分别封装固定命令、端口、HTTP readiness 和 Windows process-tree 清理；`types.rs` 定义安全 DTO/error。
- 不恢复旧的 `commands/`、`services/`、`domain/`、`infrastructure/` 分层，除非未来新增 capability 的架构决策明确要求。

## IPC、state 与 async

- command 使用 explicit typed DTO 和 camelCase JSON；input/response 都在 trusted boundary validation。
- error 保留 category 并转换为 safe IPC representation；不泄露 command、path、environment、credential、control token 或 secret。
- slow I/O/process wait/log consume 使用 async；普通 lock guard 不跨 await。
- managed state 只保存 process/control-plane state，不保存 React、business、LangGraph 或 tool schema。
- event 只用于 small notification；critical operation 走 command，ordered log 走 Channel 或 bounded query。

## Process、permission 与 MCP

- 只启动固定 `uv`、validated cwd/argument；定义 readiness、30 秒 deadline、内部 graceful/force cleanup、tree reaping 与 exit cleanup。
- Agent Server 的正常 start 由 `Builder::setup` 在每个 Tauri application process lifetime 中异步触发一次；页面 mount/refresh 只订阅并查询状态。用户显式 retry 可调用窄 `retry_agent_server` command；并发 setup/retry 共享同一个 in-flight operation，不自动 restart，也没有公开 stop/restart/log command。
- unknown start/timeout 后先 query owner state，不 blind retry；preferred port `2024` 被占用时只回退到 OS 分配的 loopback ephemeral port。
- capability/permission 使用 least privilege；remote URL 不获得 local IPC。
- 当前 Tauri 不写 MCP config；Agent Server 通过自己的标准 MCP discovery 读取 Provider capability。不得维护 tool manifest/schema/approval list。
- `OpenDesign` 是最终应用、窗口和安装产物名称：保留 `productName`、`mainBinaryName` 和既有 identifier。`desktop`/`desktop_core` 只用于 Cargo package/lib；IPC event 与其他运行接口使用职责名称，不添加品牌前缀。
- secret 使用 reviewed secure adapter，不写 source、static config、IPC error 或 log。

## 验证

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

只报告实际结果；当前 Rust 测试目标为 `agent_server_*` 与 `minimal_ipc_surface`，不再引用已删除的旧 MCP command test。
