# 测试

最后核实：2026-08-30

测试必须在各自 deployable unit 内运行。mock/fixture 验证产品流程和协议边界，但不等同于真实 model、RFEM 或生产安装验证。

## Owner 命令

| Owner            | 工作目录                                 | 命令                                                                                                                                    |
| ---------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Agent Server     | `apps/backend/agent-server`              | `uv run python -m pytest -q`                                                                                                            |
| RFEM Provider    | `apps/backend/mcp-providers/dlubal-rfem` | `uv run --extra test python -m pytest -q`                                                                                               |
| Desktop Frontend | `apps/desktop`                           | `npm run typecheck`、`npm test`、`npm run lint`、`npm run format:check`、`npm run build`、`npm run build-storybook`、`npm run test:e2e` |
| Tauri Core       | `apps/desktop/src-tauri`                 | `cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`、`cargo check`                                           |
| Documentation    | repository root                          | `pwsh -NoProfile -File scripts/tests/check-docs.ps1`、`pwsh -NoProfile -File scripts/check-docs.ps1`、`git diff --check`                |

## Agent Server 验证

`tests/integration/test_workbench_persistence.py` 会启动标准 LangGraph CLI，创建 thread、执行消息、停止进程，再以相同 server-owned `.langgraph_api` 目录重启并检查 thread/message/answer。它证明 persistence contract，不证明真实 model credential 或外部工程软件结果。

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

## Desktop 验证

```powershell
cd apps\desktop
npm run typecheck
npm test
npm run lint
npm run format:check
npm run build
npm run build-storybook
npm run test:e2e
```

`npm run test:e2e` 使用官方 Playwright 与本地 deterministic LangGraph fixture，覆盖 Workbench boot/answer/thread history/reload/Stop/Retry/compact pane。fixture 的 multi-chunk、partial checkpoint、fault 和 hydration 仅用于确定性测试；生产 UI 仍使用 assistant-ui `Thread`、`ComposerPrimitive`、`MessagePrimitive` 和 `useStreamRuntime`。

## Tauri 验证

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

重点 focused tests 覆盖 launcher config、typed lifecycle DTO、start/status/stop command、readiness、并发 start/stop、graceful/forced process-tree cleanup 和退出清理。当前机器完整 `cargo test` 仍可能因 `mcp_command_tests` 启动时 `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND` 失败；若重现，必须报告为限制，不能用 `cargo check` 或 focused test 代替完整 suite 结论。

## 真实 smoke 与外部限制

`npm run tauri dev` 只证明 Tauri/Vite 开发启动链可运行。真实生命周期、真实 model answer、第二 thread、Stop 和产物预览需要人工且有安全凭据的桌面 smoke；2026-08-30 该 smoke 未验证，model 标识为 `N/A`。Deterministic E2E 是当前可重复的产品路径证据，不应改写为真实 model 通过。

RFEM Provider tests 验证 FastMCP contract、validation 和 adapter 边界；没有 live RFEM instance 时，不证明真实 RFEM end-to-end。production bundle/installer 也尚未存在。
