# 故障排查

最后核实：2026-09-05

以下步骤用于区分 Frontend、Tauri、Agent Server 与 Provider failure，不跨 runtime boundary 复制 state。

## Desktop 打开但 Agent Server 不可用

Frontend 会显示 lifecycle hook 提供的安全状态。先检查实际 loopback endpoint：

```powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
```

必要时单独启动开发态 Agent Server（这绕过 Tauri，仅用于诊断）：

```powershell
cd apps\backend\agent-server
uv run langgraph dev --config langgraph.json --no-browser --host 127.0.0.1 --port 2024
```

connection 只能由 Tauri validation 交给 `MyAssistantProvider` 中的官方 runtime。失败界面的“重试”会调用受控的 `retry_agent_server` command；它不会只刷新 UI，也不会让 React 直接管理 process。`NEXT_PUBLIC_E2E` 与 `NEXT_PUBLIC_E2E_AGENT_SERVER_URL` 只属于 Playwright 的 loopback test seam；不要用生产环境变量绕过 lifecycle boundary。

## 端口冲突

Desktop dev 使用 `3000`，deterministic Agent Server 使用 `8123`。先查看占用者，不要结束不属于本次测试的进程：

```powershell
Get-NetTCPConnection -State Listen -LocalPort 3000,8123 -ErrorAction SilentlyContinue |
  Select-Object LocalAddress,LocalPort,OwningProcess
```

若端口被其他进程占用，记录 PID/端口并将 E2E 标记为未验证。

## Next build 或 static export 问题

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
pnpm run build
```

构建应生成 `out/index.html` 与 `out/_next/`。只删除已经核实的 `apps/desktop/.next` cache 后重试，不删除 workspace root 或用户目录。当前 Tauri 直接加载 `out/`，不要运行 `next start`。

## shadcn 或 assistant-ui registry 问题

确认 aliases 和生成路径：

```powershell
cd apps\desktop
pnpm exec shadcn info --json
pnpm dlx shadcn@latest view "@assistant-ui/thread"
pnpm run typecheck
```

官方 shadcn files 应位于 `src/components/ui/`，assistant-ui files 应位于 `src/components/assistant-ui/elements/`，hooks 位于 `src/hooks/`。先审查 `view`/`--dry-run`，不要使用自定义 path 或复制官方 source。

## Agent Server persistence 或 lifecycle 问题

```powershell
cd apps\backend\agent-server
uv run python -m pytest -q tests/test_langgraph_config.py tests/integration/test_agent_server_persistence.py
```

该测试拥有自己的 temporary process tree 和 `.langgraph_api` persistence directory。Frontend 的 lifecycle retry 不会自动重发用户消息；thread/checkpoint 的权威 state 仍由 Agent Server 管理。

## 真实资源请求失败

静态资源必须位于 `apps/desktop/public/`，请求 URL 从 `/` 开始。目录为空时 `tests/e2e/chat.spec.ts` 会以明确的资源缺失消息失败；不要加入 `.gitkeep`、假图片或 README 代替用户资源。

## Tauri 测试或启动失败

```powershell
cd apps\desktop\src-tauri
cargo check
cargo test --all-targets --no-fail-fast
```

当前 Tauri 只管理开发态 Agent Server；旧 MCP/Provider control-plane test binary 已删除。记录精确 exit status、`rustc -Vv` 与 `cargo -V`。focused pass 不能改写完整 suite 的 failure；真实 WebView/model smoke 需要单独记录。
