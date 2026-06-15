# 知识库重构设计

日期：2026-06-15
状态：设计已确认，等待实施计划
负责人：OpenDesign

## 背景

现在的知识库模块和管理员页面带有明显的 Dlubal 专项逻辑，主要围绕手动填写本地路径、URL 列表、扫描来源、重建 Chroma 索引来运行。下一版知识库需要删除旧实现，重新做成一个主线 RAG 知识库。

这次设计参考两条线：

- LangChain 负责技术积木：文档加载器、文本分割器、嵌入模型、向量库、检索器、Hybrid RAG、Deep Agents subagent。
- RAGFlow 负责产品思路：文件作为可管理知识来源、解析任务、分块预览、检索测试、配置、日志、引用来源。

不会引入 RAGFlow 的包或服务，只借鉴它成熟的工作流和产品形态。

## 目标

- 删除并替换 `backend/app/modules/knowledge` 下面的旧知识库代码。
- 删除并替换旧管理员知识库页面逻辑，改成类似 RAGFlow 的单一知识库工作台。
- 第一阶段支持三类来源：文件、本地目录、网址。
- 第一阶段支持 PDF、URL、TXT、MD、DOCX。OCR 和扫描图片先不实现，但保留后续接入接口。
- 建立混合检索基础：SQLite 元数据 + SQLite FTS5 关键词检索 + Chroma 向量检索。
- 给后端智能体提供专门的 Knowledge Subagent，由它负责知识库检索和带引用回答。
- 边界设计要清楚，后续可以迁移到 Postgres/pgvector、Elasticsearch、OpenSearch 或 Infinity，不重写产品层。

## 非目标

- 不完整复刻 RAGFlow。
- 不做多知识库平台、团队权限、分享、文件管理平台和知识库绑定关系。
- 不做内置笔记。
- 不做整站递归爬虫。
- 第一阶段不做 OCR、表格识别、版面识别模型、知识图谱、RAPTOR、跨语言检索、rerank 模型。
- 不依赖 RAGFlow 的任何包。

## 管理端知识库工作台

管理员知识库页面改成一个主知识库工作台，产品形态参考 RAGFlow。

建议前端目录：

```text
src/features/admin/knowledge/
  KnowledgeWorkbenchPage.tsx
  api.ts
  types.ts
  components/
    SourceTabs.tsx
    FileSourcePanel.tsx
    DirectorySourcePanel.tsx
    UrlSourcePanel.tsx
    UrlDialog.tsx
    ChunkPreviewDrawer.tsx
    RetrievalTestPanel.tsx
    KnowledgeConfigPanel.tsx
    KnowledgeLogsPanel.tsx
```

主来源标签：

- `文件`：上传文件，或从本机选择文件后导入。
- `目录`：绑定本机目录，并扫描目录里的支持文件。
- `网址`：通过专门弹窗添加 URL。

工作台还需要包含：

- 文件/来源列表：显示状态、大小、更新时间、启用状态、解析进度、操作按钮。
- 分块预览抽屉：查看某个来源解析后的 chunks。
- 检索测试面板：输入问题，调整检索参数，查看命中的 chunks。
- 配置面板：管理默认分块参数和检索参数。
- 日志面板：查看解析和索引任务历史。

旧的“手动路径/URL 文本框 + 扫描来源”流程不再作为主流程。

## 来源管理

### 文件

文件有两种添加方式：

- 拖拽文件到文件面板。
- 点击 `+ 添加文件` 打开本机文件选择器。

前端运行在 Tauri 桌面壳里，所以本机文件选择应该使用 Tauri v2 dialog 能力。通过本机文件选择器拿到的是本地路径，后端应把选中的文件复制到知识库受控存储目录，再记录元数据。拖拽上传则使用浏览器文件 API，通过 multipart form-data 发给后端。两种方式最终都进入同一套 SQLite 元数据记录。

第一阶段支持的文件扩展名：

- `.pdf`
- `.txt`
- `.md`
- `.docx`

HTML、PPTX、XLSX、EPUB、图片、扫描件不作为第一阶段要求。

### 目录

点击 `+ 添加目录` 打开本机目录选择器。后端记录这个目录作为来源根目录，并扫描其中支持的文件。目录本身是一条 source 记录，每个被发现的支持文件是一条 document 记录。

