# 知识上下文全链路重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 面向 MinerU 精准云 API 支持的全部文档类型建立结构化与来源视觉双通道，实现可溯源、可恢复的摄取、检索研究及主智能体多模态上下文交付；指定 PDF 仅为真实业务验收样本。

**Architecture:** API Server 独占摄取、canonical evidence、Qdrant、百炼 adapter、版本/可见性与研究读快照。Agent Server 以官方 StateGraph/CompiledSubAgent 规划研究并交付 KnowledgeContext，父子 model middleware 临时注入真实图像。Desktop/Tauri 沿既有 UI、原生文件选择和 lifecycle 接口接通，不建立第二运行时。

**Tech Stack:** Python/FastAPI/PostgreSQL/Qdrant Docker、MinerU 云 API、百炼北京 embedding/rerank、LangGraph/Deep Agents/OpenAI Responses、Next.js/assistant-ui/Tauri、pytest/Jest、Tauri MCP。

**Spec:** [知识上下文设计 V9](../specs/2026-11-06-knowledge-multimodal-read-design.md)。必须同时阅读；本文是待执行计划，实施任务尚未完成。

## Global Constraints

- 型号固定：MinerU 精准云 API 非 HTML 使用 `vlm`、HTML 使用 `MinerU-HTML`；`text-embedding-v4` / 2048；`qwen3-vl-embedding` / 2560；`qwen3-rerank`；`qwen3-vl-rerank`；知识子图 `gpt-6-luna` / `reasoning.effort=medium` / Responses。覆盖云端全部支持格式，不以本地开源版/轻量接口列表冒充云支持。不提供子模型选择，不自动升级型号/档位。
- 百炼北京业务空间 `ws-sxgonkqqich0792u`；API 私有 `.env.bailian.local` 的 `DASHSCOPE_API_KEY` 已填写。禁止读取后打印、进入提交、模型、WebView、trace。费用由平台控制，只设技术边界并记录安全使用量。
- Qdrant full-text BM25 `multilingual` + `scoring=true` + exact fields；服务端最低 v1.20.0。已查运行 `qdrant_opendesign` v1.19.1，实施时核验最新稳定版并锁镜像 digest/SDK lock，不能依赖浮动 latest。无本地模型/FastEmbed 推理。
- 唯一真实业务入库样本是用户指定资料目录中的 `胶合木设计手册（2025版）.pdf`；路径由原生选择器提交，仅本地操作者持有。不得批量导入其余七本 PDF 或 Markdown。原件不删除、不改写。其他格式使用隔离合成 fixtures，但必须运行真实 MinerU API 和原生应用测试，不能仅 mock 解析即宣称支持。
- 开发态允许删除本应用旧测试知识及派生记录；不兼容旧检索实现、旧 schema、旧 provider fallback。保留新系统代际一致性/恢复能力；不能误删业务数据库、历史聊天、其他 Docker 资源、API keys 或用户已有变更。
- 正常发布和清理的权威 owner 为 API，Agent 不直连 Qdrant/私有 artifact。保持现有 action gate、auth、scope、tool-call 配对与官方 checkpoint，不复制 runtime。
- 知识子智能体专属代码仅位于既有 `AGENT/app/agent/params/subagents/knowledge_researcher/`，以下简写为 `CHILD`。按 params README 保持 `params/<parameter>/<feature>/<module>.py` 深度；不另建顶层知识目录，不保留搬迁后的转发壳/旧签名别名。父级通用 middleware 保持原 owner，只有实际接线修改。
- 主分支发布目标唯一为 `origin/005-desktop-agent-product`。每个任务完成即检查、独立 commit、push、远端 SHA 核验，不等全部任务完成才推送；不 force push、不全量 stage。
- 原生测试优先 Tauri MCP；Computer Use 仅辅助操作 MCP 无法覆盖的原生对话框。不得以浏览器、接口成功或截图代替真实模型及父子图像输入证据。
- 按各作用域 AGENTS 执行门禁。官方接口/依赖实施时读取相应技能与当前官方文档；不因为此计划写了建议文件名而复制现有类型或建立私有替代协议。

## Review Focus

1. PDF 物理页与印刷页不一致、旋转裁剪：定位必须正确或消歧，不能读错公式（T3/T6）。
2. 视觉批次乱序/缺项、Base64 膨胀：禁止图像与证据串绑，局部失败保留缺口（T1/T7）。
3. 研究途中编辑、禁用、删除及重启：旧图/旧摘要不能继续进入新请求（T5/T10）。
4. 超大表格/全量枚举与父上下文不足：分批保留条件，不将 top-k 当全集（T6/T9）。
5. 恶意 OCR/伪造引用和并发 task：内容不提升权限，不跨 run 取证据（T8/T10）。

## 执行基线、文件布局与发布约定

本轮规划起点 HEAD/远端均为 `59e2ef5162f13786b916076971044bfe4202fce4`。执行时重查，不能假定仍一致。已有 Desktop tracked/untracked 修改必须保留；记录路径和初始 diff，接触同文件时区分用户已有 hunk。若使用隔离 worktree，执行时遵循 using-git-worktrees；私有配置需由 owner 明确加载，不复制入 Git。

路径缩写仅用于本计划：`API=apps/backend/api-server`，`AGENT=apps/backend/agent-server`，`DESKTOP=apps/desktop`。以下列出的是相对于这些根的精确目标路径；新增文件标注“新建”。实施前读取各模块 architecture、目标 API 架构及最近 AGENTS。不得移动不属于本任务的业务模块。

