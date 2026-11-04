# 知识库 UI 与分块管理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按已确认原型与最新 spec 实现知识库三级页面、完整原文阅读、七类分块管理及真实可恢复处理流程，同时直接清理开发测试数据和移除被替代的旧代码。

**Architecture:** 沿用现有 Desktop 静态 `/knowledge`、唯一 API lifecycle、API Server knowledge 模块、同一个 worker、PostgreSQL / artifact store / 单 Qdrant collection。前端只投影后端事实；后端提供目标级命令、不可变候选版本、原子发布与受控资产；Tauri 继续拥有原生文件选择和窄保存接口。

**Tech Stack:** 仓库当前锁定的 Next.js static export、React、TypeScript、shadcn Base UI、Lucide、Jest / Playwright、Tauri / Rust；API Server 独立 Python 3.12、FastAPI、Pydantic、SQLAlchemy / PostgreSQL、现有 MinerU / embedding / Qdrant integrations。完整 PDF 预览使用 PDF.js，公式使用 KaTeX，HTML 使用 DOMPurify；具体依赖在资格核对后按所属项目精确锁定，不整体升级 framework。

**Spec:** [知识库 UI 与分块管理 Spec](../specs/2026-11-02-knowledge-base-ui-and-block-management-design.md)。必须同时阅读，尤其第 1.4 节数据清理、第 10—11 节分类与一致性、第 15.3—15.8 节文档 / 文件树和第 16 节旧方案覆盖表。视觉基准为保存的第 31 轮原型，不复制其代码结构。

## Global Constraints

- 本文生成时为未执行计划；现按下方执行记录更新 checkbox。用户随后已授权在当前会话、当前分支直接执行全部17项，禁止使用子智能体；本次执行不切分支、不创建worktree；实施验证阶段未提交，随后用户明确授权将本次更改提交并推送到远程005分支。
- 本次是同一知识库 slice 的联合交付；模型、资产、管理与 UI 相互依赖，使用一份计划分 gate 推进。中间 contract 切换不作 release，不为中间旧客户端增加兼容层。
- 修改前读取匹配 AGENTS、当前架构和 owner source；执行时核对分支、dirty worktree 和 task ownership。不重置、stash、格式化或提交无关变更；需要隔离时在执行阶段使用 using-git-worktrees。
- 现有 knowledge 测试文档、应用副本、解析产物和相关 Qdrant 数据可直接删除：不备份、不归档、不迁移、不回填旧数据。只清理知识库授权目标，不动外部源文件、Workspace / 会话、附件和无关 collection。
- 被替代的确认、旧分类、旧 DTO / 路由、UI 和专属测试直接移除。无 legacy fallback、双读双写、旧版本切换开关；当前 provider 实际输出的多种格式不等于旧应用兼容。
- 只保留主侧栏；不新建知识库目录侧栏、root layout、API provider、Agent runtime、独立服务或第二个 worker。`src/app` 只做路由组合。
- UI 术语统一“分块”；分块数是逻辑分块数量，包含禁用、排除删除，不等于原始 block / point / vector 数。
- 类别恰为 `text_chunk / image / chart / table / formula / code / auxiliary`；无 `unknown`，实际 MinerU 类型、嵌套和可选字段在开发映射前完整核定。
- 上传后自动处理、自动分段与拼接；无五段确认门、`confirmationRequired` 或 `segmentConfirmationThreshold` 的兼容字段。
- 一份 `knowledge` collection，三 named vectors `text_dense / text_sparse / multimodal_dense`；tenant / document / version 范围必须校验。仅 API Server 可持有 Qdrant client / credential。
- 纯图不补造正文；无图不假定视觉输入。图片 / 图表 / 表格 / 公式完整展示；省略仅作用于过长文本 / 代码 / 辅助内容。
- 分页为 `10 / 20 / 50 / 100`，默认 `10`；同组筛选 OR、组间及搜索 AND；数量口径按 spec。
- 两处返回均为同一 Lucide `Undo2` +“返回”，32px 高、14px 图标、6px 图文间距。分块标题与原文名称行对齐。
- 现有分块无通用必填标题，类型和原文关联只读；编辑字段来自实际产物，原图 / 原件不可变。
- pending / 错误 / 提示按目标 ID 和 operation ID 隔离；同目标冲突受保护，不禁用其他目标，不清空无关选择或覆盖并发结果。
- 成功提示必须表示相应权威结果，不能把 202 受理当成发布 / 删除完成。提示中上方堆叠，最多三层紧凑、五条展开，并支持减少运动。
- 页面、菜单、弹窗、Select、Toast 复用官方 shadcn / Base UI。新增文件仅使用 spec 文件树及本文明确登记的测试 / 验证补充，不散放模拟器、独立包装或原型 bridge。
- Tauri 的 `dragDropEnabled: false` 继续有效；卡片排序是页面内部指针操作，不使用暴露路径的原生文件拖放。
- 每个任务按行为做 red → green；低影响文案 / 样式不单独写镜像测试，用现有组件 / 浏览器场景验收。任务结束检查 diff；是否提交取决于后续实施授权，不因本文自动提交或 push。

## Review Focus

1. 切换库 / 文档、刷新、返回时旧响应和旧 PDF render task 不能污染新页面或丢掉上一页条件；见 Task 10、14、16 的身份 / 乱序测试。
2. 同文档不同分块并发发布不能丢掉彼此更改；最后一条删除 / 全部禁用仍是有效管理结果；见 Task 5、6、15。
3. 取消、重试、删除与 provider 迟到结果竞争，旧 attempt 不能复活或发布；用户重复点击 / 网络结果未知不能重复执行；见 Task 4、6、8。
4. 恶意 HTML、公式外链、资产越库、Range 大文件、Windows 保存取消 / 中断，不能获得脚本或本机路径权限，也不能误报成功；见 Task 7、9、14、15。
5. 短文本 / 纯图片、长文件名、空结果、中文 IME、触屏 / 键盘、减少运动及快速连续反馈不能造成布局跳动、错误编辑或无法操作；见 Task 11—16。

---

## 1. 执行入口与文件地图

所有 repo-relative 路径以 `D:/AI/Opendesign/` 为根；下文 `API` 指 `apps/backend/api-server/`，`Desktop` 指 `apps/desktop/`，`Native` 指 `apps/desktop/src-tauri/`。命令必须在对应 cwd 执行，不创建 shared Python 环境。

文件位置沿用 spec 15.6—15.9（含实施核定补充）；本计划将其责任锁定到以下任务，未列出的业务文件不自动授权修改：

| 文件 / owner                                                                                                                                                                          | 任务                                       |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| API `classification.py`、当前资格 fixtures / tests                                                                                                                                    | 1、5                                       |
| API `models.py`、`crud.py`、新 DDL、`scripts/reset_knowledge_dev_data.py`                                                                                                             | 2、6、8                                    |
| API `schemas.py`、`enums.py`、`routes.py`、`internal_routes.py`、现有 `service.py`                                                                                                    | 3、4、6—9                                  |
| API `scripts/export_knowledge_openapi.py`、`schema/knowledge-{public,internal}.openapi.json`                                                                                          | 3                                          |
| Desktop `scripts/generate-knowledge-contracts.mjs`、`lib/api-server/knowledge-contract*.ts` / `knowledge.schema.generated.json`、Native `api_contract_generated.rs`                   | 3、10                                      |
| API `ingestion/worker.py`、`pipeline.py`、`checkpoints.py`、`composition.py`、`interfaces/api/dependencies.py`、`infrastructure/app_factory.py`                                       | 4、5、6                                    |
| API `ingestion/stages/{parse,normalize,chunk,embed,indexing,coverage}.py`、`integrations/{mineru,qdrant}.py`、`retrieval/{snapshot,coordinator,contracts,evidence}.py`                | 5、6、7                                    |
| API `management.py`、`revisions.py`、`assets.py`、`previews.py`、`deletion.py`、`exceptions.py`、artifact store / manifest、既有 `infrastructure/middleware.py`                       | 6—8；middleware 只扩展受控 Range 所需 CORS |
| Native `knowledge/{mod,commands,dialog,client,types}.rs`、`src/lib.rs`、`build.rs`、capability / generated permissions；Desktop `lib/desktop/knowledge.ts`                            | 3、9                                       |
| Desktop `knowledge-page.tsx`、现有三个 Knowledge hooks、新 `use-knowledge-chunks.ts`、`knowledge-client.ts`                                                                           | 10                                         |
| Desktop 现有 `catalog/*`、`detail/knowledge-header.tsx`                                                                                                                               | 11                                         |
| Desktop 现有 `detail/document-table.tsx`、新 `document-info-dialog.tsx`、`shared/{status-badge,delete-dialog,knowledge-filter,file-type-icon}.tsx`、官方 `ui/toast.tsx`、真实图标资源 | 12、13                                     |
| Desktop `ingestion/source-panel.tsx → source-dialog.tsx`、现有 `url-dialog.tsx`；删除旧 `ingestion-list.tsx` / `oversize-dialog.tsx` / `document-details-sheet.tsx` 及旧专属测试      | 13                                         |
| Desktop `reader/{document-reader,source-preview,chunk-list,chunk-content,chunk-editor-dialog}.tsx`                                                                                    | 14、15                                     |
| spec 15.3—15.5 的长期文档、AGENTS、旧记录取代关系                                                                                                                                     | 对应任务同步，17 汇总对账                  |

计划新增测试均已在 spec 树登记；资格不足时只能修改登记的当前 fixtures / tests，不把真实任务 ZIP、token、原始路径或旧数据备份提交到仓库。新增依赖限定于 Desktop 的 `pdfjs-dist / dompurify / katex`；契约 Rust 生成可使用 Desktop dev dependency `quicktype-core`，TS 沿用已安装 `openapi-typescript` / AJV。2026-11-03 用户确认修订后，拖动依赖新增限定为 Desktop 的 `@dnd-kit/core@6.3.1 / @dnd-kit/sortable@10.0.0 / @dnd-kit/utilities@3.2.2`，取代旧自写引擎；不新增拖动状态仓库。

