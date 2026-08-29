# Desktop Frontend 目标架构

状态：已接受的目标形态；不表示所有页面、目录或能力已经实现。

最后复核：2026-08-29

## 文档职责

本文具体描述 OpenDesign Desktop Frontend 最终如何组织产品页面、application shell、Route、Feature、assistant runtime、共享组件和状态所有权，回答“未来新增页面与能力时，代码应该落在哪里、由谁组装、允许依赖什么”。

它与其他 Desktop 文档的职责不同：

| 文档 | 回答的问题 |
| --- | --- |
| [Desktop 架构](architecture.md) | 当前 React/Vite 与 Tauri 已经如何工作？ |
| [Frontend 工程规范](frontend-engineering.md) | 所有 Frontend 代码都应遵守哪些通用工程规则？ |
| 本文 | 未来完整 Frontend 具体由哪些结构组成，它们如何协作和增长？ |
| [Desktop Design System](design-system.md) | 当前代码中已实现的 token、theme 与 component contract 是什么？ |

当前实现主张仍以代码、configuration、test 和 [Desktop 架构](architecture.md) 为准。本文是长期收敛目标，不把目标目录、示意 Route 或 MVP Spec 当作已经实现的能力。

## 架构驱动因素

目标结构必须同时满足：

1. OpenDesign 是一个可持续增长的本地优先智能体工作台，不是一个只包含聊天页面的应用。
2. Workbench 是第一个核心工作页面，但不是整个 Frontend 架构本身。
3. 左、中、右的视觉效果是一个页面组合结果，不应被实现成三个相互耦合的顶层业务目录。
4. 未来新增 Plugins、Settings、Projects 或其他页面时，不需要重写 AppShell、Conversation runtime 或既有 Feature。
5. assistant-ui 提供 AI interaction primitive、runtime 和 registry component；OpenDesign 拥有产品信息架构与视觉设计系统。
6. Frontend 只负责用户意图、UI composition 和 remote state presentation，不取得 Tauri、Agent Server 或 MCP Provider 的权威职责。

## 目标产品与页面模型

### Application topology

~~~text
OpenDesignApp
└── AppProviders
    └── ThemeProvider
        └── DesktopBootstrapProvider
            └── AppConversationRuntimeProvider  # app state 映射为窄 Feature contract
                └── ConversationRuntimeBoundary # capability-scoped，不阻塞无关 Route
                    └── AppRouter
                        └── AppShell
                            ├── TitleBar
                            ├── PrimarySidebar
                            ├── RouteViewport
                            │   ├── WorkbenchRoute
                            │   ├── PluginsRoute             # 未来示例，未实现
                            │   ├── SettingsRoute            # 未来示例，未实现
                            │   └── ProjectsRoute            # 未来示例，未实现
                            └── GlobalOverlays
~~~

示意 Route 表达扩展位置，不构成 roadmap，也不要求提前创建目录。当前没有 Settings 页面，模型与后端配置仍由各 runtime unit 的本地配置拥有；当前也没有项目文件夹工作区。

### 四层页面结构

| 层级 | 稳定职责 | 不应拥有 |
| --- | --- | --- |
| AppProviders / Bootstrap | theme、Desktop lifecycle projection、runtime readiness 与全局 dependency | 具体页面布局或 Feature business UI |
| AppShell | window 内长期存在的 TitleBar、PrimarySidebar、RouteViewport、GlobalOverlays | Conversation message、Plugin 管理逻辑或某个 Route 的专属状态 |
| Route | URL/deep-link、页面边界、跨 Feature composition、page-level error boundary | 可复用 primitive 或 remote runtime 的重复实现 |
| Feature | 一个产品能力的 API、runtime adapter、UI、state 与 test | AppShell、全局 Router 或其他 Feature 的内部实现 |

### AppShell

`AppShell` 是所有主要页面共享的 application frame，只定义稳定区域：

