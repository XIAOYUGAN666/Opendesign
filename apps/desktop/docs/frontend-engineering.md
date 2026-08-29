# Desktop Frontend 工程规范

状态：已接受的目标工程规范；现有代码未满足的部分属于迁移约束，不应冒充当前事实。

最后复核：2026-08-28

## 作用域与职责

本文适用于 <code>apps/desktop/src/**</code> 的 React/Vite Renderer。Frontend 负责用户意图输入、assistant-ui thread/message/run presentation、model/connector 状态展示与 HITL resume submission。

Frontend 不执行 model/tool，不监督 process，不直接访问工程软件，不拥有 LangGraph checkpoint/thread/run/interrupt/resume，不实现 FastAPI business rule，也不复制 Tauri/Agent/Provider 的权威 state。

当前实现事实见[Desktop 架构](architecture.md)；具体的未来页面模型、AppShell、Route、Feature 与 Workbench 组合见[Frontend 目标架构](frontend-target-architecture.md)。本页只保存适用于所有 Frontend 代码的通用工程目标。新增和修改代码应向这些规则收敛；未触及的 legacy code 可以存在，但不能作为新实现模板。

## 固定技术栈

- Desktop runtime：Tauri v2。
- UI：React 19。
- language/build：TypeScript、Vite。
- style：Tailwind CSS v4。
- base component：shadcn/ui + Base UI。
- AI interaction：assistant-ui。
- Markdown：react-markdown，经 <code>@assistant-ui/react-markdown</code> 接入。
- application client state：Zustand。
- unit/integration test：Vitest + Testing Library + jsdom。

未经明确架构决策，不得并行引入第二套 UI framework、CSS-in-JS、build system、Markdown renderer、global state library、unit-test stack 或 private AI UI runtime。form、runtime validation、server cache、E2E 和 error tracking library 必须解决明确问题，并避免同类方案并存。

## 工程基础

- TypeScript 必须保持 strict；不得用 any、无依据 assertion 或关闭 check 绕过 contract。
- TypeScript 只提供 build-time check。network、IPC、persistence、user/model input 等 runtime data 必须验证。
- 使用 ESLint 执行 JavaScript/TypeScript/React quality、naming 与 import boundary。
- 使用 Prettier 统一 format；CI/checker 是最终门禁，editor format-on-save 只前移反馈。
- Vite、TypeScript、Vitest 和 Storybook 的 <code>@/* -> src/*</code> alias 必须一致。
- file/directory 使用 kebab-case；component export 使用 PascalCase；hook 使用 useXxx。
- test file 使用 .test.ts(x) 或 .spec.ts(x)，置于最近作用域的 __tests__/。
- lint、format、typecheck、related test 和 production build 只能报告实际执行结果。
- Git hook 可前移快速检查，但不能替代 CI 或 completion verification。

未在当前 package 中配置的 ESLint、Prettier、Husky 或 CI 能力必须表述为目标，不得在状态文档写成已执行。

## 目录与依赖方向

目标结构：

~~~text
src/
├── app/
├── assets/
├── components/
├── config/
├── features/
│   └── <feature>/
│       ├── api/
│       ├── assets/
│       ├── components/
│       ├── hooks/
│       ├── stores/
│       ├── __tests__/
│       ├── types/
│       └── utils/
├── hooks/
├── lib/
├── stores/
├── testing/
├── types/
└── utils/
~~~

只创建有实际内容的目录。

- app/ 负责 application composition、provider、route 和 cross-feature integration，不承载具体 business feature。
- code 默认放在最接近使用位置的 feature；只有真实、稳定的跨 feature 复用后才提升到 shared root。
- components/、hooks/、lib/、stores/、types/、utils/ 只接受已被多个 feature 稳定复用且不带单一 feature 语义的 code。
- dependency direction 固定为 <code>app -> features -> shared</code>。
- shared root 不得 import feature/app；feature 不得 import app 或另一个 feature。
- cross-feature collaboration 在 app composition，或先提炼无业务方向的 shared contract。
- 使用 ESLint import boundary 自动禁止 reverse/cross-feature dependency。
- 默认从具体 file import；不为 feature 建立大型 barrel index.ts。
- API 与 feature 共置；只有大量真正 cross-feature request 才建立 shared API。
- src/testing/ 只存 setup、fixture、mock、handler 与 test utility，不承载 test case。
- E2E 统一放 Desktop project root 的 tests/e2e/。

## Component 与 style

- component、style、state、type、test 与 helper 尽量和使用位置共置。
- 避免 giant component 和 component 内堆叠多个 renderXxx function；可独立理解的 UI unit 应抽为 component。
- props 过多时优先拆职责或使用 children、slot、composition，不增加大量 boolean prop。
- shared component 必须从真实重复中提炼，不提前建立无使用证据的 abstraction。
- shadcn/ui 是复制到仓库后由项目维护的 source，统一在 components/ui/ 适配 design token、variant、accessibility 与 test。
- Base UI 提供 headless accessible primitive；feature 不应绕过项目 wrapper 拼出多套基础 control。
- assistant-ui 使用官方 primitive、hook、runtime 与 adapter；不得复制 chat protocol 或建立 private runtime。
- message text 使用 MarkdownTextPrimitive；Markdown extension 通过 remark/rehype plugin 和 component mapping 接入，不维护第二 renderer。
- style 使用 Tailwind CSS v4 与项目 token/CSS variable；不得引入 styled-components、Emotion 或第二 utility CSS。
- accessibility 是 component contract：keyboard、focus、ARIA、contrast、disabled/loading/error 必须实现并测试。
- reusable component 和重要 state 应有 colocated Storybook story。

Design token、theme 和 component layer 的当前事实见[Design System](design-system.md)。

## API 与 IPC

- 每种 remote protocol 只有一个预配置 client，集中 base URL、header、serialization、timeout、authentication 与 common error。
- 普通 HTTP 默认包装 native fetch；引入 axios/GraphQL client 等需要明确决策，不能形成 duplicate client。
- request 必须先 declaration 再 consumption，不在 component event handler 临时定义。
- request declaration 与 feature/api 共置，至少包含 request/response type、runtime schema、统一 client fetcher，以及选定 server-cache 方案的 query/mutation hook。
- response type 尽量从 schema/client 向下游推导，避免重复 shape。
- Tauri IPC 是 untrusted external boundary。command name、argument、return 与 error 通过集中 typed/runtime-validated adapter 暴露；component 不拼 raw invoke payload。
- assistant-ui 连接使用匹配 backend 的官方 runtime/adapter，不以普通 API hook 复制 message/stream protocol。

## 状态分类

先判断 state 用途，再决定 owner/tool；禁止把所有状态放入 global store。

### Component state

- private state 从 useState 开始，靠近 consumer。
- 一个 action 协调多个 field 或 transition 复杂时使用 useReducer。
- 只有多个真实 consumer 需要时才 lift；props/composition 能解决时不立即引入 Context/global store。

### Application 与 feature state

- global modal、notification、theme、user presentation 等真正 cross-app state 才进入 application provider/store。
- Zustand 是固定 application/feature client-state 方案；用 slice、action 与 fine-grained selector，避免订阅整个 store。
- 不并行引入 Redux Toolkit、MobX、Jotai、XState 等第二 global state library。
- React Context 只作低频 tree-scoped dependency/provider configuration，不成为高频 application store。
- Zustand 不吞并 component private state、server cache、form、URL 或 assistant-ui session state。

### Server cache

- remote server data 不手写进普通 Zustand store。
- 全项目统一选择一个 server-cache 方案处理 cache、invalidation、retry、concurrency 与 mutation。
- 方案正式选择前，feature 不得各自引入 React Query、SWR、Apollo、urql 等不同 library。
- 选定后统一 query-key、invalidation、error 与 optimistic-update contract。

### Form

- simple form 可用 React controlled/uncontrolled primitive。
- complex form 在 React Hook Form、Formik、React Final Form 中正式选择一种；不得各 feature 自选。
- 采用后建立项目 Form/field wrapper，统一 label、error、accessibility、submit 与 style。
- client validation 可统一使用 Zod/Yup，但不能替代 backend/IPC trusted validation。

### URL

- 可分享、可 refresh 恢复或 deep-link 的 resource ID、filter、pagination、sort 放 path/query。
- URL state 由统一 router 管理；component 不自行 parse/拼 address bar。
- temporary local UI state 不滥用 URL。

### Assistant state

assistant-ui runtime 拥有 thread/message/composer/attachment/run presentation；Agent Server 拥有 thread record、run、checkpoint 和 interrupt。不得创建 selected-thread、run、approval 或 checkpoint 的第二套 store/state machine。

## Test

- unit/integration test 必须放最近作用域 __tests__/，不平铺于 app、components、config、api 或 feature root。
- test structure 反映 module/feature boundary，不按全局 test type 堆放。
- integration test 和关键 E2E 优先证明协作；unit test 用于 shared component、pure function 与单 component complex logic。
- unit test 快速隔离，不以大量 mock 只验证 implementation detail。
- feature integration 从 user behavior 验证 component、state、API 和 interaction；内部 refactor 不应迫使 behavior test 重写。
- Vitest 是唯一 unit/integration runner，jsdom 是 DOM environment；不并行维护 Jest。
- React test 使用 Testing Library 与 user-event，优先 role、label、visible text 与 accessible state。
- E2E 使用 Playwright；local 可 headed debug，CI 使用 headless。
- API mock 使用 MSW handler/model，经过真实 request boundary；不普遍 mock fetch，也不将 fake data 写进 production component。
- 变更相关 test 至少考虑 success、loading、empty、error、cancel/retry、permission 与 concurrency。

## Error handling

- 统一 API client 规范化 API error，负责 notification、unauthorized、token refresh、timeout 与 retry classification。
- 保留 original cause 和 diagnostic context；user message 与 technical log 分离，sensitive data 不进入 UI/log。
- error boundary 放在可独立 recovery 的区域，而不是只在 app root。
- validation、404、permission denied 等 expected flow 用明确 state，不依赖 error boundary。
- production error tracking 采用成熟 service（例如 Sentry）前必须有正式 configuration，包括 environment、sampling、source map 与 sensitive-data scrubbing；未接入前只作为目标。

## Security

- client authentication/guard 只改善 UX；trusted backend/IPC 必须重新执行 authentication、authorization、input validation 与 resource ownership。
- authentication 确认 identity，authorization 判断其能否对 resource 执行 action。
- short-lived token 优先只在 memory；需要持久 Web session 时优先 server-set HttpOnly、Secure、合适 SameSite cookie。
- 默认禁止 auth token 进入 localStorage/sessionStorage。
- Tauri 中需要持久化的 long-lived secret 使用审核过的 OS secure storage；frontend storage、source、log、ordinary config 不保存 secret。
- user/model content 使用可信 renderer、allowlist 与 sanitization；未经处理的内容不得传给 dangerouslySetInnerHTML。
- Markdown 必须限制 URL/image protocol 与 raw HTML，不能为兼容 model output 放宽 link safety。
- frontend RBAC/PBAC 只控制 presentation/interaction，不替代 trusted execution boundary。
- 关注 OWASP client/web risk：XSS、CSRF、injection、open redirect、dependency supply chain 与 sensitive-data disclosure。

## Performance

- 先 measurement 再 optimization，关注 startup、bundle/chunk、main-thread blocking、interaction latency、memory 与 high-frequency rerender。
- code split 优先 route 或明显 heavy-feature boundary；避免过度 fragment chunk。
- state 按 scope 拆分，Zustand 使用 fine-grained selector；optimization 前后需要 profiler evidence。
- expensive initial calculation 使用 lazy initializer，例如 <code>useState(() => expensiveComputation())</code>。
- 谨慎使用 Context，优先 lifting/composition/smaller provider；中高频 shared state 用 Zustand selector。
- children/slot 可隔离与 parent local state 无关的 subtree。
- streaming Markdown 使用官方 memoization mechanism，避免每个 token 重建整个 rich-text subtree。
- 保持 Tailwind v4 零 runtime style，不引入 runtime CSS-in-JS。
- non-critical image lazy load，优先 WebP/AVIF 与 srcset/sizes。
- Lighthouse、Web Vitals 和真实 Desktop interaction 提供 measurement；prefetch 仅在高访问概率且收益大于 network/memory cost 时使用。
- 不以牺牲 correctness、type safety、accessibility 或 maintainability 换未经证实的 micro-optimization。

## 验证

当前 package 已定义的规范命令见[Desktop 入口](README.md)。目标完整门禁包括：

~~~powershell
npm run lint
npm run format:check
npm run typecheck
npm test
npm run build
npm run build-storybook
~~~

只有 package.json 实际存在的 script 才能执行和宣称通过；尚未配置的 lint/format/E2E/error tracking 必须保持为目标。