**依赖与资源落点：** Task 3 精确锁定 contract dev dependency；Task 14 精确锁定 PDF / HTML / 公式依赖及 worker / 字体，更新 Desktop `package.json` / `pnpm-lock.yaml`。worker 由同版本 `pdfjs-dist/build/pdf.worker.min.mjs` 复制到 `public/pdf.worker.min.mjs`，复制命令放现有 package scripts，不另建一次性 bundler。Native 若为流式保存启用 reqwest feature，修改其 `Cargo.toml` / `Cargo.lock`；不扩大到 system process API。

## 2. 跨任务接口约定

这些是本计划要实现的接口，不是已存在能力。Pydantic source / OpenAPI 是 contract authority；本节描述意图与签名，不手写第二份 JSON schema。Python 字段 snake_case，public JSON 用现有 alias generator 的 camelCase；TS 直接引用生成类型。

### 2.1 数据与命令类型（Task 2—3 产生）

- `KnowledgeDocument` 增加 `enabled: bool`、`revision: int`；metadata rename / enable 用文档 revision 做条件更新，上传时间不变。
- `KnowledgeChunkIdentity` 保存 `chunk_id / document_id` 稳定身份；`KnowledgeChunkVersion` 以 `(version_id, chunk_id)` 保存 `revision / point_kind / enabled / deleted / content / source_links / asset_ids / origin / input_sha256`。原始解析 payload 仍在不可变 artifact，public 不返回私有定位。
- `KnowledgeMutation` 保存 `operation_id / document_id / idempotency_key / command / expected_target_revisions / state / candidate_version_id / result / error_category`；请求受理和最终发布可分别查询。`state` 为 `queued / running / applied / partial / failed / conflict`，partial 只用于多目标结果。
- `KnowledgeIngestionJob` 保存每个 attempt 的 `generation: UUID`、`cancel_requested_at`、`started_at / finished_at` 与日志身份。阶段保留当前实际处理阶段，移除确认，增加 `cancel_requested / canceled`；UI 主状态从当前 task / published version 投影，不用前端 timer 推进。
- `KnowledgeSourceLink(page_index: int | None, bbox: tuple[float,float,float,float] | None, coordinate_space: str | None)`；页索引为 0-based，显示时 +1，跨页使用链接数组。没有坐标就没有 bbox，没有来源就空数组。
- `KnowledgeChunkContent` 按七类判别：文本 / 代码 / 辅助用实际文字与已有结构；图片只有 asset IDs 和存在的 caption / footnotes / recognized text；图表有 asset IDs 与实际 HTML / caption / footnotes；表格有实际 HTML / caption / footnotes / 可选图像；公式有实际 LaTeX / math type / 可选图像。列表层级和 inline 信息在当前 typed content / 来源关系中保留，纯图允许无文本。全部 `extra=forbid`，实际可编辑字段由 `editable_fields` 返回，patch 只能作用于这些字段。
- `KnowledgeChunkView` 含 `chunk_id / version_id / revision / point_kind / enabled / content / content_asset_id / source_links / editable_fields / origin`；content 与 content_asset_id 恰有一个有效。大 HTML / 文本用该版本的受控 JSON 内容资产读取，不在 100 条列表 DTO 中塞满全部正文，也不截断存储内容。`KnowledgeChunkPage` 含 `knowledge_base_id / document_id / version_id / items / total / filtered_total / page / page_size / facets`。
- `KnowledgeOperationView(operation_id, state, items, published_version_id, error_category)`；`items` 含逐目标 applied / skipped / conflict / failed 和安全原因。没有最终结果不表示成功。
- `KnowledgeAssetView(asset_id, media_type, size_bytes, sha256)`；`KnowledgePreviewView(status: ready|unavailable, kind: pdf|image|html|none, asset_id, page_count, reason)`。asset ID 是业务 UUID，不是文件 key、路径或任意 URL。
- 现有库名 `1..120`、文档展示名 `1..255` 约束继续来自 schema；不新增必填分块标题。页容量只允许 `10 / 20 / 50 / 100`。

### 2.2 后端函数与客户端方法

| Owner               | 精确接口与使用者                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `classification.py` | `classify_content(content_type: str, *, output_format: str, subtype: str                                                                                                                                                                                                                                                                                                                                                                                                                       | None = None) -> PointKind`；normalize / 手工创建校验使用                                    |
| `KnowledgeService`  | `get_base_order() -> KnowledgeBaseOrderView`；`reorder_bases(command: KnowledgeBaseOrderCommand, idempotency_key: UUID) -> KnowledgeBaseOrderView`；`patch_document(base_id: UUID, document_id: UUID, command: KnowledgeDocumentPatch, idempotency_key: UUID) -> KnowledgeDocumentDetailView`。OrderView 的 `order_revision` 为当前完整有序库 ID 的 SHA256；PUT 带 expected_order_revision，短目录事务核对完整 ID 集合与摘要，不增一份前端顺序 authority                                       |
| `KnowledgeService`  | `list_chunks(base_id: UUID, document_id: UUID, query: KnowledgeChunkQuery) -> KnowledgeChunkPage`；`submit_chunk_mutation(base_id: UUID, document_id: UUID, command: KnowledgeChunkMutationCommand, idempotency_key: UUID) -> KnowledgeOperationView`；`get_operation(operation_id: UUID) -> KnowledgeOperationView`                                                                                                                                                                           |
| `management.py`     | `admit_chunk_mutation(session: AsyncSession, *, base_id: UUID, document_id: UUID, command: KnowledgeChunkMutationCommand, idempotency_key: UUID) -> KnowledgeMutation`；只持久化 / 校验目标，由 service 在提交后 enqueue                                                                                                                                                                                                                                                                       |
| `revisions.py`      | `KnowledgeRevisionPublisher(session_factory, artifact_root: Path, integrations: KnowledgeIntegrations).run_revision(operation_id: UUID) -> None`；`try_publish_revision(session: AsyncSession, *, operation_id: UUID, expected_current_version_id: UUID                                                                                                                                                                                                                                        | None, candidate_version_id: UUID) -> bool`；同一 worker 调用绑定实例，无模块全局连接 / 状态 |
| `KnowledgeService`  | `cancel_ingestion(job_id: UUID, idempotency_key: UUID) -> KnowledgeIngestionView`；保留并更新 `retry_ingestion(job_id: UUID) -> KnowledgeIngestionView`                                                                                                                                                                                                                                                                                                                                        |
| `assets.py`         | `resolve_asset(session: AsyncSession, *, base_id: UUID, document_id: UUID, version_id: UUID, asset_id: UUID) -> ResolvedKnowledgeAsset`；结果仅给 API / Tauri trusted code，含私有可读 locator                                                                                                                                                                                                                                                                                                 |
| `previews.py`       | `prepare_preview(store: ArtifactStore, ids: ArtifactIds) -> KnowledgePreviewView`；真实来源 / 合格完整派生产物生成，不能从所选分块重排全文                                                                                                                                                                                                                                                                                                                                                     |
| Worker              | 沿用 `enqueue(task_id: UUID) -> None`；dispatcher 在同一持久化域区分 ingestion 与 mutation，调用现有 pipeline 或 `run_revision`，不新增 worker 实例                                                                                                                                                                                                                                                                                                                                            |
| `KnowledgeClient`   | `getKnowledgeBaseOrder(options?)`、`reorderKnowledgeBases(request)`、`patchKnowledgeDocument(baseId, documentId, request)`、`listKnowledgeChunks(baseId, documentId, query, options?)`、`mutateKnowledgeChunks(baseId, documentId, command)`、`getKnowledgeOperation(operationId, options?)`、`cancelKnowledgeIngestion(jobId)`、`getKnowledgeDocumentInfo(baseId, documentId, options?)`、`getKnowledgePreview(baseId, documentId, versionId, options?)`；request / response 直接来自生成类型 |
| `KnowledgeClient`   | `getKnowledgeAssetRequest(baseId, documentId, versionId, assetId) -> { url, headers }` 只构造当前受控 API URL / 内存 public 鉴权，供 PDF.js Range；`readKnowledgeAsset(baseId, documentId, versionId, assetId, options?) -> Promise<Response>` 校验状态 / 媒体 headers 后流式消费，供图片 / HTML。不得把 header 写进 query、HTML、日志或存储                                                                                                                                                   |
| Native              | `save_knowledge_document(knowledge_base_id, document_id, version_id)`；`pick_knowledge_chunk_image(knowledge_base_id, document_id, idempotency_key)`。所有 ID 为 UUID 字符串，保存目的路径 / 本机选择路径不进入 IPC 参数或返回值                                                                                                                                                                                                                                                               |

HTTP 使用现有 `/api/v1` 前缀，新增路径固定如下；静态 `/knowledge-bases/order` 必须先于库 UUID route 注册。

| 方法      | public 路径                                                                                  | 结果                                              |
| --------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| GET / PUT | `/knowledge-bases/order`                                                                     | 当前完整顺序 / 带摘要条件的原子重排               |
| PATCH     | `/knowledge-bases/{base_id}/documents/{document_id}`                                         | 展示名 / 文档启用资格                             |
| GET       | `/knowledge-bases/{base_id}/documents/{document_id}/info`                                    | 安全文档信息和任务日志                            |
| GET       | `/knowledge-bases/{base_id}/documents/{document_id}/chunks`                                  | typed query 分页 / facets                         |
| GET       | `/knowledge-bases/{base_id}/documents/{document_id}/previews/{version_id}`                   | 完整来源预览元信息                                |
| GET       | `/knowledge-bases/{base_id}/documents/{document_id}/versions/{version_id}/assets/{asset_id}` | 受控媒体 / JSON 内容资产，支持合格 Range          |
| POST      | `/knowledge-bases/{base_id}/documents/{document_id}/chunk-mutations`                         | 新增 / 修改 / 启停 / 删除 / 批量，202 + operation |
| POST      | `/knowledge-bases/{base_id}/document-batch-operations`                                       | 文档批量命令，202 + operation                     |
| GET       | `/knowledge-operations/{operation_id}`                                                       | 权威进度 / 逐项最终结果                           |
| POST      | `/knowledge-ingestions/{job_id}/cancel`                                                      | 当前取消结算状态                                  |

原重试 / 删除路由保留当前职责、替换新 contract；旧 confirm route 删除。内部手工资产 intake 固定为 `POST /api/internal/v1/knowledge-bases/{base_id}/documents/{document_id}/image-intakes`，只接受 Tauri principal 和原生挑选的文件路径 / 幂等身份，路径不进入 public response。Agent router 仍只读检索。

