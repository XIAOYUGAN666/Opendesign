# Tauri Core 作用域说明

项目业务代码统一命名 Workspace。完整路径的唯一 UI 展示通道是 `get_workspace_display`：仅通过 Tauri 私有 API principal 读取同一 workspace ID 与 binding version 的路径，校验响应后返回 WebView，不记录日志、不持久化到前端、不传给 Agent。普通目录选择摘要继续隐藏完整路径。

适用于 <code>apps/desktop/src-tauri/**</code>。修改前必须阅读[Tauri 工程规范](../docs/tauri-engineering.md)和[Desktop 当前架构](../docs/architecture.md)。

## 职责

- `save_knowledge_document(baseId, documentId, versionId)` 只接收 UUID，Native 从受控 loopback API 校验下载合同，原生确认后读取字节，验证长度/SHA 后发布同目录临时文件。目的路径不进入 WebView，取消不报告成功。
- `pick_knowledge_chunk_image(baseId, documentId, idempotencyKey)` 只选择单个 PNG/JPEG/WEBP，由私有 principal 送 API intake，返回 scoped asset ID。两个命令登记窄权限，不增加 general fs/shell/http。

- Tauri 当前是 window/local permission 与开发态 Agent/API lifecycle host：先启动固定的 `apps/backend/api-server`，再启动固定的 `apps/backend/agent-server`，分别分配/探测 loopback readiness，保留 bounded 脱敏日志，并在退出时回收自己拥有的 process tree。
- Tauri 同时管理独立官方 `opendesign-plugins` 仓库发布的签名自包含 connector artifact、Credential Manager、固定 connector process/port/generation 与 Agent attachment；不写 MCP config，不暴露通用 shell/process API。
- 不拥有 model/tool execution、Agent orchestration、business rule、LangGraph state 或 MCP tool schema。
- React 不得获得 general shell/process execution。

## 结构与依赖

- `main.rs` 只调用 library run entry；`lib.rs` 是唯一 composition root、managed state 和 command registration site。
- `agent_server/commands.rs` 与 `api_server/commands.rs` 是薄 IPC adapter；各自 lifecycle 编排状态和单次启动；两个 `launcher.rs`、`loopback_port.rs`、readiness 与 `process_tree.rs` 分别封装固定命令、端口、HTTP readiness 和 Windows process-tree 清理。`knowledge/` 只拥有官方原生多文件 picker、strict policy/DTO 与直接提交 API internal intake 的窄 command；WebView 不接收路径、token 或 API endpoint。
- 不恢复旧的 `commands/`、`services/`、`domain/`、`infrastructure/` 分层，除非未来新增 capability 的架构决策明确要求。

## IPC、state 与 async

- command 使用 explicit typed DTO 和 camelCase JSON；input/response 都在 trusted boundary validation。
- error 保留 category 并转换为 safe IPC representation；不泄露 command、path、environment、credential、control token 或 secret。
- slow I/O/process wait/log consume 使用 async；普通 lock guard 不跨 await。
- managed state 只保存 process/control-plane state，不保存 React、business、LangGraph 或 tool schema。
- event 只用于 small notification；critical operation 走 command，ordered log 走 Channel 或 bounded query。

## Process、permission 与 MCP

- Agent Server 只启动仓库 `.venv` 中固定的 Python/LangGraph CLI，API Server 仍使用固定 `uv`；两者都验证 cwd/argument，并定义 readiness、30 秒 deadline、内部 graceful/force cleanup、tree reaping 与 exit cleanup。
- API 与 Agent 的正常 start 由 `Builder::setup` 在每个 Tauri application process lifetime 中按 API-then-Agent 顺序异步触发一次；页面 mount/refresh 只订阅并查询状态。用户显式 retry 可调用对应窄 command；并发 setup/retry 共享同一个 in-flight operation，不自动 restart，也没有公开 stop/restart/log command。
- unknown start/timeout 后先 query owner state，不 blind retry；preferred port `2024` 被占用时只回退到 OS 分配的 loopback ephemeral port。
- capability/permission 使用 least privilege；remote URL 不获得 local IPC。
- main window 保持 `dragDropEnabled: false`；knowledge 本机来源只能走 `pick_knowledge_files`，不得把 Tauri drag event 的原始路径转发到 WebView。
- Tauri 不写 MCP config；Agent Server 通过 Host snapshot 和标准 MCP discovery 读取 connector capability。不得把签名 preview 当作运行时 tool schema，也不得维护 approval list。
- `OpenDesign` 是最终应用、窗口和安装产物名称：保留 `productName`、`mainBinaryName` 和既有 identifier。`desktop`/`desktop_core` 只用于 Cargo package/lib；IPC event 与其他运行接口使用职责名称，不添加品牌前缀。
- secret 使用 reviewed secure adapter，不写 source、static config、IPC error 或 log。

## 验证

```powershell
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

只报告实际结果；connector 生命周期另需区分确定性 Rust 测试、真实 Tauri WebView、Agent attachment 与 RFEM 业务证据。