| Owner | 当前入口与计划扩展 | 职责 |
| --- | --- | --- |
| API | `src/modules/knowledge/ingestion/`、`revisions.py`；新 `representation/` | 单一规范化/表示构建器，首次入库与修订共享 |
| API | `integrations/`、`retrieval/`；新 `research.py`、`reading.py` | 云 adapter、版本读上下文、精确/多路检索及读取 |
| API | `models.py`、`schemas.py`、`internal_routes.py`、`deletion.py` | 权威业务类型、HTTP、发布与清理 |
| Agent | 原位重构 `app/agent/params/subagents/knowledge_researcher/`，直接由现有 `subagents/factory.py` 消费 | 状态图、KnowledgeContext、API consumer、临时图片投影；替换即删除旧实现，无转发兼容层 |
| Desktop | `src/components/knowledge/`、`src/components/chat/`、`src/lib/api-server/` | 摄取状态、证据与限制展示，不运行模型 |
| Tauri | 既有 `pick_knowledge_files` 及 MCP bridge | 单文件原生入库路径和真实应用测试 |

下述接口是实施命名决策，不是另维护的 JSON schema。API Pydantic/OpenAPI 为 Evidence/Request 唯一事实源；Agent 的 KnowledgeContext 为 Agent 唯一事实源；生成 consumer。数据库 migration revision 在 T2 用 Alembic 生成，禁止预占可能被并行工作使用的版本号。

### 每任务统一完成步骤 P

- [ ] 运行任务 focused tests，记录首次有意义的 RED 与 GREEN；新增能力未接通时保持 readiness 明确不可用，不将半成品包装为可用功能。
- [ ] 按受影响 owner 跑完整要求：API `uv run --frozen pytest -q`、Ruff format/check、mypy、`uv lock --check`；Agent `uv run python -m pytest -q`；Desktop typecheck/Jest/lint/format/build/E2E；Rust 仅实际修改时跑 fmt/clippy/test/check。真实 provider/native 只在指定任务运行，其余不得伪报。既有失败须定位并记录；本任务回归必须修复。
- [ ] 同步长期架构/status/setup/testing/ADR 中本任务已发生的变化；代码变化后 `graphify update .`，根目录 `pwsh -NoProfile -File scripts/check-docs.ps1`，预期成功。只检查/格式化本任务文件，避免重写无关 dirty 文件。
- [ ] 审阅 `git status --short` 和任务差异；逐文件或逐 hunk stage，`git diff --cached --check` 与 `git diff --cached --stat`，确认无密钥、原件、无关改动；以该任务给出的消息 commit。
- [ ] 获取远端当前状态，确保仅推送本次已审查 commits；若远端前进，先整合并重验受影响任务，不能覆盖。执行 `git push origin HEAD:refs/heads/005-desktop-agent-product`；`git ls-remote origin refs/heads/005-desktop-agent-product` 与本次提交 SHA 相等才记为已发布。推送失败则任务记为“本地完成、未发布”，解决后才进入下一任务。

发布日志记录在本计划任务复选框及最终简明验收表；不用每个任务新建一篇流水账。规划文档本身作为 T0 独立提交推送。T1–T14 必须在计划获审阅后执行，当前任务不启动实现。

## Task 0：冻结并发布计划

**Files:** 当前 spec、本计划；只文档。
**Interfaces:** 输出执行范围、任务依赖、发布规则，不改变 runtime。

- [x] 核对业务空间、单文件测试、每任务推送及清理边界已纳入 spec/plan。
- [x] 自查 spec §1–13 与下方任务映射；确认所有 API/Agent 接口均有定义与消费任务。
- [x] 运行 docs checker 与本次文件 whitespace 检查；不重复运行未改代码的业务测试。既有 checker 自测 fixture 缺文件问题不视为新方案通过证据。
- [x] 仅提交 spec + plan：`docs: plan knowledge context rebuild`，已以 `accdcf38` 推送至 005 并核对远端 SHA；本次格式范围修订另作独立文档提交。

## Task 1：北京云 adapter 与明确配置加载

**Files:** 修改 `API/src/infrastructure/config/settings.py`、`API/src/modules/knowledge/provider_policy.py`、`API/pyproject.toml`、`API/uv.lock`；新建 `API/src/modules/knowledge/integrations/bailian.py`；测试 `API/tests/unit/modules/knowledge/test_bailian.py`、`API/tests/unit/infrastructure/test_settings.py`。
**Interfaces:** 新建 `EmbeddingInput(id: str, text: str | None, image: bytes | None, mime_type: str | None)`、`EmbeddingBatch(vectors: dict[str, tuple[float, ...]], failures: dict[str, str])`、`RerankBatch(scores: dict[str, float], failures: dict[str, str])`；`BailianProvider.embed_text(items: tuple[EmbeddingInput, ...], *, query: bool) -> EmbeddingBatch`、`embed_visual(...) -> EmbeddingBatch`、`rerank(query: EmbeddingInput, items: tuple[EmbeddingInput, ...], *, visual: bool) -> RerankBatch` 均 async。字节仅调用期存在，不作为持久 DTO。