### 2.3 一致性选择（本计划锁定）

1. 文档 enable 是 PostgreSQL 业务资格；新 snapshot 只选择 enabled 文档，不逐条修改其分块设置。document revision 进入 snapshot 校验，过期检索不得以旧资格伪装新请求。
2. 分块内容 / 新增 / 启停 / 删除生成文档候选版本；禁用分块和 tombstone 在版本清单中保留，但不进入新版本有效索引。这样不原地改写已发布 point，也不把 UI 更改与旧向量混用。未变化输入按现有 profile + input hash 复用已验证表示；启停不为未变正文重复付费生成 embedding。
3. 不同目标可并发准备。发布只在短事务内 CAS current-version；CAS 失败时比较各目标 revision。目标未被他人更改则在最新版本上重放本命令，携带其他已提交结果、复用仍有效的缓存并新建候选；目标被改则返回 conflict。网络 / embedding 期间不持数据库文档锁。
4. 删除最后一个分块 / 全部禁用是合法管理版本：coverage 记录明确的 excluded-by-user 原因、期望有效 point 数为 0，不以初次解析“空输出”规则错误拒绝；初次解析仍严格检查完整性。
5. mutation 接纳、队列重启和外部结果未知都由持久化 operation + 幂等 key 恢复；同 key 不同 command hash 为冲突，不能重复新增。

---

## 3. 任务依赖

```text
1 实际产物资格
  → 2 新模型与定向清理工具
  → 3 typed contract / 生成链
  → 4 自动处理与取消
  → 5 七类 / 表示 / coverage
  → 6 修订与管理发布
  → 7 安全资产与完整预览
  → 8 文档操作 / 下载资格 / 删除
  → 9 Native 文件能力
  → 10 Frontend client 与 hooks
  → 11 总览 / 导航
  → 12 共用控件 / 提示
  → 13 库内文档 / 来源 / 状态
  → 14 完整原文阅读
  → 15 分块列表 / 编辑 / 管理
  → 16 浏览器交互与视觉
  → 17 集成、真实资格、原生与文档收口
```

7 可在 6 完成 contract 后准备，11 / 12 可在 10 后分别实施；共享 schema、目录 / 当前版本和生成物不能并行改写。默认按上述顺序，避免混入两套接口。

### Task 1: 锁定实际 MinerU 输入 / 产物与分类资格

**Files:** Modify API `tests/compatibility/knowledge/test_mineru_contract.py`、`test_representative_corpus_live.py`、`README.md`、`tests/fixtures/knowledge/{mineru-boundaries,fixture-manifest}.json`；Create `tests/fixtures/knowledge/mineru-content-types.json`、`tests/unit/modules/knowledge/test_classification.py`、`src/modules/knowledge/classification.py`。

**Interfaces:** Consumes 当前 SDK / policy / 输出文档；Produces `classify_content(...) -> PointKind` 的完整当前映射、资格矩阵和 `fixture-manifest.json` 中的 producer / format / page-coordinate / optional-field / preview 证据。此任务不改变实际索引。

- [x] 核对安装的 `mineru-open-sdk`、当前 configured model / 输出格式及官方 output source；用现有无敏感 DOC/DOCX/PPT/PPTX/XLS/XLSX/PDF / 图片 / HTML 样例记录实际产物字段与完整预览形式。public 云 API 身份不冒充内部引擎版本。缺少真实输出资格时将本 gate 记为未通过，不进入 normalize 改写。
- [x] 写 `test_classification_covers_qualified_types`：对 16 种顶层类型逐项 `assert result == expected_kind`，对 simple/complex table、reference list、inline span / caption 父子关系检查不重复成为独立类别；纯图的 `text is None`。
- [x] API 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_classification.py -q`，确认缺少新映射 / 七类约束导致预期 red，不把导入环境损坏当作 red。
- [x] 实现 `classify_content(...)` 的唯一映射，不能新增 unknown / 泛化旧 alias fallback。
- [x] 将资格案例补齐纯图片、空 seal_content、图表 image-only / HTML、合并表格、公式 image-only、五类辅助、跨页 / 缺 bbox。输出格式只适配已核定 producer，保存原始字段含义，不提交真实 ZIP 或凭据。
- [x] 同命令应全通过；执行现有 provider opt-in 资格测试时仅用合成输入，记录每个输入家族 ready / unavailable 的预览事实及缺口，不能用原型 SVG 当云产物证据。更新资格 README，检查任务 diff。

### Task 2: 新模型、单 head DDL 与不备份的开发数据清理

**Files:** Modify API `src/modules/knowledge/{models,enums,crud}.py`、`tests/unit/modules/knowledge/test_schemas.py`、`tests/integration/knowledge/test_knowledge_migrations.py`、`test_knowledge_security.py`；Create `migrations/versions/NNNN_replace_knowledge_model.py`、`scripts/reset_knowledge_dev_data.py`。

**Interfaces:** Produces 2.1 的 identities / chunk versions / mutation / attempt 字段，以及 `reset_knowledge_dev_data(settings: Settings, *, execute: bool) -> ResetReport`；report 只有资源归属核对结果与删除数量，不包含秘密或文件备份。

- [x] 写 `test_reset_only_knowledge_and_preserves_workspace_attachment_sentinels`，在 disposable DB / tmp artifact / vector double 预置三类数据，断言 `knowledge_count == 0`、无关 sentinel hash 不变、`backup_files == []`。路径测试包含 junction / 越界根，须拒绝执行而非递归删除。
- [x] 写 `test_current_knowledge_schema_has_one_head_and_no_confirmation_columns`：空库升级和升级到当前结构可用；没有旧确认字段，新唯一键 / FK / revision 约束生效。移除保留旧知识库测试数据的旧断言，继续保留 Workspace / 附件保护断言。
- [x] API 运行 `uv run --frozen pytest tests/integration/knowledge/test_knowledge_migrations.py tests/integration/knowledge/test_knowledge_security.py -q`，新断言应先失败。
- [x] 实现新模型与 DDL；编号按执行时 head 分配，不重写共享历史，不增加旧模型分支。此任务先增新模型所需类型；旧确认枚举和 unknown 的符号在 Task 4 / 5 与全部调用点同时移除，避免先删枚举导致其他模块导入失败。这不是为旧客户端保留兼容，整体切换前不发布。
- [x] 实现定向清理工具：默认仅核对目标，`--execute` 才删除；读取 API 自己的 settings / 固定 knowledge table allowlist、已解析且归属匹配的 artifact root 与专用 collection。拒绝任意路径 / 任意 DB 参数。要求应用写入已停止；不杀用户进程，不创建 dump / snapshot / 导出 / archive。
- [x] 在隔离环境使测试全通过，证明重复清理幂等、半途失败可重跑、无关数据不变。正式开发目标清理安排在 Task 17 的切换窗口，当前只交付已验证工具与新结构。同步 API architecture 的模型目标 / 测试说明，检查本任务 diff。

### Task 3: 公共 / 内部 typed contract 与 TS / Rust 同源生成

**Files:** Modify API `src/modules/knowledge/{schemas,enums,routes,internal_routes,service,exceptions}.py`；Create API `scripts/export_knowledge_openapi.py`、`schema/knowledge-{public,internal}.openapi.json`。Create Desktop `scripts/generate-knowledge-contracts.mjs`、`src/lib/api-server/knowledge-contract.generated.ts`、`knowledge.schema.generated.json`；Modify `knowledge-contract.ts`、其既有测试及 `package.json` / lock；Create Native `src/knowledge/api_contract_generated.rs`，Modify `types.rs` / `mod.rs`。

**Interfaces:** Produces 2.1 类型及 2.2 route / method 命名。保留既有安全 DTO 角色边界；新增管理请求不能从 HTTP 注入 locator / asset path / 任意类别字段。

**固定测试名与关键断言：** `test_chunk_command_rejects_immutable_metadata`：`assert status == 422`；`test_public_schema_has_no_private_locator`：`assert private_fields.isdisjoint(public_fields)`；TS `rejects retired confirmation fields`：旧 DTO 不通过 runtime validation。

- [x] 写 contract red tests：`assert page_size in {10,20,50,100}`；纯图创建合法、现有 pure-image patch 虚构 `description` 拒绝；已有对象修改 `point_kind / source_links` 拒绝；旧 confirm route 为 404；public schema 不含 raw path / internal credential 字段。
- [x] API 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_schemas.py -q`；Desktop 运行 `pnpm test -- --runTestsByPath src/lib/api-server/__tests__/knowledge-contract.test.ts`，确认新类型和旧字段移除断言先失败。
- [x] 在 `schemas.py` 定义 2.1 的有判别 typed content / query / command / operation / asset / preview；在现有 router 注册新资源和请求身份。route 仍薄，业务由 service owner 接纳；未有对应 processor readiness 时返回真实 unavailable，不受理永远不会执行的命令，也不返回模拟成功。
- [x] exporter 从实际 routers / Pydantic 导出 schema，不启动服务或读取密钥。Desktop generator 沿用 openapi-typescript / AJV；Rust 类型由 JSON Schema 经 qualified `quicktype-core` 生成，不能手抄枚举。只对 Native 消费子集生成 Rust，internal 路径请求不生成 WebView 调用能力。
- [x] 添加 `generate:knowledge-contracts / check:knowledge-contracts` 命令，锁定 dev dependency。运行 API `uv run --frozen python scripts/export_knowledge_openapi.py`，Desktop `pnpm run generate:knowledge-contracts`，再分别 `--check` / `pnpm run check:knowledge-contracts`；同一输入两次输出相同，手改生成产物必须使 check 失败。Rust / TS 使用 generated types 后原旧字段没有兼容 alias，检查任务 diff。

### Task 4: 上传即处理、无确认门和可恢复取消

**Files:** Modify API `service.py`、`ingestion/{pipeline,worker,checkpoints}.py`、`composition.py`、`interfaces/api/dependencies.py`、`infrastructure/app_factory.py`、`tests/unit/modules/knowledge/{test_pipeline,test_checkpoints,test_knowledge_service}.py`、`tests/integration/knowledge/{test_ingestion_recovery,test_local_file_ingestion_api,test_url_ingestion_api}.py`；Delete `test_pdf_confirmation.py`，Create `test_pdf_auto_processing.py`。

