# Desktop Host 文档

最后核实：2026-09-05

`apps/desktop` 是 OpenDesign 的 Windows Desktop Host。Next.js App Router Frontend 静态导出到 `out/`，由 Tauri v2 加载；Tauri 拥有窗口权限和已批准的本地 Agent Server lifecycle。

## 当前入口

- [Desktop README](../README.md)：启动、结构和常用命令。
- [当前架构](architecture.md)：Root Layout、nested layout、Parallel Route、assistant-ui 与 runtime owner。
- [Frontend 工程规范](frontend-engineering.md)：目录、依赖方向、Client Component 和验证门禁。
- [Design System](design-system.md)：Tailwind、shadcn、assistant-ui、主题与组件来源。
- [Tauri 工程规范](tauri-engineering.md)：Rust command、权限、process 和 IPC 边界。
- [仓库当前架构](../../../docs/architecture/overview.md)：跨 Desktop、Agent Server、Provider 的所有权。

## 代码入口

```text
src/app/layout.tsx                         # 唯一 Root Layout
src/app/(chat)/layout.tsx                  # children + @artifact named slot
src/app/(chat)/(conversation)/page.tsx     # `/` 对话页面
src/app/(chat)/@artifact/page.tsx          # 产物占位页面
src/components/app-title-bar.tsx           # 全局标题栏 UI
src/components/app-sidebar.tsx             # shadcn 主侧边栏与 Thread List
src/components/MyAssistant.tsx             # 唯一 assistant-ui runtime/provider + Thread
src/components/chat/                       # conversation/artifact route 组件
src/hooks/use-agent-server-lifecycle.ts     # lifecycle presentation hook
src/lib/desktop/window.ts                    # Tauri 窗口能力适配层
src/lib/agent-server/                       # lifecycle client 与 thread adapter
src-tauri/src/lib.rs                         # Tauri command composition root
```

## 运行与验证

```powershell
cd apps\desktop
pnpm install --frozen-lockfile
pnpm run tauri dev
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

Tauri development 会启动 Next dev；Desktop application setup 异步启动并在进程生命周期内持有开发态 Agent Server，React 只观察状态并提交显式 retry。production `next build` 生成 `out/`，Tauri `frontendDist` 指向 `../out`。deterministic E2E 不等同于真实 model、Tauri WebView、credential、RFEM 或 installer smoke。

## 当前限制

- 当前公开页面只有 `/`，由 `(chat)/(conversation)/page.tsx` 拥有。
- 已实现基础多会话 Thread List；前端恢复桥接、真实产物 data/preview、完整 tool/approval UI 和 production packaging 仍未实现。
- `apps/desktop/public/` 是用户提供真实静态资源的预留路径；在用户加入资源前，public-resource E2E 门禁保持未满足。
- static export 不支持依赖 Next Node server 的服务器能力。