目录导入需要支持：

- 手动扫描。
- 创建时可选立即解析。
- 重新扫描时根据文件大小、修改时间、内容 hash 判断文件是否变化。

### 网址

点击 `+ 添加网址` 打开专门 URL 弹窗。弹窗支持一行一个网址，每个 URL 变成一条 source 记录。

URL 导入需要做到：

- 抓取页面内容。
- 提取可读正文。
- 保存来源 URL 和抓取元数据。
- 转成 LangChain `Document`。

第一阶段不做递归网站爬取。旧的本地路径和 URL 混合文本框删除。

## 解析与入库流程

所有来源统一进入这条标准流水线：

```text
source -> parser adapter -> LangChain Document -> splitter -> chunks -> FTS5 + Chroma
```

不同来源和文件类型使用不同 parser adapter：

```text
backend/app/modules/knowledge/ingestion/parsers/
  pdf.py
  text.py
  markdown.py
  docx.py
  url.py
```

每个 parser 输出标准化文档，并带上统一 metadata：

- `source_id`
- `document_id`
- `source_type`
- `source_uri`
- `file_name`
- `page`，如果来源支持页码
- `title`，如果能提取标题
- `created_at`
- `content_hash`

分块器第一阶段使用通用、可配置的文本分块：

- `chunk_size`
- `chunk_overlap`
- `add_start_index`

RAGFlow 式父子分块第一阶段不实现，但 chunk 数据模型预留 `parent_chunk_id`，方便后续扩展。

## 存储与索引

第一阶段索引后端：

```text
SQLite metadata + SQLite FTS5 + Chroma
```

SQLite 存储：

- sources
- documents
- chunks
- parse jobs
- index jobs
- configuration
- logs

SQLite FTS5 存储可做关键词搜索的 chunk 文本。

Chroma 存储 chunk 的语义向量。

索引层暴露 adapter 边界：

```text
backend/app/modules/knowledge/indexing/
  fts.py
  vector.py
  hybrid.py
```

这样后续可以迁移到：

- Postgres + pgvector + full-text search
- Elasticsearch / OpenSearch / Infinity 这类文档检索引擎

## 检索测试

检索测试面板借鉴 RAGFlow 最有用的部分，但不复制整个平台。

输入：

- query
- 相似度阈值
- 向量相似度权重
- top K / top N
- 来源过滤

输出：

- 命中的 chunks
- 来源名称
- 页码或 URL
- 关键词分数
- 向量分数
- 综合分数
- 成本低时显示高亮文本

第一阶段评分公式：

```text
combined_score = keyword_score * (1 - vector_weight) + vector_score * vector_weight
```

默认值参考 RAGFlow 风格基线：

- 相似度阈值：`0.2`
- 向量相似度权重：`0.3`
- 关键词权重：`0.7`

第一阶段不接 rerank 模型。

## 智能体检索

知识库问答由专门的 Knowledge Subagent 处理，不让主智能体直接拼接知识库答案。

智能体流程：

```text
用户问题
-> 主智能体判断是否需要知识库
-> Knowledge Subagent
-> 查询增强
-> 混合检索
-> 证据检查
-> 带引用回答
-> 结构化结果返回主智能体
```

Knowledge Subagent 返回结构：

```text
answer
citations
chunks
confidence
missing_info
```

如果 Knowledge Subagent 已经给出带引用答案，主智能体不要大幅改写答案，只做轻量衔接或直接转交，避免答案和引用对不上。

## 后端目录结构

删除 `backend/app/modules/knowledge` 下旧文件，替换成：

```text
backend/app/modules/knowledge/
  api/
    router.py
    schemas.py
  storage/
    files.py
    repository.py
    migrations.py
  ingestion/
    jobs.py
    pipeline.py
    splitters.py
    parsers/
      pdf.py
      text.py
      markdown.py
      docx.py
      url.py
  indexing/
    fts.py
    vector.py
    hybrid.py
  retrieval/
    service.py
    citations.py
    evaluator.py
  agent/
    subagent.py
    tools.py
    prompts.py
  models.py
  settings.py
```

模块职责：