**Interfaces:** Produces `cancel_ingestion(job_id, idempotency_key)`、更新的 `retry_ingestion(job_id)`，checkpoint generation / cancel guard；保留 `enqueue(UUID)`，不新建另一队列服务。

**固定测试名与关键断言：** `test_cancel_wins_before_publish`：`assert current_version_id is None`；`test_retry_invalidates_previous_generation`：`assert new_generation != old_generation` 且旧完成结果不 publish。

- [x] 写 red 测试 `test_six_segments_start_without_confirmation`：`segment_count == 6` 仍可自动推进；`assert "awaiting_confirmation" not in stages`。替换旧专属确认测试，保留分段 overlap / 页归属 / coverage 断言。
- [x] 写竞争测试：`cancel_requested` 回执后 provider 完成不能 publish；已发布后取消返回已完成事实；重试换 generation；重复 cancel / retry key 不重复外部提交；重启恢复不捞起 canceled / deleted job。
- [x] API 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_checkpoints.py tests/unit/modules/knowledge/test_pipeline.py tests/integration/knowledge/test_pdf_auto_processing.py tests/integration/knowledge/test_ingestion_recovery.py -q`，确认新增行为失败。
- [x] 移除 service 的五段门及所有 confirm consumer，source 受理事务后自动 enqueue；每次保存 checkpoint / 提交 vector / publish 前匹配 task generation 和取消 / 删除资格。日志保存真实阶段和安全原因；若 provider 无取消 API，撤销发布资格并完成本地结算，不假称外部请求已撤回。进度未知用 null / indeterminate，不用模拟 timer。
- [x] 运行上面的 focused 集合应全通过；核对外部超时为未知结果时按幂等身份先查询，取消中可重启恢复。同步 API architecture / Frontend AGENTS 中旧确认职责及 testing 文档，检查任务 diff。

### Task 5: 七类规范化、真实表示与完整 coverage

**Files:** Modify API `ingestion/stages/{parse,normalize,chunk,embed,indexing,coverage}.py`、`ingestion/pipeline.py`、`integrations/{mineru,qdrant}.py`、`classification.py`；Tests 现有 `test_normalize.py / test_chunk.py / test_indexing.py / test_coverage.py / test_qdrant_integration.py`、`integration/knowledge/test_qdrant_indexing.py` 及现有 fixtures。

**Interfaces:** Consumes Task 1 qualified mapping / Task 2 identity；Produces content-aware `KnowledgeChunk` 与 point builder。流水线的 derived text `content: str | None`、`token_count >= 0`（纯图为 0），另有 `editable_content: KnowledgeChunkContent` 保留实际结构；public `KnowledgeChunkView.content` 映射 editable_content。七类以 logical chunk 明确指定，不由 `related[0]` 推断。

**固定测试名与关键断言：** `test_image_only_has_visual_without_text_vectors`：`assert text_dense_ids == text_sparse_ids == set()` 且视觉 ID 覆盖纯图；`test_mixed_kinds_do_not_merge`：两类别各有独立 logical chunk。

- [x] 写参数化 red 测试：16 类映射均覆盖；纯 image / 空识别 seal / image-only formula 不调用 text embedding；表格 rowspan / colspan、list 层级、inline span 和全部跨页区域保留；caption 不重复索引；混类别输入不能并成同一 chunk。
- [x] 写 `test_zero_enabled_points_is_valid_only_for_explicit_management_exclusions`：初次空解析仍失败；管理版本最后删除 / 全禁用有明确 ledger exclusions 可发布；`chunk_count` 包含禁用、不含 tombstone。
- [x] API 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_classification.py tests/unit/modules/knowledge/test_normalize.py tests/unit/modules/knowledge/test_chunk.py tests/unit/modules/knowledge/test_indexing.py tests/unit/modules/knowledge/test_coverage.py -q`，确认预期的分类 / 表示缺口。
- [x] 按当前 producer 实现规范化和分块，修改 embed / index / CoverageGate 中“所有 chunk 都必须有 dense / sparse”的旧假设：按真实输入分别计算 expected vector membership，每个可检索 enabled chunk 至少一个已验证表示；无资格输入是明确 coverage 错误。保留三路模型 / 维度 / tenant 约束，删除 unknown 和首块分类路径。
- [x] 同集合及 `uv run --frozen pytest tests/integration/knowledge/test_qdrant_indexing.py -q` 应通过；点数与逻辑分块数分别验证，原始产物 hash 不随标准化 / 用户修订变化。更新 fixtures README 和 API architecture，检查任务 diff。

### Task 6: 持久化管理命令、候选修订与目标级并发

**Files:** Create API `management.py`、`revisions.py`、`tests/unit/modules/knowledge/{test_management,test_revisions}.py`、`tests/integration/knowledge/{test_knowledge_management_api,test_knowledge_revision_concurrency}.py`；Modify service / CRUD / models / worker / pipeline、`retrieval/{snapshot,coordinator,contracts,evidence}.py`。

**Interfaces:** Produces `admit_chunk_mutation(...)`、`run_revision(operation_id)`、`try_publish_revision(...)`、`list_chunks(...)`、`submit_chunk_mutation(...)`、`get_operation(...)`；全部操作使用目标 revision / idempotency 身份，其他任务不得复制 publisher。

**固定测试名与关键断言：** `test_idempotent_chunk_create_returns_same_operation`：`assert first.operation_id == second.operation_id` 且只一条新身份；`test_rebase_keeps_other_committed_targets`：最终 manifest 的 A / B 都等于各自新值。

- [x] 写 red 集成测试：相同 key 同 body 返回同 operation；相同 key 不同 body 409；同 chunk 旧 revision 409；不同 chunk A/B 并发后两项内容均保留；provider failure 不切 current-version；重启不重复新增。
- [x] 写 `test_rebase_keeps_other_committed_targets`：A 先 publish、B 的 CAS 失败但 B 目标未变，B 重放后 A/B 都在新 manifest；若 A/B 改同一目标，较旧请求冲突，不能 silently last-write-wins。覆盖 edit vs delete / reparse / enable，以及全部 disabled / 删除最后一项。
- [x] API 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_management.py tests/unit/modules/knowledge/test_revisions.py tests/integration/knowledge/test_knowledge_revision_concurrency.py -q`，新行为应先失败。
- [x] 先持久化目标级 mutation，再由同一 worker 准备候选 / 合格向量 / 资产 / ledger；最后短事务 CAS current-version 与 operation result。CAS 失败按 2.3 重放或冲突，过期候选只清理自己的 scope；不能在网络调用期间持文档 DB 锁，也不能把未发布草稿混入列表或检索。
- [x] 新 snapshot 校验文档 enabled / revision，分块资格由当前不可变版本的有效 point 集合决定；保留旧版本证据，不原地改历史正文。运行上述测试及 `test_retrieval_snapshot.py` 应通过；failure / partial 结果逐项准确，日志安全可恢复。同步 API architecture，检查任务 diff。

### Task 7: 版本绑定的安全资产、Range 与完整预览

**Files:** Create API `assets.py`、`previews.py`、`tests/unit/modules/knowledge/{test_assets,test_previews}.py`、`tests/integration/knowledge/test_knowledge_assets_api.py`；Modify routes / service、`artifacts/{store,manifest}.py`、现有 `src/infrastructure/middleware.py` 的 CORS 配置。

**Interfaces:** Produces `resolve_asset(...) -> ResolvedKnowledgeAsset`、`prepare_preview(store, ids) -> KnowledgePreviewView`、`KnowledgeClient` 所需 preview / asset routes。保存原件、预览资产、缩略图使用不同 purpose，不互相冒充。

**固定测试名与关键断言：** `test_asset_scope_rejects_cross_document_uuid`：`assert status == 404`；`test_asset_range_is_exact`：`assert body == source[start:end+1]`；`test_preview_covers_unselected_pages`：页清单含全部来源页。

- [x] 写 red 测试：跨库 / 跨文档 / 跨版本 UUID 引用拒绝；目录 DTO 无 locator；Range 返回 206、正确 Content-Range、不可满足范围为 416；原件下载 SHA 与保存 source 一致；unknown locator 不变成任意文件读取。
- [x] 写 preview 测试：完整 PDF 页数包含所有页、图片资产正确；合格 Office / 网页完整 HTML 关联全部内容而非仅当前 chunk；缺合格完整预览返回 unavailable + 下载能力，不伪造分页或重排分块冒充原件。
- [x] API 运行 `uv run --frozen pytest tests/unit/modules/knowledge/test_assets.py tests/unit/modules/knowledge/test_previews.py tests/integration/knowledge/test_knowledge_assets_api.py -q`，确认预期 red。
- [x] 实现 scoped lookup、验证的相对定位和 bounded streaming；HTML 预览无脚本 / 表单 / 外部导航权限，媒体响应设置适用 CSP / nosniff / Content-Disposition。本地图片改写为版本 scoped `data-asset-id`，不内嵌 token / 路径；前端通过授权读取转换 blob URL，禁止浏览器对无鉴权 img src 暗中 401 或自动抓外链。只对白名单 loopback API 开放必要 Range header / exposed response headers，不把 CORS 扩大为任意源。
- [x] focused 全通过；Task 1 的来源家族都有真实 ready / unavailable 事实。将 MIME、source vs derived、可用页锚及无坐标行为记录到 API architecture / compatibility README；不新增未登记 converter 进程，检查任务 diff。

### Task 8: 文档管理、目录顺序、批量结果与删除结算

**Files:** Modify API `routes.py / service.py / crud.py / deletion.py / management.py / exceptions.py`，现有 `test_knowledge_catalog_api.py / test_knowledge_deletion.py / test_knowledge_service.py` 和 Task 6 管理 API tests。

**Interfaces:** Produces `reorder_bases(...)`、`patch_document(...)`、document batch operations；现有 deletion view 继续表示真实删除阶段，不把 mutation 和 deletion 的结果混为一个乐观成功布尔值。

**固定测试名与关键断言：** `test_reorder_conflict_leaves_full_order_unchanged`：`assert status == 409` 且 order 等于旧完整顺序；`test_document_enable_keeps_chunk_choices`：分块个人 enable 标志逐项不变。

- [x] 写 red 测试：原子全局排序失败不留半套 order；搜索过滤子集不得覆盖全局手动顺序；改名不改 MIME / 上传时间；启用文档不覆盖分块 flag；未发布文档不能启用。
- [x] 写 batch / deletion 测试：只更新命令中 ID；一项失败不污染其他项；清理知识库只影响目标 tenant；进行中的 attempt / revision 不能在删除后发布。删除原件副本不删除外部原始选择文件。
- [x] API 运行 `uv run --frozen pytest tests/integration/knowledge/test_knowledge_catalog_api.py tests/integration/knowledge/test_knowledge_deletion.py tests/integration/knowledge/test_knowledge_management_api.py -q`，确认预期 red。
- [x] 实现带 revision 的排序 / 文档事务、journaled cleanup 与信息投影：真实类型、大小、来源、上传时间、开始 / 耗时、分块数、当前状态、最近任务及安全日志，不增加创建者。batch 下载为逐文档保存资格 / 结果，无法提供原件时明确 failed / skipped，不下载截图或 Markdown 充当原件。
- [x] 同测试全通过，重复删除 / 网络超时先查询 operation / deletion，不盲目重发；更新 API architecture 和 contract 产物，检查任务 diff。

### Task 9: 原生保存、手工图像 intake 与权限接线

**Files:** Modify Native `src/knowledge/{mod,commands,dialog,client,types}.rs`、`src/lib.rs / build.rs / capabilities/default.json`、`tests/knowledge_commands.rs`；Generate `permissions/autogenerated/{save_knowledge_document,pick_knowledge_chunk_image}.toml`；Modify Desktop `lib/desktop/knowledge.ts` 与其既有测试。必要 reqwest feature 只改 Native Cargo 文件。

**Interfaces:** Produces `save_knowledge_document(...) -> KnowledgeSaveOutcome`，outcome 为 `saved / canceled / failed` 且无目的路径；`pick_knowledge_chunk_image(...) -> KnowledgeImageIntakeOutcome`，accepted 时只有 scoped asset view。API internal intake 仍校验 bytes / MIME / scope。

**固定测试名与关键断言：** Rust `save_cancel_does_not_fetch`：`assert_eq!(fetch_calls, 0)`；`interrupted_save_does_not_replace_existing_file`：目的文件 hash 保持旧值，partial 被清理；`download_default_name_cannot_escape_destination`：来源名中的分隔符 / Windows 保留名不能控制目录；TS `never returns native paths`：IPC DTO 不含路径。

- [x] 写 port red tests：保存对话框取消不发字节请求；错误版本 / 越域 / 非受控 URL 无法下载；中断只清自己的 partial，不覆盖原文件；成功核对源 SHA；选图响应不含 PathBuf / token / endpoint。
- [x] Native 运行 `cargo test --test knowledge_commands`，确认新 command 的预期 red。
- [x] 用现有 dialog / client ports 实现窄保存 / intake：目的路径只在 Native 内存，来源只由业务 IDs 构造固定 API endpoint；流式写入同目录临时文件、核验后落盘，实际覆盖语义遵循原生确认，不自动覆盖其他文件。
- [x] 注册两个 command 与对应窄权限，更新生成文件；`dragDropEnabled: false` 不动，WebView 不得到 general fs / shell。native Rust DTO 直接使用 Task 3 生成类型，删除确认 enum / field / 校验。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/lib/desktop/__tests__/knowledge.test.ts`；Native `cargo test --test knowledge_commands` 应通过。模拟 dialog / transport 是 port 证明，实际 Windows 保存另在 Task 17 验收。
- [x] 同步 Tauri AGENTS / engineering 和 Desktop architecture 的窄职责，核对 command、build manifest、capability、TS adapter、Rust generated contract 五处一致，检查任务 diff。

