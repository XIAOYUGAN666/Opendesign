# Desktop Frontend 目标架构

状态：已接受的长期边界；未实现项不得当作当前能力。

最后复核：2026-09-01

当前事实见 [Desktop 架构](architecture.md) 和仓库 [当前状态](../../../docs/status.md)。本文回答 Frontend 随产品增长时应如何保持 Next App Router、Tauri、assistant-ui 与 feature ownership 清晰。

## 目标原则

1. Tauri 始终承载静态导出的 Frontend，并拥有本地 process/window 权限。
2. Next App Router 负责 URL 与 layout composition，不恢复 React Router 或自建 history state。
3. Frontend 依赖方向固定为 `app -> features -> shared`。
4. assistant-ui 提供 Agent interaction behavior/runtime/Elements；OpenDesign 拥有产品 IA、Shell、Workbench 与跨 feature composition。
5. Agent Server、Tauri、Frontend 和 Provider 各自保留权威 state，不能复制 remote state machine。
6. 当前 `output: "export"` 不允许依赖 Next server features。若未来需要 Node/edge runtime，必须先做独立架构决策并重新定义 Tauri deployment boundary。

## 目标应用骨架

```text
RootLayout
└─ DesktopClientRoot
   └─ AppProviders
      └─ AppShell
         ├─ TitleBar
         ├─ PrimarySidebar
         ├─ Route content
         └─ GlobalOverlays
```

`RootLayout` 只拥有文档结构、metadata、global CSS 和 Desktop client boundary。`AppShell` 是长期 application frame，不直接拥有某个 feature 的 runtime 或 data。

当前 `/` 直接显示 Workbench。未来页面通过 `src/app/<segment>/page.tsx` 增加，例如 Settings、Plugins 或 Projects；它们复用 Root Layout/AppShell，但不能被 Chat runtime 可用性阻塞。

## Route 与 private composition

```text
src/app/
├── layout.tsx
├── page.tsx
├── globals.css
├── _bootstrap/
├── _providers/
├── _shell/
├── _workbench/
├── settings/page.tsx       # 未来，未实现
├── plugins/page.tsx        # 未来，未实现
└── projects/page.tsx       # 未来，未实现
```

`_folder` 只放 route-private composition，不形成 URL。共享 feature 不能反向 import private app folder。

## AppShell

AppShell 目标拥有：

- TitleBar 与 Tauri window controls。
- PrimarySidebar 的 layout、collapse state 与 navigation slots。
- 当前 route children 的 viewport。
- application-level overlays 的显式 composition point。

AppShell 不拥有：

- Chat message、composer、thread 或 Agent run state。
- Artifact selection/preview state。
- Plugins、Projects 或 Settings 的业务逻辑。
- 手写 route history。

未来 sidebar section 由 app layer 显式组合。Feature 可以导出 UI 或 navigation description，但不能通过全局注册反向控制 Shell。

## Workbench

Workbench 是跨 feature 的 page-level composition：

```text
WorkbenchPage
├─ Chat surface
│  └─ MyAssistant → Runtime Provider → Thread Element
└─ optional ArtifactPane
```

Workbench 保留：

- desktop split 与 compact overlay。
- ArtifactPane resize、close/reopen 和宽度记忆。
- Chat 与 Artifact 的窄 typed coordination。

Chat 不直接 import ArtifactPane，Artifacts 也不读取 assistant-ui runtime。将来 Chat 打开 artifact 时，由 Workbench 注入 callback/controller 或双方依赖的 shared type。

## Chat Feature

当前最小 Chat feature 只拥有 `MyAssistant`，通过官方 LangChain runtime 连接 Agent Server。长期扩展仍遵守：

- runtime 参数来自 Tauri validated connection。
- assistant-ui 拥有 thread/message/composer/run presentation。
- LangGraph/Agent Server 拥有 thread/run/checkpoint/interrupt。
- Tool UI、approval、attachments、voice、multi-thread 和 persistence 每项都先查对应官方 Element/runtime extension point。
- 有官方 Element 就通过 CLI 安装，不在 Figma 或 feature 中重画一份。
- 没有明确需求时不添加 Thread List、Cloud、custom Message/Composer 或 private adapters。

