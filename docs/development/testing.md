# 测试

最后核实：2026-09-05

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
pnpm run test:e2e:browser
```

- Jest/Testing Library 测试就近放在 `src/**/__tests__/`，覆盖 Root Layout、Typography CSS contract、`(chat)` nested/parallel layouts、conversation/artifact pages、global/chat leaves、`MyAssistant`、next-themes、lifecycle client/hook 和官方组件组合。
- `next build` 必须生成 `out/index.html`、`out/_next/` 与本地 `.woff2`；`out/` 不得保留 Google Fonts 运行时 URL。
- `tests/e2e/chat.spec.ts` 启动 Next dev port `3000` 和 `start_chat_e2e.ps1` 管理的 deterministic LangGraph server port `8123`，验证 landmarks、named slots、键盘分隔条、对话/产物默认比例、官方 Composer 的中文可访问名称、空 draft 发送禁用、Enter/Shift+Enter、`20rem` 理想最小宽度与 `48rem` 最大宽度的居中响应式几何、ModelSelector 位于 Send/Stop 左侧、静态 model/reasoning 选择写入下一次 command configurable context、Send/Stop 切换、取消后再次发送、单次 run 和 Light/Dark/System 浏览器行为；没有 Runtime capability 时附件与听写控件不可见。
- `tests/e2e/todo-list.spec.ts` 通过真实 LangGraph fixture 验证 Todo 状态流、悬停/点击/键盘展开、会话隔离、刷新恢复、取消/失败后的未完成计划，以及箭头左侧定位、窄窗口和长列表滚动。Todo Jest 只验证本项目的状态映射、校验、摘要和 loading/error 行为；浮窗交互及尺寸在真实浏览器验证，不依赖 jsdom 的全局布局 mock。
- `tests/e2e/typography.spec.ts` 验证 Noto Sans SC/Geist Mono computed stack、本地 `_next/static/media` 字体请求、Light/Dark、中英文混排以及宽窄 viewport。
- `tests/e2e/browser-development.spec.ts` 使用独立 `playwright.browser.config.ts`，以 `NEXT_PUBLIC_BROWSER_DEV=1` 和 fixture loopback URL 启动 Next，验证 browser client 的真实 `/ok`/assistant 探测、Thread List 历史加载、Composer 发送与流式回复。它不使用 Tauri IPC，也不替代真实 `pnpm run tauri dev` smoke。
- 同一 E2E 文件还请求 `apps/desktop/public/` 预留路径下的真实用户资源；路径中没有资源时，该测试按设计失败并保留明确限制。

deterministic fixture 只证明 wiring、stream、cancel、主题和 run cardinality，不证明真实 model、credential、Tauri WebView、Provider、RFEM 或 production installer。

## Agent Server

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

`tests/agent/test_todos.py` 通过真实 Deep Agents 默认 Todo middleware、应用 runtime tool selector 和确定性 model 验证 `write_todos` 的状态流、整表替换、checkpoint 与官方输入/输出 schema。`tests/integration/test_agent_server_persistence.py` 启动标准 LangGraph CLI，创建 thread、执行消息、停止并重启 server，再检查 server-owned messages 和 todos。它证明 Agent Server persistence contract；Frontend 的会话切换与刷新由对应 Playwright 用例单独验证。

`tests/test_langgraph_config.py` 还锁定主 Agent Server 的 browser-development CORS：唯一允许来源是 `http://localhost:3000`，credentials 关闭，且不允许 `https://example.com` 或 `Origin: null`。

## Tauri Core

```powershell
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets -- -D warnings
cargo test
cargo check
```

从 `apps/desktop` 运行 `pnpm tauri build --no-bundle` 可验证静态导出与 `OpenDesign.exe` 的最终 binary 名称；它不启动真实 Tauri WebView，也不生成 installer。

Rust focused/integration tests 覆盖固定 launcher command、typed lifecycle DTO、retry/status、loopback readiness、并发 start/retry 的 in-flight 去重、失败后显式 retry、端口冲突、错误分类、日志脱敏、minimal IPC surface 与 process-tree cleanup；`cargo check` 同时验证 `Builder::setup` 的 application-start composition 可编译。当前公开 IPC 只有 `retry_agent_server`、`get_agent_server_status` 和 lifecycle event；正常启动由 Tauri `Builder::setup` 拥有，没有 stop/restart/log command。若完整 suite 受 Windows native binary 影响，必须记录精确 command、exit status 和限制，不能用 focused pass 替代。

## 真实 smoke 与文档门禁

真实 `pnpm run tauri dev`、真实 model credential、Tauri WebView 和 RFEM instance 需要单独记录，不由 deterministic E2E 替代。文档变更在仓库根执行：

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
```

只把实际运行并通过的命令写成通过；外部服务、端口、资源或凭据缺失必须标记未验证。
