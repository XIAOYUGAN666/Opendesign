# Desktop Next.js App Router 代码与文档迁移设计

状态：Approved，已进入实施计划阶段
日期：2026-09-03
范围：<code>apps/desktop</code> 的前端项目结构、页面组合、共享代码边界、主题、静态资源，以及全仓所有受该结构影响的当前文档、说明、导航、执行规则和文档门禁
非实施声明：本文只定义目标设计；当前轮次不移动代码、不安装依赖、不创建产品页面、不改配置，也不执行目标文档删除或引用清理。

## 1. 决策摘要

Desktop Frontend 采用 Next.js 官方 App Router，并组合以下两种官方组织方式：

1. [Store project files outside of app](https://nextjs.org/docs/app/getting-started/project-structure#store-project-files-outside-of-app)：<code>app</code> 保存 routing、layout、page、Root Layout 使用的全局样式及其就近测试；其他应用代码放在与 <code>app</code> 同级的共享目录。
2. [Organize routes without affecting the URL path](https://nextjs.org/docs/app/getting-started/project-structure#organize-routes-without-affecting-the-url-path)：使用 Route Group <code>(chat)</code> 和嵌套 Route Group <code>(conversation)</code> 表达产品区域，但不把这些名字加入 URL。

本项目使用 Next.js 可选的 <code>src</code> source folder，因此三个“根”必须明确区分：

| 含义 | 路径 |
| --- | --- |
| Next.js / Tauri Desktop 项目根目录 | <code>apps/desktop</code> |
| Frontend application source root | <code>apps/desktop/src</code> |
| App Router root | <code>apps/desktop/src/app</code> |

“Store project files outside of <code>app</code>”在本项目中的实际含义，是把应用代码放在 <code>src/components</code>、<code>src/hooks</code>、<code>src/lib</code> 等目录，而不是放到 <code>apps/desktop</code> 配置文件旁边。

同时采用以下已确认边界：

- 整个 Desktop 只有一个 Root Layout：<code>src/app/layout.tsx</code>；它承担 <code>html/body</code>、全局 CSS、metadata、ThemeProvider 和全局 Desktop 外壳的组合。
- 不采用 Creating multiple root layouts。
- <code>src/app</code> 内不存放普通产品 component、hook、state 或 story；Route special files 的 unit test 放在对应 segment 内的 <code>__tests__/</code>。
- 不使用以下人为组织目录：<code>_private</code>、<code>_bootstrap</code>、<code>_providers</code>、<code>_shell</code>、<code>_workbench</code>。
- 不保留 Vite 时代的 <code>src/features</code>。
- 不再使用 <code>workbench</code> 作为代码结构或路由概念。产品界面仍然可以被自然语言描述为“工作台”，但框架结构只使用 Next.js 的 <code>layout.tsx</code>、<code>page.tsx</code>、Route Group 和 Parallel Route。
- <code>(chat)</code> 不是一个单独页面，而是组合左侧对话区域和右侧产物区域的布局层。
- <code>src/components/app</code> 存放 Title Bar、Primary Sidebar 等全局 OpenDesign 组合组件；它们优先组合 <code>components/ui</code> 中已有的 shadcn primitives。
- <code>src/components/chat</code> 只作为 Conversation 与 Artifact 两类产品组件的共同命名空间；其下固定按 <code>conversation/</code> 与 <code>artifact/</code> 分开，不接收 Title Bar、Primary Sidebar 等全局组件。
- 左侧对话区域使用 assistant-ui 官方组合；入口保留在官方示例位置 <code>@/components/MyAssistant.tsx</code>。
- <code>src/components</code> 根级的 <code>MyAssistant.tsx</code>、<code>theme-provider.tsx</code>、<code>mode-toggle.tsx</code> 保留。
- <code>src/components/assistant-ui/elements</code> 和 <code>src/components/ui</code> 保留并继续按来源隔离。
- 由 Next.js、assistant-ui 或 shadcn 官方文档、template、CLI、registry 明确给出的文件，最终必须保留官方目录、文件名、扩展名与大小写；不得为了适配 OpenDesign 的分类体系而改名或复制一份别名文件。若当前 shadcn CLI 在使用官方根级 alias 时把 assistant-ui registry 文件物化到错误的 `src/components` 根部，只允许将 CLI 已生成的文件机械移动到 registry 声明的 `src/components/assistant-ui/elements` 目录，禁止修改内容、手工重写 import 或保留第二份副本。当前 registry 主线的 `tool-fallback.aui.tsx` 还引用了已发布 `@assistant-ui/react@0.15.17` 尚未提供的 approval API；在官方依赖版本同步前，应保留当前发布包契约下的既有官方文件，不得自行拼接未发布 API。
- 右侧产物区域本阶段只有标题区和内容占位，不实现产物业务。
- 主题明确支持 Light、Dark 和 System，按 shadcn/ui 的 Next.js 官方方案使用 <code>next-themes</code>。
- 静态资源使用 Next.js 官方项目根目录 <code>apps/desktop/public/</code>；不使用 <code>src/public/</code>。
- unit/component test 统一按 owner 就近放入 <code>__tests__/</code>；跨多个 owner 的 Playwright E2E 继续集中在 <code>tests/e2e/</code>。
- 目标状态删除 <code>apps/desktop/docs/frontend-target-architecture.md</code>；它不再作为长期事实文档，获批 spec 指导迁移，实施成立后由当前架构与工程规范文档承接事实。
- 继续使用 <code>output: "export"</code>，由 Tauri 加载 <code>out/</code>；不引入 Next Node Server。
- 代码、配置、测试与文档属于同一次迁移；任何仍把旧 Vite-era <code>app → features → shared</code>、private folders、AppShell 或 Workbench 当作当前指导的 OpenDesign 文档，都会使迁移处于未完成状态。

## 2. 设计目标

### 2.1 产品目标

应用全局外层长期存在：

- Desktop Title Bar；
- Primary Sidebar；
- 当前 route 的内容视口。

对话标题和产物标题属于 <code>(chat)</code>，不属于全局 Desktop 外壳。

Primary Sidebar 的选择通过 App Router 导航决定右侧内容。当前规格只定义已经存在的聊天根界面，不因为举例而新增 Settings、Plugins、Scheduled Tasks 或其他页面。

聊天根界面包含两个并列区域：

- 对话区域：标题、assistant-ui Thread 和输入区；
- 产物区域：标题和内容占位。

这两个区域共同构成 <code>(chat)/layout.tsx</code>，不是两个互相跳转的独立页面。

### 2.2 工程目标

- 用 Next.js 文件约定表达 route、嵌套 UI 和并列 slot。
- 让 <code>app</code> 保持 routing-only，并在 <code>src</code> source root 通过 <code>components</code>、<code>hooks</code>、<code>lib</code> 清晰组织应用代码。
- 在 <code>components</code> 内按用途与来源区分全局 App、Conversation、Artifact、assistant-ui Elements、shadcn/ui 和官方集成入口。
- 优先复用 Next.js、shadcn/ui 和 assistant-ui 官方能力。
- 每个保留的自有抽象都必须对应无法由上述框架直接承担的真实边界。
- 当前 source、configuration 和 tests 的能力迁移必须可追踪，不能借目录重构悄悄丢失。
- 所有 OpenDesign 维护的当前文档和 instruction 必须切换到同一套 Next.js App Router 术语、路径与事实，不允许新代码与旧指导长期并存。

## 3. 非目标

本规格不定义或实施：

- Settings、Plugins、Scheduled Tasks、Pull Requests 等示例页面；
- 多会话列表、会话持久化或动态会话 URL；
- 产物业务内容、产物数据模型或产物路由；
- Server Actions、Route Handlers、Proxy、ISR 或需要 Next Server 的能力；
- Agent Server、Tauri Core 或 MCP Provider 的职责迁移；为清除失效 Desktop/Workbench 术语而进行的 test fixture、launcher 和文档引用重命名不改变这一边界；
- 新的通用 panel framework、session framework、provider registry 或全局状态系统；
- 视觉稿重做。

这些能力未来只有在真实需求出现时，才使用新的 route segment、Route Group、Parallel Route 或局部组件扩展。

## 4. 官方能力与 OpenDesign 的对应关系

| 产品概念 | Next.js / 官方能力 | 本项目落点 |
| --- | --- | --- |
| 全应用 HTML、Body、全局 CSS、metadata、主题、Desktop 外壳 | Root Layout | <code>src/app/layout.tsx</code> |
| 不影响 URL 的聊天产品分组 | Route Group | <code>src/app/(chat)/</code> |
| 聊天整体左右布局 | Nested Layout + Parallel Routes | <code>src/app/(chat)/layout.tsx</code> |
| 默认主内容 | 隐式 <code>children</code> slot | <code>(conversation)/page.tsx</code> |
| 右侧产物内容 | Named slot | <code>@artifact/page.tsx</code> |
| 对话标题与内容边界 | Nested Layout | <code>(conversation)/layout.tsx</code> |
| 产物标题与内容边界 | Slot 内 Nested Layout | <code>@artifact/layout.tsx</code> |
| 全局 Desktop 产品组件 | outside-app component folder | <code>src/components/app</code> |
| Conversation 产品组件 | outside-app component folder | <code>src/components/chat/conversation</code> |
| Artifact 产品组件 | outside-app component folder | <code>src/components/chat/artifact</code> |
| 聊天 UI 与 runtime provider | assistant-ui 官方组合 | <code>src/components/MyAssistant.tsx</code> |
| Sidebar | shadcn/ui Sidebar | <code>src/components/ui/sidebar.tsx</code>，由 <code>components/app/primary-sidebar.tsx</code> 组合 |
| 左右拖动调整 | shadcn/ui Resizable | 在 <code>(chat)/layout.tsx</code> 直接组合 |
| Light / Dark / System | shadcn/ui Dark Mode + <code>next-themes</code> | <code>components/theme-provider.tsx</code>、<code>mode-toggle.tsx</code> |
| 静态文件 | Next.js <code>public</code> convention | <code>apps/desktop/public/</code> |

依据：

- [Next.js Store project files outside of app](https://nextjs.org/docs/app/getting-started/project-structure#store-project-files-outside-of-app)
- [Next.js Colocation](https://nextjs.org/docs/app/getting-started/project-structure#colocation)
- [Next.js Layouts and Pages](https://nextjs.org/docs/app/getting-started/layouts-and-pages)
- [Next.js Route Groups](https://nextjs.org/docs/app/api-reference/file-conventions/route-groups)
- [Next.js Parallel Routes](https://nextjs.org/docs/app/api-reference/file-conventions/parallel-routes)
- [Next.js Static Exports](https://nextjs.org/docs/app/guides/static-exports)
- [Next.js Public Folder](https://nextjs.org/docs/app/api-reference/file-conventions/public-folder)
- [Next.js CSS](https://nextjs.org/docs/app/getting-started/css)
- [assistant-ui Installation](https://www.assistant-ui.com/docs/installation)
- [assistant-ui File Attachments](https://www.assistant-ui.com/docs/guides/attachments)
- [assistant-ui LangGraph Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)
- [shadcn/ui Theming](https://ui.shadcn.com/docs/theming)
- [shadcn/ui Dark Mode for Next.js](https://ui.shadcn.com/docs/dark-mode/next)
- [shadcn/ui Components](https://ui.shadcn.com/docs/components)
- [shadcn/ui Sidebar](https://ui.shadcn.com/docs/components/sidebar)
- [shadcn/ui Resizable](https://ui.shadcn.com/docs/components/resizable)
- [Vercel Chatbot components reference](https://github.com/vercel/chatbot/tree/main/components)

Vercel Chatbot 当前把 <code>app</code> 与 <code>components</code> 分开，并在 <code>components</code> 下按来源/职责使用 <code>ai-elements</code>、<code>chat</code>、<code>ui</code> 和根级 <code>theme-provider.tsx</code>。OpenDesign 采用同一种外部分层思路，但保留自己的官方来源名称 <code>assistant-ui/elements</code>，并保留 assistant-ui 指定的根级 <code>MyAssistant.tsx</code>。Vercel Chatbot 的数据库、认证、Server Actions、API Route 和服务端部署方案不进入本项目，因为 Desktop 当前是 Tauri static export。

## 5. Layout 与 Route 模型

### 5.1 组合关系

~~~text
src/app/layout.tsx                         Root Layout，唯一的 html/body
└── ThemeProvider                         next-themes 官方包装
    └── Desktop frame
        ├── TitleBar                       components/app/title-bar.tsx
        │   ├── ModeToggle                 components/mode-toggle.tsx
        │   └── WindowControls
        └── SidebarProvider
            ├── PrimarySidebar             components/app/primary-sidebar.tsx
            └── route viewport
                └── src/app/(chat)/layout.tsx
                    └── Resizable content
                        ├── children
                        │   └── (conversation)/layout.tsx
                        │       ├── ConversationHeader
                        │       │   components/chat/conversation/
                        │       └── (conversation)/page.tsx
                        │           └── MyAssistant
                        └── artifact
                            └── @artifact/layout.tsx
                                ├── ArtifactHeader
                                │   components/chat/artifact/
                                └── @artifact/page.tsx
                                    └── ArtifactEmpty
~~~

这里没有名为 Workbench 或 AppShell 的总组件。Root Layout 直接组合全局 Desktop 外壳；<code>(chat)/layout.tsx</code> 只表达 Conversation 与 Artifact 的并列关系。全局叶子组件来自 <code>components/app</code>，两个 Chat 子区域的产品组件分别来自 <code>components/chat/conversation</code> 与 <code>components/chat/artifact</code>。

### 5.2 URL 结果

以下目录名均不进入 URL：

- <code>(chat)</code>；
- <code>(conversation)</code>；
- <code>@artifact</code>。

当前唯一页面 URL 仍然是 <code>/</code>：

~~~text
/  =  (chat) layout
      + conversation children slot
      + artifact named slot
~~~

### 5.3 为什么没有三个 page.tsx

目标结构中：

- 不保留 <code>src/app/page.tsx</code>；
- 不创建 <code>src/app/(chat)/page.tsx</code>；
- 普通 <code>children</code> slot 的根页面是 <code>src/app/(chat)/(conversation)/page.tsx</code>；
- 右侧 named slot 的根页面是 <code>src/app/(chat)/@artifact/page.tsx</code>。

如果同时保留前三个位置的多个普通 <code>page.tsx</code>，它们都会尝试解析为 <code>/</code>，会造成冲突。<code>(chat)/layout.tsx</code> 已经负责“两个区域合在一起”的总布局，因此不需要再创建一个总页面。

### 5.4 为什么使用 Parallel Route

<code>children</code> 是默认 slot，<code>@artifact</code> 是 named slot。二者由同一个 <code>(chat)/layout.tsx</code> 同时接收并组合，符合“对话和产物是同一页面的两个并列区域”这一产品语义。

当前只有一个静态根页面，且两个 slot 没有独立导航状态，所以不创建 <code>default.tsx</code>。未来只有出现刷新时可能无法匹配某个 slot 的真实独立子路由，才按 Parallel Routes 官方规则补充 <code>default.tsx</code>。

## 6. 完整目标项目结构

下面是本次结构迁移完成后，<code>apps/desktop</code> 的目标树。Frontend 目标文件逐项列出；<code>src-tauri</code> 属于另一责任边界，本次保持目录与文件不变，但仍列出其现有结构，避免把“未展示”误解为“要删除”。

~~~text
apps/desktop/
├── .storybook/
│   ├── main.ts
│   └── preview.ts
├── docs/
│   ├── README.md
│   ├── architecture.md
│   ├── design-system.md
│   ├── frontend-engineering.md
│   └── tauri-engineering.md
├── public/                                      # 必须存在；真实静态资源放在这里
├── src/
│   ├── AGENTS.md
│   ├── app/
│   │   ├── globals.css                         # Root Layout 全局样式；shadcn 当前 CSS 入口
│   │   ├── layout.tsx                          # 唯一 Root Layout；document/theme + 全局 Desktop 外壳
│   │   ├── __tests__/
│   │   │   └── layout.test.tsx
│   │   └── (chat)/
│   │       ├── layout.tsx                      # Chat 外壳；组合 children 与 artifact
│   │       ├── __tests__/
│   │       │   └── layout.test.tsx
│   │       ├── (conversation)/
│   │       │   ├── layout.tsx                  # 对话标题与对话内容边界
│   │       │   ├── page.tsx                    # / 的普通页面
│   │       │   └── __tests__/
│   │       │       ├── layout.test.tsx
│   │       │       └── page.test.tsx
│   │       └── @artifact/
│   │           ├── layout.tsx                  # 产物标题与内容框边界
│   │           ├── page.tsx                    # 当前只渲染官方 Empty 占位
│   │           └── __tests__/
│   │               ├── layout.test.tsx
│   │               └── page.test.tsx
│   ├── components/
│   │   ├── MyAssistant.tsx                     # assistant-ui LangChain 官方路径与名称
│   │   ├── theme-provider.tsx                  # shadcn Next.js 官方路径与名称
│   │   ├── mode-toggle.tsx                     # shadcn Next.js 官方示例名称；Light / Dark / System
│   │   ├── __tests__/
│   │   │   ├── MyAssistant.test.tsx
│   │   │   ├── theme-provider.test.tsx
│   │   │   └── mode-toggle.test.tsx
│   │   ├── assistant-ui/                       # assistant-ui registry 官方目录名
│   │   │   └── elements/                       # 官方 Elements 目录；子文件不得改名或搬移
│   │   │       ├── attachment.aui.tsx
│   │   │       ├── file.tsx
│   │   │       ├── follow-up-suggestions.aui.tsx
│   │   │       ├── image.tsx
│   │   │       ├── markdown-text.tsx
│   │   │       ├── reasoning.aui.tsx
│   │   │       ├── reasoning.tsx
│   │   │       ├── thread.aui.tsx
│   │   │       ├── tool-fallback.aui.tsx
│   │   │       ├── tool-group.aui.tsx
│   │   │       └── tooltip-icon-button.tsx
│   │   ├── app/                                # 全局 OpenDesign 组合组件
│   │   │   ├── title-bar.tsx
│   │   │   ├── window-controls.ts
│   │   │   ├── primary-sidebar.tsx
│   │   │   └── __tests__/
│   │   │       ├── title-bar.test.tsx
│   │   │       ├── window-controls.test.ts
│   │   │       └── primary-sidebar.test.tsx
│   │   ├── chat/                               # 只收纳 Conversation 与 Artifact 产品组件
│   │   │   ├── conversation/
│   │   │   │   ├── conversation-header.tsx
│   │   │   │   └── __tests__/
│   │   │   │       └── conversation-header.test.tsx
│   │   │   └── artifact/
│   │   │       ├── artifact-header.tsx
│   │   │       ├── artifact-empty.tsx
│   │   │       └── __tests__/
│   │   │           ├── artifact-header.test.tsx
│   │   │           └── artifact-empty.test.tsx
│   │   └── ui/                                 # shadcn CLI 官方 alias 目标；文件名以 registry 为准
│   │       ├── alert.tsx                       # Agent Server 启动失败/重试展示
│   │       ├── avatar.tsx
│   │       ├── button.tsx
│   │       ├── collapsible.tsx
│   │       ├── dialog.tsx
│   │       ├── dropdown-menu.tsx               # 官方 ModeToggle 依赖
│   │       ├── empty.tsx                       # 产物空状态
│   │       ├── input.tsx                       # Sidebar 官方依赖
│   │       ├── resizable.tsx                   # (chat) 布局直接使用
│   │       ├── separator.tsx                   # Sidebar 官方依赖
│   │       ├── sheet.tsx                       # Sidebar 移动形态依赖
│   │       ├── sidebar.tsx                     # shadcn Sidebar 官方生成源码
│   │       ├── skeleton.tsx
│   │       ├── spinner.tsx                     # Agent Server 启动/等待展示
│   │       └── tooltip.tsx
│   ├── hooks/
│   │   ├── use-attachment-src.ts               # assistant-ui 官方 dependency；不得改名或搬移
│   │   ├── use-copy-to-clipboard.ts            # assistant-ui 官方 dependency；不得改名或搬移
│   │   ├── use-mobile.ts                       # shadcn Sidebar 官方 dependency；不得改名或搬移
│   │   ├── use-agent-server-lifecycle.ts
│   │   └── __tests__/
│   │       └── use-agent-server-lifecycle.test.tsx
│   ├── lib/
│   │   ├── agent-server/
│   │   │   ├── agent-server-lifecycle.ts
│   │   │   ├── e2e-agent-server-lifecycle.ts
│   │   │   └── __tests__/
│   │   │       ├── agent-server-lifecycle.test.ts
│   │   │       └── e2e-agent-server-lifecycle.test.ts
│   │   ├── range.ts
│   │   └── utils.ts
│   └── stories/
│       └── chat-layout.stories.tsx
├── src-tauri/                                  # 本规格不改变此边界
│   ├── .env.example
│   ├── AGENTS.md
│   ├── build.rs
│   ├── Cargo.lock
│   ├── Cargo.toml
│   ├── tauri.conf.json
│   ├── capabilities/
│   │   └── default.json
│   ├── gen/
│   │   └── schemas/
│   │       ├── acl-manifests.json
│   │       ├── capabilities.json
│   │       ├── desktop-schema.json
│   │       └── windows-schema.json
│   ├── icons/
│   │   └── icon.ico
│   ├── src/
│   │   ├── main.rs
│   │   ├── lib.rs
│   │   ├── commands/
│   │   │   ├── mod.rs
│   │   │   ├── agent_server.rs
│   │   │   └── mcp_servers.rs
│   │   ├── domain/
│   │   │   ├── mod.rs
│   │   │   ├── agent_server.rs
│   │   │   ├── mcp_server.rs
│   │   │   ├── permission_policy.rs
│   │   │   ├── plugin_catalog.rs
│   │   │   └── tool_manifest.rs
│   │   ├── infrastructure/
│   │   │   ├── mod.rs
│   │   │   └── agent_server_launcher_config.rs
│   │   └── services/
│   │       ├── mod.rs
│   │       ├── agent_mcp_config.rs
│   │       ├── agent_server_lifecycle.rs
│   │       ├── connector_instance_registry.rs
│   │       ├── health_check.rs
│   │       ├── mcp_server_logs.rs
│   │       ├── mcp_server_runtime_registry.rs
│   │       ├── mcp_server_runtime.rs
│   │       ├── mcp_tool_visibility.rs
│   │       ├── plugin_catalog.rs
│   │       ├── port_allocator.rs
│   │       ├── process_supervisor.rs
│   │       ├── process_tree.rs
│   │       ├── rfem_runtime.rs
│   │       └── secret_store.rs
│   └── tests/
│       ├── agent_server_command_tests.rs
│       ├── agent_server_config_tests.rs
│       ├── agent_server_lifecycle_tests.rs
│       ├── connector_control_plane_tests.rs
│       ├── legacy_desktop_surface_removed_tests.rs
│       ├── mcp_command_tests.rs
│       ├── mcp_server_logs_tests.rs
│       ├── mcp_server_runtime_tests.rs
│       ├── mcp_tool_visibility_tests.rs
│       ├── plugin_catalog_tests.rs
│       └── rfem_runtime_tests.rs
├── tests/
│   └── e2e/                                    # 跨 route/runtime 的 Playwright 测试
│       └── chat.spec.ts
├── .prettierignore
├── AGENTS.md
├── components.json
├── eslint.config.js
├── jest.config.ts
├── jest.setup.ts
├── next.config.mjs
├── package.json
├── playwright.config.ts
├── pnpm-lock.yaml
├── pnpm-workspace.yaml
├── postcss.config.mjs
├── prettier.config.json
├── README.md
└── tsconfig.json
~~~

生成物不属于目标 source tree：

- <code>.next/</code>；
- <code>out/</code>；
- <code>storybook-static/</code>；
- <code>test-results/</code>；
- <code>tsconfig.tsbuildinfo</code>；
- <code>next-env.d.ts</code>。

<code>next-env.d.ts</code> 由 Next.js 生成，目标状态是不再跟踪，并在仓库 <code>.gitignore</code> 中明确忽略。

<code>public/</code> 与这些生成目录不同：它是必须存在的真实 source 目录。当前规格不预设 <code>images/</code>、<code>icons/</code> 等人为分类；真实资源进入时再按资源语义建立子目录，不放占位文件冒充资源。

## 7. 各层职责

### 7.1 Root Layout

<code>src/app/layout.tsx</code> 负责：

- 唯一的 <code>html</code> 与 <code>body</code>；
- 导入 <code>globals.css</code>；
- Next.js metadata；
- <code>ThemeProvider</code>；
- 全局 Desktop Title Bar；
- shadcn <code>SidebarProvider</code>、Primary Sidebar 和 route viewport。

Root Layout 直接完成全局组合，不再创建 <code>app-shell.tsx</code> 或 <code>desktop-client-root.tsx</code> 作为第二层总壳。Title Bar 和 Primary Sidebar 分别从 <code>components/app/title-bar.tsx</code> 与 <code>components/app/primary-sidebar.tsx</code> 导入；Root Layout 不重写它们的 UI primitives。

仅必须访问浏览器或 Tauri API 的叶子组件声明 <code>"use client"</code>。Root Layout 本身保持 Server Component。

### 7.2 Title Bar

<code>components/app/title-bar.tsx</code> 是全局产品组件：

- 它组合标题内容、<code>ModeToggle</code> 和窗口控制；
- <code>components/app/window-controls.ts</code> 只封装窄、typed 的 Tauri window command；
- Theme 切换器位于窗口控制之前，不创建 Settings 页面。

它由 Root Layout 使用，但根据已选择的 outside-<code>app</code> 策略保存在 <code>src/components/app</code>，不会成为 route segment。Button、DropdownMenu、Tooltip 等样式与交互 primitives 优先来自 shadcn。

### 7.3 Primary Sidebar

<code>components/app/primary-sidebar.tsx</code> 组合 shadcn 官方 Sidebar primitives，包括 <code>Sidebar</code>、<code>SidebarHeader</code>、<code>SidebarContent</code>、<code>SidebarFooter</code>、<code>SidebarMenu</code> 与 <code>SidebarTrigger</code>；Root Layout 使用同一官方模块的 <code>SidebarProvider</code> 与 <code>SidebarInset</code> 形成全局内容视口。折叠、移动端 Sheet 和 keyboard shortcut 等行为优先来自生成的 <code>components/ui/sidebar.tsx</code>，不再自建 Sidebar context、独立 <code>sidebar-header.tsx</code> 或全局 store。

Sidebar 中当前没有真实 route 的示例入口不会为了演示而创建。未来入口必须先有产品 route，再添加导航。

全局组件遵循“shadcn primitive + OpenDesign composition”：

- Sidebar 直接采用 shadcn Sidebar；
- 操作按钮采用 Button；
- 菜单采用 DropdownMenu、Menubar 或 NavigationMenu 中符合真实交互语义的一种；
- 分隔使用 Separator，提示使用 Tooltip，弹层使用 Dialog/Sheet；
- <code>components/app</code> 只提供 OpenDesign 的内容、组合、Tauri window 行为和产品语义，不复制上述 primitive 的样式、状态机或 accessibility behavior；
- shadcn 没有 Desktop window Title Bar 这一完整产品组件，因此 Title Bar 容器仍是 OpenDesign composition，但其中已有的 controls 必须来自 shadcn。

### 7.4 Chat Layout

<code>(chat)/layout.tsx</code> 只负责 Chat 两个区域的并列组合：

- shadcn <code>ResizablePanelGroup</code>、<code>ResizablePanel</code> 和 <code>ResizableHandle</code>；
- <code>children</code> 与 <code>artifact</code>。

这些组合直接写在官方 <code>layout.tsx</code> 中，不再额外创建 <code>chat-panels.tsx</code> 或 <code>chat-layout.tsx</code> 总组件。

它不创建以下中间层：

- <code>chat-panels.tsx</code>；
- <code>chat-panels-context.tsx</code>；
- <code>chat-panels-responsive-state.ts</code>；
- 任何通用 panel registry。

保留的本阶段行为只有可访问的左右拖动调整。旧结构中的关闭/重新打开、宽度记忆和 compact overlay 不在本次最小目标中；它们不会被描述为已实现。未来若产品确认仍需要，应在真实需求下直接组合 shadcn primitives，并单独评审状态归属，而不是恢复通用 <code>chat-panels</code> 框架。

### 7.5 Conversation Layout 与 Page

<code>(conversation)/layout.tsx</code> 负责对话区域的静态结构。它组合 <code>components/chat/conversation/conversation-header.tsx</code> 与 <code>children</code>，不建立 <code>chat-session</code> 概念。

<code>(conversation)/page.tsx</code> 是当前根页面。它：

1. 通过 <code>@/hooks/use-agent-server-lifecycle</code> 获取 Tauri 管理的 Agent Server readiness；
2. 在 booting、starting、waiting 和 failed 阶段直接使用 shadcn Alert、Spinner、Button 等 primitives；
3. ready 后直接渲染 <code>&lt;MyAssistant /&gt;</code>。

### 7.6 MyAssistant

<code>src/components/MyAssistant.tsx</code> 遵循 assistant-ui 官方 LangGraph runtime 组合：

~~~text
useStreamRuntime
└── AssistantRuntimeProvider
    └── Thread
~~~

它拥有 assistant-ui runtime 到 assistant-ui Thread 的连接，不拥有 Tauri process lifecycle。Thread 内的消息、composer、tool presentation、run 状态和 runtime error presentation 优先使用 assistant-ui 官方生成组件，不重复实现。

### 7.7 Agent Server outside-app boundary

assistant-ui 能管理已经获得 endpoint 后的 chat runtime，但不能替代 Tauri 启动本地 Agent Server、验证 IPC payload 和等待 readiness 的平台职责。因此保留一个窄边界，但按所选策略放在 <code>app</code> 外，而不保留通用 Provider/Context 层：

| 文件 | 唯一职责 |
| --- | --- |
| <code>src/lib/agent-server/agent-server-lifecycle.ts</code> | 定义并验证 Desktop Frontend 可见的 lifecycle snapshot；调用窄的 Tauri IPC；不渲染 UI，不创建 assistant runtime |
| <code>src/lib/agent-server/e2e-agent-server-lifecycle.ts</code> | 只为显式启用且通过 loopback URL 校验的浏览器 E2E 提供测试替身；不进入普通产品路径 |
| <code>src/hooks/use-agent-server-lifecycle.ts</code> | 在 conversation page 内订阅、启动、等待、失败和重试；返回可判别状态，不提供 React Context |

不再使用 <code>control-plane</code> 命名，因为这里没有一个跨系统控制平面；实际职责只是 Desktop Frontend 到 Tauri lifecycle command/event 的窄适配。

### 7.8 Artifact Slot

<code>@artifact/layout.tsx</code> 组合 <code>components/chat/artifact/artifact-header.tsx</code> 与 slot 内容；<code>@artifact/page.tsx</code> 渲染 <code>components/chat/artifact/artifact-empty.tsx</code>，后者直接组合 shadcn Empty。

本阶段不创建 <code>artifact-pane.tsx</code>、<code>artifact-viewport.tsx</code> 或自有 Artifact framework。当真实产物类型出现后，在 <code>components/chat/artifact</code> 下按真实产品组件扩展，route special files 仍只负责 layout/page 组合。

## 8. Outside-app source 边界

本项目选择 Store project files outside of <code>app</code> 后，<code>src</code> 下各目录采用以下固定边界：

| 目录 | 允许内容 | 不允许内容 |
| --- | --- | --- |
| <code>src/app</code> | Next.js special routing files、Route Groups、Parallel Route slots、Root Layout 导入的 <code>globals.css</code>，以及每个 route owner 的 <code>__tests__/</code> | 普通产品 component、hook、state、story、通用 utility |
| <code>src/components</code> 根 | 官方集成要求的 <code>MyAssistant.tsx</code>、<code>theme-provider.tsx</code>、<code>mode-toggle.tsx</code> 及根级 <code>__tests__/</code> | 无来源归属的组件堆积 |
| <code>src/components/assistant-ui</code> | 通过 assistant-ui 官方 registry 与当前官方 CLI 生成、再由项目定制的 Elements | OpenDesign 产品 shell、shadcn primitive |
| <code>src/components/app</code> | Title Bar、Primary Sidebar 等全局 OpenDesign 组合组件及本目录 <code>__tests__/</code> | 重复实现 shadcn primitive、Chat 区域组件 |
| <code>src/components/chat/conversation</code> | Conversation layout/page 使用的 OpenDesign 产品组件及本目录 <code>__tests__/</code> | 全局 Desktop 外壳、Artifact 组件 |
| <code>src/components/chat/artifact</code> | Artifact layout/page 使用的 OpenDesign 产品组件及本目录 <code>__tests__/</code> | 全局 Desktop 外壳、Conversation 组件 |
| <code>src/components/ui</code> | shadcn CLI 生成的 primitives | 页面、产品状态、业务流程 |
| <code>src/hooks</code> | assistant-ui/shadcn hooks、页面消费的 React integration hooks 及本目录 <code>__tests__/</code> | 可独立测试的 Tauri IPC parser/client、UI component |
| <code>src/lib</code> | 无 UI 的 utility、typed Tauri integration、runtime validation 及各 owner 的 <code>__tests__/</code> | React component、页面或 assistant-ui presentation |
| <code>src/stories</code> | 跨多个 route special file 才能展示的页面级 Storybook composition | 生产 route implementation |

### 8.1 官方路径与名称 contract

本项目使用 Next.js 的 <code>src</code> source folder。因此，官方文档中相对于 project root 展示的 <code>components/...</code>、<code>hooks/...</code> 和 <code>lib/...</code>，在 Desktop 中分别对应 <code>apps/desktop/src/components/...</code>、<code>apps/desktop/src/hooks/...</code> 和 <code>apps/desktop/src/lib/...</code>。这只是 Next.js 官方 <code>src</code> 形式下的根目录换算，不是 OpenDesign 自定义搬家。

当前规格明确锁定以下官方落点：

| 官方来源 | 必须使用的 Desktop 路径 |
| --- | --- |
| assistant-ui LangChain React Runtime 示例入口 | <code>apps/desktop/src/components/MyAssistant.tsx</code> |
| assistant-ui registry Elements | <code>apps/desktop/src/components/assistant-ui/elements/&lt;registry-file-name&gt;</code> |
| assistant-ui Attachment dependency | <code>apps/desktop/src/hooks/use-attachment-src.ts</code> |
| assistant-ui Markdown copy dependency | <code>apps/desktop/src/hooks/use-copy-to-clipboard.ts</code> |
| shadcn Next.js ThemeProvider | <code>apps/desktop/src/components/theme-provider.tsx</code> |
| shadcn Next.js ModeToggle 示例 | <code>apps/desktop/src/components/mode-toggle.tsx</code> |
| shadcn CLI primitives | <code>apps/desktop/src/components/ui/&lt;registry-file-name&gt;</code> |
| shadcn Sidebar mobile dependency | <code>apps/desktop/src/hooks/use-mobile.ts</code> |

以下规则是硬约束：

1. 官方文件的位置、basename、扩展名和大小写，以实施时的当前官方文档、template、CLI 或 registry 输出为准。
2. 不得把 <code>use-attachment-src.ts</code> 或 <code>use-copy-to-clipboard.ts</code> 移入 <code>components/chat</code>、<code>components/assistant-ui</code> 或自建 <code>lib</code>；它们就是 assistant-ui 官方放在 <code>hooks</code> 下的 dependency。
3. 不得把 shadcn primitives 移出 <code>components/ui</code>，也不得把 assistant-ui Elements 改造成 OpenDesign 自定义目录名。
4. OpenDesign 自有的 <code>components/app</code>、<code>components/chat/conversation</code> 与 <code>components/chat/artifact</code> 通过 import 使用官方文件；不得复制官方源码到自有目录形成第二份 owner。
5. 若实施时的当前官方 registry 文件路径、basename、扩展名或内容与本规格记录的快照发生变化，先暂停迁移并更新 spec/plan，再采用新的官方输出；不得静默强制旧路径，也不得自行发明兼容别名。
6. 当前 `shadcn@latest` CLI（4.19.1）在 `components: "@/components"` 下会将 assistant-ui style-aware registry 的 `components/assistant-ui/elements/*` 展平到 `src/components/*`，而 `shadcn view` 仍声明嵌套官方路径。实施时必须保留根级 alias，并在 CLI 完成后仅做一次性、无内容改动的机械路径归位；随后检查官方 import，确认没有重复的 <code>assistant-ui/elements</code> 路径或错误 alias。该检查只验证官方输出，不建立自研 registry、hash ledger 或 provenance system。

所以：

- 有 <code>ThemeProvider</code> 组件，但没有泛化的 <code>providers/</code> 目录；
- 有 assistant-ui 官方 <code>AssistantRuntimeProvider</code>，但不再自建 <code>AssistantRuntimeProvider</code> 包装层；
- <code>MyAssistant.tsx</code>、<code>theme-provider.tsx</code> 和 <code>mode-toggle.tsx</code> 保持在 <code>components</code> 根级；
- assistant-ui Elements 保持在 <code>components/assistant-ui/elements</code>；
- shadcn primitives 保持在 <code>components/ui</code>；
- 全局 Title Bar、Primary Sidebar 等组合组件进入 <code>components/app</code>，并优先组合 shadcn 已有组件；
- Conversation 产品组件进入 <code>components/chat/conversation</code>；
- Artifact 产品组件进入 <code>components/chat/artifact</code>；
- <code>components/chat</code> 不是“所有被 <code>(chat)</code> Route Group 使用的组件”目录；它只聚合上述两个聊天内容区域，全局 Desktop 外壳始终归 <code>components/app</code>；
- unit/component test 不与 source 平铺，统一进入最近 owner 的 <code>__tests__/</code>；App Router special file 的测试也留在对应 route segment 内；
- <code>tests/e2e</code> 只保留跨 route、Tauri 与 Agent Server boundary 的 Playwright 测试，因为它们不属于单一 source owner；
- 文件所在目录和 import alias 都不能把一种来源伪装成另一种来源。

<code>__tests__</code> 是本项目唯一允许用于组织测试的下划线前缀目录。它不承载 runtime application code，也不恢复 <code>_bootstrap</code>、<code>_providers</code>、<code>_shell</code>、<code>_workbench</code> 或泛化 <code>_private</code> 结构。

## 9. 主题规范

### 9.1 官方实现

新增直接依赖 <code>next-themes</code>，按 shadcn Next.js Dark Mode 指导建立：

- <code>src/components/theme-provider.tsx</code>；
- <code>src/components/mode-toggle.tsx</code>；
- shadcn 官方 <code>dropdown-menu</code>；
- Root Layout 中的 ThemeProvider 包装。

Root Layout 的目标属性：

~~~tsx
<html lang="zh-CN" suppressHydrationWarning>
  <body>
    <ThemeProvider
      attribute="class"
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
    >
      <TitleBar />
      <SidebarProvider>
        <PrimarySidebar />
        <SidebarInset>{children}</SidebarInset>
      </SidebarProvider>
    </ThemeProvider>
  </body>
</html>
~~~

这段代码只定义目标 contract；本规格轮次不写入应用代码。

### 9.2 主题状态

- 用户可显式选择 Light、Dark 或 System；
- 默认值为 System；
- 持久化、跨刷新恢复和系统主题同步由 <code>next-themes</code> 负责；
- 不再使用 Zustand 保存主题；
- 不再保留 <code>stores/theme-store.ts</code> 或 <code>types/theme.ts</code>；
- <code>globals.css</code> 继续使用 shadcn semantic CSS variables，以 <code>:root</code> 和 <code>.dark</code> 定义主题 token；
- 组件禁止直接维护第二套主题布尔状态。

## 10. 静态资源规范

必须创建并长期保留：

~~~text
apps/desktop/public/
~~~

规则：

- 它与 <code>src/</code>、<code>next.config.mjs</code> 和 <code>package.json</code> 同级；
- 不创建 <code>apps/desktop/src/public/</code>；
- 文件通过根 URL 引用，例如 <code>public/brand/logo.svg</code> 对应 <code>/brand/logo.svg</code>；
- 文件名冲突、缓存和资源更新遵循 Next.js Public Folder 官方限制；
- 因为用户将提供真实静态资源，实施时创建真实目录，不依赖空目录占位文件作为长期状态；
- <code>output: "export"</code> 后资源随 <code>out/</code> 一起供 Tauri 加载。

## 11. 当前文件到目标归属

| 当前路径或概念 | 目标归属 | 处理 |
| --- | --- | --- |
| <code>src/app/layout.tsx</code> | <code>src/app/layout.tsx</code> | 保留文件约定，负责全局 document、CSS、metadata、ThemeProvider 与 Desktop 外壳组合 |
| <code>src/app/page.tsx</code> | <code>src/app/(chat)/(conversation)/page.tsx</code> | 移动根页面 ownership；原位置删除 |
| <code>app/_shell/app-shell.tsx</code> | <code>app/layout.tsx</code> | 由唯一 Root Layout 直接组合全局组件后删除中间壳 |
| <code>app/_shell/title-bar.tsx</code> | <code>components/app/title-bar.tsx</code> | 移出 <code>app</code>，归属全局应用组件并组合 shadcn primitives |
| <code>app/_shell/window-controls.ts</code> | <code>components/app/window-controls.ts</code> | 移出 <code>app</code>，与 Title Bar owner 共置 |
| <code>app/_shell/primary-sidebar/primary-sidebar.tsx</code> | <code>components/app/primary-sidebar.tsx</code> | 移出 <code>app</code> 并改用 shadcn Sidebar |
| <code>app/_shell/primary-sidebar/sidebar-header.tsx</code> | <code>components/app/primary-sidebar.tsx</code> + <code>components/ui/sidebar.tsx</code> | 产品内容并入 Primary Sidebar，并直接组合 shadcn <code>SidebarHeader</code>/<code>SidebarTrigger</code>；删除独立组件 |
| <code>app/_shell/global-overlays.tsx</code> | 无 | 当前只是结构占位，删除 |
| <code>app/_providers/app-providers.tsx</code> | 无 | Root Layout 直接组合必要的官方 provider |
| <code>app/_providers/theme-provider.tsx</code> | <code>components/theme-provider.tsx</code> | 用 shadcn + next-themes 官方实现替换 |
| <code>stores/theme-store.ts</code> | <code>next-themes</code> | 删除自研主题 store |
| <code>types/theme.ts</code> | <code>next-themes</code> 的主题值 | 删除重复类型 |
| <code>app/_bootstrap/agent-server-control-plane.ts</code> | <code>lib/agent-server/agent-server-lifecycle.ts</code> | 移出 <code>app</code>；保留 typed validation 与 Tauri IPC，改用真实职责命名 |
| <code>app/_bootstrap/e2e-agent-server-control-plane.ts</code> | <code>lib/agent-server/e2e-agent-server-lifecycle.ts</code> | 移出 <code>app</code>；保留受控 E2E seam |
| <code>app/_bootstrap/control-plane-selection.ts</code> | <code>lib/agent-server</code> 与 <code>hooks/use-agent-server-lifecycle.ts</code> | 合并到实际 owner，不保留单独 product layer |
| <code>app/_bootstrap/desktop-bootstrap-context.ts</code> | 无 | 删除 Context |
| <code>app/_bootstrap/desktop-bootstrap-provider.tsx</code> | <code>hooks/use-agent-server-lifecycle.ts</code> | 改为 outside-app hook |
| <code>app/_bootstrap/desktop-client-root.tsx</code> | <code>app/layout.tsx</code>、lifecycle hook 和 conversation page | 拆回实际 owner，删除总入口 |
| <code>app/_workbench/workbench-page.tsx</code> | <code>app/(chat)/layout.tsx</code> | 改用 Parallel Route + shadcn Resizable 直接组合 |
| <code>app/_workbench/workbench-header.tsx</code> | <code>components/chat/conversation/conversation-header.tsx</code> 与 <code>components/chat/artifact/artifact-header.tsx</code> | 拆成两个真实区域组件，不保留泛化 Workbench header |
| <code>app/_workbench/workbench-route.tsx</code> | <code>(conversation)/page.tsx</code> | 页面直接渲染 MyAssistant |
| <code>app/_workbench/workbench-responsive-state.ts</code> | 无 | 删除自研 panel 状态层 |
| <code>app/_workbench/workbench.stories.tsx</code> | <code>src/stories/chat-layout.stories.tsx</code> | 移出 <code>app</code> 并删除旧术语 |
| <code>features/chat/MyAssistant.tsx</code> | <code>components/MyAssistant.tsx</code> | 移到 assistant-ui 官方示例位置 |
| <code>hooks/use-attachment-src.ts</code> | <code>hooks/use-attachment-src.ts</code> | 保持 assistant-ui 官方 dependency 的原始路径、文件名与大小写，不迁入 Chat 或 Elements 目录 |
| <code>hooks/use-copy-to-clipboard.ts</code> | <code>hooks/use-copy-to-clipboard.ts</code> | 保持 assistant-ui 官方 dependency 的原始路径、文件名与大小写，不迁入 Chat 或 Elements 目录 |
| <code>features/artifacts/ui/artifact-pane.tsx</code> | <code>@artifact/layout.tsx</code> + <code>components/chat/artifact/artifact-header.tsx</code> | layout 负责组合，标题归 Artifact 产品组件 |
| <code>features/artifacts/ui/artifact-viewport.tsx</code> | <code>@artifact/page.tsx</code> + <code>components/chat/artifact/artifact-empty.tsx</code> | page 负责组合，空状态直接使用 shadcn Empty |
| 产品 component/hook/lib 的现有 <code>__tests__</code> | 各目标 owner 自己的 <code>__tests__/</code> | 保持就近原则；测试不与 source 文件平铺 |
| Root Layout/Page 与其他 App Router special file tests | 对应 <code>app</code> route segment 的 <code>__tests__/</code> | 与被测 special file 就近共置，不建立集中式 <code>tests/unit/app-router</code> |
| <code>tests/e2e/workbench-mvp.spec.ts</code> | <code>tests/e2e/chat.spec.ts</code> | 删除旧术语，验证真实根聊天界面 |
| <code>apps/backend/agent-server/tests/fixtures/start_workbench_e2e.ps1</code> | <code>apps/backend/agent-server/tests/fixtures/start_chat_e2e.ps1</code> | 只重命名 Desktop E2E launcher，并同步 <code>playwright.config.ts</code>；不改变 Agent Server owner |
| <code>apps/backend/agent-server/tests/fixtures/workbench.langgraph.json</code> | <code>apps/backend/agent-server/tests/fixtures/chat.langgraph.json</code> | 删除旧产品术语并同步 launcher/config reference |
| <code>apps/backend/agent-server/tests/fixtures/workbench_deterministic_agent.py</code> | <code>apps/backend/agent-server/tests/fixtures/deterministic_chat_agent.py</code> | 保留 deterministic fixture 行为，只更新真实用途名称与 import/config reference |
| <code>apps/backend/agent-server/tests/integration/test_workbench_persistence.py</code> | <code>apps/backend/agent-server/tests/integration/test_agent_server_persistence.py</code> | 测试实际证明 Agent Server thread/message persistence，与 Workbench UI 无关；同步两处文档引用 |
| <code>tests/test_langgraph_config.py::test_workbench_graph_uses_the_stable_agent_id</code> | <code>test_agent_graph_uses_the_stable_agent_id</code> | 删除与真实 owner 无关的 Workbench 名称，不改变 assertion |
| <code>src/features/</code> | 无 | 内容完成迁移后删除整个目录 |
| <code>apps/desktop/docs/frontend-target-architecture.md</code> | 无 | 实施阶段正式删除；不把旧的 Vite/Workbench 目标文档改名保留 |

## 12. 明确删除的过度抽象

以下名字和层级不属于目标设计：

- <code>chat-panels/</code>；
- <code>chat-panels.tsx</code>；
- <code>chat-panels-context.tsx</code>；
- <code>chat-panels-responsive-state.ts</code>；
- <code>chat-session/</code>；
- <code>chat-session.tsx</code>。

原因不是简单改名，而是对应职责已经由官方结构承担：

- 并列区域由 <code>(chat)/layout.tsx</code> + <code>@artifact</code> + 隐式 <code>children</code> 表达；
- 左右尺寸由 shadcn Resizable 直接表达；
- 对话 UI 由 <code>(conversation)/layout.tsx</code>、<code>page.tsx</code> 和 <code>MyAssistant</code> 表达；
- 不存在需要复用的自有 panel 或 session framework。

## 13. Static Export 约束

目标配置继续满足：

~~~text
next.config.mjs: output = "export"
Tauri frontendDist: ../out
~~~

因此本结构不得依赖：

- Server Actions；
- 运行时 Request 的 Route Handlers；
- Proxy；
- ISR；
- Intercepting Routes；
- 需要服务端计算且没有静态参数的 Dynamic Routes；
- 默认 Next.js Image Optimization server。

Route Group、嵌套 Layout、Parallel Route、Client Component、<code>next-themes</code>、assistant-ui browser runtime、shadcn source components 和 <code>public/</code> 静态资源本身可以用于 static export。任何未来 route 在进入 Desktop 前都必须再次检查 static export 支持边界。

## 14. 全仓文档、instruction 与配置迁移 contract

本规格不是单纯的代码目录设计。代码、configuration、test、长期文档、README、AGENTS instruction、文档导航和文档 checker 必须作为同一次迁移交付；只改代码而留下旧 Vite-era 指导，或只改文档而代码尚未成立，都不算完成。

本节中的文件清单是当前审计已经发现的基线，不是封闭 allowlist。实施期间发现的任何其他 OpenDesign 维护文件，只要描述 Desktop Frontend 的结构、路径、命令、route、layout、component ownership、theme、static asset、test 或 runtime integration，也自动进入本规格范围。

### 14.1 “所有冲突文档”的范围

必须审计并按最终实现同步以下全部表面：

- 仓库根与所有匹配作用域的 <code>AGENTS.md</code>；
- 仓库根、<code>docs/</code>、<code>apps/desktop/</code> 及其他模块中引用 Desktop Frontend 的 README 和维护型 Markdown；
- 当前架构、目标架构、status、setup、testing、troubleshooting、design system 与 module engineering guide；
- 文档地图、交叉链接、required-document 注册、文档 checker 及其 test fixture；
- source、test、Storybook、Playwright、script 和 configuration 中承担开发指导作用的名称、注释或 command；
- 实施过程中新增、重命名或删除文件造成的所有入站链接和路径示例。

“所有”不能通过只更新下面已知文件来满足。必须从受版本控制的 OpenDesign 文本文件全集出发完成终态扫描，并人工复核文档地图与 AGENTS instruction chain，即使某个文件没有命中旧关键词也要判断其是否受架构变化影响。

### 14.2 当前已确认的冲突基线

| 文件或范围 | 当前冲突 | 实施处理 |
| --- | --- | --- |
| <code>apps/desktop/AGENTS.md</code> | 指向旧 Frontend 目标文档，并要求 <code>app → features → shared</code>、AppShell、Feature、Workbench | 改为本规格确定的 App Router、outside-<code>app</code> 与官方文件路径 hard rules |
| <code>apps/desktop/src/AGENTS.md</code> | 把 <code>features</code>、private folders 和 Workbench 当作当前约束 | 重写 Frontend instruction；只保留新的 owner、route、test 和 runtime boundary |
| <code>apps/desktop/README.md</code> | 使用 <code>DesktopClientRoot → AppShell → Workbench</code> 与 <code>src/features/chat</code> | 改为 Root Layout、<code>(chat)</code>、Conversation、Artifact 与 <code>components/MyAssistant.tsx</code> |
| <code>apps/desktop/docs/README.md</code> | 把 <code>_bootstrap</code>、<code>_shell</code>、<code>_workbench</code>、<code>features</code> 列为当前入口，并链接旧目标文档 | 更新入口和限制，删除旧目标文档链接 |
| <code>apps/desktop/docs/architecture.md</code> | 当前组合、目录、Workbench/ArtifactPane 和测试证据全部引用旧结构 | 在代码迁移完成后按实际 source/config/test 全面重写，不做局部术语替换 |
| <code>apps/desktop/docs/design-system.md</code> | Product composition 与 theme owner 指向旧目录和自研 theme store | 改为 <code>components/app</code>、<code>components/chat</code>、shadcn tokens 与 <code>next-themes</code> |
| <code>apps/desktop/docs/frontend-engineering.md</code> | 目录树、依赖方向、client boundary、test matrix 和 Storybook 都基于旧分层 | 用本规格完整目标树和 App Router/outside-<code>app</code> 工程规则整体替换 |
| <code>docs/README.md</code> | 导航和路径索引仍登记旧 Frontend 目标文档 | 删除全部入站链接和登记项，导航到当前 Desktop 架构与 Frontend 工程规范 |
| <code>docs/architecture/overview.md</code> | 把 AppShell/Workbench 组合写成长期和当前架构 | 改为唯一 Root Layout、nested layouts、Parallel Route 与实际 runtime boundary |
| <code>docs/architecture/target-architecture.md</code> | 目标树仍使用 <code>features</code> 与 <code>app → features → shared</code>，并引用旧目标文档 | 改成与本规格相同的 Next.js App Router 长期边界 |
| <code>docs/status.md</code> | evidence path 和 capability 名称仍指向 <code>_shell</code>、<code>features/chat</code>、Workbench/ArtifactPane | 在迁移验证后用新的代码、配置和测试证据重写 |
| <code>docs/development/setup.md</code> 与 <code>docs/development/troubleshooting.md</code> | 仍以 <code>VITE_*</code> 作为对照说明 | 直接说明当前支持的 Next.js/Tauri configuration，不再用旧 Vite 方案指导开发 |
| <code>docs/development/testing.md</code> | test surface、E2E 描述和文件名仍使用 Bootstrap、AppShell、Workbench、ArtifactPane | 同步新的 route/layout/component/test 名称和实际 verification command |
| 其他模块中指向 Desktop 的说明 | 例如 Agent Server 架构引用带 Workbench 名称的 integration test | 随实际 test/script 重命名同步引用；不允许跨模块残留失效路径 |
| <code>scripts/check-docs.ps1</code> 与 <code>scripts/tests/check-docs.ps1</code> | 仍把旧 Frontend 目标文档登记为 required document | 删除旧登记并同步 fixture/expectation，保证 checker 验证新的文档集合 |
| <code>apps/desktop/docs/frontend-target-architecture.md</code> | 整份文档是被本规格取代的 Vite-era AppShell/Feature/Workbench 目标设计 | 实施阶段删除，不改名、不归档、不保留第二套目标架构 |

以下文件即使当前未发现明显冲突，也必须在实施末尾逐项复核：根 <code>AGENTS.md</code> 与 <code>README.md</code>、<code>docs/product.md</code>、<code>docs/roadmap.md</code>、<code>docs/governance.md</code>、<code>docs/architecture/target-api-server.md</code>、全部 ADR、<code>apps/desktop/docs/tauri-engineering.md</code>、<code>apps/desktop/src-tauri/AGENTS.md</code>。无冲突时保持不变，但必须记录为已审计，不能因为未命中关键词而默认跳过。

### 14.3 旧指导到新指导的统一替换

| 不再作为当前指导的表述 | 唯一的新表述 |
| --- | --- |
| Vite Frontend、React Router、Vitest | Next.js App Router、<code>output: "export"</code>、Jest 与 <code>@storybook/nextjs</code> |
| <code>app → features → shared</code> | <code>src/app</code> routing-only；应用代码位于同级 <code>components</code>、<code>hooks</code>、<code>lib</code>、<code>stories</code> |
| <code>_bootstrap</code>、<code>_providers</code>、<code>_shell</code>、<code>_workbench</code> | Root Layout、Route Group、nested layouts、Parallel Route 和 outside-<code>app</code> owner |
| <code>src/features/chat/MyAssistant.tsx</code> | <code>src/components/MyAssistant.tsx</code> |
| <code>src/features/artifacts</code>、ArtifactPane/ArtifactViewport framework | <code>src/components/chat/artifact</code> 与 <code>src/app/(chat)/@artifact</code> |
| DesktopClientRoot、AppProviders、AppShell、WorkbenchPage 总壳 | <code>src/app/layout.tsx</code> 直接组合全局外壳；<code>src/app/(chat)/layout.tsx</code> 组合 Conversation 与 Artifact |
| 自研 theme store、theme type 和 private ThemeProvider | shadcn Next.js 官方 <code>components/theme-provider.tsx</code>、<code>mode-toggle.tsx</code> 与 <code>next-themes</code> |
| <code>src/public</code> 或 Vite asset 入口 | Next.js project-root <code>apps/desktop/public</code> |
| Vite command、<code>VITE_*</code>、<code>main.tsx</code>、<code>index.html</code> 与 <code>vite.config.*</code> | 当前 <code>pnpm</code> script、Next App Router entry、<code>next.config.mjs</code>、static <code>out/</code> 与 Tauri <code>frontendDist</code> |
| 旧 Workbench/AppShell/Bootstrap test、Story 和 E2E 名称 | 与最终 route/layout/component owner 一致的新名称；测试仍按最近 <code>__tests__</code> 共置 |
| <code>frontend-target-architecture.md</code> 作为长期入口 | 当前事实进入 <code>apps/desktop/docs/architecture.md</code>，工程规则进入 <code>frontend-engineering.md</code>，长期目标进入仓库 <code>target-architecture.md</code> |

不得通过机械替换单词完成上述迁移。每一处当前主张都必须回到迁移后的 code、configuration 和 test 重新核实；尤其不能把本规格中的目标树提前写成“已实现”。

### 14.4 全量扫描与零旧指导门禁

实施完成前必须执行以下文档审计流程：

1. 以 Git tracked files 为基础枚举所有 OpenDesign 维护的 <code>README*</code>、<code>AGENTS.md</code>、<code>docs/**/*.md</code>、<code>apps/**/*.md</code>、checker 与相关 script/config comment；不能只扫描本节列出的文件。
2. 至少搜索并逐项处置 <code>Vite</code>、<code>Vitest</code>、<code>React Router</code>、<code>src/features</code>、<code>app → features → shared</code>、<code>_bootstrap</code>、<code>_providers</code>、<code>_shell</code>、<code>_workbench</code>、<code>DesktopClientRoot</code>、<code>AppProviders</code>、<code>AppShell</code>、<code>Workbench</code>、<code>ArtifactPane</code>、<code>frontend-target-architecture.md</code>、<code>VITE_</code>、<code>vite.config</code>、<code>main.tsx</code> 和旧 test/story/script 名称。
3. 每个命中只能归入三类之一：依据最终实现重写、删除失效说明，或确认是允许保留的历史记录；不得留下未裁决命中。
4. 逐项打开文档地图列出的全部长期文档和实际 AGENTS chain 进行语义复核；关键词零命中不能替代人工审阅。
5. 删除 <code>frontend-target-architecture.md</code> 后，全仓不得再存在任何指向它的 Markdown link、plain-text path、required-document entry 或 test fixture expectation。
6. 更新 <code>scripts/check-docs.ps1</code> 及其 test，使新的文档集合、链接和禁用旧路径成为可执行门禁；checker 不能只是不再报错，还要能防止旧结构重新进入当前指导。
7. 运行文档 checker、checker tests 与 whitespace check，并保存实际结果；未运行或失败的检查必须作为未完成项报告。

迁移终态下，OpenDesign 当前指导中不得再把旧 Vite-era 结构描述为可采用方案、当前事实或未来目标。允许保留旧术语的地方只有：

- 本规格在迁移完成前用于说明“旧路径 → 新路径”的对照；
- <code>docs/CHANGELOG.md</code> 中明确使用过去时记录已经发生的历史；
- Git history。

Changelog 不是开发指导，不得从当前文档导航到其中的旧结构作为实现依据。仓库内同步的第三方/官方 skill reference 若只是介绍 Vite 作为其支持框架，也不属于 OpenDesign 的旧 Desktop 指导，不应被篡改；若 OpenDesign 自有段落用它约束 Desktop，则该段落仍必须更新。

### 14.5 迁移后的长期事实源

- <code>apps/desktop/docs/architecture.md</code>：只记录迁移完成后由代码、配置和测试证明的 Desktop 当前结构；
- <code>apps/desktop/docs/frontend-engineering.md</code>：记录 App Router、outside-<code>app</code>、Client Component boundary、test co-location 和官方文件路径规则；
- <code>apps/desktop/docs/design-system.md</code>：记录 shadcn、assistant-ui、theme 与 OpenDesign 产品组件的来源边界；
- <code>apps/desktop/README.md</code> 与 <code>apps/desktop/docs/README.md</code>：只提供当前入口、运行、验证、限制与上述事实源导航；
- <code>docs/architecture/overview.md</code>、<code>docs/architecture/target-architecture.md</code>、<code>docs/status.md</code> 和 <code>docs/development/*</code>：分别承接跨 runtime 当前事实、长期方向、能力证据和操作说明；
- <code>apps/desktop/docs/frontend-target-architecture.md</code>：不存在，不由另一个同义文件替代。

本规格在获批后指导迁移，但不成为永久的第二套架构事实源。迁移完成时，稳定结论必须进入上述长期文档；后续按 <code>docs/governance.md</code> 处理已完成 spec。

### 14.6 配置与 checker

- <code>package.json</code> 和 <code>pnpm-lock.yaml</code>：增加 <code>next-themes</code>，记录 shadcn CLI 生成组件所需依赖；
- <code>components.json</code>：继续指向 <code>src/app/globals.css</code>；实施目标 aliases 固定为 <code>components: "@/components"</code>、<code>ui: "@/components/ui"</code>、<code>hooks: "@/hooks"</code>、<code>lib: "@/lib"</code>、<code>utils: "@/lib/utils"</code>，保持 shadcn 官方项目 alias；当前 CLI 若将 assistant-ui registry 文件错误展平，按 8.1 的机械路径归位规则恢复官方嵌套路径，不得把通用 <code>components</code> alias 指向 <code>assistant-ui/elements</code>，也不得产生重复路径或混淆来源；
- <code>jest.config.ts</code>：保留并核对现有 <code>&lt;rootDir&gt;/src/**/__tests__/**/*.{test,spec}.{ts,tsx}</code> discovery，使所有就近 unit/component tests 被发现，同时继续排除 Playwright E2E；
- <code>eslint.config.js</code>、<code>playwright.config.ts</code> 与 E2E launcher：同步最终路径和命名，不能残留旧 Workbench command；
- <code>scripts/check-docs.ps1</code> 与 <code>scripts/tests/check-docs.ps1</code>：移除旧 required-document 注册，并增加防止当前指导重新出现旧目录、旧依赖方向和失效链接的 regression coverage；
- 仓库 <code>.gitignore</code>：明确忽略 Next.js 生成的 <code>next-env.d.ts</code>；
- <code>next.config.mjs</code> 和 <code>src-tauri/tauri.conf.json</code>：保持 static export / <code>out</code> contract。

## 15. 测试与验证 contract

实施完成后至少验证：

### 15.1 结构

- <code>src/features</code>、<code>_bootstrap</code>、<code>_providers</code>、<code>_shell</code> 与 <code>_workbench</code> 不存在；<code>__tests__</code> 只包含测试；
- source、当前指导文档和当前测试中不存在作为架构名的 Workbench、chat-panels 或 chat-session；本规格的迁移对照与 Changelog 的明确历史记录除外；
- 只有一个包含 <code>html/body</code> 的 Root Layout；
- <code>/</code> 只有一个普通 page owner；
- <code>@artifact</code> 作为 named slot 由 <code>(chat)/layout.tsx</code> 接收；
- <code>components/chat</code> 只有 <code>conversation</code> 与 <code>artifact</code> 两类产品组件；Title Bar、Primary Sidebar 等全局组件位于 <code>components/app</code>；
- assistant-ui 与 shadcn 的官方文件逐项匹配当前官方路径、文件名、扩展名和大小写；允许针对当前 CLI 展平行为做一次性无内容机械归位，但没有 OpenDesign 改名、手工重写、复制或兼容别名；
- 所有 unit/component tests 位于最近 owner 的 <code>__tests__/</code>，不存在集中式 <code>tests/unit/app-router</code>；
- <code>public/</code> 位于 <code>apps/desktop</code> 根目录。

### 15.2 UI 与交互

- Desktop Title Bar 和 Primary Sidebar 在根聊天页面持续存在；
- conversation 和 artifact 同时渲染；
- Resizable handle 可用键盘和指针操作；
- <code>MyAssistant</code> ready 后直接挂载 assistant-ui Thread；
- Agent Server 启动、等待、失败和重试状态可见；
- ModeToggle 可选择 Light、Dark、System；
- 明确选择的主题跨刷新恢复，System 跟随系统变化；
- 首次 hydration 不产生主题 mismatch；
- <code>public/</code> 中的真实测试资源能通过根 URL 加载。

### 15.3 构建边界

- Next.js static export 成功生成 <code>out/index.html</code>；
- Tauri <code>frontendDist</code> 仍指向 <code>../out</code>；
- 没有引入 unsupported static-export feature；
- production browser bundle 不默认选择 E2E Agent Server seam。

### 15.4 实施后命令

具体命令以当时的 <code>package.json</code> 和 <code>docs/development/testing.md</code> 为事实源，至少覆盖：

- TypeScript；
- ESLint；
- Jest focused tests；
- Jest full tests；
- Storybook build；
- Next production build / static export；
- Playwright E2E；
- Rust/Tauri 受影响检查；
- <code>pwsh -NoProfile -File scripts/tests/check-docs.ps1</code>；
- <code>pwsh -NoProfile -File scripts/check-docs.ps1</code>；
- 基于全部 Git tracked OpenDesign 文本文件的旧指导关键词扫描，并人工裁决全部命中；
- <code>git diff --check</code>。

无法执行的 external 或 runtime check 必须明确标为未验证，不能写成通过。

## 16. 验收标准

只有同时满足以下条件，结构迁移才可视为完成：

1. 目标目录树成立，且没有把旧目录仅改名后继续保留。
2. Root Layout 是唯一 Desktop 外壳；<code>(chat)</code> 是 nested layout，不是第二个 root。
3. <code>(chat)/layout.tsx</code> 直接接收 <code>children</code> 与 <code>artifact</code>。
4. Conversation 根页面位于 <code>(chat)/(conversation)/page.tsx</code>。
5. Artifact 占位位于 <code>(chat)/@artifact/page.tsx</code>。
6. 不存在 <code>chat-panels</code> 或 <code>chat-session</code> 自研抽象。
7. <code>MyAssistant.tsx</code> 位于 <code>@/components/MyAssistant.tsx</code>，并使用 assistant-ui 官方 runtime/provider/thread 组合。
8. <code>src/app</code> 除 special routing files、<code>globals.css</code> 与就近 <code>__tests__/</code> 外，不包含普通应用代码或 Story。
9. 全局产品组件位于 <code>components/app</code>；Conversation 与 Artifact 产品组件分别位于 <code>components/chat/conversation</code> 和 <code>components/chat/artifact</code>。
10. Tauri Agent Server lifecycle 只保留为 <code>lib</code> + <code>hooks</code> 中 typed、runtime-validated 的窄边界。
11. Light/Dark/System 使用 <code>next-themes</code> 和 shadcn 官方 ThemeProvider/ModeToggle，不使用自研主题 store。
12. <code>apps/desktop/public/</code> 已创建；不存在 <code>src/public/</code>。
13. shadcn Sidebar 和 Resizable 由官方 CLI 生成源码并直接组合，不建立重复 framework。
14. assistant-ui 与 shadcn 的官方文件严格保留当前官方路径、文件名、扩展名和大小写；<code>components.json</code> aliases 不会造成重复目录或错误 import。
15. static export 与 Tauri <code>out/</code> contract 保持成立。
16. unit/component tests 全部位于最近 owner 的 <code>__tests__/</code>；只有跨 boundary 的 Playwright 测试位于 <code>tests/e2e</code>。
17. <code>apps/desktop/docs/frontend-target-architecture.md</code> 已删除，所有导航、AGENTS 和 checker 引用已同步清理。
18. 所有 OpenDesign 维护的当前 README、AGENTS instruction、架构、status、开发指南、Design System 和跨模块 Desktop 引用都已按最终实现审计；第 14.2 节只是最低基线，不是完成清单的上限。
19. 当前指导中不存在仍推荐或要求 Vite、React Router、Vitest、<code>app → features → shared</code>、旧 private folders、AppShell 或 Workbench 架构的未裁决内容。
20. 全部 tracked 文本扫描命中均已归类并处置；旧术语只存在于本规格的迁移对照、Changelog 的明确历史事实或 Git history。
21. <code>scripts/tests/check-docs.ps1</code> 与 <code>scripts/check-docs.ps1</code> 均通过，并能阻止旧目录、旧依赖方向、旧目标文档链接和失效路径重新进入当前指导。
22. 当前代码、测试、配置和长期文档对结构与能力的描述一致；所有实际执行的验证有证据，未执行项有明确限制说明。

## 17. 被否决的方案

### 17.1 Store project files in top-level folders inside of app

否决。用户最终选择把普通应用代码放在 <code>src/app</code> 外，使 App Router 目录保持 routing-only。

### 17.2 Split project files by feature or route

否决。该方案会把普通应用代码共置进 route segment；用户最终选择统一使用 <code>src/components</code>、<code>src/hooks</code>、<code>src/lib</code> 等 outside-app 目录，并在 <code>components</code> 内按全局应用、Conversation、Artifact 和官方来源区分。

### 17.3 Creating multiple root layouts

否决。Desktop 产品只有一个持续存在的外壳；聊天是该外壳内的 nested layout，不需要多个 Root Layout，也不应在 route group 间触发 full page load。

### 17.4 Private folders

不采用 private folder 组织 runtime application code，因此不建立 <code>_bootstrap</code>、<code>_providers</code>、<code>_shell</code>、<code>_workbench</code> 或泛化 <code>_private</code>。唯一例外是用户明确选择的 <code>__tests__</code> 测试共置约定；其中只允许测试文件，不承担产品架构职责。

### 17.5 Workbench component/folder

否决。它重复了 Root Layout + Nested Layout 的框架职责，并让产品自然语言变成不必要的技术层。

### 17.6 chat-panels / chat-session

否决。二者都是在 Next.js layout/slot 和 assistant-ui composition 之外再造的一层抽象，当前没有独立复用价值。

### 17.7 泛化 providers 目录

否决。只在官方集成要求的位置保留具体 provider component；Root Layout 直接组合，不建立统一 provider registry。

## 18. 已确认的产品取舍

本规格把旧 Workbench 自研响应式能力缩减为 shadcn Resizable 提供的基本左右拖动。也就是说，旧的“关闭/重新打开产物区域、记忆宽度、compact overlay”不会随目录迁移自动保留。

这不是框架限制，而是为了遵守“优先官方能力、不要自研过头”的明确选择。用户已通过进入实施计划阶段确认本次不保留这些交互；未来若重新提出，应单独设计，并直接基于 shadcn primitives 建立最小状态，不恢复 <code>chat-panels</code> 或通用 context。

除这一条显式产品取舍外，本文其余结构均作为已确认方向编写。