### Task 10: 单一 Frontend client / hooks 与目标级 mutation

**Files:** Modify Desktop `lib/api-server/{knowledge-client,knowledge-contract}.ts`、现有 `use-knowledge-{catalog,detail,ingestions}.ts` 和其测试；Create `hooks/use-knowledge-chunks.ts` / `__tests__/use-knowledge-chunks.test.tsx`；Modify `knowledge-page.tsx` 组合数据入口。

**Interfaces:** Produces `useKnowledgeChunks(baseId: string | null, documentId: string | null, query: KnowledgeChunkQuery)` 返回 `phase / page / pendingById / errorById / reload / mutate`；`mutate(command) -> Promise<KnowledgeOperationView>` 只在 operation 终态结算。已有 hooks 扩展方法名对应 2.2，不新增 store / provider。

**固定测试名与关键断言：** TS `isolates overlapping target operations`：`pendingById.has(A)` 不影响 B；`ignores previous document responses`：切到 B 后迟到 A 不改变 `page.documentId`；`reconciles unknown operation outcome`：重查原 ID，不发第二条 mutation；`loads large page content through scoped assets`：100 条大表格列表不突破 metadata budget，逐条读到的正文与完整原值一致。

- [x] 写 red tests：两个目标并发互不禁用，A 失败只回退 A；B 成功不被 A 迟到结果覆盖；unknown result 重新查询同 operation，换库 / connection 后旧结果忽略；切页只 abort 读取，不取消服务端任务。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/hooks/__tests__/use-knowledge-chunks.test.tsx src/hooks/__tests__/use-knowledge-ingestions.test.tsx src/lib/api-server/__tests__/knowledge-client.test.ts`，确认 red。
- [x] client 全部 response runtime validation 使用 generated schema；文档目录 metadata 请求保留既有合理边界，资产采用单独流式 / Range 通道而非受 1MiB JSON metadata 限制。UUID 构造 route，禁止任意 URL / locator。新 HTTP 错误保留 owner/category，不泄露 body。
- [x] hooks 以 `(connection, baseId, documentId, versionId, requestGeneration)` 匹配响应；按稳定 ID 记录 pending，保留无关选择 / 草稿。把 202、applied、partial、conflict 明确映射给调用方；移除 confirm client / hook 方法，不保留旧字段解析。
- [x] 新旧相关 hooks / client / contract tests 全通过，`pnpm run check:knowledge-contracts` 通过；`knowledge-page.tsx` 只组合，不承载第二份后台任务事实。更新 Frontend engineering，检查任务 diff。

### Task 11: 卡片总览、手动顺序与三级导航

**Files:** Modify Desktop `knowledge-page.tsx`、`catalog/{knowledge-list,knowledge-form-dialog,knowledge-empty-state}.tsx`、`detail/knowledge-header.tsx`、`__tests__/knowledge-page.test.tsx`；Create `catalog/__tests__/knowledge-list.test.tsx`。

**Interfaces:** `KnowledgeList` 消费库投影、sort / query / selected 状态及 `onReorder(orderedIds, expectedOrderRevision)`；复用现有 `/knowledge`，query 使用 `base / document` 的有效 UUID；版本来自 API 当前已发布快照，不从 URL 指定历史版本。source callback 来自 Task 10，不在组件内 raw invoke。

**固定测试名与关键断言：** TS `restores list context on back`：query / order / scroll 回到进入前值；`starts drag only after long press`：419ms 未抓起、420ms 抓起；`keeps manual order when searching`：过滤期间无 reorder 请求。

- [x] 写 red tests：总览→库→文档→返回恢复搜索 / 排序 / scroll；非法 base 或不属于该库的 document 不打开别人的内容；标题数是全库数量，不随搜索误变；长名称、中文 IME 搜索不触发误保存。
- [x] 写排序 / 拖动断言：420ms 长按才抓起；按钮事件不抓卡片；drop 后发送完整顺序；失败恢复；非 manual 或过滤中不重写全局 order。Space 抓取、方向键移动、Enter 放下、Esc 取消有同等结果。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/components/knowledge/__tests__/knowledge-page.test.tsx src/components/knowledge/catalog/__tests__/knowledge-list.test.tsx`，确认预期 red。
- [x] 卡片图标 / 名称同排、hover / focus 出三点，菜单只有重命名 / 删除；去掉虚构描述。用 Pointer Events / pointer capture 和 Web Animations FLIP 做悬浮 / 让位 / 落下，尊重 reduced motion；drag 结束不误触 navigate。手动顺序通过 Task 8 持久化。
- [x] 复用 `knowledge-header.tsx` 的返回 / 标题组合，统一 Undo2 与样式，不新建 BackButton 包装。测试通过并同步 Desktop architecture / Frontend AGENTS 的导航参数，检查任务 diff。

### Task 12: 共用筛选、格式图标、弹窗与堆叠反馈

**Files:** Create Desktop `shared/{knowledge-filter,file-type-icon}.tsx`、`shared/__tests__/knowledge-filter.test.tsx`、官方 `ui/toast.tsx`、`public/file-icons/*`；Modify `shared/{delete-dialog,status-badge}.tsx`、现有 form / URL dialog 组合和 `knowledge-page.test.tsx`。必要全局 token 只改 `src/app/globals.css`。

**Interfaces:** `KnowledgeFilter({groups, value, onApply})` 使用 typed facets / applied selection、内部分离 draft；`FileTypeIcon({mimeType, filename})` 优先确认 MIME；官方 toast 操作 ID 是调用方 operation identity，不新建通知 runtime。

**固定测试名与关键断言：** TS `combines multiple types with states`：结果是 `(typeA OR typeB) AND state`；`updates only matching feedback id`：完成 A 不改变 B 文案 / 状态；`keeps confirmed mime after rename`：改后缀仍显示原确认类型。

