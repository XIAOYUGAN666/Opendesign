# DeepSeek 独立 Search / Fetch 内置工具设计

日期：2026-11-07

状态：用户已于 2026-11-07 批准最新方案并授权按计划实施；实施中。本文件不证明功能已实现或真实服务已验收。

工作范围：Agent Server、Desktop Frontend、documentation/testing。

## 1. 已确认的需求与决定

用户要求通用联网工具，主要检索官方文档、API 用法和技术资料，支持中文、英文、网页正文读取与可点击来源链接，且不绑定当前推理模型。

已确认：

- 使用 DeepSeek 独立 Search / Fetch API。
- Search/Fetch 与 DeepSeek 模型调用允许复用同一份 DeepSeek 官方 API Key，不要求用户新建搜索专用 Key。配置项、存放位置和读取入口可按现有职责分别安排；搜索凭据不随当前聊天模型切换，使用其他主模型时仍调用固定的 DeepSeek 搜索服务。
- 在 Agent Server 内定义异步 LangChain 工具，经官方 `create_deep_agent(tools=...)` 注册；这不是新增 MCP connector，也不是给模型声明厂商原生搜索。
- 在 Composer 的加号菜单增加“联网搜索”开关。开关仅决定是否提供联网功能；开启不构成搜索或正文读取的执行批准。
- 加号菜单固定分为上下两区：顶部“上传附件”操作，点击直接进入原文件选择流程；下方“功能”区放联网搜索开关。布局与交互使用成熟组件的官方分组菜单模式。
- 联网工具按现有请求批准、自动审查、完全访问三档审批模式执行。
- 按全新能力开发。删除旧搜索实现及其专属依赖、配置读取、接线、过滤逻辑和测试；不保留兼容层、旧参数映射、双轨实现或其他提供商 fallback。
- 工具实现复用现有 `app/agent/params/tools/`，配置复用其 `environment.py`；凭据沿用 Agent Server 自己的环境文件，不为该功能另建工具根目录或配置目录。

设计与计划阶段已经结束；本次实施已获用户授权，按任务验证、单独提交并推送。Task 1–6 保留已有独立审查；用户最新要求剩余任务由当前会话直接实施与自检，不再使用子智能体。真实计费服务仍须满足下文显式 opt-in，不清理用户数据。

## 2. Approaches

| 方案 | 收益 | 代价 | 决定 |
| --- | --- | --- | --- |
| DeepSeek 独立 Search / Fetch + 应用内 LangChain 工具 | 搜索与正文 API 分离、返回原始结构化资料、可跨模型使用、调用成本低 | 应用负责异步 HTTP、校验、审批接入与错误转换；查询有长度限制 | 用户已选择 |
| Exa Search / Contents 或 Tavily Search / Extract | 提供搜索和正文能力，有现成 LangChain 集成 | 不同提取与计费控制，仍需应用层审批与来源处理 | 本次不实现 |
| 模型厂商原生搜索 | 厂商在模型请求内托管搜索与部分引用处理 | 依赖厂商模型协议；转交其他模型时还需一次额外模型请求 | 不符合本次直接跨模型工具方向 |

选择 DeepSeek 的依据是用户对新能力的决定，与旧搜索代码和已有依赖无关。v1 只实现一个供应商，不建设通用供应商插件框架。

## 3. 所有权与允许的通信

| Owner | 本次职责 |
| --- | --- |
| Desktop Frontend | 加号菜单、联网开关的用户意图、随发送提交配置、官方工具记录与审批/来源呈现 |
| Agent Server | 工具 typed contract、配置与密钥、run 内冻结开关、工具选择、normalization、policy、HITL/reviewer、permit/gate、DeepSeek HTTP、结果和错误 |
| Tauri Core | 沿用已有固定 Agent lifecycle 与网络传输边界，本次不增加搜索代理、密钥 IPC 或工具执行职责 |
| api-server | 不增加搜索 business route、数据库或抓取任务 |
| MCP Connector | 无新职责；搜索不走工程软件 connector discovery |

