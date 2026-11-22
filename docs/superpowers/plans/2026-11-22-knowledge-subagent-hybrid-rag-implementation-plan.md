# OpenDesign 知识库与知识子智能体重构实施计划

> 执行使用 Superpowers 的 `executing-plans`。在当前代码和分支依次完成下列任务，由同一执行者修改、验证、提交和推送。复选框用于跟踪任务完成情况。

**目标**　完成从 MinerU 解析、知识编译、Qdrant 发布，到知识子智能体取证与回传、桌面搜索与原文定位的整条链路，一次重构交付最终 Spec 的完整能力。

**架构**　Business API 写入索引、管理发布版本与权威原文。Agent Server 内固定知识子智能体通过官方 SDK 直查 Qdrant，Desktop 通过 Agent Server 执行知识库搜索与诊断，通过 Business API 管理资料和打开原件。主智能体使用 Deep Agents 原生 `task` 委派，Desktop 显示这次委派的状态并按需打开子任务。

**技术栈**　MinerU 官方 API、PostgreSQL、Qdrant 官方 Python SDK、LangChain `create_agent`、Deep Agents `CompiledSubAgent`、LangGraph、assistant-ui、React、Tauri。

**设计依据**　[最终 Spec](../specs/2026-11-18-knowledge-subagent-hybrid-rag-design.md)。下面的任务拆分按实现依赖排序，交付范围以 Spec 为准。

## 执行与版本管理

- 本次只编写计划。以下任务在开始执行后逐个进行。当前签出分支为 `005-desktop-agent-product`，上游为 `origin/005-desktop-agent-product`。执行开始及各次推送前核对当前分支和上游。全过程直接使用当前工作目录和分支，单人顺序执行。
- 每个任务开工前记录 `git status --short --branch`，标明已有修改、本次预期改动及依赖的本地文件。最终 Spec 是计划依赖，首次任务推送时将这份最终 Spec 和本计划随该任务一起提交。仓库里已有的其他草稿或修改归其原作者。
- 先写能区分旧行为和目标行为的断言并观察失败，再实现、运行专项和受影响范围的必跑检查。改动跨两个运行单元时，两边都验证。每个任务完成时清理本任务替换掉的入口、无引用实现、临时产物和过程文件，检查代码、测试、生成契约及文档的引用。Git 历史保留已发布版本，迁移链及历史引用所需资产随各自生命周期管理。
- 每个任务按清单逐文件暂存，核对 `git diff --cached --check` 和 `git diff --cached --stat`，使用任务末尾的提交说明创建一条提交。确认上游可快进后执行 `git push origin HEAD:refs/heads/005-desktop-agent-product`，再以 `git ls-remote origin refs/heads/005-desktop-agent-product` 核对远端 SHA 与 `git rev-parse HEAD`。推送和核对完成即结束该任务，再开始下一项。遇到远端更新先检视差异并正常整合，相关验证重跑后推送。暂存范围以当前任务为准。
- 优先使用临时 PostgreSQL、Qdrant 测试集合和隔离的测试资产目录验证写入、删索引及故障，不需要新分支。三份真实资料留到任务 15 使用新链路做验收。外部原件、Workspace、附件和无关业务数据在知识索引清理范围之外。
- 对照固定 RAGFlow 提交 `e2a3e29cd3e3648db74944be6b3b2a26a316ebfb` 的入口、配置、输出和失败行为。本地实现使用 OpenDesign 的技术栈和组件。代码目录以 Spec §4 为准，下面列明主文件和拟建测试。每个新增前端入口先核对 RAGFlow 的控件、提交路径、服务和实际配置消费者，再接入 OpenDesign 界面。原有上传窗口和处理进度交互沿用。
- 知识委派以全部已发布知识库为范围。检索和回读用发布状态与版本约束。OpenDesign 内知识库搜索和诊断走直接查询，企业资料以外的公开网页补查由主智能体负责。
- 任务 2–12 在各自测试接线中逐步集成新链路，提交后现有应用的入库和检索仍成对使用现有接线。任务 13 在同一提交切换 worker、发布范围、直连子图、搜索诊断和入口，删除旧运行接线。任务 14 完成任务状态与恢复，任务 15 在目标运行环境按新链路验收。过渡用的测试接线归测试目录。

## 文件与契约归属

| 路径 | 此次落位 |
| --- | --- |
| `apps/backend/api-server/src/modules/knowledge/` | `integrations/` 接 MinerU 和 Qdrant 写端，`artifacts/` 与 `representation/` 管原件、清单与定位，`ingestion/` 管流水线，`indexing/` 管索引配置与投影。发布与定位读写收口到 `generation.py`、`publication.py`、`research.py`、`reading.py` 和 `internal_routes.py`。 |
| `apps/backend/api-server/migrations/versions/`、`schema/`、`scripts/export_knowledge_openapi.py` | PostgreSQL 修订与发布的迁移，知识数据接口的权威 OpenAPI。API 测试位于 `tests/unit/modules/knowledge/`、`tests/integration/knowledge/` 和 `tests/compatibility/knowledge/`。 |
| `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/` | `retrieval/` 内官方 SDK 查询由子智能体与搜索诊断复用。`tools/` 按 Spec §4 分置八个模块。发布快照与定位读取走 `client.py`，证据与调查状态用 `state.py`、`schemas.py`、`middleware.py` 和 `finalize.py`，`definition.py` 与上层 `factory.py` 负责组装和注册。 |
| `apps/desktop/src/components/knowledge/`、`apps/desktop/src/lib/api-server/` | 同一个知识库入口管理配置、文件和产物。现有阅读器打开当前及历史原件，使用同源契约。`artifacts/` 收口库级产物、Wiki 和编译状态。 |
| `apps/desktop/src/components/MyAssistant.tsx`、`apps/desktop/src/components/chat/`、`apps/desktop/src/app/(chat)/@sidepanel/` | 复用唯一的聊天 runtime，通过现有任务条目、侧栏专用组件、消息渲染和并行路由承载子任务。E2E 在 `apps/desktop/tests/e2e/`。 |

