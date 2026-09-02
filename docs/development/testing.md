# 测试

最后核实：2026-09-01

测试必须在各自 deployable unit 内运行。fixture 验证 wiring/contract，不等同于真实 model、Tauri、RFEM 或 production installation。

## Owner 命令

| Owner            | 工作目录                                 | 命令                                                                                                                                    |
| ---------------- | ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| Desktop Frontend | `apps/desktop`                           | `pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run build-storybook`、`pnpm run test:e2e` |
| Tauri Core       | `apps/desktop/src-tauri`                 | `cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`、`cargo check`                                           |
| Agent Server     | `apps/backend/agent-server`              | `uv run python -m pytest -q`                                                                                                            |
| RFEM Provider    | `apps/backend/mcp-providers/dlubal-rfem` | `uv run --extra test python -m pytest -q`                                                                                               |
| Documentation    | repository root                          | `pwsh -NoProfile -File scripts/tests/check-docs.ps1`、`pwsh -NoProfile -File scripts/check-docs.ps1`、`git diff --check`                |

## Desktop Frontend

```powershell
cd apps\desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run build-storybook
pnpm run test:e2e
```

- Jest/jsdom 覆盖 Root Layout/Page、hydration control-plane selection、Bootstrap、Tauri adapter、Theme、AppShell、Workbench、ArtifactPane 与 MyAssistant contract。
- `next build` 必须产生 `out/index.html` 与 `out/_next/`。
- Storybook 使用 `@storybook/nextjs` Webpack，不依赖 Vite。
- Playwright 启动 Next dev port 3000 和真实 deterministic LangGraph server port 8123。E2E 验证 `/` ready、发送、完整答案前的中间流式文本、官方 Stop、取消后再次发送、每次发送单一 run，以及 AppShell/ArtifactPane 操作。
- selector 使用当前 CLI Thread 的 role/accessible name，不修改生成源码兼容旧测试。

deterministic fixture 不证明真实 model answer、真实 Tauri window、credential 或 provider result，也不证明多会话/恢复 bridge。

## Agent Server

`tests/integration/test_workbench_persistence.py` 启动标准 LangGraph CLI，创建 thread、执行消息、停止并重启 server，再检查 server-owned state。它证明 Agent persistence contract，不表示当前 Frontend 已实现 Thread List 或恢复 UI。

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

## Tauri Core

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

focused tests 覆盖 launcher config、typed lifecycle DTO、start/status/stop、readiness、并发操作与 process-tree cleanup。若完整 suite 在当前 Windows 环境失败，必须报告精确 command/exit status，不能用 `cargo check` 替代。

## 真实 smoke

真实验证需要 `pnpm run tauri dev`、真实 Agent Server config 与真实 model credential，检查启动、ready、增量输出、取消、再次发送和无重复 run。该 smoke 与 deterministic E2E 分开记录；凭据或环境不足时标记“未验证”。

RFEM Provider tests 只验证 FastMCP contract/adapter；没有 live RFEM instance 时不证明真实 RFEM end-to-end。production bundle/installer 当前也不存在。
