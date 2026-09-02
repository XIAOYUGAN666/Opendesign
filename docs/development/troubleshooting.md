# 故障排查

最后核实：2026-09-01

以下步骤用于区分 Frontend、Tauri、Agent Server 与 Provider failure，不跨 runtime boundary 复制 state。

## Desktop 打开但 Agent Server 不可用

Frontend 只显示 Tauri lifecycle 的安全状态。独立诊断时探测实际 loopback endpoint：

```powershell
Invoke-WebRequest http://127.0.0.1:2024/ok
```

必要时单独启动 Agent Server：

```powershell
cd apps\backend\agent-server
uv run langgraph dev --no-browser --host 127.0.0.1 --port 2024
```

不要创建 `VITE_*` 或 production `NEXT_PUBLIC_LANGGRAPH_*` 绕过 Tauri。Playwright 的 `NEXT_PUBLIC_OPENDESIGN_E2E*` 只属于测试启动环境，并且必须是 runtime-validated loopback URL。

## Next build 报用户配置 `EXDEV`

在部分 Windows profile 中，Next telemetry 的用户级 config 原子 rename 可能跨设备失败。Desktop scripts 已用官方 `NEXT_TELEMETRY_DISABLED=1` 禁止该非必要写入；请通过 pnpm scripts 运行，不要直接修改用户级 Next config：

```powershell
cd apps\desktop
pnpm run build
```

若依旧失败，记录完整 source/destination path 与 Next/Node version，不要删除整个 AppData。

## Next build 找不到 `shadcn/tailwind.css`

当前 Base Nova global CSS 直接 import `shadcn/tailwind.css`，因此 `shadcn` 是 build dependency。先确认 lockfile 安装完整，并清除项目内生成 cache 后重试：

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
Remove-Item -LiteralPath .next -Recurse
pnpm run build
```

只删除已核实的 `apps/desktop/.next`，不要删除 workspace root 或用户目录。

## assistant-ui CLI 生成重复 Elements 前缀

当前 `components.json` 将 assistant-ui registry component 落到 `src/components/assistant-ui/elements`。shadcn 4.19.1 会对 registry 内已带该子路径的少数 import 再加一次前缀；`tsconfig.json` 有一条精确兼容 mapping，保持 CLI source 原样。

升级 shadcn/assistant-ui 时先运行：

```powershell
pnpm dlx shadcn@latest view "@assistant-ui/thread"
pnpm dlx shadcn@latest add "@assistant-ui/thread" --dry-run
pnpm run typecheck
```

若上游输出不再重复，删除兼容 mapping；不要手改 Thread、使用 `--path` 或复制 Elements。

## Project `.venv` 缺失或不同步

```powershell
cd (git rev-parse --show-toplevel)
.\scripts\sync-python-environments.ps1
```

不要创建仓库根 `.venv`，也不要让一个 deployable unit 使用另一个 unit 的 interpreter。

## RFEM Provider endpoint 与 MCP config 不一致

从 `apps/backend/agent-server/.mcp.json` 读取精确 loopback URL，再检查对应 host/port。手工 `PORT` 必须与 MCP URL 一致；`.mcp.json` 不是 process-health state。

## Tauri test binary 以 `0xc0000139` 退出

```powershell
cd apps\desktop\src-tauri
cargo check
cargo test --test mcp_command_tests
```

记录精确 exit status、`rustc -Vv` 与 `cargo -V`。该 startup failure 不能被 `cargo check` 或 focused pass 改写为完整 suite 通过。
