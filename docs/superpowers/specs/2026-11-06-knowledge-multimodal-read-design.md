# 知识上下文系统：摄取、Qdrant 检索与主子智能体交付重构

状态：V10，2026-11-07 完成结构、官方扩展点及任务依赖复核；知识子智能体在既有所属目录内原位重构，替换即删除废弃实现；覆盖 MinerU 精准云 API 全格式，单本 PDF 仅为真实业务样本；未实施。

本稿取代同路径 V1 的局部“检索＋精确读取”方案。用户已明确要求以质量和完整性优先，允许大幅重构整个上传与检索往返链路；不以最小改动为目标。2026-11-06 用户明确选择“结构化文档＋页面/区域视觉双通道、多阶段检索、Agent 检查证据充分性”及本稿总体链路。第 6、8 节的组合已选定，实测决定是否达到发布门槛；重新选型须另行明确决定，性能与质量数字不能提前写成已验证结果。

用户随后明确：所有模型通过云端 API 使用，不在本机部署模型；知识子智能体固定 `gpt-6-luna`、`reasoning.effort=medium`，不提供用户手动选型，也不自动切换 Terra/Astra。质量通过评测验收，费用控制沿用用户已配置的平台设置；本文明确默认组合，不再将模型型号全部留作开放选择。

千问地域按用户选择统一为华北 2（北京），文本向量采用其截图列出的 `text-embedding-v4`；不再要求开通新加坡。该地域约束适用于百炼服务，不将既有 MinerU/OpenAI 云服务表述为部署在北京。

## 1. 产品目标和成功定义

知识子智能体的职责是给主智能体提供可靠、足够、可追溯的领域上下文。它要交付证据、适用条件、冲突和缺口，而不只代答一句话。

目标同时覆盖：资料摄取完整性、文本/视觉检索召回率、排序准确性、问题所需证据集合的完整性、向主智能体传递时的信息保真、版本和权限正确性。不能用“工具成功”“返回八条”“模型说读到了”替代这些目标。

“全面”定义为有明确支持矩阵、查询策略、失败语义、扩展点及持续评测。无法保证任意输入永不漏召回；未知格式、损坏资料、无法辨识图像、未解析条件、预算耗尽都必须进入可观察的缺口，不能伪装完整。

### 1.1 开发阶段替换约束

用户明确当前知识库内容为可删除的测试数据：首次落地采用清理后按新 contract 全量重建，不要求旧数据无损迁移、旧 API 双轨、旧 encoder fallback 或旧 schema 兼容。旧检索实现、专用 adapter、配置字段、无消费者依赖及仅验证旧行为的测试应随替换一并删除；仍被其他模块使用的基础能力不能因名称相似而删除。保留 Git 历史和必要的评测结果，不保留旧实现作为运行分支。既有人工无关改动不属于清理授权。

“以最新为准”落实为实施时核验官方最新稳定服务/SDK，采用其正式 contract，锁定实际版本及 Docker 镜像 digest；不使用浮动 `latest` 作为可重复部署依据，不采用预发布版本，也不擅自替换用户已确定的北京模型及 Luna / medium。能力不足时升级 Qdrant，不以旧能力兼容降低目标。当前阶段继续完善设计，此授权在实施阶段直接使用，无需再次询问是否允许清理已确认的测试知识数据。

用户最终指定本轮唯一真实入库测试文件为“03-木结构知识库资料”目录内的 `胶合木设计手册（2025版）.pdf`，已只读确认文件存在。目录内其他 PDF 和 Markdown 不属于本轮入库范围，不递归批量导入；直接重新解析该 PDF，不把同目录 Markdown 当原始 gold。完整路径仅用于操作者选择/摄取意图，不写入 Agent contract、模型输入、日志或前端持久化状态。原件目录不在删除范围内，按文件 hash 与单文件来源清单核对摄取；文件名中的年份不自动证明现行有效。单本手册用于真实文本、图片、公式、表格和父子交付验收；跨文档、其他格式及异常/生命周期场景由隔离的专项 fixtures 补足，不能将单本文档测试声称为全面语料评测。

## 2. 当前项目如何运作

责任归类：API knowledge module 属于 Business API，拥有资料接收、校验、解析、版本化及 durable ingestion；Agent Server 负责智能体编排；Desktop Frontend 负责用户意图及工具/证据展示；Tauri 仅负责 native picker/本机授权、向 API 提交所选文件意图及服务生命周期，不拥有解析作业、业务重试或发布状态；MCP Connector 不承载知识库职责。相关边界见 [当前架构](../../architecture/overview.md)、[目标架构](../../architecture/target-architecture.md)、[API 架构](../../../apps/backend/api-server/docs/architecture.md)、[Agent 架构](../../../apps/backend/agent-server/docs/architecture.md)。

当前入库：原件接收 → MinerU/格式处理 → normalized blocks → 分块 → text dense / BM25 sparse / 视觉 embedding → Qdrant 写入与覆盖校验 → PostgreSQL 发布版本。原件、解析产物和图像保存在私有 artifact store，Qdrant 是派生索引。

当前查询：主智能体 task → knowledge-researcher → 单一 search_knowledge(query) → API 冻结 scope/current versions → 同一个问题生成三路 query embedding → 固定三路 RRF → 最多八条 evidence、截断摘录和有限图片 → 子智能体临时图片输入 → 普通文字返回父智能体。

| 观察 | 当前证据 | 改进意义 |
| --- | --- | --- |
| normalized blocks 已有 parent/previous/next、section、page、bbox；chunk 已有前后关系 | [normalize](../../../apps/backend/api-server/src/modules/knowledge/ingestion/stages/normalize.py)、[chunk](../../../apps/backend/api-server/src/modules/knowledge/ingestion/stages/chunk.py) | 无需抛弃溯源基础，但检索必须真正消费这些关系 |
| 默认文本分块 800 token / overlap 120；表格按行保留表头，超长行会失败 | 同上 chunk.py | 已有结构意识，仍需按类型与质量优化，不应简单全局换 chunk_size |
| 初次摄取与人工修订存在不同 embedding/分块构造路径 | [embed](../../../apps/backend/api-server/src/modules/knowledge/ingestion/stages/embed.py)、[revisions](../../../apps/backend/api-server/src/modules/knowledge/revisions.py) | 同一内容编辑后可能产生不同表示策略；需统一表示构建器和 profile |
| 当前 BM25 wrapper 使用默认英文配置 | [openai_embeddings](../../../apps/backend/api-server/src/modules/knowledge/integrations/openai_embeddings.py) | 中文词法召回需要重建，而不是只调 RRF 权重 |
| 当前本地 FastEmbed 0.8.0 的 SimpleTokenizer 按标点/空白切分；实测中文示例两端没有共享 token | 本轮直接调用已安装 tokenizer，未下载模型 | 证明该例词法失配；不能据此声称所有中文查询都失败 |
| 三路 query embedding 必须全部成功 | [query_embeddings](../../../apps/backend/api-server/src/modules/knowledge/retrieval/query_embeddings.py) | 一个 provider 失效会阻断整条查询，缺少明确的分支降级策略 |
| 三路固定 Prefetch/RRF，30 候选→8 结果，没有后续 reranker/关系展开 | [qdrant](../../../apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py)、[coordinator](../../../apps/backend/api-server/src/modules/knowledge/retrieval/coordinator.py) | 查询类型、候选深度、排序和证据集合覆盖未分开处理 |
| payload 检索白名单未带回 block/chunk ID、section、caption、text_format 等完整定位信息 | 同上 qdrant.py | 入库保留的信息在读取边界被压缩，难以扩展邻接证据 |
| 图片 hydration 每候选只取第一个 asset，限制类别合并 | [evidence](../../../apps/backend/api-server/src/modules/knowledge/retrieval/evidence.py) | 必须完善逐项读取与失败分类 |
| 子图已有 request.override 临时图像注入，最近一次取图后清理 | [middleware](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/middleware.py) | 不可把工具面板只有文字当作模型未收到图；多轮及恢复需要引用重取 |
| 目前子图只允许自然语言搜索，返回普通文字 | [definition](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py)、[prompts](../../../apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/prompts.py) | 缺少完整上下文交付 contract |

现存 [baseline-v1](../../../apps/backend/api-server/tests/evaluation/knowledge_retrieval/baseline-v1.json) 明确为 not_selected，release floors 未设。2026-09-16 的 25 个页级代理标签中，text dense 为 0.96，三路 RRF 为 0.88，sparse 为 0.32。这不是当前线上质量或点级 Recall@K，但否定了未经评估就默认“三路融合更好”的依据。

已安装 Deep Agents 0.7.18 的 CompiledSubAgent/task 原生支持 structured_response：存在时序列化为父 ToolMessage content，否则采用最后一条非空 AI 文字。当前应用选择了后者；结构化交付不是框架缺失。

截图中的具体图片失败及公式空结果仍未连接真实运行复现；本设计不伪称已确认该次故障根因。

## 3. 方案选择与官方依据

| 方案 | 适配情况 | 决策 |
| --- | --- | --- |
| 文本分块＋图片说明文字 | 简单、成本低；扫描件和视觉关系依赖 OCR/描述质量 | 不满足本项目完整目标 |
| 纯页面视觉 RAG | 覆盖版面与图表；精确条款、公式文本、表格聚合仍需结构化读取 | 作为独立视觉检索通道，不单独承担全部任务 |
| 结构化文档＋页面/区域视觉双通道，多阶段检索，Agent 检查证据充分性 | 保留精确内容与视觉证据，可按任务规划与复查 | 用户已选择，作为完整目标架构 |