- [x] 写筛选 red tests：同组 OR、跨组 / 搜索 AND；右侧数量按另一组计算；取消草稿不变已应用条件；清空 / 应用 / badge；文档与分块使用同一表现。复选、中文标签和零数量可用。
- [x] 在现有页面 test 加入三个并发 feedback IDs，断言新在前、各自 loading→success/error 只更新自己、无重复 operation toast；长队列仍可访问，reduced-motion 状态不丢信息。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/components/knowledge/shared/__tests__/knowledge-filter.test.tsx src/components/knowledge/__tests__/knowledge-page.test.tsx`，确认预期 red。
- [x] 在 Desktop 执行 `pnpm exec shadcn add toast`，通过现有 Base UI registry 添加组件，核对 CLI 文件归位及连带文件；附带文件若超出 spec 树先登记用途。保留官方 provider / viewport / dismiss 行为，不写第二套 Toast manager。
- [x] 复用官方公开 props / data 状态实现中上方三层紧凑、五条展开、连续过渡；图标复制真实 vscode-icons SVG 和 MIT / SOURCES。PDF / Office / 图片 / HTML 家族覆盖全部 16 扩展名，重命名不改 MIME 图标。
- [x] 弹窗统一 header/body/footer 和居中 / 内部滚动；保留必要披露、失败 / 删除后果，删除冗余说明。focused 通过，视觉 / 动效留 Task 16；更新 Design System 和资源来源记录，检查任务 diff。

### Task 13: 库内文档表、来源弹窗、状态与信息日志

**Files:** Modify Desktop `detail/{knowledge-header,document-table}.tsx`、`shared/status-badge.tsx`、`ingestion/url-dialog.tsx`、`__tests__/document-table.test.tsx`；Create `detail/document-info-dialog.tsx`；Rename source panel / test 为 source dialog / test；Delete `document-details-sheet.tsx`、`ingestion-list.tsx`、`oversize-dialog.tsx`、旧 ingestion-list test。

**Interfaces:** 文档表只用 Task 10 hooks 回调；InfoDialog 加载 `getKnowledgeDocumentInfo` 并按 task ID 续读日志；SourceDialog 用 Task 9 picker / 当前 policy / 现有 URL intake，选择完成即受理处理。

**固定测试名与关键断言：** TS `keeps status action info order`：三个子槽按 status / action / eye 排列；`keeps other document menu mounted`：更新 A 后 B 触发节点 identity 不变；`has no segment confirmation`：来源弹窗无旧提示 / 控件。

- [x] 写 red tests：八列固定顺序；名称 / 上传 / 更新排序；三点菜单恰重命名 / 下载 / 删除；toggle 在三点前；总量徽标 / hover / 行复选 / 批量五按钮正确；打开 info 不触发文档导航。
- [x] 参数化六种处理状态，断言状态词与圆点相邻、动作顺序为状态→取消/重试→眼睛，进度缺席仍保留槽；非完成文档名称打开信息。测试快速更改 A 的状态后，B 正在打开的菜单 / info 节点与选择保持。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/components/knowledge/__tests__/document-table.test.tsx src/components/knowledge/__tests__/source-dialog.test.tsx`，确认预期 red。
- [x] 页头顺序为库菜单→筛选→搜索→添加来源；删除旧数量 / 最近更新副标题。Info 显示真实元信息、底部真实日志，无创建者；查看历史日志不被更新强拉到底。来源弹窗居中，原生取消无错误 / 空记录，必要披露和服务端 policy 可读，无分段确认 hint。
- [x] 集成真实取消 / 重试 / 下载与逐项批量反馈，没最终回执不显示成功；status 参考 64px 行高、200px 状态列并在实际字体下验证固定槽。focused 通过，删除旧组件 / imports / 方法 / 专属断言，不留转发壳，检查任务 diff。

### Task 14: 完整原文阅读与可信定位

**Files:** Create Desktop `reader/{document-reader,source-preview}.tsx`、`reader/__tests__/document-reader.test.tsx`；Modify `knowledge-page.tsx`、`detail/knowledge-header.tsx`、`knowledge-client.ts` / 现有测试；触发 Desktop PDF.js / DOMPurify / KaTeX 依赖与 worker（spec 15.8），不增加独立预览服务。

**Interfaces:** `SourcePreview({preview, sourceLinks, activeChunkId, page, zoom, client})` 消费 Task 7 完整资产，不消费过滤后的 chunk 集合；`DocumentReader` 拥有左右展示联动，后端版本仍由 hook owner 决定。

**固定测试名与关键断言：** TS `keeps full source while chunks are filtered`：全部原文页入口仍存在；`locates page without inventing bbox`：跳页但无高亮矩形；`disposes prior pdf tasks`：旧 task.destroy / render.cancel 被调用，新文档不受旧结果影响。