多会话若实现，必须先定义 thread list owner、persistence contract、URL/selection behavior 和与 Agent Server 的一致性；不能恢复已经删除的 local selected-thread bridge。

## Artifacts Feature

Artifacts 最终负责文件、代码、图像、报告或领域对象的独立查看与持续引用。扩展前必须定义：

- artifact identity 与 type。
- loader/permission/error owner。
- selection 与 preview adapter。
- edit/save/persistence contract。
- Chat 产生或打开 artifact 的窄 intent。

ArtifactPane 不承载 run log、tool timeline 或 approval，仅因为视觉上在右侧也不能转移状态所有权。

## Bootstrap 与 Provider 范围

目标 provider 顺序保持：

```text
DesktopClientRoot
└─ ThemeProvider
   └─ DesktopBootstrapProvider
      └─ AppShell
         └─ route children
```

assistant runtime 是 Chat capability-local provider，只在 validated ready connection 下创建。未来不依赖 Agent 的 route 必须能在 Agent Server failed 时继续显示。

Bootstrap 负责 process connection presentation 与 retry，不负责 LangGraph message hydration、reload 或自动重发。Tauri lifecycle event、Agent run event 与 Provider tool event保持不同 owner。

## Design System 与 CLI ownership

| 层                             | Owner                                      |
| ------------------------------ | ------------------------------------------ |
| Tailwind/shadcn semantic theme | `src/app/globals.css` 与 `components/ui/`  |
| Agent UI ready-made components | assistant-ui Elements registry             |
| Product IA/layout/composition  | OpenDesign app/features                    |
| 视觉探索                       | 可使用 Figma，但不自动成为实现或验收事实源 |

CLI-managed component 不承载 product state。每次引入 Element 都先阅读当日官方页面、审查 registry manifest/dry-run，再执行安装。不要建立私有 hash inventory、generated path ledger 或第二份 component catalog。

## 状态所有权

| 状态                                     | Owner                             |
| ---------------------------------------- | --------------------------------- |
| route/layout/local interaction           | Next/React component 或 app layer |
| theme preference                         | Frontend store                    |
| thread/message/composer/run presentation | assistant-ui runtime              |
| thread/run/checkpoint/model/tool/HITL    | Agent Server/LangGraph            |
| local process/readiness/log/window       | Tauri                             |
| engineering software session/tool error  | MCP Provider                      |

一个层可以展示另一个 owner 的 safe snapshot，但不能成为第二权威来源。unknown result、disconnect 或 timeout 后向 owner 重新查询，不根据本地猜测重放操作。

## 目标目录

```text
src/
├── app/
│   ├── <route>/page.tsx
│   └── _<private-composition>/
├── features/
│   └── <feature>/
│       ├── api/
│       ├── ui/
│       ├── hooks/
│       ├── stores/
│       ├── types/
│       └── __tests__/
├── components/
│   ├── assistant-ui/elements/
│   └── ui/
├── hooks/
├── lib/
├── stores/
├── testing/
└── types/
```

没有实际 owner 或行为的目录不提前创建。不要把未来 Projects 等同于文件夹 sidebar，也不要把 project/artifact state 偷放进 Chat store。

## 收敛与验证

每次新增 route、runtime capability 或跨 feature contract 时：

1. 先确认 owner、protocol、error owner 与 static-export 可行性。
2. 更新最近的 current/target 文档，不能只留下任务 Plan。
3. 使用 Jest 覆盖边界与状态，Storybook 覆盖 OpenDesign visual composition，Playwright 覆盖真实 browser flow。
4. 真实 Tauri/model/provider smoke 与 deterministic test 分开报告。
5. 只有代码、配置和新近 test 证明后，才能把目标项更新为当前“已实现并接通”。
