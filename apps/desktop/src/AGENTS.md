# Desktop Frontend 作用域说明

适用于 `apps/desktop/src/**`。修改目录、路由或组件前阅读 [Frontend 工程规范](../docs/frontend-engineering.md)、[Desktop 架构](../docs/architecture.md) 和 [Design System](../docs/design-system.md)。

## 所有权与目录

- `app/` 是 routing-only：`layout.tsx`、`globals.css`、`(chat)` Route Group、`@sidepanel` Parallel Route、`page.tsx` 与就近 `__tests__/`。
- `components/app-title-bar.tsx` 放全局标题栏 UI；`components/MyAssistant.tsx` 放唯一的 assistant-ui LangGraph runtime/provider 与 Thread composition；`components/api-server-provider.tsx` 放 Workspace/Knowledge 共用的唯一 API lifecycle context；`lib/desktop/window.ts` 放 Tauri 窗口能力适配层；`components/app-sidebar.tsx` 放 shadcn 主侧边栏；`components/chat/**` 与 `components/knowledge/**` 分别放聊天和知识库 route 的产品组件。
- `components/MyAssistant.tsx` 导出 Root Layout 使用的 `MyAssistantProvider`、对话页使用的 `MyAssistant` 以及同一 provider 下的窄状态 hooks；`components/assistant-ui/elements/` 与 `components/ui/` 保留官方 registry 文件及文件名。
- `hooks/` 放官方 hooks、Agent/API lifecycle、Workspace 与 Knowledge server-authoritative hooks；`lib/api-server/` 放 Workspace/Knowledge 的 runtime-validated public clients；`lib/agent-server/` 放 typed lifecycle 与 Thread adapter；`lib/workspaces/` 放 Workspace selection/send gate；`lib/desktop/` 放跨组件复用的窄 Desktop/Tauri 能力适配器。
- `public/` 不属于 `src/`，位于 `apps/desktop/public/`，接收真实产品静态资源及设计基础登记并核验的官方字体和许可文件。

依赖方向是 `app → components/hooks/lib`：路由可以组合外部 owner；外部 owner 不得 import `@/app`。主对话与右侧只读子会话通过既有 Task 呈现与 SidePanel context 组合，不互相 import route 文件。不要创建额外的 route abstraction、第二个 runtime/provider 文件或集中式 unit-test tree；共享 assistant runtime provider 只由 `MyAssistant.tsx` 拥有。

## App Router 规则

- `src/app/layout.tsx` 是唯一 Root Layout，并声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 与全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 直接接收隐式 `children` 和 `@sidepanel` named slot，用 shadcn Resizable 组成两个并列区域。
- `src/app/(knowledge)/knowledge/page.tsx` 形成静态 `/knowledge`，用经校验的 `?base=<uuid>&document=<uuid>` 恢复选择，文档必须属于该库；不得创建动态 segment、第二 assistant runtime 或第二 API lifecycle owner。总览、库文档和 reader 均保留同一主侧栏，reader 只占右侧内容。
- `(chat)/layout.tsx` 组合双栏并提供主区域的 header/viewport，`@sidepanel/layout.tsx` 提供右侧区域的 header/viewport；`(chat)/page.tsx` 和 `@sidepanel/page.tsx` 分别是 `/` 的主聊天页面和右侧只读子会话页面。
- 默认使用 Server Component；hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才使用 `"use client"`。
- 保持 Next static export；不使用依赖 Node server 的服务器文件约定。

## Runtime 与安全

- `next-themes` 是唯一主题状态 owner，支持 Light/Dark/System；不要恢复自研 theme store。
- assistant-ui 使用官方 registry Elements、单一 `useStreamRuntime`、`AssistantRuntimeProvider` 与 LangGraph thread-list adapter，不复制 message/stream protocol。
- Agent Server 在 Tauri application setup 时启动并由 Tauri process lifetime 持有；`use-agent-server-lifecycle.ts` 只通过 `lib/agent-server` typed client 订阅/查询状态并提交显式 retry。Frontend 不在 mount/refresh 时启动或监督 process、不复制 thread/checkpoint，也不调用 raw Tauri command。
- 所有外部 response/event 做 runtime validation；错误只向用户暴露安全的 owner/category/message，不泄露 secret、credential、raw command、environment 或控制 token。
- Knowledge Frontend 只呈现 public catalog/job 并提交 picker/URL/cancel/retry/retry/delete 意图；不得获得 raw path、provider body、artifact key、Qdrant client/credential 或复制权威 ingestion state。Tauri 2.11.2 的原生 drag event 会暴露路径，因此 Phase 1 禁止 drag/drop。

## 文件与验证

- 测试就近放在对应目录的 `__tests__/`；assistant-ui/shadcn 官方生成文件不能为旧测试手工改写。
- 组件和运行行为变更后，在 `apps/desktop` 执行：

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
```

只以实际命令输出报告通过或限制。

## 界面设计与质量

- 视觉、状态、响应式与可访问性基线由 [Design System](../docs/design-system.md) 拥有；组件/状态/性能规则由 [Frontend 工程规范](../docs/frontend-engineering.md) 拥有。不在本文件复制上游完整清单、API 手册或 skill 目录。
- 产品通用控件先复用已安装 shadcn/Base UI，聊天继续使用同一 assistant-ui runtime；遵守既有 registry seams，不能为统一样式重写官方行为。
- 修改现有组件前，先核对对应官方文档、已安装组件源码与公开扩展点；若需求属于该组件职责，优先在已安装的 registry 组件中定制，保留官方 contract 和行为。不得仅因项目定制而新建组件、包装或工具文件，也不要把组件内部行为移到负责页面组合的组件。只有确需跨组件共享、职责边界不同或官方接口不支持时，才选择其他 owner，并说明原因。例如引用菜单的触发匹配属于 `composer-trigger-popover.aui.tsx`，`thread.aui.tsx` 负责组合。
- 业务 gate 优先于通用表单建议。主/编辑 Composer 使用官方键位与 IME 行为；每个实际动作有可访问名称、键盘路径、加载/失败反馈，审批和长任务成功等待权威确认。
- 项目删除仅更新 `isListed=false`，不归档 Workspace、不改会话绑定或停止运行。完整路径只经 `get_workspace_display` IPC 在项目悬浮卡片内存中展示，不进入 URL、普通目录 DTO、模型、日志或持久化存储。
- 异步响应必须匹配当前 connection/Thread/Workspace 等适用 identity，并 cleanup 订阅/临时资源；切页不停止 owner 持有的后台任务，不建立第二份消息、审批或安装 store。
- 性能优化先测量，再依次检查串行等待、加载体积、重复请求和订阅范围。已有官方列表的虚拟化或键盘变更须验证上游 contract，不能按固定数量阈值机械重写。
- 界面变更除既有自动门禁外，还须验证真实渲染、console、核心交互和适用的截图/窄窗口/主题；原生流程另在 Windows Tauri WebView 验收。检查方法见[测试](../../../docs/development/testing.md#前端视觉与交互验收)。
