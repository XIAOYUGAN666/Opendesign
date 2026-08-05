# OpenDesign Desktop Host assistant-ui 手动设置与 LangChain 任务基础设计

日期：2026-08-04  
状态：初步设计（关键产品决策已确认，待实施前评审）

## 1. 决策摘要

Desktop Host 从空的 `apps/desktop-host/src/` 重新建立前端。遗留 `Legacy-src/` 仅用于后续梳理待恢复的用户可见能力；新实现不得导入、复制或以其代码结构为依据。

首期采用 assistant-ui 的手动设置路径、`@assistant-ui/react-langchain` 的 `useStreamRuntime()`，以及 Agent Server 驱动的 `RemoteThreadListAdapter`。任务列表直接显示本地 Agent Server 中所有已有 LangGraph threads，不运行 Assistant Cloud，也不在前端保存任务目录、消息或 checkpoint 的副本。

产品中将 LangGraph thread 呈现为“任务”：一个工程任务一对一对应一个 Agent Server `thread_id`。

已确认的任务移除策略：

- 常规移除操作为归档，可恢复且不改动 checkpoint。
- 永久删除是危险操作，必须二次确认，并删除 Agent Server thread 及其持久化状态。

## 2. 目标与非目标

### 2.1 目标

1. 在新 `src/` 建立可构建、严格类型检查的 React 19 + Vite 前端入口。
2. 按 shadcn/ui 手动设置 React、Tailwind CSS v4、Base UI 风格组件和 assistant-ui registry。
3. 以一个 `useStreamRuntime()` 连接本地 LangGraph Agent Server 的 `agent` assistant。
4. 通过 Agent Server Threads API 列出、创建、重命名、归档、取消归档和永久删除所有已有 threads。
5. 在任务切换后，使用同一个 `thread_id` 恢复消息、运行、checkpoint 和 interrupt/resume 上下文。
6. 使用 Streamdown 作为唯一的 AI Markdown 流式 renderer。
7. 为 Runtime、任务目录适配器、首条消息身份、可访问性和错误路径建立可重复的测试。

### 2.2 非目标

本期不实现或不重建：

- Assistant Cloud、第二个消息后端、前端消息数据库或 checkpoint store；
- 自定义 assistant-ui runtime、前端 Agent 状态机、`ThreadHistoryAdapter`；
- 线程搜索、标签、文件夹、排序、checkpoint 时间旅行、跨用户隔离；
- MCP 进程生命周期、模型选择、设置、插件管理、todos/subagents 和完整 HITL 面板；
- 对遗留实现的迁移、复制或兼容层。

这些能力以后按各自 feature 重新设计；本期只提供它们将依赖的任务和运行时基础。

## 3. 外部事实源与前提

- 产品事实源规定“Engineering Task”与 LangGraph thread 一对一对应，Desktop Host 只展示意图、会话和运行状态，不执行工具或 Agent 编排。
- Agent Server 是 thread、消息、run、checkpoint 和 interrupt/resume 的唯一事实源；Tauri 只负责本地 MCP 生命周期控制面。
- Agent Server 必须提供可访问的 Threads API。跨服务重启是否保留任务，取决于后端配置的持久化 checkpointer；前端不补建持久化机制。
- 当前安装的 `@assistant-ui/react-langchain` 已在 `useStreamRuntime()` 内组合远程线程列表 runtime，并公开 `unstable_threadListAdapter` 接缝。该接缝是版本敏感的，必须以精确依赖版本和契约测试保护。

## 4. 手动设置顺序

### 4.1 React、TypeScript 与应用壳

以 Vite React 为桌面渲染层，不引入 Next.js、RSC 或第二个路由/UI 框架。`tsconfig` 保持 `strict: true`，并在 Vite、Vitest 和 TypeScript 中统一 `@/* -> src/*`。

当前 `package.json` 中使用的 `latest` 不能作为运行时边界。实施时应将 React 和 assistant-ui/LangChain 集成面固定为已经通过测试的明确版本；升级这些包必须重新执行第 10 节的运行时兼容测试。

