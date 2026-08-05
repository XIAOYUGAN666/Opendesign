## 项目说明与主线约束

OpenDesign 当前主线是 Windows 桌面端 AI 工程应用，整体由 assistant-ui 交互层、Tauri 本地 MCP 控制面、LangGraph Agent Server、LangChain / Deep Agents / MCP 执行层协作组成：

- `apps/desktop-host`：Tauri + assistant-ui 桌面宿主，负责用户界面、运行状态展示、本地 MCP 生命周期控制和本地进程状态。
- `apps/agent-server`：本地 LangGraph Agent Server，只导出 `agent`，通过 Deep Agents / LangChain 官方能力组装主 Agent。
- `apps/mcp-providers`：第一方 MCP provider 目录，每个 provider 都应是独立 FastMCP 包。
- `docs`：当前架构、开发测试、文档治理和历史设计记录。

处理本项目代码时，应以 `docs/PRODUCT_POSITIONING.md` 作为产品方向事实源，以 `docs/architecture/windows-desktop-agent-core-loop.md` 作为当前架构事实源；`docs/current-architecture.md`、`docs/architecture/*.md`、`docs/DEVELOPMENT_TESTING.md`、`docs/development/python-environments.md` 和 `docs/adr/` 作为补充事实源。`docs/superpowers/specs`、`docs/superpowers/plans` 和历史 changelog 可作为背景，但不得优先于正式产品定位、当前代码和当前架构文档。

### 架构边界

- Desktop Host 前端只负责用户意图输入、assistant-ui 线程/消息/运行状态展示、模型选择、MCP 状态展示和 HITL resume 提交；不要在前端执行模型工具、维护自定义 Agent 状态机或私自替代后端工具策略。
- Tauri 层是本地 MCP 生命周期控制平面，负责安装、启动、停止、健康检查、端口/进程管理和官方 MCP 配置写入；不要把推理、工具执行、Agent 编排或 MCP 工具 schema 放到 Tauri 层。
- Agent Server 是 LangGraph 应用边界，只消费官方 MCP 配置，负责 Deep Agents 主线、LangChain 工具、MCP adapter 工具、运行时上下文、checkpoint、interrupt/resume 和模型调用；不要让 Agent Server 管理本地 MCP 进程。
- MCP server 必须走 FastMCP/MCP 官方协议，schema 来自类型标注、Pydantic 和 docstring；不要维护自定义 MCP manifest、tool-contracts、私有工具协议或重复 schema 系统。

### 实现约束

- 新能力应先判断归属：Desktop Host、Tauri MCP 控制面、Agent Server、MCP server，或文档/测试；不要跨层混写。
- `apps/agent-server/app/agent/params/` 只是 `create_deep_agent(...)` 官方参数适配层，不得演变成自研配置框架、Agent runtime、业务 connector、domain selector 或 workflow router。
- 共享 MCP 配置只使用官方 MCP config 形态；Agent Server 不应读取 Desktop Host 的本地 process id、command、cwd、env、port 等私有生命周期状态。
- Knowledge/RAG、长期记忆、用户自管理 MCP、真实 RFEM E2E 等尚未完成或需单独设计的能力，不要在代码或文档中描述为已完成能力。

### 开发与验证

- Python 固定使用 3.12.10，使用 `uv` 管理子项目环境。
- 只使用各子项目自己的 `.venv`；不要创建或依赖根目录 `.venv`、`.venvs`。
- 初始化 Python 环境优先使用 `.\scripts\sync-python-environments.ps1`。
- 常用验证命令：
  - `cd apps\agent-server; uv run python -m pytest -q`
  - `cd apps\mcp-providers\dlubal-rfem; uv run --extra test python -m pytest -q`
  - `cd apps\desktop-host; npm test`
  - `cd apps\desktop-host; npm run build`
  - `cd apps\desktop-host\src-tauri; cargo test`
  - `cd apps\desktop-host\src-tauri; cargo check`
  - `.\scripts\smoke-mainline-local.ps1`

### 文档维护

当修改运行时、架构边界、MCP server/tool 策略、官方配置、模型策略、用户可见行为或验证流程时，应同步更新 `docs` 中的对应文档。文档必须区分“已完成能力”“预留能力”“未完成能力”，并记录实际执行过的验证命令或明确阻塞条件。