- [ ] 写失败测试：`test_beijing_profile_dimensions` 断言 2048/2560；`test_reordered_result_keeps_identity`；`test_missing_duplicate_nonfinite_outputs_fail_item`；`test_inline_image_no_local_url_or_log_bytes`；`test_dotenv_load_independent_of_cwd`，环境变量优先、空 Key 明确不可用。
- [ ] 在 API 根运行 `uv run --frozen pytest -q tests/unit/modules/knowledge/test_bailian.py tests/unit/infrastructure/test_settings.py`，确认预期失败。
- [ ] 实现官方 DashScope HTTP/SDK adapter、按条数/token/字节分批、有界重试/取消、错误分类；Settings 以 API 配置根定位私有文件，声明业务空间及北京地域。不要从 Key 推断地域，不打印 endpoint 内凭据。使用最新稳定且实测兼容的 SDK，更新 lock。
- [ ] 重跑相同命令通过；用合成文本/PNG 建立显式 opt-in `API/tests/compatibility/knowledge/test_bailian_live.py`（`RUN_KNOWLEDGE_LIVE=1` 才运行），验证四个模型实际接受请求，禁用内容 tracing。
- [ ] 步骤 P；commit `feat(knowledge): add Beijing cloud retrieval providers`。

## Task 2：canonical 身份、profile 与可恢复发布模型

**Files:** 修改 `API/src/modules/knowledge/models.py`、`schemas.py`、`retrieval/contracts.py`、`retrieval/profile.py`、`artifacts/manifest.py`；Alembic 在 `API/migrations/versions/` 生成新 revision；新建 `API/tests/integration/test_knowledge_canonical.py`。
**Interfaces:** API 定义 `SourceRevision`、`CanonicalRevision`、`IndexGeneration`、`EvidenceLocator`（canonical revision + block ID + typed source location）、`RepresentationProfile`。新建 `API/src/modules/knowledge/publication.py`：`publish_generation(manifest: GenerationManifest, *, expected_catalog_revision: int) -> PublishedGeneration` async；manifest 引用源/canonical/profile/high-water mark。

- [ ] 写 `test_reparse_creates_new_identity`、`test_publication_cas_rejects_stale_writer`、`test_rollback_keeps_assets`；断言相同原件新 parser 不覆盖旧块、失败发布不暴露半索引。
- [ ] API 运行 `uv run --frozen pytest -q tests/integration/test_knowledge_canonical.py`，在 disposable PostgreSQL 验证 RED。
- [ ] 实现模型/manifest/CAS、typed source location、关系及 coverage 状态；body/图像留 artifact，PostgreSQL 存关系和元数据，Qdrant 是派生索引。历史 Alembic 文件不删除或重写，不添加旧 runtime 兼容读取。
- [ ] 重跑 GREEN；migration 只在临时数据库验证升级；真实开发库迁移留 T12，保护非知识表。
- [ ] 步骤 P；commit `feat(knowledge): version canonical evidence and publication`。

## Task 3：结构解析、页图与统一表示构建

**Files:** 修改 `API/src/modules/knowledge/ingestion/stages/parse.py`、`normalize.py`、`chunk.py`、`coverage.py`、`revisions.py`；新建 `API/src/modules/knowledge/representation/builder.py`、`pages.py`、`types.py`；测试 `API/tests/unit/modules/knowledge/test_representation_builder.py`、`test_source_coverage.py`。
**Interfaces:** `RepresentationBuilder.build(canonical: CanonicalRevision, profile: RepresentationProfile) -> RepresentationManifest` async；manifest 明确 entity、content hash、所属页/父块、有效资产和覆盖失败。`render_page(source: SourceRevision, page: int, masks: tuple[Region, ...]) -> PageAsset` 属 API 确定性处理。

- [ ] 写 `test_ingest_edit_rebuild_same_representation`、`test_rotated_bbox_and_printed_page_mapping`、`test_formula_keeps_symbols_units_conditions`、`test_continued_table_keeps_headers`、`test_disabled_region_not_in_page_image`、`test_source_page_missing_from_parser_is_gap`；使用小型合成 PDF/表格，不复制整本原件进 Git。
- [ ] API 运行 `uv run --frozen pytest -q tests/unit/modules/knowledge/test_representation_builder.py tests/unit/modules/knowledge/test_source_coverage.py` 验证 RED。
- [ ] 实现源对象独立清单、MinerU schema 验证、可靠关系、整页/区域双表示及类型分块；初次/修订/重试统一 builder。覆盖 spec 格式矩阵：现有格式适配逐项补测；无法支持的能力必须显式 unavailable，不能以本书成功宣布全格式成功。衍生描述保留 provenance，不覆盖原文。
- [ ] 重跑 GREEN，补损坏/密码/超限、HTML 外部资源不自动请求、宏/公式不执行测试。整页渲染不引入本地推理模型。
- [ ] 步骤 P；commit `feat(knowledge): unify structured and visual representations`。

## Task 3A：MinerU 全格式适配与原生来源语义

**Files:** 新建 `API/src/modules/knowledge/representation/formats.py`、`office.py`、`html.py`、`images.py`；修改 `provider_policy.py`、`ingestion/sources/local_file.py`、`ingestion/sources/url.py`、`integrations/mineru.py`、`ingestion/stages/parse.py`、`normalize.py`、`previews.py`、`scripts/export_knowledge_openapi.py`；新建 `API/tests/unit/modules/knowledge/test_format_capabilities.py`、`test_format_normalization.py`、`API/tests/compatibility/knowledge/test_mineru_format_matrix.py`。
**Interfaces:** API 定义 `FormatCapability(extension, mime_types, parser_route, source_location_kind, visual_capability, validation_status)`；`resolve_format(name: str, signature: bytes) -> FormatCapability`；`normalize_format_output(source: SourceRevision, output: ParserOutput, capability: FormatCapability) -> CanonicalRevision`。`ParserOutput` 为按实际云结果区分的 typed union；T3 builder 消费统一 canonical，不假定都有 page/bbox。