### 4.2 shadcn/ui、Tailwind 与 assistant-ui registry

沿用项目的 Base UI shadcn 风格，保留 `rsc: false`。`components.json` 增加官方 style-aware registry：

```json
{
  "registries": {
    "@assistant-ui": "https://r.assistant-ui.com/styles/{style}/{name}.json"
  }
}
```

通过 registry 将 `Thread`、`ThreadList` 及所需基础组件安装为仓库维护的源码，放入 `components/ui/` 和 `components/assistant-ui/`。安装后的 text part 必须接入 Streamdown；不得并行维护 react-markdown 或另一套流式 Markdown renderer。

Tailwind CSS v4 的 source 配置必须包含 Streamdown 和已启用的插件。模型文本和外链继续使用 Streamdown 的安全 allowlist，不使用 `dangerouslySetInnerHTML`。

### 4.3 Agent Server 运行时端点

assistant-ui 安装文档中为 Next.js 展示的 `/api/...` 后端路由不适用于本应用。本应用使用 `@langchain/react` 的官方 Agent Server 连接：

- `VITE_LANGGRAPH_API_URL`：本地 Agent Server URL；
- `VITE_LANGGRAPH_ASSISTANT_ID`：首期固定为 `agent`，但仍经集中配置导出；
- `config/env.ts`：在应用启动时验证 URL、assistant ID 和开发/生产所需环境变量。

React 组件不直接读取 `import.meta.env`，也不在组件中构造裸请求或 SDK client。

## 5. 目标目录与依赖方向

只创建已有实际职责的目录：

```text
apps/desktop-host/src/
├── app/
│   ├── app.tsx
│   └── providers/app-providers.tsx
├── components/
│   ├── assistant-ui/
│   │   ├── thread.tsx
│   │   ├── thread-list.tsx
│   │   └── streamdown-text.tsx
│   └── ui/                         # 由 shadcn 安装且由项目维护
├── config/env.ts
├── features/tasks/
│   ├── api/agent-server-client.ts
│   ├── api/agent-server-thread-list-adapter.ts
│   ├── components/task-runtime-provider.tsx
│   ├── components/task-sidebar.tsx
│   ├── components/task-workspace.tsx
│   └── types/task-thread.ts
├── lib/utils.ts
├── testing/setup.ts
├── index.css
└── main.tsx
```

`app/` 只装配 provider 和 task feature；`components/` 仅包含没有任务业务语义的通用组件；任务目录、Agent Server adapter 和任务工作区全部留在 `features/tasks/`。共享层不得导入 feature，feature 不得导入 `app/`，feature 之间不得直接导入。

首期不创建空的 `assets/`、`hooks/`、`stores/`、`types/`、`utils/` 等目录。assistant-ui 的会话状态保持在 runtime 内，不能放入 Zustand。

## 6. Runtime 与身份契约

`TaskRuntimeProvider` 是唯一创建 runtime 的位置：

```tsx
const runtime = useStreamRuntime({
  apiUrl: appConfig.langGraphApiUrl,
  assistantId: appConfig.langGraphAssistantId,
  unstable_threadListAdapter: taskThreadListAdapter,
});
```

它用一个 `AssistantRuntimeProvider` 包裹 task workspace。本项目选择不在外层再包 `useRemoteThreadListRuntime()`：`useStreamRuntime()` 已经以 `allowNesting: true` 组合它，外层包装在当前版本可以作为兼容嵌套工作，但不会增加能力，且会让 thread ownership 更难审计。当前 `useRemoteThreadListRuntime()` 的 `runtimeHook` 也不接收 `{ threadId }` 参数；内层 runtime 从活动 `threadListItem.externalId` 注入 `useStream` 的 `threadId`。因此本期只采用直接传入 `unstable_threadListAdapter` 的组合。不得创建第二个 `useStreamRuntime()`，不得用 Zustand/Context 镜像当前 `thread_id`、消息、run 或 checkpoint。

对已初始化或历史任务，以下值必须完全相等：