知识数据接口由 Business API 生成，再用现有 Agent Server 生成脚本和 Desktop 生成脚本消费。检索请求和原生任务结果由 Agent Server 定义。三处代码均从各自 owner 消费契约，通过现有 HTTP 或 LangGraph SDK 通信。

| 跨任务契约 | 提供任务及消费位置 |
| --- | --- |
| 原文与切块定位 | 任务 2 提供原件修订、处理结果版本、切块、证据范围和 `sourceLinks`。任务 3–9 生成并发布引用对象，任务 11 按同一位置读证据，任务 12、14 打开对应版本。 |
| 发布范围 | 任务 2 定义发布快照和状态校验，任务 7–9 提供集合、profile、已发布成员及来源版本，任务 10–13 使用它们约束 Qdrant 的各路查询、BM25 统计与最终交付。 |
| 直接搜索 | 任务 10 提供按快照查原始切块的查询实现。任务 12 接通请求、命中响应、定位、排序及诊断耗时。任务 13 接入实际运行入口。 |
| 原生任务结果 | 任务 13 提供结构化结果与 `deferred_items` 的定位回查。任务 14 以原生任务身份消费状态、已持久消息和引用。 |

## 通用验证

| 作用域与工作目录 | 完成检查 |
| --- | --- |
| 仓库根目录 | `pwsh -NoProfile -File scripts/check-docs.ps1`，`git diff --check -- <本任务实际路径>`。代码改动按仓库规则运行 `graphify update .`，已有无关图谱改动留在提交范围之外。 |
| `apps/backend/api-server` | 本任务指定的 pytest，再运行 `uv run --frozen pytest -q`、`uv run --frozen ruff format --check src tests`、`uv run --frozen ruff check src tests`、`uv run --frozen mypy src` 和 `uv lock --check`。迁移及集成用仓库规定的临时库。契约变更执行 `uv run --frozen python scripts/export_knowledge_openapi.py --check`。 |
| `apps/backend/agent-server` | 本任务指定的 pytest，再运行 `uv run python -m pytest -q`。涉及知识数据契约时运行 `uv run python scripts/generate_knowledge_contracts.py --check`。分别记录 fixture 和 live 证据。 |
| `apps/desktop` | `pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`。知识契约变更运行 `pnpm run check:knowledge-contracts`。现有真实 Tauri 环境用于原生和恢复验收。 |

专项命令在对应 owner 目录运行。测试的前置服务、真实模型和原生 Desktop 结果分别记录。通过标准需要实际服务时，由对应任务完成真实检查，fixture 结果只证明 fixture 覆盖的契约。

## 顺序实施任务

### 1. 验证两端 SDK 与数据库能力

**落位**　Agent Server 的 `pyproject.toml`、`uv.lock`、`tests/integration/test_knowledge_native_contract.py`。Business API 的 `tests/compatibility/knowledge/test_qdrant_query_contract.py`、现有运行配置。更新适用的 `AGENTS.md`、目标架构、知识检索归属 ADR 及 `docs/development/testing.md`。

- [ ] 在临时集合构造两个库、两代发布、每库至少两种记录类型。断言 `TextQuery`、中文分词、受限 IDF corpus、各路 `prefetch` 过滤、RRF、分组和分页在实际目标 Qdrant 工作。用能改变词频的第二库证明它未影响第一库的 IDF 与命中。
- [ ] 用已安装 Deep Agents/LangChain 验证 `create_agent` 到 `CompiledSubAgent(mode="isolated")`，断言真实 `task` 产生可关联的起止事件和 JSON `ToolMessage`，并确认所选模型能否并用检索工具与原生结构化输出。根据实际兼容性确定 `ProviderStrategy` 或 `ToolStrategy`。
- [ ] 先把 Spec 已确认的 Qdrant 读写职责纳入规则和目标架构。Business API 拥有索引写入和发布，Agent Server 内知识子智能体查询实现拥有 SDK 读端，其余客户端遵循各自现有运行边界。当前架构保持描述实际接线，接管时同步更新。在 Agent Server 独立环境声明官方 SDK 并锁定。实际 Qdrant 服务验证使用 API 兼容性测试和临时集合，目标基于 1.20 能力。若需更新服务版本，完成更新并重跑，再进入索引和检索任务。
- [ ] 运行 `uv run --frozen pytest tests/compatibility/knowledge/test_qdrant_query_contract.py -q` 和 `uv run python -m pytest -q tests/integration/test_knowledge_native_contract.py`。记录所验证的版本和能力，并按通用验证提交推送 `test(knowledge): verify native query and task contracts`。