- `TitleBar`：Desktop window identity 与 window-level control；
- `PrimarySidebar`：全局导航、主要操作和可组合的上下文 section；
- `RouteViewport`：渲染当前 Route，页面自己决定内部是一栏、Split View 或其他布局；
- `GlobalOverlays`：全局 dialog host、toast、command surface 等未来 cross-route UI 的唯一组合位置。

`AppShell` 不直接包含 `ConversationSurface` 或 `ArtifactPane`。因此未来 Plugins 或 Settings 页面可以使用同一个 Shell，而不会被迫显示 Workbench 的中栏和右栏。

### PrimarySidebar

`PrimarySidebar` 是 application navigation sidebar，不是 `ThreadList` 的别名。目标结构由以下可独立组合的区域组成：

~~~text
PrimarySidebar
├── SidebarHeader              # 品牌、窗口上下文、收起控制
├── SidebarPrimaryActions      # 例如 New Conversation
├── SidebarNavigation          # Workbench、Plugins 等 Route 入口
├── SidebarContext             # 例如 ThreadHistorySection
└── SidebarFooter              # account、status、Settings 等入口
~~~

Sidebar 的 section 由 `app` 显式组合。Conversation Feature 可以提供 `ThreadHistorySection`，但不能拥有整个 PrimarySidebar；未来 Feature 可以提供自己的 section 或导航信息，但不能通过隐式全局注册反向控制 AppShell。

导航定义由单一 application-owned navigation model 管理，至少表达稳定的 Route identity、label、icon、placement、order 和 availability。它是静态产品组合，不提前建设动态 plugin framework。新增导航项必须指向真实 Route；placeholder 不应被描述为已实现页面。

`AppConversationRuntimeProvider` 由 app 层组合 Bootstrap 与 Conversation Feature：它只把 safe connection、availability 和 retry 映射为 Feature-owned contract，Conversation Feature 不反向 import `app`。其内部 `ConversationRuntimeBoundary` 的位置保证 Sidebar thread section 与 Workbench 使用同一个 runtime，但只门控 Conversation capability，不能让 Agent Server 未 ready 阻止未来不依赖 Agent 的 Route 显示。不可用时，children 仍可呈现，Conversation consumer 使用明确的 disabled/error state。

### Route model

Route 是页面级扩展单位。每个 Route module 负责：

- route identity、path 和 lazy boundary；
- page component 与 page-level loading/error/empty state；
- 组合所需 Feature，不承载 Feature 内部实现；
- 决定当前页面使用的 layout pattern 和 Sidebar context；
- 将可分享、可恢复的 resource identity 放入 URL。

未来新增页面的正常路径是“新增 Feature（如有）→ 新增 Route composition → 在 navigation model 中暴露入口”，而不是向 `AppRootRoute` 不断增加条件分支。

### Page layout pattern

AppShell 不规定一个适用于所有页面的“主内容布局”。Route 根据产品任务选择或组合 page-level pattern：

| Pattern | 适用场景 | 结构示例 |
| --- | --- | --- |
| Workbench Split View | 持续工作与上下文产物 | ConversationSurface + optional ArtifactPane |
| Collection / Detail | Plugin、Project 或资源管理 | collection/list + detail surface |
| Settings Form | 分组配置 | settings navigation + form content |
| Focused Surface | 大画布、文档或单一沉浸任务 | full RouteViewport content |

这些是 composition pattern，不应提前建成包含所有业务 slot 的万能 `PageLayout`。只有稳定重复后才提炼共享的空间 primitive；每个 Route 仍拥有自己的 page composition。

## Workbench 目标结构

Workbench 是当前首个核心 Route。它在 `RouteViewport` 内形成中间工作区和可选右侧上下文区域：

~~~text
WorkbenchPage
├── WorkbenchHeader                    # page-level action，可按需要存在
└── WorkbenchBody
    ├── ConversationSurface            # 主要工作区域
    │   ├── ThreadViewport
    │   │   └── MessageTimeline
    │   │       └── MessageParts
    │   └── ComposerDock
    └── ArtifactPane                   # 可收起、可 resize 的上下文产物区域