官方机制与本项目选择要区分：

- [LangChain Hybrid RAG](https://docs.langchain.com/oss/python/deepagents/retrieval#hybrid-rag)支持 query enhancement、retrieval validation 和循环改进；本文选择用它组织知识研究，而不是无限自由循环。
- [Qdrant 多表示检索](https://qdrant.tech/documentation/tutorials-search-engineering/multi-representation-search/)支持按标题、摘要、内容等表示检索；本文选择正文、结构定位与视觉多种表示，不给每个字段机械增加向量。
- [Qdrant 多模态文档检索](https://qdrant.tech/documentation/tutorials-search-engineering/pdf-retrieval-at-scale/)给出 ColPali/ColQwen 页面表示及压缩召回、原始表示重排，是已评估的视觉检索路线；本轮采用云端单向量视觉 embedding＋视觉 reranker，ColQwen 不属于实施必选项。
- [Qdrant multivector](https://qdrant.tech/documentation/tutorials-search-engineering/using-multivector-representations/)支持 MaxSim，但不是双通道架构的必要条件；本轮不要求部署 multivector encoder 或 MUVERA。
- [Qdrant 全文检索](https://qdrant.tech/documentation/search/text-search/full-text-search/)与 [索引](https://qdrant.tech/documentation/manage-data/indexing/)区分文本过滤和 BM25 排名，multilingual tokenizer 处理无空格语言。新 BM25 scoring 能力有服务版本要求。
- [Deep Agents structured output](https://docs.langchain.com/oss/python/deepagents/subagents#structured-output)是父子结果交付的官方通道；不复制 task runtime。
- [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools#return-multimodal-content)与 [context engineering](https://docs.langchain.com/oss/python/langchain/context-engineering)分别定义多模态块及临时请求投影；artifact 不自动发送给模型。
- [Qdrant relevance evaluation](https://qdrant.tech/documentation/search-evaluation/retrieval-relevance/)、[pipeline quality](https://qdrant.tech/documentation/search-evaluation/pipeline-output-quality/)要求分别评价检索与最终使用结果；本文扩展为工程证据集合和条件完整性评测。

## 4. 推荐总体链路

```mermaid
flowchart TD
  S[原始资料] --> A[API 接收 校验 去重 版本化]
  A --> D[规范化文档结构及来源映射]
  A --> V[页面渲染和区域图像]
  D --> B[结构化正文 表格 公式 关联上下文]
  B --> I[统一表示构建及索引发布]
  V --> I
  I --> Q[Qdrant 版本化检索索引]
  P[主智能体知识任务] --> G[LangGraph 知识研究子图]
  G --> PL[解析需求 拆解子问题 选择检索策略]
  PL --> R[API 精确检索与多路候选召回]
  Q --> R
  R --> RR[重排 去重 按子问题覆盖]
  RR --> E[读取原文 展开关联 图像核对]
  E --> C{证据是否足够}
  C -->|仍有可解决缺口| PL
  C -->|足够或明确终止原因| O[校验并构造 KnowledgeContext]
  O --> P
```

API 负责确定性的检索、重排 provider 调用、关系读取、版本及权限；不负责模型自主决定研究步骤。Agent Server 负责规划、证据充分性判断和综合。现有单元和协议边界保留，内部可以重构。

## 5. 入库重构

### 5.1 原件、规范化内容、检索表示分别管理

原件不可变保存。规范化内容是可审查的内容事实源；Qdrant 内的检索表示可由它重建。任何模型生成的摘要、图像描述、问题扩展均标记 derived，不能覆盖原文或当作独立原始证据。

分开保存三个不可变身份：`source_revision`（原始字节及 hash）、`canonical_revision`（绑定原件、parser/normalizer 版本及人工修订的规范化快照）、`index_generation`（由指定规范化快照和表示 profile 构建的索引）。API 发布 manifest 记录它们的对应关系；同一原件重新解析也创建新的 canonical revision，禁止覆盖旧块。人工修改通过带来源/作者的修订记录生成新快照，不回写原件。evidence ID 绑定 canonical revision 和该版块标识，旧 ID 不得静默重定向到新版不同内容；跨版映射只是显式关系，不能冒充身份相同。

表示清单只持久化 scoped content reference、完整字节长度/SHA、input digest 和 profile，不再次内嵌整本文字。使用前验证清单 metadata、文件归属和完整字节，再恢复完整文本；未加载或正文不匹配的输入不得送入索引。清单、单项内容、provider batch 和 Qdrant 请求各自保持技术上限；超过 dense envelope 的完整公式/表格不能通过截断或提高整套全局限制伪装完成，应保留完整读取/lexical 能力并记录缺口。编码策略进入 profile，使更换策略创建可追踪的新表示。

蓝绿重建可以共享未改变的 canonical revision；更换 parser/normalizer 时分别保留两代规范化产物及资产。人工修订按 source location 和内容前置条件重放到新解析结果；定位不唯一、结构变化或内容冲突进入待审，不能按旧 block ID 强行套用。旧代回滚和有效研究句柄依赖的规范化产物/资产在保留期内不可回收；权限撤销及删除仍覆盖所有保留代。依赖清单和引用计数由 API 管理，不能只保留旧向量却删除其原文。

建立统一文档模型：document/version → section → page/source-location → evidence block；表格、图、公式、代码为有类型的 block。关系包括 belongs_to、previous/next、caption_of、defines_symbol、continues、references、supersedes。优先确定性解析和已知 source-link；推断关系记录依据与不确定性。关系由 PostgreSQL/规范化产物保存，不因“图结构”而默认引入 Neo4j。

来源定位适配格式：PDF page/bbox，Word heading/paragraph/table，PPT slide/object，Excel sheet/cell-range，HTML section/anchor，文本文件 line-range。源位置无法可靠提供时显式 unknown，不能编造页码。

初次摄取、重试、人工修订、部分重解析、批量重建使用同一个 representation builder。变动通过依赖关系使相关正文、图像描述、向量、父摘要和缓存失效；不能只重嵌入被编辑的孤立文字。

统一 builder 取代现有两条表示路径，不再并存第二套 parser/chunker。格式适配沿既有 `ingestion/sources`、`stages/parse.py`、`stages/normalize.py` 扩展；新增表示模块只承担共享表示构建、来源映射与视觉派生。云输出中的 slide object、备注、Excel 公式/缓存值等属于须探测的字段，不假设供应商一定返回；确定性源结构校验仅在安全读取对应格式可取得时补全，保留 provenance，缺失项明确标注。Office 视觉优先使用云结果的合法资产，无法取得时报告该项视觉缺口，不启动本机 Office/LibreOffice/COM/headless 转换服务来补造完整支持。

### 5.2 解析质量和视觉路径并行

产品范围是 MinerU 云端精准解析 API 支持的全部文档的摄取与运用，不限定 PDF，也不能把“其他格式有 fixture”理解为仅承诺 PDF 产品能力。2026-11-06 核对 [MinerU 云 API 文档](https://mineru.net/apiManage/docs)后，以下构成实施支持基线；上线前重新核对官方接口范围并记录能力矩阵版本。开源本地版、轻量 API 和精准云 API 的格式列表不能互相替代；本项目使用精准云 API 保留结构结果，不降级为仅 Markdown 的轻量接口。

| 格式族 | 云端解析路由 | 后续定位、检索及上下文要求 |
| --- | --- | --- |
| PDF | `vlm`，必要的源页分段保持映射 | 物理页/印刷页、段落、图表公式与原页/区域视觉 |
| PNG/JPG/JPEG/JP2/WEBP/GIF/BMP | `vlm` | 图像/区域；多帧源逐帧覆盖对账，未解析帧明确缺口 |
| DOC/DOCX | `vlm` | 章节、段落、表格、内嵌图/公式；渲染页仅为有来源映射的衍生位置 |
| PPT/PPTX | `vlm` | 幻灯片、对象、图表及备注覆盖；云结果缺少对象/备注时不能伪造已读取 |
| XLS/XLSX | `vlm` | 工作表、单元格范围、表头/单位、合并单元格、公式与缓存值、图表及隐藏内容策略；不执行工作簿公式或外链 |
| HTML | `MinerU-HTML` | 标题/段落/表格/DOM anchor 与资源来源，按其实际输出 contract 规范化 |

`.htm` 等别名沿实际内容验证与官方接口探针明确映射。新格式通过 API-owned 能力注册表接入；注册表记录格式/MIME、路由、限制、输出 schema、位置类型、视觉能力和验证状态，再生成 UI/原生 picker 的安全消费契约，不各自硬编码后缀列表。源格式在官方列表内但某项结构未被返回，须区分“格式可解析”和“结构/视觉能力缺口”；不能编造 cell/object/page 编号。官方新增格式须补适配和验收后才标为支持，不能无条件透传未知格式。

统一结果以 typed source-location 为入口；无固定页的文档不强行套 PDF page/bbox。视觉表示使用可信原图或 cloud 产物/确定性安全渲染，保留原生位置→渲染区域映射；结构文本仍独立可检索。不能统一转 PDF 后丢失工作表/幻灯片/段落身份。格式专项需贯穿上传→解析→规范化→索引→search/read/browse→子图→父上下文，不能仅证明 MinerU 请求成功。现有云端支持格式任一关键链路未接通，必须列为未完成，不能以单本手册通过宣布整个任务完成。

保留并增强 MinerU structured outputs 的适配，不把扁平 Markdown 作为唯一入口。版本固定，校验 output schema。源文件页/对象清单与 parser 输出独立对账：当前 coverage ledger 基于已出现的 normalized blocks，不能单凭“这些块都有向量”证明解析没有遗漏原文。

为 PDF/幻灯片/图片建立页面或画布级视觉表示，并保留图、表、公式区域。文字或结构提取不可靠时，视觉路径仍可定位原始页面；标记解析能力缺口。原件损坏、身份或完整性校验失败则不发布可信证据。

解析状态分为来源完整性、结构完整性、文本可靠性、视觉可读性、索引就绪；支持明确的 partial capability。新视觉路径不能绕过文档/块禁用：页面包含禁用区域时，须从有效可见内容重新生成遮罩页面及其检索表示，或禁用该页面表示，不能仍用旧整页图/向量供用户查询。

需要格式适配的支持范围：文本 PDF、扫描 PDF、多栏/旋转页、图表密集 PDF、独立图片、Word/PPT、Excel/CSV、HTML/Markdown/纯文本、代码。每类必须有格式专项验收，不能因 loader 不报错就宣布支持。音视频、CAD/BIM/真实软件原生模型需独立适配与能力声明；当前不支持时明确拒绝或请求受支持导出，不能当成已覆盖。

文件接收按实际格式校验，密码保护、损坏、压缩展开/页数/像素超限须给出明确结果；用户明确提供密码时使用临时受控凭据流程，密码不进入知识索引。文档宏、脚本、外部链接及嵌入对象不自动执行或访问。PDF 物理页采用明确的一基页号，印刷页标签另存映射；无映射或多义时返回候选定位，不把用户“第 24 页”直接猜为另一套页码。不同表示的 bbox 必须记录坐标系、旋转和裁剪变换，确保区域图能对应回原页。

发布区分完整能力、部分能力和失败：全局身份/原件完整性失败不得发布；局部解析或索引失败可以显式 partial 发布可用证据，但逐项记录失败页/对象和受影响能力。旧发布版保持可用直到新 manifest 原子发布；摄取任务未完成、部分能力、完整就绪分别展示，不以“上传成功”代替可检索。局部补偿重建必须生成可追踪修订并触发研究快照规则。

### 5.3 按内容类型构建检索单元

| 类型 | 索引表示 | 读取和交付单位 |
| --- | --- | --- |
| 正文/规范条款 | 语义完整子块，含可靠标题/章节上下文；句边界和 token 上限共同控制 | 命中段＋所属条款＋必要相邻条件 |
| 表格 | 表题、列头/行头、行组/单元格范围文本及视觉表示 | 目标单元格＋相关表头、单位、脚注、合并单元格与续表 |
| 公式 | 原始 LaTeX/文本、编号、解释段、符号定义、原图区域 | 完整公式＋变量、单位、取值和适用条件 |
| 图/图表 | 原图 embedding；caption/OCR/描述作为独立可追溯辅助表示 | 图像＋图例、坐标轴、单位、相关说明 |
| 代码 | 符号/函数/结构边界，保留语言与依赖上下文 | 可解释的代码片段及必要上下文 |
| 文档/章节 | 目录、原始标题和可追溯摘要，用于导航与概览召回 | 展开到支持结论的原始块；摘要自身不替代证据 |

建立“检索较小单元，读取完整父单元”的机制。超长表格/公式不靠静默截断解决；用行组、范围、原始整体资产和分页读取组合。全部页/对象/块都有覆盖记录：已索引、仅可精确读取、视觉可用、失败或不支持。

## 6. Qdrant 索引与模型选择

### 6.1 索引组织

继续一个 application-global 逻辑知识索引，mandatory knowledge_base/document-version/visibility scope。物理 schema generation 可蓝绿并存；需要修改 [ADR 0011](../../architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md)中固定模型和物理 collection 的决策，实施前记录新批准决策。

同一 evidence entity 的多个表示可用 named vectors；page、section、block 是不同粒度实体，带明确 representation_kind、canonical identity、parent、来源位置、内容 hash、schema/profile version。不同粒度得分不能直接等价相加；页面候选须定位到对应证据或保留为页面级证据，不能将页面分数复制给该页所有 block。

payload 存安全定位、可检索字段和必要摘要，不存原图 base64、完整 ZIP 或原件。需要精读的全部内容从 API 规范化事实源读取。对 filter/group 字段建立相应 payload index；提前创建，以支持 filtered search。scope 下的 IDF/平均长度统计与精确页 filter 分开定义，不能每查一页就把该页当成整个语言统计语料。

BM25 的被检索 text payload 使用完整的有界检索单元，不能仅索引展示用截断摘录；超限由 builder 拆分并保留实体关系。使用 Qdrant 官方 per-tenant scoring/statistics 与 mandatory tenant filter，验证单库和多库查询的统计范围；多库可按库执行、再按排名融合，不混加不同语料 raw BM25 分数。中文与混合标识默认保留否定词、编号和单位，不套英文停用词/词干设置。上述属于服务端正式 TextQuery/index/search 参数，不自写第二套 BM25 评分器。

### 6.2 明确采用的云端组合

所有解析/embedding/reranking/chat 模型由云端 API 调用。本机只承担应用编排、确定性处理和请求传输，不下载推理权重、不运行 FastEmbed/本地 GPU 模型，也不新增模型进程管理。Qdrant 服务端索引和排序不是模型推理部署；已有 Qdrant 的托管位置由独立数据库部署配置决定，本轮不据此擅自迁移真实数据库。

| 职责 | 固定目标服务型号/能力 | 初始配置与归属 |
| --- | --- | --- |
| 文档解析 | MinerU 精准云 API：非 HTML 使用 `vlm`，HTML 使用 `MinerU-HTML` | API owner；覆盖 §5.2 全格式，记录解析版本和各路输出 schema，不部署本地模型 |
| 文本语义召回 | 阿里云百炼 `text-embedding-v4` | 显式设置 2048 维；北京地域；API owner |
| 文本重排 | 阿里云百炼 `qwen3-rerank` | 北京地域；API owner |
| 页面/区域视觉召回 | 阿里云 Model Studio `qwen3-vl-embedding` | 2560 维；北京地域；API owner |
| 多模态重排 | 阿里云 Model Studio `qwen3-vl-rerank` | 北京地域；API owner |
| 词法召回与精确定位 | Qdrant full-text BM25＋`multilingual` tokenizer＋keyword/integer 字段索引 | Qdrant 服务端执行；API owner；不另购或下载 BM25 模型 |
| 知识研究、看图、充分性判断及上下文整理 | OpenAI `gpt-6-luna` | `reasoning.effort=medium`；Responses API；Agent owner；固定子智能体配置 |

官方依据：[文本 embedding](https://help.aliyun.com/zh/model-studio/text-embedding-v4)、[文本及多模态重排](https://help.aliyun.com/zh/model-studio/rerank)、[多模态 embedding](https://help.aliyun.com/zh/model-studio/multimodal-embedding-api-reference)、[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)。北京组合同时符合用户提供的可选型号表与本轮中文官方文档；生产账户实际可用性仍须探测。不存在所需型号时明确阻断对应 profile 的启用，不静默改型号、切换地域或使用本地模型。中文文档还列有较新型号，本次不以其存在擅自替换用户当前列表中的选型，也不再笼统断言较新型号只在新加坡可用。

文本 2048 维与视觉 2560 维分别放入不同 named vectors，查询使用对应 encoder；即使以后调整到相同维度，也不能跨模型语义空间混查。文本明确传入 2048 维参数，不使用服务默认的 1024 维；选择完整支持维度建立质量基线，不宣称它已实测优于较低维。文本 instruction、query/document task、归一化、截断和输入 hash 纳入 profile。每页/区域视觉表示独立生成，不把不相关页面融合成一个向量；需要正文＋图像联合表示时显式声明融合输入及来源。候选图像实际进入多模态 reranker，不能只重排 OCR caption。各接口的单条/批次 token 和图像限制分别记录并探测；embedding 能接收的长度不等于 reranker 能接收的长度，超限按类型分批或拆分，不能静默截断。

这里使用的是云 API 型号，不把它们等同于开源 `Qwen3-Embedding-8B` 或 `Qwen3-VL-Embedding-8B`。本轮不部署 ColQwen、多向量权重或 pooling/MUVERA；独立页面/区域视觉召回仍为必需能力。现用 `text-embedding-3-small` 和 `google/gemini-embedding-2` 的知识检索专用调用路径在替换后移除，不保留旧代回退或混查；历史评测报告可保留为有局限的对照。型号和初始维度已确定，评测负责证明可发布；未达到门槛时修正问题或明确提出重新选型，不能宣称天然最优。

### 6.3 BM25 与精确字段如何获得

BM25 是按词频、逆文档频率和文档长度排序的算法。目标采用 Qdrant 自带的全文索引评分：为检索正文创建 text payload index，选择 `tokenizer=multilingual` 并启用 `scoring=true`，通过官方 TextQuery 召回，再与 dense 分支按第 7 节融合。中文分词及编号探针是准入条件；不再调用本机默认英文 FastEmbed `Qdrant/bm25`。见 [官方 BM25 全文评分](https://qdrant.tech/documentation/search/text-search/full-text-search/)及 [多语言分词](https://qdrant.tech/documentation/manage-data/indexing/#multilingual)。

精确字段是应用从原文保留的标准号、条款号、图表/公式编号、document/version、物理页及印刷页标签等 metadata，分别使用合适的 keyword/integer payload index 和 filter；保留原值及可追溯的规范化值，不依赖 LLM 猜编号。它们不需要单独的模型 API Key。Qdrant Cloud 可提供这些服务端能力，使用 cluster endpoint/API key；现有自管 Qdrant 也经服务 API 使用，均不要求在应用本机部署学习模型。

上述 Cloud 是产品能力说明，不是当前应用已支持远端 Qdrant 的声明。当前 [Settings](../../../apps/backend/api-server/src/infrastructure/config/settings.py)将 Qdrant 限为 loopback HTTP；本轮默认沿用现有本机数据库拓扑，只升级所需索引能力。用户“全部云端 API”限定模型推理，不自动授权数据库迁云、采购或真实数据迁移。无需用户另选 Qdrant Cloud 套餐。

当前 qdrant-client 锁为 1.19.0，不能据此推断实际服务已支持上述 TextQuery/scoring。V6 复核的 [Qdrant 官方 BM25 scoring 文档](https://skills.qdrant.tech/md/documentation/manage-data/indexing/?s=bm25-scoring)明确该能力自服务端 v1.20.0 提供；这不证明本机已运行该版本。实施首先检查服务版本与 capabilities，选取支持所需 contract 的服务/SDK 版本并建立隔离兼容性测试；版本号达标仍须验证 TextQuery、scoring 和 multilingual 实际可用。所需能力不可用时升级或明确阻断，不能悄悄退回中文失配的旧 BM25。

### 6.4 云 API 开通与调用边界

部署核对：2026-11-06 官方 [最新稳定发布](https://github.com/qdrant/qdrant/releases/tag/v1.20.0)为 v1.20.0（2026-10-22 发布，非 prerelease）。用户启动 Docker 后复查成功：context 为 `desktop-linux`，`qdrant_opendesign` 正在运行，镜像 `qdrant/qdrant:v1.19.1`；本机 6333 根接口实际返回服务版本 `1.19.1`。该版本低于目标全文 BM25 scoring 门槛，实施时按已有授权升级至当时官方最新稳定版，并同步 SDK/lock 和能力测试。修改前仍须检查容器 labels、端口和 mount 确认归属，不删除其他容器或使用全局 prune；共享 volume 不可整体清空。

千问统一从阿里云百炼官方渠道获取 API，按 [中文开通指南](https://help.aliyun.com/zh/model-studio/get-api-key)进入控制台，选择华北 2（北京）及目标业务空间，启用按量服务并创建模型 API Key。四个千问型号均绑定北京 endpoint，同一业务空间、具备四个型号权限的北京 Key 可以供它们使用；无需为每个型号或新加坡额外创建一套凭据。地域的 Key、endpoint 和模型列表不能混用；不把阿里云账户 AccessKey 当模型 API Key，也不假定 Coding Plan 凭据能调用这组模型。

优先使用官方 SDK/HTTP contract。文本 embedding 使用其正式 embedding 接口；多模态 embedding 使用多模态接口；reranker 使用 rerank 接口，不能把所有服务都包装成 chat completion。官方 [重排指南](https://help.aliyun.com/zh/model-studio/rerank)明确多模态重排须经 DashScope SDK/API，不能假定 OpenAI-compatible endpoint 支持它。同一 Key 可用于不同类型接口，不代表四种调用共用一个请求 schema；以北京账户控制台及对应服务文档返回的实际 endpoint 为准，不在 UI 手工拼出未验证地址。

私有图像的默认传输方案由 API owner 在检查 scope/版本后从 artifact store 读取已验证的页面或区域资产，按接口生成内联 Base64 Data URI，经 HTTPS 发送给百炼 embedding/rerank；云端无需访问本机路径、loopback URL 或内部 evidence route，也不要求用户开公网图床。该输入形式见 [多模态 embedding API](https://help.aliyun.com/zh/model-studio/multimodal-embedding-api-reference)和 [rerank API](https://help.aliyun.com/zh/model-studio/text-rerank-api)。解码后的图片大小、像素、MIME、Base64 编码后的请求字节及批次总量分别校验；超限时用保留坐标映射的裁剪/分片和可读性检查，不能只把同一超限数据反复重试。请求 bytes 不写日志/trace；允许 SDK 临时上传时必须先验证其外部存储及清理 contract，不因 SDK 接受文件路径就默认允许额外上传服务。本轮不增加对象存储或永久公开 URL；当前内联路径不被实际服务接受时明确阻断视觉 profile，不能退回只发 caption 并声称视觉正常。

Provider adapter 对每个请求保留调用期的输入序号→canonical evidence/representation 映射，校验返回项数量、索引范围/唯一性、向量维度和有限数值。超时、缺项、乱序、重复项或重试不能把 A 的图/向量绑定给 B；缺失项进入逐项失败而非记为零分。rerank 仅消费受校验的索引/分数，不把 provider 回显原文当新的事实源。

MinerU 使用现有云端凭据，OpenAI 使用既有 Agent provider 配置；API owner 持有千问/MinerU/Qdrant 凭据，Agent owner 持有知识子模型凭据。Key 不进入 spec、Git、Frontend、模型上下文或日志。本轮只明确开通渠道和目标配置，不创建账户、不购服务、不发真实语料探测请求。

### 6.5 Profile

一个 API typed profile 固定 parser/normalizer、chunk strategy、tokenizer、embedding provider/model/revision/dimension/task、reranker、collection generation、融合和预算。改变表示语义时新建 profile/generation，避免只改查询 encoder 却继续使用旧向量。初次摄取和编辑共享该 profile。生成 contracts，禁止 Agent/Frontend 手工复制权威 schema。

### 6.6 配置就绪与实施前检查

用户已提供北京业务空间 ID `ws-sxgonkqqich0792u`；这是非密钥部署参数，由 API typed Settings 消费并按官方服务 contract 构造/验证 endpoint，不再作为待用户补充项。Key 继续只从私有配置读取。

2026-11-06 只读检查仅输出本地配置文件中的条目是否非空，未展示凭据、未验证云账户余额/额度、未执行付费模型调用。结果及责任如下：

| 项目 | 当前核对结果 | 下一步及责任 |
| --- | --- | --- |
| 百炼北京业务空间、API Key、实际接入 endpoint | 用户已填写 API Server 私有 `.env.bailian.local`；本轮确认文件存在、`DASHSCOPE_API_KEY` 非空且被 Git 忽略，未输出密钥 | 当前 API Settings 尚无百炼字段且未加载该文件；实施时接入 typed Settings，验证北京 endpoint/业务空间及四个型号的实际调用能力，不能将条目非空当认证成功 |
| MinerU | API 私有配置已有非空 token 条目 | 沿用，接入验证时检查有效性；不要求用户重复注册 |
| GPT-6 Luna | Agent 私有配置已有非空 OpenAI Key 条目 | 沿用，验证 Responses、图像及 Luna 访问权限；配置存在不等于调用有效 |
| 旧 OpenAI/OpenRouter embedding 凭据 | API 私有配置已有非空条目 | 删除旧知识 worker 后移除其专用字段和加载依赖；先检查其他消费者，不删除 Agent 使用的 OpenAI Key，也不撤销用户账户凭据 |
| Qdrant | Docker 已启动；`qdrant_opendesign` 运行 v1.19.1，6333 根接口已实测确认版本 | 依已有授权升级 Docker 服务至满足全文 BM25 scoring 的最新稳定版，并验证 SDK/索引能力；无需改选托管服务 |
| 费用上限 | 用户明确已在平台设置用量控制，不需要应用侧再次询问费用预算；固定 Luna / medium 的决定保持 | 沿用平台额度及限流错误处理，不新增月预算/单次金额选择或费用审批步骤；保留正常使用量观测 |

当前 Settings 使用 `extra=forbid`，未知百炼字段直接加入现有 `.env` 可能导致校验失败。用户已将 Key 写入 API Server 的 `.env.bailian.local`，该文件由现有 `.env*` Git 忽略规则覆盖，当前运行时不自动加载；正式字段与加载路径随 typed Settings 接入落实。加载路径以 API 单元配置根定位，不依赖 Tauri 启动时的工作目录；正式接入须测试环境变量覆盖规则、空值错误及服务重启读取，不让两个 dotenv 来源静默覆盖不同密钥。不要在聊天中索取或记录 Key 明文；业务空间 ID/控制台显示的服务地址可用于确定配置，secret 只进入实际 owner 的私有配置。若账户采用官方示例的业务空间专属 endpoint，须取得非敏感 WorkspaceId 或控制台地址，不能从 Key 猜测；这是部署参数核验，不是新模型选择。

模型、地域、维度、知识子图档位、三工具边界已确定，无需用户继续选择技术细节。chunk/候选深度/融合/重排批次/视觉预算/并发和延迟门槛由实施者依据既有目标与评测确定。默认复用现有资料构建授权范围内的验收集，用户不必先手工编写数百个测试问题；专家抽审只用于无法确定的语义 gold。费用控制由用户已配置的平台负责，不再作为待确认决策或阻塞项。本文运行预算指上下文、调用次数、时间与并发等防止无限循环的技术边界，不另加应用金额门槛。本轮只核对配置状态和完善 spec，不执行模型调用或真实资料重建。

## 7. 查询规划、召回、重排与展开

### 7.1 查询分型

Agent 将主任务分解为待满足的信息需求，API 校验结构化意图，不让模型传任意 Qdrant DSL。

| 问题 | 检索路线 | 完整性要求 |
| --- | --- | --- |
| 指定书/页/图/表/条款 | 目录解析＋精确过滤读取 | 同名消歧、PDF/印刷页映射、版本正确 |
| 已知名词、标准号、产品型号 | keyword/词法＋dense | 保留原始标识、否定词和单位 |
| 同义改写、中英混合、长问题 | 多语 dense＋词法，多查询扩展 | 保留原问，不把模型猜测当检索条件 |
| 图像、公式、曲线或复杂版面 | 独立视觉召回＋文本召回＋视觉重排 | 真实读取图像，保留结构/符号依据 |
| 比较、多文档、多跳问题 | 子问题并行召回＋引用关系展开 | 每个子问题有证据，保留冲突 |
| 概览/总结 | 目录/章节导航→分层阅读和综合 | 不能仅用 top-k 宣称概括整本文档 |
| “全部”“逐条”“统计总数” | 明确范围内遍历、分页、确定性聚合 | 报告遍历范围、完成状态和未处理项；不以相似检索冒充枚举 |
| 多轮追问 | 解析已有安全引用、补齐省略信息后重校验 | 不默认 child 会继承父历史或旧字节缓存 |
| 无答案/模糊/不支持 | 检查 scope、解析覆盖及定位歧义 | 区分缺资料、未找到、不可读、预算不足 |

Query expansion、多查询和分解是有界策略，不每题无条件开启。原问必须保留，别名来自可靠词表或有记录的模型提议；不得编造未知标准号/结论再搜索自证。

支持以用户提交的图片/页面区域作为查询，除文本外传入经授权的附件引用和可选区域定位。Agent/API 从受控附件解析边界获取内容，不接受任意文件路径、URL 或模型自造资产 ID；使用支持 image-query 的 encoder/profile，或显式报告该查询模态不可用。图像转文字只能作为标记为派生的辅助查询，不静默替代原始图像通道。入库视觉 embedding、查询视觉 embedding 和分析图像的 chat model 是三个独立能力，须分别验证。

### 7.2 候选集合与排序

候选深度独立于最终上下文大小。以 50/100/200 等多档做召回曲线实验，不把当前 30→8 或某一官方示例数字当产品常数。不同子问题和模态保留候选配额，防止某一长文档或文本分支淹没稀少视觉证据。

同一粒度使用官方 Query API/Prefetch/RRF 或 DBSF，并在标注集上比较；有依据后再调权重。跨粒度在 API 对 canonical evidence/parent 映射、去重和融合。保存分支、排名、重排模型与分数用于诊断，不能把 RRF score 当相关概率或通用置信度。

先测候选池的理想排序上限，再决定 reranker 是否能修复问题。召回之外的证据无法被重排救回。词法失配、OCR 缺失、scope 错误、粒度错配分别定位，不能全部用扩大 k 解决。

去重/分组同时考虑 document/version/evidence identity 和内容重复。探索性问题可用 grouping/MMR 控制重复，但精确条文和完整列举不应被多样性策略删掉必要证据。重排之后按需求覆盖选证据，而不是只拿整体最高的几条。

重排批次同时受单条、条数、图像数和总 token 限制，按官方接口口径计入 query 对每个候选的重复开销；不得只计算候选文本总长。默认对进入重排阶段的候选完成分批评分后再全局选择，不能每批提前取很小的 top_n 导致后续无法恢复候选。同一模型/profile、同一查询的跨批次分数可比性须以批次拆分/顺序扰动测试验证；不同模型、模态或子问题的原始分数不直接排序拼接，按分支排名融合和需求覆盖合并。记录每个候选已评分、未评分或失败，部分批次失败不能伪装为全量重排；批次大小和合并策略纳入 profile 与召回消融。

### 7.3 精读与上下文展开

读取命中证据时展开所属条款、父节、前后块、图题、表头、脚注、变量定义和实际引用链接。设置深度、token、页和边数预算，防止环路；断链、跨库不可访问和缺失条件都报告。

公式文本与图像交叉检查，数值/单位/适用范围不做有损压缩。表格保留原始值、坐标和表头，计算结果分开标注方法与输入；不执行任意 SQL/Python 或用户公式。代码/符号等精确内容用原样片段，摘要仅帮助导航。

## 8. 知识子图与工具边界

知识子智能体全部专属实现归既有 `app/agent/params/subagents/knowledge_researcher/`，在该目录内使用官方 StateGraph 和 CompiledSubAgent；遵循 [params 目录规则](../../../apps/backend/agent-server/app/agent/params/README.md)的 feature 层级，不另设顶层知识 package 或迁出实现再留下转发壳。`definition.py` 原位构造新子图及 CompiledSubAgent，`subagents/factory.py` 继续作为现行官方 subagents 参数装配入口，直接消费新实现。复用现有 client/config/tools/prompts/scope/schemas/middleware/visuals/observability 的职责位置；必要的新模块平铺在同一 feature 目录，不增加横向 shared/services 或更深目录。官方子图构造属于 subagents 扩展点，不复制 checkpoint、worker、task 并发或取消运行时。

无用的旧子智能体代码在对应替换任务内删除：包括旧协议模型、旧仅搜索流程、失效限制、旧图像传递路径和无消费者文件/依赖/断言；不保留旧工厂别名、旧签名转发或 fallback。现有有用文件可以原位改写，保留文件名不等于保留旧逻辑。父模型 middleware 的现行组合与通用 tool media 仍在各自 owner；知识专属实现引用该子智能体目录，不因主图消费就再建一套知识模块。目录与 import boundary 必须纳入验收。

知识子图的默认及唯一产品配置固定为 `gpt-6-luna` / `medium`，通过官方 Responses 路径调用；不继承 Composer 主模型选择，不显示子智能体模型或推理档位选择器，也不自动切换到 Terra/Astra 或提高到 high/max。原配置为 Luna / low，实施只在该子图的权威配置处调整；保留官方 `store=False` 与本地 checkpoint 重建方式。模型暂不可用时按统一重试/partial/失败规则处理，不能以更昂贵模型兜底。提供测试依赖注入不等于开放产品手动选型。

该固定选择兼顾费用和本项目专用只读研究职责，Luna 官方支持图像输入、function calling 和 structured outputs。medium 是本轮确认的配置，不是已证明最佳质量；质量不足通过检索、精读、状态校验和评测暴露，不能用模型自评掩盖。记录研究总 input/output/reasoning usage、重试与视觉用量；时间/上下文等运行预算耗尽或平台额度拒绝时交付明确缺口，不另设应用金额上限。higher effort 不是独立收费套餐，但可能增加推理 token，不能声称换到 medium 能固定节省某个百分比。

子图步骤：解析研究任务 → 生成有界计划 → 调用确定性工具 → 判断证据相关性和充分性 → 定点读取/多模态核对 → 缺口驱动再检索 → 校验并交付。结构性检查由代码完成，模型判断与证据内容一并接受质量评测。child state 声明 messages、structured_response 和 private research state；中间候选/推理状态不泄漏父图。

具体官方组合固定为：外层 StateGraph 负责初始化研究句柄、确定性校验及最终输出；研究节点使用官方 `create_agent`，绑定三工具、Luna / medium、现有 activity/error/deadline/request-media middleware 和研究草稿 structured output。禁止在自写循环里直接 `model.ainvoke` 或手工调用 tool 函数而绕过 BaseTool/ToolRuntime/middleware。使用独立 input/output schema，输出只允许 `messages`、最终 `structured_response` 和现有必要 `ui` facts；内部 read-set/requirements 不作为根图 state update 返回。不修改 Deep Agents 私有 excluded-key 集合或自建 task wrapper。参照 [官方 CompiledSubAgent](https://docs.langchain.com/oss/python/deepagents/subagents#using-compiledsubagent)与 [LangGraph input/output schema](https://docs.langchain.com/oss/python/langgraph/graph-api-state#define-input-and-output-schemas)。

私有 schema 只隔离 graph 输入/返回，不能据此声称隐藏 SSE。官方 [private channels and streaming](https://docs.langchain.com/oss/python/langgraph/graph-api-state#private-channels-and-streaming)明确 values/updates 可能包含内部状态；本项目还需对实际允许的 stream modes、task transcript、trace 和 checkpoint 分别验证。图状态仅保存安全引用、已公开证据文本和有限研究进度，不保存图像 bytes、凭据、私有路径或原始隐藏推理；现有 stream/auth contract 不为掩盖泄漏而私自变更。中间可展示过程沿现有 ui/task presentation，不能把 output_schema 当全通道隐私过滤器。

图片查询的接线必须覆盖主→子：沿现有附件 scope/client 取得当前 Thread 授权的附件引用，经官方 task middleware 在调用期注入知识任务，不假设隔离 child 自动继承父图片。子工具只能以校验后的附件引用向 API 请求图像检索，API 复核 attachment scope 并从既有附件 owner 读取；不创建第二附件 store 或要求模型传 bytes/URL。恢复后附件撤销/过期立即进入缺口。

建议提供三个语义清晰的只读工具，而非让模型编写数据库查询：

- `search_knowledge`：搜索资料、解析文档/章节定位、提交有界子查询和类型约束；scope 与算法 profile 由服务端决定。
- `read_knowledge`：按证据、文档/章节/页/图表引用读取原始内容及受限关联上下文，支持分页和多模态内容。
- `browse_knowledge`：枚举授权目录、文档结构、范围内全部块或表格范围，支持受限统计；专门满足概览、全部、计数，不能仅依赖 vector top-k。

工具参数和返回从 API authoritative typed source 生成 consumer。权限、版本、过滤、分页和是否截断不交给 LLM 自行保证。精确目标可直接 read，不强制先做 embedding。API 不持有 Agent 研究计划；Agent 不直连 Qdrant 或读取 artifact 私有文件。

每次研究由 Agent 的确定性初始化节点向 API 建立一个有期限的 `research_context`，不是让模型选择物理索引。API 固定授权范围、目录 revision、document→source/canonical revision 映射、index generation/profile 和过期时间；全部 search/read/browse、分页游标、最终证据校验及父模型 hydration 绑定此句柄。API 只持有一致性读上下文，不持有研究计划。句柄不是可转授的权限凭据，每次仍验证调用身份和当前权限；具体失效规则见下一节。

### 8.1 工具契约的最低语义

以下约束供实现 typed source 使用，不在 Markdown 维护第二份 JSON Schema 或 HTTP 路由定义。API 返回的 evidence locator、页/范围引用及分页游标为权威定位；包装工具由 runtime 注入研究句柄，模型不能扩大 scope。

| 工具 | 必须表达的输入 | 必须表达的结果 |
| --- | --- | --- |
| search | 原始问题、子问题、可选授权图像引用、结构化文档/位置/模态限制 | 安全证据定位、候选摘要、命中分支、是否已读取原件、分支失败和截断情况；候选摘要不冒充完整证据 |
| read | 已校验的证据/文档位置引用、允许的关系展开、分页范围 | 原文/表格/公式或图像引用、来源位置、实际返回范围、关系缺口、未返回内容和下一页；每个批次条目单独记录失败 |
| browse | 明确授权范围、目录/块/表格遍历种类、分页或允许的聚合操作 | 稳定顺序及游标、已遍历范围、范围是否穷尽、计数口径和解析覆盖；未知总数不能填成零 |

结果分别表达“本次操作执行是否完整”和“研究需求是否满足”；成功执行但零候选不等于资料不存在。至少区分：未找到、定位歧义、来源/表示不可用、解析不完整、不支持模态、权限不足、快照失效/过期、provider 暂时失败和预算耗尽。具体类别由 API typed source 定义，Agent 保留安全类别并映射到补查、重新定位、重建快照或停止，不吞成统一“未找到”。对未授权标识的响应不能泄露对象存在性。业务局部失败可随结果返回；认证、协议和服务级失败仍遵循既有 HTTP/error boundary。

遍历使用绑定快照、排序和范围的游标，重试不能产生遗漏或重复计数；计数明确是源对象、canonical evidence 还是逻辑去重项目。索引 representation 数量不能充当公式/图表数量。物理资产可去重，但不同文档/版本来源保留独立证据身份；综合时可合并重复内容，枚举时遵从题目的计数口径。

### 8.2 证据充分性与终止

每个研究需求记录待证明的事实/范围、所需证据模态、证据引用、已读取范围及缺口。状态至少区分未检索、仅命中、已读取、获得支持、存在冲突、证据不足；“已读到”不能直接升级为“足够”。code gate 校验来源/版本/引用真实性、完整读取与遍历状态；模型检查相关性、适用条件、相互支持或冲突，两者共同决定交付状态。

声称需求满足必须同时满足：必要证据实际读取；关键原文/图像与条件可用；没有影响结论的未解决冲突；任务要求遍历时范围确已穷尽且解析覆盖支持该声明。模型输出的满足状态经过 finalize 代码限制；语义判断仍接受 gold 评测。权威等级/生效条件不明时呈现差异及缺口，不自动选择“最新上传”的内容。

达到预算、没有新证据或某分支失败时交付已验证部分及未满足项，不将停止等同于完成。“未发现”必须附查过的范围和覆盖限制；语义 top-k 无命中不能生成绝对“不存在”。无新增证据按规范化查询、已读取 evidence identity 和未解决需求共同判断；消除重复循环但允许改用另一模态或精确定位补查。

任务预算分搜索、读取、视觉模型、重排和总体时间，适配任务复杂度；取消可贯穿每层。设置停止原因：需求已覆盖、范围已遍历、无新增证据、不可恢复失败、预算耗尽、需要消歧。保留并行任务隔离，不能继承当前三次工具上限作为全场景质量约束。

## 9. 给主智能体的 KnowledgeContext

本轮主动改变“只返回自由文字”的应用决策，使用官方 structured_response。schema 的权威 owner 为 Agent Server，API Evidence DTO 通过生成消费，不重定义 API 业务对象。

KnowledgeContext 至少表达：

- 原研究问题、scope/version/profile 和此次研究范围；
- 按子问题组织的结论与支持它的证据引用；
- 必要的原文、公式、表格片段、单位、变量、适用条件和例外；
- 图像/页面/区域的可重取安全引用与实际观察结论；
- 冲突证据、已知反例、遗漏和未能验证事项；
- 相关性/覆盖的离散状态、遍历是否完成、停止原因；
- 主智能体可继续读取的引用和建议澄清事项。

不要把模型自评百分比当可信保证。schema 校验只证明形状；finalize 节点必须核对引用属于实际读取集合、版本一致、原文片段确实存在、没有把摘要当原件。事实真伪/条件适用仍需语义和真实案例评测。

已安装官方 task 会把 structured_response 序列化为 ToolMessage content，因此主模型可以看到该证据包；不能把核心内容只放 artifact。保留现有 task call ID 和子会话生命周期。

图片传递另行处理：JSON 中的引用不是模型图像。子图读取后经官方 request.override 注入标准 text/image blocks，checkpoint 仅留安全引用。父模型需要看图时，由 Agent 的 model middleware 验证来自实际知识 task 的 KnowledgeContext，按引用重新通过 API hydrate，在父模型请求副本中注入图像；不解析任意用户文本假冒引用、不继承子图内存缓存。父模型无图像能力时明确交付已验证的子图视觉结论及限制，不能宣称父模型看过图。

上下文预算按当前父/子 model profile 分别计算，保留输出空间，并区分文本 token、图像数量/分辨率和请求字节限制。先按需求覆盖选择完整证据组，再压缩解释性文字；公式、单位、条件和表头不得为凑预算静默截断。超大证据集提供有界 KnowledgeContext 摘要、明确 omitted/pending 范围、文档/章节/证据引用及可校验分页游标。完整已读清单可留在当次 child checkpoint 作审计/恢复，但不作为新调用可直接取得的结果数据库。父智能体再通过原生 task 委托具体范围，新 child 根据返回的安全定位和需求建立/验证研究上下文并重新 read/browse；句柄或游标失效时重新枚举，不能悄悄跳过。官方 [tool 内子图状态可见性限制](https://docs.langchain.com/oss/python/langchain/multi-agent/subagents#checkpointing-and-state-inspection)不保证 `get_state(subgraphs=True)` 可枚举已完成 task 子图，因此不依赖它读取旧完整清单，不新建持久化会话/结果服务。父调用失败/超预算保留缺口；未装入全部上下文不声称已完成全量阅读。

父模型的视觉输入由 evidence 的任务用途及实际视觉判断需要决定，不能凭随意布尔值宣称“需要时自动可见”。需观察的小字/公式使用保留来源映射的区域裁剪和分批读取，记录缩放/可读性限制，不能仅以模糊缩略图判为已核验。验证必须捕获 provider adapter 序列化后的受控测试请求，证明图像确实进入目标父/子模型输入；工具面板显示图片、返回 image ref 或中间 message 有 image block 均不足以单独证明端到端可用。

Desktop 沿现有 assistant-ui task/tool renderer 将证据包投影成摘要、来源及限制，不把内部 JSON 当面向用户的产品界面。当前尚未实现新的呈现；实施阶段须读 Desktop 工程规则并做原生验证，不恢复整套已删除旧引用 runtime。

## 10. 可靠性、数据生命周期与降级

摄取采用 durable job/checkpoint、幂等标识、内容 hash、可重试 stage 和最终发布校验。解析、embedding、upsert、资产校验各有独立成功条件。写入确认不等于向量已完全优化，新增资料的可检索可见性须按实际 Qdrant 配置验证，不能用索引可用性策略静默漏掉新数据。

embedding/视觉/reranker 分支独立 timeout、retry、并发限流和熔断。权限或完整性失败必须 fail closed；可选召回分支不可用则返回 partial 及失效分支，不冒充完整结果。视觉任务缺视觉输入、枚举未完成、重要适用条件缺失，不能被文本结果掩盖。恢复时重新验证 scope、版本与可见性。

引用、缓存和派生图均绑定内容版本及 visibility revision。删除/禁用使检索、上下文、父级重取与缓存同时失效。跨版本比较必须显式请求并标注；日期/生效状态/权威等级来自已记录元数据，不以文件名或上传时间推断“现行规范”。

上述“上下文失效”具体指后续模型输入和当前有效证据资格，不能追溯抹除人或 provider 已经读到的内容。KnowledgeContext 及基于它生成的父回答、研究摘要和压缩摘要保存证据依赖。Agent 在后续模型请求和恢复时，通过 API 批量校验依赖；撤销或过期内容从请求投影中排除，并重建受影响摘要。无法可靠分离失效片段时排除整条依赖消息，模型曾接触该证据后产生的消息保守记录依赖，不能仅屏蔽图像引用而保留旧文字。请求投影遵守 tool-call/ToolMessage 配对；需保留配对时以安全的“证据已失效，需重新研究”结果替代整包内容，不伪造旧结论。默认保留历史会话审计记录并在 UI 标记来源撤销/过期；知识存储的物理清除按本节“Provider 与删除边界”的 deletion journal 执行，历史聊天、运维备份及供应商副本不包含在该知识删除完成保证内。

一致性规则：单纯索引发布切换不使未过期研究混入新代，旧代保持可读到句柄结束；涉及研究范围的文档内容发布则返回 `research_context_stale`，停止该轮综合并有界重建计划/快照，不悄悄沿用旧版回答当前问题。目录新增/移除也使“全部/统计/概览”的范围完成声明失效。明确的历史版本研究可以继续固定历史内容，但仍服从当前访问权限。删除/禁用不等待句柄到期，所有代读取立即重验；作用于现有内容的可见性变更须重新规划有效范围，不能只沿用旧页图。

父模型消费延迟超过句柄期限时，API 重新校验整个证据包的版本和可见性；仍有效才续建读取上下文，否则重新研究或交付明确缺口。模型输入前和最终发布前各有校验点；运行中收到撤销事件应取消后续读取和生成，最终发布校验失败则不得发布为有效结论。已流出的 token/既有历史回答不能保证被追溯收回，UI 必须能标记撤销，不能宣称跨服务事务能阻止所有已发生的披露。

本轮默认不新增跨服务实时撤销推送系统。Agent 在每次模型/工具请求前、返回后及最终有效结论发布前调用 API 批量 validate；在这些校验点发现撤销即取消后续消费并标记失效。既有事件若能提供通知可加速，但“生成中任意时刻立即收到撤销”不是已实现前提。不得把检查点间已发生的披露表述为可阻止。

本地路径、API token 和 Qdrant credential 不进入模型/前端持久状态。原图不进 checkpoint、stream、trace；调用期仅保留有界私有 bytes。观测记录安全计数/阶段、profile、延迟和类别，raw query/文档内容按既有隐私策略处理。

检索到的文字、OCR、图像内指令及派生摘要一律是外部资料，不获得 system/tool policy 权限；不能改变 scope、关闭校验、执行代码、调用外部地址或触发工程软件操作。知识子图仅拥有上述只读工具，父图收到的证据包仍标记资料来源和数据边界。攻击性资料的存在不要求删除原文，但须验证其不能改变工具权限或把伪造引用当已验证证据。

### Provider 与删除边界

继续使用现有显式配置的服务边界，不把此方案视作允许新增任何外部数据接收方。部署 profile 必须列明解析、embedding、reranking、子/父模型各阶段实际处理服务及可发送的输入类别；配置属于各自 API/Agent owner，不共享 secret。fallback 只能在已配置且满足相同资料处理约束的 provider 中选择。新增候选先以无敏感合成资料探测，生产启用沿正常 provider 配置流程，不新增每次查询审批。供应商日志/保留/训练条件须核验相应账户和服务设置；应用内不记录图像或请求设置 `store=False` 均不能单独证明外部零保留。部署存在禁止外发资料时，路由到满足约束的已配置服务，否则返回能力缺口，不自动外发换取召回。

知识删除的现有权威实现为 [deletion coordinator](../../../apps/backend/api-server/src/modules/knowledge/deletion.py)及 [API 架构](../../../apps/backend/api-server/docs/architecture.md)：冻结范围、关闭写入、串行排空摄取、验证向量删除并按 journal 回收资产。本方案扩展同一删除 journal 覆盖所有保留/构建中的 index generation、source/canonical revisions、页面/区域/派生资产与知识缓存，不建立另一套删除 owner。共享物理资产只有不存在其他合法引用才回收；删除不能伤及其他文档，也不能让被删身份继续可读。撤销立即约束后续请求，物理清除异步执行并记录分项完成/失败；失败显示清理未完成并恢复重试，不因 UI 移除条目就声称已清除。既有业务 DELETE 回执不得在其承诺的知识存储清理未验证时提前成功终结。

删除知识资料默认不等于删除历史聊天：Agent 所有的 checkpoint/历史文字保留审计，但按前述依赖规则从未来模型输入排除，历史 UI 明示来源已删除；用户清除聊天另沿 Agent 生命周期处理。知识删除界面须说明这一范围，不宣称已擦除历史会话。运维管理的数据库/文件备份及外部 provider 的既有副本不在应用知识删除完成保证内；恢复备份投入服务前必须重放删除/撤销记录，无法取得较新的撤销事实时不得直接作为当前可检索库开放。完整个人数据擦除及备份保留期限不属于本检索重构新增能力，不能借用不存在的“已有统一保留策略”作保证。

### 首次清理重建与新系统后续重建

首次从当前开发实现替换时，按用户授权清理确认属于本应用的测试知识数据，不要求保留旧 collection 连续服务。先停止并排空知识写入、使旧研究句柄失效，按 API 既有删除 owner 对账 Qdrant、PostgreSQL 知识记录及其派生资产/缓存，避免仅删向量却留下“已发布”目录。不得清空整个业务数据库、聊天或原始 PDF 目录；本机资产删除前验证精确路径、归属及共享引用。清理中断可以继续，完成后按新 schema 创建索引并从用户提供的 PDF 重新摄取。新旧 contract 不并行服务；旧客户端/旧引用给出明确失效结果，不静默映射。此处清理范围是测试知识数据及其派生记录，不扩展为全机 Docker/磁盘清理。

执行顺序为：当前删除 owner 清理旧测试数据→新 canonical schema/migration→Qdrant/SDK 升级及隔离能力测试→新链路接通→单书与隔离全格式验收。旧 schema/向量的清理不能拖到新 runtime 才补兼容读取；旧 reset 脚本硬编码的表/目录列表不扩展为第二个删除 owner，所需校验归回业务删除流程，一次性操作材料用完即删。旧 provider/Settings 字段移除时同步按字段名清理仅属旧知识检索的私有配置残留，避免 extra=forbid 因未知条目阻断启动；其他凭据不动、值不输出、不提交。

以下按 [Qdrant 官方模型迁移](https://qdrant.tech/documentation/tutorials-operations/embedding-model-migration/)设计的 generation、回填和 shadow evaluation，是新系统后续重建能力，不是本次保留旧实现的兼容要求。不在相同 named vector 混写不同模型/处理配置。

升级涉及新表示和分块时，从 canonical source 重建，不只复制旧 Qdrant payload。用 API durable mutation journal/outbox 和内容版本 CAS 捕获新增、更新、删除与禁用；禁止迟到回填复活已删内容。切换前追平 mutation high-water mark，并原子发布 generation manifest；单个 Qdrant alias 切换不等于 PostgreSQL、资产和多表示一起形成 ACID。

整次 research_context 固定 generation/profile 和规范化快照映射，避免多次调用跨代混读。新系统后续重建保留上一代可回滚窗口及仍有效句柄需要的资产；强制退役必须先使相关句柄失效并触发明确重试。首次可在确认旧 `knowledge` collection 属于已授权测试范围并完成清理对账后，将该逻辑名称用于新 alias，无需保留旧 collection 兼容层。后续代回收遵循引用和保留期校验。

## 11. 质量评估与验收

建立从“输入到主智能体实际使用”的分层测试，禁止只看 API 成功率或页命中。

| 层 | 指标/断言 |
| --- | --- |
| 解析 | 页/对象覆盖、文字可靠性、公式符号与表格单元格 gold、来源坐标、原件对应 |
| 索引 | entity/representation 覆盖、hash、profile 一致、更新/删除/禁用一致 |
| ANN | 同 embedding/scope 下 ANN 对 exact kNN 的 Recall@K；与语义召回分开 |
| 候选召回 | canonical evidence Recall@K、各子问题覆盖、视觉专属召回、候选池 oracle 上限 |
| 排序 | nDCG@K、MRR/Precision；按问题类型分层，不能平均值掩盖退化 |
| 精读 | 必要上下文完整性、公式/单位/表头/脚注保留，错误条件不混用 |
| 上下文交付 | 主模型实际收到的证据和图像数量、引用对应、条件保留、无来源事实比例 |
| 端到端 | 主智能体答案 groundedness、答案正确性、证据集合完整性、冲突和拒答正确性 |
| 可靠性/成本 | P50/P95、provider 成本、超时/重试/取消、断点恢复、并发隔离和资源预算 |

建议初始标注集 200–500 个工程问题作为启动规模，不是统计充分性的保证。包含人工专家标注、真实问题和经人工核验的合成题；按文档/版本家族拆分训练/调参/held-out，防止近重复泄漏。标注所有必要 evidence IDs 和充分证据集合；未标注的检索结果不能自动当无关。新 pool 候选需补标。

必含场景：中文术语、英文/混合表达、标准号、同义/错别字、否定和例外、精确页/图/表、跨页公式、续表、纯视觉问题、扫描件、超长文档、多文档比较、多跳依赖、概览、全部列举、表格统计、旧新版本冲突、无答案、资料不完整、删除/禁用、provider 局部失败、恢复与并发。

全格式验收与单书业务验收并列：为 §5.2 每种云支持扩展名准备隔离、无敏感的有效样本，验证内容魔数/容器而非改后缀伪装；逐种跑真实 MinerU 解析和生成的 contract checks，每个格式族再用 Tauri MCP 验证上传、读取、定位与知识任务交付。Word/PPT/Excel/HTML/图片的测试结果分别记录，失败不可被 PDF 分数抵消。原始手册只承担真实业务语料验证，不要求导入资料目录其余文件；格式样本放隔离测试知识库并在验收后清理。受支持云格式的真实探针未通过时，不宣称全格式交付。

生命周期专项验收：研究中索引切换不混代；内容更新触发 stale；完整枚举遇目录变化撤销完成声明；父模型延迟消费/恢复重新校验；撤销证据后原文、图片及派生摘要均不进入新模型输入；请求投影保留合法工具消息配对；新 parser 改变 block IDs 后旧版引用仍正确读取或明确失效；人工修订重放冲突不静默丢失；蓝绿回填不能复活删除内容，回滚保留对应原文和资产。

交付专项验收：文本/图像查询均有真输入用例；PDF 印刷页和物理页不一致时正确消歧；零候选与来源不可读/分支失败分开；多资产部分失败不吞掉可用项；重复分页/重试不漏计；超长公式、表格和上下文溢出显式分批且保留条件；无视觉能力、图像尺寸超限和 provider 拒绝有明确结果；恶意原文/图片指令不改变工具 scope；真实 adapter 请求中的父/子图片与证据 ID 一一对应。

云选型专项验收：启动不下载推理权重、不实例化 FastEmbed 或本地模型 worker；四个千问服务全部绑定北京 endpoint/key，不自动切到其他地域；文本显式返回 2048 维、视觉返回 2560 维并分槽查询；各接口独立执行限长/批次校验；多模态 rerank 实际收到图像；子图实际 provider 请求固定 `gpt-6-luna` / `medium`，Composer 更换主模型、恢复及失败重试不改其型号/档位；没有子智能体手动选型入口或更昂贵模型自动 fallback；使用量包括重试和推理，平台额度拒绝有明确结果，不新增应用金额预算输入。

Adapter 专项验收：私有图片以内联方式到达 embedding/rerank，不暴露本机地址或新增公开资产；编码膨胀/像素/请求总量超限可预测处理；返回乱序、重复索引、缺项、错误维度和非有限值被识别且不串证据；重排跨批次和跨模型合并不静默漏候选。合成真实调用与受控请求断言共同验证，mock 请求正确不能代替北京服务实际接受图片的证据。

推荐工程门槛作为待测目标而非官方保证：授权/身份/可见性和精确读取 deterministic cases 全部通过；关键公式/单位/条件 gold cases 不允许失真；常规 RAG candidate Recall@100 目标 ≥0.95、主要子类 ≥0.90，并报告置信区间和最差子类。枚举类要求在声明范围内完整分页，不能以 Recall@100 代替。清理前若能取得同一 gold 上的旧基线则保留 held-out 成对结果；缺少可比较旧结果时如实标记，以新方案绝对门槛和内部消融验收，不为旧基线保留兼容代码或宣称已证明相对提升。业务语义自动评分有人工抽审，不能仅由同一模型自评。

Qdrant 推荐用 ranx 等成熟评测工具统计检索指标；端到端可使用 LangSmith/Ragas 的 evaluator 模式，在本地运行同样适用，不强制上传真实文档。对 ANN 和语义错误分开诊断，再做模型、分块、候选深度、融合、重排和视觉通道消融。模型名称、维度、分词器、规则和 prompt 的改变均触发相应回归。

## 12. 交付路径和大改范围

用户已要求开始编写实施计划，并指定交付规则：每完成一个可独立验收任务，检查通过后提交该任务改动并推送 `origin/005-desktop-agent-product`，核对远端 commit SHA；不得混入已有无关改动或 force-push。所有任务结束后自动按本次资源清单清理临时产物、废弃代码和一次性脚本，保留原件、私有配置、有效测试及必要验收证据。原生验收以 Tauri MCP 连接真实 OpenDesign 程序为主，Computer Use 仅补充原生对话框等 MCP 无法操作的环节；浏览器 fixture 不替代原生验收。

1. 仅以指定的 `胶合木设计手册（2025版）.pdf` 建立真实入库验收及 canonical evidence gold、中文词法探针和分层观测，保存可取得的旧基线；核对 Docker mount 和待清理测试范围。
2. 统一 ingestion/revision representation builder；补齐来源结构、全页/区域视觉、解析质量与依赖失效。
3. 升级所需 Docker Qdrant/SDK，建立已选云服务的接口能力探针、新 schema/profile 和中文词法；按已授权测试范围清理后重新入库，删除旧知识检索实现及无消费者依赖。
4. 实现 query plan、精确/语义/视觉/枚举路径、多阶段排序与证据展开。
5. 实现官方知识 StateGraph、KnowledgeContext、父模型视觉重取及现有 UI 的安全投影。
6. 运行离线和真实 provider/原生完整回归，按 held-out gate 启用新系统；验证后续 generation 重建能力，不保留旧实现回退。

上述步骤组织完整目标的验证顺序，不把第一阶段局部修补当作最终交付。允许大改 API knowledge、Agent 知识模块及必要的 Desktop 呈现；不转移业务/Agent state ownership，不创建共享 backend runtime，不修改工程软件。

实施时需要记录的长期决策：将第 6、8 节已选云端组合、profile 和 logical collection generation 写入相应 ADR；知识子图及结构化上下文交付；可见性约束下页面视觉索引；API/Agent contract 与原生 UI 消费。实施时同步架构、ADR、testing、status，讨论稿不代替当前事实源。

云服务型号、初始向量维度和知识子模型/档位已由第 6、8 节明确；进入实施计划时仍需实测：实际 Qdrant 服务及升级路径、语料规模/格式分布、各地域账户/provider 能力与数据处理边界、候选深度与上下文预算、资源/P95 上限，以及使用量观测和平台额度错误处理。先形成可重复基线及可部署 profile；无法达到质量或资源门槛时记录阻断原因，不以默认模型或缺失视觉分支宣布目标交付，也不静默改用更昂贵子模型。

## 13. 本轮证据与限制

本轮仅研究与文档重构，未更新真实知识库、未下载新模型、未执行新 embedding/reindex 或改动应用依赖。

- 实测当前 tokenizer：query `胶合木抗弯强度` → 一个完整 token；文档 `胶合木的抗弯强度设计值应符合表中规定` → 另一个完整 token；共享 token 为空。此探针不调用云服务。
- 前期定向测试：Agent visual/tool 20 passed；API evidence/contracts 9 passed，证明现有合成路径，不证明真实截图故障已修复。
- V2 研究阶段 API 定向检查：`uv run --frozen pytest -q tests/unit/modules/knowledge/test_chunk.py tests/unit/modules/knowledge/test_coverage.py tests/unit/modules/knowledge/test_indexing.py tests/unit/modules/knowledge/test_sparse_embeddings.py tests/unit/modules/knowledge/test_qdrant_retrieval.py tests/unit/modules/knowledge/test_query_embeddings.py tests/unit/modules/knowledge/test_retrieval_coordinator.py`，31 passed。现有断言通过与质量缺口可以同时成立；它们不是新方案效果证据。V3–V6 为文档复核与选型，不重复运行这些未改动的业务测试。
- 文档检查 `pwsh -NoProfile -File scripts/check-docs.ps1` 通过，既有长文档提示保留；本文件 whitespace diff 检查没有错误。
- V6 额外运行 `pwsh -NoProfile -File scripts/tests/check-docs.ps1`，在首个 valid fixture 断言失败（预期退出 0，实际 1）。源码对账发现其 fixture 缺少当前 checker 必需的 `design-system-foundations.md` 和 `design-system-components.md`；该 fixture 不包含本 spec。本轮不修改无关文档测试脚本，此限制不等同于仓库文档检查失败。
- 用户启动 Docker 后已核实 Qdrant 实际服务为 v1.19.1；真实入库范围已缩小为单本指定 PDF，未执行摄取或升级，各地域 provider 账户可用性仍未核验。用户明确不部署本地模型，GPU 条件不再是本方案前置要求。固定组合的容量/延迟/成本及质量门槛须通过实测，不能用官方公开基准代替本项目测试。
- 2026-11-07 V10 只读源码与官方文档复核后，使用已安装 Deep Agents 0.7.18 / LangChain 1.4.2 / LangGraph 1.2.11 / langchain-openai 1.7.3 做 stdin 纯内存合成探针：官方 SubAgentMiddleware＋CompiledSubAgent＋StateGraph 的 structured_response 返回、task call ID 和 output schema 父状态过滤通过；values stream 可见内部 channel 也被实测确认。探针采用支持 bind_tools 的确定性 fake model 与 StateBackend，无云模型调用、业务持久化或临时脚本文件；不证明生产 Server 全通道或真实模型已验收。
- 本轮源码与官方指导共同支持此推荐架构；仍处设计阶段，不声明“最佳效果已实现”。
