# Desktop Frontend 作用域说明

适用于 `apps/desktop/src/**`。修改目录、路由或组件前阅读 [Frontend 工程规范](../docs/frontend-engineering.md)、[Desktop 架构](../docs/architecture.md) 和 [Design System](../docs/design-system.md)。

## 所有权与目录

- app/ 保存 App Router 路由、布局、全局样式及就近测试。
- components/ 保存全局应用外壳与官方 registry 组件。assistant-ui 与 shadcn 继续使用各自现有生成路径。
- features/ 按 chat、workspaces、knowledge、attachments、plugins、permissions 分组。各功能拥有自己的客户端、契约、hooks、组件和局部测试。features/chat/MyAssistant.tsx 拥有唯一 assistant-ui Runtime。
- lib/backend/ 保存 typed lifecycle client、React 生命周期订阅与原生 HTTP 传输。lib/desktop/ 保存窗口等跨功能原生能力；hooks/ 保存通用 React hooks。
- public/ 位于 Desktop 根目录，保存真实静态资产和已核验的许可文件。

路由可以组合应用外壳和功能模块。功能依赖具体客户端、类型、窄 IPC 和通用 UI；公共连接层不依赖功能。页面接收功能可用状态和恢复动作，面向用户的提示使用功能名称。组件不读进程失败类别或编排恢复顺序。

## App Router 规则

- `src/app/layout.tsx` 是唯一 Root Layout，并声明 `html`、`body`、metadata、global CSS、`ThemeProvider` 与全局 Desktop shell。
- `src/app/(chat)/layout.tsx` 接收隐式 `children` 和命名 `sidepanel`，交给 `features/chat/components/chat-layout.tsx` 组合主对话与右侧栏。主区和右侧栏分别由 `(chat)/page.tsx` 与 `@sidepanel/page.tsx` 接入。
- `(chat)/default.tsx` 与 `(chat)/@sidepanel/default.tsx` 提供完整加载时未命中插槽的回退。主区回退到对话页面，右侧栏回退为空内容。
- `src/app/knowledge/` 直接组织静态 `/knowledge` 的布局与页面。用经校验的 `?base=<uuid>&document=<uuid>` 恢复选择，文档必须属于该库。总览、库文档和阅读器共享主侧栏和 API 连接。
- 默认使用 Server Component；hooks、browser/Tauri API、`next-themes` 或 assistant-ui runtime 的最小文件才使用 `"use client"`。
- 保持 Next static export；不使用依赖 Node server 的服务器文件约定。

## Runtime 与安全

- `next-themes` 是唯一主题状态 owner，支持 Light/Dark/System；不要恢复自研 theme store。
- assistant-ui 使用官方 registry Elements、单一 `useStreamRuntime`、`AssistantRuntimeProvider` 与 LangGraph thread-list adapter，不复制 message/stream protocol。
- Agent Server 在 Tauri application setup 时启动并由 Tauri process lifetime 持有；`use-agent-server-lifecycle.ts` 只通过 `lib/backend` typed client 订阅/查询状态并提交显式 retry。Frontend 不在 mount/refresh 时启动或监督 process、不复制 thread/checkpoint，也不调用 raw Tauri command。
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