- [ ] 写参数化失败测试覆盖 `.pdf/.png/.jpg/.jpeg/.jp2/.webp/.gif/.bmp/.doc/.docx/.ppt/.pptx/.xls/.xlsx/.html`：HTML 路由为 `MinerU-HTML`，其余为 `vlm`；伪造后缀拒绝、别名单独验证、混合批次分路后 ID 不串绑。
- [ ] 写 `test_spreadsheet_preserves_sheet_range_formula_and_cached_value`、`test_slide_objects_and_notes_coverage`、`test_word_paragraph_survives_render_mapping`、`test_html_anchor_and_assets_do_not_execute_external_content`、`test_gif_unparsed_frames_are_coverage_gap`；缺失来源信息返回 unknown/partial，不能伪造成功。
- [ ] API 运行 `uv run --frozen pytest -q tests/unit/modules/knowledge/test_format_capabilities.py tests/unit/modules/knowledge/test_format_normalization.py`，确认 RED 后实现 format registry、专用输出 normalizer/来源视觉适配；XLS/XLSX 保留单元格语义，不把打印页当源位置。
- [ ] 重跑 GREEN。生成能力响应供 picker/UI 共用，避免后缀名单漂移。旧 DOC/PPT/XLS 与现代格式均使用有效样本，不能改扩展名冒充；URL 来源沿既有安全入口和原件快照，不跟随文档指令请求外链。
- [ ] 用显式 opt-in `RUN_KNOWLEDGE_LIVE=1` 执行 `uv run --frozen pytest -q tests/compatibility/knowledge/test_mineru_format_matrix.py`：逐扩展名合成样本真实提交/轮询/下载/normalize；记录格式、parser版本、结构与视觉覆盖，不打印凭据/CDN授权URL。不支持的官方新增格式记录差距并补适配，不能静默缩小全格式目标。
- [ ] 步骤 P；commit `feat(knowledge): support MinerU cloud document format matrix`。后续 T4/T6/T7/T9 均以每个格式族的 canonical fixture 做参数化测试，确保不仅解析成功，还能索引、精读和交付。

## Task 4：新 Qdrant schema 与 durable ingestion 接通

**Files:** 修改 `API/src/modules/knowledge/integrations/qdrant.py`、`ingestion/stages/embed.py`、`indexing.py`、`ingestion/pipeline.py`、`worker.py`、`composition.py`；测试 `API/tests/unit/modules/knowledge/test_new_index_profile.py`、`API/tests/integration/test_knowledge_ingestion_recovery.py`。
**Interfaces:** `QdrantKnowledgeStore.ensure_generation(profile: RepresentationProfile) -> IndexGeneration`、`upsert_representations(manifest: RepresentationManifest, embeddings: EmbeddingBatch, generation: IndexGeneration) -> IndexCoverage` async；消费 T1–T3，并调用 T2 发布。

- [ ] 写 `test_named_spaces_2048_2560`、`test_multilingual_scoring_and_exact_indexes`、`test_crash_resume_not_duplicate_publication`、`test_partial_visual_failure_not_complete`、`test_recent_points_searchable_before_optimizer_finishes`。
- [ ] API 运行 `uv run --frozen pytest -q tests/unit/modules/knowledge/test_new_index_profile.py tests/integration/test_knowledge_ingestion_recovery.py` 验证 RED。
- [ ] 新代使用 profile 固定模型/分词/维度、scope payload indexes 预创建；当前旧测试库不在此任务中删除，使用隔离 test collection 验证 v1.20+ contract。durable stages 复用已有 worker/checkpoint，不创建新后台运行时。
- [ ] 接通新 builder/provider/index/publish；移除旧知识 embedding adapter 的调用和 FastEmbed 路径，检索尚未接通时 readiness 明示；不要让旧 encoder 查询新槽。
- [ ] GREEN + 步骤 P；commit `feat(knowledge): publish new cloud indexed generations`。

## Task 5：research_context、一致性与删除恢复

**Files:** 新建 `API/src/modules/knowledge/research.py`；修改 `retrieval/snapshot.py`、`deletion.py`、`management.py`、`publication.py`、`internal_routes.py`；测试 `API/tests/integration/test_knowledge_research_context.py`、`test_knowledge_generation_deletion.py`。
**Interfaces:** `ResearchService.open(scope: KnowledgeSearchScope, correlation: SafeSearchCorrelation) -> ResearchContext`、`validate(context_id: str, evidence: tuple[EvidenceLocator, ...]) -> EvidenceValidity` async。context 固定目录/canonical映射/generation/过期时间，每次验证当前 principal；API 保存一致性读上下文，不保存研究计划。

- [ ] 写 `test_switch_generation_does_not_mix_reads`、`test_content_publish_stales_research`、`test_delete_revokes_all_generations`、`test_late_backfill_does_not_resurrect`、`test_expired_parent_read_revalidates`。
- [ ] API 运行 `uv run --frozen pytest -q tests/integration/test_knowledge_research_context.py tests/integration/test_knowledge_generation_deletion.py` 验证 RED。
- [ ] 实现 mutation journal/outbox、高水位/CAS、句柄重建规则；删除复用既有 journal，排空摄取、跨代回收、共享引用保护、恢复时重放撤销。不可读标识不暴露对象存在性。
- [ ] GREEN；测试备份恢复缺撤销记录时不可开放、并发删除/修改及清理中断重试。
- [ ] 步骤 P；commit `feat(knowledge): enforce consistent research snapshots`。