```text
RemoteThreadMetadata.remoteId
  == RemoteThreadMetadata.externalId
  == Agent Server thread.thread_id
  == LangChain stream threadId
  == run 的 configurable.thread_id
```

assistant-ui 在新建任务时使用的临时本地 ID 只能停留在 assistant-ui 内部。它绝不能被发送到 Threads、Runs、State、approval、interrupt/resume 或 Tauri API。

首次发送必须以自动化测试先验证当前依赖版本的初始化顺序：如果 runtime 已保证 adapter 初始化后再启动 run，不增加额外协调代码；如果不保证，只在 composer 提交边界实现一个局部、可重试的单次初始化协调器。该协调器只处理同一次 submit 的顺序和并发合并，不持久化 ID、不轮询、不设置硬编码等待时间、不创建私有 runtime。

## 7. Agent Server 任务目录适配器

`agent-server-client.ts` 是唯一预配置 `@langchain/langgraph-sdk` Client 的位置。`agent-server-thread-list-adapter.ts` 实现当前安装版本所需的 `RemoteThreadListAdapter` 合同，并只调用该 client 的 `threads` API。

### 7.1 目录范围与分页

- `list()` 调用 `client.threads.search()`，按服务端更新时间倒序分页，列出本地 Agent Server 的所有 threads。
- 不传 `graphId` 搜索条件：当前已安装 SDK 的 `threads.search()` 不支持该参数，且本机 Agent Server 首期只暴露 `agent`。
- adapter cursor 是对 UI 不透明的分页令牌；UI 通过 assistant-ui 的 `LoadMore` primitive 消费，不自行解析 offset。
- 现有 threads 缺失 OpenDesign metadata 时仍显示为普通、未归档任务。

若未来一个 Agent Server 承载多个图或多个用户，必须以独立设计引入服务端授权与 metadata 过滤，不能在前端猜测 graph 归属。

### 7.2 Metadata 映射

只使用 namespaced metadata，且每次 patch 保留未知字段：

```ts
type OpenDesignTaskMetadata = {
  opendesign_title?: string;
  opendesign_archived?: boolean;
};
```

映射规则：

- `remoteId`、`externalId` 均为 `thread_id`；
- `opendesign_archived === true` 映射为 assistant-ui `archived`，否则 `regular`；
- title 优先取 `opendesign_title`，无值时由 UI 显示稳定的本地回退标题；
- rename 只 patch `opendesign_title`；自动标题若需要，必须是确定性本地文本提取，不能额外启动模型 run；
- archive/unarchive 只 patch `opendesign_archived`；
- `lastMessageAt` 取服务端可靠的更新时间字段，缺失时不伪造时间。

### 7.3 生命周期

| 用户动作 | 适配器行为 | 后端结果 |
| --- | --- | --- |
| 打开应用 | search 已有 threads | 不创建 thread、不启动 run |
| 新建任务 | assistant-ui 切换到空任务 | 不创建 thread |
| 首次发送 | initialize/create 一次 | 创建一个 `thread_id`，随后同 ID 启动 run |
| 选择历史任务 | fetch/选择现有 `externalId` | 恢复该任务最新 graph state |
| 重命名 | patch metadata | 任务标题跨刷新保留 |
| 归档/取消归档 | patch metadata | 保留所有 checkpoint |
| 永久删除 | `threads.delete(threadId)` | 删除服务端 thread；404 视为幂等成功 |

永久删除 UI 必须明确说明其不可恢复后果，并在调用前要求确认。非 404 的服务端错误必须保留 cause 和诊断上下文，转为可重试的用户状态；不能悄悄吞掉。

## 8. 用户界面与状态边界

`TaskWorkspace` 在 app 层组合 `TaskSidebar`、线程列表和 `Thread`。任务列表通过 assistant-ui primitives 显示常规/归档任务、加载更多、重命名、归档、恢复和删除；所有键盘行为、焦点移动、aria label、loading、空状态和错误状态属于组件契约。