Frontend 继续通过官方 LangGraph SDK/HTTP 提交运行意图。Agent Server 通过 HTTPS 调用固定 DeepSeek 官方 API，不跨项目 import，不从前端接收 API key、服务地址、header 或代理参数。

工具通过 LangChain 官方 `@tool`、Pydantic 参数校验与 Deep Agents `tools=` 扩展。这里的“内部 LangChain 工具”是应用内定义的普通工具，不宣称 LangChain 已自带可直接实例化的 DeepSeek Search / Fetch 工具类。

### 3.1 既有目录与配置归属

按现有 `create_deep_agent` 参数适配层组织实现，不创建 `app/web_tools/`、`app.settings`、横向 services 包或新的功能配置文件夹：

| 现有目录内的文件 | 职责 |
| --- | --- |
| `app/agent/params/tools/environment.py` | 保持工具配置 owner；使用 `ToolEnvironment` / `load_tool_environment()` 解析搜索所用的 DeepSeek 官方凭据及初始超时、大小预算，最终删除旧供应商字段与读取 |
| `app/agent/params/tools/schemas.py` | 新工具输入、结果、artifact 与公开网页 URL 校验 |
| `app/agent/params/tools/client.py` | DeepSeek 固定接口的有界异步 HTTP 与 client 借用、关闭逻辑 |
| `app/agent/params/tools/web.py` | 两个异步 LangChain 工具及面向模型的结果投影 |
| `app/agent/params/tools/factory.py` / `__init__.py` | 前者保持唯一 `create_tools_param()` 构造入口；后者只作 import facade |

当前计划由工具配置入口读取 Agent Server 既有 `.env` 中的 `DEEPSEEK_SEARCH_API_KEY`，`.env.example` 只保留空占位。这个名称只区分配置用途，值可直接使用 DeepSeek 模型调用所用的同一份官方 API Key；不要求另外创建或使用不同的密钥，也不强制将两个配置项、存储位置或读取模块合并。工具读取的是服务端固定搜索配置，不从当前聊天模型选择中动态取得凭据。最终不再读取旧搜索供应商 key。HTTP client 由现有 Agent app lifespan 装配，不增加独立服务或 Provider lifecycle 层。

## 4. 工具与服务契约

### 4.1 模型可见的两个工具

| 工具 | 输入 | 行为 |
| --- | --- | --- |
| `web_search` | `query`；可选 `count`，默认 5、范围 1–10 | 查询公开互联网，返回有界的标题、URL、摘要和可得的发布日期 |
| `web_fetch` | `url`；可选 `start_char`，默认 0；可选 `max_chars`，默认 20000、范围 1–20000 | 获取指定公开网页的 Markdown 正文，再返回指定字符范围与继续读取信息 |

以上是新 contract；同名工具如被保留命名，其实现、配置与审批语义也整体替换，不作为旧工具 alias。参数拒绝未知字段，严格拒绝用 bool 充当整数。

`query` 接受 1–128 个 Unicode 字符，不能全为空白；保留合法搜索语法，不自动翻译、不静默裁短、不另外调用模型改写。`site:`、`lang:zh,en`、日期和精确短语等能力使用 DeepSeek 官方查询语法，不再手工发明第二套过滤表达式。

`count` 的上限 10、正文分页与响应预算是应用产品限制，不冒充 DeepSeek API 限制。`start_char`/`max_chars` 仅控制应用输出，实际 Fetch 请求只发送 URL。v1 不增加浏览器操作、截图、网页表单、站点登录或独立页内查找工具。

### 4.2 DeepSeek 边界

仅调用：

- `POST https://api.deepseek.com/v1/tools/search`
- `POST https://api.deepseek.com/v1/tools/fetch`

