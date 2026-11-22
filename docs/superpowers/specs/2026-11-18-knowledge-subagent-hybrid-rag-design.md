# OpenDesign 知识子智能体重做 Spec

讨论稿 · 2026-11-22 修订

## 1. 范围与选型

这次重构拆成两个部分。Business API 负责从原始文档到发布并写入 Qdrant 的完整入库处理。Agent Server 内的知识子智能体负责通过专用工具直连 Qdrant 搜索、定位和取证。入库处理重做实际运行逻辑，沿用现有文档上传与处理 UI。退役由 Business API 代查 Qdrant 的旧检索入口、检索协调器和手写融合。2026-11-17 草案中的渐进维护方案由本稿取代。已有对话历史沿用仓库的历史只读与图版本规则。 知识库面向单用户使用，检索按任务涉及的知识库、文档和已发布版本组织。

本次以 RAGFlow 固定提交 `e2a3e29` 的入库处理、知识编译和 Agentic RAG 作为能力基准。Business API 从原始文档起重做 MinerU 解析、结构转换、模板切分、内容增强、知识编译、索引写入和发布的运行链路。Desktop 沿用现有文档上传与处理界面。入库发布的正文、目录、章节、图谱、Wiki 等产物供固定知识子智能体搜索、导航和精读。一次设计并交付完整的入库、取证、调查控制、父子交付和状态呈现。成千上万份异构资料是设计容量目标，验证方法见第 6 节。

**已确认的检索入口。** 交付范围限定为 OpenDesign 内部的两类入口。主智能体通过原生 `task` 委派知识子智能体取证。Desktop 知识库界面的搜索与检索诊断由 Agent Server 直接执行查询，并复用知识子智能体的 Qdrant 检索实现。面向其他软件、脚本或智能体的知识库检索接口及第三方兼容入口移出本次范围。

设计对齐以该提交实际执行行为为准，记录对应入口、触发配置、结果和错误行为。OpenDesign 把检索实现映射到 Deep Agents、LangChain 和 Qdrant。Business API 的入库处理按 RAGFlow 的解析、切分、转换和索引组件对照其输入输出及实现。知识编译使用同一发布数据契约。遇到无法等价映射的能力，记录差异与依赖并单独确认。 [RAGFlow 入库流水线](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/docs/guides/agent/ingestion_pipeline/understand_core_ingestion_pipeline_components.md)

知识子智能体是主智能体的企业知识取证能力。企业库面向成千上万份不同类型的文件与数据。主智能体在理解用户目标、规划任务或执行软件操作时，委派具体知识需求。子智能体按任务涉及的知识库与文档查证所需的规范、项目资料、参数和其他依据，再把足以支撑下一步决策的证据交给主智能体。查询变体、候选列表、大段原文和检索工具记录保留在子任务一侧。用户面向主智能体，仍可在 Desktop 侧栏查看查询进度和打开依据。

| 决策 | 讨论稿结论 |
| --- | --- |
| 知识子智能体的定位 | 已定。采用 Hybrid RAG 响应主智能体提出的知识需求，交付可核验的结构化证据。主智能体负责理解用户目标、选择工程方案、调用软件和对用户交付结果。 |
| 两层工具调用 | 已定。主智能体通过原生 `task` 调用整个知识子智能体。子智能体先按已确认的规则检查编译证据是否足以直接交付，需继续调查时由子模型选择检索、定位和阅读工具。 |
| 子智能体执行形式 | 采用 LangChain `create_agent` 构建模型与工具循环，直接将返回的已编译图传给 Deep Agents `CompiledSubAgent.runnable`。通过 `@tool`、middleware 和 `response_format` 接入专用工具、预算及证据交付。 |
| 委派上下文 | `CompiledSubAgent` 使用 `mode="isolated"` 隔离父子上下文。主智能体提交自足的知识需求，运行时提供当前发布快照，有需要时通过已核验的资料定位继续精读。 |
| Qdrant 检索客户端 | 已定由知识子智能体的检索工具通过官方 `AsyncQdrantClient` 直连。Agent Server 宿主加载该子图。Business API 拥有入库和发布写入。 |
| 检索与取证范围 | 企业知识库中全部已发布的资料都在知识子智能体的查询范围内。支持原始资料搜索、编译知识检索、双向定位与阅读、跨文档调查和结构化交付。资料不足时回传证据缺口，公开网页补查由主智能体负责。 |
| 搜索工具粒度 | 已确认。混合检索、BM25 和语义检索分别注册为三个独立工具，均只查原始切块。编译产物由专用工具查询。两条路径都交付原文定位。 |
| 前端 | 已确认。主聊天的工作活动中，原生 `task` 状态行和普通工具组并列，结束时更新同一行。侧栏保留子智能体专用组件，运行中复用主智能体的消息与工具呈现及样式。 |