~~~

这不是一个名为“三栏布局”的业务组件。视觉上的左栏属于 `AppShell`，中间与右侧属于 `WorkbenchPage` 的 Split View。基础 resize/collapse primitive 可以共享，页面 composition 仍归 Workbench Route。

### ConversationSurface

Conversation Feature 负责：

- assistant-ui/LangChain React Runtime integration；
- thread create、list、switch、hydrate 与 message stream presentation；
- `ThreadViewport`、`MessageTimeline`、`MessageParts` 和 `ComposerDock` 的产品组合；
- 普通文本、Markdown、streaming、tool call、approval、task status 与 result summary 的对话时间线呈现；
- runtime/transport error 的安全用户表示。

工具调用、审批、任务状态和结果摘要属于一次 Agent interaction 的叙事，因此默认进入中间 `MessageTimeline`，不因为视觉上存在右栏就移入 `ArtifactPane`。

### ArtifactPane

Artifacts Feature 最终负责可独立查看或持续引用的产物，例如文件、图像、代码、报告或其他领域对象。它不负责 Conversation run status、tool log 或 approval。

Workbench MVP 只建立 `ArtifactPane` 的空框架、展开/收起和 resize；artifact type、selection、preview adapter、编辑与 persistence contract 必须在后续独立设计中定义。Conversation 与 Artifacts 不能互相 import；两者的选择或打开行为由 Workbench Route 通过 typed contract 组装。

## 目标代码结构

~~~text
src/
├── app/
│   ├── bootstrap/                     # Tauri lifecycle projection 与 ready gate
│   ├── navigation/                    # application-owned Route/navigation model
│   ├── providers/                     # theme、cross-app dependency 与 app-to-feature 映射
│   ├── router/                        # 单一 Router 与 route declaration
│   ├── shell/
│   │   ├── app-shell.tsx
│   │   ├── global-overlays.tsx
│   │   └── primary-sidebar/
│   └── routes/
│       └── workbench/                 # Workbench page-level composition
├── features/
│   ├── conversation/
│   │   ├── api/                       # Agent Server client/thread adapter
│   │   ├── runtime/                   # assistant-ui runtime boundary
│   │   ├── ui/                        # Conversation product composition
│   │   └── __tests__/
│   └── artifacts/
│       ├── ui/                        # ArtifactPane 与未来 preview composition
│       └── __tests__/
├── components/
│   ├── ui/                            # OpenDesign/shadcn 基础 UI
│   └── assistant-ui/
│       ├── elements/                  # assistant-ui registry Elements/AUI
│       └── utils/                     # 仅 registry 实际生成时存在
├── config/
├── lib/
├── stores/
├── testing/
└── types/
~~~

该目录树表达 ownership，不要求一次性创建所有目录。只有代码和 test 已存在时才创建对应目录；未来 Plugins、Settings、Projects 等 Feature/Route 也只在进入真实实施范围时增加。

### 目录判定规则

当一个新文件不知道放在哪里时，依次判断：

1. 它是否只负责 application composition、Route、Shell 或 Provider？放入 `app/`。
2. 它是否表达一个用户可识别的产品能力？放入所属 `features/<feature>/`。
3. 它是否已被多个 Feature 稳定复用且没有单一 Feature 语义？才提升到 shared root。
4. 它是否来自 shadcn/assistant-ui registry？保留 registry 决定的 shared 路径，不搬入 Feature。
5. 它是否只是一个视觉区域？先判断谁拥有该区域，不按“左/中/右”创建业务目录。

## 依赖方向与组合边界

唯一允许的主方向是：

~~~text
app  ───────> features ───────> shared
 │                                ^
 └────────────────────────────────┘
~~~

