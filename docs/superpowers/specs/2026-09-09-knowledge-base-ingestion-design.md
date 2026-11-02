# OpenDesign：全局知识库与多模态摄取 Spec

> 历史记录：确认门、分类、管理 UI、启停/修订资格及测试数据保留方案已由 [2026-11-02 spec](2026-11-02-knowledge-base-ui-and-block-management-design.md) 取代。本记录不作为本次实施清单；旧验收不证明新模型已通过。

日期：2026-09-09

最后复核：2026-09-11

状态：设计主体、项目结构、超限文件与 URL source 方案均已确认，可以据此编写 implementation plan。当前仓库尚未实现本文的知识库页面、摄取流水线、多模态 Qdrant 索引或 `knowledge-researcher`。

代码基线：d896145a。目录复核同时观察了当前包含并行 Project / Workspace / Sandbox 工作的 dirty working tree；这些未提交内容只用于避免结构冲突，不作为知识库已实现的证据。

本稿只交付设计，不修改运行代码、不安装依赖、不创建或迁移数据库、不连接本机 Qdrant、不调用 MinerU / OpenAI / OpenRouter，也不删除现有 Neo4j 代码。工作区中同时存在 Project / Workspace / Sandbox 的并行改动；这些内容是用户的工作成果，本稿只读取当前结构以避免冲突，不覆盖、格式化、暂存或提交它们。

## 1. 最终结论

OpenDesign 增加 application-global 的多知识库能力。首个可交付范围只完成：

```text
本机文件 -> Tauri 保管原始路径并提交一次受限文件意图 --+
公开 HTTPS URL -> Frontend 提交安全 URL ingestion intent ------+-> api-server 建立 source artifact
  -> 超限 PDF 在本机生成可追踪分段
  -> 本机/远程文件走 MinerU 精准解析，网页走 MinerU crawl
  -> 保存完整原始结果 ZIP、解包目录和 JSON
  -> 将各分段页码和内容边界重组回原文档坐标
  -> 保留 MinerU 内容边界并生成规范化 block
  -> 结构感知 chunk
  -> OpenAI 文本 dense + Qdrant BM25 sparse
  -> OpenRouter `google/gemini-embedding-2` 图片/图表/表格/公式视觉向量
  -> 写入本机 Qdrant 单一 `knowledge` collection
  -> 校验覆盖清单后发布文档版本
```

最终职责分配如下：

1. Desktop Frontend 提供知识库目录、详情、上传、进度、重试和删除 UI。
2. Tauri Core 复用并行 Project 任务建设的 api-server lifecycle；它只拥有原生文件选择和窄 IPC，不解析文档、不生成向量、不直接访问 Qdrant。Phase 1 的原生拖放暂缓。
3. `apps/backend/api-server/src/modules/knowledge` 拥有知识库 catalog、文档版本、摄取任务、artifact、MinerU 调用、规范化、chunk、embedding、Qdrant 写入和恢复。
4. PostgreSQL 只保存事务型 catalog / version / job metadata，不保存原件、MinerU 正文、chunk 或向量。
5. Qdrant 是全部可检索文本与视觉表示的唯一 retrieval index，不是原始文件备份，也不是业务事务数据库。
6. 原件和完整 MinerU 产物保存在 Tauri `AppLocalData` 下由 api-server 管理的 artifact store；Qdrant point 通过安全的相对 artifact reference 和 hash 关联它们。
7. 本阶段不实现 Agent 检索。后续由 Agent Server 中新的 `knowledge-researcher` 通过 api-server 的窄检索工具使用 Hybrid RAG；Agent Server 不直连 Qdrant。
8. 后续替换时完整删除 `knowledge-graph-researcher`、Neo4j 依赖、环境变量、测试、eval 和文档，不保留兼容别名或双轨实现。
9. MinerU 当前摄取合同采用 200 MB / 实测 200 页作为**每个提交分段**的 provider limit，不是 OpenDesign 对 PDF 原件的直接拒绝线；官方文档的 600 页与当前 endpoint 不符。超限 PDF 自动拆分、逐段解析并在派生层重组，limit 集中维护，不能散落成魔法常量。
10. 网页链接是与本机文件并列的一等 source；首版一次提交一个公开 HTTPS 网页或可公开下载的文件 URL，不做站点递归抓取。

本设计拒绝创建下列新 deployable unit：

- `apps/backend/knowledge_server`
- `apps/desktop/src-tauri/src/knowledge_server`
- repository-root Python environment

知识库是既有 Business API 的一个业务模块，不是第二个 Business API。

## 2. 官方事实、产品决定与实现合同必须分开

本文使用三类陈述：

- **官方事实**：MinerU、LangChain、OpenAI、Google Gemini、OpenRouter、Qdrant、Next.js 或 Tauri 当前官方资料直接支持的能力。
- **产品决定**：用户已确认的 OpenDesign 行为，例如全局多知识库、保留全部 MinerU 内容边界、Qdrant、OpenRouter `google/gemini-embedding-2` 和未来 `knowledge-researcher`。
- **实现合同**：本文定义的 route、字段、目录、状态机、collection 和恢复协议。它们是应用设计，不得伪装成上游官方协议。

实施计划和代码注释必须继续保持这种区分。

### 2.1 MinerU 官方边界