参考 [Qdrant 1.20](https://qdrant.tech/blog/qdrant-1.20.x/)、[Deep Agents CompiledSubAgent](https://docs.langchain.com/oss/python/deepagents/subagents#using-compiledsubagent)。

执行记录：Qdrant 临时服务使用与现有部署相同的 v1.20.0 镜像。原生子任务夹具验证 `ToolStrategy` 回传，真实 Luna 验证原生输出与检索工具共用，采用 `ProviderStrategy`。Business API 的现有 Windows MinerU 提交测试及修订集成测试在未修改的旧实现中复现失败，分别纳入任务 3 和后续修订、发布及切换任务处理。任务 1 的新增契约以独立探针验证，完整验收继续以重构后真实运行链路为准。

### 2. 建立原件、修订与发布数据契约

**落位**　Business API 的 `revisions.py`、`schemas.py`、`routes.py`、`artifacts/`、`representation/`、`generation.py`、`research.py`、`reading.py`、`internal_routes.py`、`migrations/versions/`。更新 Agent Server 和 Desktop 的知识生成契约。

- [ ] 在 `tests/integration/knowledge/test_revision_contract.py` 断言同名普通上传产生不同文档 ID，明确替换才新增指定文档的原件修订。同一原件重切产生不同处理结果版本，即使新旧切块 ID 相同，历史阅读仍取旧 manifest 和旧锚点。覆盖跨页、多区域 `sourceLinks`，主动取证读取已撤回锚点返回失效。
- [ ] 用 PostgreSQL 持久化文档身份、不可变原件修订、处理结果版本及各自 manifest、版本来源依赖、发布成员和快照所需字段。数据接口输出快照的集合、profile、已发布成员范围及有效期。目录分页、按定位批量回读、产物读取和发布校验各自有 typed 契约，调用方凭原件修订、处理结果版本、切块和范围取得权威内容。历史引用接口须兼容既有会话。
- [ ] 生成并核对 Business API 权威 OpenAPI 与两端消费类型。迁移在临时 PostgreSQL 验证空库及已有资料的升级，记录历史引用如何在切换前继续解析。运行 `uv run --frozen pytest tests/integration/knowledge/test_revision_contract.py -q`，提交推送 `feat(knowledge): version source assets and publication contracts`。

实现映射：数据库现有 `SourceRevision` 和 `CanonicalRevision` 分别是原件修订与处理结果版本，继续使用现有表和迁移链。新契约以 `publication-snapshots` 读取发布范围，以 `versionId` 读取指定处理结果的只读切块。新文件意图通过 Native 的 `document-intakes` 契约区分普通上传和明确替换，随任务 13 替换旧文件接线。编译产物的独立来源依赖与退役随任务 6、8 和 9 扩展。

### 3. 改接 MinerU 官方解析和定位产物

**落位**　Business API 的 `integrations/mineru.py`、`ingestion/sources/`、`ingestion/stages/parse.py`、`normalize.py`、`checkpoints.py` 与 `representation/`。

- [ ] 在 `tests/unit/modules/knowledge/test_mineru_artifact_contract.py` 参数化覆盖 PDF、Word、幻灯片、电子表格、七种图片扩展及 HTML。断言主要产物缺失或损坏为解析失败，重复恢复复用已完成的远程任务与结果包，缺个别位置字段保留真实的低精度锚点。分段 PDF 用原件页偏移回写，核对跨页原文。
- [ ] 按官方模型和请求接口分派文件及 URL，下载并校验 `full_zip_url`。非 HTML 消费 `*_content_list.json` 或 `content_list.json`，按可对齐的 `layout.json` 及媒体路径补充版面。HTML 从 `main.html` 按 DOM 顺序提取结构，核实后才把 DOM 锚点用于原件。将 Markdown、模型诊断文件及结果包保存到对应修订。
- [ ] 保存远程任务、已下载包和已规范化产物三个可恢复边界。输出统一文档条目、标识、阅读顺序、标题、表格、公式、图注、脚注、媒体和原文定位。沿用原件预览所需定位契约，消费端通过 `sourceLinks` 关联切块。
- [ ] 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_mineru_artifact_contract.py -q`，并复跑 Windows 长路径、PDF 分段及 MinerU 集成测试，提交推送 `feat(knowledge): normalize official MinerU artifacts`。

参考 [MinerU API](https://mineru.net/apiManage/docs)、[RAGFlow 解析分派](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/parser_dispatch.go#L92)。

实现映射：本地文件和 URL 导入均先固定 Business API 的原件版本，再使用 MinerU 官方批量上传解析该版本。这样返回位置对应持久化的原件字节。正文按格式读取内容列表或 `main.html`，HTML 原件锚点按内容唯一匹配核验，媒体路径以结果包和分段为准。Markdown 和其他辅助文件继续保存在原始产物中。

### 4. 实现文件族、模板分派和切分器

**落位**　Business API 的 `ingestion/chunking/`、`ingestion/stages/chunk.py`、`ingestion/stages/coverage.py`、`schemas.py`。

- [ ] 在 `tests/unit/modules/knowledge/test_chunking_templates.py` 覆盖文档兼容覆盖项、知识库兼容默认、专用回退和 General。断言 XLS/XLSX 可选 Table 或 QA，默认按已确认分派，PPT(X) 回退 Presentation，图片含 JP2 回退 Picture，HTML 兼容项按注册表，PDF/Word 正确区分 Paper 支持范围。
- [ ] 从固定版本的模板注册和格式声明实现选择及参数冻结。实现 General 512 token、零重叠、独立 Token、Laws/Book 的 hierarchy、Paper 的 group、Manual 的标题归组、Table/QA/Page/One 和 Picture。保留表头、行、脚注、图注、源锚点、父子关系和邻块顺序。索引用长度与原文可读范围分别记录。
- [ ] 新切分消费任务 3 的统一条目。暴露后台实际采用的模板版本及参数，供设置和单文档界面呈现。测试正文无标题、跨页、超长片段以及返回多区域锚点。
- [ ] 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_chunking_templates.py -q`，提交推送 `feat(knowledge): dispatch and apply document chunking templates`。

参考 [RAGFlow 格式分派](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/document/document_parser_selection.go#L111)、[内置模板](https://github.com/infiniflow/ragflow/tree/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/pipeline/template)。

实现映射：新文件任务冻结模板及参数，随处理结果保存。库设置和文档覆盖影响后续处理，切块编辑沿用已发布处理结果中的模板。派生切块以版本化产物保存正文、邻块 ID 和同版来源位置，供索引与阅读按相同版本消费。

### 5. 实现 Transformer 与手动元数据

**落位**　新增 Business API 的 `ingestion/stages/enrich.py`，修改 `schemas.py`、`routes.py`、`indexing/` 和工作流接线。

- [ ] 在 `tests/unit/modules/knowledge/test_enrichment_policy.py` 断言五项自动增强和额外视觉描述初始均关闭。覆盖只开启某一能力、个别块超时保留成功字段、全超时无结果标记阶段失败。集成测试覆盖自动提取关闭时手动单篇及批量编辑仍成功、有效字段参与筛选。
- [ ] 先处理关键词和标签，再处理问题、摘要和自动元数据。按库保存模型、提取数量、提示、标签源与字段声明，冻结本次任务实际配置。结果与原始切块关联。额外视觉描述进入文字检索字段，图片按锚点回读。手动元数据按库字段类型校验后提交，更新该文档已发布的元数据记录。
- [ ] 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_enrichment_policy.py tests/integration/knowledge -q`，覆盖手动修改与自动提取、文档换版交错。后完成的自动任务保留手工字段，元数据过滤与界面返回同一版本值。提交推送 `feat(knowledge): add optional enrichment and editable metadata`。

参考 [RAGFlow Transformer](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/extractor.go#L750)。

实现映射：内容增强随入库任务冻结，结果以同版切块标识保存到派生产物。Business API 提供库级配置和原子单篇、批量元数据编辑，手工编辑的版本独立于正文，发布后按对应正文修订读取自动字段。任务 7 和 8 消费这两份数据，发布索引时采用当前手工值与本次修订的自动值。模型调用通过现有百炼集成和官方文本、视觉生成接口。

### 6. 生成文档级编译产物和库级贡献

**落位**　新增 Business API 的 `ingestion/compilation/`、`ingestion/stages/compile.py`，修改 `artifacts/`、`schemas.py`、`ingestion/pipeline.py`。

- [ ] 在 `tests/unit/modules/knowledge/test_document_compilation.py` 按模板核对 Tree/RAPTOR 摘要、PageIndex、实体和关系、思维导图、时间线、Wiki 文档贡献及编译陈述。断言同一文本出现在不同位置时，引句按实际匹配切块和起止范围保存，无法校验的陈述只作线索。已选模板任一失败，整个修订不可发布。
- [ ] 执行独立的知识编译模板配置。完整产物、关系、逐级原文定位和来源映射写进版本化产物存储，Qdrant 消费其记录投影。图谱保留逐关系来源，时间线保留原始日期表达和精度。引句规范化空白后匹配连续文本，再映射回原文范围。
- [ ] 编译设置保存后供后续任务使用。已发布文档在用户选定范围并重新处理后应用新配置。文档级产物、正文及库级贡献稿随任务结果交给发布器，Wiki 贡献稿供后台合并。
- [ ] 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_document_compilation.py -q`，提交推送 `feat(knowledge): compile revision-bound knowledge artifacts`。

参考 [RAGFlow Compiler](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/component/knowledge_compiler/component.go#L140)、[编译记录类型](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/storage.md#L29)。

实现映射：文档级编译收据按处理结果保存全部选中产物，记录携带原件及处理版本、原始切块、定位和经核对的引句范围。RAPTOR 按相邻向量分段后生成摘要，图谱与时间线先提取节点再提取关系。按选定文档重处理时沿用已存原件并冻结当前版本设置，所有选中产物就绪后进入发布。任务 7 消费产物投影，任务 8 和 9 完成依赖撤回及库级增量发布。

### 7. 写入正式索引并处理向量模型切换

**落位**　Business API 的 `indexing/`、`integrations/qdrant.py`、`ingestion/stages/embed.py`、`ingestion/stages/indexing.py` 与发布 profile 接口。

- [ ] 在 `tests/compatibility/knowledge/test_index_projection.py` 断言原始切块正文始终进入全文索引，所选稠密向量同点写入。三选一正文默认，问题或摘要缺失时仍有词法命中且无稠密向量。测试有标题时按标题 10%、选中字段 90% 合成，空标题直接使用所选字段。
- [ ] 按索引 profile 建立可复用的兼容集合。索引记录包括原始切块、文档元数据、各类编译产物的不同类型及完整来源定位。正文使用 `search_text`，为实际过滤字段、发布版本、记录角色、精确编号和日期等建 payload 索引。向量按已发布模型配置编码，长输入的投影受模型限制，源内容完整保留。
- [ ] 分开判定集合兼容与 embedding 空间兼容。同维度、同距离但不同 embedding 空间的库即使共享集合，查询向量仍分别生成。兼容模型直接切换。不兼容模型重建受影响整库的向量，沿用已有原件、全文和引用位置，全部完成后切换发布配置。故障用例覆盖重建中、部分失败与完成，同名不同版本的模型按实际编码配置校验。
- [ ] 运行 `uv run --frozen pytest tests/compatibility/knowledge/test_index_projection.py -q` 和任务 1 的真实 Qdrant 用例，提交推送 `feat(knowledge): index full text and versioned dense vectors`。

参考 [RAGFlow Indexer](https://ragflow.io/docs/v1.0.0/configure_indexer_component)、[Qdrant 原生搜索](https://qdrant.tech/documentation/search/)。

实现映射：原始切块、文档元数据和编译记录共享兼容的物理集合，分别按类型查询。原始切块同点保存 Qdrant 全文和可选稠密向量。模型配置的兼容身份独立于集合，整库向量重建写入目标编码下的点位并记录完成回执。当前发布范围核对后才切换配置。任务 8 将这些回执接入发布快照、失败补偿和退役。

### 8. 发布文档版本、取消、重试和写入补偿

**落位**　Business API 的 `generation.py`、`publication.py`、`ingestion/pipeline.py`、`worker.py`、`checkpoints.py`、`integrations/qdrant.py`。更新已有进度接口和接线。

- [ ] 在 `tests/integration/knowledge/test_document_publication.py` 注入编译失败、部分写入、取消时退避、Qdrant 确认后数据库失败、数据库提交后进程中断和重复执行。断言新旧版本点 ID 独立，已发布点不被补偿，未发布点不可查询，文档成功后正文与文档级产物同时出现，重复通知只生效一次。
- [ ] worker 逐阶段消费解析、切分、增强、编译、索引产物。批写等待 Qdrant 确认，每批最多三次、退避可取消。每一处理结果版本产生独立点 ID，重试复用本次 ID，补偿核对本次尝试写入的点与当前发布状态。全部确认后，在同一 PostgreSQL 提交中更新发布成员、撤回受影响记录并登记待合并任务。恢复执行时续处理未完成的工作。
- [ ] 普通启动跳过活动任务和无需清理的已完成任务。明确重新处理先核验原件与结清旧任务，再撤回该文档的旧索引及相关编译记录，按来源通知库级重算。排队可停止，运行中可取消，进程中断可恢复，手动重试生成新运行并复用输入与配置仍匹配的产物。由权威任务状态驱动现有进度 UI。
- [ ] 将现有切块新增、编辑、启停和删除以及文档/库删除接到权威发布路径。测试手工切块无原文来源只作线索，停用后阅读器可见而检索不可见，相关产物失效且历史引用可打开。运行接线到任务 13 接管时替换。
- [ ] 运行 `uv run --frozen pytest tests/integration/knowledge/test_document_publication.py -q`，提交推送 `feat(knowledge): publish document revisions with retry and cancellation`。

参考 [RAGFlow 批写重试](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/chunk_index_writer.go#L71)、[部分写入补偿](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/task/pipeline_executor.go#L486)。

实现映射：写索引前登记点位，批写确认后才形成可发布回执。PostgreSQL 在同一事务校验当前元数据及模型配置、提交文档版本并登记库级变更。索引补偿按点位删除，核对当前发布点和仍在运行的写入任务。已核验引用对应的原件与定位可在删除索引后按版本只读打开。

### 9. 库级增量发布和 Wiki 编辑历史

**落位**　Business API 的 `ingestion/compilation/`、`publication.py`、`research.py`、`reading.py`、`routes.py`、`internal_routes.py`。

- [ ] 在 `tests/integration/knowledge/test_library_artifact_publication.py` 为每类库级产物断言来源修订变动前后哪些记录退出、哪些继续可查。模拟合并时来源又换版，旧合并结果不得发布。覆盖 Wiki 手动发布、提交说明、差异和后续自动版本进入同一历史。
- [ ] 文档发布后增量合并。导航索引主题和文档叶，完整产物含树和成员，优先使用 Tree 根摘要再用 PageIndex 汇总。图谱索引实体和关系各自来源，思维导图索引节点与父子边，时间线索引事件和已知日期范围。Wiki 索引页面标题、文本和 `slug`，完整版本保存链接、小节和逐段出处。
- [ ] 建立来源原件修订与处理结果版本到索引记录的反向关系。换版、重切或切块变更同步将受影响的叶、簇、实体、关系、分支、事件、Wiki 页面与聚合投影移出发布快照。各产物在 Qdrant 写入确认且实际来源仍有效后独立发布，未受影响记录继续可见。文档级 PageIndex、RAPTOR 和编译陈述随处理结果版本发布。
- [ ] 提供库级浏览、编译状态、版本差异与 Wiki 编辑提交的生成契约。Wiki 人工文字与实际回读的引文分别记录，编辑或随后自动重编译的版本均使用相同发布历史。
- [ ] 运行 `uv run --frozen pytest tests/integration/knowledge/test_library_artifact_publication.py -q`，逐类核对 Spec §7.1 的完整产物、索引字段和来源关系，提交推送 `feat(knowledge): merge and publish library artifacts`。

参考 [RAGFlow 增量合并](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/consumer.go#L817)、[来源清理](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/ingestion/knowledge_compile/writer.go#L1126)。

实现映射：后台按文档贡献变化合并相关库级记录。变更时按来源关系立即撤回受影响版本，核对实际来源及索引配置后发布合并结果。完整产物存入独立版本文件，PostgreSQL 保存来源与发布历史，Qdrant 按类型保存检索投影。Wiki 自动发布和手动编辑使用同一历史，人工 Markdown 与带原文锚点的文档贡献分别保存。

### 10. 直连 Qdrant 的正文检索与定位

**落位**　Agent Server 的 `knowledge_researcher/retrieval/`、`scope.py`、`client.py`、`contracts_generated.py`。定义三个正文搜索及四个定位工具，工具注册随任务 13 一次接管。API 的数据接口由任务 2、8、9 提供。

- [ ] 在 `tests/agent/test_knowledge_direct_retrieval.py` 和集成用例覆盖同时查多个库、空库、不兼容模型、换版、键与范围过滤、嵌套行列、部分或全部查询失败。断言同文本兼容库复用查询向量，不兼容库在同一委派并行，候选保留库内排序及版本，按待证事项合并核验证据。
- [ ] 实现 `search_hybrid`、`search_lexical`、`search_semantic`，每次接受一至五条非空查询，各自使用发布快照。各路原始切块过滤及库内已发布 BM25 corpus 按 Spec §2 应用。混合两路各 48 条、默认 Qdrant RRF、最终最多 12 块，单路最多 12 块。默认按原始切块去重，只有明确需要各文档代表命中才按 `document_id` 分组。独立 Rerank 显式后台启用后才运行。
- [ ] 实现 `locate_evidence` 的 `HasIdCondition`、精确字段和范围筛选，`search_metadata` 的类型化字段过滤和分页精确比对，`browse_documents` 的权威目录分页，以及 `grep_chunks` 的 RE2 分页查全和 BM25 候选复核。返回命中、同版锚点、已检查范围和是否覆盖全量，部分扫描按实际范围返回。
- [ ] 用任务 1 的实际服务验证成员过滤发生在查询及 BM25 统计阶段。记录快照与过滤请求的大小，供任务 15 做目标规模的验收。覆盖过期快照、查询服务故障和正常无命中的不同响应。重复工具调用只复用快照、范围和参数均匹配的结果。
- [ ] 将 Agent Server 官方 SDK 读端和访问边界同步写入该模块及当前架构资料。对真实 Qdrant 重跑任务 1 的范围判定，运行 `uv run python -m pytest -q tests/agent/test_knowledge_direct_retrieval.py`，提交推送 `feat(knowledge): query published Qdrant records directly`。

参考 [RAGFlow Agentic RAG 源码](https://github.com/infiniflow/ragflow/tree/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag)、[Qdrant Query API](https://api.qdrant.tech/api-reference/search/query-points)。

实现映射：子智能体检索模块直接读 Qdrant，并将同一发布范围应用到候选和 BM25 统计。切块定位支持同一工作表位置的行列交集。文档目录从 Business API 读取，元数据和正则检索报告本次覆盖范围。模型工具接线随任务 13 切换。

### 11. 编译专用工具、同版精读与引用登记

**落位**　Agent Server 的 `knowledge_researcher/retrieval/`、`state.py`、`schemas.py`、`client.py`。`tools/` 的 `reading.py`、`navigation.py`、`graph.py`、`wiki.py`、`claims.py` 随任务 13 接管旧模块名。

- [ ] 在 `tests/agent/test_knowledge_artifact_evidence.py` 为各产物和切块注入已发布和已撤回的处理结果版本。候选取回后发生换版、重切或快照过期时，用新快照定向重查受影响事项并丢弃相关缓存。同一切块不同实读范围可各有引用，其他证据经复核继续使用。
- [ ] 实现 `navigate_tree`、`list_document_outline`、`navigate_structure`，已知文档按原始顺序展开，按问题定位章节，两者共用同修订 PageIndex。实现 `graph_explore` 选实体并沿关系取两跳，`graph_doc_outline` 枚举文档关系，结论逐边核对其实际原文。实现 `navigate_mindmap` 按主题找分支、`search_timeline` 按事件和日期查并保留原时间精度。
- [ ] 实现 `wiki_query` 全文查发布页面、按 `slug` 读关联页。实现 `search_compiled_claims` 先用原始切块锚定，再用陈述稠密向量补召回。两者及其余产物工具返回实际来源修订、切块与范围。
- [ ] 实现 `read_evidence`，有效引句足以回答时交给子模型，需要上下文时读完整切块及邻块，`raw=true` 直读。实现 `search_visual` 的文字检索及媒体过滤和 `read_visual` 的同版原图、原表、行列、单位与表注回读。运行时仅为实际交给子模型的原文或校验引句登记 `evidence_id`。历史 UI 原件读取与活跃调查的发布校验各按其用例执行。
- [ ] 运行 `uv run python -m pytest -q tests/agent/test_knowledge_artifact_evidence.py`，对子图读端与 Business API 数据接口执行回归，提交推送 `feat(knowledge): read compiled findings against original sources`。

参考 [RAGFlow 调查工具与证据源码](https://github.com/infiniflow/ragflow/tree/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag)、[Wiki 查询](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/wikisearch/engine_service.go#L69)。

实现映射：Qdrant 按发布快照筛选产物候选，Business API 按同一原件和处理结果修订读取产物、原文切块和图表。证据登记绑定实读范围，换版后只要求重查受影响的来源。原生调查的工具接线和图像消息注入随任务 13 切换。

### 12. 知识库直接搜索、诊断与管理界面

**落位**　Agent Server 的 `knowledge_researcher/retrieval/`、`app/control_api/knowledge_search.py` 与现有 `app/control_api/app.py`。Desktop 的 `components/knowledge/knowledge-page.tsx`、`catalog/`、`detail/`、`artifacts/`、`reader/`，以及 `src/lib/api-server/` 和 `src/lib/agent-server/`。

- [ ] 在 `tests/integration/test_knowledge_diagnostics.py` 验证查询入口与子智能体在同配置、同发布快照下召回和排序一致，运行记录中无 `task` 调查。未配置 `cross_languages` 用原查询，配置后使用成功翻译的查询，错误或空结果回到原查询，缺少已选择的翻译服务时返回配置错误。诊断参数跟随当前请求，返回命中、定位、各阶段耗时。
- [ ] 在 `langgraph.json` 已挂载的 HTTP 应用中接入直接搜索与检索诊断，Desktop 经现有 Agent Server transport 消费 Agent Server 生成的契约。在原生传输路径校验请求可达、结果可读，目录与原件浏览继续使用 Business API 客户端。对照 RAGFlow 的知识库设置和诊断交互，逐项接通默认切分与单文档覆盖、独立编译模板、增强和视觉开关、向量选项、单篇/批量元数据及明确换版、选定范围重新处理。固定 Decision model 由后台管理。
- [ ] 建库级「编译产物」侧栏入口与 Wiki 浏览、编辑、提交、版本差异；现有 reader 增加「原文预览／编译产物」切换。沿用右侧切块定位左侧原件，保存多锚点和跨页语义，按实际可用定位跳页、叠框、定位工作表或 DOM。每种支持格式的引用能打开同版原件或同版预览，历史链接保持对旧修订可读。
- [ ] 在知识 UI 的 `__tests__/` 与 `tests/e2e/` 覆盖现有切块管理及定位、配置读写、诊断作用域、历史原件、元数据保存后可搜、编译产物与 Wiki 历史。新入口正式接线随任务 13 启用。运行 Agent 专项、`pnpm test -- document-reader.test.tsx knowledge-form-dialog.test.tsx` 与 `pnpm run test:e2e:knowledge`，提交推送 `feat(knowledge): connect management search and artifacts UI`。

参考 [RAGFlow 设置和检索调用](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/services/knowledge-service.ts#L171)、[Artifacts 页面](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/pages/dataset/compilation/index.tsx)、[Wiki 编辑提交](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/web/src/pages/dataset/compilation/hooks/use-commit-artifact.ts#L48)。

实现映射：知识库搜索和诊断使用现有 Agent 传输并生成前端契约。库内配置、文档操作及发布的产物沿各自数据接口读写。历史引用使用固定修订的原件入口，PDF 保留页和区域，其他结构化来源在同版预览中定位，原件可下载。

### 13. 接管原生 task 调查，退役旧检索实现

**落位**　Agent Server 的 `knowledge_researcher/definition.py`、`config.py`、`prompts.py`、`state.py`、`middleware.py`、`schemas.py`、`finalize.py`、`tools/`、`client.py`、父级 `factory.py`。同一任务修改 Business API 的旧查询实现和启动接线、生成契约、架构和仓库规则。

- [ ] 在 `tests/integration/test_knowledge_task_roundtrip.py` 验证真实主智能体调用与子图结果。测试全部待证事项有已核验引句直接交付，缺条件继续补查，产物缺失时模型工具列表随快照变化，跨事项并行与依赖等待，限额交付、取消、冲突、缺口和已核验但超回传预算的事项。断言候选、完整原文、图像和内部消息不进入父模型。
- [ ] 用 `create_agent` 组装唯一固定的 `CompiledSubAgent(mode="isolated")`，把任务 10、11 的检索和读证据动作注册为 `tools/` 下各自独立工具。按本次发布快照启用已有编译产物的工具。用 `ToolRuntime` 提供可信快照及客户端，`update_research_plan` 用 `Command` 更新私有待证事项状态。`analyze_evidence` 每次使用独立受控 JavaScript 解释环境，输入来自已核验值和单位，绑定输入证据、计算和结果，接受时限与取消。
- [ ] 调查模型优先使用子智能体配置、再用系统默认模型，备用模型按显式顺序。Decision model 固定 `gpt-6-luna`、`high`，失败或不可用保留对应候选原序。120 轮模型与工具循环、500,000 实际输入输出 token 和 15 分钟调查预算，任一触发后停止发起检索，收尾最多 90 秒。同轮独立调用并行。调用取消按原生任务终态处理。
- [ ] 在同一个调查预算内先查编译陈述并读取已校验引句。测试初查能支持全部事项时直接进入最终校验，无产物或有缺口时沿用已登记证据继续工具调查。两条路径共用事实、适用条件、引用及终态校验。
- [ ] 用 `after_agent` 校验草稿、原文登记及最新发布状态。交付 `outcome`、`stop_reason`、`items`、`citations`、`conflicts`、`gaps` 与 `deferred_items`，经原生 `task` 序列化为 JSON。`partial` 优先保留影响父任务下一步的事实、值、单位、适用条件和出处，证据不足进入 `gaps`。测试父任务按原任务与事项标识再次委派可取回已核验结果，已撤回的证据重新取证。无模型草稿时从已有已核验材料构造结构化交付。
- [ ] 切换演练以三端一致的契约启动，先结清旧运行中的入库任务，核对旧历史可打开，再一次切换上传及重试入口、新 worker、已发布快照、直连子图和 Desktop 搜索、诊断与配置接线。验证同一份新发布资料经两类入口均可查询。
- [ ] 同一切换撤下旧 `/research-contexts/{context_id}/search`、`get_knowledge_retrieval`、`app.state.knowledge_retrieval`、`KnowledgeRetrievalCoordinator`、只服务旧召回的排序和重排、`KnowledgeSearchClient.search_context`、`search_knowledge` 及旧 `tools.py`。排查是否还有入库入口、worker 或重试路径绕过新流水线，随替代功能落地清除只服务旧流程的实现。定向清理生成客户端、启动注入、旧数据类型、测试和文档。共享索引 profile、入库校验、目录、发布快照、定位读取、历史原件和任务记录各由现有 owner 接续。同步修订根和模块适用的规则、架构、状态与验证说明。
- [ ] 运行 `uv run python -m pytest -q tests/integration/test_knowledge_task_roundtrip.py` 和 API 的知识集成测试。核对旧路由、旧工具和注册接线已撤下，实际标准委派直达新路径。按各受影响 owner 完整验证，提交推送 `refactor(knowledge): cut over to native knowledge task retrieval`。

参考 [RAGFlow 聊天 Agentic 启动](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/service/agentic_pipeline.go#L76)、[调查收尾](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agentic_rag/agent.go#L560)、[子任务回传](https://github.com/infiniflow/ragflow/blob/e2a3e29cd3e3648db74944be6b3b2a26a316ebfb/internal/agent/component/agent.go#L1011)。

实现映射：Desktop 原生文件选择和 URL 上传均进入版本化流水线，正式索引只写新的 Qdrant 投影。旧 Business API 搜索路由与 Agent 搜索代理已移除。原生 `task` 返回逐项证据、冲突、缺口及可取回事项。真实 Luna 验证使用确定性资料端口，实际三份资料按任务 15 验收。

### 14. 主聊天任务状态、实时侧栏及恢复

**落位**　Desktop 的 `MyAssistant.tsx`、`chat/task-presentation.tsx`、`chat/sidepanel/`、`app/(chat)/@sidepanel/`。Agent Server 的 `app/agent/params/middleware/task_sessions.py` 及现有子图流、服务端历史与测试。

- [ ] 扩充 `task-presentation.test.tsx`、`scoped-task-read.test.tsx` 以及 `test_subagent_stream.py`、`test_subagent_process_restart.py`。覆盖两个并行调用、迟到事件、失败取消、网络断开、事件游标不可用、重开会话和服务重启。带结构化 `partial` 的任务按完成呈现，用回传内容表达部分结果。
- [ ] 按 Thread、父消息、`tool_call_id` 识别同一条任务状态，关联原 Run。状态行在主聊天的工作活动里和普通工具组并列，收到终态后原地更新。保留侧栏专用入口和组件，运行中合并选定子图的实时消息与服务端已记录消息，沿用主聊天的消息、推理和工具渲染，历史为只读。
- [ ] 用 LangGraph SDK 按原 Run 和已收位置续流。事件缺失或过期时从 Thread 状态和服务器任务记录恢复，再接相同运行。终态、历史消息和引用均来自服务器。断线期间前端显示连接状态，实时终态与历史补读合并为同一条目，已确认终态优先于迟到的开始事件。回放断线和服务重启时核对原 Run 与原 `tool_call_id`，确认未产生重复委派。
- [ ] 运行 `pnpm test -- task-presentation.test.tsx scoped-task-read.test.tsx` 和 `uv run python -m pytest -q tests/agent/test_subagent_stream.py tests/integration/test_subagent_process_restart.py`，并运行现有侧栏相关浏览器用例，提交推送 `feat(desktop): render and resume native knowledge tasks`。

参考 [LangGraph 流式输出](https://docs.langchain.com/oss/python/langgraph/streaming) 与 Spec §3.3 的子任务持久历史路径。

### 15. 整链验收、性能基线与交付清理

**落位**　Agent Server 的 `tests/evals/`、API 的 `tests/compatibility/knowledge/`、Desktop 的 `tests/e2e/`，以及 `docs/status.md`、`docs/development/testing.md`、`docs/CHANGELOG.md` 和受影响架构/模块说明。

- [ ] 确认入口已全部切换。对准本次开发数据中的旧索引和不再使用的知识处理产物，使用业务清理路径核对归属和具体条目后执行已授权范围。历史引用依赖的原件与定位继续可读，外部原件和非知识业务数据保留。指定资料只用新链路入库并验收。
- [x] 在真实 Windows Desktop，从 `D:\我爱小鱼干\桌面\智能设计-木结构\03-知识库资料\` 选择三份原件，按下表和 Spec §6 走完上传、发布、工具取证、父任务回传、侧栏、重连、历史原件及引用跳转。
- [ ] 逐类执行产物生成、发布、专用工具、同版精读、来源换版撤回矩阵。同时跑正文三路、精确、元数据、正则两种模式、多库兼容与不兼容、跨语言、原图与表格。使用临时数据注入失败、取消、补偿、并发、文档级编译失败和预算超限，覆盖全格式代表性产物。验证搜索诊断与同参数检索一致、Wiki 修改可查、快速交付与缺口补查可区分。
- [ ] 简单取证与多文档调查各实测首状态、首候选、证据回传、父任务恢复 p50/p95，分解模型、embedding、Qdrant、精读和调用次数。分别记录冷启动、预热、并发及索引更新场景，按实测确定两类验收阈值后以同测试口径复跑。用标注题比较 Precision@k、nDCG@k、Recall@k、首个正确证据位置和事项覆盖。记录每条事实的证据、单位、条件，测量子任务工作量及父上下文增长。只有存在可比的旧记录时才使用旧基线。
- [x] 在同一标注集分别记录 BM25、向量、RRF 与 DBSF 的对照指标，测量显式 Rerank 和 Decision model 各自的增益、漏召回与耗时。默认排序按 Spec 使用 Qdrant RRF。
- [ ] 用匿名索引快照或按文件和块点数分布生成的合成点验证容量设计，记录测试规模、分布、过滤选择性、发布快照和过滤请求大小、硬件、并发、索引与编译体量、延迟、吞吐和资源占用。真实三份资料用于相关性与端到端定位，容量验证无需逐份处理千份、万份原件。
- [ ] 执行三个运行单元的完成验证、知识契约对账、源定位与本地真实 provider 验收。记下实际通过项和环境限制，补齐性能或失败场景的未完成检查。清理本重构已替代的重复代码、废弃测试接线和可重建过程文件，整合必要证据到长期文档。提交推送 `test(knowledge): verify complete knowledge redesign and desktop recovery`。

| 验收原件 | 题目及锚点 |
| --- | --- |
| `胶合木设计手册（2025版）.pdf`，Manual | PDF 18 页表 2.12 的环境 2、两个方向和表注；41 页图 3.4 梁与支座；18–19 页生产质量控制与邻块；19 页抽样段落指向表 2.12、同页表题 2.13，保留两处及 18 页实际表 2.12 的证据。 |
| `GB 55001-2021 工程结构通用规范.pdf`，Laws | 按编号及换写查 PDF 13 页、印刷 3 页表 2.2.2-1 的普通房屋和构筑物 50 年；PDF 31 页、印刷 21 页 §4.5.4，保留积雪滑落不受阻挡的适用条件。 |
| `GB 55002-2021 建筑与市政工程抗震通用规范.pdf`，Laws | PDF 17–18 页、印刷 7–8 页表 3.1.2 及续表；PDF 39–40 页、印刷 29–30 页 §5.6 木结构；PDF 18 页 §3.1.3 场地类别所需参数，资料不足时明确报告。 |
| 三份联合 | 委派同一木结构方案的工作年限、抗震条文和胶合木梁支座依据。逐项返回三份原件的实际引用，场地类别以缺口回传。 |

三份资料的原页跳转、单题和联合调查计时、旧回归复核见 [知识库重构验收](../../development/testing.md#知识库重构验收)。原生计时记录实际样本，分场景 p95 与最终阈值仍按上面的验收口径单列。

## 交付复核

| 易出现回归的边界 | 对应任务和通过证据 |
| --- | --- |
| 索引与原件换版发生在调查中 | 任务 8、9、11、15，旧来源投影及时退出，当前任务定向再查，历史引用仍打开旧原件。 |
| 同一原件重切、用户修改切块 | 任务 2、8、9、11、12、15，旧定位继续按旧 manifest 解析，检索、证据和编译产物跟随新发布版本。 |
| 资料跨度大及真实定位精度有差异 | 任务 3、4、12、15，样例覆盖各输入族、跨页、多锚点以及图片与原表回读。 |
| 入库并发、成功一半或服务重启 | 任务 6、8、9、15，已发布快照不包含未提交记录，取消与补偿有实际证据。 |
| 跨库向量及全文统计边界 | 任务 1、7、10、15，向量兼容性、独立 IDF、混合排序和不同版本均有真实 Qdrant 结果。 |
| 证据超预算或流中断后重接 | 任务 13、14、15，父任务仍得到充分可追溯的部分结果，主消息同一状态条目和选定子任务从原 Run 恢复。 |

| 最终 Spec | 实施与验收任务 |
| --- | --- |
| §1 和 Business API 入库重构 | 任务 1–9、13、15，权威解析、切分、更新及两次发布。 |
| §2 直连、快照和版本 | 任务 1、2、7–11、15，真实 Qdrant、兼容性和版本化回读。 |
| §3.1–3.2 工具、调查和回传 | 任务 10、11、13、15，完整工具矩阵、快速交付、补查及证据生命周期。 |
| §3.3 Desktop 与 §4 目录 | 任务 2、12–15，知识 UI 配置、原件、编译产物、内部分流和原生任务恢复。 |
| §5 退役及 §6–7 完整验收 | 任务 13–15，旧接线删除、三份原件验收、容量和真实延迟。 |

完成条件是 15 个任务的交付和远端提交均可核对，旧运行链路完成切换清理，最终 Spec §6 和 §7 的能力及验收矩阵均有对应证据。