- `app` 可以 import Feature 和 shared code，并负责 cross-feature composition；
- Feature 可以 import shared code，但不能 import `app` 或另一个 Feature；
- shared root 不能 import Feature 或 `app`；
- external runtime/client 先由所属 Feature adapter 隔离，不扩散到 page component；
- 不用 global event bus、large barrel 或共享 Zustand store 绕过依赖边界。

若 Conversation 需要打开 Artifact，Workbench Route 提供显式 callback/controller 或双方依赖的窄 shared type；Conversation 不直接 import `ArtifactPane`，Artifacts 也不读取 Conversation 内部 store。

## assistant-ui 与 OpenDesign 的边界

assistant-ui 是 behavior/runtime source，不是与 OpenDesign 并列的视觉设计系统：

| 层 | 目标职责 |
| --- | --- |
| `components/ui/` | OpenDesign/shadcn 基础 control、token、variant 与 accessibility wrapper |
| `components/assistant-ui/elements/` | 通过官方 registry 命令安装的 assistant-ui Elements/AUI source |
| `features/conversation/runtime/` | `useStreamRuntime`、Agent Server thread adapter 与 runtime error adapter |
| `features/conversation/ui/` | OpenDesign 的 ConversationSurface、message/composer 产品组合 |
| Figma OpenDesign library | 唯一视觉规范、Variables、component、pattern 与 screen source |

assistant-ui 文件必须通过官方 shadcn registry 命令安装，安装 manifest 和 `components.json` alias 是真实路径依据；不得手动复制、移动或创建同名替代。Registry component 不承载 Route、Workbench 或 OpenDesign business logic。

## Provider、启动与 runtime 边界

目标 Provider 顺序为：

~~~text
ThemeProvider
└── DesktopBootstrapProvider
    └── AppConversationRuntimeProvider  # app-owned adapter，不把 app state 泄漏给 Feature
        └── ConversationRuntimeBoundary # feature-owned、capability-scoped、degraded-capable
            └── AppRouter / AppShell
~~~

- `DesktopBootstrapProvider` 将 Tauri 拥有的 process/readiness 状态投影为安全、typed 的 Frontend 状态；
- `AppConversationRuntimeProvider` 只把 app-owned bootstrap state 映射为 Conversation Feature 接受的窄 config/availability/retry props；
- 只有 Agent Server ready 后才建立可提交消息的 Conversation runtime；
- Conversation runtime 不可用时仍渲染 AppShell 和不依赖 Agent 的 Route，只禁用其 consumer；
- Conversation runtime 的 Provider 范围必须同时覆盖 PrimarySidebar 中的 thread section 和 Workbench 中的 ConversationSurface；
- Frontend 通过 LangGraph SDK/HTTP 直接连接 Agent Server，Tauri 不是 chat proxy；
- model、credential、Provider config、checkpoint、run 和 tool execution 不进入 Frontend ownership。

AppShell 可以在 booting/error 时显示，但依赖 Agent Server 的 section 与 Composer 必须 loading/disabled。恢复连接后重新 hydrate Agent Server 的权威 thread state，不自动重交最后一条消息。

## 状态所有权

| 状态 | 权威 owner | Frontend mechanism |
| --- | --- | --- |
| 当前 Route、deep-link resource identity | application Router | URL/path/query |
| sidebar/pane 展开、临时 selection | React component/app UI | local state；确有跨树需要时才进入 Zustand |
| theme、global presentation preference | Frontend | application provider/store |
| thread/message/composer/run presentation | assistant-ui Runtime | official primitive/hook/runtime |
| thread/run/checkpoint/Graph state | Agent Server | SDK/runtime projection，不复制 |
| process/readiness/log/control token | Tauri Core | typed IPC projection；secret 不进入 UI |
| 未来普通 Business API server data | API Server | 统一 server-cache mechanism，不能塞入普通 Zustand |

不得创建第二份 selected-thread、messages、run、approval 或 checkpoint state machine。一个层可以显示其他 owner 的状态，但不能成为另一个权威来源。