[MinerU 精准解析 API](https://mineru.net/doc/docs/index_en/)说明：

- 精准解析需要 token，采用异步提交与轮询。
- 官方文档写单文件上限 200 MB、600 页，批量最多 200 个文件。2026-09-12 实测当前 token 的精准解析本机上传 endpoint：200 页成功且全部页进入产物，201/600/601 页整文件均被拒绝，错误指向 200 页限制。因此摄取 page policy 使用实测 200 页；200 MB 和批量上限仍需独立验证，不能把文档值当成已通过证据。
- 当前精准解析文档明确列出 PDF、图片、Doc/Docx、Ppt/Pptx；HTML 通过 `MinerU-HTML` 处理。Excel 只出现在轻量解析等其他 MinerU 产品入口的格式说明中，不能在精准解析路径尚未实测时写成已保证支持。
- 非 HTML 支持 `pipeline` / `vlm`，官方推荐 `vlm`；HTML 必须使用 `MinerU-HTML`。
- 默认结果包含 Markdown 和 JSON，完整结果以 ZIP 形式提供，并可包含图片、表格、公式等多模态资产。

[MinerU Open API Python SDK](https://github.com/opendatalab/MinerU-Ecosystem/blob/main/sdk/python/README.md)提供本机文件上传、submit/query、状态与进度和结果辅助接口。身份必须区分官方 endpoint：本机上传返回 `batch_id`，batch 结果按提交时生成并回显的 `data_id` 关联；单 URL task 才使用 `task_id`。2026-09-12 实测 SDK 0.2.5 的 batch result 不保留 `data_id` 且自动下载，故使用公开 SDK 上传、官方 HTTP batch 查询与完整 ZIP 下载，禁止伪造 task ID 或依赖 SDK 私有 ZIP 字段。该官方合同修正已获用户批准。

HTML 输出按官方 `full.md + main.html` 验证，不强求 PDF 的 `content_list.json`。所有原始文件照常保留；应用如需生成 HTML 内容边界，必须标注派生来源，不冒充 MinerU 返回的 JSON。

当前精准解析 API 暴露 `page_ranges`，但官方没有承诺它可以绕过整文件页数或大小校验。本设计的自动 PDF 分段与重组属于 OpenDesign 实现合同，不是 MinerU 内建的无限大文件能力。官方 limit、错误码和 `page_ranges` 行为可能随 endpoint 演进，必须由 compatibility phase 固化。拆分可能影响跨分段的段落、表格和章节上下文，因此必须保留 overlap、原始页码和覆盖清单，且不得把分段结果伪装成一次完整文档解析。

SDK 的 `crawl()` / `crawl_batch()` 是公开网页解析入口，内部使用 HTML crawler model；官方只承诺公开 URL，不承诺登录态、cookie、内网页面、反爬页面或任意 JavaScript 动态应用都能成功。参考界面中的“支持静态和动态网页”不能直接成为本产品承诺。

[MinerU output files](https://github.com/opendatalab/MinerU/blob/master/docs/en/reference/output_files.md)说明输出不仅有 Markdown，还包括 `content_list.json`、开发中的 `content_list_v2.json`、`middle.json`、模型输出、图片、表格、图表、公式、布局校验文件等；内容类型可包含 title、paragraph/text、image、table、chart、equation、code、algorithm、list、index、header、footer、page number、aside 和 footnote。

因此首版直接使用官方 `mineru-open-sdk` 作为摄取 owner，不使用 `langchain-mineru` 作为主适配层。后者适合快速生成 LangChain `Document`，但不能代替任务进度、完整 ZIP、图片资产、全部 JSON 和逐 block 可追踪性。解析完成后，应用再把规范化文本转换成官方 LangChain `Document` 并进入 splitter；不创建带产品前缀的自定义 Loader 或 Adapter 名称。

### 2.2 OpenAI、Google Gemini 与 OpenRouter embedding 边界

[OpenAI `text-embedding-3-small`](https://developers.openai.com/api/docs/models/text-embedding-3-small)是文本 embedding 模型，不接收图片。本设计使用其默认 1536 维输出生成 `text_dense`。

[Google Gemini Embedding 2](https://ai.google.dev/gemini-api/docs/embeddings)说明 Google 原生模型名为 `gemini-embedding-2`，可把文本、图片、视频、音频和 PDF 映射到统一向量空间；输出维度支持 128–3072，官方推荐 768、1536 或 3072。它对非默认维度自动归一化；多模态请求中的多个 part 会聚合为一个 embedding，因此每个需要独立 Qdrant point 的 MinerU 内容边界必须构造独立 input。

[OpenRouter Gemini Embedding 2](https://openrouter.ai/google/gemini-embedding-2) 的模型标识为 `google/gemini-embedding-2`。这是 **OpenRouter 模型标识**，不是 Qdrant model name，也不是 Google Gemini API 原生 model code。api-server 通过 [OpenRouter Embeddings API](https://openrouter.ai/docs/api/api-reference/embeddings/create-embeddings) 提交该标识；本机 Qdrant 不执行云端 inference，只接收 api-server 生成的 raw vectors。[Qdrant 官方 Gemini 集成](https://qdrant.tech/documentation/embeddings/gemini/)同样采用“应用侧生成向量，再用 `QdrantClient` 写入”的边界。

首版使用 `google/gemini-embedding-2` 生成 768 维 `multimodal_dense`。768 是 Google 官方推荐维度中存储成本最低的一档；它不与 OpenAI 1536 维 `text_dense` 混在同一 named vector 中。未来查询使用相同模型、768 维和一致的输入规范；固定 text/image fixture 仍须提供 cosine/排名证据。

2026-09-12 用户批准由 `google/gemini-embedding-2:batch` 改为普通版：真实 embeddings 请求中 batch 返回 HTTP 404，普通版的 text/image/mixed 三类输入均返回 768 维。该变更改变模型及计费合同，不启用自动 fallback，也不代表全部 ingestion gate 已通过。

### 2.3 Qdrant 官方边界

Qdrant 官方资料明确：

- 一个 point 可携带多个 named vectors，包括 dense、sparse 和 multivector；named vector 可代表文本、图片等不同模态。[Points](https://qdrant.tech/documentation/concepts/points/)
- payload 可保存任意 JSON，并支持 payload filter 和 payload index。[Payload](https://qdrant.tech/documentation/concepts/payload/)
- Query API 可以在多个 dense / sparse 查询结果上执行 RRF 等融合。[Hybrid queries](https://qdrant.tech/documentation/search/hybrid-queries/)
- BM25 可由 Qdrant inference 或客户端 FastEmbed 生成，并使用 IDF modifier。[Full-text search](https://qdrant.tech/documentation/search/text-search/full-text-search/)
- 多个逻辑租户通常共享一个 collection，以 tenant payload index 进行隔离；从 1.19 起可按 tenant 范围计算 IDF。[Multitenancy](https://qdrant.tech/documentation/manage-data/multitenancy/)

Qdrant 存储外部模型生成的向量和 JSON payload。它可以索引图片的多模态向量，但这不等于应该把所有原始二进制以 base64 塞进 payload。原始 bytes 放 artifact store；每个视觉内容边界必须在 Qdrant 中拥有视觉向量、可检索上下文和安全 artifact reference。

### 2.4 Next.js、Tauri 与 UI 参考

[Next.js Route Groups](https://nextjs.org/docs/app/api-reference/file-conventions/route-groups)说明括号目录只用于组织，不进入 URL。因此 `(knowledge)/knowledge` 的公开路径仍是 `/knowledge`。

[Tauri Dialog](https://v2.tauri.app/plugin/dialog/)提供原生多文件选择；[Tauri Capabilities](https://v2.tauri.app/security/capabilities/)要求只向 WebView 开放必要命令。原始 Windows 路径因此只在 Rust 和受限 api-server internal API 之间传递。

交互参考 [Open WebUI Knowledge](https://docs.openwebui.com/features/workspace/knowledge/) 的“知识库目录 -> 文档管理 -> 处理状态”和 SHA-256 去重，以及 [Dify Knowledge Base](https://enterprise-docs.dify.ai/en/3.0.x/use/knowledge-base/knowledge-base-creation/introduction) 的上传、分块、索引阶段表达；只参考成熟信息架构，不复制其代码、品牌或完整工作流。

## 3. 当前基线与缺口

### 3.1 已观察到的当前结构

- Desktop 使用 Next.js App Router、React、TypeScript、Tailwind、shadcn/ui、Lucide 和 Tauri 2。
- `app-sidebar.tsx` 当前顺序是“新对话”后直接进入历史记录；知识库入口尚不存在。
- 根布局已有唯一 assistant runtime provider。知识库页面不得创建第二个 `AssistantRuntimeProvider` 或复制 Thread state。
- Tauri 当前源码已经分别拥有 Agent Server 与 api-server 的开发态子进程、固定 loopback、readiness、lifecycle state 和退出清理边界；知识库复用现有 api-server owner，不另建 process supervisor。
- 当前 api-server 是独立 Python 3.12 / FastAPI deployable unit，采用 PostgreSQL、`interfaces -> modules -> infrastructure` 和按业务模块组织的 vertical slice；Project / Workspace / Sandbox 仍有并行改动，不能把它们或本文描述成知识库已实现证据。
- 根布局当前通过 `MyAssistantProvider` 组合 assistant runtime 与 api-server lifecycle。知识库实施时抽取共享的 `ApiServerProvider`，但 `MyAssistantProvider` 继续是唯一 `AssistantRuntimeProvider` owner。
- Agent Server 当前真实注册 `knowledge-graph-researcher`，依赖 `langchain-neo4j`，并包含 Neo4j env、unit、integration、live 和 eval 资产。
- 用户提供的 Docker Desktop 截图显示本机存在 Qdrant 1.19.1 容器，但画面中的容器状态是 `Exited (143)`，日志还提示当前 storage filesystem 无法保证 data safety。实施前必须由 operator 启动容器、验证 6333/6334 readiness、确认持久 volume 和重启后数据仍在；截图不证明 api-server 已能连接。

### 3.2 当前缺失

以下全部是未实现能力：

- `/knowledge` 页面与侧边栏入口。
- api-server knowledge module、migration、public/internal endpoints 和 worker。
- Tauri 知识文件选择和 api-server 转交；原生拖放暂缓。
- MinerU、OpenAI、OpenRouter、FastEmbed 与 Qdrant 连接。
- artifact store、规范化 schema、coverage manifest 和恢复。
- Qdrant `knowledge` collection 及 payload indexes。
- `knowledge-researcher` 和 Hybrid RAG。
- 旧 Neo4j 子智能体的移除。

并行任务中的源码、Spec 或 Plan 不能被本文描述成已经交付的知识库运行能力。

## 4. 范围与非目标

### 4.1 当前摄取版本范围

- application-global、多命名知识库的创建、列表、重命名、描述和删除。
- 原生多文件选择；拖放等待官方支持的 Rust-only bridge。
- 上传公开 HTTPS 网页链接或可公开下载的文件链接。
- compatibility gate 已证明可由 MinerU 精准解析并返回完整 artifact 的本机文件类型。
- 超过 MinerU 单次限制的 PDF 原件自动分段、逐段解析、重组和覆盖校验。
- 原件、完整 MinerU 原始产物和派生索引数据的持久化。
- SHA-256 去重和文档版本。
- 文本、图片、图表、表格、公式及其他 MinerU 内容边界的 Qdrant 表示。
- 文档和任务状态、进度、可恢复错误、重试和删除。
- 本机 Qdrant health / schema compatibility 检查。

### 4.2 明确非目标

- Agent Server 查询知识库、回答问题或生成引用。
- Hybrid RAG 的 query rewrite、rerank、RRF 权重与回答质量调优。
- `knowledge-researcher` 的本轮实现。
- 文件夹持续同步、云盘、Notion、Slack、整站递归 crawler、URL 定时同步或网页变更监控。
- 登录态/cookie 网页、内网 URL、本机 URL、浏览器会话转交或反爬绕过。
- 把参考界面中的“截图”作为第三种输入方式；首版截图仍按普通图片文件上传。
- 用户账号、团队 RBAC、远程多租户或跨设备同步。
- 前端专家级 chunk size、overlap、embedding 模型、Qdrant 参数或 MinerU model chooser。
- PostgreSQL、Qdrant 或外部 API credential 的 UI 配置。
- Qdrant provision、Docker lifecycle、backup 或 restore。
- 在 WebView 中预览、编辑或下载完整 MinerU artifact。
- 把原始二进制复制到 Qdrant payload。

## 5. Runtime owner 与通信边界

```text
Desktop Frontend
  |  safe public HTTP: catalog/status/URL ingestion/retry/delete
  |  narrow typed IPC: picker
  v
Tauri Core -----------------------> api-server internal HTTP
  | owns native path intent          | owns knowledge transactions/jobs
  | owns api-server lifecycle        | owns artifact store
  | never parses/embeds              | calls official SDKs
  |                                  |
  |                                  +--> PostgreSQL: catalog/version/job metadata
  |                                  +--> AppLocalData: source + full MinerU artifacts
  |                                  +--> MinerU Precision API
  |                                  +--> OpenAI embeddings
  |                                  +--> OpenRouter Gemini Embedding 2 batch
  |                                  +--> local Qdrant: searchable representations
  |
  +--> WebView receives IDs, names, progress and sanitized errors only

Future Agent Server
  -> `knowledge-researcher`
  -> one read-only api-server search tool
  -> api-server owns Hybrid RAG and Qdrant access
```

禁止以下捷径：

- Frontend 直连 Qdrant、MinerU、OpenAI 或 OpenRouter。
- Frontend 接收原始本机路径、internal token 或 provider API key。
- Tauri 暴露通用 filesystem、shell、process 或任意 HTTP proxy。
- Agent Server import api-server package、读取其 PostgreSQL / artifact 私有目录或持有 Qdrant credential。
- api-server import Agent Server 或 Desktop package。
- 使用共享 `apps/backend` Python environment 或 lock。

## 6. Desktop 信息架构与交互

### 6.1 导航

在桌面侧边栏“新对话”下面、历史记录上面增加固定入口：

```text
新对话
知识库
────────
历史记录
```

- 使用 Lucide `Library` 或语义等价图标，文本固定为中文“知识库”。
- 入口是普通 Next.js navigation，不创建或切换 Thread。
- pathname 为 `/knowledge` 时显示 active 状态；知识库详情使用同一静态 route 的 query state，不创建运行时动态 segment。
- 知识库是全局资源，不显示在某个 Project 或 Thread 分组内部。

### 6.2 `/knowledge` 目录页

目录页包含：

- 标题“知识库”和一句简短中文说明。
- 搜索框，按名称和描述过滤。
- 主要操作“新建知识库”。
- 空状态：解释知识库用于集中管理可供智能体检索的资料，并提供创建按钮。
- 知识库列表，默认按 `updated_at` 降序；每项显示名称、描述摘要、文档数量、处理中/失败数量和最后更新时间。
- 行级菜单：重命名、删除。删除必须使用 `AlertDialog` 明确显示会删除文档、版本、向量和本机 artifact。

首版不做目录树、标签、分享、权限或拖动排序。

### 6.3 `/knowledge?base=<knowledge_base_id>` 详情状态

Desktop 采用 Next.js App Router static export，运行时新建的 knowledge base ID 无法在 build time 交给 `generateStaticParams()`。因此首版不创建 `/knowledge/[knowledgeBaseId]`：`/knowledge` 无 `base` 参数时显示目录，有合法 `base` 参数时显示详情。知识库选择属于可刷新、可前进/后退的导航状态，使用 query parameter；业务数据仍以 api-server 为权威，不复制到 URL。

详情页包含：

- Breadcrumb：“知识库 / {名称}”。
- 标题、描述和“添加资料”主操作。
- 资料添加面板中央并列“上传文件”和“网页链接”两个按钮；首版不显示参考图中的“截图”按钮，也不呈现 dropzone 或拖放提示。
- 资料添加面板从已验证的 ingestion-policy 显示分段上限；当前候选是 200 MB / 实测 200 页，完整 matrix 尚未通过。超限 PDF 会自动分段，其他超限格式会给出转换为 PDF 的操作提示，不能把 provider 分段上限写成整份 PDF 的拒绝线。
- 文档表格：文件名、类型、大小、当前版本、处理阶段、进度、更新时间、操作。
- 状态使用 `Badge` + `Progress`，不能只用颜色表达。
- 失败行显示可操作的中文短消息，并提供“重试”；provider 原始响应、token、URL、task_id、路径和 stack trace 不进入 UI。
- 点击行打开 `Sheet`，显示安全元数据、版本历史、SHA-256 前缀、MinerU model、页数、block/chunk/point 数量、各阶段耗时和失败类别。
- 删除文档使用 `AlertDialog`，说明所有历史版本、Qdrant points 和本机 artifact 都会删除。

#### 文件按钮

- 点击“上传文件”调用 Tauri 原生多选；一次选择最多 20 个文件，这是应用并发与反馈边界，不是 MinerU 的 200 个批量上限。
- Tooltip 显示支持格式、一次 20 个文件、PDF 超限自动分段，以及非 PDF 超限需转换的差异。
- 超限 PDF 预检完成后，如果预计生成超过 5 个 MinerU 任务，job 进入“等待确认”，显示页数、分段数和可能产生的外部调用成本；用户确认后才提交 provider。

#### 网页链接按钮

- “网页链接”位于“上传文件”右侧，采用 globe 图标；不放到设置页、表格行菜单或 Tauri native picker 中。
- 点击后打开 `Dialog`，标题“添加网页链接”，说明“添加一个公开网页或可公开下载的文件链接”。
- 首版每次只提交一个 HTTPS URL，使用单行 URL input；取消不创建 job，提交后 Dialog 关闭并在文档表格产生一行。
- 行显示网页标题；无法取得标题时显示安全的 `hostname/path`，不显示 query、fragment、userinfo 或签名参数。
- 同一 canonical URL 可再次提交以创建新版本；是否跳过后续 embedding 由抓取后的内容 fingerprint 决定，而不是只比较 URL 字符串。
- 登录页、需要 cookie 的页面、内网页面和无法由 MinerU crawler 读取的网页显示可操作错误，不承诺通过 Desktop WebView 代抓。

### 6.4 处理状态

对用户显示下列稳定阶段：

| UI 状态 | 含义 |
| --- | --- |
| 排队中 | 已安全复制原件，等待后台处理 |
| 等待确认 | 超限 PDF 将产生较多外部解析任务，等待用户确认 |
| 准备分段 | 正在检查 PDF 并生成页码/大小受限的派生分段 |
| 抓取网页 | 正在校验公开 URL 或通过 MinerU HTML crawler 解析 |
| 上传解析 | 正在通过 MinerU SDK 上传/提交 |
| MinerU 解析 | 远程任务正在处理或轮询 |
| 保存解析结果 | 正在校验、下载和解包完整结果 |
| 合并分段 | 正在映射全局页码、去除 overlap 重复并恢复相邻关系 |
| 规范化 | 正在建立 block 和 coverage manifest |
| 分块 | 正在生成结构感知 chunk |
| 生成文本向量 | OpenAI dense 与 BM25 sparse |
| 生成视觉向量 | OpenRouter Gemini Embedding 2 |
| 写入 Qdrant | points 正在 staging / 校验 |
| 已完成 | coverage gate 通过，版本已发布 |
| 需要处理 | 非 PDF 原件超限、单页 PDF 仍超限或网页需要用户更换来源 |
| 失败 | 任务保留可重试状态和安全错误类别 |
| 删除中 | 正在删除 points 和 artifacts，可恢复重试 |

Frontend 通过 public status endpoint 轮询；首版不引入 WebSocket、SSE 或浏览器持久任务状态。页面刷新后必须由服务端状态恢复 UI。

### 6.5 组件和目录

使用当前技术栈和已有 shadcn/ui primitives：Table、Progress、Badge、Breadcrumb、AlertDialog、Sheet、Button、Input、DropdownMenu、Skeleton。不得安装功能重叠的第二套 UI library。

确认的目标组织结构：

```text
apps/desktop/src/
  app/
    (knowledge)/
      layout.tsx
      __tests__/
        layout.test.tsx
      knowledge/
        page.tsx
        __tests__/
          page.test.tsx
  components/
    api-server-provider.tsx
    app-sidebar.tsx
    knowledge/
      knowledge-page.tsx
      catalog/
        knowledge-list.tsx
        knowledge-empty-state.tsx
        knowledge-form-dialog.tsx
      detail/
        knowledge-header.tsx
        document-table.tsx
        document-details-sheet.tsx
      ingestion/
        source-panel.tsx
        url-dialog.tsx
        oversize-dialog.tsx
        ingestion-list.tsx
      shared/
        status-badge.tsx
        delete-dialog.tsx
      __tests__/
  hooks/
    use-knowledge-catalog.ts
    use-knowledge-detail.ts
    use-knowledge-ingestions.ts
  lib/
    api-server/
      knowledge-contract.ts
      knowledge-client.ts
    desktop/
      knowledge.ts
```

`(knowledge)/layout.tsx` 只提供知识库页面的高度、滚动和 section shell，不重复 Root Layout、TitleBar、Sidebar 或 provider。`knowledge/page.tsx` 保持 route-only，通过 `Suspense` 包裹读取 `useSearchParams()` 的 `knowledge-page.tsx`；组件不使用 Server Action 或 Next Route Handler。

当前 `MyAssistantProvider` 同时订阅 Agent 与 api-server lifecycle，并把 API connection 包在 Project-specific context 中。知识库作为第二个 Business API domain 接入时，先将 api-server lifecycle 提取为根级 `ApiServerProvider`，再由 `MyAssistantProvider`、Project UI 与 Knowledge UI 共同消费；`MyAssistant.tsx` 继续是唯一 `useStreamRuntime` / `AssistantRuntimeProvider` owner，不创建第二个 assistant runtime。

`knowledge-client.ts` 只调用 public knowledge API；`lib/desktop/knowledge.ts` 是窄、typed、runtime-validated IPC adapter。hooks 只组合 server-authoritative catalog/job 状态和轮询，不把知识库业务状态持久化为第二份 browser store。

文件拆分以职责为边界；implementation plan 应以当时源码收敛，避免为纯转发创建碎片组件。所有用户可见文案使用中文；内部 route 和 code identifier 使用职责名称，不带产品前缀。

## 7. Tauri 文件意图与 api-server lifecycle

### 7.1 lifecycle

知识库必须复用 Project Phase 1 的单一 api-server child process、loopback port、readiness、public principal、Tauri internal principal、日志脱敏和退出清理：

- 不启动第二个 Python server。
- 不创建 knowledge-specific port/token/process tree。
- api-server 未 ready 时，知识库页面显示统一服务不可用状态；不得自行启动旁路服务。
- 本设计只在并行 api-server lifecycle 已完成、测试通过并成为当前证据后实施。

### 7.2 原生选择

Frontend 调用窄 typed command，传入 `knowledge_base_id`；Rust 调用 Tauri dialog 的 multi-file picker，并应用与已通过 compatibility matrix 的 accepted set 一致的显示 filter。选择结果不得作为路径数组返回 React。

Rust 直接以 Tauri internal principal 调用：

```text
POST /api/internal/v1/knowledge-bases/{knowledge_base_id}/ingestions
```

request 只在 Rust 与 api-server 之间包含：

- picker 返回的 raw path；
- 本次选择的顺序；
- app-lifetime idempotency key。

api-server 必须在 internal request 返回成功前完成：regular-file / symlink policy 校验、后缀和 signature 基础校验、大小校验、复制到 staging、SHA-256 计算、fsync/atomic rename 和 metadata transaction。远程 MinerU 调用在后台继续，不要求 picker command 保持连接。

### 7.3 原生拖放（Phase 1 NO-GO）

2026-09-12 检查锁定的 Tauri 2.11.2 / Wry 0.55.1：Tauri `manager/webview.rs` 的 `on_webview_event` 在 Enter/Drop 时把 `paths` 直接发送到 WebView；`dragDropEnabled` 省略时默认为 true。增加 Rust observer 不会拦截这条内置事件通道。

Phase 1 使用 native multi-file picker 和 public HTTPS URL，main window 显式配置 `dragDropEnabled: false`。不注册 drop intent command、event、permission 或 React drag listener；不增加 COM/OLE hooks。拖放等待官方支持且经过真实 Windows WebView 验证的 Rust-only bridge。

这次 NO-GO 来自锁定源码和配置回归测试；真实 OS 拖放/WebView smoke 尚未运行，不能表述为原生路径保密验收已通过。

不得通过 DOM `File.path`、JS plugin scope 或事件 payload 暴露本机绝对路径。

Tauri 侧确认新增以下职责目录，而不是 server 目录：

```text
apps/desktop/src-tauri/src/knowledge/
  mod.rs
  commands.rs
  dialog.rs
  client.rs
  types.rs

apps/desktop/src-tauri/tests/
  knowledge_commands.rs
```

文件职责：

- `dialog.rs`：使用官方 Tauri dialog Rust API 执行 native multi-file picker，并提供与 compatibility matrix 一致的 UX filter。
- `client.rs`：只向已 ready 的既有 api-server 发送固定 internal HTTP request；不接受任意 endpoint 或 path。
- `commands.rs`：组合 dialog / client，映射安全 IPC DTO 与 typed error。
- `types.rs`：只定义 WebView 可见的 safe request/response/error，不定义 MinerU、Qdrant 或业务 schema。
- `mod.rs`：控制 module export；`lib.rs` 仍是唯一 command registration 和 application composition root。

该目录只拥有 native picker 和 internal HTTP handoff；它不是 `knowledge_server`，不拥有单独 process、port、token 或 lifecycle，也不得包含 MinerU、embedding、Qdrant 或业务 catalog 实现。custom command 必须进入 Tauri permission/capability 的最小授权与 `tests/minimal_ipc_surface.rs` 审计。最终文件数量可在 implementation plan 中按实际职责收敛，但不能重新合并为通用 filesystem 或 HTTP proxy。

## 8. api-server knowledge module

### 8.1 代码位置

```text
apps/backend/api-server/src/modules/knowledge/
  __init__.py
  enums.py
  models.py
  schemas.py
  crud.py
  service.py
  routes.py
  internal_routes.py
  ingestion/
    __init__.py
    pipeline.py
    worker.py
    checkpoints.py
    ports.py
    sources/
      __init__.py
      local_file.py
      url.py
      pdf_segments.py
    stages/
      __init__.py
      parse.py
      normalize.py
      chunk.py
      embed.py
      indexing.py
      coverage.py
  artifacts/
    __init__.py
    store.py
    manifest.py
    archive.py
    path_policy.py
  integrations/
    __init__.py
    mineru.py
    openai_embeddings.py
    openrouter_embeddings.py
    qdrant.py

apps/backend/api-server/tests/
  unit/modules/knowledge/
  integration/knowledge/
  compatibility/knowledge/
```

这是 `modules/projects` 的 sibling，不是 `projects` 子目录，也不是 `apps/backend` 共享 package。依赖方向仍为 `interfaces -> modules -> infrastructure`：route 薄，knowledge service 是 transaction、version publish、retry、delete 和 coverage invariant 的 owner。

顶层 `models.py`、`schemas.py`、`crud.py`、`service.py`、`routes.py` 与 `enums.py` 保留 api-server 既有 vertical-slice 约定；复杂摄取再按以下三类拆分：

- `ingestion/`：持久状态机、恢复 checkpoint、source routing 和 load -> parse -> normalize -> chunk -> embed -> index -> coverage 编排。
- `artifacts/`：原件、完整 MinerU ZIP/解包结果、manifest、quarantine 与安全 path/archive policy；它不删除或改写未识别的 MinerU 文件。
- `integrations/`：外部官方 SDK/API 的唯一 concrete boundary。使用官方名称 `MinerU`、`OpenAIEmbeddings`、OpenRouter Embeddings API 和 `QdrantClient`，不创建带 `OpenDesign` 前缀的 Loader/Adapter 类名。

`ingestion/ports.py` 只定义 pipeline 可替换/testable 的窄 Protocol；unit test 使用 fake port，不伪造 production success。`worker.py` 首版仍运行在同一个 api-server process 内，所有 job/checkpoint 在 PostgreSQL 持久化；它不是第二个 deployable unit。若以后采用目标架构中的 Taskiq，只替换 task dispatch adapter，不移动业务 pipeline。

`tests/compatibility/knowledge/` 是显式 opt-in provider contract gate，覆盖真实 MinerU、OpenAI、OpenRouter 和本机 Qdrant；默认 unit/integration suite 不产生外部费用。测试 collection/database 使用唯一名称并由创建它的 fixture 清理，不触碰 operator-managed 正式数据。

模块 route 的调用边界固定如下：

| Caller | Module owner | API namespace |
| --- | --- | --- |
| Desktop Frontend | `routes.py` | `/api/v1/knowledge-*` |
| Tauri native file ingress | `internal_routes.py` | `/api/internal/v1/knowledge-*` |
| Future Agent Server retrieval | future `agent_routes.py` | `/api/internal/v1/agent/knowledge-*` |

本轮不创建 `agent_routes.py` 或 `retrieval/` 空目录；它们只在第 19 节的 Hybrid RAG 阶段加入。`interfaces/api/v1/__init__.py` 与 `interfaces/api/internal/v1/__init__.py` 分别是 public/internal router aggregator，`interfaces/api/dependencies.py` 组合 service 和 concrete integration，业务 component 不自行构造 provider client。

实现时应同步修订 api-server 本地说明中“PostgreSQL 是唯一数据库”的歧义，改为：

> PostgreSQL 是唯一关系型、事务型 business database；Qdrant 是 knowledge module 的 retrieval/vector store，不可作为通用 business database。原件和完整解析产物属于 artifact store。

### 8.2 Public API

首版 public API：

```text
POST   /api/v1/knowledge-bases
GET    /api/v1/knowledge-bases
GET    /api/v1/knowledge-ingestion-policy
GET    /api/v1/knowledge-bases/{knowledge_base_id}
PATCH  /api/v1/knowledge-bases/{knowledge_base_id}
DELETE /api/v1/knowledge-bases/{knowledge_base_id}

GET    /api/v1/knowledge-bases/{knowledge_base_id}/documents
GET    /api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}
DELETE /api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}
GET    /api/v1/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions

POST   /api/v1/knowledge-bases/{knowledge_base_id}/url-ingestions

GET    /api/v1/knowledge-ingestions/{job_id}
POST   /api/v1/knowledge-ingestions/{job_id}/retry
POST   /api/v1/knowledge-ingestions/{job_id}/confirm
```

Public schema 可以包含 display filename、extension、MIME、size、hash prefix、stage、progress、counts、timestamps、sanitized error code 和 version number。它不得包含 absolute/relative disk path、provider URL、credential、raw MinerU response、Qdrant point payload、PostgreSQL key 或 internal token。

`GET /api/v1/knowledge-ingestion-policy` 是只读、安全的跨语言输入策略来源，返回 `accepted_extensions`、`max_files_per_selection`、`max_local_source_bytes`、`provider_submission_bytes`、`provider_submission_pages`、`pdf_auto_segmentation` 与 `segment_confirmation_threshold`。这些字段来自 api-server 已验证的 provider policy 和 application resource caps；响应不包含 credential、provider URL 或可变 model selector，Rust picker 与 Frontend 文案不得另写一份格式/上限常量。

文件 bytes 不经 public WebView endpoint 上传；本机文件始终走 Tauri internal intent。URL ingestion 是普通 business intent，可由 Frontend 使用 public principal 调用，但 URL 的解析、网络访问、redirect 检查和 MinerU 调用全部在 api-server 完成。

`POST .../url-ingestions` request 只接受一个 `url` 字段。Response 返回安全 job/document DTO，不回显原始 URL；重复提交依赖 idempotency key。`POST .../confirm` 只允许确认仍处于 `awaiting_confirmation` 的 job，不能改变分段范围、provider model 或安全限制。

### 8.3 Internal API

首版仅增加一个 path-sensitive endpoint：

```text
POST /api/internal/v1/knowledge-bases/{knowledge_base_id}/ingestions
```

- 只接受既有 Tauri internal principal。
- 不出现在 public OpenAPI。
- route 只验证 auth/schema 并调用 service。
- 每个 path 生成独立 result；一个文件失败不伪造其他文件成功。
- request/repr/log/exception 均不得输出 raw path。

### 8.4 后台任务模型

首版不引入新的 Redis/Celery deployable unit。api-server 使用受控的进程内 worker queue，但所有 job 状态和 stage checkpoint 持久化在 PostgreSQL：

- api-server 重启后扫描非终态任务并从最近安全 checkpoint 恢复。
- worker 并发为服务端固定配置，初始建议 MinerU 2、OpenAI 4、OpenRouter embedding request 1、Qdrant write 2；这不是 UI 设置，Phase 0 通过 rate-limit 和资源测试校准。
- 远程请求有 deadline、指数退避、jitter 和最大尝试次数。
- 重试必须复用已完成且校验通过的前置 artifact，不重复收费调用。
- task cancellation 不是首版目标；删除请求进入 deletion state，并在当前不可中断调用结束后清理。

## 9. 三种持久化各自保存什么

### 9.1 PostgreSQL：事务 metadata

建议 aggregate：

| 表 | 责任 |
| --- | --- |
| `knowledge_bases` | 名称、描述、排序/更新时间、删除状态 |
| `knowledge_documents` | 归属、source kind、display filename/URL、source identity、当前发布版本指针、状态 |
| `knowledge_document_versions` | 版本号、source/content hash、source metadata、MinerU/segment metadata、artifact manifest ref、counts、发布状态 |
| `knowledge_ingestion_jobs` | stage、progress、attempt、checkpoint、embedding provider/model/dimensions、provider request ID/usage、安全错误、时间 |
| `knowledge_deletion_jobs` | 可恢复删除 journal 和各 store 的完成标记 |

PostgreSQL 不保存：完整原件 bytes、完整 MinerU JSON、Markdown、图片、chunk 正文副本或 embedding vector。必要的短 display metadata 和计数不算知识正文。

### 9.2 artifact store：byte-for-byte 事实源

根目录从 `API_SERVER_DATA_DIR` 派生：

```text
{API_SERVER_DATA_DIR}/knowledge/
  artifacts/
    {knowledge_base_id}/
      {document_id}/
        {version_id}/
          source/
            original.{ext}
            source.json
          mineru/
            segments/
              {segment_id}/
                raw-result.zip
                extracted/
                  ...该次 MinerU 结果的全部文件，保持相对路径...
          derived/
            source-segments.json
            segments/
              {segment_id}.pdf
            normalized-blocks.jsonl
            chunks.jsonl
            visuals/
              ...仅在 embedding provider 需要时生成的格式兼容副本...
          manifests/
            artifacts.json
            coverage.json
  staging/
    {job_id}/
  quarantine/
    {job_id}/
```

约束：

- 小文件也统一建一个 `full` segment；不得为大小不同维护两套摄取状态机。
- `source/original.*`、各 segment 的 `raw-result.zip` 和 `extracted/**` 一经校验成功即 immutable。
- 本机文件和直接文件 URL 在 `source/original.*` 保存 byte-for-byte 原件；普通网页没有可定义的稳定“原始文件”，`source.json` 保存脱敏 URL identity、抓取时间和 provenance，MinerU 返回的 HTML/Markdown/JSON/asset 作为完整解析快照保存，但不得称为服务器原始 HTTP response。
- `derived/source-segments.json` 保存每段的 core page range、submitted overlap range、原文件页码映射、segment hash/size 和 MinerU task identity。
- ZIP 解包必须阻止 zip-slip、absolute path、device file、symlink 和解压炸弹；失败内容进入 quarantine。
- 未识别的新 MinerU 文件也完整保留，不因当前代码不知道用途而删除。
- `manifests/artifacts.json` 保存每个文件的 relative path、size、SHA-256、media type、来源和生成阶段。
- `manifests/coverage.json` 保存每个 raw/normalized block 到 chunk、Qdrant point、named vector 和安全 artifact reference 的覆盖关系。
- 派生数据不得回写或重命名 raw MinerU 文件。
- provider 只接受特定图片格式时，可在 `derived/visuals` 创建 PNG/JPEG 兼容副本；原始视觉资产仍完整保留，并在 manifest 中记录转换关系和 hash。

Windows 默认实际位置由 Tauri application identifier 决定，概念上位于 `%LOCALAPPDATA%/<application-identifier>/knowledge`。代码不得硬编码用户名、盘符或展示该路径。

### 9.3 Qdrant：全部可检索表示

Qdrant 保存：

- 每个 MinerU content-bearing block 的可检索 point 或 point 集合；
- 文本 dense、BM25 sparse、视觉 multimodal named vectors；
- 规范化文本、caption、LaTeX/Markdown/HTML、页码、bbox、层级、block relation；
- 对应 raw block 的 JSON 边界；
- source/artifact 的安全相对 reference 和 SHA-256；
- knowledge base、document、version 和 point kind filter metadata。

Qdrant 不保存：

- 原件或完整 ZIP 的 base64 副本；
- secret、absolute path、provider URL 或 raw error；
- 业务 catalog 的唯一权威状态。

这一区分不删除图片：图片 bytes 完整保留在 artifact store，图片语义通过 Gemini Embedding 2 vector 进入 Qdrant，caption/OCR/周边文本通过 OpenAI + BM25 进入同一 point 或关联 point。

## 10. 文件类型与 MinerU routing

首版候选输入矩阵如下；最终 accepted set 以精准解析 endpoint 的 compatibility gate 为准：

| 类别 | 扩展名 | MinerU model | 首版状态 |
| --- | --- | --- | --- |
| PDF | `.pdf` | `vlm` | 精准解析文档明确支持，仍需真实 fixture |
| 图片 | `.png`, `.jpg`, `.jpeg`, `.jp2`, `.webp`, `.gif`, `.bmp` | `vlm` | 逐扩展名通过精准解析 fixture 后开放 |
| Word | `.doc`, `.docx` | `vlm` | 精准解析文档明确支持，仍需真实 fixture |
| PowerPoint | `.ppt`, `.pptx` | `vlm` | 精准解析文档明确支持，仍需真实 fixture |
| Excel | `.xls`, `.xlsx` | `vlm` | 两种格式的真实 Precision fixture 与完整 artifact 已通过 |
| HTML | `.html`, `.htm` | SDK 的 `html`，映射官方 `MinerU-HTML` | 两种扩展名的真实 fixture 与完整 artifact 已通过 |

约束：

- 后缀 filter 只是 UX；api-server 仍检查 regular file、大小、空文件、扩展名与基础 signature 一致性。
- 当前 200 MB / 实测 200 页只限制一次 MinerU provider submission，不再作为所有本机文件的统一拒绝条件；实施代码从已验证的 provider policy 读取该值，不散落魔法常量。
- 一次应用提交最多 20 个文件；这是已完成上传、逐文件身份关联、终态与完整 ZIP 校验的应用并发边界，不宣称已证明 provider 文档中的 200 文件上限。
- 默认启用 MinerU table / formula，OCR 保持 API 默认；若扫描件质量需要自动 retry，可由明确错误规则切换 OCR，而不是让用户选择模型。
- `pipeline` 只作为明确可恢复错误的受控 fallback；fallback 必须记录为新 attempt，不能悄悄改变结果。
- 不使用 Agent 轻量解析 API，因为它只返回 Markdown，无法满足完整 artifact 和多模态边界要求。
- 不得为了补齐 Excel 而静默降级到轻量解析 API。若精准解析 compatibility 未通过，picker、URL file routing 和 public schema 必须一致拒绝 `.xls/.xlsx`，返回可操作的 `unsupported_source_type`；通过后才能同时开放这些合同。

### 10.1 PDF 超限处理

首版自动处理超过 200 MB、超过当前实测 200 页或同时超限的 PDF：

1. 先把原 PDF byte-for-byte 保存为 `source/original.pdf` 并计算 SHA-256。
2. 使用本机 page-preserving PDF library 读取页数、加密状态和每页可复制性；不得通过 OS print dialog、Office automation 或有损截图偷偷改变原件。
3. 创建连续 PDF segment。每个提交 segment 的 submitted page count（包含 overlap）不得超过 compatibility phase 验证的 provider page limit，当前为 200 页；bytes 采用 180 MiB 的保守 ceiling。如实际 endpoint 拒绝或仍超限，按页范围二分缩小，直到同时满足两项限制。不要把页数常量写入 splitter 的类名、文件名或数据库 schema。
4. 相邻 segment 默认携带最多 2 页 overlap。每页只有一个 `core_owner_segment_id`，overlap 仅用于跨页上下文，不能产生重复检索 point。
5. 每个 segment 独立提交 MinerU、保存完整 ZIP/解包结果和 task metadata。
6. normalizer 将 segment-local page index 映射回 original page index；以 core owner 选择正式 block，overlap block 用于恢复跨页段落/标题/表格关系并记录 dedupe decision。
7. coverage gate 要求原 PDF 的每一页恰有一个 core owner、所有 submitted page 均可追踪、每个 segment 的完整产物和 hash 存在。

如果单独一页生成的 page-preserving PDF 仍超过 180 MiB，可以先执行不改变可见内容的 PDF stream/object compaction；仍超限则以 `pdf_single_page_too_large` 停止并提示用户优化该页或改用未来的 self-hosted MinerU。首版不自动 rasterize、降分辨率或裁成图片块，因为这会改变原件的可搜索内容和精度。

应用接受用于自动分段的 PDF 原件默认上限为 2 GiB；这是 OpenDesign 的本机资源保护值，不是 MinerU 官方限制。超过该值返回 `source_exceeds_local_limit`。实施 compatibility phase 必须验证大文件采用 streaming copy/hash、临时空间预算和取消/重启恢复，不能整文件读入内存。

自动分段是对官方“拆分后重试”的产品化实现，但无法与一次完整长文档解析完全等价。特别长的跨页段落、跨多页表格或章节推理可能在 segment 边界损失全局上下文；UI 和 manifest 必须记录 `segmented=true` 及 overlap。需要完整长文档模型上下文时，正确的未来方案是增加 operator-managed self-hosted MinerU，而不是假装 Precision API 没有限制。

### 10.2 非 PDF 超限处理

Word、PowerPoint、Excel 的“页”取决于字体、打印设置和渲染引擎，legacy `.doc/.ppt/.xls` 也无法在 api-server 中可靠按页复制。因此首版：

- 不对 Office 文件进行二进制切块；那会生成损坏文件。
- 不静默安装或调用 Microsoft Office / LibreOffice 转换。
- 文件超过当前已验证的 provider byte limit，或 MinerU 返回 compatibility matrix 归类为格式/转换失败的错误时，job 进入 `action_required`，提示“请先导出为 PDF 后重新上传；PDF 将自动分段”。不得把易变化的 provider 数字错误码直接固化为业务语义。
- 原始 Office 文件仍保留到用户删除该失败任务，以便审计和重试；失败文件不写 Qdrant。
- 单张图片超过 200 MB 时同样进入 `action_required`。首版不自动降低分辨率、丢弃 GIF frame 或改变 JP2/WebP 编码；用户需要先生成受控的较小副本。

后续若要全自动处理超限 Office，必须以独立 Spec 引入可复现的 office rendering deployable dependency，并验证字体、分页、公式、图表和宏安全；不能把它塞进 PDF splitter。

### 10.3 URL source

网页链接有两条明确路径：

1. **Direct file URL**：URL 指向 MinerU 支持的文件。api-server 在 SSRF 校验后流式下载到 staging，限制下载 bytes，把完整 bytes 保存为 `source/original.*`，然后进入与本机文件相同的 hash、PDF 分段和摄取流水线。
2. **Web page URL**：URL 指向公开 HTML 页面。api-server 调用官方 `MinerU.crawl(url)` / HTML model，保存所有返回格式和资产，再进入相同 normalizer、embedding、Qdrant 和 coverage gate。

首版 URL 合同：

- 每个 request 一个绝对 HTTPS URL；拒绝 userinfo、fragment、非 443 显式端口、IP literal、localhost、private/link-local/loopback/multicast/reserved address 和非公网 DNS 结果。
- Direct file download 的每个 redirect 都重新解析和 DNS/IP 校验，最多 3 跳；Content-Length 不可信，始终以 streaming byte counter 执行上限。
- Web page URL 由外部 MinerU 服务抓取，不赋予 api-server 任意本机网络代理能力；提交前仍拒绝明显的本机、内网和 credential-bearing URL。
- 不支持 `file:`, `data:`, `ftp:`, `javascript:`, `ws:` 等 scheme，不接受 HTML 表单、header、cookie 或 authorization 输入。
- 完整 URL 仅在 job 执行/重试需要时存在于受限私有字段；terminal 后必须清除原始 URL，只保留去掉 query/fragment/userinfo 的 display URL 和完整 URL SHA-256。首版不因 URL ingestion 新增通用 secret store。
- 同一 URL 的网页可变化。网页版本的 `content_fingerprint_sha256` 根据规范化内容和 asset hashes 的确定顺序计算；只有 fingerprint 相同才跳过 embedding/Qdrant，不能只按 URL 去重。
- MinerU 官方只保证公开 URL crawler；JavaScript-only、登录态、地区限制、anti-bot 或超大网页失败时返回可操作错误。首版不借用 Desktop WebView cookies，也不生成浏览器截图作为替代内容。

## 11. 摄取状态机与版本语义

### 11.1 状态机

```text
accepted
  -> staged
  -> awaiting_confirmation (only high-segment-count PDF)
  -> source_prepared
  -> mineru_submitted
  -> mineru_processing
  -> artifacts_saved
  -> normalized
  -> chunked
  -> embedded
  -> qdrant_staged
  -> coverage_verified
  -> published

预检/解析阶段 -> action_required
去重预检 -> duplicate
任意阶段 -> retryable_failed | terminal_failed
删除请求 -> deleting -> deleted | delete_failed
```

每次 stage 完成必须同时写持久 checkpoint 和对应 artifact hash/count。仅写一个进度百分比不足以恢复。

### 11.2 SHA-256 去重

- api-server 在 staging 中计算完整 source SHA-256。
- 同一知识库内存在相同 hash 的已发布版本：不调用 MinerU / OpenAI / OpenRouter，返回 `duplicate` 并指向现有 document/version。
- 不同知识库允许相同 bytes，因为归属和删除生命周期不同；首版不做跨库物理去重。
- 同一 document display filename 但 hash 改变：创建新 version。
- 文件名变化但 hash 相同：首版视为同内容重复，不生成第二套向量；允许单独更新 display filename 的行为应在 plan 中明确。
- 网页没有稳定原件 bytes：以 canonical URL identity 建立 document，以 `content_fingerprint_sha256` 判断内容是否产生新版本。

### 11.3 发布

新版本必须全部完成后再替换旧版本：

1. 旧版本保持 current、可检索。
2. 新 points 以 version ID 写入 Qdrant staging，并等待写入确认。
3. coverage gate 校验 block / asset / vector / point 数量和 manifest hash。
4. PostgreSQL 单事务切换 `current_version_id` 并标记新版本 published。
5. 旧 artifacts 保留，旧 Qdrant points 暂时保留但不是 current。

未来 api-server 检索必须先从 PostgreSQL 取得当前发布 version IDs，再以 `knowledge_base_id` + `version_id` 过滤 Qdrant。不得只相信易受部分更新影响的 `is_active` payload。因此版本切换的权威原子点在 PostgreSQL，而 searchable content 仍全部位于 Qdrant。

### 11.4 删除

- 删除 knowledge base 递归删除其 document/version points 和 artifacts。
- 删除 document 删除所有 versions，不只是 current。
- 顺序由持久 deletion journal 驱动：禁止新写入 -> 删除 Qdrant points -> 删除 artifact tree -> 清理/墓碑 metadata。
- 每一步幂等；进程中断后继续。
- 任一 store 删除失败时 UI 显示“删除失败，可重试”，不得把对象伪装成已删除。
- 删除是不可恢复操作，必须由 UI 明确确认。

## 12. MinerU 原始边界与规范化合同

### 12.1 raw 优先级

每次解析必须保存 SDK 获得的完整 ZIP，再解包全部文件。规范化时按下列优先级读取：

1. `content_list_v2.json`：如果存在，用于页级统一结构；它仍是 development format，不能作为唯一事实副本。
2. `content_list.json`：稳定 flat reading order fallback 和交叉校验。
3. `middle.json`：补充 block hierarchy、bbox、page size 和无法从 content list 恢复的结构。
4. Markdown / HTML / LaTeX 与 asset files：作为内容表示和回查来源。
5. 未识别结构：保留 raw JSON，并生成 generic normalized block；不得静默丢弃。

### 12.2 NormalizedBlock

规范化记录至少包含：

```text
block_id                  deterministic within version
source_format             content_list_v2 | content_list | middle | derived
source_pointer            JSON pointer / file + ordinal
type / sub_type
parent_block_id
previous_block_id
next_block_id
page_index
bbox / page_size
bbox_coordinate_space
section_path
reading_order
text
text_format               plain | markdown | html | latex | code
captions[] / footnotes[]
asset_refs[]
raw_block                 exact corresponding JSON object; private normalized artifact only
raw_block_sha256
```

如果上游把 caption、footnote、header 等作为嵌套字段而不是独立 item，normalizer 必须为它们派生稳定 child block，同时保留 parent relation；不得通过拼接让边界消失。

### 12.3 完整覆盖原则

“完整进入 Qdrant”定义为**检索覆盖完整**，而不是把每个二进制复制成 JSON：

- 每个 content-bearing MinerU block 都必须映射到至少一个 Qdrant point。
- 每个文本字段必须出现在 point payload，并拥有 `text_dense` 和 `text_sparse`，除非字段为空。
- 每个图片、图表、seal、表格截图、公式截图或 standalone image 必须拥有 `multimodal_dense`。
- 每个视觉 block 的 caption、footnote、OCR 和 section context 同时进入文本向量。
- table 同时保留 Markdown/HTML/结构化文本和视觉向量；不得只保留表格截图或只保留 Markdown。
- formula 同时保留 LaTeX/文本和可用的视觉向量。
- header、footer、page number、aside、reference 等辅助 block 不删除；通过 `block_role` 和未来融合权重降噪。
- 未识别新类型生成 `unknown` point，保存 raw block 和可提取文本/资产；如果无法形成任何表示，整次 job 以 `mineru_output_unsupported` 失败，不允许显示完成。
- 若原件本身是图片且 MinerU 未返回单独 asset，则 `source/original.*` 作为该 block 的视觉来源。

本设计能保证“每个可识别边界被索引”的结构覆盖，不能承诺任意自然语言查询都 100% 找回每个边界。召回质量必须由后续 retrieval eval 量化。

### 12.4 Coverage manifest

`manifests/coverage.json` 对每个 raw/normalized block 记录：

```text
source_pointer
raw_block_sha256
normalized_block_ids[]
chunk_ids[]
qdrant_point_ids[]
vector_names[]
asset_refs[] + asset_sha256[]
warnings[]
coverage_status
```

文档只有在下列条件全部成立时才能 `published`：

- raw ZIP 和 extracted manifest 完整且 hash 可复验；
- 所有 referenced asset 存在且 hash 匹配；
- 所有 content-bearing block 的 coverage status 为 complete；
- 所有期望向量维度、距离和 model metadata 与 collection schema 一致；
- Qdrant point IDs 可读取且数量与 manifest 一致；
- 无 unknown block 被静默跳过。

## 13. 分块策略

首版采用结构感知的 flat chunk，不采用 semantic chunker、parent-child retriever 或整页 OCR 粗切：

1. 先以 MinerU title / section / page / block reading order 建立 section context。
2. 普通文本先用 LangChain `MarkdownHeaderTextSplitter` 保留标题路径。
3. 超长 section 再用 `RecursiveCharacterTextSplitter`。
4. 默认目标约 800 tokens、overlap 约 120 tokens；以 OpenAI tokenizer 计数，不以字符数伪装 token。
5. 不跨 knowledge base、document、version、section 或不相容 block type 合并。
6. 每个 chunk 保留 parent block、前后 chunk、page range、bbox list 和 source pointer。
7. table 优先按完整表格索引；超出 embedding 限制时按行组切分并重复标题、caption 和 column header，视觉 point 仍保持完整表格截图。
8. formula、短 caption、header/footer 和独立 list item 默认不拆；代码按 block 和语言边界拆。

800/120 是首版评测基线，不是用户可配置 UI，也不是官方强制值。后续必须通过真实中文工程资料 retrieval eval 决定是否调整。

## 14. Qdrant collection contract

### 14.1 Collection 与 named vectors

单一 collection 名称：`knowledge`。

| 名称 | 类型 | 模型 | 维度 | 距离 | 用途 |
| --- | --- | --- | --- | --- | --- |
| `text_dense` | dense | OpenAI `text-embedding-3-small` | 1536 | Cosine | 文本语义 |
| `text_sparse` | sparse | FastEmbed `Qdrant/bm25` | sparse | IDF modifier | 关键词、编号、术语 |
| `multimodal_dense` | dense | OpenRouter `google/gemini-embedding-2` | 768 | Cosine | 图片/图表/表格/公式视觉语义 |

本机/self-hosted Qdrant 不假设启用 Qdrant Cloud Inference：

- api-server 使用 OpenAI SDK 生成 text dense。
- api-server 使用 OpenRouter 官方 `/api/v1/embeddings` contract 生成 multimodal dense。
- api-server 使用 FastEmbed 生成 BM25 sparse。
- api-server 将 raw vectors 写入 Qdrant。

不允许使用同名 vector 写入不同维度或模型。当前知识库 collection 尚未实现，因此本次 Spec 替换不需要迁移已有 vector；一旦存在已发布数据，模型、维度、normalization 或 sparse tokenizer 变更必须重新生成受影响的全部向量，并使用新 named vector 或明确的 blue/green migration，不能原地混写或只更新 query model。

### 14.2 Point 粒度

`point_kind` 至少包括：

- `text_chunk`
- `image`
- `chart`
- `table`
- `formula`
- `code`
- `auxiliary`
- `unknown`

一个 point 可以同时持有多个 named vectors。例如 table point 持有 text dense、text sparse 和 multimodal dense；纯 text chunk 不强制生成 Gemini vector；纯视觉 block 的 caption/context 允许与视觉向量同 point 保存文本向量。

Point ID 使用由 `version_id + normalized_block_id + chunk_id + point_kind` 确定性生成的 UUID，使重试 upsert 幂等。

### 14.3 Payload

公共检索 payload 至少包含：

```text
knowledge_base_id
document_id
version_id
source_kind               local_file | direct_file_url | web_page
point_kind
block_id
parent_block_id
chunk_id / chunk_ordinal
page_index / page_range
bbox
section_path
reading_order
block_role
content
text_format
caption / footnote
source_filename
source_mime_type
source_sha256
asset_refs[]
asset_sha256[]
mineru_model
mineru_output_version
raw_block                 Qdrant-safe canonical projection
raw_block_sha256
created_at
```

`asset_refs` 是相对 artifact identifier，不是绝对路径。未来 search response 只能返回经 api-server 授权、解析后的安全 citation metadata，不直接泄露此内部 reference。

完整 provider JSON 先以原始 bytes 保存在 `mineru/**/extracted`，再在私有 `normalized-blocks.jsonl` 中保留未改写的对应 `raw_block` 与 canonical SHA-256。Qdrant 的 `raw_block` 只保存语义完整的安全 projection：absolute path、presigned/provider URL、data URL、base64/binary、credential 等 locator/binary leaf 必须替换为相对 `asset_refs`、hash 和 JSON-pointer redaction provenance；超过已验证 payload ceiling 的 leaf 只在其全部可检索文本范围已映射到 chunk point 后按 hash/pointer externalize。不得静默丢字段或用定长截断伪装完整覆盖。

### 14.4 Payload indexes 与知识库隔离

在首个 point 写入前创建：

- `knowledge_base_id`: UUID/keyword payload index，`is_tenant=true`。
- `document_id`: UUID index。
- `version_id`: UUID index。
- `point_kind`: keyword index。
- `page_index`: integer index。

所有查询和删除必须至少包含 `knowledge_base_id` filter；文档操作还必须包含 `document_id`。BM25 query 使用 Qdrant 1.19+ per-tenant IDF filter，使术语稀有度只在当前知识库内计算。首版不为每个知识库创建 collection。

## 15. Embedding 请求语义

### 15.1 OpenAI

- index 输入来自 chunk 的规范化文本 + 必要 section context。
- 不把 raw JSON、路径或重复 asset metadata 混入 embedding 文本。
- 批量请求遵守 provider 限制；记录 model、dimensions、input hash 和 billed usage，不记录原文到普通日志。
- 同 input hash、model、dimension 的成功结果可在同一 job retry 中复用。

### 15.2 OpenRouter / Gemini Embedding 2

- 摄取使用 `model="google/gemini-embedding-2"`、`dimensions=768`、`encoding_format="float"`；该字符串只发送给 OpenRouter，绝不发送给 Qdrant 或 Google 原生 Gemini endpoint。
- 每个需要独立 point 的 MinerU image、chart、table 或 formula 边界构造独立 input。属于同一边界的图片与最小必要 caption/context 可以组成一个多模态 input，由 Gemini Embedding 2 聚合成该 point 的一个向量；不得把多个无关边界合并后只生成一个向量。
- 图片优先使用 OpenRouter 当前 embeddings contract 支持的 multimodal object；仅在该 contract 明确要求时使用短生命周期内存 data URL。data URL、原始 bytes 和 OpenRouter request body 不写入日志、PostgreSQL、manifest 或 Qdrant payload。
- Google 当前说明 `gemini-embedding-2` 不支持旧式 `task_type` 参数：文本单模态检索用 prompt instruction 表达 document/query 角色，多模态 input 通常不添加 task prefix。不得因为 OpenRouter endpoint 存在通用 `input_type` 字段就假定此模型会采用它。
- 摄取与未来 text-to-image 查询均使用 `model="google/gemini-embedding-2"`、768 维和一致的输入规范；固定 fixture 的 cosine/排名回归不能由维度检查替代。
- 格式或尺寸不受 OpenRouter 当前 endpoint 接受时，使用 `derived/visuals` 中可追踪的 PNG/JPEG 兼容副本；原始 MinerU asset 不被替换或删除。兼容副本仍失败时，job 失败而不是跳过该内容边界。
- 当前验证的是同步 embeddings response。OpenRouter request ID 和实际返回的 usage 进入 PostgreSQL job metadata；请求正文、媒体和响应向量不进入普通日志。不得创建 Google Batch API job schema 或臆造异步任务状态。

### 15.3 Provider 数据边界

用户本机文件内容会被上传到 MinerU，并将规范化文本发送给 OpenAI、视觉内容发送给 OpenRouter 及其路由的 Google provider。这是功能本身不可避免的外部数据传输，实施 UI 必须在首次上传区域明确说明；不得用“完全本地处理”描述此版本。

## 16. 配置与依赖

首版按用户确认使用 api-server 独立 `.env`。在现有 api-server settings 上增加：

```dotenv
MINERU_TOKEN=
OPENAI_API_KEY=
OPENROUTER_API_KEY=
QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=
KNOWLEDGE_MAX_SOURCE_BYTES=2147483648
```

- `QDRANT_API_KEY` 对无认证本机开发可为空；生产/远程配置规则另行设计。
- 当前模型路由只需要 `OPENROUTER_API_KEY`，不读取 `GEMINI_API_KEY`；若以后改为直连 Google Gemini API，必须作为 provider migration 单独设计并重新验证/生成向量。
- artifact 根目录从已有 `API_SERVER_DATA_DIR` 派生，不增加硬编码 Windows path。
- `KNOWLEDGE_MAX_SOURCE_BYTES` 是本机接收原件的资源保护上限；MinerU 每个 segment 当前 200 MB / 实测 200 页的 provider contract 不能通过提高该变量改变，实际值由 compatibility gate 固化并在 provider 变化时重新验证。
- 所有变量只进入 api-server process；不进入 Next.js public env、WebView、IPC response、OpenAPI、日志或 Agent Server。
- 缺少任一当前任务所需 credential 时，health 返回具体但安全的 capability state，摄取任务 fail-fast，不产生假进度。

api-server 候选直接依赖：

- `mineru-open-sdk`
- `langchain-core`
- `langchain-text-splitters`
- `langchain-openai`
- `langchain-qdrant`
- `qdrant-client`
- `fastembed`
- `httpx`

实施前必须在 api-server 独立 Python 3.12 环境完成官方 stable version resolver 和 contract spike，再 exact pin 关键边界并提交独立 `uv.lock`。不得依赖 Agent Server 的 LangChain 或 OpenAI package。

## 17. 错误、重试与可观测性

### 17.1 稳定错误类别

Public API 只暴露稳定类别和安全中文 message：

```text
unsupported_file_type
file_too_large
file_empty
file_unreadable
file_changed_during_copy
source_exceeds_local_limit
insufficient_storage
duplicate_content
pdf_segment_failed
pdf_single_page_too_large
oversize_requires_pdf
url_invalid
url_not_public
url_redirect_rejected
url_download_too_large
webpage_fetch_failed
webpage_output_incomplete
mineru_auth_failed
mineru_rate_limited
mineru_unavailable
mineru_parse_failed
mineru_output_invalid
mineru_output_unsupported
artifact_integrity_failed
openai_auth_failed
openai_rate_limited
openai_unavailable
openrouter_auth_failed
openrouter_rate_limited
openrouter_unavailable
openrouter_batch_failed
visual_embedding_failed
qdrant_unavailable
qdrant_schema_mismatch
qdrant_write_failed
coverage_incomplete
delete_incomplete
```

HTTP error category、job terminal state 和 provider raw exception 分层保存；不得把所有错误折叠为 500 或“上传失败”。

### 17.2 日志与 metrics

结构化日志允许：correlation ID、knowledge base/document/version/job ID、stage、attempt、duration、provider category、count 和 byte size。

禁止：credential、Authorization header、raw path、source content、raw provider response、presigned URL、image data URL 和完整 exception repr 中的敏感字段。

至少记录：

- 各 stage latency 与 retry count；
- source/artifact bytes；
- MinerU page/block/asset count；
- chunk 和各 point kind 数量；
- 每个 named vector 的成功/失败数量；
- coverage 缺口；
- provider usage/cost 可用统计；
- Qdrant batch latency。

## 18. 安全要求

- Provider base URL 仍由官方 SDK/固定配置产生；知识来源 URL 只通过专用 URL-ingestion schema 接收，不能进入通用 HTTP proxy。
- URL validation 遵循 [OWASP SSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)：只允许明确 scheme，校验所有 A/AAAA 结果，拒绝本机/私有/特殊地址，并对每次 redirect 重新校验；不能只用字符串 regex 或首次 DNS 结果。
- URL source 的 query 可能携带 signed token。普通日志、public DTO、Qdrant payload 和 terminal manifest 只保存去 query 的 display URL；完整值按第 10.3 节及时清除。
- Tauri internal endpoint 只绑定 loopback 并使用 app-lifetime internal principal。
- 原始路径只为复制而短暂存在，不写入 public schema、普通日志或 Qdrant。
- staging 使用不可预测 job ID 和私有权限；复制后重新检查 size/hash，防止 TOCTOU。
- 禁止跟随 symlink/reparse point 到未选择文件；详细 Windows policy 在 implementation plan 与 Tauri/api-server测试中固定。
- ZIP 解包必须有总文件数、单文件大小、总展开大小和路径深度上限；具体值在 compatibility phase 基于真实 MinerU 输出确定。
- artifact 读取只允许由 ID 解析到固定根目录下，不接受调用方提供 relative path。
- 删除前解析并验证绝对目标仍位于 knowledge artifact root，禁止对 workspace root、用户目录或未验证计算路径做递归删除。
- Qdrant collection/schema 不匹配时 fail closed；不得自动删除或重建用户 collection。
- provider secret rotation 只通过 `.env` 和 process restart；首版不写 Tauri Store/Stronghold。

## 19. 后续 Hybrid RAG 与 `knowledge-researcher`

本节只预留兼容边界，不属于当前摄取实现范围。

### 19.1 检索 owner

Hybrid RAG 属于 api-server knowledge module：

1. 接收自然语言 query 和可选 knowledge base IDs。
2. 默认搜索 application-global 的全部 active knowledge bases；调用方指定 IDs 时严格过滤。
3. OpenAI 生成 `text_dense` query。
4. FastEmbed 生成 `text_sparse` BM25 query，并使用 per-tenant IDF。
5. OpenRouter 非 batch `google/gemini-embedding-2` 生成 768 维 `multimodal_dense` text query，用于 text-to-image/table/chart/formula；它必须与摄取使用的 `google/gemini-embedding-2` 保持同一基础模型、维度和经验证的向量兼容性。
6. Qdrant Query API 分支检索并 RRF 融合。
7. 以 document/page/block 去重和分组，返回引用所需安全 metadata。
8. 需要时在 api-server 内 rerank；Agent Server 不接收 raw Qdrant client。

初始 top-k、RRF 权重、auxiliary block 降权和 reranker 必须由 eval 决定，不在摄取 Spec 中伪定为最佳值。

### 19.2 Agent Server tool

新增正确拼写的 subagent name：`knowledge-researcher`。不使用用户早期输入中的拼写 `knowledg-researcher`，也不保留 alias。

后续检索阶段采用以下职责结构；本轮摄取实现不得提前创建占位目录：

```text
apps/backend/agent-server/app/
├── knowledge/
│   ├── __init__.py
│   ├── api_client.py
│   └── schemas.py
└── agent/params/subagents/
    └── knowledge_researcher/
        ├── __init__.py
        ├── definition.py
        ├── prompts.py
        ├── tools.py
        └── middleware.py
```

- `app/knowledge` 只拥有窄 api-server HTTP transport、service principal 和响应 schema；不拥有 Qdrant client、provider client、artifact path 或检索算法。
- `knowledge_researcher` 只组装 `create_deep_agent` definition、prompt、middleware 和高层 tool adapter；Python package 使用下划线，runtime subagent name 使用连字符。
- Hybrid RAG 实施时，api-server 在既有 `modules/knowledge` 内增加 `retrieval/` 与 `agent_routes.py`；检索 owner 不迁入 Agent Server。
- 这些目录必须与真实 endpoint、tests 和 Neo4j 原子替换同阶段落地，不创建误导性的空 package。

该 subagent 只注册一个高层 read-only tool，例如 `search_knowledge`：

- 输入自然语言问题、可选 knowledge base scope 和有限 top-k。
- 通过标准 HTTP client 调用 api-server 的专用 read-only service endpoint。
- 使用与 public/Tauri-internal principal 分离的 Agent service principal。
- 返回 evidence、citation metadata、score/source branch 和 limitations。
- 不接受 raw Qdrant filter、collection name、path、SQL 或 provider credential。
- 不写知识库、不删除文档、不绕过 api-server current-version 过滤。

这符合 Deep Agents 将大结果检索隔离在专用 subagent/tool 的方向；但检索质量和引用合同必须在后续独立 Spec/Plan 中完成。

### 19.3 Neo4j 原子替换

实施 `knowledge-researcher` 时必须在同一可验证变更中：

- 删除 `app/agent/params/subagents/knowledge_graph/**`。
- factory 只注册 `knowledge-researcher`。
- 删除 `langchain-neo4j` 和传递锁文件依赖。
- 删除 `NEO4J_*` 环境变量、live marker 和 setup 文档。
- 删除或改写全部 knowledge-graph unit/integration/live/eval 测试。
- 更新 RFEM timber skill 和 references 中的 Neo4j / `knowledge-graph-researcher` 说明。
- 更新 canary、coverage 和 Agent Server architecture/docs。
- 新建基于 api-server fake contract 的 deterministic unit tests，以及 Qdrant/MinerU 内容 eval。

不得保留旧子智能体 fallback、兼容名称、Neo4j optional dependency 或“暂时双写”。替换前新摄取和新检索都达到 gate；替换失败则继续保持旧版本整体可运行，不提交半替换状态。

## 20. 命名规则

`OpenDesign` 只保留在产品标题、窗口、安装包和用户可见品牌中。内部使用职责/官方名称：

- route: `/knowledge`
- Python module: `modules.knowledge`
- collection: `knowledge`
- vectors: `text_dense`, `text_sparse`, `multimodal_dense`
- subagent: `knowledge-researcher`
- provider client: `MinerU`, `OpenAIEmbeddings`, OpenRouter Embeddings API, `QdrantClient`

禁止 `OpenDesignMinerULoader`、`OpenDesignKnowledgeAdapter`、`opendesign_knowledge` collection、`OPENDESIGN_QDRANT_URL` 等品牌化内部名称。

## 21. Verification strategy

### 21.1 Compatibility phase gates

在实施业务代码前必须以独立脚本/测试验证：

1. 当前稳定 `mineru-open-sdk` 在 Python 3.12 的 local file upload、async submit/poll、`save_all`、ZIP 和全部 result fields。
2. 精准解析文档明确支持的每一种文件类别至少一个最小 fixture；图片按每个候选扩展名验证，HTML 分别验证 `.html` 与 `.htm`。Excel `.xls/.xlsx` 单列验证：未取得精准解析成功结果及完整 artifact 前不得进入 accepted set，也不得用轻量解析结果代替。
3. MinerU VLM 输出中 image/table/chart/formula/code/header/footer/unknown 的真实 schema。
4. OpenRouter `google/gemini-embedding-2` 的 text/image/mixed input schema、768 维、同步 response contract、rate limit、错误结构，以及固定输入的 cosine/排名回归。
5. OpenAI `text-embedding-3-small` 1536 维。
6. FastEmbed `Qdrant/bm25` 与 Qdrant 1.19.1 sparse IDF。
7. 本机 Qdrant named vector、partial vectors、tenant payload index、per-tenant IDF、RRF 和 filter delete。
8. raw ZIP 解包安全上限不会误拒绝真实 MinerU 产物。
9. 601 页、超过 200 MB、同时超限和单页超大 PDF 的物理分段行为；每个 segment 均满足当时已验证的 ceiling，global page mapping 和 overlap 去重正确。
10. 超过 5 个 segment 的确认 gate、重启恢复，以及确认前不发起 provider 请求。
11. Office 超限不会二进制切块或静默调用外部 renderer，而是稳定进入 `action_required`。
12. Direct file URL 与 web page URL 的分类、SSRF/redirect/DNS rebinding 防护、streaming byte limit、raw URL 清理和 MinerU crawl artifact。
13. 针对实际精准解析 endpoint 验证当前 200 MB / 实测 200 页 policy、批量上限、错误分类和 `page_ranges` 行为，并保留文档 600 页被拒绝的差异证据；任何变化只更新集中 provider policy 与 compatibility fixture，不改数据库 schema 或 splitter 命名。

任一核心合同不成立时停止进入实现，更新 Spec/ADR，而不是写隐式 fallback。

### 21.2 api-server tests

- Unit：normalizer、unknown block、text splitter、PDF source segmenter、global page mapping、overlap owner、deterministic IDs、manifest、state machine、retry classification、URL/path/ZIP policy、redaction。
- Contract：fake MinerU/OpenAI/OpenRouter/Qdrant 覆盖所有 stage、rate limit、corrupt output、partial segment/vector failure、URL crawl 和 restart。
- PostgreSQL integration：migration、current version atomic switch、duplicate hash、job resume、deletion journal。
- Qdrant integration：collection schema、all point kinds、payload indexes、tenant isolation、idempotent upsert、filter delete、coverage count。
- Opt-in live：真实 MinerU/OpenAI/OpenRouter 与本机 Qdrant，使用无敏感、可重放 fixture；默认测试不得产生外部费用。
- Security：public/internal auth、OpenAPI absence、logs/errors/path/token/content redaction。

### 21.3 Tauri tests

- Command schema、picker cancel、多选、unsupported filter。
- raw path 永不进入 IPC response/event/log。
- main window 禁用内置 path-bearing drag event；Phase 1 无 drop intent command/event。
- api-server unavailable、timeout、partial per-file result。
- owned-child lifecycle 与并行 Project 功能共用一个 api-server，不产生端口/清理回归。

### 21.4 Frontend tests

- Sidebar 顺序、active route 和中文 copy。
- list/detail/empty/loading/error/retry/delete states。
- progress 从服务端恢复，刷新不丢任务。
- file dialog cancel、原生拖放禁用和 partial failure。
- “上传文件”与“网页链接”位置、URL dialog、超限说明、分段确认和 action-required 引导。
- keyboard/focus、screen reader label、非颜色状态表达和 responsive table/sheet。
- browser-mode 用 fake transport；真实 picker 路径保密与禁用原生拖放的行为只由 Tauri WebView smoke 证明。

### 21.5 Retrieval eval（后续阶段）

建立含中文工程文档的 versioned dataset，覆盖：

- 精确条款号、表格行列、公式、图中标注、图表趋势、图片 caption。
- 同词跨知识库隔离。
- 新版本只返回 current，删除后不可返回。
- OCR、页眉页脚噪声、跨页表格和无 caption 图片。
- dense-only、BM25-only、multimodal-only 和 RRF 的消融对比。

报告 Recall@k、MRR/nDCG、citation correctness、cross-KB leakage、latency 和 provider cost。没有这些证据不得宣称“完整检索”或“最佳 Hybrid RAG”。

## 22. 验收标准

当前摄取版本只有在以下全部满足时才可宣布完成：

1. 侧边栏入口位于“新对话”与历史记录之间，目录页和详情页可导航。
2. 可创建多个全局知识库，并将同一文件分别摄取到不同知识库。
3. 精准解析 compatibility matrix 中所有已开放类型都通过原生 picker、API schema 和真实摄取 fixture；公开 HTTPS 网页与 direct file URL 也有独立 fixture。Excel 未通过精准解析 gate 时不出现在 UI/API 的已支持列表中。
4. 原件、raw ZIP、解包全部文件、JSON、图片、artifact manifest 与 coverage manifest 均可在 app data 中按 hash 复验。
5. 每个 MinerU content-bearing block 都能在 coverage manifest 找到对应 Qdrant point。
6. text、image、chart、table、formula、code、auxiliary 和 unknown 路径都有测试。
7. 图片/表格/公式视觉资产确实生成 768 维 `google/gemini-embedding-2` vector；没有图片被静默去掉。
8. 文本确实生成 1536 维 OpenAI vector 和 BM25 sparse vector。
9. Qdrant 使用单一 `knowledge` collection，并以 `knowledge_base_id` tenant filter 隔离。
10. 同库同 hash 不重复调用 provider；修改文件生成新版本并在完整成功后原子切换 current。
11. 删除能清理所有 versions、points 和 artifacts；partial failure 可重试。
12. api-server 重启后任务从持久 checkpoint 恢复。
13. Frontend、IPC、OpenAPI、日志和错误中不泄露路径、token、内容或 presigned URL。
14. Project / Workspace API 和 lifecycle 回归测试通过，证明两个并行业务模块没有混位。
15. 文档检查、各 owner 的 focused/full tests 和 Tauri WebView smoke 均有真实执行记录；外部 provider live test 若跳过必须明确列为限制。
16. 大于当前已验证 provider page limit（当前实测为 200 页）、大于 200 MB 和同时超限的 PDF 自动分段后，所有原始页都通过 global page mapping 和 coverage manifest 进入 Qdrant；每个 MinerU segment 单独保留完整产物。
17. 超限 Office/图片进入明确的 action-required 状态，不损坏原件、不伪造成功；单页仍超限的 PDF 不进行有损转换。
18. 网页入口位于详情页上传区，与“上传文件”并列；一次提交一个 URL，不出现未确认的“截图”入口或“所有动态网页都支持”文案。
19. URL ingestion 拒绝内网、本机、特殊地址和不安全 redirect，且不在 public response/log/Qdrant 中泄露 query token。

`knowledge-researcher` 不属于上述摄取完成条件；其独立阶段必须满足第 19 和 21.5 节后才能宣布替换 Neo4j 完成。

## 23. 后续文档与 ADR

implementation plan 必须包含以下长期文档更新，而不是只改 Spec：

- 根 `docs/architecture/overview.md`：增加 api-server knowledge、artifact 和 Qdrant 边界。
- `docs/architecture/target-api-server.md`：把 knowledge 作为 Business API module，而非新 server。
- `docs/status.md`：按证据分别标记 UI、摄取、Qdrant 和 Agent retrieval 状态。
- Desktop / Tauri / api-server / Agent Server 本地 architecture 和 AGENTS。
- `docs/development/setup.md` 与 testing：api-server `.env`、Qdrant operator prerequisite 和 opt-in live tests。
- 新 ADR：采用 Qdrant 单 collection + payload tenancy + multimodal named vectors；明确 PostgreSQL metadata、Qdrant retrieval index、artifact store 三者边界。
- `knowledge-researcher` 阶段更新 Agent Server 和 RFEM skill 文档，并记录 Neo4j 移除。

## 24. 已确认决定与剩余执行变量

已确认，无需再次询问：

- application-global、多命名知识库。
- api-server knowledge module，不新建 knowledge server。
- Qdrant 单 collection + `knowledge_base_id` payload 隔离。
- 原件和完整 MinerU artifact 本机持久化。
- 官方 `mineru-open-sdk`，不用 `langchain-mineru` 作为主摄取 owner。
- OpenAI `text-embedding-3-small` 文本 dense。
- Qdrant BM25 sparse。
- OpenRouter `google/gemini-embedding-2` 多模态 dense，首版 768 维；未来 query 使用非 batch `google/gemini-embedding-2`。
- 所有 MinerU 内容边界必须有 Qdrant 检索表示，图片不得静默删除。
- 首版 api-server 独立 `.env`。
- 后续 `knowledge-researcher` 通过 api-server 使用 Hybrid RAG，并彻底移除 Neo4j 子智能体。
- Desktop 使用静态 `/knowledge` route，以 `?base=<knowledge_base_id>` 表示可恢复的详情导航，不创建 static export 无法枚举的动态 segment。
- Frontend、Tauri 和未来 Agent 分别使用 public、Tauri-internal 和 Agent-internal API namespace，不共享 path-bearing contract 或 service principal。
- knowledge 代码按本文第 6、7、8 和 19 节的职责目录落入现有 Desktop、Tauri、api-server 和未来 Agent Server，不新增 deployable `knowledge_server`。
- PDF 超过 MinerU 单次 200 MB / 当前实测 200 页限制时自动分段并重组；非 PDF 超限要求转换为 PDF，不做不可靠的二进制切块。
- 自动分段 PDF 原件默认最多 2 GiB；预计超过 5 个 MinerU segment 时先显示任务数和成本提醒，用户确认后才调用 provider。
- 详情页上传区同时提供“上传文件”和“网页链接”；首版每次一个公开 HTTPS URL，不做整站、登录态或截图摄取。

不阻塞写计划、但必须由 compatibility/eval 决定的执行变量：

- 固定 provider 并发和 batch size。
- 800/120 chunk baseline 的最终调整。
- Gemini Embedding 2 mixed image/text request 的最小 context 组合方式与 OpenRouter batch 大小。
- Hybrid RAG 的 top-k、RRF 权重、auxiliary 降权和 reranker。
- ZIP 安全展开上限。

这些是测试可决策参数，不需要增加首版设置 UI，也不需要用户在实施前逐项拍板。
