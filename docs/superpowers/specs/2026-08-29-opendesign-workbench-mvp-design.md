# OpenDesign Workbench MVP Spec

日期：2026-08-29

状态：已确认设计，待实施

目标产品：OpenDesign Desktop

目标 Figma 文件：[OpenDesign](https://www.figma.com/design/OCCCTRlop7gBwbAsobYIen/OpenDesign)

## 1. 目的

本 Spec 定义 OpenDesign Workbench 的首个可运行纵向切片：在 Figma 中完成 Workbench 的初步整体设计，在 Desktop 中实现对应的应用框架，通过 assistant-ui 的 LangChain React Runtime 连接本地 Agent Server，并让用户打开应用后能够创建或切换线程、发送普通文本、看到真实的流式回答，以及在重启应用后恢复历史线程与消息。

本里程碑参考 ChatGPT Work 的整体产品形态，但不复制其私有实现，也不引入“聊天”和“工作”两个模式。OpenDesign 始终是一个统一的智能体工作台：用户在同一个对话中提出任务，未来的工具调用、审批、任务状态和结果摘要仍属于中间对话时间线；右侧区域只为未来产物提供承载空间。

## 2. 文档关系与事实边界

本 Spec 是独立的 Workbench MVP 设计文件，不替代、不追加也不修改现有的 [OpenDesign Figma 单文件设计系统改造 Spec](2026-08-29-opendesign-figma-design-system-design.md) 和对应 Plan。

- Desktop Frontend 的长期完整页面模型、AppShell、Route、Feature 和扩展边界由 [Frontend 目标架构](../../../apps/desktop/docs/frontend-target-architecture.md) 维护；本 Spec 只从中选择本次可运行纵向切片。
- Figma migration Spec 负责把现有设计文件收敛为七个目标 Page，并清理、迁移和归一化既有设计系统资产。
- 本 Spec 负责在该设计系统之上新增 Workbench 的 Patterns、UX Flows 和 Screens，并实现对应的 Desktop 纵向产品路径。
- 若 Figma migration 尚未完成，实施本 Spec 前必须先核实其状态；不得假设七 Page 结构、Variables 或组件迁移已经完成。
- 本 Spec 和后续 Plan 都是目标与任务记录，不能证明功能已经实现。
- 当前实现事实仍以 `docs/status.md`、当前架构文档、代码、配置和新近执行的测试为准。

截至本 Spec 编写时，长期文档记录的当前限制包括：React 已直接连接预先可达的 Agent Server；Tauri 已有部分 Agent 生命周期能力但 React 尚未接通；production packaging 仍缺失。本文定义的是收敛目标，不把这些目标反向写成当前事实。

## 3. 成功结果

本里程碑完成后，用户应能在受支持的本地开发运行环境中：

1. 打开 OpenDesign，由 Tauri 自动启动 Agent Server 并等待 readiness；
2. 从左侧新建对话或切换历史线程；
3. 在中间 Composer 输入普通文本并发送；
4. 在中间对话时间线看到来自真实 Agent Server 的 Markdown 流式回答；
5. 在生成过程中停止当前回答；
6. 关闭并重新打开应用后恢复线程列表和历史消息；
7. 展开、收起和调整右侧 ArtifactPane 框架，但不预览真实产物；
8. 在启动、连接或运行失败时看到安全、可恢复的错误状态。

Figma 与 Desktop 必须使用同一套 OpenDesign 视觉语言。assistant-ui 提供 AI 对话行为和可组合实现，不成为第二套视觉设计系统。

## 4. 本次范围

### 4.1 Figma

- 在现有 OpenDesign 文件中完成 Workbench 所需的 Foundations 增量、共享 Components、agent UI Patterns、UX Flows 和关键 Screens；
- 表达 AppShell、PrimarySidebar、ConversationSurface 和 ArtifactPane 的整体关系；
- 表达启动中、空对话、流式回答、历史恢复、连接失败和右侧框架展开等关键状态；
- 使用 Auto Layout、Variables、Styles、Components、Variants 和明确的状态命名；
- 复用现有 OpenDesign Variables、Styles 和 Components，缺失项按设计系统流程补充；
- 对 Figma、代码和 registry 来源进行差异核对，但最终视觉归属统一为 OpenDesign。

### 4.2 Desktop Frontend

- 可增长的全局 AppShell 和 PrimarySidebar；
- Workbench Route 与 WorkbenchPage；
- 中间 ConversationSurface，包括 ThreadViewport、MessageTimeline、MessageParts 和 ComposerDock；
- 左侧 New Conversation 与 Thread History；
- 右侧 ArtifactPane 的空框架、展开、收起和 resize；
- AppBootstrap、启动状态、连接状态和错误恢复；
- assistant-ui LangChain React Runtime、线程列表适配和 Markdown/StreamingText 渲染；
- Desktop-first 的窗口响应行为和基础可访问性。

### 4.3 Tauri Core

- 读取并校验启动 Agent Server 所需的本地 launcher 配置；
- 启动、监督、探测 readiness 和停止自己拥有的 Agent Server 子进程；
- 通过集中、typed、runtime-validated IPC 向 Frontend 暴露安全的生命周期状态和连接信息；
- 在应用退出时只清理自己启动且确认归属的进程；
- 保留 owner/category 明确且不泄露敏感信息的边界错误。

### 4.4 Agent Server

- 通过标准 LangGraph API 暴露配置指定的 assistant；
- Graph State 使用 `messages` 作为默认消息键，或在双方明确配置同一个自定义 `messagesKey`；
- 拥有 model run、thread、checkpoint、消息持久化和运行错误；
- 支持普通文本输入和流式文本回答；
- 在应用重启后仍能根据 thread ID 恢复权威消息历史。

## 5. 明确非目标

本里程碑不包含：

- Chat/Work 模式切换或两个产品分区；
- Settings 页面或任何模型、Provider、后端配置 UI；
- Plugins、Projects、Knowledge Base、Archived、Search 等未来页面；
- 项目文件夹工作区；
- 工具调用 UI、任务状态卡片、审批、interrupt/resume、reasoning 展示或结果摘要；
- 附件、图片、文件上传、语音、录音、模型选择器或对话分支；
- 线程重命名、删除、归档、搜索、置顶或模型生成标题；
- 真实 Artifact contract、文件预览、编辑器、Diff、下载或后端产物接线；
- assistant-ui Cloud；
- Business API、用户账号、远程同步或多设备同步；
- production installer、bundle、自动更新或随包 Python/runtime 交付；
- 移动端或 Web 产品布局；
- 把 assistant-ui 的全部 Elements 或动画逐项复制到 Figma；
- 为本里程碑建立自动化 Code Connect 或 token generation pipeline。

Agent Server 可以保留本里程碑以外的既有能力，但验收路径只使用不会触发工具或审批的普通文本问题。若运行实际返回了本阶段不支持的 tool call 或 interrupt，Frontend 必须显示明确的 unsupported-state/error，而不能静默丢弃。

## 6. 产品与页面模型

### 6.1 顶层结构

~~~text
OpenDesign Desktop
└── AppShell
    ├── PrimarySidebar
    │   ├── SidebarHeader
    │   ├── PrimaryNavigation
    │   ├── SidebarContent
    │   └── SidebarFooter
    └── RouteOutlet
        └── WorkbenchPage
            ├── WorkbenchHeader
            └── WorkbenchBody
                ├── ConversationSurface
                └── ArtifactPane
~~~

这是一种 AppShell + navigation + route content + auxiliary pane 的工作台结构，不应实现为一个只能容纳三列的巨型组件。

### 6.2 PrimarySidebar

PrimarySidebar 是应用级导航容器，不是“线程列表 feature”。本里程碑只显示并实现：

- New Conversation；
- Thread History。

未来 Plugins、Settings、Projects 等能力应通过新增 Route、Feature 和 navigation item 接入，不重写 AppShell。未实现的未来入口本阶段不可显示为无效按钮。

Thread History 由 conversation feature 提供内容并由 AppShell 组合；PrimarySidebar 本身不拥有 thread 数据，也不直接调用 Agent Server。

### 6.3 WorkbenchPage

WorkbenchPage 是本里程碑唯一完整产品 Route。它负责组装 WorkbenchHeader、ConversationSurface 和 ArtifactPane，不把整个页面实现成 conversation component。

WorkbenchHeader 承载当前线程标题、页面级菜单和 ArtifactPane toggle。消息列表、生成状态和 Composer 不进入 Header。

### 6.4 ConversationSurface

~~~text
ConversationSurface
├── ThreadViewport
│   ├── EmptyState
│   └── MessageTimeline
│       └── MessageParts
└── ComposerDock
~~~

ConversationSurface 是稳定的 feature boundary，而不是单个巨型文件。未来工具调用、审批、任务状态和结果摘要都应作为 MessageParts 或时间线 item 扩展，仍属于中间区域。

### 6.5 ArtifactPane

ArtifactPane 只建立未来产物区域的布局和交互框架：

- 空状态；
- 展开与收起；
- resize handle；
- 不遮挡 ConversationSurface 的宽度约束。

ArtifactPane 不读取 Graph State，不展示工具日志、审批或任务状态，也不定义 artifact 数据模型。Conversation 和 artifacts feature 不得互相 import；它们由 WorkbenchPage 组合。

## 7. 设计系统与来源所有权

### 7.1 单一视觉系统

OpenDesign 是唯一视觉权威：

- OpenDesign 拥有 tokens、theme、组件视觉、AppShell 和产品组合；
- assistant-ui 拥有 Thread、Message、Composer、Runtime 等 AI 对话行为；
- shadcn/Base UI 提供项目维护的基础组件和 accessible primitive；
- Agent Server 拥有权威运行状态。

不能把 assistant-ui Design、assistant-ui Elements 和 OpenDesign 分成三套并列视觉系统。来源可以在代码目录和维护记录中明确，最终呈现必须使用 OpenDesign tokens。

### 7.2 Figma Page

继续使用已确认的七 Page 结构：

~~~text
01 · Cover
02 · Documentation
03 · Foundations
04 · Components
05 · Patterns
06 · UX Flows
07 · Screens
~~~

本 Spec 不重复 Figma migration 的资产数量、迁移和清理规则。Workbench MVP 只向这些 Page 增加真实产品内容：

| Page | Workbench MVP 内容 |
| --- | --- |
| Foundations | 本次实际使用且既有系统缺失的 semantic token、motion 或状态说明 |
| Components | Button、IconButton、Tooltip、Separator、ScrollArea、基础输入与反馈等实际缺失项 |
| Patterns | PrimarySidebar、ThreadHistoryItem、WorkbenchHeader、Message、Composer、StreamingText、ArtifactPane Shell |
| UX Flows | 冷启动到 ready、新对话到首个回答、切换历史线程、停止生成、失败与重试 |
| Screens | 启动中、空对话、流式回答、历史恢复、连接失败、ArtifactPane 展开 |

已有 OpenDesign mode 必须保留和复用。本里程碑只要求默认 Desktop theme 的完整 Screen 验收，不要求为每个 mode 复制全部 Screen。

### 7.3 Figma 表达边界

- `StreamingText` 在 Figma 表达 idle、streaming、completed 等关键状态，不绘制逐 token 动画帧；
- Graph、checkpoint、模型调用和进程 lifecycle 不作为产品 Screen 绘制；
- 关键启动和错误状态需要设计，因为它们是用户可见行为；
- 右侧只绘制 ArtifactPane 框架和空状态，不虚构文件预览；
- 组件必须优先复用现有资产，并绑定 Variables，不能为截图硬编码第二套值。

正式 Figma 写入前必须完成只读 inventory、library discovery、代码/Figma gap analysis 和 v1 scope lock。若发现 token 或组件冲突，先记录双方来源和明确裁决，再修改任何一侧。

## 8. assistant-ui 组件获取与代码归属

### 8.1 安装规则

所有 assistant-ui UI 文件必须通过官方 shadcn registry 命令获取。安装前使用官方 `view` 或 `--dry-run` 检查 manifest；安装后的真实路径、依赖和辅助文件以 registry 输出为准。不得手动复制文档代码、创建同名替代文件、移动 registry 文件或假设固定文件清单。

当前目录职责固定为：

~~~text
src/components/
├── ui/                         # OpenDesign/shadcn/assistant-ui Design 基础 UI
└── assistant-ui/
    ├── elements/              # registry 安装的 assistant-ui Elements/AUI
    └── utils/                 # 仅 registry 实际生成时存在
~~~

例如 Thread 和 StreamingText 应通过对应的 `npx shadcn@latest add "@assistant-ui/..."` 命令安装；具体文件名和路径不在本 Spec 中手工复制。assistant-ui 官方示例当前使用 `components/assistant-ui/elements/thread.aui.tsx`，但本仓库仍以安装 manifest 与 `components.json` alias 解析结果为最终依据。

### 8.2 产品组合与 registry 文件分离

registry 文件负责 assistant-ui primitive 的官方组合和行为。OpenDesign 产品语义留在 `features/conversation/ui`，例如 ConversationSurface、Workbench EmptyState 和产品级 Composer composition。产品 feature 不应把 registry 文件搬入自己目录，也不应直接修改 registry 目录来承载 Workbench route 逻辑。

`StreamingText` 的行为遵循 assistant-ui Element，视觉通过 OpenDesign tokens 和允许的 composition/customization 接入。

## 9. Frontend 目标边界

目标结构按职责表达如下；只有存在实际内容时才创建目录：

~~~text
src/
├── app/
│   ├── providers/
│   ├── shell/
│   │   ├── app-shell.tsx
│   │   └── primary-sidebar/
│   └── routes/
│       └── workbench/
├── features/
│   ├── conversation/
│   │   ├── api/
│   │   ├── runtime/
│   │   ├── ui/
│   │   └── __tests__/
│   └── artifacts/
│       ├── ui/
│       └── __tests__/
├── components/
│   ├── ui/
│   └── assistant-ui/
└── testing/
~~~

依赖方向必须保持 `app -> features -> shared`：

- app 负责 Provider、Shell、Route 和 cross-feature composition；
- conversation feature 负责对话 API adapter、runtime integration 和产品 UI；
- artifacts feature 本阶段只负责 ArtifactPane 框架；
- shared components 不 import app 或 feature；
- conversation 与 artifacts 不互相 import；
- 不为目标树中的空分类提前创建目录。

本 Spec 规定职责而不是要求一次性保留旧目录或文件名。现有实现如何迁移、复用或删除由后续 Plan 在核对当前改动后逐文件决定。

## 10. LangChain React Runtime

### 10.1 固定选择

Conversation runtime 固定使用 assistant-ui 官方 [LangChain React Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)：

~~~text
AssistantRuntimeProvider
└── useStreamRuntime()
    └── @langchain/react useStream()
        └── OpenDesign Agent Server / LangGraph API
~~~

使用的核心 package 为：

- `@assistant-ui/react`；
- `@assistant-ui/react-langchain`；
- `@langchain/react`；
- `@langchain/langgraph-sdk`。

不得在本实现中改用 `useLangGraphRuntime`，也不得自行编写平行的 `stream`、`create`、`load` 或消息累积协议。

### 10.2 Runtime 配置

Runtime 通过经过校验的本地连接信息创建：

~~~tsx
const runtime = useStreamRuntime({
  apiUrl: runtimeConfig.agentServerUrl,
  assistantId: runtimeConfig.assistantId,
  unstable_threadListAdapter: agentServerThreadListAdapter,
});
~~~

该代码仅表达 contract，不规定最终文件实现。`cloud` 必须省略；`messagesKey` 默认使用 `messages`，只有 Agent Server Graph State 明确采用其他键时才双方一致配置。

`AssistantRuntimeProvider` 必须覆盖需要共享线程 runtime 的 PrimarySidebar 和 Workbench Route。Conversation component、Sidebar 和普通 Zustand store 都不得维护第二份 messages、selected thread、run 或 checkpoint state machine。

### 10.3 本地线程列表兼容层

assistant-ui 官方页面稳定展示的跨会话线程持久化方案是 Assistant Cloud，但本产品明确不使用 Cloud。当前 `@assistant-ui/react-langchain` package 提供 `unstable_threadListAdapter` 以替换 Cloud-backed thread list adapter，因此采用一个隔离的 Agent Server adapter：

~~~text
RemoteThreadListAdapter
├── list       -> Agent Server thread search
├── initialize -> Agent Server thread create
├── fetch      -> Agent Server thread get
└── generateTitle -> deterministic local title + thread metadata update
~~~

因为接口带有 `unstable_`：

- 只允许 `features/conversation/runtime` 或 `api` 中的单一兼容层接触它；
- UI component 不 import adapter；
- 依赖版本需要锁定并在升级前检查官方 changelog、type 和 contract test；
- adapter 变化不能迫使 AppShell、Sidebar 或 ConversationSurface 重写。

Thread 创建的具体时机交给 assistant-ui remote thread runtime。Sidebar 只触发官方 New Thread 行为；adapter 在 runtime 请求 `initialize` 时创建 Agent Server thread，不额外建立一套手工时序。

### 10.4 Runtime 能力使用范围

本阶段启用：

- stream messages；
- thread history hydration；
- new/list/switch thread；
- Cancel button 对应的 `useStream().stop()`；
- `useLangChainError()` 对应的运行或 hydration error；
- Markdown 和 StreamingText message rendering。

本阶段不调用 tools、interrupts、custom state、subagent/subgraph view、Generative UI、media 或 attachment adapter。Runtime 支持某能力不代表 OpenDesign 已实现该产品能力。

## 11. 状态所有权

| 状态 | 权威 owner | Frontend 中的处理 |
| --- | --- | --- |
| child process、readiness、port、启动错误 | Tauri Core | 通过 typed IPC 投影为 AppBootstrap 状态 |
| thread、run、checkpoint、Graph messages | Agent Server/LangGraph | 由 `useStream`/assistant-ui 读取和呈现 |
| thread list presentation、composer、streaming presentation | assistant-ui Runtime | 在 Provider 范围内使用官方 primitive/hook |
| Sidebar 展开、ArtifactPane 展开和宽度 | React local/app UI state | 保持局部，不写入 Agent state |
| model、Provider 凭据和运行配置 | Agent Server 自己的本地配置 | 不发送给 Frontend |

一个层可以显示另一个 owner 的状态，但不能复制成第二权威来源。连接恢复后必须重新读取 Agent Server thread state，不能用 localStorage、Zustand 或 Tauri state 猜测消息历史。

## 12. Thread 行为

本里程碑支持：

- 创建新线程；
- 按最近更新时间列出线程；
- 切换线程；
- 在已有线程中继续发送；
- 重启应用后恢复线程列表和历史消息。

标题优先使用 Agent Server thread metadata 中的有效标题；不存在时，将首条用户消息规范化为空白分隔的单行文本并截断为最多 48 个 Unicode grapheme，超出时添加省略号。该 deterministic helper 在 adapter boundary 中复用并测试，不请求模型生成标题。

本阶段不显示 rename、delete、archive、search 或 pin 操作。adapter 即使为兼容 interface 实现了额外方法，也不能因此在产品 UI 中暴露这些能力。

## 13. 启动与通信流程

### 13.1 运行边界

~~~text
Tauri Core
├── local Agent Server lifecycle
├── readiness / exit detection
└── typed IPC connection snapshot
          |
          v
Desktop Frontend
├── AppBootstrap
├── LangChain React Runtime
└── assistant-ui UI
          |
          v  LangGraph SDK / HTTP
Agent Server
├── Graph / model run
├── thread / checkpoint
└── streaming messages
~~~

Tauri 不是 chat proxy。进入 ready 后，Frontend 通过官方 LangGraph transport 直接连接 Agent Server；Tauri 不检查、转发或解释消息内容。

### 13.2 配置边界

- Tauri 只读取启动进程和 readiness 所需的 launcher 配置；
- Agent Server 自己读取模型、Provider、credential 和运行配置；
- Frontend 只获得安全的 `agentServerUrl`、`assistantId` 和生命周期状态；
- API key、raw command、environment value、control token 和不必要的本地路径不得进入 Frontend state、UI 或普通日志；
- 本阶段没有 Settings Route，配置错误只能通过修改本地配置并重试解决。

### 13.3 启动状态

~~~text
Booting
  -> StartingAgentServer
  -> WaitingForReadiness
  -> Ready
~~~

失败类别至少保留：

~~~text
InvalidLauncherConfig
SpawnFailed
ReadinessTimeout
ServerExited
ConnectionLost
RunFailed
UnsupportedAgentState
~~~

进入 Ready 前不创建 `useStreamRuntime`。AppShell 可以呈现，但 Thread History 和 Composer 必须处于不可交互的 loading/disabled 状态。错误区域提供安全说明和“重试启动”，不提供设置入口，也不无限自动重启。

### 13.4 首次回答

~~~text
App open
  -> Tauri starts Agent Server
  -> readiness succeeds
  -> Frontend mounts ConversationRuntimeProvider
  -> user submits text through runtime.thread.append
  -> useStream submits to Agent Server
  -> Graph updates state.values.messages
  -> assistant-ui renders streaming Markdown/StreamingText
~~~

### 13.5 中断与恢复

- 用户主动停止使用官方 `useStream().stop()`；
- Server 在回答中退出时，保留当前已经显示的内容并禁用 Composer；
- 重新 ready 后重新加载当前 thread 的权威 Graph State；
- 不自动重新提交最后一条用户消息，以免重复运行；
- 用户明确触发 retry 后才通过官方 Runtime 重新运行；
- 关闭应用时，Tauri 只终止自己启动并确认归属的 Agent Server process tree。

## 14. 错误呈现

错误由实际 owner 分类，再转换为安全的 UI 表示：

- lifecycle/config/readiness error 由 Tauri 产生；
- transport、hydration 和 run error 由 LangGraph/useStream 产生；
- Frontend 负责将 error category 映射为可理解的标题、说明和允许的 recovery action；
- `useLangChainError()` 返回 `unknown`，必须在使用点安全 narrow；
- user message 与 technical diagnostic 分离；
- error UI 使用 `role="alert"` 或合适的 live region；
- 不把不同 owner 的失败压成一个无类别的通用字符串。

可恢复边界应靠近 AppBootstrap 或 ConversationSurface，不只依赖一个覆盖全应用的 ErrorBoundary。

## 15. Markdown、StreamingText 与安全渲染

- assistant message text 使用 `@assistant-ui/react-markdown` 对应的官方 Markdown primitive/renderer；
- StreamingText 通过 assistant-ui registry Element 安装并接入 assistant message part；
- 不维护第二套 Markdown renderer；
- raw HTML 默认禁用；
- link、image 和 URL protocol 使用 allowlist/sanitization；
- streaming rendering 使用官方 memoization/accumulation 机制，不能每个 token 重建整棵富文本树；
- `prefers-reduced-motion` 下禁用或降低 shimmer/streaming motion，但不隐藏内容状态。

## 16. Desktop 布局与可访问性

本阶段是 Desktop-first：

- 主要验收 viewport 为 `1440 × 900`；
- 最低验收 viewport 为 `1024 × 720`；
- 不实现移动端布局；
- PrimarySidebar 默认可见并可收起；
- 在主要 viewport 中 ArtifactPane 默认以空框架显示并可收起；
- 在最低 viewport 或不足以保证 Conversation 可读宽度时 ArtifactPane 默认收起；
- resize 必须有最小/最大约束，不能将 Composer 或消息正文压到不可用；
- Composer 固定在中间区域底部，消息 viewport 独立滚动；
- streaming 时用户主动离开底部后不能强制把滚动位置拉回；
- 所有交互可通过键盘访问，Tab 顺序匹配视觉顺序；
- focus ring 清晰可见，颜色不是唯一状态信号；
- loading、error 和动态状态向辅助技术提供合适说明。

ArtifactPane 展开和宽度本阶段属于当前 session 的 UI state，不要求跨应用重启持久化。

## 17. Figma 交付物

Workbench MVP 的 Figma 交付至少包括：

1. Workbench layout Pattern；
2. PrimarySidebar Pattern 与 New Conversation/Thread History 状态；
3. Message、Composer 和 StreamingText Patterns；
4. ArtifactPane Shell Pattern；
5. 冷启动、首次回答、线程切换、停止、失败/重试 UX Flow；
6. 启动中、空对话、流式回答、历史恢复、连接失败和 ArtifactPane 展开 Screen；
7. 每个新增或修改 component/pattern 的 Variables binding、variant/state 和用途说明；
8. 关键 Page 的结构 metadata 与视觉 screenshot 验证结果。

Figma Screen 是产品设计规范，不是 runtime capability 证据。若代码尚未实现某个 Screen，必须在实施报告中保持“未实现”或“部分实现”表述。

## 18. 测试与验证策略

### 18.1 Frontend unit/component

- AppBootstrap 的 booting、ready 和各类 failure；
- AppShell、PrimarySidebar 和 ArtifactPane 的展开/收起/resize；
- Conversation empty、loading、streaming、stopped 和 error state；
- title fallback 的 whitespace normalization、Unicode grapheme truncation 和 ellipsis；
- error normalization 与 accessible alert；
- keyboard、focus 和 reduced-motion 行为；
- registry component integration 通过可见行为测试，不复制其内部实现测试。

### 18.2 Runtime/adapter integration

- RemoteThreadListAdapter 的 list、initialize、fetch 和 title metadata contract；
- create、switch、continue 和 history hydration；
- Graph State `messages` 到 assistant-ui message projection；
- stop、connection loss、reconnect 和 explicit retry；
- 不产生第二份 selected-thread 或 message store。

### 18.3 Tauri

- launcher config validation；
- spawn 与 readiness success；
- invalid config、spawn failure、timeout 和 unexpected exit；
- ownership/control token 校验；
- shutdown 只终止 owned process tree；
- IPC payload、response 和 error 的 runtime-safe representation。

### 18.4 E2E 与真实 smoke test

自动化 E2E 使用 deterministic test Agent 验证：

1. 应用启动并进入 ready；
2. 新建线程并收到流式文本；
3. 创建第二线程并来回切换；
4. 重启应用后恢复两个线程和消息；
5. stop 与连接失败状态可恢复。

最终另行执行一次使用本地真实模型配置的手动 smoke test，证明打开 OpenDesign 后能完成一次真实普通文本回答。自动化 test Agent 通过不能替代该 smoke test；真实 smoke test 也不能替代 deterministic tests。

### 18.5 规范命令

实施完成后只报告实际运行的命令。预期至少覆盖：

~~~powershell
cd apps/desktop
npm run typecheck
npm test
npm run build
~~~

~~~powershell
cd apps/desktop/src-tauri
cargo check
cargo test
~~~

~~~powershell
cd apps/backend/agent-server
uv run python -m pytest -q
~~~

文档改动在仓库根目录执行：

~~~powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
~~~

完整 `cargo test` 若仍出现已知 `0xc0000139 STATUS_ENTRYPOINT_NOT_FOUND`，必须如实记录为限制，不能声称 Tauri suite 全部通过。

## 19. 验收标准

### 19.1 产品路径

- [ ] 打开受支持的本地 Desktop 开发运行环境后，Tauri 自动启动 Agent Server 并进入 Ready；
- [ ] 无 Settings 页面或手工先启动 Agent Server 的用户前置步骤；
- [ ] 用户能创建至少两个 thread、切换并分别继续对话；
- [ ] 普通文本问题得到真实后端的增量流式回答；
- [ ] Stop 控件调用 `useStream().stop()` 并结束当前客户端运行；
- [ ] 重启应用后 thread list 和 message history 可恢复；
- [ ] 启动失败、连接中断和运行失败都有明确且安全的恢复入口；
- [ ] 不支持的 tool/interrupt state 不会被静默隐藏。

### 19.2 UI 框架

- [ ] PrimarySidebar 是全局可增长导航容器，而不是只服务 Thread History 的专用 layout；
- [ ] WorkbenchPage 通过 RouteOutlet 进入 AppShell；
- [ ] ConversationSurface 保持主工作区域；
- [ ] ArtifactPane 可以展开、收起和 resize，但没有真实 artifact 接线；
- [ ] `1440 × 900` 与 `1024 × 720` 下无不可用裁切或水平溢出；
- [ ] Composer、消息滚动、focus 和 keyboard path 可用；
- [ ] Figma 关键 Screen 与实现使用相同 OpenDesign tokens 和状态语义。

### 19.3 assistant-ui

- [ ] Runtime 使用 `@assistant-ui/react-langchain` 的 `useStreamRuntime`；
- [ ] 未引入 assistant-ui Cloud 或 private chat protocol；
- [ ] Thread、StreamingText 和其他 registry 组件由官方命令安装，真实文件与 manifest 一致；
- [ ] OpenDesign 产品 composition 与 registry 文件保持目录和职责分离；
- [ ] `unstable_threadListAdapter` 被隔离并有 contract test；
- [ ] 没有第二份 messages、selected thread、run 或 checkpoint store。

### 19.4 范围控制

- [ ] 没有 Settings、Plugins、Projects、附件、语音、模型选择器或工具审批 UI；
- [ ] 没有真实 Artifact contract 或文件预览；
- [ ] 没有把旧 Figma migration 的完成状态当作未经验证的前提；
- [ ] 没有把 Spec、mock 或单次工具调用描述为已实现能力；
- [ ] production packaging 仍明确属于后续工作。

## 20. 风险与应对

| 风险 | 应对 |
| --- | --- |
| `@assistant-ui/react-langchain` 与 `unstable_threadListAdapter` API 变化 | 隔离 adapter、锁定版本、升级前核对官方文档/type/changelog、运行 contract test |
| Figma migration 尚未真正完成 | 实施第一步只读核实七 Page、Variables、Styles 和组件状态，不满足则先完成独立 migration work |
| 当前未提交代码与目标架构重叠 | Plan 逐文件核对并保留用户改动；不按旧目录树批量覆盖 |
| Agent Server 启动成功但模型配置无效 | readiness 与首次 run error 分开；模型错误由 Agent Server 分类，不伪装成 process error |
| 中途断线导致重复回答 | 不自动重发最后一条消息；恢复权威 state 后由用户明确 retry |
| 空 ArtifactPane 被误认为已接通 | 统一空状态和文档标签，验收明确无 artifact contract/data |
| 自动化真实模型测试不稳定 | 自动化使用 deterministic Agent，另做一次真实模型 smoke test |
| 开发启动路径被误当作 production packaging | Spec、状态和交付报告持续注明 installer/bundle 不在范围 |

## 21. 交付物

实施完成时应交付：

1. 经验证的 OpenDesign Figma Workbench Patterns、Flows 和 Screens；
2. 与设计对应的 Desktop AppShell、PrimarySidebar、WorkbenchPage、ConversationSurface 和 ArtifactPane 框架；
3. assistant-ui LangChain React Runtime 与本地 Agent Server thread adapter；
4. Tauri 到 Frontend 的 Agent lifecycle/readiness 接线；
5. 普通文本真实流式回答和跨重启 thread/message 恢复；
6. deterministic tests、真实模型 smoke test 和 Figma 验证结果；
7. 对当前状态、Desktop 架构、setup/testing 和 Changelog 的必要长期文档更新；
8. 已知限制与未完成范围清单。

## 22. 实施门禁

本 Spec 已通过书面审阅。实施必须遵循独立的 [Workbench MVP Implementation Plan](../plans/2026-08-29-opendesign-workbench-mvp.md)，先核对当前工作树与 Figma migration 状态，再按可验证、可回滚的任务推进；Plan 本身不证明 Figma 或代码已经实现。