消息区使用官方 `Thread` primitives 和 Streamdown text part，呈现 assistant-ui runtime 暴露的 messages、运行状态和错误。首期不重建模型选择、MCP 控制、工具执行、HITL 或 agent 编排 UI。

组件私有的对话框开关、输入框内容和确认状态使用局部 React state。Zustand 只在以后出现跨 feature 的应用状态时才引入，不能承载任务目录、server cache 或 assistant-ui 会话状态。

## 9. 质量、测试和可观测性

在实际功能代码之前补齐项目标准：ESLint、Prettier、独立 `typecheck`、Vitest + Testing Library + jsdom、生产构建命令；后续接入 Playwright 的最小桌面关键路径测试。测试 setup 迁入 `src/testing/setup.ts`，并与 Vite alias 一致。

至少覆盖：

1. 环境配置缺失或非法时应用在启动点给出可诊断错误。
2. adapter 对 search、分页、legacy metadata、rename、archive、unarchive、delete 404、非 404 错误的合同映射。
3. 应用启动与“新建任务”均不创建服务端 thread。
4. 首次 Enter/点击发送只创建一个 thread、只启动一次 run，且四处 thread ID 相等。
5. 历史任务切换、消息恢复和继续发送不创建新 thread。
6. 归档不删除 checkpoint；永久删除必须经确认后调用 delete。
7. ThreadList、composer、确认对话框和错误/加载状态可以通过键盘及语义角色操作。
8. Streamdown 渲染不接受未经处理的原始 HTML 或不安全链接。

测试不得依赖真实模型、MCP、外网、sleep 或机器硬耗时阈值。adapter 合同测试可使用受控 SDK client fake；组件/端到端测试通过真实请求边界使用可控 transport 或 MSW，而不是普遍 mock `fetch`。

## 10. 实施顺序与验收

1. 建立 React、Tailwind、shadcn、assistant-ui registry、lint/format/test 基线并通过空应用构建。
2. 安装/调整 assistant-ui Thread、ThreadList 和 Streamdown 组件，完成静态可访问 UI。
3. 实现验证过的环境配置和单例 Agent Server Client。
4. 先写 adapter 合同测试，再实现全部 thread 目录操作与分页。
5. 接入唯一 Runtime Provider，并先验证历史任务的选择、恢复和继续发送。
6. 以黑盒方式验证新任务首次发送的单 ID 不变量；仅在证明当前版本需要时增加局部提交协调。
7. 加入归档/删除确认、错误显示和 Playwright 关键路径。
8. 执行 lint、format check、typecheck、相关 Vitest、Playwright 和 `npm run build`；只在真实执行后记录结果。

本期完成的最低验收条件：

- 重启 Desktop Host 后，任务列表可从 Agent Server 显示全部已有 threads；
- 用户可打开任一任务并在原 `thread_id` 上继续对话；
- 新任务首条消息不存在双 thread 或错绑 thread；
- 归档可恢复，永久删除有确认且真实删除服务端任务；
- Desktop Host 不获得工具执行、MCP 生命周期、Agent 编排或自定义消息持久化职责。

## 11. 文档收敛

实施完成并通过验证后，才更新 `docs/current-architecture.md`、Desktop Host 上下文和测试文档，把任务目录标记为已完成。当前历史线程目录文档包含与当前 SDK 不一致的 `search({ graphId })` 假设；该文档只能作为历史记录，不能作为实现来源。

## 12. 参考资料

- <https://www.assistant-ui.com/docs/installation>
- <https://ui.shadcn.com/docs/installation/vite>
- <https://www.assistant-ui.com/docs/runtimes/langchain>
- <https://www.assistant-ui.com/docs/runtimes/langgraph/threads#custom-thread-list>
- <https://www.assistant-ui.com/docs/runtimes/concepts/threads>
- <https://github.com/assistant-ui/assistant-ui/tree/main/examples/with-langchain>
- <https://docs.langchain.com/langsmith/agent-server#persistence>
- <https://docs.langchain.com/langsmith/agent-server-api/threads/search-threads>