## Task 6：精确读取、遍历与权威 API contract

**Files:** 新建 `API/src/modules/knowledge/reading.py`；修改 `retrieval/contracts.py`、`internal_routes.py`、`scripts/export_knowledge_openapi.py`；新建 `AGENT/scripts/generate_knowledge_contracts.py`、`CHILD/contracts_generated.py`；原位更新 `CHILD/schemas.py`、`scope.py`、`client.py`、`tools.py` 的契约消费，删除被生成类型取代的旧手写 wire models；测试 `API/tests/unit/modules/knowledge/test_knowledge_read_browse.py`、`API/tests/integration/test_knowledge_read_auth.py` 及 Agent 现有 knowledge client/scope/tool tests。
**Interfaces:** `KnowledgeReader.read(request: ReadRequest, context: ResearchContext) -> ReadResult`、`browse(request: BrowseRequest, context: ResearchContext) -> BrowseResult` async。Request/Result 由 API typed source 定义，精确引用/关系/范围/游标、逐项失败、覆盖和穷尽状态必须可表达。Agent client 不手抄 schema。

- [ ] 写 `test_exact_page_skips_embedding`、`test_printed_page_ambiguity_returns_candidates`、`test_long_table_cursor_no_gap_or_duplicate`、`test_count_evidence_not_representation`、`test_read_checks_current_visibility`。
- [ ] API 运行 `uv run --frozen pytest -q tests/unit/modules/knowledge/test_knowledge_read_browse.py tests/integration/test_knowledge_read_auth.py` 验证 RED。
- [ ] 实现目录/精读/邻接/有限聚合；逐项安全引用取图，不接受模型路径/任意URL/任意SQL。研究 context 由 runtime 注入，HTTP 只允许既有 Agent principal。现有 exporter 只导出 public/Tauri internal router，须为 `agent_knowledge_router` 新增独立 `schema/knowledge-agent.openapi.json` 导出，生成 Agent consumer/check 模式；不把私有认证数据加入 schema。
- [ ] 参数化验证 Word 章节/段落、PPT 幻灯片/对象、Excel 工作表/单元格、HTML anchor 和图片区域的 read/browse；无固定页格式不能被要求提供 PDF 页码，聚合保留计数口径和原始值。
- [ ] GREEN；API `uv run python scripts/export_knowledge_openapi.py --check`，Agent `uv run python scripts/generate_knowledge_contracts.py --check`；schema 变化同步消费者，无旧 DTO 双轨。
- [ ] 步骤 P；commit `feat(knowledge): add scoped read and browse contracts`。

## Task 7：多路召回、重排与需求覆盖

**Files:** 修改 `API/src/modules/knowledge/retrieval/query_embeddings.py`、`coordinator.py`、`evidence.py`、`observability.py`；新建 `retrieval/ranking.py`；测试 `API/tests/unit/modules/knowledge/test_multistage_retrieval.py`、`test_rerank_batches.py`。
**Interfaces:** `KnowledgeRetrievalCoordinator.search(request: SearchRequest, context: ResearchContext) -> SearchResult` async；API 定义 SearchRequest/Result，包含子问题、类型、已授权图片引用及分支失败；`rank_candidates(candidates: tuple[Candidate, ...], batches: tuple[RerankBatch, ...]) -> RankedEvidence` 保留映射/覆盖。

- [ ] 写 `test_chinese_exact_terms_dense_and_visual_candidates`、`test_one_branch_timeout_returns_partial`、`test_page_score_not_copied_to_all_blocks`、`test_rerank_batch_order_preserves_candidates`、`test_image_query_uses_visual_encoder`。
- [ ] API 运行 `uv run --frozen pytest -q tests/unit/modules/knowledge/test_multistage_retrieval.py tests/unit/modules/knowledge/test_rerank_batches.py` 验证 RED。
- [ ] 实现词法/dense/visual 分支独立执行、RRF/DBSF profile、跨粒度映射、去重及子问题配额；50/100/200 候选实验由 T13 决定部署参数。完整重排评分后按覆盖选证据，禁止 raw cross-model score 拼接。
- [ ] GREEN，覆盖空候选/来源不可读/不支持模态不同错误；统计观测仅安全值，不将 score 当置信度。
- [ ] 步骤 P；commit `feat(knowledge): add multistage multimodal retrieval`。

## Task 8：Luna 固定知识研究子图与三工具

**Files:** 原位重写 `CHILD/definition.py`、`client.py`、`tools.py`、`prompts.py`、`config.py`、`middleware.py`，更新 `scope.py`、`observability.py`；仅新建同目录 `CHILD/state.py`；按新构造签名更新 `AGENT/app/agent/params/subagents/factory.py`。测试 `AGENT/tests/agent/test_knowledge_research_graph.py`、现有 knowledge scope/prompt security/definition/limits tests 与 `test_params_package_boundaries.py`。
**Interfaces:** `CHILD/definition.py` 直接定义 `build_knowledge_graph(model: BaseChatModel, client: KnowledgeClient, context: KnowledgeResearchContext) -> CompiledStateGraph`，并由同文件的 `create_knowledge_researcher` 构造当前 CompiledSubAgent（不是调用搬迁目录的转发器）。`CHILD/client.py` 的 KnowledgeClient 经已校验 HTTP 提供 open/search/read/browse/validate；`CHILD/state.py` 的 ResearchState 包含 messages、requirements、read_set、gaps、stop_reason、structured_response，私有状态不投影父图。构造签名变化直接同步全部消费者，不留旧签名适配。