- [x] 写 red 测试：27 条分块只显示 10 条时，左侧全部来源页仍可达；改变筛选不会移除原文页；点击跨页块保留全部高亮；缺 bbox 只翻页，未关联不猜坐标。换文档后迟到的 page / render task 不污染新预览。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/components/knowledge/reader/__tests__/document-reader.test.tsx src/components/knowledge/__tests__/knowledge-page.test.tsx`，确认预期 red。
- [x] 实现 SourcePreview：PDF.js 使用固定 API 的授权 asset URL / Range 和同版本本地 worker；核定的 6.4.299 已无旧 `isEvalSupported` 参数，不安装或运行 PDF scripting / action handler，不使用第三方在线 viewer 或裸路径。按需渲染可见页但全页导航可达，销毁旧 loading/render tasks / object URLs；缩放为 80% / 适合宽度 / 125%。坐标从记录的页尺寸 / coordinate_space 转换，不能把 normalized bbox 当像素。图片使用授权实际资产；HTML 预览经清洗放无执行权限 sandbox，`data-asset-id` 经 client 授权读取并替换 blob URL，不把鉴权写进 HTML，不加载外链。
- [x] 详情保留主侧栏，左右标题 / 工具两行对齐；第一行右侧筛选→搜索→新增，下一行选择所有 / 全文省略；左侧返回紧邻文件名，不加旧版本说明 / 底部定位状态栏。没有合格预览按 Task 7 不可用事实显示下载。
- [x] focused 全通过，production static build 能离线加载 worker / 字体 / 图标；资源无在线临时依赖。记录 preview 支持矩阵与 native WebView 待验项，检查任务 diff。

### Task 15: 七类分块列表、新增 / 编辑、分页与独立操作

**Files:** Create Desktop `reader/{chunk-list,chunk-content,chunk-editor-dialog}.tsx`、`reader/__tests__/chunk-editor-dialog.test.tsx`；Modify reader test / `use-knowledge-chunks.test.tsx`、现有 shared filter / reader 组合。

**Interfaces:** `ChunkContent({content, pointKind, displayMode, assetResolver})` 为列表和编辑预览唯一渲染入口；`ChunkEditorDialog({chunk?, allowedKinds, onCreate, onPatch})` 使用 Task 3 的 editable fields / generated command，不独立维护另一套分类 schema。

**固定测试名与关键断言：** TS `uses only 10 20 50 100 page sizes`：默认 10，选项恰四个；`does not require title for image only content`：无标题 / 虚构说明输入；`clamps only long text code auxiliary`：视觉四类无 clamp；`preserves unrelated selection after one delete`：仅目标 ID 移除。

- [x] 写 red tests：默认 10，选择 20 / 50 / 100 得到正确页量；只对三个类型的实际 overflow 省略，四种视觉 / 结构类型不截断；分块总数 / 筛选量 / checkbox 选择数分别准确。
- [x] 写内容 / 安全断言：纯图编辑没有 description/title input；印章空识别无正文；真实 HTML chart 才有 HTML 字段；表格 rowspan / colspan、列表层级、代码缩进、LaTeX 保留；HTML script / onerror / 外链、公式 `\\href` 不执行；未提供 asset 时不显示其他示例图。
- [x] 写并发 / 编辑断言：A toggle pending 时 B 可 edit/delete；A 失败不清 B 选择；删除只清目标；同目标重复保护；现有类型 / 来源只读；取消草稿不保存、无必填标题；新增默认启用，未关联来源合法，新图只走 Task 9 真实 intake。
- [x] Desktop 运行 `pnpm test -- --runTestsByPath src/components/knowledge/reader/__tests__/document-reader.test.tsx src/components/knowledge/reader/__tests__/chunk-editor-dialog.test.tsx src/hooks/__tests__/use-knowledge-chunks.test.tsx`，确认预期 red。
- [x] 实现真实 operation 接线与七类渲染 / 表单：DOMPurify 保留必要表格结构而移除 active 内容，KaTeX `trust:false`，原始代码仅作为文本展示；右侧中下方四项批量栏、当前页全选 / 部分选择、跨页 ID、过滤清理 / 排序保留。搜索 / 条件不被单项编辑重置。pending 后等 operation applied，冲突保留草稿和服务器事实，成功不得只改本地文本。
- [x] 上述 focused 全通过，所有分页值及七类字段例子实际覆盖，检查任务 diff。

### Task 16: 浏览器交互、布局与动效验收

**Files:** Modify Desktop `tests/e2e/knowledge-ingestion.spec.ts`；Create `knowledge-management.spec.ts`、`knowledge-reader.spec.ts`。复用当前 Playwright route fixture / knowledge flag，不新增 mock server runtime。只在已经登记的 owner 修复发现的问题。

**Interfaces:** Consumes 全套真实 public contract 形状的 deterministic fixture；Produces 生产构建 / 浏览器行为证据，不等于 native / live provider。

**固定场景名与关键断言：** Playwright `status geometry remains stable across mixed states`：切换前后各固定槽 x / 行高差不超过 1 CSS px；`toast stack preserves operation identity`：三个 ID 均存在且新在前；`reader leaves main sidebar available`：侧栏始终可见、可操作。

- [x] 编写浏览器场景：总览 / 库内工具栏落点接近；两处 Undo2 同轮廓；420ms 长按悬浮、邻卡让位和落下 / 键盘取消；菜单触发不导航；窗口 1280×840 与最小 820×620、浅 / 深主题无控件丢失。
- [x] 记录 queued / processing / canceling / failed / active / canceled 混合行的 bounding boxes，断言行高和 status / action / eye / 日期的 x 位置稳定；不能用关闭全部动画的截图替代动效检查。快速触发三项不同操作，检查 Toast ID / 前后顺序 / expand / reduced motion。
- [x] 覆盖全部七类及 16 解析来源示例、长文件名 / 表格 / 代码、空筛选、IME、缺坐标跨页、全禁用 / 删除最后条、返回与刷新、换文档请求乱序。fixture 资产是合成完整来源，不使用旧原型 bundle。
- [x] Desktop 运行 `pnpm run build`，再 `pnpm exec cross-env KNOWLEDGE_E2E_FIXTURE=1 pnpm exec playwright test tests/e2e/knowledge-ingestion.spec.ts tests/e2e/knowledge-management.spec.ts tests/e2e/knowledge-reader.spec.ts --config playwright.config.ts`；三个文件均通过，console 无新增错误，保存截图 / trace 在 ignored task artifact，不把大图放产品 public。
- [x] 逐项对照 spec 14 和第 31 轮视觉，发现问题回 owning component 修复并重跑受影响场景；不为了截图重写官方交互 / 降低断言。更新 Design System 的已验证规则，检查任务 diff。

### Task 17: 开发数据切换、全链路 gate、长期文档与最终审查

**Files:** 文档清单严格采用 spec 15.3—15.5，源码仅前面已登记 owner；同步生成物 / 删除旧 imports 与代码。所有检查结果填入本文末尾执行记录，不把计划复选框预先勾成通过。

**Interfaces:** Consumes 所有任务交付；Produces 新模型重新摄取、真实存储 / provider / Native 各自的验收和可审查 diff。未通过的外部 gate 显式保留限制。

- [x] 审核 Task 2 清理工具的实际目标归属，关闭知识库写入 admission / task-owned worker；执行开发目标 `uv run --frozen python scripts/reset_knowledge_dev_data.py --execute`。不打印秘密 / 绝对原件路径，不生成备份。核对知识库元数据 / 应用 artifact / 专用 Qdrant 测试内容清零、Workspace / 附件 / 其他 collection 不变，再升级最新 DDL。
- [x] 用新版本重新摄取合成格式矩阵，先跑隔离 PostgreSQL / artifact / vector double 的全链路，再启用已配置的真实 MinerU / Qdrant gates。记录全类型实际输出 / 输入向量资格 / 跨页 coverage / 当前版本检索 / 取消重试及编辑后检索结果；不使用旧索引 / 原型样例冒充新资格。
- [x] 按下列最终命令表跑完整 checks；相关 gate 失败回到 owning task 修复，明确记录不相关失败，不能写“focused 通过所以全量通过”。不修改无关断言让门禁变绿。
- [ ] Windows 原生验收实际 picker 取消 / 多文件、长文档自动处理、取消 / 重试、保存取消 / 成功 / 中断、跨页阅读、纯图分块、不同目标并发操作、重启恢复、应用主侧栏保留；检查原始路径 / credential 不进入 IPC / console / URL / localStorage。浏览器 proof 和 port tests 不代替这一步。
- [x] 同步 12 份必改文档、已触发 Tauri 文档、资源来源和旧 Spec/Plan 取代关系；必要导航 / 登记按 spec 条件更新。不提前声称未测能力。移除所有旧确认 route / enum / policy / DTO、旧 unknown / 首块分类、旧 UI 和专属 fixture；实际 Office binary 输入夹具不能因为目录叫 legacy 被误删。
- [x] 执行 `graphify update .`（代码 AST，无 API 成本）、文档检查和最终 diff 对账；检查没有清理备份 / 升级兼容分支、未登记文件、重复 provider / worker / store 或 unrelated dirty 变更混入。按所选执行方式完成整次实现审查，只有全部必需项确已完成才声称完成；Git 提交 / push 仍按实际授权。

## 4. 最终验证命令与证据级别

以下为原定验证入口；实际执行结果、范围外失败和未取得的外部证据见第 6 节。依赖服务按各 AGENTS 准备；live flag 缺失导致 skip 时不能记作 live 通过。完整 source / user 数据不用于删除测试。

| cwd     | 命令                                                                                                                                                     | 要求                                                                |
| ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| API     | `uv run --frozen python scripts/export_knowledge_openapi.py --check`                                                                                     | schema 无漂移、无运行 secrets 读取                                  |
| API     | `uv run --frozen pytest tests/unit -q`                                                                                                                   | API unit 全量                                                       |
| API     | `uv run --frozen pytest tests/integration -q`                                                                                                            | disposable PostgreSQL integration；live opt-in 单列                 |
| API     | `uv run --frozen pytest -q`                                                                                                                              | 完整测试，真实 skip / fail 明确记录                                 |
| API     | `uv run --frozen ruff format --check src tests`；`uv run --frozen ruff check src tests`；`uv run --frozen mypy src`；`uv lock --check`                   | format / lint / types / lock；新增 scripts 用同一 ruff 规则定向检查 |
| Desktop | `pnpm run check:knowledge-contracts`；`pnpm run typecheck`；`pnpm test`；`pnpm run lint`；`pnpm run format:check`；`pnpm run build`；`pnpm run test:e2e` | 生成 / types / unit / quality / production static / 浏览器完整 gate |
| Native  | `cargo fmt --check`；`cargo test`；`cargo clippy --all-targets --all-features -- -D warnings`                                                            | Rust 质量与 port tests；不当作 Windows 真实操作证明                 |
| Repo    | `pwsh -NoProfile -File scripts/check-docs.ps1`；`git diff --check`                                                                                       | 文档登记 / 链接 / whitespace，保留不相关问题归属                    |

真实 provider / store 在 API 自己的 env 下用现有测试的 `RUN_KNOWLEDGE_PROVIDER_LIVE=1`、`RUN_KNOWLEDGE_QDRANT_LIVE=1` 显式启用，执行 `uv run --frozen pytest tests/compatibility/knowledge/test_mineru_contract.py tests/compatibility/knowledge/test_embedding_contracts.py tests/compatibility/knowledge/test_qdrant_contract.py tests/compatibility/knowledge/test_representative_corpus_live.py -q -ra`。只用无敏感合成输入与 task-owned collection；费用和错误记录遵循现有 live-test 安全输出规则，不在命令或本文写密钥。真实 Qdrant / MinerU 不可用时可以继续独立前端任务，但不能越过 Task 1 映射资格或声称整体验收完成。

## 5. Spec 覆盖对账与自审

| Spec                                           | 对应任务                                                    |
| ---------------------------------------------- | ----------------------------------------------------------- |
| 1.4 开发测试数据直接删除、无备份、旧代码无兼容 | 2 工具 / 模型；4 / 5 / 13 旧代码移除；17 实际切换和残留审查 |
| 2 全局布局 / 术语 / 返回                       | 10、11、13—16                                               |
| 3 卡片、真实排序 / 拖动、菜单                  | 8、11、12、16                                               |
| 4 文档八列 / 筛选 / 选择 / 批量 / 下载         | 3、8—10、12、13、16                                         |
| 5 来源 / 披露 / 类型图标                       | 1、9、12、13                                                |
| 6 自动处理 / 取消 / 状态 / 信息日志            | 3、4、8、10、13、16、17                                     |
| 7 原文全文 / 左右联动 / 可信定位               | 1、7、9、14、16、17                                         |
| 8 分块显示 / 七类 / 省略 / 分页 / 选择         | 5、6、10、12、15、16                                        |
| 9 新增 / 编辑 / 真实字段与原图不变             | 1、3、6、7、9、15                                           |
| 10 全类型映射 / 三路表示 / current provider    | 1、3、5、17                                                 |
| 11 启停 / 版本 / 并发 / 删除                   | 2、4—8、10、15、17                                          |
| 12 统一控件 / 弹窗 / 独立堆叠反馈              | 11—13、15、16                                               |
| 13 当前缺口 / owner / 安全 contract            | 2—10、17                                                    |
| 14 验收矩阵                                    | 1—17，按证据级别记录                                        |
| 15.3—15.8 文档与文件落点                       | 文件地图、各任务 Files、17 对账                             |
| 16 被覆盖旧方案                                | Global Constraints、4 / 5 / 11—15 / 17                      |

自审要求：逐一核对后续任务调用的类型 / 函数与 2.1—2.2 一致；每个任务有具体 red 场景和可执行 green 命令；五个 Review Focus 均有 owning tests；没有把实际云产物、真实 Native 或 production quality 留给模拟结果证明。任务签名若因已核定的 provider 字段变化调整，须同步前后任务及 generated contract，不另建第二套兼容接口。

## 6. 执行记录（2026-11-02）

当前分支 `005-desktop-agent-product`，基点 `24b4d65d5439f887a45847a2a261ee2f86aa761b`。在当前会话直接实施，未使用子智能体或worktree；实施验证阶段未commit/push，随后按用户明确授权提交并推送到现有远程005分支。后续修改覆盖旧方案；本节取代之前“尚未清理/尚未接入/持续实施”等中间状态。步骤勾选表示对应交付及最终行为验证已完成；不把测试环境/定位器失败当作有效行为 red。低影响样式通过现有浏览器场景核对。

| Task | 交付和当前结果                                                                                                                                         |
| ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1    | 官方 SDK 实际 PDF 生命周期 1 项、格式/rich PDF 矩阵 17 项通过；实测 producer 3.4.4 的 10 类，另外 16 类映射/字段变体有合成契约覆盖，不冒充全部在线产出 |
| 2    | 0010 单 head；定向无备份清理和越界/junction/MAX_PATH/中断重跑测试通过；实际旧知识语料已清空，17 张无关表与24个受保护文件未变                           |
| 3    | Pydantic/实际路由 → OpenAPI → TS/AJV 与 Native 子集同源生成，导出和 drift checks 通过；无旧确认别名                                                    |
| 4    | 上传自动处理/分段拼接，取消/重试代际与重启恢复；无待确认门，晚到结果不可复活                                                                           |
| 5    | 唯一16→7分类，纯图不补正文，逻辑分块与向量计数分开，原始 SHA 不变                                                                                      |
| 6    | 持久化命令、候选/缓存、CAS/rebase、目标revision、空有效集合；物理 claim 与两连接池删除竞争回归通过                                                     |
| 7    | 四UUID scoped资产、精确Range206/416、安全HTML、完整PDF/图片；未取得合格Office完整派生物时明确 unavailable                                              |
| 8    | 全局手动顺序CAS、文档改名/启停、逐项batch、真实信息日志及journaled删除；不删除外部原始选择文件                                                         |
| 9    | 两个窄Native命令/权限/生成合同接线；8项保存/传输port行为包含取消、截断、错误摘要、保留原目标。OS对话框实际操作仍在Task17未勾选项                       |
| 10   | 单一client/hooks；chunk/document目标隔离、乱序响应及未知回执同一幂等键恢复，换连接后旧完成不清新pending                                                |
| 11   | 单主侧栏三级导航、卡片图标同行/hover菜单、420ms悬浮/邻卡FLIP、键盘排序和服务端顺序；返回保留页面条件                                                   |
| 12   | 同一带计数多选筛选、真实许可图标、官方居中弹窗和堆叠Toast；没有第二通知runtime                                                                         |
| 13   | 文档8列、状态固定槽、进度/取消/重试/眼睛、toggle/菜单、上传日期排序、批量与真实日志；删除旧侧抽屉/确认组件                                             |
| 14   | 完整来源独立于分块筛选，PDF任务/Blob生命周期、真实页定位和缺bbox处理；窄窗口内容区可水平滚动，主侧栏保留                                               |
| 15   | 七类真实字段编辑/新增/启停/删除，默认10与20/50/100分页；仅长文本/代码/辅助省略；稳定chunk ID保持其他行控件                                             |
| 16   | 三份专项Playwright最终回归见下表；覆盖浅深/窄屏、拖动、状态几何、堆叠、多选和完整来源。没有复制原型运行时                                              |
| 17   | 实际数据切换、live链路、长期文档、图谱及自审已执行；**原生系统文件对话框及长文档联合实测仍未完成，不能据此称全部17项验收完成**                         |

### 最终门禁与限制

| 证据层             | 实际结果                                                                                                                                                                                                               |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API完整pytest      | `650 passed, 16 skipped, 3 warnings`，456.14秒；包含两连接池删除屏障修复后的完整复跑                                                                                                                                   |
| API质量/合同       | Ruff check/format258文件、mypy107源码、uv lock及OpenAPI导出check通过。额外扩大到全部scripts的检查发现未改动附件exporter格式问题，未做范围外修改                                                                        |
| 实际Provider/存储  | 新模型MinerU→OpenAI/OpenRouter→Qdrant发布、编辑后检索、全部禁用排除 `1 passed`，63.90秒；使用一次性DB/collection，不复用旧语料                                                                                         |
| Native             | 完整单线程cargo test全部通过；fmt和默认all-targetsClippy通过。all-featuresClippy在未改动plugins/acceptance.rs:413的read_verified dead_code失败，保留限制                                                               |
| Desktop专项        | 知识库Jest17 suites/48 tests通过；三份专项Playwright最终11项通过；完整Jest120 suites/763 tests通过、1项未改动会话layout失败；静态构建通过                                                                              |
| Desktop完整浏览器  | 80 passed / 3 skipped / 5 failed；未改动chat、composer引用、插件取消安装、deepseek reasoning路径失败，未改断言规避                                                                                                     |
| Desktop质量        | TypeScript与静态构建通过；lint0errors/4个范围外warning；全量format在9个未改动文件失败（含基线tsconfig），本次修改文件单独格式化通过                                                                                    |
| PDF静态资源        | 6.4.299的198资源+worker共199文件逐字节相同，Apache许可匹配，无其他版本余留文件；未保留依赖发布时间策略例外                                                                                                             |
| 开发数据           | 实际清理完成，无备份；MCP验收新增的唯一合成库另按精确UUID删除，deleted/404且真实Qdrant该scope为0points                                                                                                                 |
| Tauri MCP          | 真实3页完整PDF/原始图表、编辑/启停/新增、带计数多选筛选、真实信息日志、取消重试和重启恢复已验证；URL/localStorage无原件路径或Bearer持久化，console error查询为空                                                       |
| 未取得的Native证明 | 用户明确禁止后续Computer Use；MCP只控制WebView/IPC，未操控Windows OS picker/save对话框。多选/取消、保存成功/取消/中断只有Rust port证明；超过五段的自动推进有API测试，但没有本轮长文档Windows联合实测，不冒充实际OS验收 |

### 文件和文档对账

文件归属见spec15.6—15.9。新增 `reader/__tests__/{document-reader,chunk-editor-dialog}.test.tsx` 仍在原定目录；共享E2E来源为无用户内容的完整三页PDF。生成Native ACL/schema随已列两个命令更新，不加通用fs/process权限。12份必改文档均已更新：status、API architecture、Desktop architecture、design-system、frontend-engineering、Frontend AGENTS、testing、knowledge fixtures README、provider/store README、target-api-server、overview、CHANGELOG；条件触发的Tauri AGENTS/engineering及4份旧Spec/Plan取代声明也已更新。没有新建长期feature流水账文档。

### 自审与执行裁定

用户禁止子智能体，因此全分支由作者另行自审，弱于独立审查。未提交工作树的审查包含tracked diff和新owner源码；空commit范围不作为“无变更”证据。重要问题均补行为失败再修复：物理锁连接、删除连接池饥饿、分块发布后DOM身份、文档未知回执和换连接pending。相关专项与完整门禁结果分开记录，不将范围外失败隐藏。

- 当前分支内执行、作者自审、保留未提交证据；代价是没有独立reviewer或已提交历史。
- 确认字段和合同曾随消费者分阶段原子切换，最终旧字段/路由/别名已删除；该中间安排不发布，不留兼容债务。
- 本地取消立即撤销发布资格，不声明能取消MinerU已接收的远端任务；远端可能继续运行和计费。
- 新模型增加ordinal以保持阅读顺序；代价是一个必要DDL字段，不改共享历史迁移。
- 使用资格核定的PDF.js6.4.299且无旧isEvalSupported shim；代价是不采用尚未通过依赖发布时间策略的6.5版本。
- 820窄窗口保持双栏并在内容区水平滚动；代价是查看右侧工具需要横向滚动。
- 页面只在URL恢复库/文档，当前版本由API权威快照决定；代价是不提供历史版本直接URL。
- Native实际验收限于用户指定的Tauri MCP能力；代价是上列OS文件对话框gate保持未完成。

## 7. 官方资料（实施前复核已安装 API）

- [MinerU 云 API](https://mineru.net/apiManage/docs)、[release-3.0.0 输出](https://github.com/opendatalab/MinerU/blob/release-3.0.0/docs/en/reference/output_files.md)：当前云任务与开源格式分别核对，不假定版本等价。
- [shadcn Base UI Toast](https://ui.shadcn.com/docs/components/base/toast)：使用官方 registry / manager / viewport；本项目是 base-nova。
- [PDF.js API](https://mozilla.github.io/pdf.js/api/draft/module-pdfjsLib.html)：完整文档、授权网络 / Range、worker 与 loading / render task 生命周期。
- [DOMPurify](https://github.com/cure53/DOMPurify)、[KaTeX options](https://katex.org/docs/options.html)：HTML active 内容处理与公式 `trust:false`；保留实际表格结构，不运行文档代码。
- [Qdrant payload](https://qdrant.tech/documentation/manage-data/payload/)、[vectors](https://qdrant.tech/documentation/manage-data/vectors/)：类别与表示分离；现有 ADR 0011 和 qualified profile 继续约束实例配置。

## 2026-11-03 独立拖动手柄修订

用户确认 spec 第 3.3 节推荐交互，覆盖任务 11 及任务 16 中的整卡长按断言；以下历史 checkbox 代表原执行记录，不代表新验收。当前会话／分支执行、不使用子智能体、不提交、不推送；保留历史执行证据。

- [x] 1. 同步 spec／设计系统，精确锁定 Desktop 的 dnd-kit 依赖，并在 `src/app/globals.css` 原位调轻已有 card-lift 阴影；不升级其他依赖或改动服务端。
- [x] 2. 原位更新 `catalog/knowledge-list.tsx` 和相邻 `__tests__/knowledge-list.test.tsx`：先验证独立手柄、点击隔离、键盘排序／取消，再以 DndContext／useSortable／DragOverlay 替换自写引擎。同文件组合卡片和浮层，不新增产品文件。
- [x] 3. 更新现有 `tests/e2e/knowledge-management.spec.ts`，覆盖 6px 启动、水平浮层、邻卡让位、松手一次持久化、Escape／无效区域取消、普通点击／菜单；保留弹窗回归。用 Tauri MCP 验证实际手柄显隐与键盘交互。
- [x] 4. 运行 focused Jest／Playwright、TypeScript、ESLint／格式、文档／diff 检查并更新 graphify；仅在隔离副本构建，不与当前目录 dev 并行生产构建，不触碰无关工作或测试库数据。

### 独立手柄执行证据与限制

2026-11-03：精确依赖已添加；旧整卡定时器、Pointer capture、RAF 与手写邻卡动画已替换为 dnd-kit 组合。卡片正文导航／菜单／手柄分离，只有活动占位显示落点边框。未新增产品文件、后端改动或提交。

- 新的 6 项 Jest 行为测试已观察失败后通过，覆盖手柄点击隔离、键盘排序、取消、禁用状态与失败恢复。TypeScript、focused ESLint／格式、文档与 diff 检查通过；graphify 已更新。
- 知识库浏览器组合 20 项通过；最后仅将落点边框从让位卡片移到活动占位，再运行两项拖动／取消回归，通过。检查鼠标 6px 阈值、无旋转、一次完整顺序持久化、无效区域取消及正常导航，保留来源弹窗检查。
- Tauri MCP 核对实际手柄 28px、默认隐藏／键盘聚焦显示；Space 抓起、1.02 倍无旋转浮层及 Escape 取消后焦点恢复。当前真实目录只有一个库，未创建额外库或修改真实顺序；多项换位与持久化的本轮证明来自浏览器夹具。
- 全量 Jest：797 passed / 1 failed（原有 conversation layout 缺少 SidePanelProvider）。隔离副本生产构建在 CSS worker 接收阶段 timeout，未通过；不将源码／交互验证代替生产构建。副本的最后占位边框微调未再次触发完整构建。
- 保留其他任务的侧栏／插件、生成文件与未跟踪工作；不提交、不推送、不清理真实库数据。

### 2026-11-03 CSS 扫描边界修复

此前的 CSS 处理超时／乱码 class 编译失败已进一步定位并修复。`globals.css` 采用 Tailwind 官方 `source("../")` 限定到 src，显式登记 tests/native；不再从工作目录自动扫描生成内容。隔离实验中，外部 capture 的非法 z-index class 会使默认扫描生成的 CSS 被 Lightning CSS 拒绝；限制源码范围后该 class 不进入产物，真实 Toast class 保留且 CSS 可解析。

Tauri MCP 已核对编译错误消失、知识库正常显示；3 项样式／手柄／来源弹窗回归通过。同一隔离副本的生产构建成功（CSS 编译 2.1s，TypeScript 和静态导出完成），解除上节记录的 CSS 构建限制。此前全量 Jest 的聊天布局失败仍单独保留，不将其表述为此次修复。没有删除用户数据或清理其他任务缓存，没有提交／推送。