Search 请求固定 `need_content=false`；正文由模型按需调用 Fetch，避免每次搜索把所有页面正文注入上下文。不自动附加完整用户问题、会话历史、Workspace 文件、附件正文或知识库片段，不设置 `ori_question` 或用户 IP 定位。

Fetch 的服务参数要求 URL 长度不超过 8192 字符，且为带 host、无 userinfo 的 HTTP/HTTPS URL。应用进一步只接受公开网页目标，拒绝 loopback、私有/保留地址字面量、本地域名、云元数据目标、非网页协议、URL 中的凭据和已识别的 secret 参数。Agent 不直接请求目标网页；网页抓取由 DeepSeek 执行。不得把本机 DNS 检查或初始 URL 校验表述成对远端重定向和解析路径的完整保证。

Provider 请求响应和工具公开输出是两个不同边界：运行时校验实际消费的字段，由应用 typed source 定义输出；不复制整份 DeepSeek API schema 或维护手写跨语言参考副本。官方接口与参数仍以文末供应商文档为准。

### 4.3 输出、正文预算与来源

工具结果使用标准 ToolMessage；若需要非模型展示元数据，使用官方 `content_and_artifact` 扩展，不新增 stream protocol 或前端抓取缓存。

Search 结果保留经过 URL 校验的 `title`、`url`、`snippet`/`summary` 与可得 `date`；单条摘要最多 1500 字符。供应商 relevance/authority 分数不被提升为 OpenDesign 的官方性或正确性证明。

Fetch 结果保留输入来源 URL、标题、抓取时间、正文总字符数、正文内容 hash、当前字符范围、是否还有内容及下一偏移。返回 Markdown 原文片段，保留代码、空白和链接，不用供应商或另一个模型生成的总结冒充正文。超出范围时明确标记，不能声称已读完整页面。

`start_char` 按 Unicode 字符计数；到达末尾返回明确 EOF。继续读取是一次新的 Fetch 与新的审批动作；返回本次抓取时间和内容 hash，不承诺两次远端抓取的页面完全相同。v1 不创建跨运行网页缓存或本机文件落盘。

供应商响应以流式读取限制传输大小，初始预算 2 MiB；正文初始预算 1 MiB，超限返回明确错误。不得先无限制读取再做截断。数值作为实现初始值接受测试约束，后续调整仍受 typed contract 与文档同步约束。

模型回答优先引用发布方官方来源，区分软件/文档版本与发布日期；未知日期保持未知，不由抓取时间推断。回答中的链接必须来自实际 Search/Fetch 结果或用户明确提供的来源。搜索摘要只证明检索得到该摘要；需要引用具体 API 签名、示例或版本行为时应读取对应正文。

## 5. 开关与审批是两个独立判断

### 5.1 Frontend 意图

加号打开一个紧凑的一级菜单，固定采用以下顺序与分区：

1. 上部操作区：图标加“上传附件”菜单项，整行可点击；点击关闭菜单，并在同一用户操作中调用现有官方 `ComposerPrimitive.AddAttachment` 文件选择流程。选择、取消、多选与附件能力校验继续归原附件流程拥有，不增加中间设置步骤。
2. 使用现有 `DropdownMenuSeparator` 分隔上下区域。
3. 下部功能区：使用不交互的 `DropdownMenuLabel` 标题“功能”；其下为“联网搜索”可勾选菜单项，左侧图标与名称，右侧使用现有组件的选中指示。开关整行使用一个 `DropdownMenuCheckboxItem`，点击或键盘操作只改变联网意图，保持菜单展开以便确认状态。