## Error 与 recovery boundary

- Desktop bootstrap error 由 `DesktopBootstrapProvider` 的最近 error surface 呈现并提供安全 retry；
- Route load/render error 由最近的 Route error boundary 隔离；
- Conversation transport/run/hydration error 由 Conversation Feature 归一化；
- Artifact preview failure 只影响 ArtifactPane，不清空 Conversation；
- user-facing message 与 technical diagnostic 分离，不暴露 credential、raw command、environment 或不必要 local path；
- expected empty/loading/permission state 使用明确 UI，不依赖根级 ErrorBoundary 兜底。

## 增长场景

### 新增 Plugins 页面

实施时新增 Plugins Feature、Plugins Route 和 navigation entry。它复用 AppShell，但不修改 WorkbenchPage、Conversation runtime 或 ArtifactPane。若 Sidebar 需要 Plugin section，由 app 显式组合 Feature 提供的 UI。

### 新增 Settings 页面

实施时新增 Settings Feature/Route，并先明确哪些 setting 属于 Frontend、Tauri、Agent Server 或 Provider。Settings 页面只能编辑经过所属 owner 授权和校验的 contract，不能因为存在 UI 就取得 model/secret/process ownership。

### 新增 Projects 能力

Projects 应作为独立产品能力建模，先定义 project identity、persistence owner、Route 和与 Workbench 的关系，再创建目录。不能把未来 Projects 预先等同于当前 Sidebar folder，也不能把 project file state 偷放进 Conversation store。

### 新增 Artifact preview

先定义 artifact identity、type、selection、loader、permission、error 与 persistence contract，再扩展 Artifacts Feature。Conversation 只发出 typed “open artifact” intent；Workbench Route 完成 composition。

## 当前实现向目标收敛

| 当前结构 | 目标收敛方向 |
| --- | --- |
| `app/routes/app/root.tsx` 同时组装 Shell、Sidebar action 和 placeholder | 拆为 AppShell、PrimarySidebar composition、navigation model 与 RouteViewport |
| `app/routes/app/workspace.tsx` 直接组合 chat 与 auxiliary pane | 收敛为 `routes/workbench` 的 WorkbenchPage composition |
| `features/chat/` | 在计划迁移中收敛为职责更明确的 Conversation Feature；不进行无验证的大爆炸 rename |
| `components/layouts/` | 按 owner 分流：AppShell 归 app，Workbench split 归 Route，真正通用 primitive 才保留 shared |
| `components/assistant-ui/` 同时包含 registry-like 和项目组合文件 | 按官方 registry manifest 与 OpenDesign product composition 分离 |
| AppProviders 无 Desktop bootstrap gate | 增加 Tauri lifecycle projection，再建立 ready runtime |

迁移必须逐个 vertical slice 完成并保持可运行；不得按目标树批量移动当前文件，也不得覆盖未提交的用户改动。每次迁移后同步 [Desktop 架构](architecture.md) 中的当前事实，而不是把本文改写成实施流水账。

## 架构验证

任何新增 Route、Feature 或跨边界集成都必须能够回答：

1. 用户从哪个 Route 到达它？
2. 产品能力由哪个 Feature 拥有？
3. 谁拥有权威 state 和 error？
4. 它通过什么 typed protocol 与 runtime unit 通信？
5. 是否保持 `app -> features -> shared`？
6. 是否可以在不修改无关页面的情况下测试和替换？

Frontend 变更至少运行实际存在的 typecheck、test 和 build；shared visual component/theme 变更还应验证 Storybook。文档变更按仓库文档门禁执行。只有当前 code、configuration 和新近 test 可以把目标条目更新为已实现。

## 相关文档

- [Desktop 架构](architecture.md)
- [Frontend 工程规范](frontend-engineering.md)
- [Desktop Design System](design-system.md)
- [系统目标架构](../../../docs/architecture/target-architecture.md)
- [Desktop 作用域说明](../AGENTS.md)