- `api`：FastAPI 管理端接口和检索测试接口。
- `storage`：原始文件持久化、SQLite repository。
- `ingestion`：解析任务、parser adapter、文档标准化、分块。
- `indexing`：FTS5、Chroma、混合分数协调。
- `retrieval`：查询检索、证据打包、引用、置信度。
- `agent`：Knowledge Subagent、工具定义、提示词。

## API 形态

第一阶段管理端 API：

```text
GET    /api/admin/knowledge/sources
POST   /api/admin/knowledge/files/upload
POST   /api/admin/knowledge/files/import-paths
POST   /api/admin/knowledge/directories
POST   /api/admin/knowledge/urls
POST   /api/admin/knowledge/sources/{source_id}/parse
POST   /api/admin/knowledge/sources/{source_id}/toggle
DELETE /api/admin/knowledge/sources/{source_id}
GET    /api/admin/knowledge/sources/{source_id}/chunks
POST   /api/admin/knowledge/retrieval-test
GET    /api/admin/knowledge/jobs
GET    /api/admin/knowledge/logs
GET    /api/admin/knowledge/config
PUT    /api/admin/knowledge/config
```

具体字段可以在实施时微调，但上面这些产品能力就是第一阶段契约。

## Tauri 桌面集成

前端应使用 Tauri 原生弹窗选择文件和目录。

实施时需要增加：

- Tauri dialog plugin。
- 对应 Tauri 权限配置。
- 文件选择器用于 `文件`。
- 目录选择器用于 `目录`。

拖拽上传仍然可以使用浏览器文件 API，并通过 multipart form-data 发送给后端。通过 Tauri 原生选择器选择的文件和目录，后端接收本地路径：文件需要复制到知识库受控存储目录；目录由后端扫描其中支持的文件。

## 错误处理

每个来源和任务都需要有用户能看懂的状态：

- `pending`
- `uploading`
- `uploaded`
- `parsing`
- `indexed`
- `failed`
- `disabled`

错误信息需要保存：

- 简短错误描述。
- 技术细节。
- 时间戳。
- 受影响的 source/job id。

UI 要能把失败行明确展示出来，同时不影响其他已可用的知识库内容。

## 测试策略

后端单元测试：

- PDF、TXT、MD、DOCX、URL parser adapter。
- chunk 生成和 metadata 保留。
- SQLite repository 和 FTS5 搜索。
- 需要时 mock Chroma adapter。
- 混合分数计算。
- 检索结果引用格式。

后端 API 测试：

- 文件上传。
- 目录注册。
- URL 创建。
- 解析任务创建。
- chunk 列表。
- 检索测试响应。
- 配置读取和保存。

前端测试：

- 来源标签渲染和切换正确。
- 文件、目录、URL 添加流程调用预期 API。
- URL 弹窗按一行一个 URL 校验输入。
- 检索测试能展示 chunk 结果。
- 配置控件能保存和回显。

智能体测试：

- Knowledge Subagent 返回结构化结果。
- 无命中时返回 `missing_info`。
- 带引用答案能保留来源引用。

## 推进顺序

实施时按薄切片推进：

1. 存储 schema 和 source API。
2. TXT、MD、PDF 的文件/URL 导入与简单解析。
3. FTS5 和 Chroma 索引。
4. 检索测试 API 和 UI 面板。
5. Knowledge Subagent 接入。
6. 目录来源和 DOCX 支持。
7. UI 打磨、日志、配置持久化。

## 参考资料

- LangChain RAG: https://docs.langchain.com/oss/python/langchain/rag
- LangChain Hybrid RAG: https://docs.langchain.com/oss/python/langchain/retrieval#hybrid-rag
- LangChain retrieval building blocks: https://docs.langchain.com/oss/python/langchain/retrieval#building-blocks
- Deep Agents subagents: https://docs.langchain.com/oss/python/deepagents/subagents
- RAGFlow Files: https://ragflow.io/docs/manage_files
- RAGFlow Configure dataset: https://ragflow.io/docs/configure_knowledge_base
- RAGFlow Retrieval Test: https://ragflow.io/docs/run_retrieval_test
- Tauri Dialog plugin: https://v2.tauri.app/plugin/dialog/
- FastAPI file uploads: https://fastapi.tiangolo.com/tutorial/request-files/