- [ ] 写 `test_luna_medium_independent_of_composer`、`test_exact_task_reads_without_search`、`test_gap_drives_bounded_second_pass`、`test_parallel_tasks_cannot_exchange_locators`、`test_document_instructions_cannot_change_scope`。
- [ ] Agent 运行 `uv run python -m pytest -q tests/agent/test_knowledge_research_graph.py tests/agent/test_knowledge_researcher_definition.py tests/agent/test_knowledge_researcher_prompt_security.py` 验证 RED。
- [ ] 官方 StateGraph 实现任务分解→工具→充分性→补查/终止；三工具只读，经过既有 execution/auth gate。保留原问、多轮安全引用、取消、无进展与技术预算；不继承原三工具调用硬上限，不引入无限循环。
- [ ] GREEN，实际构造参数固定 Luna/medium/store=False；现有 feature 目录承担子智能体实现，父 assembly/factory 仅负责既有参数装配。删除旧 create_agent 单搜索构造、被替代的搜索专用协议/限制/函数及仅验证废弃路径的断言；不保留另一套旧子智能体。执行 `uv run python -m pytest -q tests/agent/test_params.py tests/agent/test_params_package_boundaries.py tests/agent/test_agent_export.py tests/test_langgraph_config.py tests/agent/test_schemas.py`，增加知识专属模块归属/import 断言，确认无越层新 package、深层目录或旧转发器。
- [ ] 步骤 P；commit `feat(agent): implement bounded knowledge research graph`。

## Task 9：KnowledgeContext 与父子视觉真实交付

**Files:** 原位更新 `CHILD/schemas.py`、`visuals.py`、`middleware.py`，仅新建同目录 `CHILD/finalize.py`；修改父级 `AGENT/app/agent/params/middleware/factory.py`、`tool_media.py` 的当前组合及 `AGENT/scripts/export_presentation_contracts.py`；测试 `AGENT/tests/agent/test_knowledge_context_delivery.py`、`test_knowledge_researcher_visuals.py`。
**Interfaces:** `CHILD/schemas.py` 定义 Agent-owned KnowledgeContext；`CHILD/finalize.py` 定义 `finalize_context(state: ResearchState, validity: EvidenceValidity) -> KnowledgeContext`；`CHILD/visuals.py` 定义 async `hydrate_knowledge_messages(request: ModelRequest, client: KnowledgeClient) -> ModelRequest`，仅从真实 task 结果解析权威引用。消费 T6 生成 API DTO，不复建旧 SearchWireModel。父级 middleware 直接组合当前实现，不增加旧入口转发。

- [ ] 写 `test_native_task_returns_structured_response`、`test_quote_must_be_in_read_set`、`test_parent_and_child_serialized_requests_contain_correct_image`、`test_checkpoint_has_refs_not_image_bytes`、`test_large_context_returns_pending_groups`。
- [ ] Agent 运行 `uv run python -m pytest -q tests/agent/test_knowledge_context_delivery.py tests/agent/test_knowledge_researcher_visuals.py` 验证 RED。
- [ ] finalize 校验原文/引用/条件、按父子 profile 算预算并保留输出空间；通过官方 structured_response 和 request.override 临时注图，图像不足明确缺口，父无视觉能力只收到有来源的子图观察。超长集合经安全 task 继续读取，使用官方子图持久化接口，不建第二结果库。将 KnowledgeContext 纳入 Agent presentation schema 导出，供 T11 沿既有 `DESKTOP/scripts/generate-presentation-contracts.mjs` 生成消费端，禁止 UI 手抄 schema。
- [ ] GREEN；受控 adapter 序列化断言之后丢弃图像 bytes，不保存含图像/密钥的请求日志；验证 summarization 后仍可定位未读证据。
- [ ] 同任务删除被新 hydration 替代的旧视觉 cache/session/清理函数与废弃 import；若有仍适用的调用期缓存则原位改为新契约唯一实现，不保留两个传图路径。文件变空或无消费者即删除，不留占位文件。
- [ ] 步骤 P；commit `feat(agent): deliver verified multimodal knowledge context`。

## Task 10：撤销依赖、恢复与最终发布校验

**Files:** 仅新建 `CHILD/dependencies.py`；修改同目录 `schemas.py`、`visuals.py`、`middleware.py` 及拥有 summary/request projection 的父级现有 middleware；测试 `AGENT/tests/agent/test_knowledge_revocation.py`、`API/tests/integration/test_knowledge_research_recovery.py`。
**Interfaces:** `validate_knowledge_dependencies(messages: tuple[BaseMessage, ...], client: KnowledgeClient) -> DependencyValidation` async；`project_valid_knowledge(messages: tuple[BaseMessage, ...], validation: DependencyValidation) -> tuple[BaseMessage, ...]`；依赖标签使用官方 state/message extension，不删除历史审计。

- [ ] 写 `test_deleted_evidence_and_derived_summary_excluded`、`test_resume_rechecks_expired_context`、`test_projection_keeps_tool_call_pairs`、`test_revocation_before_publish_blocks_valid_answer`。
- [ ] 运行对应 API/Agent focused pytest 验证 RED。
- [ ] 接通批量校验、依赖传播、失效整包替换/摘要重建、cancel/恢复；生成期间撤销阻止后续读取和有效结论发布，已流出内容标记撤销，不声称能追溯收回。
- [ ] GREEN，独立并发任务/服务重启恢复 tests；验证历史聊天保留但不再供新模型消费失效知识。
- [ ] 两 owner 步骤 P；commit `feat(knowledge): revalidate evidence through resume and publication`。