## 前端开发架构准则

本节是 `apps/desktop-host` 下一轮及后续前端重构的目标架构准则。现有前端目录、命名、依赖关系、状态归属和实现方式不构成本节的事实来源，也不得用来削弱或反向修改这些规则。所有新建或完成迁移的代码必须遵守本节；遗留代码只允许作为待迁移对象存在，不得继续复制其结构。

本节完整吸收 [alan2207/bulletproof-react](https://github.com/alan2207/bulletproof-react) 的 Project Standards、Project Structure、Components and Styling、API Layer、State Management、Testing、Error Handling、Security 和 Performance 九组指南。采用的是可扩展、按功能隔离、单向依赖、就近放置和尽早发现问题的原则，而不是上游示例应用的业务代码。

### 固定技术栈

前端核心技术栈暂时固定为：

- 桌面运行时：Tauri v2。
- UI 框架：React 19。
- 语言与构建：TypeScript、Vite。
- 样式：Tailwind CSS v4。
- 基础组件：shadcn/ui + Base UI。
- AI 交互组件：assistant-ui。
- Markdown 渲染：react-markdown（基于 `@assistant-ui/react-markdown`）。
- 状态管理：Zustand。
- 单元/集成测试：Vitest + Testing Library + jsdom。

未经明确的架构决策，不得替换上述技术、并行引入第二套同类框架，或以兼容遗留代码为理由增加新的 UI 框架、CSS-in-JS 体系、构建器、流式渲染器、全局状态库、单元测试栈或私有 AI UI runtime。表单、校验、server cache、E2E 和错误追踪等辅助库可以按下述规则选择，但必须解决明确问题，并避免同类方案并存。

### 工程标准

- 使用 ESLint 统一执行 JavaScript / TypeScript / React 代码质量和架构规则，尽早发现常见错误、危险写法、无效依赖和非法导入。
- 使用 Prettier 统一格式；编辑器应启用 format on save，CI 必须校验格式。格式化失败通常意味着语法或配置问题，应修复根因。
- TypeScript 必须启用 `strict`。大型重构先调整类型和公共契约，再按类型错误推进实现；禁止用 `any`、无依据断言或关闭检查绕过问题。
- TypeScript 只提供构建期检查。网络、IPC、持久化、用户输入等运行时数据仍必须验证，不能因为声明了类型就信任数据。
- 使用 Husky 等 Git hooks 在提交前运行 lint、format、类型检查和必要的快速测试；hooks 用于前移反馈，CI 仍是最终校验。
- 统一配置并使用 `@/* -> src/*` 绝对导入，避免 `../../../` 等脆弱路径。Vite、TypeScript、测试工具和 Storybook 的 alias 必须一致。
- 文件和目录统一使用 kebab-case；React 组件导出使用 PascalCase；hooks 使用 `useXxx`。测试文件使用 `.test.ts(x)` / `.spec.ts(x)` 中间扩展名；单元测试与集成测试必须放在与最近代码作用域同级的 `__tests__/` 目录，禁止将测试文件平铺在生产源码目录中，也不使用普通 `tests/` 目录承载单元/集成测试。
- 命名规范应由 ESLint 等工具自动执行，而不是依赖人工记忆。
- 所有变更必须通过 lint、format check、类型检查、相关测试和生产构建；只报告实际执行过的验证。

### 项目结构与依赖方向

目标 `src` 结构如下；没有实际内容的目录不应提前创建：

```text
src/
├── app/          # 应用层：routes/pages、顶层组件、providers、router
├── assets/       # 全局图片、字体和其他静态资源
├── components/   # 跨 feature 共享的组件
├── config/       # 环境变量导出和全局配置
├── features/     # 按业务能力隔离的功能模块
├── hooks/        # 真正跨 feature 的 hooks
├── lib/          # 为应用预配置的第三方库和基础客户端
├── stores/       # 真正全局的应用状态
├── testing/      # 测试 setup、fixtures、mocks 和公共工具
├── types/        # 真正跨 feature 的 TypeScript 类型
└── utils/        # 真正跨 feature 的纯工具函数
```

`app/` 只负责应用装配、provider、路由和跨 feature 组合，不承载具体业务实现。`components/`、`hooks/`、`lib/`、`stores/`、`types/`、`utils/` 只接受已经被多个 feature 稳定复用且不带单一业务语义的代码。

每个 feature 默认采用以下内部结构，并仅创建实际需要的子目录：

```text
src/features/awesome-feature/
├── api/          # request declarations、fetchers、query/mutation hooks
├── assets/       # feature 私有资源
├── components/   # feature 私有组件
├── hooks/        # feature 私有 hooks
├── stores/       # feature 私有状态
├── __tests__/    # feature 内的单元测试与集成测试
├── types/        # feature 私有类型
└── utils/        # feature 私有工具
```

- 代码默认放入最接近其使用位置的 feature；只有出现真实、稳定的跨 feature 复用后才提升到共享目录。
- feature 之间禁止直接导入。跨 feature 协作在 `app/` 层组合，或先提炼不带业务方向的共享契约。
- 强制单向依赖：共享层不得导入 `features/` 或 `app/`；feature 不得导入 `app/`；`app/` 可以导入 feature 和共享层。
- 使用 ESLint `import/no-restricted-paths` 等规则自动禁止跨 feature 导入和反向依赖。
- 默认直接从具体文件导入，不为 feature 建立大范围 barrel `index.ts`。barrel 会隐藏依赖、诱发循环并可能妨碍 Vite tree-shaking。
- API 默认与 feature 共置；只有存在大量真正跨 feature 的请求时，才建立共享 API 目录。
- `components/ui/` 存放项目维护的 shadcn/ui 基础组件；可复用的 assistant-ui 组合可放在 `components/assistant-ui/`。带业务语义的组件始终留在对应 feature。
- 测试按最近作用域共置：`app/`、`config/`、共享组件或共享库的测试放入各自的 `__tests__/` 子目录；feature 的跨组件/跨 API 集成测试放入 `features/<feature>/__tests__/`。`src/testing/` 只存放跨作用域复用的 setup、fixtures、mocks 和测试工具，不承载测试用例；E2E 统一放在子项目根目录的 `tests/e2e/`。

### 组件与样式

- 组件、样式、状态、类型、测试和辅助函数尽可能与使用位置共置；测试用例统一置于最近作用域同级的 `__tests__/` 子目录，以提升可读性并缩小变更影响面。
- 避免巨型组件，也不要在组件内部堆叠多个 `renderXxx()` 渲染函数。能被视为独立 UI 单元的部分应提取为独立组件。
- 保持组件命名、props、variants、事件和样式组合方式一致；一致性必须由 lint、format 和共享组件 API 共同保证。
- 组件接收过多 props 时，优先拆分职责，或使用 `children`、slots 和 composition；不要让布尔 props 不断增长。
- 共享组件必须从真实重复中提炼，避免没有使用证据的错误抽象。
- shadcn/ui 组件是复制到仓库后由项目维护的源码，不是不可修改的第三方黑盒；统一在 `components/ui/` 中适配 design tokens、variants、可访问性和测试。
- Base UI 提供 headless、可访问的交互 primitives；业务组件不得绕过项目封装到处直接拼装不同风格的基础控件。
- assistant-ui 使用其官方 primitives、hooks、runtime 和 adapter 扩展点；不得复制一套聊天组件协议或私有 runtime。具体 API 以官方最新文档为准。
- AI 文本和 Markdown 的渲染统一使用 react-markdown，并通过 assistant-ui 官方 `@assistant-ui/react-markdown` / `MarkdownTextPrimitive` 接入消息 text part；禁止并行维护 Streamdown 等第二套 Markdown renderer。
- Markdown 渲染统一使用 `MarkdownTextPrimitive`；代码高亮、数学公式和 Markdown 扩展通过 remarkPlugins（如 remark-gfm、remark-math）和 rehypePlugins（如 rehype-katex）、`componentsByLanguage` 等插件配置与组件映射进行扩展。
- 样式统一使用 Tailwind CSS v4 和项目 design tokens / CSS variables。禁止并行引入 styled-components、Emotion 等运行时 CSS-in-JS，也不引入第二套 utility CSS。
- 尽量使用构建期或零运行时样式，减少高频渲染界面的运行时开销。
- 可访问性属于组件契约：键盘操作、焦点、ARIA、颜色对比以及 disabled/loading/error 状态必须同时实现和测试。
- 使用 Storybook 隔离开发、展示和检查共享组件；重要的共享组件和交互状态应提供 stories。

### API 层

- 每种远端协议只维护一个预配置 client 实例，集中处理 base URL、headers、序列化、超时、认证和通用错误；组件内禁止临时创建 client 或散落裸请求。
- 在当前固定栈下，普通 HTTP 默认基于原生 `fetch` 封装统一 client。若未来引入 axios、GraphQL client 等，必须通过明确架构决策替换或补足协议能力，不能形成重复客户端。
- API 请求必须先声明再消费，不在组件事件处理器中即兴定义。
- 每个 request declaration 至少包含：请求类型、响应类型、必要的运行时 validation schema、调用统一 client 的 fetcher，以及基于统一 server-cache 方案的 query / mutation hook。
- 请求声明与对应 feature 的 `api/` 共置，使 endpoint、类型、schema、fetcher 和 hook 可以一起发现和维护。
- API 响应类型应向下游推导，避免重复声明和手写不一致的数据形状。
- Tauri IPC 也视为外部数据边界：command 名称、参数、返回值和错误必须通过集中、带类型且可验证的 adapter 暴露，React 组件不直接拼装原始 IPC payload。
- assistant-ui 的数据连接使用与所选后端匹配的官方 runtime / adapter，不以普通 API hook 复制其消息和 stream 协议。

### 状态管理

先按状态用途分类，再决定所有者和工具。禁止把所有状态放入单一全局 store。

#### 组件状态

- 组件私有状态从 `useState` 开始，并尽量靠近使用位置。
- 一个 action 需要协调多个字段或状态转换较复杂时使用 `useReducer`。
- 只有多个实际消费者需要时才提升状态；可以通过 props 或 composition 解决时，不立即引入 Context 或全局 store。

#### 应用状态

- 全局 modal、通知、主题和用户信息等真正跨应用状态才进入应用级 provider/store。
- Zustand 是固定的应用状态管理方案；全局状态和确有必要的 feature store 使用 Zustand slices、actions 和细粒度 selectors 组织。禁止并行引入 Redux Toolkit、MobX、Jotai、XState 等第二套全局状态库。
- React Context 仅用于低频、树范围内的依赖注入或 provider 配置，不作为另一套应用状态容器。中高频 Zustand 状态必须使用 selector，避免订阅整个 store。
- Zustand 只承载真正的应用/feature client state，不吞并组件私有状态、server cache、表单状态或 URL 状态。
- assistant-ui 自身的会话 UI 状态通过其 runtime 和 hooks 使用，不复制进通用全局 store。

#### Server cache 状态

- 服务器数据缓存不同于应用状态，不手写进普通全局 store。
- 统一选择一种 server-cache 方案负责缓存、失效、重试、并发和 mutation。React Query / TanStack Query、SWR 可服务 REST 或 GraphQL；Apollo、urql 适用于 GraphQL；RTK Query 适用于已经采用 Redux Toolkit 的架构。
- 在方案正式选定前不得各 feature 自行引入不同缓存库；选定后所有普通 server data 遵循同一 query-key、失效和错误约定。

#### 表单状态

- 简单表单可以使用 React controlled / uncontrolled primitives。
- 复杂、多字段或高验证负载表单可从 React Hook Form、Formik、React Final Form 中统一选择一种方案。
- 采用表单库后，建立项目级 `Form` 和字段封装，统一标签、错误、可访问性、提交和样式。
- 客户端 validation 可以统一使用 Zod 或 Yup，但不能替代可信边界的服务端/IPC 校验。

#### URL 状态

- 可分享、可刷新恢复或可深链接的资源标识、筛选、分页和排序应放入 path 或 query params。
- URL 状态通过统一 router 方案管理，组件不自行解析和拼接地址栏。
- 不需要持久或分享的临时 UI 状态不应滥用 URL。

### 测试

- 单元测试与集成测试不得平铺在 `src/`、`app/`、`components/`、`config/`、`api/` 或 feature 根目录；必须遵守上述共置 `__tests__/` 目录规则。测试目录结构应反映被测模块或 feature 的边界，而不是按全局 test type 集中堆放。
- 测试重点放在集成测试和关键 E2E，它们最能证明应用各部分能够正确协作；单元测试用于共享组件、纯函数和单组件中的复杂逻辑。
- 单元测试必须快速、隔离，不通过大量 mock 只验证实现细节。
- 集成测试以 feature 和用户行为为边界，验证组件、状态、API 和交互的组合。内部实现重构不应迫使行为测试重写。
- E2E 从用户视角自动化完整应用和高价值流程。
- 单元测试和集成测试统一使用 Vitest 作为测试运行器、jsdom 作为 DOM 环境，不并行维护 Jest 等第二套单元测试栈。
- React 组件和 feature 集成测试统一使用 Testing Library 和 `user-event`，按真实用户可见和可操作的结果断言，优先 role、label、visible text 和可访问状态，不读取组件内部 state。
- 使用 Playwright 编写 E2E；本地可使用可视浏览器调试，CI 使用 headless 模式。
- 使用 MSW 构建可复用的模拟 API、handlers 和数据模型。通过真实请求边界测试，不普遍 mock `fetch`，也不把假数据硬编码进组件。
- 测试至少覆盖与变更相关的成功、加载、空状态、错误、取消/重试、权限和并发场景。

### 错误处理

- 在统一 API client / interceptor 中集中规范化 API 错误，并处理错误通知、未授权登出、token refresh、超时和可重试分类。
- 不吞掉原始错误 cause 和诊断上下文；用户提示与技术日志分离，敏感数据不得进入 UI 或日志。
- React error boundary 应分布在可独立恢复的区域，而不是只在应用根节点放一个边界。局部错误不应使整个应用不可用。
- 预期错误通过明确状态呈现；表单 validation、404、权限拒绝等正常控制流不依赖 error boundary。
- 生产环境使用 Sentry 等成熟服务追踪异常，并上传与 release 匹配的 source maps。
- 错误追踪必须配置环境区分、采样和敏感数据清洗。

### 安全

- 客户端认证只改善用户体验，不能保护资源；可信后端必须再次执行 authentication、authorization、输入校验和资源所有权检查。
- Authentication 用于确认用户身份，Authorization 用于判断该身份能否执行具体操作。
- 短期 token 优先只保存在应用内存。必须持久化的 Web session 优先使用服务端设置的 `HttpOnly`、`Secure`、合适 `SameSite` cookie。
- 默认禁止把认证 token 放入 `localStorage` / `sessionStorage`，因为 XSS 可以读取并窃取它们。
- Tauri 中需要持久化的长期秘密使用经过审查的系统安全存储方案；普通前端存储、源码、日志和配置文件不得保存秘密。
- 用户信息可以作为全局状态供 UI 使用，但存在用户对象不等于拥有服务端权限。
- 所有用户输入、模型内容和不可信 HTML 在展示前必须使用可信 renderer、allowlist 和 sanitization；禁止将未经处理的内容交给 `dangerouslySetInnerHTML`。
- Markdown 渲染必须配置安全的 URL/图片协议和 sanitization；不得为了兼容模型输出关闭 link safety 或放宽为任意原始 HTML。
- RBAC 用角色控制粗粒度能力；PBAC / policy checks 用所有者、资源、动作和环境条件控制细粒度权限。
- 前端 RBAC/PBAC guard 只用于呈现和交互，不能替代可信执行边界的最终授权。
- 遵循 OWASP Client-side / Web Top Risks，重点防止 XSS、CSRF、注入、开放重定向、依赖供应链和敏感数据泄露。

### 性能

- 先测量再优化，关注启动时间、bundle/chunk、主线程阻塞、交互延迟、内存和高频重渲染。
- 代码分割优先放在 route 层或明显的重型 feature 边界，使初始加载只包含必要代码。
- 避免过度拆分 chunk；过多请求和加载边界同样会降低性能。
- 不把所有数据放在一个 state 中；按使用范围拆分并保持状态局部，避免无关组件重渲染。
- 昂贵初始计算使用惰性 initializer：`useState(() => expensiveComputation())`，不要写成 `useState(expensiveComputation())`。
- Zustand store 按 feature/slice 拆分，通过细粒度 selector 只订阅组件实际使用的字段；禁止组件无必要订阅整个 store。优化前后必须有 profiler 证据。
- 谨慎使用 Context。先考虑 lifting state、composition 和拆分 provider；中高频共享状态使用 Zustand selector。
- 合理使用 `children` / slots 隔离与父级局部状态无关的子树，减少不必要的重渲染。
- Markdown 渲染使用 Memoization 组件（如 `unstable_memoizeMarkdownComponents`），避免每个 token 到达时重建整段富文本子树。
- 样式继续使用 Tailwind CSS v4 这类零运行时方案，不引入运行时生成样式的 CSS-in-JS。
- 非首屏图片使用 lazy loading；优先 WebP/AVIF，并使用 `srcset` / `sizes` 按设备显示尺寸加载。
- 使用 Lighthouse、PageSpeed Insights 和 Web Vitals 持续观察可量化指标，同时以真实桌面交互测量作为验收依据。
- 在用户很可能访问且收益大于网络与内存成本时预取数据。若统一采用 TanStack Query，可使用 `queryClient.prefetchQuery`。
- 性能优化必须提供可复现的前后测量或回归测试，不以牺牲正确性、类型安全、可访问性和可维护性换取未经证实的微优化。


## 官方框架知识与架构策略

当任务涉及 LangChain、LangGraph、Deep Agents、LangSmith、assistant-ui 和 FastMCP 时：

- 优先使用 `D:/AI/Opendesign/.agents/skills` 中的本地工作区技能，而不是依赖记忆。同时遵守活动提示中的 “Skill roots” 表，因为技能位置可能随会话变化。
- 处理 LangChain、LangGraph 和 Deep Agents 工作时，请使用本地存在的相关技能，包括 `ecosystem-primer`、`framework-selection`、`langchain-dependencies`、`langchain-fundamentals`、`langchain-middleware`、`langchain-rag`、`langgraph-cli`、`langgraph-fundamentals`、`langgraph-human-in-the-loop`、`langgraph-persistence`、`deep-agents-core`、`deep-agents-memory`、`deep-agents-orchestration` 和 `managed-deep-agents`。
- 处理 LangSmith 工作时，请使用本地存在的相关技能，包括 `langsmith-trace`、`langsmith-dataset` 和 `langsmith-evaluator`。
- 处理 assistant-ui 工作时，请使用本地存在的相关技能，包括 `assistant-ui`、`setup`、`runtime`、`primitives`、`thread-list`、`tools`、`streaming`、`cloud`、`markdown`、`copilots`、`observability`、`react-mcp` 和 `update`。
- 处理 FastMCP 工作时，由于本项目没有本地 FastMCP 技能，所以直接使用已连接的 `gofastmcp` MCP 文档服务器。
- 获取框架知识时，优先使用已连接的 MCP 文档服务器，而不是通用网页搜索：
  - `assistant-ui`：用于 assistant-ui 文档和示例。
  - `docs-langchain`：用于 LangChain、LangGraph、Deep Agents 和 LangSmith 文档。
  - `gofastmcp`：用于 FastMCP 文档。
  - `reference-langchain`：用于 LangChain、LangGraph、Deep Agents 和 LangSmith 的 API 参考。
- 处理上述框架时，不按记忆、个人偏好或通用经验自研架构；必须先查阅对应本地技能和已连接 MCP 文档服务器，并采用该框架官方推荐的架构、职责边界、组合方式和扩展点。不同框架组合使用时，也以官方集成方式和官方职责分层为准。
- 如果官方技能或文档无法覆盖需求，先暂停改动和实现代码，说明官方路径的缺口、为什么不适用。

--- 项目文档 ---

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, invoke the `skill` tool with `skill: "graphify"` before doing anything else.

Rules:

- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).

## Agent skills

### Issue tracker

Issues 和 PRD 使用 GitHub Issues 跟踪，仓库为 `XIAOYUGAN666/Opendesign`；外部 PR 不作为 triage 请求入口。详见 `docs/agents/issue-tracker.md`。

### Triage labels

使用默认五类 triage 标签：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。详见 `docs/agents/triage-labels.md`。

### Domain docs

使用 multi-context 布局，由根目录 `CONTEXT-MAP.md` 路由到 `apps/desktop-host`、`apps/agent-server` 和 `apps/mcp-providers` 的上下文文档。详见 `docs/agents/domain.md`。