`create_agent` 已返回 LangGraph 编译好的 agent graph，提供 `messages` 状态和工具调用循环。用这一张图完成子智能体取证，之前提出的手写 `StateGraph` 和额外的工具循环由这一写法取代。`response_format` 生成结构化草稿。提交前的 middleware 校验并更新 `structured_response`，Deep Agents 将该字段序列化到父任务对应的 `ToolMessage`。发布快照、预算和证据缓存等字段由私有运行时依赖或 `PrivateStateAttr` 管理，验收检查最终输出及原生 `task` 写回父图的内容。LangChain 的 Hybrid RAG 指带核验及可选补查的完整流程。Qdrant 的 hybrid search 指候选召回与融合。 [create_agent API](https://reference.langchain.com/python/langchain/agents/factory/create_agent) · [CompiledSubAgent 官方示例](https://docs.langchain.com/oss/python/deepagents/subagents#using-compiledsubagent)

RAGFlow 是交互与工具设计的参考。参考它把整个子 Agent 暴露给父 Agent，以及把搜索、导航和阅读拆成模型可选择的动作。OpenDesign 使用 Deep Agents、LangChain、LangGraph 和官方 Qdrant SDK 实现这一设计。RAGFlow 源码仅作参考资料。 [RAGFlow 子 Agent 注册与调用](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agent/component/agent.go#L936) · [RAGFlow Agentic RAG 专用工具](https://github.com/infiniflow/ragflow/tree/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag) · [LangChain Tools](https://docs.langchain.com/oss/python/langchain/tools) · [LangGraph 工具调用循环](https://docs.langchain.com/oss/python/langgraph/workflows-agents)

## Business API 入库重构对账

以下对齐 RAGFlow 固定提交 `e2a3e29`。入库和检索以发布版本、索引 profile 与证据定位契约衔接。原有上传界面和处理进度沿用现有呈现及状态契约，后台阶段映射到已有状态。实现细节按对应的 RAGFlow 源码映射到 OpenDesign 的技术栈。

| 步骤 | RAGFlow 源码行为 | OpenDesign 设计 |
| --- | --- | --- |
| 解析 | Parser 按文件类型、模板和配置分派解析器，产出统一的 `DocItem`、文件元数据和告警。 | **已确认由 Business API 接入 MinerU 官方精准解析 API 所支持的全部文件类型。** 按官方格式和接口选择请求模型及产物映射。远程任务与已保存产物分别记录，重试从已确认阶段恢复。 [RAGFlow 解析分派与输出](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/parser_dispatch.go#L92) · [MinerU 官方 API](https://mineru.net/apiManage/docs) |
| 切分 | RAGFlow 按知识库或文档模板执行对应切分器，并按文件族做模板分派。 | **已确认沿用 RAGFlow 的分派顺序与各内置模板行为。** Business API 先把 MinerU 产物转成统一文档条目，再运行模板的切分器。模板在知识库设置和单文档管理中选择，上传与处理 UI 沿用现有呈现。 |
| 内容增强 | Transformer 可独立启用关键词、问题、标签、摘要和自动元数据。General 默认关闭这五项。 | **已确认五项自动增强默认关闭，可按库在知识库设置中开启。** Business API 在切分后执行已启用的能力，结果关联原始切块和配置版本。 [Transformer 源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/extractor.go#L750) |
| 知识编译 | Compiler 按选定的知识编译模板生成产物，并将其与原始块一起交给后续处理。 | 知识编译模板在知识库设置中独立选择，决定生成哪些产物。文档级产物与正文一起发布，Wiki 文档贡献稿供后台合并。各类产物关联源文档修订。 [Compiler 源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/component.go#L140) |
| 索引 | Indexer 提供全文和向量索引。向量模型来自 Dataset，正文、问题或摘要可作为向量输入。执行器整理索引记录，批量写入并重试，失败时尝试清理部分写入。 | **已确认正文始终进入全文索引，普通切块的向量输入从正文、问题、摘要中选一项，默认正文。编译产物独立索引。** Business API 按冻结的索引配置批量写入 Qdrant，保留知识库、版本和原文定位。 [Indexer 文档](https://ragflow.io/docs/v1.0.0/configure_indexer_component) · [批写源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/chunk_index_writer.go#L71) |
| 发布 | 文档任务完成记录持久化后发出通知，库级消费者处理导航、结构和 Wiki 合并。 | **已确认两个发布时点。** Business API 先发布正文和文档级产物，再由后台增量合并并发布知识库级产物。重新处理、失败、取消与重试按下文的 RAGFlow 处理路径执行。知识子智能体按已发布范围直连 Qdrant。 [任务完成和通知源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/service/ingestion_service.go#L960) · [库级合并源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/consumer.go#L817) |

**解析范围与输入路由。** 当前官方精准解析 API 支持 PDF、Word（DOC、DOCX）、PowerPoint（PPT、PPTX）、Excel（XLS、XLSX）、图片（PNG、JPG、JPEG、JP2、WEBP、GIF、BMP），以及使用 `MinerU-HTML` 模型的 HTML。按官方接口区分本地文件签名上传与 URL 提交，并按接口和格式校验大小、页数等限制。Business API 的格式配置是支持范围的权威来源。既有上传 UI 沿用原有交互，根据该配置接受支持的格式。

**普通上传与文档换版。** 普通上传按新增处理。同名文件各有独立的文档标识，参照 RAGFlow 分配不冲突的名称。用户明确替换某份文档时，Business API 为指定文档记录新的原件修订，沿用已确认的换版发布规则处理该文档的旧索引及依赖旧修订的编译产物。 [RAGFlow 普通上传](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_upload.go#L74) · [RAGFlow 按文档标识识别更新](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/sync_document.go#L88)

### MinerU 产物与切分输入

Business API 收到任务完成结果的 `full_zip_url` 后保存并校验 ZIP。MinerU 精准解析 API 对非 HTML 和 HTML 的产物约定不同，统一结构在 Business API 内生成。 [MinerU 精准解析 API 结果字段](https://mineru.net/apiManage/docs)

| 输入 | 主要消费产物 | 补充产物及用途 |
| --- | --- | --- |
| PDF、DOC/DOCX、PPT/PPTX、XLS/XLSX、PNG/JPG/JPEG/JP2/WEBP/GIF/BMP | 固定读取官方云 API 文档列出的 `*_content_list.json`（也接受 `content_list.json`）。按条目读取类型、顺序、文本、标题层级、表格、公式、图注、脚注和位置字段。 | 用 `layout.json` 补充可对齐的页面与版面，按条目路径关联 ZIP 内媒体。`full.md` 供阅读，`*_model.json` 供诊断。其他附加产物随原包保存，正文取自这一份内容列表。 |
| HTML | `main.html` 是结构输入，按 DOM 文档顺序提取可见的标题、段落、列表、表格、公式和媒体引用。 | `full.md` 用于阅读与诊断。提取 DOM 路径作为产物内定位。只有经比对的原始网页锚点才作为原件定位。 |

适配器输出版本化文档条目。每项含原件版本、条目类型、阅读顺序、标题路径、结构化内容、关联媒体及可核验的源位置。页码统一到原始文件，PDF 分段时合入分段偏移。校验媒体引用和内容覆盖，缺少主结构产物、类型无法解码或产物损坏时标记解析失败。有效主产物缺少个别位置时保留块级或文档级定位并注明精度。重复执行使用已保存的版本、产物和模板配置。

### 模板分派与各格式的切分策略

**已确认后台默认分派，保留两处人工选择入口。** Business API 维护内置模板及其版本、支持的文件族、切分器和默认参数。用户在知识库设置中选择默认模板，混合资料库可用 General，规范库可用 Laws，结构化数据表库可用 Table。入库时自动应用分派结果，上传窗口和处理进度沿用现有交互。 [RAGFlow 知识库配置](https://ragflow.io/docs/v1.0.0/dataset_configuration) · [模板注册表](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/builtin_registry.go#L36)

单文档管理显示实际采用的模板，供用户在兼容模板中为该文档选择覆盖项。例如在同一混合资料库中，两份工程规范可单独选 Laws，胶合木设计手册可单独选 Manual。文档覆盖只作用于该文档。修改知识库默认模板供后续入库采用。已发布文档更换模板后，由用户发起重新处理，执行下文的清除旧结果与重新处理规则。 [RAGFlow 单文档设置](https://ragflow.io/docs/v1.0.0/files_dataset_document_management#change-the-parsing-method-of-a-single-document)

**分派顺序。** 先用适用于该文件族的单文档明确配置。没有适用的覆盖项时，若知识库模板声明支持该文件族，沿用该模板。已知文件族未被声明时，先尝试 RAGFlow 为该族指定的专用模板，再回落到 `general`。文件族只用于判断模板兼容性和确定回退，模板的选择依据资料结构和用途。切换模板时使用目标模板的参数，并随入库任务保存实际采用的模板、版本和参数。配置声明无法读取时按 RAGFlow 源码保留原选择并交给配置校验。 [RAGFlow 分派源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_parser_selection.go#L111)

| MinerU 支持格式 | 模板路由与切分输入 |
| --- | --- |
| PDF、DOC/DOCX | 服从已声明支持的模板，否则使用 General。General 按文本分隔符与 token 预算归组。Laws、Book、Manual 可用于 PDF 和 Word，内置 Paper 声明支持 PDF。按模板消费标题层级、条款和阅读顺序，保留表格、公式与图注的引用及父子、相邻关系。 [Paper 模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_paper.json) |
| PPT/PPTX | 模板支持 `slides` 时服从配置，否则用 Presentation。按产物提供的幻灯片或页索引归组后交给 Page Chunker，定位使用返回的字段。 |
| XLS/XLSX | 模板支持 `spreadsheet` 时服从配置，否则使用 General。显式选择 Table 时按每张表生成表头与数据行块，显式选择 QA 时按问答对切。输出产物所提供的工作表、行列或表级定位。 |
| PNG/JPG/JPEG/JP2/WEBP/GIF/BMP | 按 MinerU 文件族表归入图片，模板支持 `image` 时服从配置，否则用 Picture。Picture 将同一图像的 OCR、区域和媒体引用作为一项。JP2 是按 MinerU 能力补充的图片扩展名映射，固定版本 RAGFlow 的内置扩展名分派未列 JP2。 |
| HTML | 模板声明支持 `html` 时服从配置，否则使用 General。保留 DOM 标题层级、表格和正文，供所选模板处理。按固定版本的格式声明，内置 Manual、Table 和 Q&A 均不列为 HTML 的可选项。 [Manual 模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_manual.json) · [Table 模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_table.json) · [Q&A 模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_qa.json) |

- **General / Token。** 内置 General 使用固定版本模板的 512 token、配置中的分隔符、0 重叠。Token Chunker 是可配置的独立切分器，按分隔、token 预算及配置的重叠或子块处理。对过长内容按组件语义切分，embedding 长度限制由索引阶段处理并记录，原文仍可完整阅读。 [General 模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_general.json) · [Token Chunker](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/token.go#L584)
- **Title / Manual。** Laws 与 Book 用 `hierarchy`，沿用各自模板的层级规则及标题内容设置。Paper 用 `group`。Manual 按阅读序在标题边界归组。Title 的 hierarchy 分支缺标题时保留连续正文组，具体行为按切分器决定。 [Title Chunker](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/title.go#L833) · [无标题行为](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/hierarchy.go#L196) · [Manual Chunker](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/manual.go#L15)
- **Table / QA / Page / One。** 表格保留表头、数据行和脚注关联，只有确认对齐时才附精确行定位。QA 将问答对一起索引。Page 每个上游页面单元一块，One 按整个输入生成一块。块输出保留结构及一组原文锚点，索引可据此生成检索投影并支持精读。 [Table 源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/table.go#L136) · [QA 源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/qa.go#L17) · [Page 源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/page.go#L17) · [One 源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/one.go)

以上产物与字段按 MinerU 官方精准解析 API 契约接入。第 6 节的三份指定 PDF 用于重构完成后的端到端验收。

### 原件定位与 OpenDesign 分块

**已确认。** 左侧原文定位参考 MinerU 的原页叠框机制，右侧分块联动参考 RAGFlow 的切块位置传递。两部分均通过 OpenDesign 自己的原文查看器、业务切块和 `sourceLinks` 契约实现。现有入库与文档查看布局沿用。

- 左侧 PDF 查看器加载与所选版本绑定的**上传原件**。使用现有原文查看器绘制高亮。MinerU 的带框预览参考价值在于从版面数据取框并叠到 PDF 页面。MinerU 的 Markdown／JSON 解析视图和 OpenDesign 的分块列表分别属于解析与切分环节。 [MinerU 版面框源码](https://github.com/opendatalab/MinerU/blob/mineru-3.4.5-released/mineru/utils/draw_bbox.py#L146) · [OpenDesign 原件预览](../../../apps/backend/api-server/src/modules/knowledge/previews.py)
- Business API 用内容列表和版面产物生成带来源锚点的文档条目。右侧仍展示 OpenDesign 自己生成的切块。前节确认的模板分派与切分规则负责合并或拆分条目。每个切块保留可回到同一原件版本的一个或多个 `sourceLinks`，类似 RAGFlow 随切块保存多条页面位置。解析条目的边界与可检索切块的边界可以不同。 [RAGFlow 切分中的位置传递](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/general_pdf_source_positions.go) · [OpenDesign 分块定位输出](../../../apps/backend/api-server/src/modules/knowledge/management.py)
- PDF 的定位使用原件物理页索引和明确坐标空间。分段解析时处理分段到原件的页映射。合并的块保留各来源区域，跨页框分别叠到对应页。有同页多个区域时保留独立框。拆分条目时，可精确对应的子区域用自己的框，已有的块级位置按块级语义交付。只有页位置时跳到该页。表格、图注和脚注按各自有效的锚点定位。点击右侧块跳到其首个有效来源，查看器按原页尺寸与视口处理高亮。 [RAGFlow PDF 位置结构](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/indexdoc/position.go#L162) · [OpenDesign PDF 高亮](../../../apps/desktop/src/components/knowledge/reader/source-preview.tsx)
- **实现归属。** Business API 在归一化时为文档条目建立原件版本、物理页和区域定位，在切分时把实际参与的来源定位随输出块保存，再经现有文档读取接口交付 `sourceLinks`。Desktop 在右侧选择块时将该组定位传给左侧原件查看器，由查看器负责跳页及缩放下的按页叠框。知识子智能体使用同一份版本化来源定位回传证据引用。 [OpenDesign 块选择入口](../../../apps/desktop/src/components/knowledge/reader/document-reader.tsx)
- **所有入库格式的引用打开方式。** 从引用打开对应修订的上传原件或同版预览，并按该格式实际可取得的锚点定位。可用位置包括页码和区域、幻灯片页、工作表和行列、HTML 结构位置或图片区域。定位精度随实际可用的源位置交付。开发时参照 RAGFlow 的多格式预览入口实现。 [RAGFlow 多格式预览](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/components/document-preview/index.tsx)

**现有切块管理。** 现有阅读器内的新增、编辑、启停和删除继续由 Business API 管理。变更的正文、索引和依赖产物走同一发布链路。停用的切块仍可在阅读器查看，停用或删除后退出正文检索，依赖它的陈述和其他受影响产物同步撤回。手工内容可以作为检索线索。需要作为原文引句交付时，按实际同版原件重新核验。无可核验的原文依据时保留其手工来源和定位精度。删除文档或知识库按现有管理入口撤回发布记录，历史引用继续按既有版本读取。 [RAGFlow 切块管理源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/chunk/chunk.go)

### Transformer 内容增强

**已确认。** 自动关键词、自动问题、自动标签、自动摘要和自动元数据默认全部关闭。五项能力均由 Business API 在切分后执行，用户在知识库设置中按库独立开启，上传与处理进度沿用现有交互。配置包含适用的模型、提取数量、提示词、标签来源及自动元数据字段定义。入库任务保存所用配置版本，已发布文档由用户发起重新处理后应用新配置。 [RAGFlow General 默认配置](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_general.json#L128) · [Transformer 配置](https://ragflow.io/docs/v1.0.0/configure_transformer_component) · [元数据生效规则](https://ragflow.io/docs/v1.0.0/metadata_management#automatically-generate-metadata)

增强结果作为独立字段关联原始切块。原件版本、来源锚点和平台字段由入库流程提供，自动元数据按已配置的字段声明校验。子智能体沿来源锚点回读证据。执行按 RAGFlow 的顺序处理关键词、标签，再处理问题、摘要和自动元数据。单块调用超时时保留已生成字段，其余块继续处理。某一阶段的所有待处理块均超时且没有取得任何结果时，报告阶段失败。问题和摘要作为向量输入时按下节的索引配置执行。 [Extractor 执行顺序](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/extractor.go#L782) · [超时处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/extractor.go#L1021)

### 手动维护文档元数据

**已确认。** Desktop 知识库界面参照 RAGFlow 支持单篇和批量编辑文档元数据。用户按知识库的字段名称、类型和值维护文档资料，例如适用地区、标准编号或版次。Business API 保存编辑结果，并更新已发布文档的元数据索引。手动维护的字段参与文档筛选和知识子智能体的 `search_metadata`，自动元数据提取仍默认关闭。 [RAGFlow 元数据管理](https://ragflow.io/docs/v1.0.0/metadata_management) · [批量更新源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_metadata.go#L600)

手工保存的字段参与当前已发布元数据查询。后完成的自动提取或重处理仍采用已保存的手工字段，自动提取补充未手工维护的字段。元数据更新与正文发布分别记录版本，检索过滤和返回给界面的元数据使用同一份已发布字段值。

### Indexer 全文和向量索引

- **正文始终可作全文检索。** Business API 把处理后的切块正文写入 Qdrant `search_text`，用启用 BM25 的全文 Payload 索引提供检索。Transformer 生成的问题和摘要与正文分别保存，正文全文索引适用于所有向量输入选项。 [Qdrant 原生全文 BM25](https://qdrant.tech/documentation/search/text-search/full-text-search/)
- **普通切块的向量输入三选一。** 知识库索引配置从正文、问题、摘要中选一项，默认正文。选择问题或摘要时，知识库须启用对应的 Transformer 功能；入库用该知识库的 embedding 模型，知识子智能体按已发布的索引配置生成相匹配的查询向量。 [RAGFlow Indexer 输入选择](https://ragflow.io/docs/v1.0.0/configure_indexer_component#field) · [RAGFlow 向量输入源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/tokenizer.go#L1099)
- **所选问题或摘要为空。** 个别切块的所选字段缺失或清理后为空时，该块照常写入正文全文索引并保留原文定位，省略稠密命名向量，记录缺字段的切块数量。BM25 和混合检索的词法分支仍可召回该块。有向量输入时，生成失败按索引阶段错误处理。 [RAGFlow 空字段处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/tokenizer.go#L518) · [向量输出校验](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/tokenizer.go#L1140) · [Qdrant 命名向量](https://qdrant.tech/documentation/manage-data/points/#named-vectors)
- **文档名加权。** 所选字段有内容时，使用同一 embedding 模型分别编码文档名和所选字段，按 `0.10 × 文档名向量 + 0.90 × 所选字段向量` 合成稠密向量。同一文档批次复用文档名向量。文档名为空时直接使用所选字段向量。 [RAGFlow 默认权重](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/schema/tokenizer.go#L124) · [文档名编码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/tokenizer.go#L595) · [向量合成](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/tokenizer.go#L730)
- **已发布知识库更换向量模型。** 兼容性检查通过时可直接切换模型。模型不兼容时，由 Business API 使用已有切块和编译产物重建该库所有受影响的向量，写入确认后将新模型和对应整库向量作为同一索引配置统一发布。重建沿用已有原件、全文索引和引用位置。知识子智能体及 Desktop 搜索与检索诊断使用同一套已发布的模型和向量配置。 [RAGFlow 向量模型兼容检查](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset/embedding.go#L137) · [Qdrant 向量模型迁移](https://qdrant.tech/documentation/tutorials-operations/embedding-model-migration/)
- **原始切块共用一个 Qdrant 点。** 同一切块的全文 payload 与命名向量使用同一个 point ID。记录携带切块标识、来源版本和可读取定位。混合、BM25 和语义工具都按原始切块类型查询。 [RAGFlow 混合与语义的原始切块过滤](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L143) · [BM25 过滤](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/bm25_service.go#L106)
- **兼容索引配置共享 Qdrant 集合。** 普通切块、文档元数据和各类编译产物是独立记录。集合内按知识库、记录类型、文档级或库级范围和已发布版本过滤。普通混合、BM25 和语义检索只查询原始切块。图谱、知识树、页面索引、思维导图、时间线、Wiki 和编译陈述由各自的专用工具按记录类型检索。记录保留来源版本与原文锚点，供命中后回读。 [RAGFlow 编译记录类型](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/storage.md#L29) · [Qdrant 集合配置](https://qdrant.tech/documentation/manage-data/collections/) · [Qdrant Payload 过滤](https://qdrant.tech/documentation/search/filtering/)

**兼容性判定。** 共享集合以向量维度、距离及命名字段、全文分词和索引配置兼容为条件。共享查询向量或直接切换向量模型还需要相同的 embedding 空间及匹配的文本预处理、文档与查询编码方式。同一维度或相同模型名称本身不足以判定兼容。两种兼容性分别记录在发布配置中。

### 知识编译配置与发布

**已确认的模板职责。** 切分模板决定文档怎么切块。用户在知识库设置中独立选择知识编译模板，决定该库生成哪些编译产物。Business API 先按该文档的切分模板生成正文切块，再执行该库所选的知识编译模板。产物关联所用的编译模板及源文档修订。 [RAGFlow 知识编译模板配置](https://ragflow.io/docs/v1.0.0/knowledge_compilation/apply_knowledge_compilation_template) · [按模板执行编译](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/component.go#L140)

**编译配置变更。** 知识库设置保存后的编译配置用于后续入库任务。已发布文档由用户选定范围并主动发起重新处理后应用新配置。重处理完成后，文档正文和文档级产物按同一版本发布，Business API 再按选定文档的最新贡献增量更新受影响的库级产物。 [RAGFlow 编译配置生效规则](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/docs/guides/knowledge_compilation/apply_knowledge_compilation_template.md#L28)

1. **文档发布。** Business API 将正文切块和所选知识编译模板生成的文档级产物作为同一文档版本发布。索引写入确认后提交可见版本，知识子智能体即可检索正文和已发布的文档级产物。单文档 Wiki 贡献稿保留给后续合并，库级 Wiki 在第二个时点可查询。 [RAGFlow 文档级索引与 Wiki 暂存](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/pipeline_executor.go#L374)
2. **知识库产物发布。** 文档发布成功后，Business API 的后台任务按变动的文档修订增量合并受影响的知识库导航、跨文档结构和 Wiki。每个库级产物有独立的发布版本，绑定实际使用的文档修订及各自的原始切块锚点。Qdrant 写入确认且来源修订仍可用后，Business API 在 PostgreSQL 提交产物发布。知识子智能体按发布快照读取。文档处理完成和知识库级合并完成分别记录，现有上传与处理界面沿用原有交互。 [RAGFlow 完成通知](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/service/ingestion_service.go#L960) · [导航、结构与 Wiki 合并顺序](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/consumer.go#L858)

**换版可见性。** 旧文档修订撤回时，该修订的正文、文档级产物和依赖它的库级产物记录同步退出查询。Business API 按实际来源修订确定受影响的记录，查询范围继续包含未受影响的已发布记录。新版正文和文档级产物处理完成后先发布，受影响的库级记录由后台用当前贡献重新合并并发布，逐类范围见第 7.1 节。旧索引记录按退役范围清理。 [RAGFlow 重新处理与清理通知](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_parse.go#L345) · [库级贡献撤回](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/consumer.go#L728)

**历史引用。** Business API 保留历史会话已引用的原件版本及来源定位。Desktop 重开会话后按引用的原件版本只读打开历史出处。历史引用所需的原件和定位独立于检索索引保留，旧索引按换版规则退出查询。运行中的调查仍以当前可检索的修订校验证据，来源撤回后按同版取证规则定向重查。

**同一原件的重处理。** 原件修订标识上传的文件版本。处理结果版本标识该原件的一次已生成的切块、版面映射和文档级产物。原件不变时，更换模板、重新解析或编辑切块仍可能产生新的处理结果版本。检索命中、编译来源依赖和证据引用都同时携带原件修订及处理结果版本，并绑定该版本的切块和证据范围。历史只读预览解析到当时引用的 manifest 和原件，切块 ID 再次出现也不会把历史引用跳转到后来生成的区域。

**发布提交和恢复。** Business API 为不同处理结果或库级产物版本分配不同的 Qdrant 点 ID，同一次写入重试复用该批点 ID。用 PostgreSQL 已发布成员作为查询可见性的事实源。写入确认后在同一次数据库提交中切换可见版本、撤回受影响的依赖并持久登记合并任务。后台恢复继续执行待合并或待清理工作，已确认发布的批次从失败补偿范围排除。发布前按源修订与处理结果版本核对当前状态，已被取代或撤回的任务结果退出发布。 [Qdrant 点覆盖语义](https://api.qdrant.tech/api-reference/points/upsert-points) · [RAGFlow 批写](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/chunk_index_writer.go#L71)

### 重新处理、失败、取消与重试

- **文档级编译失败。** 本次文档入库中任何已选的知识编译模板执行失败，都将本次处理标记为失败。正文及本次已生成的文档级产物均不发布。重试成功后，正文和所选模板的文档级产物按第一个时点一起发布。库级产物仍按第二个时点后台合并。 [RAGFlow Compiler 错误处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/component.go#L200) · [入库执行器的发布前检查](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/pipeline_executor.go#L253)
- **重新处理。** 沿用 RAGFlow 的操作分派。常规启动跳过当前有活动任务的文档，也跳过未要求清除结果的已完成文档。明确要求清除结果并重新处理时，Business API 先确认原件可读、结清旧任务，再清理该文档的旧切块索引和编译记录，通知库级任务清除对应贡献，然后启动本次处理。已被历史会话引用的原件和定位按历史引用规则独立保留。清理后，该文档的旧切块退出检索，新切块随文档处理成功上线。对于执行器仍读到已有文档级编译记录的路径，新产物写入后仅清除已不在新输出中的记录。 [RAGFlow 启动分派](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_ingest.go#L79) · [旧结果清理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_parse.go#L317) · [编译记录对账](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/pipeline_executor.go#L672)
- **写入与失败处理。** Business API 用 Qdrant SDK 按批 `upsert` 并等待写入完成。按参考代码，同一批最多尝试三次，退避时可响应取消。写入阶段失败时，按本次写入记录的 ID 和知识库范围执行补偿删除，记录写入及补偿的实际结果。全部处理完成后在 PostgreSQL 记录文档完成，再登记知识库级合并任务。 [RAGFlow 批写与重试](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/chunk_index_writer.go#L71) · [部分写入补偿](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/pipeline_executor.go#L486) · [Qdrant 写入接口](https://api.qdrant.tech/api-reference/points/upsert-points) · [Qdrant 删除接口](https://api.qdrant.tech/api-reference/points/delete-points)
- **取消与重新运行。** 排队任务可直接停止。运行中的任务记录停止请求，由 worker 停止正在执行的处理并记录终态。取消入口负责停止任务，写入阶段的补偿由执行器处理。服务退出导致的中断可重新调度。对失败或已停止的任务显式重试时，创建新的运行记录，组件可复用仍匹配当前输入和配置的处理产物。 [RAGFlow 停止状态](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/ingestion_task_service.go#L487) · [取消入口](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_ingest.go#L132) · [手动重试的运行记录](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/ingestion_task_service.go#L970) · [流水线重放](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/pipeline.go#L201)

## 2. `langchain-qdrant` 和官方 SDK 对账

| 能力 | `QdrantVectorStore` 公开查询路径 | Qdrant 官方 SDK 与 Query API |
| --- | --- | --- |
| 连接现有集合 | 支持 `from_existing_collection()`，可指定向量名及内容和元数据字段 | 直接消费现有 collection、命名向量和 payload 字段 |
| 向量检索及常用参数 | `DENSE`、`SPARSE`、`HYBRID`，支持过滤、`search_params`、阈值、offset、读取一致性；可转成 LangChain retriever | 接受原生向量和查询类型，按路线单独指定参数、字段投影及向量返回策略 |
| 混合检索 | 源码构造一个 dense 和一个 sparse prefetch，两路共用过滤、`search_params` 和 `k`。默认 RRF，公开的 `hybrid_fusion` 接受 `FusionQuery`，例如 DBSF | 可用 payload `TextQuery` 和多个命名向量并行预取，各路独立参数及候选数，服务端融合可选 RRF、DBSF 或继续原生多阶段处理 |
| 现有全文 BM25 | `FastEmbedSparse("Qdrant/bm25")` 方案查询的是命名稀疏向量，需要语料有对应的稀疏表示。内置 Hybrid 路径没有现有 `search_text` 的 `TextQuery` prefetch | Qdrant 1.20 在 `search_text` 上用索引直接计分，通过 BM25 prefetch 的 `params.idf` 单独指定统计语料过滤器 |
| 多阶段、分组和批处理 | `**kwargs` 可传部分底层请求选项。包装器在 Hybrid 路径直接传入 `query` 和 `prefetch`，无法用同名 kwargs 替换。`store.client` 是直接使用底层 SDK 的入口 | `query_points` 支持嵌套 prefetch、公式和多向量查询。`query_batch_points` 批处理已知的查询。`query_points_groups` 按 payload 字段分组，`scroll` 支持过滤式遍历 |
| 返回边界 | 常规相似查询从点构造 LangChain `Document`，默认为取 payload、不取向量 | 可只取定位、版本校验与映射需要的 payload 字段，再由证据读取接口取原文 |

**已确认的客户端。** 知识子智能体使用 Qdrant 官方 Python SDK，通过原生 Query API 执行全文 BM25、向量召回和融合。Business API 当前锁定 `qdrant-client==1.20.0`，Agent Server 在自己的依赖中声明所需 SDK。原生全文 BM25 要求部署端具备相应的 Qdrant 1.20 能力，按第 6 节对实际服务、索引和查询组合进行集成验收。 [Qdrant 1.20 全文检索](https://qdrant.tech/blog/qdrant-1.20.x/)

### 知识子智能体直连 Qdrant

知识子智能体取得发布快照后，按模型选择执行专用工具。子智能体的私有检索模块持有官方 SDK，Qdrant Query API 执行召回与融合。模型可以从搜索开始，也可以持已知定位直接读原文。LangGraph 校验预算与证据关联，只有可核验的证据才能作为已支持的发现交付。主智能体通过原生 `task` 委派并消费结构化证据。

**查询范围。** 每次知识委派以 Business API 返回的发布快照为准，全部企业知识库的已发布资料均可检索。知识子智能体无需配置默认知识库，也无需绑定知识库。工具可按当前待证事项的文档、元数据、条款号或原文定位筛选相关资料。为 `knowledge_base_id`、`canonical_revision_id` 等实际过滤字段建立 payload 索引。主查询、各级 prefetch 与批请求子查询使用相同的适用范围。全文 BM25 的 IDF corpus 按对应知识库的已发布语料计算。没有已发布资料时返回无可检索资料。

**库级合并记录。** 合并记录保存完整的来源修订与处理结果版本。实际参与合并的来源版本均已发布时，该记录可参与查询。来源换版、重处理或切块变更后，依赖旧来源的合并记录退出查询，直到用当前贡献重新发布。在此期间仍可查询正文以及已发布的独立文档产物。读取完整产物或精读原文时校验其发布状态。

**版本。** 委派开始时从权威知识元数据获取已发布快照，固定发布代次、索引 profile、可检索的原件修订及处理结果、库级产物版本。内部数据接口提供集合、范围、版本和有效期。子图按知识库、记录类型和已发布版本查询，并按发布 profile 生成匹配的查询向量。读取证据及最终交付时核对其发布状态。普通并行查询使用本轮同一个快照。快照过期或锚点因换版、重处理或撤回失效时，从当前发布范围定向重查受影响的事项，清除依赖旧范围的缓存。未受影响的证据经复核后可沿用。仍无法取得有效证据时记录缺口并交付其余已核验结果。

**大库的过滤范围。** 发布快照以知识库、集合、已发布成员范围与版本为单位。发布成员范围在 Qdrant 查询和 BM25 统计语料中生效，候选返回后再做定位与版本核验。容量验收额外记录快照大小和过滤请求大小，验证范围计算随文档、库和编译记录增长时仍可使用。快照与服务异常应区分于正常查询无命中。

**同版原文。** 命中携带知识库、文档、原件修订、处理结果版本和原始切块锚点。库级产物返回各来源的实际版本和锚点，其产物版本用于定位产物自身。批量原文读取接口按命中指定的原件修订与处理结果版本解析权威 manifest，从同一处理结果取得已校验引句、完整切块、邻块、页码定位、原表或原图。旧锚点失效时返回失效状态，子智能体定向重查并按新命中的锚点重新取证。目录枚举、版本快照和定位读取是数据接口。新流程移除旧的 Business API `/research-contexts/{context_id}/search` 及其协调器。实施时同步更新目前规定 API 独占 Qdrant 客户端的仓库规则与架构文档。 [RAGFlow 锚点精读与失效处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_list_chunks.go#L247)

[LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) · [Qdrant Async API](https://qdrant.tech/documentation/tutorials-develop/async-api/) · [Qdrant Payload 过滤](https://qdrant.tech/documentation/search/filtering/)

SDK 请求形态以单库原始切块的双路检索为例。`scope_filter` 包含目标知识库、已发布版本和原始切块类型。`corpus_filter` 将 BM25 统计范围限定在相应知识库内已发布的原始切块。索引与向量由已发布 profile 提供。按第 3.1 节的已确认默认值，`lexical_limit` 与 `dense_limit` 取 48，`result_limit` 取 12。

```python
await client.query_points(
    collection_name=collection_name,
    query=models.FusionQuery(fusion=models.Fusion.RRF),
    prefetch=[
        models.Prefetch(
            query=models.TextQuery(text=question),
            using="search_text",
            filter=scope_filter,
            params=models.SearchParams(idf=models.IdfCorpusParams(corpus=corpus_filter)),
            limit=lexical_limit,
        ),
        models.Prefetch(
            query=query_embedding,
            using=text_vector_name,
            filter=scope_filter,
            limit=dense_limit,
        ),
    ],
    query_filter=scope_filter,
    with_payload=locator_fields,
    with_vectors=False,
    limit=result_limit,
)
```

官方 SDK 也允许在评测支持时引入稀疏语义模型、ColBERT 等 late-interaction 多向量、`FormulaQuery`、精确搜索与量化重评分。向量或索引配置是各自的前置条件。基于有效点数、过滤选择性、内存和并发测量再考虑调整 HNSW、量化、持久化配置以及分片。知识库规模按点与索引资源计量，文档数用于说明评测样本规模。

## 3. 架构与流程

```mermaid
flowchart LR
    U[用户] --> UI[Desktop 主聊天和知识任务侧栏]
    U --> KBUI[Desktop 知识库搜索与检索诊断]
    UI -->|LangGraph SDK| M[Agent Server 主智能体]
    KBUI -->|LangGraph SDK / HTTP 内部检索请求| DS[Agent Server · 搜索与检索诊断]
    M -->|原生 task · 所需依据和适用条件| C[CompiledSubAgent · LangGraph Hybrid RAG]
    C -->|子模型选择工具| T[专用检索、定位和阅读工具]
    T --> R[知识子智能体的 Qdrant 检索实现]
    DS -->|复用检索| R
    DS -->|查询范围和发布快照| B
    DS -->|命中、排序与原文定位| KBUI
    R -->|官方 AsyncQdrantClient · 直接只读查询| Q[(Qdrant · 检索投影)]
    C -->|查询范围和发布快照| B[Business API · 知识数据接口]
    T -->|按定位读原文或枚举目录| B
    B -->|入库与发布写入| Q
    B -->|按原件版本生成与发布| K[知识编译 · Graph、Tree、PageIndex、Mindmap、Timeline、Wiki]
    K -->|发布检索投影| Q
    K -->|保存来源映射和编译产物| A
    T -->|按发布版本读导航产物| B
    B --> P[(PostgreSQL · 文档修订和发布版本)]
    B --> A[(Artifact store · 原文和定位)]
    C -->|结构化 ToolMessage · 事实、出处和缺口| M
    M -->|依据适用且满足现有执行约束| E[工程软件 · 现有执行入口]
    E -->|软件执行结果| M
    M -->|唯一 LangGraph 流 · 任务进度和交付结果| UI
```

```mermaid
flowchart TD
    S[接收委派并固定发布快照] --> C[查已发布编译陈述并读取已校验引句]
    C --> H{已核验原文引句是否覆盖所有待证事项}
    H -->|充分| V{校验事实、证据、覆盖与发布状态}
    H -->|证据不足或暂无引句| M{子模型决定下一步}
    M -->|请求工具且有预算| T[create_agent 执行搜索、定位或阅读]
    T -->|有界摘要、导航结果与证据定位| M
    M -->|提交发现或预算耗尽| V
    V -->|可安全交付| F[回传已核验事实、来源和缺口]
    T -->|范围或版本失效| X[舍弃受影响的证据]
    V -->|范围或版本失效| X
    X -->|可继续取证| Y[按当前发布范围定向重查]
    Y --> M
    X -->|无法取得有效证据| F
```

### 3.1 子智能体内部的专用工具

以下是完整工具能力清单。混合、词法和语义分别注册为 `search_hybrid`、`search_lexical`、`search_semantic`，供子模型按各自用途选择。三者共用查询范围与原始切块类型过滤、候选映射、预算和 Qdrant SDK 接入。编译产物由相应专用工具查找。两条路径都返回可供阅读工具使用的原文定位。子模型填写搜索词、编号或已有定位等意图参数。可信运行时通过 `ToolRuntime` 或子图私有依赖注入查询范围、发布快照、索引配置和查询客户端。工具调用前验证参数和定位，结果限制条数和字数。

| 工具 | 动作与返回 |
| --- | --- |
| `search_hybrid` | 给同一查询做全文 BM25 与语义召回，返回融合后的候选摘要和定位。适合未知措辞的初查。 |
| `search_lexical` | 用现有全文索引做 BM25。适合术语、少见词、报告标题等字面线索。 |
| `search_semantic` | 用发布 profile 对应的命名稠密向量搜索。适合同义表述与概念查询。 |
| `locate_evidence` | 按已知编号、文档或页位置等有索引的条件精确定位。返回可交给阅读工具的引用。 |
| `search_metadata` | 按知识库元数据字段筛选文档，返回匹配的文档标识、修订和元数据，供其他工具缩小查询范围。 |
| `browse_documents` | 按权威目录查看或枚举指定范围内的文档，必要时按定位进入文档结构。以分页记录报告覆盖范围。 |
| `read_evidence` | 按已有定位返回编译陈述及已校验的原文引句，或读取完整原始切块和所需邻块。两种路径均返回资料版本和原文出处。支持 `raw=true` 直接读完整切块。 |
| `grep_chunks` | 在指定范围内已发布的原始切块上做正则匹配。查全时按范围分页扫描，找线索时先取 BM25 候选再逐块匹配。返回命中位置、上下文和实际覆盖范围。 |
| `navigate_tree` | 用主题查询已发布的知识库导航树，返回候选文档的标识、修订、标题和摘要。 |
| `list_document_outline` | 已知文档时按原文顺序浏览该版本的 PageIndex 目录，返回标题层级、可用页码和切块锚点，支持按分支展开。 |
| `navigate_structure` | 按问题在同一 PageIndex 中定位相关章节。可指定文档，也可先按主题定位文档。返回章节路径和同一文档修订的原始切块锚点。 |
| `graph_explore` | 一次调用找种子实体并沿关系展开两跳，返回相关实体、关系、原文片段及来源文档修订和切块锚点。 |
| `graph_doc_outline` | 读取指定文档修订的主要实体和关系，返回图谱概览及原文证据定位。 |
| `navigate_mindmap` | 按主题定位思维导图节点，返回相关分支路径、子节点、来源文档修订和原始切块锚点。 |
| `search_timeline` | 按事件、文档或日期区间查询时间线，返回相关事件、可确定的前后顺序及原文锚点。 |
| `search_compiled_claims` | 先按原始切块锚点查询编译陈述，再用陈述向量补召回。已校验引句的引用绑定到实际匹配的文档修订、切块和文本范围。 |
| `wiki_query` | 用全文检索已发布的知识库级 Wiki 页，返回页面内容、页面定位和来源切块锚点。关联页按 `slug` 打开，事实按原始文档修订和切块锚点精读。 |
| `search_visual` | 按媒体类型筛选已发布的原始切块，用 BM25 和文本向量检索图注、OCR、描述或表格文字，返回命中片段、媒体引用和原件定位。 |
| `read_visual` | 按版本化锚点读取图片或结构化表格，返回图注或相关数据行、表头、单位、表注，并带回同版原件定位。 |
| `update_research_plan` | 按待证事项跟踪复杂调查，记录进度、具体缺口和已核验的原文引用。 |
| `analyze_evidence` | 用已核验的原文数据执行受控 JavaScript 计算，支持数据比较、单位换算和表格核对。返回计算过程、结果、单位和各输入的证据引用。 |

**按发布快照提供编译工具。** 固定知识子智能体维护完整的工具定义，在每次 `task` 开始时按该次发布快照检查已发布的产物类型。有对应产物时向该次调用的模型提供相应的编译查询工具。尚无产物时可通过正文检索及原文回读继续调查。查询可按待证事项进一步定位到文档或章节。快照因失效而更新后，工具按新范围的已发布产物查询。 [RAGFlow 工具注册与模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/config.go#L71) · [产物感知的工具装配](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/compiled_knowledge.go#L94)

工具循环由子图执行。子图根据本次子任务已取得的证据核对版本、定位和引用，并检查已校验的引句或完整切块是否支持所交付的事实、数值、单位和适用条件。未命中、产物未发布、证据不足与服务故障分别返回。运行时按下文的固定配置检查轮次、累计模型用量和调查截止时间，同轮独立工具并行。同一发布快照和查询范围下重复的工具和参数复用已验证的结果。预算耗尽时进入有时限的收尾阶段，交付已经核验的部分和明确缺口。父任务回传预算独立评测。

**已确认。** 参考 RAGFlow 的 EvidenceRegistry，精读取得同版原文或已校验引句并交付给子模型后，由运行时签发子任务级 `evidence_id`，绑定文档修订、原始切块和实际证据范围。搜索短预览作为定位线索。按证据定位和实际片段去重，同一切块的不同窗口可以补充上下文。模型通过已登记的标识关联事实，交付前核对来源、修订、发布状态、引文范围以及证据是否支持该事实及其适用条件。来自 Wiki、图谱等编译产物的事实最终引用实际读过的原文。对跨资料任务逐项记录查证范围、冲突、有效引用和停止原因。对独立搜索使用有界并行，阅读依赖实际获得的锚点。调查模板可以要求访问指定来源，工具反馈后仍由模型决定具体查询和下一调查动作。 [RAGFlow EvidenceRegistry](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/evidence_registry.go#L27) · [引用回查](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_reference.go#L70)

#### 精确定位、元数据筛选和正则检索

- **精确定位。** `locate_evidence` 通过 Qdrant `scroll` 在已发布的原始切块中筛选。已知 point ID 使用 `HasIdCondition`，标准编号、条款号和表号等已入库字段使用 `keyword` 匹配，页码、切块顺序、行列范围使用数值条件。工作表、行和列需要同时匹配时，使用同一来源区域的嵌套条件。返回匹配的块、文档修订和 `sourceLinks`。资料未提供对应的结构字段时，可由 `grep_chunks` 在该文档原文中定位编号。 [RAGFlow 位置字段](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/indexdoc/position.go#L162) · [Qdrant 过滤条件](https://qdrant.tech/documentation/search/filtering/) · [Qdrant Scroll](https://api.qdrant.tech/api-reference/points/scroll-points)
- **元数据筛选。** Business API 为文档修订写入独立的 Qdrant 元数据记录。`search_metadata` 按库的字段声明筛选已发布的文档，返回文档标识、修订和匹配字段，作为正文搜索、正则或阅读工具的范围。能等价表示的精确值、集合、区间和逻辑组合由 Qdrant 过滤。大小写规则、空值、多值否定和字符串条件按字段语义处理，需要逐项比对时按本次查询范围分页读取元数据后完成匹配。 [RAGFlow `search_metadata`](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_search_metadata.go#L148) · [RAGFlow 字符串匹配](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/common/metadata_utils.go#L248)
- **正则查全和找线索。** 同一个 `grep_chunks` 支持两种覆盖方式。查全时，知识子智能体通过官方 SDK 分页读取查询范围内已发布的原始切块，用 RE2 在原始切块正文上匹配，返回命中、原文定位和扫描进度。扫完指定范围后才可确认无命中。找线索时，工具先在同一范围用原生 BM25 取候选，再逐块用原正则复核。返回真实命中并标明仅检查了 BM25 候选。 [RAGFlow 正则与词法降级](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/grep_service.go#L397) · [RE2](https://github.com/google/re2)

#### 精读与证据引用

**已确认。** `read_evidence` 默认按原始切块锚点读取关联陈述。第一次使用一条已校验的原文引句时，返回陈述、引句、实际来源切块及对应原件版本和定位。引句足以支持当前委派事项时可直接作为结构化交付的依据。同一子任务中已展示的引句可复用其引用。编译时依据实际匹配的切块和文本范围绑定引句。 [RAGFlow 引句校验](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/tree/claims.go#L452) · [RAGFlow 证据展示与复用](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/compiled_evidence.go#L1145)

缺少已校验引句、引句不足以核对事实或需要上文下文时，按相同锚点读取完整原始切块，并按需展开邻块、表头与脚注、图注或原页。已知需要完整内容时可直接使用 `raw=true`。读取范围随结果返回，覆盖按实际取得的证据计算。 [RAGFlow 精读分派](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_list_chunks.go#L195) · [邻块读取](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_list_chunks.go#L238)

#### 图表检索与原件回读

**已确认。** Business API 按已选模板切分，把表格文字、图注、OCR 文字和已有视觉描述纳入对应原始切块的可检索文本，同时保存媒体类型、关联资源和版本化 `sourceLinks`。额外视觉描述默认关闭，可按库在知识库设置中开启。解析结果已有视觉描述时直接使用。表格拆成多块时保留对同一结构化表格的引用，并随块保存可用的行列或页面区域定位。 [RAGFlow Picture 模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template/ingestion_pipeline_picture.json#L29) · [视觉描述增强](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/vision_enhancement.go#L207) · [表格切分与位置](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/chunker/table.go#L133)

`search_visual` 由知识子智能体通过官方 SDK 直查原始切块。按媒体类型筛选后复用正文检索的 BM25 和文本向量，返回命中片段以及读图、读表所需的定位。已知图号或表号时可直接使用 `locate_evidence`。 [RAGFlow 文本向量](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/nlp/retrieval.go#L1087) · [图表检索返回字段](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/nlp/retrieval.go#L397)

`read_visual` 按已取得的定位读取同版原件或关联产物。独立图片读取上传原件，嵌入图读取关联图像或同版原页区域。表格读取结构化内容中的相关数据行、多级表头、单位及表注，必要时展开完整表格。核对版式时打开 PDF 原页区域或原工作簿的对应工作表及单元格范围。返回的可引用证据保留同版原件定位，定位精度按来源实际提供的范围交付。 [RAGFlow 图块资源读取](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_artifact.go#L50) · [PDF 和工作簿预览入口](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/pages/next-search/document-preview-modal/index.tsx#L48) · [工作表定位](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/components/document-preview/hooks.ts#L257)

#### 知识库导航与文档大纲

主题已知而文档未确定时，知识子智能体通过官方 SDK 直查 Qdrant 的知识库导航记录。`navigate_tree` 返回已发布的候选文档及其修订、标题和摘要。文档确定后，可在该文档范围内定位章节或检索正文。 [RAGFlow 知识库导航工具](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_navigate_tree.go#L39) · [导航记录和文档叶节点](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/nav/nav_service_router.go#L62)

**已确认。** `list_document_outline` 和 `navigate_structure` 共用该文档修订已发布的 PageIndex。已知文档且要看目录时，`list_document_outline` 按原文顺序读取或展开标题分支，返回标题层级、可用页码和切块锚点。有具体问题时，`navigate_structure` 在文档内定位相关章节并返回标题路径和原始切块锚点。只提供查询时可先用同一知识库导航定位文档。文档暂无 PageIndex 时，在该文档范围内通过正文检索取得原始切块锚点。 [RAGFlow PageIndex 标题与切块范围](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/templates/page_index.yaml#L43) · [RAGFlow 按问题下钻](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_navigate_structure.go#L52)

目录和章节导航结果按文档修订及原始切块锚点接入 `read_evidence`。所需证据涉及图表时，使用同一修订的媒体定位调用 `read_visual`。标题路径和章节摘要用于定位，事实交付依据已校验引句或回读原文。 [RAGFlow 结构节点输出原始切块](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_navigate_structure.go#L582) · [RAGFlow 按文档和切块精读](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_list_chunks.go#L178)

#### 知识图谱探索与原文证据

**已确认。** Business API 发布图谱实体和关系的可检索记录，保留实体名称、类型、描述和向量，关系起点、终点和类型，以及各记录的来源文档修订和原始切块锚点。图谱工具仅在已发布的产物范围内查询。 [RAGFlow 图谱编译记录](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/structure/compile.go#L251)

`graph_explore` 由知识子智能体直查 Qdrant。一次调用先在实体记录中向量召回，再按提及次数选择种子实体。查询向量不可用时走实体关键词检索。以种子为起点，同时按关系起点和终点字段取入边和出边，归并重复关系，以未访问的邻居继续，最多展开两跳。返回实体、关系方向和类型、有限的原文片段及其来源锚点。`graph_doc_outline` 按已知文档修订读取主要实体和关系及其原文定位。 [RAGFlow 实体选种](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/kg_service.go#L351) · [RAGFlow 双向两跳展开](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/kg_service.go#L236) · [RAGFlow 文档图谱概览](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_doc_outline.go#L36)

交付多跳结论时，逐条把所用关系关联到实际读过且足以支持该关系的原文。已随工具返回并读到的有效原文片段可复用引用。片段截断、缺失或需要上下文时，按该关系的文档修订和原始切块锚点调用 `read_evidence`，并说明仍未查证的关系。查询范围内没有已发布图谱时，可用正文检索继续查证。 [RAGFlow 来源切块回读](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/kg_service.go#L469) · [RAGFlow 图谱原文引用](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_graph_explore.go#L225)

#### Wiki 查询与原文回读

**已确认。** 知识子智能体通过官方 SDK 直查 Qdrant 中已发布的知识库级 Wiki 页面。`wiki_query` 接收查询和可选关键词，按标题和正文做全文检索，标题优先。结果带 Wiki 页面内容、类型、`slug` 和可用的来源锚点。查询使用发布快照中的当前页面版本，覆盖后台编译与人工提交两种发布来源。 [RAGFlow Wiki 工具参数](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agent/tool/wiki_query.go#L59) · [RAGFlow Wiki 全文查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/wikisearch/engine_service.go#L69) · [Qdrant 全文查询](https://qdrant.tech/documentation/search/text-search/full-text-search/)

从 Wiki 链接打开关联页时，按知识库、页面类型和 `slug` 解析到同一发布快照中的页面，使用定位读取接口取得已发布内容。Wiki 的页面或小节来源可指向多个原始切块。子智能体按具体事项选取相关锚点，再以原始文档修订和切块锚点调用 `read_evidence`。根据已确认的精读规则使用已校验引句，或回读完整切块及邻块。Wiki 未命中或来源不足时，在相应知识库或文档范围继续查正文。交付的事实引用指向实际回读的原文。 [RAGFlow 按 slug 读取页面](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset_artifact_service.go#L317) · [RAGFlow Wiki 页和小节来源](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/wiki/page.go#L168) · [原始切块回读](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/wikisearch/engine_service.go#L139)

#### Wiki 人工编辑与发布

**已确认。** 参照 RAGFlow，在库级「编译产物」的 Wiki 页面支持编辑 Markdown、填写提交说明并提交发布，以及查看页面版本历史和版本差异。Business API 定位当前 Wiki 页面，记录人工提交的新旧内容和说明，同步更新 Wiki 全文检索记录后发布新版本。`wiki_query` 按现有发布范围读取页面。 [RAGFlow Wiki 提交流程](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/pages/dataset/compilation/hooks/use-commit-artifact.ts#L48) · [页面更新源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset_artifact_service.go#L384) · [编辑版本记录](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/handler/dataset_artifact.go#L174)

人工修改作用于 Wiki 页面。知识子智能体使用编辑后的页面定位相关资料，事实仍按已确认的规则回读并核验原始文档修订与切块，引用指向实际支持该事实的原文。后台继续按源文档贡献增量更新受影响的 Wiki 页面，自动重新生成的版本也记录到同一页面历史。 [RAGFlow 受影响页面的增量处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/consumer.go#L842) · [RAGFlow 自动编译版本记录](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/writer.go#L398)

#### 思维导图与时间线精读

**已确认。** `navigate_mindmap` 和 `search_timeline` 是两个独立工具。知识子智能体通过官方 SDK 直查 Qdrant 中已发布的对应编译产物，按文档、知识库及其已发布版本限定读取范围。 [RAGFlow 按编译产物类别查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset_structure_graph.go#L970)

- **思维导图。** `navigate_mindmap` 按主题搜索相关节点，优先匹配名称，必要时对节点内容做全文检索。根据父子关系返回从上级主题到命中节点的路径、相关子分支和原始切块锚点。 [RAGFlow 导图节点及连线](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/mindmap/mindmap.go#L150) · [名称与全文查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset_structure_graph.go#L1324)
- **时间线。** `search_timeline` 按事件关键词、文档和可选日期区间定位事件。可确定的日期通过 Qdrant 日期字段筛选，结果保留原时间表达及其精度，按可确定的时间和 `ordered` 关系展开前后事件。相对时间只有在来源上下文足够时才转为绝对时间，无法确定绝对日期时仍可按事件文字和已知顺序查询。 [RAGFlow 时间线模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/templates/timeline.yaml#L13) · [Qdrant 日期范围](https://qdrant.tech/documentation/search/filtering/#datetime-range)
- **精读。** 两个工具的结果均用原始文档修订和切块锚点接入 `read_evidence`。节点只给出一组候选块时，先在对应范围找相关段落。交付的事件内容、日期或先后关系以实际读到的原文为依据。 [RAGFlow 导图来源锚点](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/components/structure-graph/mindmap-g6-graph/index.tsx#L113) · [RAGFlow 时间线来源锚点](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/components/structure-graph/timeline-x6-graph/hooks/use-x6-graph.ts#L46)

#### 编译陈述检索与已校验引句

**已确认。** `search_compiled_claims` 通过官方 SDK 查询 Qdrant 中已发布的陈述记录。已有原始切块锚点时直接按来源切块查陈述，否则先从正文检索取得锚点。将锚定陈述排在前面，再按同一查询与发布范围用陈述的稠密向量补召回，合并重复结果并保留各自的有效出处。普通混合、BM25 和语义检索的候选来自原始切块。 [RAGFlow 锚点查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/compiled_evidence.go#L281) · [锚定结果与向量补召回](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/compiled_evidence.go#L420)

Business API 在编译时用当前文档修订的原始切块校验候选引句。规范化空白后匹配连续文本，并映射回原始切块的起止范围。每条通过校验的引句保存实际匹配到的文档修订、切块、文本范围和对应的 `sourceLinks`。查询用的来源锚点可有多个，引用按引句实际匹配的位置生成。无有效引句且仍有来源定位的陈述可用作查找线索。 [RAGFlow Tree 引句校验](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/tree/claims.go#L444) · [RAGFlow 结构产物引句校验](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/structure/evidence.go#L143)

已校验引句足以支撑当前事项时，随陈述交付该引句及实际出处，并复用本次调查已有的证据引用。缺少有效引句、引句覆盖不足或需要核对条件、例外和上下文时，按原始文档修订和切块锚点用 `read_evidence(raw=true)` 读取完整切块及所需邻块。 [RAGFlow 陈述与引句输出](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/compiled_evidence.go#L1142) · [原始切块读取](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_list_chunks.go#L195)

#### 多查询与跨语言

- **Agentic 专用工具的多查询。** 对齐 RAGFlow 的 `search_chunks`、`search_bm25_chunks` 和 `search_semantic_chunks`。子模型每次调用提交一至五条非空查询。按对应检索方式为每条查询检索，保留成功查询的命中，合并重复候选。所有查询执行失败时返回检索故障。OpenDesign 通过 Qdrant SDK 执行，每条查询带各自的知识库、文档和发布版本过滤条件。批量传输只有在保留查询归属、去重和部分失败语义时采用。 [RAGFlow 混合与语义查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L68) · [RAGFlow BM25 工具](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_search_bm25_chunks.go#L129)
- **知识库搜索与检索诊断的跨语言配置。** 对齐 RAGFlow 数据集搜索的 `cross_languages`。目标语言列表由查询配置提供。未配置时原查询直接进入检索。配置后先调用翻译模型生成指定语言的检索文本，翻译结果非空时用于后续检索。翻译调用报错或结果为空时使用原查询。配置要求翻译而翻译服务未装配时，报告配置错误。LangChain 调用翻译模型，Qdrant 执行随后的检索。知识子智能体的 Agentic 专用工具使用子模型提交的查询列表。 [RAGFlow 数据集搜索的翻译预处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset/search.go#L269) · [RAGFlow Agentic 搜索请求](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L140)

#### 调查计划、补查与停止

**快速交付。** 在同一次 `task` 内，若发布快照有编译陈述，进入多轮工具循环前按委派事项查找初始陈述，读取引句并登记实际交给子模型的证据。已校验的原文引句覆盖所有待证事项，并支撑所涉及的事实、数值、单位和适用条件时，使用同一最终校验和结构化回传直接交付。产物未发布、暂无可用引句或仍有证据缺口时，继续通过专用工具调查，复用仍有效的初查证据。初查计入同一次调查的预算。 [RAGFlow 编译证据快速交付](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L393)

**已确认。** 复杂调查按待证事项组织。`update_research_plan` 记录事项 ID、待证明内容、当前证据缺口和已核验引用，用 `pending`、`in_progress`、`completed` 跟踪进度。事项取得足以支撑结论的证据后标为完成。简单取证可以直接查找或回读。计划由工具通过 LangChain `Command` 写入知识子智能体的私有运行状态。 [RAGFlow 调查清单](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_todo_write.go#L29) · [LangChain 工具更新状态](https://docs.langchain.com/oss/python/langchain/tools#update-state)

补查按具体缺口选择下一步。缺上下文时回读原始切块和邻块，缺编号或版本时精确定位，词法未命中时用语义描述补查，资料有冲突时读取各自的适用条件与版本依据。复用已经读过且适用于当前事项的证据。独立缺口可在预算内并行，由模型在同一 `create_agent` 工具循环内决定下一步。 [RAGFlow 未命中后的补查](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/helper.go#L684) · [RAGFlow 按缺口生成子查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/deep_researcher.go#L260)

证据足以支撑待证事项或说明资料冲突时结束检索。合理的补查路径已用尽时，按实际范围说明剩余缺口。达到调用或时间上限时停止发起检索，按现有证据完成校验和结构化交付。取消按取消状态处理。结束时按委派事项交付已核验事实、冲突、缺口和停止原因，区分未命中、产物未发布和服务故障。 [RAGFlow 调查停止规则](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/conf/agentic_rag.yaml#L39) · [RAGFlow 终止后的证据综合](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L581)

#### 证据计算

**已确认。** `analyze_evidence` 由知识子智能体调用。Agent Server 从本次调查的证据记录提取已核验的值、单位和适用条件，将本次计算所需的数据传给受控 JavaScript 解释器。参照 RAGFlow 的 `run_javascript`，每次调用使用独立的解释器实例，限制脚本和输出大小，接受调查超时与取消。计算过程及结果都保留实际输入的 `evidence_id`，以便追溯到原文版本、切块或表格位置。必要数据缺失时列出缺口。计算失败时返回工具错误，供子智能体决定是否补查或重试。 [RAGFlow Agentic JavaScript 工具](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_run_javascript.go#L107)

#### `create_agent` 配置与退出行为

**已确认。** 固定知识子智能体采用一套执行配置，对齐 RAGFlow `e2a3e29` 的「聊天 → Thinking → Agentic」执行链。一次 `task` 委派使用以下配置。

| 配置项 | 默认契约 |
| --- | --- |
| 调查轮次 | 最多 **120 轮**工具循环。一轮可以执行多个工具调用。待证事项取得充分证据即可结束。 [RAGFlow 循环配置](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L125) |
| 模型用量 | 调查阶段累计上限 **500,000 token**，统计模型输入和输出，包含流式调用的实际用量。父任务回传的证据 token 单独管理。 [RAGFlow 用量上限](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_pipeline.go#L72) · [流式用量计数](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L684) |
| 时限 | 调查阶段最多 **15 分钟**。触及轮次、用量或时间上限时结束调查。如需收尾，追加最多 **90 秒**，使用已经取得的证据完成校验与结构化交付。用户取消遵循已确认的取消路径。 [RAGFlow 调查时限](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_pipeline.go#L37) · [收尾时限](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L875) |
| 并行 | 同轮独立工具调用并行。依赖搜索锚点或其他工具结果的动作在拿到输入后执行。每个调用都使用同一委派的发布快照。 [RAGFlow 同轮并行配置](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L498) |
| 调查与综合模型 | 优先使用知识子智能体显式配置的模型，未配置时使用系统默认聊天模型。调查和收尾综合使用同一模型配置，备用模型按显式配置的顺序使用。查询向量模型按知识库已发布的索引配置选择。 [RAGFlow 模型选择](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_pipeline.go#L442) · [调查与综合的模型配置](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_pipeline.go#L231) |
| Decision model | 证据筛选优先使用知识子智能体的独立后台配置，固定为 `gpt-6-luna`，思考强度 `high`。该配置由 Agent Server 管理。模型可用时启用证据筛选，模型不可用或筛选调用失败时保留相应候选，按原排序继续取证。 [RAGFlow Decision model 设置](https://ragflow.io/docs/v1.0.0/chat_configuration#agentic-settings) · [筛选失败时的处理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/decision_judge.go#L232) |
| 正文检索 | `search_hybrid`、`search_lexical` 和 `search_semantic` 默认每条查询各返回至多 **12** 个原始切块。混合检索按 `Top N × 4` 使用 **48** 的候选深度，映射为 Qdrant 两路各预取 48，去重并由 RRF 融合后返回最多 12 个。BM25 和纯语义按各自单路查询取默认 12 个结果。 [RAGFlow 混合默认值](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_search_chunks.go#L67) · [候选深度](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L130) · [BM25 默认值](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/tool_search_bm25_chunks.go#L60) |
| 独立 Rerank | 正文混合检索默认沿用 Qdrant RRF 排序。只有后台显式启用独立 Rerank 时，知识子智能体才在 Qdrant 召回后调用相应模型重排候选，再进入 Decision model 筛选环节。 [RAGFlow Agentic 搜索请求](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L140) · [Rerank 模型加载](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agent/tool/retrieval_nlp.go#L557) |

- **模型与工具接入。** 用 `create_agent(model=..., tools=..., system_prompt=...)` 注册专用工具。模型根据工具反馈自行补查。运行时的发布快照和读取状态由 middleware 初始化或恢复，工具通过 `ToolRuntime` 访问。
- **限额执行。** 使用 LangChain middleware 执行应用层的轮次统计、累计用量、截止时间。轮次按模型与工具循环统计，同轮并发的工具共同属于该轮。任一调查上限触发后停止发起检索，转入收尾交付。
- **结构化交付。** 先验证选定模型原生结构化输出与检索工具同用的能力，再确定 `ProviderStrategy` 或 `ToolStrategy`。使用 `after_agent` middleware 对草稿、原文读取记录和当前发布状态做最终校验，提交有效结果或显式缺口。即使限额退出时模型未生成草稿，也要构造经过校验的结果，避免退到 Deep Agents 的末条自由文本回传。最终校验发现缺口时，在结构化结果中列出，便于父任务继续定向委派。 [中间件扩展点](https://docs.langchain.com/oss/python/langchain/middleware/custom) · [内置调用限额](https://docs.langchain.com/oss/python/langchain/middleware/built-in#tool-call-limit) · [结构化输出](https://docs.langchain.com/oss/python/langchain/structured-output)

1. **锁定范围与跨库查询。** 子图取得发布快照，在每个直连 Qdrant 请求应用知识库、文档与发布版本条件。BM25 的 `idf` 统计语料和命中分别受限，按各库确定已发布的统计语料与查询范围。对同一查询文本，发布索引配置兼容的库复用查询向量。不兼容的库在同一个 `task` 内按各自的发布配置并行分开查询。候选保留各自的库内顺序、知识库归属、版本和来源锚点，精读后按待证事项合并已核验的证据，保留各自的适用条件和出处。批请求可用于减少往返，须保留各库范围和结果归属。 [RAGFlow 多库向量模型校验](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agent/tool/retrieval_nlp.go#L488)
2. **用 Qdrant 做召回与融合。** 混合工具以 `search_text` 的 `TextQuery` 加命名文本稠密向量为基线，通过 `prefetch` 让 Qdrant 做 RRF。查询向量模型、维度、距离和 profile 以现有发布数据为准。单路不可用时，明确标记受影响的检索能力和覆盖范围。
3. **按原始切块去重与按文档分组。** 全文和向量使用同一切块的 point ID，Qdrant 按点融合。正文检索默认按原始切块去重，多条查询命中同一块时保留一条，同一文档的不同切块可一起返回。只有任务明确需要多份资料各自的代表性命中时，才使用 Qdrant 按 `document_id` 分组。正文命中和专用工具命中的编译产物均附版本化原文定位，供阅读工具精读。 [RAGFlow 切块去重](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/locate_search.go#L166) · [Qdrant 分组查询](https://qdrant.tech/documentation/search/search/#grouping-api)
4. **限制每次查多少。** 子模型用明确的知识需求构造查询，一个委派涉及多项依据时保留各项候选配额。各路候选深度与回传父任务的证据数独立限制。全文、向量、融合、可配置重排与证据相关性筛选一起评测。用标注集比较默认 RRF 与 DBSF。若 RRF 更合适，再调融合常数和各分支权重。重排与证据筛选分别记录质量收益、漏召回和延迟。需要新向量的方案同时记录覆盖率、存储和更新成本。
5. **按任务要求评估覆盖。** 相似检索用于发现证据。列出全部符合条件的资料、覆盖指定多份文档等任务使用指定知识库目录分页和逐项读取。记录覆盖范围、已查实体、缺口和是否读完。过期、超时或修订撤回由负责该阶段的组件上报，按目前有效证据返回结果。

### 3.2 主智能体发起委派与消费证据

- **委派输入。** 主智能体把工程目标拆成明确的知识需求，说明已知条件、需要查证的事项，以及哪些事项会影响下一步操作。地区、项目、版本或先前原文定位等必要信息随任务传入。运行时从 Business API 取得全部企业知识库的已发布资料版本。
- **结构化交付。** Agent Server 用一个 typed schema 定义结果。子图完成证据校验后写入 `structured_response`，原生 `CompiledSubAgent` 将其序列化为本次 `task` 的 `ToolMessage` 内容。 [Deep Agents CompiledSubAgent](https://reference.langchain.com/python/deepagents/middleware/subagents/CompiledSubAgent)
- **父任务的上下文边界。** 原生 `task` 只向主智能体交付与当前决策相关的事实、引用和缺口。搜索候选、精读全文、图像字节与子任务中间消息留在子任务或证据存储。主智能体需要更多细节时，按具体问题或证据定位再次委派。Desktop 可通过原文阅读器查看完整资料。
- **公开网页补查。** 企业库资料不足时，知识子智能体按待证事项返回查阅范围和证据缺口。公开网页补查由主智能体负责。
- **工程执行中的用法。** 例如，用户要求在软件里建立某地区的建筑结构模型。主智能体按当前项目已知条件，请子智能体查证适用规范、企业项目资料和拟使用的建模输入。子智能体回传各项输入的来源、版本、单位和适用条件，并标出缺失与冲突。主智能体据此选择受证据支持的输入，通过现有执行入口完成软件操作。影响建模的关键依据仍缺失时，先补查或向用户明确所缺条件，再处理依赖该依据的步骤。

**已确认的 `task` 回传字段**

| 字段 | 内容 |
| --- | --- |
| `outcome`、`stop_reason` | 取证完成、部分完成、无可交付证据或失败，以及实际停止原因。 |
| `items` | 按委派事项标识组织。每项包含已核验事实、适用条件、例外及 `evidence_ids`。数值类事实单独携带值和单位。 |
| `citations` | 去重后的出处。包含 `evidence_id`、文档名称、原件修订、处理结果版本、可用版次或日期、原始切块及页码、条款、表格行列或等价定位。理解事实需要时附短引句。 |
| `conflicts` | 矛盾涉及的事项、各方陈述、实际出处、适用范围及当前能否判定。 |
| `gaps` | 事项仍缺的信息、实际检查的范围、缺口原因及可定向补查的资料或条件。 |
| `deferred_items` | 单次回传超预算时，列出本次未随结果交付的已核验事项，包含事项标识、简述和可供主智能体再次委派时定位该结果的信息。完整证据随原子任务记录保存。 |

**后续委派。** 主智能体用原任务记录定位和事项标识请求取回 `deferred_items`。子智能体读取原任务保存的结果，先检查当前发布状态，再交付仍有效的证据。旧锚点已撤回时在当前发布范围定向重查。引用打开原件继续使用其历史定位。回传字段由 Agent Server 的 typed schema 定义，并用于原生 `task` 结果和历史恢复。

**冲突、缺口和部分结果。** 发现资料冲突时，先回读各方的版本、单位、适用条件和例外。能核实各自适用范围时分别交付，当前条件仍不足以判定时并列出处。缺口区分查过无命中、产物未发布、证据不足、锚点失效和服务故障。相近工况的值可以作为带出处的参考事实，实际工况缺失的值仍列为缺口。触及调查上限时，在已确认的收尾预算内整理有效证据，保留各项尚未解决的冲突和缺口。结构化 `partial` 表示本次调用完成并交付部分结果，失败与用户取消沿原生任务状态呈现。 [RAGFlow 调查结束与证据综合](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L560)

**单次回传超预算。** 合并重复引用并缩短辅助引句后，仍装不下时，优先完整交付影响主智能体下一步操作的待证事项，保留事实、数值与单位、适用条件和出处。其余已核验事项标明可继续取回，随结构化 `partial` 单独列出。证据不足的事项仍记入 `gaps`。主智能体可按事项标识和已保存的结果定位定向再次委派。 [RAGFlow 子智能体工具回传](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agent/component/agent.go#L1011)

### 3.3 Desktop 前端

- **库级编译产物。** 知识库侧栏增加独立的「编译产物」入口，参照 RAGFlow 的 Artifacts 页面，按产物类型浏览该库已发布的产物、查看编译状态，并从产物的来源定位打开原文。 [RAGFlow Artifacts 页面源码](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/pages/dataset/compilation/index.tsx#L9) · [官方产物浏览说明](https://ragflow.io/docs/v1.0.0/knowledge_compilation/apply_knowledge_compilation_template#view-knowledge-artifacts)
- **Wiki 编辑。** 在库级编译产物的 Wiki 页面参照 RAGFlow 提供正文编辑、提交发布、查看版本历史及版本差异的入口。 [RAGFlow Wiki 编辑提交](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/pages/dataset/compilation/hooks/use-commit-artifact.ts#L48)
- **文档级编译产物。** 现有文档阅读器左侧增加「原文预览／编译产物」切换，编译产物视图展示当前文档修订已发布的产物。右侧继续显示现有切块列表，切块到原件页码和区域的联动沿用 `sourceLinks`。 [RAGFlow 文档级 PageIndex 界面](https://ragflow.io/assets/images/pageindex-ade7a4cd13f28395ca75cd2a78def65b.png) · [OpenDesign 现有阅读器](../../../apps/desktop/src/components/knowledge/reader/document-reader.tsx)
- **知识库搜索与检索诊断。** Desktop 将查询和本次诊断参数交给 Agent Server 的内部搜索入口。Agent Server 取得发布快照后复用知识子智能体的 Qdrant 检索实现，直接返回命中、排序、原文定位及诊断所需的阶段耗时。诊断参数仅在当次请求中生效。用户从命中打开原件时由知识数据接口按原文定位读取。 [RAGFlow 检索测试页面调用](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/services/knowledge-service.ts#L171) · [RAGFlow 复用检索服务](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/dataset/search.go#L340)
- **知识库配置的显示与启用。** 凡需要在知识库界面显示启用状态或提供配置入口的项目，修改 OpenDesign 前端知识库代码前，先按同一 RAGFlow 参考版本逐项对照其设置界面及源代码。记录入口与控件、配置读取与提交、对应 API、后端字段及实际消费点，再将对应交互映射到 OpenDesign 的知识库前端和各配置所属的后台。以后台返回的实际配置呈现启用状态，后台固定项按已确认的方式呈现。现有文档上传与处理进度沿用原有交互。 [RAGFlow 知识库配置](https://ragflow.io/docs/v1.0.0/dataset_configuration)
- **新增功能的界面入口。** 本次重构新增的功能如果在 OpenDesign 前端没有对应入口，先查看 RAGFlow 对应功能的实际界面与前后端实现。参照入口所在页面、信息布局、交互步骤和状态呈现，在 OpenDesign 中使用自己的组件和数据契约实现。
- **主聊天。** 父消息出现原生 `task` 调用时，在工作活动中显示与普通工具组同级的独立状态行。以 Thread、所属父消息和 `tool_call_id` 识别同一条目，关联原 Run 供恢复。匹配的 `ToolMessage` 或 Agent Server 确认的终态到达后，在原条目更新为完成、失败或已取消。点击状态行的入口可打开子任务侧栏。 [Deep Agents 子任务生命周期](https://docs.langchain.com/oss/javascript/deepagents/streaming#track-subagent-lifecycle)
- **子任务侧栏。** 保留子智能体专用组件作为侧栏入口，按所选任务订阅同一个 `@assistant-ui/react-langchain` runtime 中的子图实时消息。合并本任务在服务端已记录的消息与流中正在到达的消息，运行时即可查看工具调用。侧栏以只读方式复用主智能体的消息、工具、结果和引用渲染。切换或关闭侧栏只改变视图绑定。 [现有侧栏入口](../../../apps/desktop/src/components/chat/sidepanel/sidepanel-content.tsx) · [assistant-ui 子任务视图](https://www.assistant-ui.com/docs/runtimes/langchain#subagent-and-subgraph-discovery)
- **断线续接与历史恢复。** 运行中断线时，按同一个 Run 和已接收的事件位置使用 LangGraph SDK 续接。若事件已过期或流报告缺失，从 Agent Server 读取 Thread 状态和对应任务记录，再接当前流。重开历史会话时从 Thread 恢复调用及结果，从服务端已保存的子任务记录读取终态和原生消息，并使用同一侧栏渲染。连接中断与历史暂不可读由界面分别呈现，任务终态以服务端确认结果为准。 [LangGraph Run 流续接](https://docs.langchain.com/langsmith/agent-server-api/thread-runs/join-run-stream) · [现有子任务历史记录](../../../apps/backend/agent-server/app/agent/params/middleware/task_sessions.py)

同一任务开始和终态可能经实时流与历史读取重复到达。界面合并到现有条目，已确认终态由服务端记录决定。游标失效时，用服务端任务记录对账后继续观察原 Run。服务重启后依原 Run 的真实状态恢复，界面续接本身不发起新的知识委派。 [LangGraph Streaming API](https://docs.langchain.com/langsmith/streaming)

## 4. 实施目录与职责

**已确认。** Business API 的知识模块承载完整入库处理、发布和权威原文读取。Agent Server 的 `knowledge_researcher` 承载固定知识子智能体、专用工具和 Qdrant 直连查询。Desktop 的知识库界面、知识阅读器与聊天任务侧栏分别承担库级产物浏览、文档级产物与原件联动、子任务呈现。以下目录包含现有入口及本次重构计划新增的位置。

```text
apps/
  backend/
    api-server/
      src/modules/knowledge/
        integrations/
          mineru.py                     # 官方解析任务与结果包下载
          qdrant.py                     # 创建索引、写入与删除
        artifacts/                      # 原件、解析产物、媒体和清单
        representation/                 # 统一文档条目、原件位置与媒体映射
        ingestion/
          pipeline.py                   # 解析、切分、增强、编译和索引接线
          worker.py                     # 入库执行、恢复与取消
          checkpoints.py                # 阶段产物与运行进度
          sources/                      # 本地文件、URL 与 PDF 分段
          stages/                       # 入库各阶段入口，包含增强与编译接线
          chunking/                     # 模板注册、文件族分派与切分器
          compilation/                  # 文档产物生成与库级增量合并
        indexing/                       # 发布 profile、Qdrant 字段与点映射
        generation.py                   # 发布版本与成员
        publication.py                  # 文档发布、库级发布及写入补偿
        research.py                     # 已发布资料版本和查询范围
        reading.py                      # 按版本化锚点读取权威内容
        internal_routes.py              # 发布快照、目录、定位读取与校验
      migrations/versions/
      schema/                           # 知识数据接口生成契约
      tests/unit/modules/knowledge/
      tests/integration/knowledge/
      tests/compatibility/knowledge/
    agent-server/
      app/control_api/                  # 现有 LangGraph HTTP 应用挂载内部搜索与诊断
        app.py
        knowledge_search.py
      app/agent/params/subagents/
        factory.py                      # 原生 CompiledSubAgent 注册
        knowledge_researcher/
          definition.py                 # create_agent 组装与 CompiledSubAgent 接入
          config.py                     # 固定知识子智能体的模型、工具和预算
          prompts.py
          scope.py                      # 查询范围与发布版本在子图中的应用
          state.py                      # 待证事项、阅读记录和预算
          middleware.py                 # 子图运行控制
          client.py                     # 发布快照、目录和定位读取
          contracts_generated.py        # 由 Business API 权威契约生成
          schemas.py                    # 回传主智能体的结构化契约
          finalize.py                   # 最终证据校验与交付
          retrieval/                    # 专用工具与知识库搜索诊断共用的官方 SDK 查询实现
          tools/                        # 专用工具分别注册，取代旧 tools.py
            search.py                   # 混合、BM25 与语义
            locate.py                   # 精确字段、元数据、目录与正则
            reading.py                  # 精读、邻块、图表检索与回读
            navigation.py               # 知识树、PageIndex、思维导图与时间线
            graph.py                    # 实体、两跳关系和文档图谱
            wiki.py                     # 全文检索 Wiki、按 slug 打开
            claims.py                   # 锚定编译陈述与向量补召回
            investigation.py            # 待证事项、补查状态与证据计算工具入口
      tests/agent/
      tests/integration/
      tests/evals/
  desktop/
    src/
      components/
        MyAssistant.tsx                 # 现有唯一 assistant-ui runtime
        knowledge/
          ingestion/                    # 现有上传与处理界面
          artifacts/                    # 库级编译产物浏览、编译状态与 Wiki 编辑历史
          reader/                       # 原文预览、文档级编译产物与切块联动
        chat/
          task-presentation.tsx         # 原生 task 的状态、关联与历史恢复
          sidepanel/                    # 保留子任务专用入口并复用主聊天渲染
      app/(chat)/@sidepanel/            # 现有并行路由
      lib/api-server/                   # 知识管理与阅读客户端及生成契约
      lib/agent-server/                 # 内部搜索与检索诊断的客户端及生成契约
    tests/e2e/
```

## 5. 新旧链路切换与清理

新入库 worker、发布范围、直连检索、两类检索入口和相关 UI 接线按同一切换顺序接管。开发期间先在测试环境串接整条新流。正式切换前结清旧入库任务，历史任务和引用依照原记录只读恢复。在发布数据和接入端都匹配同一契约后启用新链路，同时退役下列旧流程。联调清理按已确认的旧索引范围执行，保留业务目录、原件及历史引用依赖的定位。

| 位置 | 删除或替换 |
| --- | --- |
| Business API · 入库 | 由新的解析、切分、增强、知识编译、写入与双时点发布链路接管普通上传、重处理、重试和恢复。删除仅维持旧链路的阶段实现、队列接线和过期索引映射。 |
| Business API · 路由与启动接线 | 删除旧 `POST /research-contexts/{context_id}/search`，及其 `get_knowledge_retrieval`、`app.state.knowledge_retrieval` 和 `KnowledgeRetrievalCoordinator` 初始化。 |
| Business API · 查询实现 | 删除旧协调器及其专用手写排序、查询向量构造和重排接线。移除 Qdrant 集成中仅服务旧查询的 `recall`、`verify_generation_for_recall` 等分支。逐个核对调用方，共享的发布 profile、embedding provider 和入库校验继续服务入库。 |
| Agent Server · 旧知识子智能体 | 删除 `KnowledgeSearchClient.search_context` 对旧路由的调用、旧通用 `search_knowledge` 工具接线，以及用于维持旧流程的提示和中间状态。新工具调用循环启用专用搜索、定位和阅读动作。新搜索工具通过私有检索模块直连 Qdrant，读证据工具通过数据客户端取得权威原文。 |
| 契约、测试和文档 | 清理旧搜索专用请求、响应及生成客户端入口，更新只验证旧链路的测试与仓库客户端归属规则。历史任务与引用通过既有只读方式打开，验收用真实子图直连替代旧路由测试。 |

发布快照、证据定位读取、目录枚举、发布版本校验及入库写入继续由知识数据接口负责。查询图片若仍需通过知识数据接口取得，接口只按对应附件定位读取，子智能体的查询向量生成与检索留在子图。定位读取接受有限的候选定位，负责版本和锚点核验及原文解析。它不接收检索表达式，不召回、不重排。新子图接管时同步撤下旧路由和配套接线，主智能体的知识委派统一走子智能体的直连检索路径。

## 6. 快、准、全的验收

重构后的端到端验收使用三份指定原始 PDF，分别从现有上传界面走到发布、检索、精读、`task` 回传和桌面呈现。使用新流程生成的发布记录与索引，并以原件页、条款、表格和图号标注预期出处。页数用于核对原件定位，其他 MinerU 支持格式按文件族使用代表性产物验证格式分派、切分输入和回读契约。

### 三份原件的验收题与锚点

| 资料与模板 | 验收题与原件锚点 | 通过标准 |
| --- | --- | --- |
| `胶合木设计手册（2025版）.pdf` · Manual | 查使用环境 2 的胶粘剂按两个使用方向怎么列，定位 PDF 第 18 页表 2.12。查梁与支座正确连接图，定位 PDF 第 41 页图 3.4。查生产质量控制，阅读 PDF 第 18–19 页。 | 原表回读保留使用环境、两列方向和表注。按文字找到原图后可打开对应图及原页。右侧切块能带左侧原件跳到相应区域。邻块读取覆盖生产质量控制跨页内容。 |
| `GB 55001-2021 工程结构通用规范.pdf` · Laws | 分别按表 2.2.2-1 和「一般房屋结构的设计工作年限」查询，锚定 PDF 第 13 页、印刷第 3 页。再查 4.5.4 的积雪分布系数条件，锚定 PDF 第 31 页、印刷第 21 页。 | 编号和换写两条路径都能找到「普通房屋和构筑物」一行，回传 50 年、适用对象和出处。积雪条件题保留「积雪滑落不受阻挡」的条件，PDF 页与印刷页对应正确。 |
| `GB 55002-2021 建筑与市政工程抗震通用规范.pdf` · Laws | 查表 3.1.2 及续表，锚定 PDF 第 17–18 页、印刷第 7–8 页。查第 5.6 节木结构房屋，锚定 PDF 第 39–40 页、印刷第 29–30 页。缺少剪切波速与覆盖层厚度时查场地类别所需依据，锚定 PDF 第 18 页、印刷第 8 页第 3.1.3 条及表。 | 扫描件 OCR 保留条款号、表头、分类符号与单位。大纲和按问题导航能定位相应章节。续表和跨页条款可完整回读。场地参数不足时回传所需参数、出处及仍待确定的事项。 |

- **三份资料联合取证。** 主智能体为普通房屋的木结构方案查设计工作年限、木结构抗震条文和胶合木梁支座构造出处，场地参数留空。逐项回传三份资料支撑的事实和引用，把场地类别列为证据缺口。
- **原文引用疑点。** 胶合木手册 PDF 第 19 页的抽样段落指向表 2.12，同页抽样方法表的标题编号为 2.13，PDF 第 18 页的表 2.12 是胶粘剂表。子智能体并列回传段落、表标题和各自位置，报告原文指向与表题的差异。

### 端到端通过标准

| 环节 | 通过标准 |
| --- | --- |
| 入库与发布 | 使用现有界面提交三份原件，逐份核对 MinerU 解析、实际模板、原件位置映射和发布索引。普通切块的全文与已配置的向量共用一个 Qdrant 点。选一份文档重做，验证旧修订及受影响的库级产物退出查询、新正文和文档级产物先发布、受影响的库级产物随后增量发布。写入失败、取消和重试使用可控故障用例。 |
| 同一原件重切与切块管理 | 同一原件以不同模板重切，分别打开重处理前后的引用，核对各自的 manifest、切块和锚点。编辑、启停、删除切块后同时核对阅读器、全文与向量召回、依赖编译产物和已有引用。无可核验原文的手工块不能成为原件引句。 |
| 发布恢复与切换 | 用可控故障覆盖 Qdrant 已确认但 PostgreSQL 未提交、已提交但合并任务未执行、旧合并任务晚于来源换版完成。核对未发布内容不进入查询、已发布点不被误删、待合并任务恢复推进。切换后普通上传和重试均进入新 worker，旧查询入口撤下，两类新入口读取当前发布数据。 |
| 同名上传与指定文档换版 | 同名普通上传得到独立的文档记录和原文定位。明确替换其中一份时，仅该文档进入换版流程，核对其旧索引及受影响编译产物按已确认规则退出查询。 |
| 向量模型切换 | 验证兼容模型可直接切换，不兼容模型在受影响的整库向量重建完成后统一生效。核对两类检索入口均使用相同的发布配置，并能用原有定位打开同版原件。 |
| 文档级编译失败与重试 | 用可控故障使一个已选编译模板执行失败，核对本次入库失败且正文与文档级产物均未发布。重试成功后核对正文和文档级产物同时可检索。 |
| 编译配置变更 | 保存新的知识编译配置后，核对后续入库任务采用新配置。选定部分已发布文档重新处理，核对仅所选文档应用新配置，并验证受影响的库级产物随后增量更新。 |
| 检索与精读 | 记录知识子智能体直连 Qdrant 的调用，覆盖精确字段、BM25、语义、混合、正则全量扫描与候选筛查、元数据过滤、多库及跨语言查询。知识树、PageIndex、图谱、Wiki、思维导图、时间线及编译陈述逐项核对生成、发布、专用工具命中和同版回读。覆盖从章节回到原页、图谱两跳逐关系引用、Wiki 按 slug 打开以及编译引句不足后回读全文。查到候选后触发换版，锚点失效时定向重查。 |
| 快速交付与工具可用性 | 对照发布快照核对模型实际可用的编译工具。分别验收全部待证事项由已核验原文引句覆盖时直接交付，以及缺少条件时在同一个 `task` 内继续调查并回读原文。 |
| 知识库搜索与检索诊断 | 从 Desktop 提交查询，核对 Agent Server 直接使用知识子智能体的 Qdrant 检索实现。相同发布快照与检索参数下核对召回和排序一致，查看命中可打开同版原文。诊断参数仅作用于当次查询，调用记录体现直接检索路径。 |
| 文档元数据维护 | 在知识库界面分别单篇和批量编辑字段。以保存后的手动字段在界面和 `search_metadata` 筛选，核对命中文档及原文定位。默认关闭自动提取时同样通过。 |
| 回传主智能体 | 检查实际 `task` 的 `ToolMessage`，逐项核对事实、数值、单位、适用条件、出处、冲突和缺口。用可控预算结束调查后，已核验事实仍能以 `partial` 回传。单次回传超预算时，优先交付影响下一步操作的完整事项，验证待取回的已核验事项和证据不足的事项各自正确列出，主智能体可再次定向委派取回已核验事项。父模型收到结构化结果，候选列表、全文、图像字节和内部工具过程留在子任务。 |
| 桌面 UI 与恢复 | 在真实 Windows Desktop 验证上传进度、原件和切块联动、主聊天同一个原生 `task` 从调用中更新到终态，以及侧栏实时显示选中子任务。运行中断线再续接原 Run，结束后重开会话恢复原条目、子任务消息和引用。浏览器自动化覆盖并行任务归属、失败、取消、事件缺失和迟到响应。 |
| 多格式引用与历史原文 | 按受支持格式从引用打开对应版本的原件或预览，核对实际可用的定位。将一份已引用文档换版，确认旧索引退出查询，历史会话中的引用仍能打开当时的原件和位置。 |
| 编译产物浏览 | 从知识库侧栏打开独立的「编译产物」入口，核对已发布产物、编译状态和来源原文。在现有文档阅读器切换「原文预览／编译产物」，核对文档级产物来自当前修订，右侧切块仍可定位原件的对应页及可用区域。 |
| Wiki 编辑与发布 | 在库级产物页面编辑 Wiki 并填写提交说明，核对发布版本、版本差异和 `wiki_query` 的命中。随后更新相关源文档，核对自动编译版本进入同一历史，并验证知识子智能体仍引用实际回读的原文。 |

人为构造的异版冲突、并发发布和写入故障使用隔离用例。真实资料、受控故障和界面回放分别记录实际证据。

### 相关性、延迟与容量

| 目标 | 记录与比较 |
| --- | --- |
| 快 | 速度是验收通过条件。简单取证和多文档调查分别设定目标，在目标运行环境和模型配置下实测后确定阈值。记录委派至首个可见状态、至首批候选、至可用证据回传和父任务恢复的 p50/p95，以及 embedding、Qdrant、证据读取、模型耗时和调用数量。区分冷启动、预热、并发和正在更新索引。 |
| 准 | 标注候选证据及实际用于父任务的事实、单位、引用、版本与适用条件。以 nDCG@k、Precision@k 和首个正确证据排名比较排序，再检查父任务用到的参数能否逐项追溯到证据，以及证据不足时是否被当成已验证事实。 |
| 全 | 记录证据 Recall@k、多问题证据覆盖、指定文档覆盖和资料冲突是否被呈现。目录类问题按实际查阅的范围逐项核对，未读完返回剩余边界。以库范围误匹配和引用无效案例作确定性回归。 |
| 上下文隔离 | 记录子任务读取的内容量、单次回传的 token 数，以及多轮委派新增的父模型输入量。验证原始命中、全文、图像和中间消息未进入父模型上下文。验证回传证据足以支撑父任务下一步，含参数缺口和冲突场景。 |
| 状态可见 | 验证开始时出现一个 `task` 条目，结束时同一条目显示对应终态。点击后由保留的子任务专用组件复用主聊天渲染并展示选中任务。验证并行任务归属、失败与取消、重连和历史恢复。真实桌面验证和浏览器 fixture 分别取证。 |

- **相关性与旧基线。** 同一题可标多个正确出处和适用条件。分别核对候选召回、定位阅读和父任务收到的事实，保留独立问题检验泛化。新实现以同一语料和标注比较全文单路、语义单路与原生双路融合。已有可比的旧实现记录时纳入对照，新流程按本节通过标准独立验收。
- **容量目标。** 用文档长度和类型分布、每份点数、向量配置、派生产物体量、过滤选择性、查询并发和写入频率估算成千上万份资料的负担，检查批处理、分页、索引及并发控制。测量延迟、吞吐和资源时使用可复用的匿名索引快照或按分布生成的测试点，记录硬件、负载和实际规模。检索相关性以代表性文档和标注题核对。
- **集成验收。** 同时核对 Qdrant 的 `TextQuery` prefetch、各路 filter、BM25 `idf`、混合与实际使用的分组查询，以及查询向量和发布 profile 兼容。确认旧搜索路由已撤下，子图对权威数据接口的访问限于发布快照、目录枚举、按定位读取和校验。检查只读查询路径、查询范围和版本过滤、按缺口补查与执行预算。

## 7. 知识编译、调查能力与完整交付

### 7.1 编译能力与产物

**已确认。** Business API 在产物存储保存完整的版本化编译内容、关系和来源映射，在 PostgreSQL 保存当前发布版本及来源文档修订与受影响记录的关系。Qdrant 保存检索记录，公共字段包括知识库、产物类型、记录角色、文档级或库级范围、记录版本、完整的来源修订集合和回读所需的定位。原文锚点绑定实际文档修订与原始切块。知识子智能体通过官方 SDK 检索，按已知且有效的定位读取完整产物或原文。 [RAGFlow 编译记录类型](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/storage.md#L29)

| 库级产物 | 完整产物与 Qdrant 索引字段 | 查询与原文回读 | 来源撤回时更新的记录 |
| --- | --- | --- | --- |
| 知识库导航树 | 完整产物含主题簇、父子关系、文档叶节点及来源修订。Qdrant 分别索引主题簇与文档叶节点的标题、摘要、向量、父节点和成员。文档贡献优先用 Tree 根摘要，缺少时用 PageIndex 汇总。 | `navigate_tree` 找主题和文档。由 `list_document_outline` 或 `navigate_structure` 打开对应文档修订的 PageIndex，再按章节锚点精读。 | 撤回旧修订叶节点，以及摘要、向量或成员统计依赖它的主题簇。 [RAGFlow 导航输入](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/consumer.go#L1558) · [导航查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/nlp/datasetnav.go#L490) |
| 知识图谱 | 完整产物保存实体、关系及逐条来源。Qdrant 索引实体名称、类型、描述和向量，以及关系起点、终点和类型。 | `graph_explore` 找实体并展开两跳，`graph_doc_outline` 读指定文档修订的图谱。每条用于结论的关系按自身来源切块核验。 | 撤回受影响的实体、关系和包含其内容的聚合记录，使用当前贡献重算。 [RAGFlow 图谱写入](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/writer.go#L555) |
| 思维导图 | 完整产物含主题节点、分支和逐节点来源。Qdrant 索引节点名称、描述、节点 ID 和父子边端点。 | `navigate_mindmap` 找节点和分支，按节点的实际来源锚点读原文。 | 撤回受影响的节点、父子关系和分支聚合，按当前贡献重算。 [RAGFlow 思维导图产物](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/mindmap/mindmap.go#L167) |
| 时间线 | 完整产物含事件、原始时间表达、可确定日期、顺序和来源。Qdrant 对事件文字建全文索引，对可确定日期建范围索引，并索引顺序关系端点。 | `search_timeline` 按事件、日期或文档查询。事件内容、日期和先后关系分别回读各自原文，保留原文时间精度。 | 撤回旧修订贡献的事件、顺序关系和依赖它的聚合记录。 [RAGFlow 时间线模板](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/templates/timeline.yaml) |
| Wiki | 完整产物含 Markdown、小节、链接、逐段来源和文档贡献映射。Qdrant 索引页面标题和正文，并按页面类型及 `slug` 精确定位。文档贡献稿供后台合并。 | `wiki_query` 查已发布页面，标题优先。打开关联页使用同一发布范围的 `slug`。事实按小节的来源修订和切块回读。 | 撤回使用旧修订合成的页面版本及其索引、摘要和相关链接投影。其他页面的链接按当前发布范围打开，用当前贡献合并重发受影响的页面。 [RAGFlow Wiki 查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/wikisearch/engine_service.go#L69) · [Wiki 贡献差异](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/wiki_contribution.go#L228) |

PageIndex、RAPTOR 单文档摘要树及已校验的编译陈述绑定文档修订。PageIndex 和 Tree 可向库级导航提供输入。跨文档搜索编译陈述时，结果仍关联实际文档修订和原文引句。来源修订撤回影响所有依赖该修订的已发布记录。库级更新按受影响记录执行，保留未受影响的发布内容。每类产物验收涵盖生成、发布、查询、原文回读及来源换版。 [RAGFlow 编译陈述索引范围](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/compiled_evidence.go#L489) · [库级来源清理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/writer.go#L1126)

### 7.2 调查能力与产品范围

| RAGFlow 能力 | OpenDesign 对应设计 |
| --- | --- |
| 聊天中的 Agentic 检索 | 参考 RAGFlow「聊天 → Thinking → Agentic」的实际取证循环、专用工具、模型和运行设置。OpenDesign 由主智能体通过 `task` 委派给一个固定的知识子智能体，使用同一套配置在 `create_agent` 中执行查询、精读和按缺口补查。 |
| Search 与 Retrieval Testing | 知识库界面调用 Agent Server 直接搜索。搜索和检索诊断共用知识子智能体的 Qdrant 检索实现，返回候选、排序和原文定位。诊断显示备选片段与阶段耗时，可重跑并对比配置，测试参数只作用于该次测试。 |
| 企业知识库证据与计算 | 知识子智能体的取证范围为已发布的企业知识库资料。`analyze_evidence` 使用受控 JavaScript 解释器对已核验的数据计算，过程和结果关联原文证据。企业库资料不足时回传缺口，公开网页补查由主智能体负责。 |

最终交付按完整能力矩阵与第 6 节的代表性场景验收，并评审容量设计。开发按依赖关系组织并在同一次重构中集成。 [RAGFlow Chat Agentic 配置](https://ragflow.io/docs/v1.0.0/chat_configuration#agentic-settings) · [Chat Agentic 执行入口](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_pipeline.go#L76) · [RAGFlow 检索测试](https://ragflow.io/docs/v1.0.0/retrieval_testing)

### 7.3 逐项设计决策

下表记录已确认的产品范围与实现规则。其余开发细节参照 RAGFlow 固定参考版本的源码，在 OpenDesign 的技术栈上实现。

| 决策 | 已确认规则 | 状态 |
| --- | --- | --- |
| 入库重构与实施目录 | 从原始文档重做后台入库流程。按第 4 节落位，Business API 知识模块负责入库与发布，固定知识子智能体负责直连检索和证据交付，Desktop 现有知识阅读器和任务侧栏负责展示。 | 已确认。 |
| 搜索工具粒度与记录范围 | 混合、BM25、语义分别注册为独立工具，三者只查原始切块，同一切块的全文和向量共用一个 Qdrant 点。编译产物由专用工具查询，两条路径均返回原文定位。 | 已确认。 |
| 正文检索去重与分组 | 默认按原始切块去重，只有任务明确需要多份资料各自的代表性命中时才按 `document_id` 分组。 | 已确认。 |
| 普通切块的向量输入 | 正文、问题、摘要三选一，默认正文。所选问题或摘要为空时保留该切块的全文索引，省略稠密向量。有内容时按文档名 10%、所选字段 90% 合成稠密向量，文档名为空时直接使用所选字段向量。 | 已确认。 |
| 已发布知识库更换向量模型 | 兼容模型可直接切换，不兼容模型须重建受影响的整库向量后统一生效。沿用已有原件、全文索引和引用位置。 | 已确认。 |
| 词法、语义、多查询与跨语言 | 按固定版本 RAGFlow 的调用路径对齐。三个 Agentic 搜索工具接收一至五条模型查询。知识库搜索与检索诊断按配置的 `cross_languages` 在检索前翻译，未配置直接查，翻译报错或为空时沿用原查询。实现通过 LangChain 和 Qdrant SDK 映射。 | 已确认。 |
| 精确定位、元数据与模式查找 | 精确定位用 Qdrant 字段过滤，元数据筛选返回文档范围。同一个 `grep_chunks` 按查询范围和已发布版本分页查全，或先经 BM25 取候选再做正则，返回实际覆盖范围。 | 已确认。 |
| 手动文档元数据 | 知识库界面支持单篇和批量编辑。手动维护的字段参与检索筛选，自动提取默认关闭。 | 已确认。 |
| 图表检索与原件回读 | 对原始切块按媒体类型筛选并用文字检索，命中后按版本化锚点回读原图和原表。额外视觉描述默认关闭，可按库在知识库设置中开启。 | 已确认。 |
| 知识库导航与文档大纲 | 主题可先经知识库导航定位文档。`list_document_outline` 按原文顺序浏览目录，`navigate_structure` 按问题找章节，两者共用 PageIndex，再按文档修订和原始切块锚点接入精读。 | 已确认。 |
| 知识图谱探索与原文证据 | `graph_explore` 一次找实体并沿关系展开两跳，`graph_doc_outline` 查看文档内的实体和关系。多跳结论逐条关联到实际读过的原文。 | 已确认。 |
| Wiki 查询与原文回读 | `wiki_query` 用全文检索已发布的 Wiki 页，关联页按 `slug` 打开，事实按原始文档修订和切块锚点回读。 | 已确认。 |
| Wiki 人工编辑与发布 | 参照 RAGFlow，支持编辑、填写说明并提交发布 Wiki，查看页面历史与版本差异。人工提交和自动编译版本进入同一历史，知识子智能体查询已发布的页面，事实仍回到原文核验。 | 已确认。 |
| 思维导图与时间线精读 | `navigate_mindmap` 按主题找分支，`search_timeline` 按事件和日期查询，两者按原始文档修订和切块锚点接入原文精读。 | 已确认。 |
| 编译陈述检索与已校验引句 | `search_compiled_claims` 先按原始切块锚定，再用陈述向量补召回。引用绑定到引句实际所在的文档修订、切块和范围，证据不足时回读全文。 | 已确认。 |
| Qdrant 集合与记录类型 | 索引配置兼容的记录共享集合。按知识库、记录类型、范围和已发布版本过滤。普通正文搜索只查原始切块，专用工具按对应记录类型查询编译产物。 | 已确认。 |
| 跨库查询与证据合并 | 索引配置兼容的库共用查询向量。不兼容的库在同一个 `task` 内并行分开查，保留各自候选顺序，精读后按待证事项合并已核验的证据。各库查询均使用各自的知识库范围和发布版本。 | 已确认。 |
| 编译与导航产物 | 文档级产物与正文一起发布，库级产物后台增量合并后单独发布，绑定实际来源修订及切块锚点。逐类存储、索引、查证和撤回见第 7.1 节。旧修订撤回时只撤回依赖该修订的记录。 | 已确认。 |
| 切分模板与知识编译模板 | 切分模板决定怎么切块。知识编译模板在知识库设置中独立选择，决定生成哪些文档级和库级编译产物。 | 已确认。 |
| 编译配置变更 | 保存后用于后续入库。已发布文档由用户选定范围并发起重新处理后应用新配置，库级产物随后后台增量更新。 | 已确认。 |
| 文档级编译失败 | 本次正文和文档级产物均不发布，重试成功后一起发布。 | 已确认。 |
| 合并记录的发布范围 | 合并记录绑定全部来源的原件修订与处理结果版本。任一来源撤回后，相应合并记录退出查询，正文和仍已发布的独立文档产物可继续用于查证。 | 已确认。 |
| 同版原文与失效锚点 | 命中按原件修订、处理结果版本和原始切块锚点回读同版原文。锚点失效时定向重查该事项，按新命中重新取证。 | 已确认。 |
| 多格式引用与历史原文 | 所有支持入库的格式均可从引用打开对应版本的原件或预览，并跳到实际可定位的位置。历史引用保留旧版原件和定位，旧索引按换版规则撤回。 | 已确认。 |
| 普通上传与换版 | 同名普通上传按新增处理。明确替换指定文档才触发换版，沿用已确认的旧索引和受影响编译产物撤回规则。 | 已确认。 |
| 调查计划、补查与停止 | 复杂任务按待证事项跟踪，按证据缺口补查，结束时交付已核验事实、冲突、缺口和停止原因。 | 已确认。 |
| 基于编译证据的快速交付 | 已核验的原文引句覆盖所有待证事项时直接结构化交付，证据不足时在同一次 `task` 内继续调查。 | 已确认。 |
| 速度验收 | 速度纳入验收。简单取证和多文档调查分别设定目标，实测后确定阈值。 | 已确认。 |
| 编译工具可用性 | 按本次发布快照中已有的产物类型向模型提供对应编译工具，其余资料可通过正文检索和回读取证。 | 已确认。 |
| 证据计算 | `analyze_evidence` 参照 RAGFlow 执行受控 JavaScript 计算，输入使用已核验的数据，计算过程和结果均可回到输入的原文证据。 | 已确认。 |
| 证据引用与 `task` 回传 | 运行时按同版原文登记引用。经校验的结构化结果含完成程度、停止原因、逐项事实、出处、冲突和缺口，随原生 `task` 回传。 | 已确认。 |
| 单次 `task` 回传超预算 | 优先完整交付影响主智能体下一步操作的事项，保留事实、单位、适用条件和出处。其余已核验事项用 `partial` 标明可继续取回，和证据不足的事项分别记录。 | 已确认。 |
| 知识子智能体执行配置 | 对齐 RAGFlow 聊天中的 Agentic 运行链路。每次委派最多 120 轮、500,000 token，调查 15 分钟，收尾最多 90 秒。同轮独立工具并行。模型优先采用子智能体配置，未配置时使用系统默认模型。正文检索每条查询默认返回 12 块，混合检索以 48 为候选深度并用 Qdrant RRF 融合。 | 已确认。 |
| Decision model | 知识子智能体的证据筛选模型由后台固定为 `gpt-6-luna`，思考强度 `high`，设置页无用户可选项。模型可用时启用筛选，模型不可用或调用失败时保留相应候选并继续取证。 | 已确认。 |
| 正文混合检索排序 | 默认用 Qdrant RRF 排序，独立 Rerank 仅在后台显式启用时调用。 | 已确认。 |
| 新增功能入口与知识库配置界面 | OpenDesign 前端尚无对应入口的新增功能，参照 RAGFlow 的对应界面与交互实现。涉及启用状态与配置入口的前端改动，先对照 RAGFlow 的设置界面和从控件到后台消费者的接线，再映射到 OpenDesign。 | 已确认。 |
| 编译产物的前端入口 | 库级产物在知识库侧栏增加独立入口，参照 RAGFlow Artifacts。文档级产物在现有阅读器左侧通过「原文预览／编译产物」切换查看，右侧切块与原文定位沿用现有联动。 | 已确认。 |
| 子任务 UI | 主聊天由原生 `task` 更新同一条目的调用状态。侧栏保留专用组件，复用主聊天渲染并在运行中订阅子图实时消息。断线续接原 Run，历史从 Agent Server 恢复。 | 已确认。 |
| 检索入口范围 | 交付 OpenDesign 主智能体通过 `task` 委派知识子智能体取证，以及 Desktop 知识库界面的搜索与检索诊断。对外检索和第三方兼容接口移出本次范围。 | 已确认。 |
| 取证来源与补查归属 | 知识子智能体只查询已发布的企业知识库，资料不足时交付证据缺口。公开网页补查由主智能体负责。 | 已确认。 |
| 知识库搜索与检索诊断的执行归属 | Agent Server 复用知识子智能体的 Qdrant 检索实现，直接返回查询结果。主智能体的知识委派通过原生 `task` 启动调查。 | 已确认。 |
| 知识子智能体的查询范围 | 全部已发布的企业知识库都在查询范围内。每次委派从发布快照获取资料范围，无需选择默认库或绑定知识库。 | 已确认。 |

## 官方资料

- [Deep Agents Hybrid RAG](https://docs.langchain.com/oss/python/deepagents/retrieval#hybrid-rag) · [CompiledSubAgent](https://docs.langchain.com/oss/python/deepagents/subagents#using-compiledsubagent) · [结构化交付 API](https://reference.langchain.com/python/deepagents/middleware/subagents/CompiledSubAgent)
- [LangChain Qdrant 集成](https://docs.langchain.com/oss/python/integrations/vectorstores/qdrant) · [QdrantVectorStore 官方源码](https://github.com/langchain-ai/langchain/blob/079eb808f8f4c08a44481c770062584ce10323b3/libs/partners/qdrant/langchain_qdrant/qdrant.py) · [Qdrant 的 LangChain 集成示例](https://qdrant.tech/documentation/frameworks/langchain/)
- [Qdrant 1.20 全文 BM25](https://qdrant.tech/blog/qdrant-1.20.x/) · [全文检索](https://qdrant.tech/documentation/search/text-search/full-text-search/) · [租户统计语料](https://qdrant.tech/documentation/manage-data/multitenancy/) · [原生混合和多阶段检索](https://qdrant.tech/documentation/search/hybrid-queries/)
- [Query Points](https://api.qdrant.tech/api-reference/search/query-points) · [Batch Query](https://api.qdrant.tech/api-reference/search/query-batch-points) · [Query Groups](https://api.qdrant.tech/api-reference/search/query-points-groups)
- [Qdrant 混合检索调优](https://qdrant.tech/documentation/search-tuning/how-to-tune-hybrid-search/) · [检索相关性评估](https://qdrant.tech/documentation/search-evaluation/retrieval-relevance/) · [assistant-ui 多智能体 UI](https://www.assistant-ui.com/docs/tools/multi-agent)