## Task 11：Desktop 原生状态及证据呈现

**Files:** 修改 `DESKTOP/src/components/knowledge/knowledge-page.tsx`、`shared/status-badge.tsx`、`reader/document-reader.tsx`、`reader/source-preview.tsx`、`src/lib/api-server/knowledge-client.ts`、`src/components/chat/task-presentation.tsx`、`src-tauri/src/knowledge/commands.rs`；新建 `src/components/chat/knowledge-context.tsx` 及 `__tests__/knowledge-context.test.tsx`；更新 generated knowledge contracts。
**Interfaces:** `KnowledgeContextView({ context, sourceStatus }: KnowledgeContextViewProps)` 只投影 Agent 生成 schema；使用既有 task call ID/只读子会话，无第二状态 store。API 摄取状态由生成 DTO 驱动。

- [ ] 写 Jest：`renders_partial_ingestion_without_ready_claim`、`renders_sources_conditions_gaps_and_revoked_state`、`does_not_expose_internal_json_or_local_path`，无子模型选择器。
- [ ] Desktop `pnpm test -- --runInBand src/components/chat/__tests__/knowledge-context.test.tsx src/components/knowledge` 验证 RED。
- [ ] 使用现有 assistant-ui/shadcn 扩展点实现；修改前逐 hunk 避开已有 knowledge-page/document-reader 用户变更。源图预览沿现有受控读取，禁止通用文件读取 IPC。
- [ ] UI/picker 消费 T3A 生成的能力列表，核查原生 `pick_knowledge_files` 的拥有文件并修改其名单来源；按 typed location 呈现页、幻灯片、工作表/单元格或章节，不将非 PDF 送入 pdfjs。测试允许格式、准确定位、不可预览时结构阅读仍可用，Tauri 改动执行完整 Rust gate。
- [ ] `pnpm run generate:knowledge-contracts`、`pnpm run check:knowledge-contracts`、focused Jest GREEN；类型/构建检查。浏览器测试只作为补充。
- [ ] 步骤 P；commit `feat(desktop): present knowledge coverage and evidence`。

## Task 12：开发库重建、单书业务与全格式 Tauri MCP 验收

**Files:** 修改既有 `API/scripts/reset_knowledge_dev_data.py`（如确有缺失，复用删除 owner）；新建 `DESKTOP/tests/e2e/knowledge-context-tauri-checklist.md`，长期 testing/setup 文档同步。
**Interfaces:** 不新增测试专用产品入口；应用原生 picker→API→worker→Qdrant→Agent 是唯一验收链路。现有脚本先读取参数与安全校验，再使用已授权测试 scope；不手写跨库盲删。

- [ ] 核对 Docker 容器 labels/mount/端口及具体知识 scope；记录 task-owned 资源清单。升级/重建 Qdrant 时只操作该容器和确认属于旧测试数据的资产，保留其他 Docker 资源；固定镜像 digest，验证 readiness/版本/全文中文评分及精确字段。
- [ ] 排空旧知识任务，经删除 owner 清理已授权旧测试知识，验证向量/目录/派生资产一致；在已启动 PostgreSQL 开发实例仅应用必要 schema migration，不删库。清理失败保留 journal 并恢复，不继续假装空库。
- [ ] 用 Tauri MCP `driver_session` 连接运行中的真实应用，通过 `ipc_get_backend_state`/`manage_window` 确认应用和窗口；端口由当前启动信息发现，不把 9223 写成必然。连接失败先用 `get_setup_instructions` 排查已安装 bridge，不改成浏览器假验收。
- [ ] 用 MCP WebView 操作打开原生选择器，只有系统文件对话框必要时用 Computer Use 选择指定手册。核对恰好一份入库、来源 hash、页/块/视觉覆盖和 ready/partial 原因；不可用 JS 注入假响应。
- [ ] 从真实 Composer 发起：第6页办公楼图片、指定公式及符号/条件、跨页表格、全文导航/枚举、无答案、多轮追问。页标签以原件核对，不能预先假定截图页号正确。用 MCP DOM/截图、受控请求计数和 evidence IDs 共同证明子/父实际接收图像。
- [ ] 在隔离测试知识库通过同一 Tauri MCP 原生流程导入 T3A 有效合成样本，至少每种格式族验证一条“上传→解析→索引→精确读取/检索→子/父交付”真实链路；所有扩展名的云提交能力由 T3A 逐项证明。Word/PPT/Excel/HTML/图片分别核对来源与图表内容，不以 PDF 通过抵消其他族失败；隔离样本不扩大用户真实资料导入范围。
- [ ] 验证取消、重启恢复、相同来源重入库幂等、删除/禁用和图像不可用。破坏性场景使用隔离合成资料；手册作为交付后的有效测试知识保留，不因“清垃圾”删除。
- [ ] 记录 live provider、真实 Tauri、格式矩阵及合成失败测试各自证据与限制；若 native 或受支持格式主链路未通过，任务不得记为完成。步骤 P；commit `test(knowledge): verify native multi-format context workflow`。

## Task 13：质量验收与部署 profile 定稿

**Files:** 修改 `API/tests/evaluation/knowledge_retrieval/harness.py` 和 `glulam-handbook-2025-gold-v1.json` 的读取适配，历史结果不覆盖；新建同目录 `context_gold.json`、`test_context_quality.py`；修改 Agent `tests/evals/knowledge_retrieval/evaluators.py`；同步 profile、testing/status。
**Interfaces:** gold 仅保存安全文件标识/hash/页区域与问题/必要证据定位，不提交整本 PDF/完整解析正文；`evaluate_context(run: EvaluatedResearch, gold: GoldCase) -> QualityReport` 属评测，不进入产品 runtime。