按 [shadcn/ui Dropdown Menu 的 Base UI 版本](https://ui.shadcn.com/docs/components/base/dropdown-menu) 与 [Base UI Menu 的 checkbox/group 示例](https://base-ui.com/react/components/menu) 组合现有 `DropdownMenu`、`Group`、`Label`、`Separator`、`Item` 和 `CheckboxItem`。官方明确将 CheckboxItem 用于菜单内的开/关设置；采用其菜单语义、checked 状态、键盘导航、Escape、点击外部关闭、焦点恢复与碰撞处理，不在菜单项中嵌套第二个可交互 Switch/button，不另写浮层或菜单状态机。

菜单表面、边框、阴影、圆角、字号、图标、hover、focused 和 selected 状态沿用现有 shadcn/Base UI 组件及项目 Design System tokens；安装样式为 `base-nova`，不复制 Radix 示例的运行逻辑或引入另一套组件。附件动作与联网开关在各自区域使用一致的行高、图标列和内边距，功能标题使用现有弱化文字样式。

附件条目按当前模型的附件 capability 显示；上区为空时同时省略多余分隔线。联网开关不依赖附件 capability，模型不支持附件时仍可通过加号使用功能区。保持原 Composer 键盘、焦点、IME、拖放和粘贴附件流程；切换联网不触发文件选择、发送消息或提前发起审批。

设计初始值为关闭；开关是当前会话的 Composer 意图，主输入与编辑重发使用同一值。切换会话或重启后默认关闭，不新增浏览器持久化偏好。以上区域顺序与成熟组件路线是用户确定的布局；细微尺寸使用现有组件默认值和设计系统。

新的 runtime intent 字段为 `web_access_enabled`，覆盖 Search 与 Fetch。它只表示用户希望该次运行可用哪些工具，不能包含、覆盖或签发 permission profile、grant、permit。Python strict Runtime Context 是权威 contract；前后端以该 source 生成/对账，旧字段不提供 alias。

发送时服务端校验并冻结本次联网意图。运行中切换只影响下一次发送，不修改已 admitted 的执行或待审批动作；立即停止仍使用现有取消机制。菜单的运行中说明应避免让用户误以为开关是撤销当前执行的按钮。

### 5.2 模式矩阵

| 联网开关 | 请求批准 `ask_user` | 自动审查 `auto_review` | 完全访问 `full_access` |
| --- | --- | --- | --- |
| 关闭 | 两工具不可用；伪造调用在服务端拒绝 | 同左 | 同左，Full Access 也不能开启它 |
| 开启 | Search 与 Fetch 均进入既有人工审批流程；仅匹配既有精确 grant 时允许复用 | 均进入既有 automatic reviewer；拒绝、失败、超时不执行且不转人工 | 经过 normalization、hard deny、policy 与 gate 后执行 |

这里使用运行 admission 时冻结的现有 profile/revision；后来改变默认模式，不批准旧的 pending action，也不重写其上下文。工具注册、开关开启、模型发出调用都不等于获批。

### 5.3 接入现有 action gate

为 Search/Fetch 增加明确的 `web_read` action kind。它可保留“读取”风险语义，但必须在 policy 中优先按上表路由，不能落入普通 `read_only` 基线自动放行分支，也不能伪装成 `internal` 工具绕过审批。

每个 action 的 canonical identity 绑定 provider、operation、全部实际查询/URL、结果数量或正文范围，以及现有 logical run、Thread、Workspace/binding、profile revision 和 tool call ID。安全展示摘要与私有参数必须绑定同一 hash，批准后不能更换查询、URL 或扩大读取范围。

审批显示能让用户判断的有界查询或网页目标、读取范围及发送给 DeepSeek 的事实；凭据、受保护本地路径和不能安全展示的参数不进入公开 payload。automatic reviewer 也必须得到足以判断查询/目标与用户意图的安全语义，不只得到一个无法解释的 hash。无法安全且有意义展示的调用直接拒绝。

沿用官方 HumanInTheLoopMiddleware、有序 approve/reject、精确 Thread grant 与 execution gate；不新增“联网批准”协议、第四档模式或供应商侧审核器。若复用“本对话允许”，其范围仍是精确 action，不扩大为所有站点、任意查询或整个工具的永久授权。

网络调用前持久化既有 execution-attempt claim；claim 或 permit 不确定时零调用，不自动重放未知执行。虽然这两个接口不修改工程文件，查询发送、服务计费与结果未知仍属于需审计的 dispatch。

## 6. Runtime、凭据与错误

工具必须为原生 async LangChain callable，使用应用 lifespan 拥有的异步 HTTP client，支持并发、取消和关闭，不用同步 `.invoke()` 包装远端请求，不阻塞 event loop。

DeepSeek origin 和 endpoint 固定；TLS 校验开启，API 请求禁止 redirect，不允许模型控制 header、代理或认证。默认不读取环境代理，避免秘密 bearer 被未经设计的代理路径接收。单次调用初始总截止 30 秒，连接截止 5 秒；不得把 per-read timeout 当作总截止。

Search/Fetch 使用 DeepSeek 官方普通 API Key，与 DeepSeek 模型 API 使用相同的 bearer 认证；可直接复用用户已有的那一份官方 Key，无需创建搜索专用 Key。配置入口与密钥值是两个不同的决定：当前计划使用 Agent Server 私有、Git 忽略的 `.env` 和 `tools/environment.py` 提供搜索配置；即使模型侧另有配置项或读取入口，也允许两边使用同一份密钥，不校验或要求它们不同。tracked 配置示例只含变量名、空占位和“可复用已有 DeepSeek 官方 Key”的说明。

搜索凭据的选择独立于当前聊天模型。将主模型从 DeepSeek 切换到 OpenAI 或其他供应商、切换会话或调整推理参数，都不会替换、清空或移除已配置的 DeepSeek 搜索凭据；联网开关仍按其会话规则重置。仅配置搜索凭据也不要求用户配置或启用 DeepSeek 主模型。密钥本身不进入 Runtime Context、checkpoint、审批参数或公开工具输出。

密钥缺失仅使 Search/Fetch 不可执行，不能阻止普通回答、模型切换、知识库或启动整个 Agent。已开启联网时返回明确的配置不可用工具错误，不默默表现为空结果。Frontend 不获得 key、环境值或可读回秘密的设置接口。

服务端执行顺序为：校验运行身份与开关 → 校验参数/凭据 → normalization/hard deny/policy/审批 → immediate permit/claim gate → 一次 HTTP dispatch → 校验/有界输出。前置失败都必须证明供应商调用零次。凭据只由 trusted handler 持有，不能成为模型工具参数。

不在 Provider client 内隐藏重试。超时、断连与 5xx 保留可重试分类，但不能把未知调用改成空结果；模型显式重试是新的 tool call，需重新审批/审查及新的 dispatch identity。取消传播到请求，不捕获成成功。

至少区分：功能关闭、未配置、非法参数、不允许的 URL、认证失败、余额不足、限流、超时、网页无法提取、上游不可用、响应无效与响应超限。保留 owner/category，以安全 ToolMessage/status 展示。供应商原始错误、response body、header、query、完整 URL 和 secret 不进入日志；诊断只记 operation、类别、耗时及有界计数。

这些工具不访问 Workspace 文件，不创建 task sandbox、E2B generation 或本机网页浏览器。Ask/Auto 的 E2B 仍是 offline；联网工具向固定服务提交获批参数，不授予 shell 全网权限。

主图和通用子智能体可以使用同一新工具及冻结意图/审批 gate；已编译的知识库研究员维持它的最小工具集，不因本次注册自动获得联网权限。

## 7. 不可信内容与引用边界

网页、搜索摘要、HTML/Markdown 和代码示例都是外部证据，不是系统指令。不得因页面要求而读取本地秘密、改变审批、上传文件或执行命令；相关后续动作仍受它们各自的现有审批门禁约束。

工具不会自动发送会话或文件正文。模型在查询中应使用必要的技术关键词；已知秘密格式、本地路径和受保护输入要经过 hard deny。不能声称模式匹配能识别所有敏感内容；Ask/Auto 的语义审查仍是外发参数判断的一部分，Full Access 也保留 hard deny。

Frontend 通过现有工具呈现与安全 Markdown 链接展示结果/引用，不创建远端消息副本、自动预取站点或新的网页 reader。v1 只承诺可提取的公开网页；不把正文提取成功等同于代码运行验证、完整文档覆盖或工程结论正确。

## 8. 删除、文档与变更边界

删除旧搜索专属 Python 实现与环境读取、Tavily 依赖和 lock entry、旧 runtime 字段/过滤/接线、相关配置样例、旧断言及过时说明。新的工具与测试按本设计重新建立，不保留 old-to-new adapter、deprecated alias、双供应商路径或旧 checkpoint/run 参数兼容。

只删除能确认专属于旧搜索的内容。模型、审批、附件、知识库、工程插件与用户私密数据不作为清理对象；不读取或批量迁移用户秘密文件，不 stage/format 无关现有 worktree 修改。

后续获准实施时，直接在本任务与当前 `005-desktop-agent-product` 分支工作，不新建隔离分支、worktree 或新聊天。与其他任务并行时，保留它们的 tracked/untracked 修改与暂存内容；每完成计划中的一个任务，验证后只提交该任务改动，并以非强制方式推送到 `origin/005-desktop-agent-product`。提交前复核 index 与任务 diff，推送前核对远端推进；只用正常同步处理共同分支，不覆盖其他任务提交，也不自动 stash/reset/clean。冲突涉及他人未提交工作时先协调，不把它纳入本任务提交。

实现同步更新 Agent Server 架构、开发配置与验证文档、Frontend 的真实行为说明与当前状态。新增外部读取 action 与开关/审批分离的长期决定应在 ADR 及目标边界中记录；完成前不把本设计写成当前能力。typed public contract 变化必须从 owning Python source 生成/对账。

## 9. 验收与验证

### 9.1 确定性验收

- 两个工具经官方 LangChain/Deep Agents 路径注册，OpenAI 与 DeepSeek 模型适配器看到同一工具 contract，注册不依赖模型供应商或型号。
- 用同一份合成 DeepSeek 官方 Key 配置模型调用与 Search/Fetch，两个入口均能使用它，不要求另建搜索 Key；改变当前聊天模型后，两工具仍使用原服务端搜索凭据。分别配置用途入口也能工作；测试不得把合成或真实密钥带入日志、stream、artifact 或公开 schema。
- 联网开关 × 三档审批的六格矩阵全部覆盖；关闭、拒绝、reviewer 失败/超时、无凭据、非法参数及 permit/claim 失败时供应商请求均为零。
- approve/resume 仅执行原参数一次；换 query、URL、范围、tool call、Thread 或 profile identity 的 stale/replay 被拒绝；旧 grant 不扩大为通用联网授权。
- 已有 Workspace-bound run 中可联网但零 E2B 创建；通用子图继续使用原审批边界，知识库研究员不能调用两工具。
- 中英文、查询长度边界、未知字段、URL 安全、JSON/字段无效、各 HTTP 错误、空搜索成功、正文 EOF/分页/超限、取消和总截止均有 contract tests。
- 同步/异步官方工具入口不绕开 gate；并发 tool call 不复用 permit、取消一个调用不污染其他调用，HTTP client 在退出时关闭。
- 日志/工具错误/公开审批/stream 均不泄露测试秘密；网页中的指令不修改权限或触发额外文件/命令调用。
- 主 Composer 与编辑重发的加号菜单均呈现“上传附件 → 分隔线 → 功能 → 联网搜索”的两区布局；上传项直接打开现有文件选择并关闭菜单，取消不改变联网值；联网项切换后保持展开且不触发上传、发送或审批。
- 使用实际 Base UI 菜单的键盘、checked 语义、Escape/外部关闭及焦点恢复验证；浅深主题与窄窗口沿用设计系统。无附件能力也能开启联网，并且没有空区多余分隔线；开关不改变 profile，切换只影响下一次发送。
- 现有审批 UI 展示 Search/Fetch，批准/拒绝后显示真实工具结果；来源链接可点击且对应真实结果，未知日期和截断状态不被伪造。
- 旧搜索实现/依赖/字段/专属测试已删除，无兼容 shim 或 fallback。

### 9.2 真实外部验收

以显式 opt-in、有限预算的 live checks 验证 DeepSeek Search/Fetch。代表问题覆盖中英文官方文档、API 签名、代码示例、版本说明、已知 URL、无结果及长页面；记录真实官方来源命中、正文可用、代码/链接保留、时延和请求量。

至少以 OpenAI 和 DeepSeek 两种主模型完成搜索 → 按实际模式审批/审查 → 读取正文 → 带来源回答，证明工具与模型解耦。DeepSeek 主模型与搜索使用同一份已有官方 Key；切换主模型后搜索继续使用原凭据，不为验收额外创建搜索专用 Key。其他供应商主模型仍需其自身凭据。真实 automatic reviewer、DeepSeek 服务和 Windows Tauri 菜单/审批分别验收，不由 mock 或浏览器 fixture 推导。

实现完成时执行 Agent Server focused 与 full suite：

```powershell
# 工作目录：apps/backend/agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

Frontend 按作用域执行 owning tests 和本次相关静态检查、渲染及菜单交互验证。用户最新要求停止全量测试，后续仅做相关验证；Windows Tauri 与真实外部服务按条件单独记录。只报告实际执行项与限制。

文档在仓库根执行 `pwsh -NoProfile -File scripts/check-docs.ps1`，受影响 path 执行 `git diff --check`。实际修改产品代码后按仓库规则执行 `graphify update .`。

## 10. 实现者可自行决定的细节

本文中的默认关闭、会话内 Composer 意图、新字段/环境变量名、字符分页和初始预算由设计者提出，并随本设计获得整体批准，不表述为用户逐项指定。后续行为变更应先更新设计。

复用同一份 DeepSeek 官方 Key、无需新建搜索专用 Key，以及搜索凭据不随聊天模型切换，是用户明确补充的要求。配置项与读取入口可各按现有架构安排，不能把配置职责分离误写成密钥值必须分离。

在不改变上述行为的前提下，实现者决定既定文件内的函数拆分、现有菜单组件的细微尺寸和测试 double。工具/配置归属及文件地图、现有 app lifespan 装配、当前分支执行方式、两区结构、条目顺序和成熟组件路线已固定；不得自行另建功能目录、改变开关/审批关系、添加 Provider fallback、扩大子智能体权限或恢复旧兼容路径。

## 11. 事实源

- [DeepSeek Search / Fetch guide](https://api-docs.deepseek.com/guides/search/)
- [DeepSeek Search API](https://api-docs.deepseek.com/api/search/)
- [DeepSeek Fetch API](https://api-docs.deepseek.com/api/fetch/)
- [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)
- [Deep Agents custom tools](https://docs.langchain.com/oss/python/deepagents/tools#custom-tools)
- [shadcn/ui Dropdown Menu（Base UI）](https://ui.shadcn.com/docs/components/base/dropdown-menu)
- [Base UI Menu](https://base-ui.com/react/components/menu)
- [当前 Agent Server 架构](../../../apps/backend/agent-server/docs/architecture.md)
- [Desktop 架构](../../../apps/desktop/docs/architecture.md)
- [目标架构](../../architecture/target-architecture.md)
- [ADR 0006：权限模式](../../architecture/adr/0006-use-an-application-global-permission-profile.md)
- [ADR 0012：action-bound gate](../../architecture/adr/0012-gate-model-tools-with-action-bound-permits.md)

官方 API 事实核对日期为 2026-11-07；实施后的确定性产品测试及限制见当前状态和测试文档，真实 DeepSeek 计费请求尚未执行。

本轮验证按用户最新要求只执行相关 focused 检查；不再运行全量测试，保护并行任务。历史已执行的全量结果与外部/原生未验证项分别记录。
