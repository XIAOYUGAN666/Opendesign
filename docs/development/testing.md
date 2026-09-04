# 测试

最后核实：2026-09-04

OpenDesign 的测试按 runtime owner 分层。当前代码、配置和本次实际命令输出高于历史快照或计划。

## Desktop Frontend

在 `apps/desktop` 执行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

- Jest/Testing Library 测试就近放在 `src/**/__tests__/`，覆盖 Root Layout、Typography CSS contract、`(chat)` nested/parallel layouts、conversation/artifact pages、global/chat leaves、`MyAssistant`、next-themes、lifecycle client/hook 和官方组件组合。
- `next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`；`out/` 不得保留 Google Fonts 运行时 URL。
- `tests/e2e/chat.spec.ts` 启动 Next dev port `3000` 和 `start_chat_e2e.ps1` 管理的 deterministic LangGraph server port `8123`，验证 landmarks、named slots、键盘分隔条、流式中间文本、官方 Stop、取消后再次发送、单次 run 和 Light/Dark/System 浏览器行为。
- `tests/e2e/typography.spec.ts` 验证 Noto Sans SC/Geist Mono computed stack、本地 `_next/static/media` 字体请求、Light/Dark、中英文混排以及宽窄 viewport。
- 同一 E2E 文件还请求 `apps/desktop/public/` 下的真实用户资源；目录为空时，该测试按设计失败并保留明确限制。

deterministic fixture 只证明 wiring、stream、cancel、主题和 run cardinality，不证明真实 model、credential、Tauri WebView、Provider、RFEM 或 production installer。

## Agent Server

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

`tests/integration/test_agent_server_persistence.py` 启动标准 LangGraph CLI，创建 thread、执行消息、停止并重启 server，再检查 server-owned state。它证明 Agent Server persistence contract，不表示 Frontend 已实现产品 Thread List 或恢复 UI。

## Tauri Core

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

Rust focused/integration tests 覆盖固定 launcher command、typed lifecycle DTO、start/status、loopback readiness、并发 start、端口冲突、错误分类、日志脱敏、minimal IPC surface 与 process-tree cleanup。当前公开 IPC 只有 `start_agent_server`、`get_agent_server_status` 和 lifecycle event；没有 stop/restart/log command。若完整 suite 受 Windows native binary 影响，必须记录精确 command、exit status 和限制，不能用 focused pass 替代。

## 真实 smoke 与文档门禁

真实 `pnpm run tauri dev`、真实 model credential、Tauri WebView 和 RFEM instance 需要单独记录，不由 deterministic E2E 替代。文档变更在仓库根执行：

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
```

只把实际运行并通过的命令写成通过；外部服务、端口、资源或凭据缺失必须标记未验证。