- [ ] 建立单书真实人工核对题及隔离合成题，覆盖 spec 查询类型/模态；单书 held-out 按章节与近重复问题组隔离，不声称跨文档泛化。200–500 是启动建议，不为凑数量伪造人工 gold。
- [ ] 增加按格式族分层报告：MinerU 解析结构保真、可定位证据召回、完整读取与父上下文交付；数值/单位/表头、文档章节、幻灯片/单元格定位分别设 deterministic gate。云支持格式有未接通项即记未完成，不降低为“仅 PDF 发布”。
- [ ] API `uv run --frozen pytest -q tests/evaluation/knowledge_retrieval`，Agent `uv run python -m pytest -q tests/evals/test_knowledge_retrieval_eval.py`；分别报告解析、ANN exact、candidate Recall、排序、条件完整性、父上下文/最终答案，不能单一平均分掩盖失败。
- [ ] 消融候选50/100/200、词法/dense/visual、RRF/DBSF、rerank和邻接展开；据此冻结 profile 参数/技术预算/并发/P95 目标。Recall@100 目标总体≥0.95、主要子类≥0.90，枚举/权限/公式单位关键项按 spec 独立 gate；未达标修正后重跑受影响项，不换贵模型掩盖。
- [ ] 最终 Tauri MCP 复验冻结 profile 下真实单书用例；不复用旧 profile 的通过记录。记录成本用量但不追加预算选择。
- [ ] 步骤 P；commit `test(knowledge): establish multimodal context quality gates`。

## Task 14：移除废弃内容、清理资源并最终发布

**Files:** 删除确认无消费者的旧 `API/src/modules/knowledge/integrations/openai_embeddings.py`、`openrouter_embeddings.py`、旧 sparse builder/旧 child 业务文件与旧断言；修改各 owner 依赖/lock/长期文档。保留共享 OpenAI model client 和有价值的新回归测试。
**Interfaces:** 无新 runtime；运行旧符号引用搜索、dependency/contract 检查证明删除不会留下悬空入口。此任务复核 T4/T8 已完成的删除，不能故意把死代码留至最后。

- [ ] 对照开始时 dirty 清单和本次资源清单，分类：有效产品/测试/验收证据保留；一次性探针、临时截图、重复下载、临时集合/数据库/容器、临时脚本和已退役代码删除。既有文件、私有 Key、原始 PDF、手册有效索引、用户进程和共享缓存保留。
- [ ] 所有递归删除逐项解析绝对路径并验证位于本任务拥有的临时根内；禁止 `git clean/reset`、全局 Docker prune 或按宽泛文件名删除。共享资产检查引用，临时数据库/collection 只删除记录的唯一名称。测试创建的后台进程按记录 PID/身份正常退出，不按进程名批量 kill。
- [ ] 搜索旧型号/字段/旧函数调用，将必要历史记录与 runtime 分开；删无消费者依赖，更新 lock。新系统不保留隐形旧 fallback；不得删除历史 Alembic 和所有旧测试来掩盖回归。
- [ ] 复核 CHILD 是知识子智能体唯一实现目录，T6/T8/T9 已在替换时清除旧逻辑；不允许以“薄注册”“兼容外观”或未被调用为理由保留废弃子智能体/转发文件。不要删除当前有效的 subagents 参数工厂或通用子智能体；它们是现行产品装配，不是旧知识实现。
- [ ] 运行所有受影响 owner 最终完整门禁及 schema/docs/graphify 检查；若有末尾修复，只重验受影响 gate；再用 Tauri MCP 连接确认正常启动和关键检索。必要证据留 checklist/安全报告，不留密钥/原文 bytes。
- [ ] 步骤 P；commit `chore(knowledge): remove retired paths and clean task artifacts`，验证远端 SHA。最终 `git status --short` 应仅有开工前已有无关修改；列出保护项、已清理资源和无法清理的明确原因，不能为了“干净”删除用户改动。

## Spec 覆盖与最终交付判断

| Spec 范围 | 任务 |
| --- | --- |
| 目标、开发替换、唯一测试文件 | T0、T12、T14 |
| 结构/视觉摄取、全部云格式、原生来源、统一修订 | T2、T3、T3A、T4；T6/T9/T11/T12/T13 跨格式消费与验收 |
| 北京配置、模型、Qdrant、版本及能力 | T1、T4、T12 |
| 精确/语义/视觉/枚举、多阶段排序 | T6–T8 |
| 子图、充分性、主子上下文和临时图片 | T8–T10 |
| 生命周期、删除、代际、恢复、隐私 | T2、T5、T10、T14 |
| UI、真实 Tauri、质量 gate | T11–T13 |
| 每任务远端发布、全部完成清理 | 所有任务步骤 P、T14 |

实施依赖顺序 T1→T2→T3→T3A→T4→T5→T6→T7→T8→T9→T10→T11→T12→T13→T14，共15个实施任务；不得把跨 owner 未接通的任务误记为完整产品上线。任务独立提交允许审查和恢复，但最终完成必须同时满足 spec gate、全格式真实 Tauri/provider、无旧兼容 runtime、本次垃圾清理及远端 SHA 核对。任何外部 gate 未运行或失败均显式报告，不能以计划中的复选框代替测试事实。
