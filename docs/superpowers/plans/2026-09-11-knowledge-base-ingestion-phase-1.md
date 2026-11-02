# Knowledge Base Ingestion Phase 1 Implementation Plan

> 历史记录：确认门、分类、管理 UI、启停/修订资格及测试数据保留方案已由 [2026-11-02 spec](../specs/2026-11-02-knowledge-base-ui-and-block-management-design.md) 取代。本记录不作为本次实施清单；旧验收不证明新模型已通过。

> **For Codex:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, or clean unless the user separately authorizes those Git mutations; each task still names a proposed commit checkpoint so the intended review boundary remains explicit.

**Goal:** 在现有单一 `apps/backend/api-server` 中交付 application-global 多知识库与“本机文件/公开 HTTPS URL → 完整 MinerU artifacts → 结构化 chunks → OpenAI text dense + FastEmbed BM25 sparse + OpenRouter Gemini multimodal dense → Qdrant → coverage gate → 原子发布”的首版摄取纵切，并在 Desktop 以静态 `/knowledge?base=<uuid>` 页面提供中文的目录、详情、上传、进度、重试与删除体验。

**Architecture:** PostgreSQL 是 catalog、job、version switch 与 deletion journal 的事务事实源；`API_SERVER_DATA_DIR/knowledge` artifact store 保存 byte-for-byte 原件及完整 MinerU ZIP/解包结果；Qdrant 单一 `knowledge` collection 保存三种 named vectors 与覆盖完整的可检索 payload。Desktop Frontend 只持有用户意图和安全 DTO，Tauri Core 只持有 native path、短期 file intent 与既有 api-server internal principal，api-server knowledge module 独占摄取业务规则和 provider integration。FastAPI 现有 lifespan 启停一个进程内 `KnowledgeWorker`，其恢复依据全部持久化；不创建第二个 Python server、端口、token、数据库或 runtime。

**Tech Stack:** Python 3.12.10、uv、FastAPI 0.141.1、Pydantic 2.13.5、SQLAlchemy 2.0.52 async、psycopg 3.3.5、Alembic 1.19.2、官方 `mineru-open-sdk`、LangChain Core/Text Splitters/OpenAI、aiohttp safe direct-file transport、OpenAI `text-embedding-3-small` 1536 维、FastEmbed `Qdrant/bm25`、OpenRouter Embeddings API `google/gemini-embedding-2` 768 维、Qdrant 1.19.1+/Python client、Next.js 16.3.3 static export、React 19、TypeScript 6、shadcn/ui Base Nova、Tauri 2.11.x、Rust 2021、Tokio、Reqwest、Jest、Playwright、pytest。

**Spec:** [全局知识库与多模态摄取 Spec](../specs/2026-09-09-knowledge-base-ingestion-design.md)

**Phase boundary:** 本计划只完成摄取到 Qdrant 与安全 UI。本阶段不增加 Agent Server route/tool，不实现 Hybrid RAG、RRF、query embedding、reranker 或 `knowledge-researcher`，也不删除 `knowledge-graph-researcher`、Neo4j dependency/env/test/eval。那些内容必须在本计划全部 completion gates 通过后，以独立计划原子替换。

**Official implementation references checked on 2026-09-11:**

- [MinerU API documentation](https://mineru.net/apiManage/docs)
- [MinerU Open API Python SDK](https://github.com/opendatalab/MinerU-Ecosystem/blob/main/sdk/python/README.md)
- [LangChain retrieval](https://docs.langchain.com/oss/python/deepagents/retrieval)
- [LangChain Qdrant integration](https://docs.langchain.com/oss/python/integrations/vectorstores/qdrant)
- [LangChain OpenAI embeddings](https://docs.langchain.com/oss/python/integrations/embeddings/openai)
- [OpenAI `text-embedding-3-small`](https://developers.openai.com/api/docs/models/text-embedding-3-small)
- [OpenRouter embeddings API](https://openrouter.ai/docs/api/api-reference/embeddings/create-embeddings)
- [OpenRouter `google/gemini-embedding-2`](https://openrouter.ai/google/gemini-embedding-2)
- [Qdrant named vectors](https://qdrant.tech/documentation/manage-data/vectors/)
- [Qdrant payload and tenant indexes](https://qdrant.tech/documentation/manage-data/indexing/)
- [Qdrant bulk upload](https://qdrant.tech/documentation/manage-data/bulk-upload/)
- [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [Tauri dialog](https://v2.tauri.app/plugin/dialog/)
- [Tauri Rust commands](https://v2.tauri.app/develop/calling-rust/)
- [Tauri permissions](https://v2.tauri.app/security/permissions/)
- [Tauri `FileDialogBuilder`](https://docs.rs/tauri-plugin-dialog/latest/tauri_plugin_dialog/struct.FileDialogBuilder.html)
- [Tauri drag/drop event contract](https://docs.rs/tauri/latest/tauri/enum.DragDropEvent.html)
- [Next.js static exports](https://nextjs.org/docs/app/guides/static-exports)
- [Next.js `useSearchParams`](https://nextjs.org/docs/app/api-reference/functions/use-search-params)
- [shadcn/ui Base components](https://ui.shadcn.com/docs/components)
- [OWASP SSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- [aiohttp `TCPConnector` custom resolver contract](https://docs.aiohttp.org/en/stable/client_reference.html#aiohttp.TCPConnector)

---

## Planning Status

**Execution checkpoint (2026-09-13): Tasks 1–20 are implemented and the real Tauri file/URL/recovery/publication/segmentation/deletion path has passed. The remaining limits are the pre-existing Desktop Prettier baseline and the separately authorized commit checkpoint.**
The user authorized concurrent development of disjoint parts on the current branch,
without subagents or worktrees. Task 1 architecture artifacts are present in HEAD;
the execution baseline was `d13ea47e`; the Task 7 checkpoint observed concurrent HEAD
`a5b33af3` on branch `005-desktop-agent-product`. Unrelated
Agent approval and Desktop presentation changes remain owned by their other tasks.
No staging, commit or other Git mutation was performed for this checkpoint.

Task 2 has an independent resolved lock, compatibility-qualified but non-enabled
policy, offline regressions and opt-in live probes. The default api-server suite passed
338 tests with 8 explicit skips against a disposable PostgreSQL 18 instance after the
Task 14 Qdrant indexing slice; the focused
embedding regression passed 11 tests, chunking/coverage passed 7 tests, and the focused MinerU
unit/integration regression passed 9 tests against a disposable real PostgreSQL database.
The new runtime client's synthetic file upload/poll/raw-ZIP live smoke and the existing
official webpage crawl live smoke each passed once. The complete 19-case compatibility
matrix was not rerun because it had already passed during Task 2. FastEmbed BM25 and
disposable Qdrant 1.19.1 tests passed. Task 14 now owns exact fail-closed collection
reconciliation, five pre-write payload indexes, deterministic allowlisted points,
safe raw projection/externalization, byte-aware 64-point batches with two writers,
wait-for-write acknowledgement and base/version/vector-slot verification. Its new live
indexing test plus the three existing compatibility probes passed 4/4 against a disposable
Qdrant 1.19.1 container; only task-owned random collections and the exact test container
were removed. The Tauri main window disables native drag/drop and the focused locked Rust
test passed; Phase 1 remains native picker + provider worker. Task 9 now accepts one
public HTTPS URL with query-redacted display identity, private active-job URL lifetime,
all-answer DNS policy, per-hop revalidation, pinned direct downloads, bounded streaming
and safe file/web routing. Web-page crawl remains an external MinerU fetch boundary and
therefore does not inherit the direct downloader's DNS pinning guarantee. Credentials
were supplied and stored in
the ignored api-server `.env.knowledge-compatibility`, not the production `.env`
whose current Settings rejects undeclared fields. OpenAI 1536 and ordinary OpenRouter
768 text/image/mixed tests passed. The user approved changing the formerly specified
`google/gemini-embedding-2:batch` (real embeddings HTTP 404) to
`google/gemini-embedding-2`; no automatic fallback is allowed. On 2026-09-12 the
user also approved official-contract corrections without further routine approval.
MinerU local upload uses `batch_id + data_id`, not a fabricated per-row `task_id`.
Its official batch HTTP response preserves that identity; SDK 0.2.5 drops `data_id`
and auto-downloads results, so the compatibility probe uses the public SDK for upload
and documented HTTP for polling/complete ZIP retrieval. TLS download failure was
isolated to local fake-IP resolution; a test-only public CDN address override kept
the official hostname, SNI and certificate verification. PDF, seven image formats,
DOC/DOCX/PPT/PPTX/XLS/XLSX and HTML/HTM passed full archive checks. The endpoint rejected
600/601-page whole files with a page-limit message mentioning 200, while selecting
page 1 from a 601-page source passed. The 200-page archive covered all page indices
0–199, and the 201-page source was rejected; the candidate policy now uses 200 pages.
Size observations bracket acceptance at 200,280,132 bytes and rejection at
209,717,316 bytes; retain a conservative 200,000,000-byte application budget rather
than claiming an exact provider byte maximum. A 201-file reservation was rejected,
but 200-file reservations returned HTTP 429 twice. The fully verified application
cap is 20 files, including upload, identity, polling and every complete ZIP. Rich VLM,
public HTTPS, ranking/error, archive and Qdrant write envelopes passed and are frozen
in the central policy. See the maintained
[probe evidence and run instructions](../../../apps/backend/api-server/tests/compatibility/knowledge/README.md).
Task 2 permits later runtime implementation but does not itself implement ingestion.

Task 15 is complete. Its default runner binds the existing MinerU, normalization,
chunking, embedding and Qdrant stages into the FastAPI lifespan-owned worker. PostgreSQL
row plus session advisory locks enforce one active job runner; stage checkpoints carry
complete immutable artifact evidence, provider caches are input-hash reused after the
pre-checkpoint crash window, and the cache is deleted only after Qdrant slot plus final
coverage verification. Provider calls use server-fixed shared MinerU/OpenAI/OpenRouter
semaphores and Qdrant uses an instance-level write semaphore. Local HTML follows the
official SDK `html` path while versions record `MinerU-HTML`/`vlm` and `api-v4` rather
than placeholder metadata. A fake-provider/real-PostgreSQL vertical test passes after
each of six committed-stage crash injections and concurrent duplicate resume; a second
test proves server-owned lifespan composition accepts and publishes a new intake. The
focused Task 15 set passes 49 tests and the full disposable-PostgreSQL suite passes
391 tests with 8 explicit skips; format, Ruff, mypy, lock and diff gates pass. Live
embeddings passed 6/6. MinerU recheck passed 18/19 with an exact-host public CDN resolver;
the transient JPG CDN failure passed on isolated retry through the second current public
address. This does not waive the remaining unmodified local-DNS and real product-Qdrant
vertical release gates.

Tasks 17–19 now provide the narrow Tauri native-picker command and generated
permission, shared Frontend API lifecycle, closed knowledge contracts/client/hooks,
and the static `/knowledge` catalog/detail/intake/progress/retry/delete experience.
Rust format/test/Clippy, TypeScript, lint, affected-file Prettier, static build,
focused Jest and deterministic knowledge Playwright gates pass. The full Desktop
Prettier command remains blocked only by the pre-existing unmodified
`apps/desktop/AGENTS.md` and `src/hooks/__tests__/use-api-server-lifecycle.test.tsx`;
no unrelated formatting rewrite was made.

Task 20 adds a fake-provider plus real disposable-PostgreSQL full-pipeline test and
a stateful browser E2E. The current api-server full suite is `403 passed, 8 skipped`;
Desktop Jest is 71 suites / 273 tests; the live provider/store matrix is
`70 passed, 1 skipped` after an exact-host/TLS-verifying test resolver bypassed the
machine's fake-IP DNS and the test declared Qdrant's official 32 MiB request limit.
The only live skip is the optional 200-file vendor characterization outside the
verified 20-file application cap. Both documentation gates, `git diff --check` and
Graphify update pass. A real Tauri run verified native picker cancel/selection,
cold-start recovery, publication, a 1001-page six-segment confirmation gate and
verified deletion. A narrowly scoped Mihomo `fake-ip-filter` entry gave only the
synthetic `httpbin.org` acceptance host real public DNS while an unrelated domain still
resolved inside `198.18.0.0/15`; the SSRF boundary was not relaxed. The real WebView URL
leg then exposed and fixed the missing CORS `Idempotency-Key` allowance plus MinerU's
page-grouped structured web output. A fresh submission published at 100% with 2 blocks,
3 chunks and 3 Qdrant points, followed by verified knowledge-base deletion and zero live
points. The current disposable-PostgreSQL api-server suite is `407 passed, 8 skipped`.

The following is the historical planning baseline, not a new instruction to stop
the disjoint concurrent work the user has since authorized.

**Ready for reviewed execution after Task 1 reconciliation.** The design is approved, but the repository currently contains concurrent uncommitted Project / Workspace / Sandbox Phase 3 work, including composition files this plan will later touch. No runtime capability in this plan is implemented merely because this document exists.

Observed planning baseline on 2026-09-11:

- repository HEAD: `d896145a`;
- `apps/backend/api-server/src/infrastructure/app_factory.py`, `settings.py`, internal route aggregation and multiple Project models/services are dirty from parallel work;
- `apps/desktop/src/components/MyAssistant.tsx`, several frontend lifecycle files, `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`, Agent Server composition and long-lived docs are also dirty;
- the approved knowledge Spec itself is dirty and must be preserved;
- staged diff is empty.

Execution must not begin by layering knowledge code over an unknown half-integrated Phase 3 tree. Task 1 records a reviewed baseline and fresh owner tests first. If the concurrent work is still changing, execution pauses without editing its files.

## Global Constraints

- At the start of every task, run `git status --short`, `git diff --cached --name-only`, and `git rev-parse --short HEAD`. Treat every pre-existing tracked/untracked change as user-owned. Modify only the task's declared files and never repair, format, delete, stage, or commit unrelated work.
- Re-read root and nearest `AGENTS.md`, current architecture, target architecture, owning source/configuration/tests, and the approved Spec before each scope changes. Code and fresh tests—not this plan—prove implementation state.
- Use `apply_patch` for hand-authored changes. Mechanical formatters and lock generators may touch only their owning project; immediately inspect their exact diff.
- Run all api-server Python commands from `apps/backend/api-server` in its independent Python 3.12/uv environment. Never import or reuse Agent Server packages, lock, `.venv`, secrets or runtime state.
- PostgreSQL remains the only relational/transactional business database. Qdrant is a retrieval/vector store, not a substitute catalog; artifact storage holds immutable bytes. No SQLite, in-memory production repository, mock success path or cross-store distributed transaction fiction is allowed.
- Provider clients are constructed once in the api-server composition root and injected through narrow Protocols. Route functions stay thin; `KnowledgeService` owns transactions and invariants; `KnowledgePipeline` owns stage orchestration; concrete integrations do not import FastAPI routes.
- Provider model names and dimensions are exact contracts: `text_dense` = OpenAI `text-embedding-3-small`/1536/Cosine; `text_sparse` = FastEmbed `Qdrant/bm25` with IDF modifier; `multimodal_dense` = OpenRouter `google/gemini-embedding-2`/768/Cosine. A mismatch fails closed and requires re-embedding, never mixed writes.
- Every content-bearing MinerU boundary, including image, chart, table, formula, code, auxiliary and unknown, must reach a Qdrant point or fail the whole version. Original visual bytes remain in artifacts; compatibility copies never replace raw assets.
- Full source URL, raw local path, credentials, Authorization header, provider payload/response, source content, image data URL, database URL, absolute artifact path and raw exception repr must not enter public DTOs, OpenAPI, WebView events, Qdrant payloads or ordinary logs.
- File bytes never cross the WebView public API. Native files go through a narrow Tauri command using the existing Tauri internal principal. Public URL ingestion accepts one absolute HTTPS URL and no headers/cookies/body.
- Tauri reuses the existing api-server lifecycle and does not gain a generic filesystem, HTTP, process or shell command. `lib.rs` remains the only application composition and command registration root; custom commands require generated permissions and `minimal_ipc_surface` coverage.
- `MyAssistant.tsx` remains the only `useStreamRuntime` and `AssistantRuntimeProvider` owner. Extract only the api-server lifecycle/catalog responsibility into `ApiServerProvider`; do not create another assistant runtime or duplicate Project/Knowledge connection state.
- Next.js remains `output: "export"`. `/knowledge` is the only knowledge route; selected knowledge base is a validated `?base=<uuid>` query. No Server Action, middleware, Route Handler, dynamic `[id]` segment or Next server runtime is introduced.
- Frontend source follows current Base Nova shadcn contract: use `render` rather than Radix `asChild`, `Field`/`FieldGroup` for forms, `Alert` for warnings, `Empty`, `Skeleton`, `Badge`, `Progress`, `Table`, `Sheet`, and `AlertDialog`; use semantic tokens and Lucide icons with `data-icon`. Do not add a second UI library.
- All user-visible copy is Chinese. Internal route/event/env/storage/code names are responsibility-based and do not use `OpenDesign` as a code prefix. Product/window/package branding remains unchanged.
- External compatibility/live suites are opt-in and may incur provider cost. They use only synthetic, non-sensitive fixtures, unique Qdrant collections or an explicit task-owned test collection, disposable PostgreSQL databases, and exact cleanup. Never touch the operator's `knowledge` collection during a destructive test.
- Any skipped provider live test, missing credential, unavailable Qdrant/PostgreSQL, failed Tauri WebView proof or interrupted broad command is a stated limitation, never a pass.
- Proposed commit checkpoints are review boundaries, not authorization. Without separate Git authorization, record `checkpoint not committed` and continue with an unstaged working-tree review.

## Safety Amendment: Tauri Drag/Drop Must Prove Path Secrecy

The approved Spec proposed catching OS drops in Rust and emitting only a safe intent. Current pinned Tauri `2.11.2` first serializes `DragDropEvent::Drop { paths, .. }` to the WebView's built-in `tauri://drag-drop` event and only then invokes application-level webview event handlers. The public `dragDropEnabled: false` / `disable_drag_drop_handler()` switch suppresses the native handler rather than providing a documented “Rust only, no WebView path event” mode.

Therefore Task 2 is a mandatory security GO/NO-GO:

1. prove on the pinned Tauri/WebView2 stack that a supported configuration can receive OS file paths in Rust while the main WebView cannot observe them; or
2. mark native drag/drop **disabled for Phase 1**, amend the Spec before runtime implementation, and ship native multi-file picker + URL input only.

Do not register `tauri://drag-drop` in React, filter the event after receipt, or emit a second safe event while the raw event remains observable. A visually attractive dropzone is not allowed to weaken the path boundary.

## Output Map

```text
apps/backend/api-server/
├── .env.example
├── pyproject.toml
├── uv.lock
├── AGENTS.md
├── docs/architecture.md
├── migrations/
│   ├── env.py
│   └── versions/0005_create_knowledge_records.py
├── src/
│   ├── infrastructure/
│   │   ├── app_factory.py
│   │   └── config/settings.py
│   ├── interfaces/api/
│   │   ├── dependencies.py
│   │   ├── v1/__init__.py
│   │   └── internal/v1/__init__.py
│   └── modules/knowledge/
│       ├── __init__.py
│       ├── enums.py
│       ├── models.py
│       ├── schemas.py
│       ├── crud.py
│       ├── service.py
│       ├── deletion.py
│       ├── routes.py
│       ├── internal_routes.py
│       ├── provider_policy.py
│       ├── ingestion/
│       │   ├── __init__.py
│       │   ├── ports.py
│       │   ├── checkpoints.py
│       │   ├── pipeline.py
│       │   ├── worker.py
│       │   ├── sources/{__init__.py,local_file.py,url.py,pdf_segments.py}
│       │   └── stages/{__init__.py,parse.py,normalize.py,chunk.py,embed.py,indexing.py,coverage.py}
│       ├── artifacts/{__init__.py,store.py,manifest.py,archive.py,path_policy.py}
│       └── integrations/{__init__.py,mineru.py,openai_embeddings.py,openrouter_embeddings.py,qdrant.py}
└── tests/
    ├── fixtures/knowledge/
    ├── compatibility/knowledge/
    ├── unit/modules/knowledge/
    └── integration/knowledge/

apps/desktop/
├── src/
│   ├── app/(knowledge)/
│   │   ├── layout.tsx
│   │   ├── __tests__/layout.test.tsx
│   │   └── knowledge/{page.tsx,__tests__/page.test.tsx}
│   ├── components/
│   │   ├── api-server-provider.tsx
│   │   ├── app-sidebar.tsx
│   │   ├── MyAssistant.tsx
│   │   ├── knowledge/
│   │   │   ├── knowledge-page.tsx
│   │   │   ├── catalog/{knowledge-list.tsx,knowledge-empty-state.tsx,knowledge-form-dialog.tsx}
│   │   │   ├── detail/{knowledge-header.tsx,document-table.tsx,document-details-sheet.tsx}
│   │   │   ├── ingestion/{source-panel.tsx,url-dialog.tsx,oversize-dialog.tsx,ingestion-list.tsx}
│   │   │   ├── shared/{status-badge.tsx,delete-dialog.tsx}
│   │   │   └── __tests__/
│   │   └── ui/{alert-dialog.tsx,badge.tsx,breadcrumb.tsx,field.tsx,progress.tsx,table.tsx}
│   ├── hooks/{use-knowledge-catalog.ts,use-knowledge-detail.ts,use-knowledge-ingestions.ts}
│   └── lib/
│       ├── api-server/{knowledge-contract.ts,knowledge-client.ts}
│       └── desktop/knowledge.ts
├── src-tauri/
│   ├── build.rs
│   ├── capabilities/default.json
│   ├── src/
│   │   ├── lib.rs
│   │   └── knowledge/{mod.rs,commands.rs,dialog.rs,client.rs,types.rs}
│   │       └── drop_intents.rs  # only after the Task 2 path-secrecy GO
│   └── tests/{knowledge_commands.rs,minimal_ipc_surface.rs}
└── tests/e2e/knowledge-ingestion.spec.ts

docs/
├── status.md
├── architecture/
│   ├── overview.md
│   ├── target-api-server.md
│   └── adr/{README.md,0011-use-qdrant-for-multimodal-knowledge-indexes.md}
├── development/{setup.md,testing.md}
└── superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md
```

`0005_create_knowledge_records.py` assumes the current parallel `0003`/`0004` migration line becomes the reviewed Alembic head. If Task 1 establishes a different committed head, execution must use the next monotonic revision filename and update every plan command/reference before writing the first migration test; it must not create a competing head.

## Public and Internal Contract

Public endpoints, all guarded by `require_public_principal`:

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

Internal endpoint, guarded only by `require_tauri_principal` and excluded from OpenAPI:

```text
POST /api/internal/v1/knowledge-bases/{knowledge_base_id}/ingestions
```

Core safe DTO shape (Pydantic uses camelCase aliases; TypeScript validates exact keys at runtime):

```python
class KnowledgeIngestionView(KnowledgeSchema):
    id: UUID
    knowledge_base_id: UUID
    document_id: UUID | None
    source_kind: SourceKind
    display_name: str
    stage: IngestionStage
    progress: int = Field(ge=0, le=100)
    attempt: int = Field(ge=1)
    segment_count: int | None
    confirmation_required: bool
    error_category: KnowledgeErrorCategory | None
    created_at: datetime
    updated_at: datetime

class KnowledgeIngestionPolicyView(KnowledgeSchema):
    accepted_extensions: tuple[str, ...]
    max_files_per_selection: Literal[20]
    max_local_source_bytes: int
    provider_submission_bytes: int
    provider_submission_pages: int
    pdf_auto_segmentation: Literal[True]
    segment_confirmation_threshold: Literal[5]
```

The DTO never includes `selected_path`, original URL, artifact path/key, provider URL/body, Qdrant payload, token or raw error. Internal local-file request is private and path-bearing:

```python
class LocalFileIngestionRequest(KnowledgeSchema):
    idempotency_key: UUID
    files: tuple[LocalFileSelection, ...] = Field(min_length=1, max_length=20)

class LocalFileSelection(KnowledgeSchema):
    ordinal: int = Field(ge=0, lt=20)
    selected_path: str = Field(min_length=1, max_length=32767)
```

It returns one safe `KnowledgeIngestionView` per selection in original order; a rejected file is represented by its own stable job/error result and does not roll back successfully staged siblings.

## Persisted State and Point Contract

State progression:

```text
accepted -> staged -> [awaiting_confirmation] -> source_prepared
         -> mineru_submitted -> mineru_processing -> artifacts_saved
         -> normalized -> chunked -> embedded -> qdrant_staged
         -> coverage_verified -> published

preflight/parse -> action_required
dedup preflight -> duplicate
any stage -> retryable_failed | terminal_failed
delete request -> deleting -> deleted | delete_failed
```

Every successful stage transaction persists `{stage, attempt, checkpoint_json, artifact_manifest_sha256, counts, updated_at}`. `progress` is presentation only and never a recovery source.

Qdrant collection contract:

```python
COLLECTION_NAME = "knowledge"
DENSE_VECTORS = {
    "text_dense": VectorParams(size=1536, distance=Distance.COSINE),
    "multimodal_dense": VectorParams(size=768, distance=Distance.COSINE),
}
SPARSE_VECTORS = {
    "text_sparse": SparseVectorParams(
        modifier=Modifier.IDF,
    ),
}
```

Before the first point, create indexes for `knowledge_base_id` (keyword/tenant), `document_id` (UUID), `version_id` (UUID), `point_kind` (keyword), and `page_index` (integer). Every write/read/delete helper requires `knowledge_base_id`; document operations additionally require `document_id`. Point UUIDs derive deterministically from `version_id + normalized_block_id + chunk_id + point_kind`.

---

### Task 1: Reconcile the Parallel Baseline and Record the Three-store Decision

**Files:**

- Create: `docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/README.md`
- Modify: `scripts/check-docs.ps1`
- Modify: `scripts/tests/check-docs.ps1`
- Modify: `apps/backend/api-server/AGENTS.md`
- Modify: `apps/backend/api-server/docs/architecture.md`
- Modify: `docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md`
- Verify only: all currently dirty Project / Workspace / Sandbox files

**Interfaces and invariants:**

- implementation starts from one reviewed Alembic head and one passing baseline;
- PostgreSQL = transactional metadata, artifact store = immutable bytes, Qdrant = derived retrieval index;
- no knowledge runtime code or dependency is added in this task;
- the Spec gains the safe read-only ingestion-policy endpoint used to prevent divergent Python/Rust/TypeScript format lists;
- the ADR records that future Agent retrieval must go through api-server, but does not authorize that implementation.

- [ ] **Step 1: Capture the non-mutating baseline.**

```powershell
Set-Location D:\AI\Opendesign
git status --short
git diff --cached --name-only
git rev-parse --short HEAD
git diff -- apps/backend/api-server/src/infrastructure/app_factory.py
git diff -- apps/backend/api-server/src/infrastructure/config/settings.py
git diff -- apps/backend/api-server/src/interfaces/api/internal/v1/__init__.py
git diff -- apps/desktop/src/components/MyAssistant.tsx
git diff -- apps/desktop/src-tauri/tests/minimal_ipc_surface.rs
```

Expected: the executor can attribute every overlapping change to the parallel Phase 3 task. If ownership or intended final shape is unclear, stop before editing and ask the user to finish/reconcile that task; do not stash, reset, checkout or copy it aside.

- [ ] **Step 2: Run fresh current-owner baselines after the parallel work is stable.**

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit -q
uv run --frozen ruff check src tests
uv run --frozen mypy src

Set-Location ../../desktop/src-tauri
cargo test
cargo clippy --all-targets -- -D warnings

Set-Location ..
pnpm run typecheck
pnpm test
```

Expected: all touched-owner baselines pass or each pre-existing failure is recorded with exact command/output. A new failure in composition, migration lineage, lifecycle or path secrecy blocks this plan.

- [ ] **Step 3: Write ADR 0011 with explicit consequences.**

The ADR must state:

```text
Decision:
- one application-global Qdrant collection named knowledge;
- named text_dense, text_sparse and multimodal_dense vector spaces;
- knowledge_base_id tenant payload index and mandatory tenant filters;
- PostgreSQL owns catalog/jobs/current-version switch/deletion journal;
- API_SERVER_DATA_DIR/knowledge owns immutable sources and MinerU artifacts;
- Qdrant points are reproducible derived indexes and never store source/ZIP bytes;
- collection schema mismatch fails closed; model/dimension changes require re-embedding;
- api-server is the only application owner allowed to call Qdrant.

Consequences:
- no PostgreSQL document body/vector columns;
- no per-knowledge-base collection;
- no Agent Server direct Qdrant credential or client;
- cross-store publish and delete use persisted journals rather than pretending to be one ACID transaction.
```

- [ ] **Step 4: Correct the api-server wording without weakening PostgreSQL tests.**

Replace “PostgreSQL 是唯一数据库” with:

> PostgreSQL 是唯一关系型、事务型 business database；Qdrant 只作为 knowledge module 的 retrieval/vector store，原件和完整解析产物只属于 artifact store。integration test 仍必须使用真实 PostgreSQL，不增加 SQLite 或 in-memory production fallback。

Update local architecture with `modules/knowledge` as a sibling of `modules/projects` and the same `interfaces -> modules -> infrastructure` dependency direction.

Add `GET /api/v1/knowledge-ingestion-policy` to the Spec's public contract with the exact safe fields defined below. It is derived from api-server's verified provider policy and app resource caps; it contains no credential, provider URL or mutable model selector. Also resolve the Spec's `raw_block`/no-provider-URL tension explicitly: the extracted provider JSON preserves original bytes, private normalized artifacts retain the unmodified raw object plus canonical hash, and Qdrant stores a semantically complete projection whose unsafe or oversized leaves map to covered chunks, relative artifact references and safe redaction provenance.

- [ ] **Step 5: Run the red/green documentation boundary checks.**

Before the ADR/AGENTS edit, this search must fail to find the new decision:

```powershell
rg -n "0011|retrieval/vector store|multimodal_dense" docs/architecture/adr/README.md apps/backend/api-server/AGENTS.md apps/backend/api-server/docs/architecture.md
```

After the edit:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- docs/architecture/adr apps/backend/api-server/AGENTS.md apps/backend/api-server/docs/architecture.md docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md
```

Expected: both docs suites and whitespace check pass; wording does not claim knowledge is implemented.

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md docs/architecture/adr/README.md docs/README.md scripts/check-docs.ps1 scripts/tests/check-docs.ps1 apps/backend/api-server/AGENTS.md apps/backend/api-server/docs/architecture.md docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md
git diff --cached
git commit -m "docs: record knowledge storage boundaries"
```

Run only with separate Git authorization.

### Task 2: Prove Provider Contracts, Tauri Path Secrecy, and Resolve the Independent Lock

**Files:**

- Create: `apps/backend/api-server/tests/compatibility/knowledge/__init__.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/conftest.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/test_mineru_contract.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/test_embedding_contracts.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/test_qdrant_contract.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/test_source_limits.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/README.md`
- Create: `apps/backend/api-server/tests/fixtures/knowledge/fixture-manifest.json`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_provider_policy.py`
- Create: `apps/backend/api-server/src/modules/knowledge/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/provider_policy.py`
- Modify: `apps/backend/api-server/pyproject.toml`
- Modify: `apps/backend/api-server/uv.lock`
- Create or modify after the drag/drop decision: `apps/desktop/src-tauri/tests/knowledge_drag_drop_compatibility.rs`
- Modify only if the safe outcome is picker-only: `docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md`

**Interfaces and invariants:**

```python
@dataclass(frozen=True, slots=True)
class MinerUProviderPolicy:
    accepted_extensions: frozenset[str]
    max_submission_bytes: int
    max_submission_pages: int
    max_batch_files: int
    pdf_segment_target_bytes: int
    pdf_overlap_pages: int

MINERU_POLICY = MinerUProviderPolicy(
    accepted_extensions=frozenset({
        ".pdf", ".png", ".jpg", ".jpeg", ".jp2", ".webp", ".gif", ".bmp",
        ".doc", ".docx", ".ppt", ".pptx", ".html",
    }),
    max_submission_bytes=200_000_000,
    max_submission_pages=200,
    max_batch_files=20,
    pdf_segment_target_bytes=180 * 1024 * 1024,
    pdf_overlap_pages=2,
)
```

This candidate uses the real 2026-09-12 endpoint's verified 200/201-page boundary; official documentation still says 600 pages, which the live endpoint rejected. Task 2 must exercise every listed extension and each limit before the policy becomes production-enabled. `.htm`, `.xls`, and `.xlsx` stay rejected unless their own precise-parsing fixtures pass. If live evidence changes any accepted extension or limit, update this plan and the Spec with the exact verified value before continuing; do not silently mutate the contract during implementation.

- [x] **Step 1: Add test collection markers and verify default tests remain offline.**

In `pyproject.toml` add pytest markers `compatibility`, `provider_live`, and `qdrant_live`. Default `testpaths` remains unchanged and every live test starts with a marker plus an explicit environment gate:

```python
RUN_KNOWLEDGE_PROVIDER_LIVE = os.getenv("RUN_KNOWLEDGE_PROVIDER_LIVE") == "1"
pytestmark = [pytest.mark.compatibility, pytest.mark.provider_live]

if not RUN_KNOWLEDGE_PROVIDER_LIVE:
    pytest.skip("set RUN_KNOWLEDGE_PROVIDER_LIVE=1", allow_module_level=True)
```

`Qdrant` tests use `RUN_KNOWLEDGE_QDRANT_LIVE=1`, a unique `knowledge_test_<uuid>` collection, and a fixture that deletes only that exact collection.

- [x] **Step 2: Write failing contract probes before resolving dependencies.**

The tests must require all of these observable results:

- official `mineru-open-sdk` imports on Python 3.12 and uploads a local synthetic file; documented batch HTTP polling preserves `batch_id + data_id` and progress, then complete ZIP bytes and every extracted member are verified. A URL single-task endpoint may use `task_id`; never require it in batch rows or rely on SDK-private ZIP fields;
- every candidate type in the Spec has a separate fixture row; `.xls/.xlsx` and `.htm` remain rejected unless Precision API returns full artifacts;
- VLM fixtures expose real text/image/table/chart/formula/code/header/footer shapes, and the test records unknown keys rather than discarding them;
- 601-page, >200 MB, both-over-limit and one-page-oversize PDF fixtures establish provider errors and page-range behavior without placing proprietary content in fixtures;
- OpenAI returns exactly 1536 floats for `text-embedding-3-small`;
- FastEmbed `Qdrant/bm25` yields valid sparse indices/values and Qdrant 1.19.1 applies IDF;
- OpenRouter `google/gemini-embedding-2` accepts separate text, image and mixed inputs and returns exactly 768 floats; its synchronous response/error contract is verified against the real endpoint;
- fixed synthetic text/image fixtures produce ranking/cosine evidence for the same `google/gemini-embedding-2` model and 768-dimensional input contract used by ingestion and future queries;
- Qdrant supports three named spaces, partial named vectors, tenant payload indexes, per-tenant IDF, deterministic upsert, filtered count/read/delete and wait-for-write acknowledgement; record a safe single-point/request payload ceiling for the operator configuration;
- raw MinerU ZIP measurements are captured for entry count, largest entry, total expanded bytes, depth and compression ratio.

The first deterministic red run validates the centralized candidate/limit policy without enabling any paid provider:

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_provider_policy.py -q
```

Expected: fail because `provider_policy.py` does not exist. The compatibility modules themselves must collect as explicit skips while live flags are absent; importing them must not initialize a provider client or require credentials.

- [x] **Step 3: Resolve current stable official packages in the api-server project.**

Add direct dependencies only after the probes identify compatible releases:

```text
mineru-open-sdk
langchain-core
langchain-text-splitters
langchain-openai
langchain-qdrant
qdrant-client
fastembed
httpx
aiohttp
pypdf
tiktoken
```

Move `httpx` from dev-only to runtime rather than declaring it twice. Resolve and lock with:

```powershell
uv add mineru-open-sdk langchain-core langchain-text-splitters langchain-openai langchain-qdrant qdrant-client fastembed httpx aiohttp pypdf tiktoken
uv lock
uv sync --frozen --python 3.12.10
uv lock --check
```

Inspect `pyproject.toml` and `uv.lock`; retain exact pins for provider/serialization/vector boundaries established by the passing matrix. Do not loosen existing packages merely to force a resolution and do not borrow Agent Server's environment.

- [x] **Step 4: Run the paid/live matrix explicitly and freeze policy.**

```powershell
$env:RUN_KNOWLEDGE_PROVIDER_LIVE='1'
$env:RUN_KNOWLEDGE_QDRANT_LIVE='1'
uv run --frozen pytest tests/compatibility/knowledge -q -ra
Remove-Item Env:RUN_KNOWLEDGE_PROVIDER_LIVE
Remove-Item Env:RUN_KNOWLEDGE_QDRANT_LIVE
```

Expected: every open type and model contract passes on one lock. Write the observed accepted extensions and numeric limits to `provider_policy.py`. Derive archive safety limits deterministically as follows and record the calculated integers in the same file:

```text
max_entries = min(100000, max(4096, observed_max_entries * 4))
max_single_entry_bytes = min(2147483648, max(536870912, observed_largest_entry * 4))
max_total_expanded_bytes = min(8589934592, max(4294967296, observed_total_bytes * 4))
max_path_depth = 32
max_compression_ratio = min(1000, max(200, observed_max_ratio * 4))
```

If a real provider artifact exceeds a hard safety cap, stop for an explicit archive-policy review rather than silently raising the cap. If any core contract fails, record exact evidence, remove no existing capability, update the Spec/ADR, and stop at NO-GO. Excel or `.htm` alone may remain closed without blocking the rest because the Spec already marks them conditional.

- [x] **Step 5: Prove or reject Tauri native drag/drop path secrecy.**

Create a focused Rust/WebView smoke that listens for all built-in drag/drop events in the main WebView while Rust also observes the drop. The passing condition is: Rust obtains the selected path, React receives only `{intentId, displayNames, count, expiresAt}`, and no JS-visible event/payload/devtools log contains drive, parent directory or full path.

Run on Windows with the pinned app stack:

```powershell
Set-Location ../../desktop
pnpm tauri dev
```

Then execute the documented manual drop fixture and capture the application log plus WebView observation. If the pinned official handler exposes paths—as current source inspection predicts—set the main window's native drop behavior to the existing secure configuration, do not create the drop intent command/event, amend the Spec and acceptance copy to “Phase 1 uses native multi-file picker; drag/drop is deferred pending an officially supported Rust-only bridge,” and continue picker-only. Do not introduce Windows COM/OLE hooks or a third-party filesystem plugin inside this plan.

- [x] **Step 6: Verify no default test incurs cost and no fixture leaks data.**

```powershell
Set-Location ../backend/api-server
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/compatibility/knowledge -q -ra
rg -n "Bearer |sk-|OPENAI_API_KEY=.+|OPENROUTER_API_KEY=.+|MINERU_TOKEN=.+|[A-Z]:\\\\" tests/compatibility tests/fixtures src/modules/knowledge/provider_policy.py
git diff --check -- apps/backend/api-server apps/desktop/src-tauri/tests docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md
```

Expected: default compatibility invocation skips live cases, unit tests pass, secret/path scan returns no match, and the test collection is absent after cleanup.

- [x] **Step 7: Proposed commit checkpoint (not committed; no Git authorization).**

```powershell
git add apps/backend/api-server/pyproject.toml apps/backend/api-server/uv.lock apps/backend/api-server/src/modules/knowledge apps/backend/api-server/tests/compatibility apps/backend/api-server/tests/fixtures/knowledge apps/backend/api-server/tests/unit/modules/knowledge/test_provider_policy.py apps/desktop/src-tauri/tests/knowledge_drag_drop_compatibility.rs docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md
git diff --cached
git commit -m "test: freeze knowledge provider contracts"
```

Stage the Tauri/Spec paths only if the compatibility task actually created or changed them, and only with separate Git authorization.

### Task 3: Add Fail-fast Settings, Capability Health, and Knowledge Dependency Injection

**Files:**

- Modify: `apps/backend/api-server/.env.example`
- Modify: `apps/backend/api-server/src/infrastructure/config/settings.py`
- Modify: `apps/backend/api-server/src/infrastructure/app_factory.py`
- Modify: `apps/backend/api-server/src/interfaces/api/dependencies.py`
- Create: `apps/backend/api-server/tests/unit/infrastructure/test_knowledge_settings.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_dependencies.py`
- Modify: `apps/backend/api-server/tests/unit/infrastructure/test_settings.py`

**Interfaces and invariants:**

```python
class Settings(BaseSettings):
    mineru_token: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    openrouter_api_key: SecretStr | None = None
    qdrant_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:6333")
    qdrant_api_key: SecretStr | None = None
    knowledge_max_source_bytes: int = Field(default=2_147_483_648, ge=1)
    knowledge_worker_concurrency: int = Field(default=2, ge=1, le=8)
    knowledge_mineru_concurrency: int = Field(default=2, ge=1, le=8)
    knowledge_openai_concurrency: int = Field(default=4, ge=1, le=16)
    knowledge_openrouter_concurrency: int = Field(default=1, ge=1, le=8)
    knowledge_qdrant_write_concurrency: int = Field(default=2, ge=1, le=8)
```

`qdrant_url` accepts only loopback HTTP for Phase 1. Empty `QDRANT_API_KEY` normalizes to `None`. Missing cloud credentials do not prevent catalog/read/delete startup, but ingestion capability reports a safe unavailable reason and a job fails before source bytes leave staging.

- [x] **Step 1: Write failing settings tests.**

Require:

- all new secrets are redacted by `repr` and serialization;
- non-loopback, HTTPS-with-unapproved-host, userinfo, query and fragment in `QDRANT_URL` are rejected;
- `KNOWLEDGE_MAX_SOURCE_BYTES=2147483648` parses and zero/negative values fail;
- stage concurrency defaults are MinerU 2, OpenAI 4, OpenRouter 1 and Qdrant write 2; bounds fail closed and values are server-only;
- no knowledge secret appears in `allowed_origins`, Tauri launcher environment snapshots or `/ok`;
- a settings instance without provider credentials can create the app for catalog operations.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/infrastructure/test_knowledge_settings.py tests/unit/modules/knowledge/test_dependencies.py -q
```

Expected: fail because settings and dependency factory do not exist.

- [x] **Step 2: Extend `.env.example` with empty secrets and safe local defaults.**

```dotenv
MINERU_TOKEN=
OPENAI_API_KEY=
OPENROUTER_API_KEY=
QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=
KNOWLEDGE_MAX_SOURCE_BYTES=2147483648
KNOWLEDGE_WORKER_CONCURRENCY=2
KNOWLEDGE_MINERU_CONCURRENCY=2
KNOWLEDGE_OPENAI_CONCURRENCY=4
KNOWLEDGE_OPENROUTER_CONCURRENCY=1
KNOWLEDGE_QDRANT_WRITE_CONCURRENCY=2
```

Do not add `GEMINI_API_KEY`, provider model selectors, arbitrary base URLs, raw paths, or any `NEXT_PUBLIC_*` copy.

- [x] **Step 3: Add a typed integration bundle to the composition root.**

Define a test-replaceable bundle without global singletons:

```python
@dataclass(frozen=True, slots=True)
class KnowledgeIntegrations:
    mineru: MinerUPort
    text_embeddings: TextEmbeddingPort
    sparse_embeddings: SparseEmbeddingPort
    multimodal_embeddings: MultimodalEmbeddingPort
    vector_store: VectorStorePort

def create_app(
    settings: Settings | None = None,
    *,
    knowledge_integrations: KnowledgeIntegrations | None = None,
) -> FastAPI:
    ...
```

Store the integration bundle, artifact root and session factory in `app.state`; `get_knowledge_service(request)` validates exact types and constructs `KnowledgeService`. Unit tests inject fakes and never instantiate paid clients.

- [x] **Step 4: Expose safe capability health, not secret presence.**

Extend `/ok` only with stable booleans/categories, for example:

```json
{
  "ok": true,
  "service": "api-server",
  "schemaVersion": 1,
  "capabilities": {
    "knowledgeCatalog": "ready",
    "knowledgeIngestion": "configurationRequired"
  }
}
```

Do not list which token is absent. Existing readiness remains `ok: true` while the database is healthy; provider availability is a feature capability, not a reason for Tauri to kill the whole Business API.

- [x] **Step 5: Run focused and regression checks.**

```powershell
uv run --frozen pytest tests/unit/infrastructure/test_knowledge_settings.py tests/unit/modules/knowledge/test_dependencies.py -q
uv run --frozen pytest tests/unit/infrastructure/test_settings.py -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

Expected: new tests and existing settings tests pass; no client makes a network request during import/app construction.

- [x] **Step 6: Proposed commit checkpoint (not committed; Git mutation was not authorized).**

```powershell
git add apps/backend/api-server/.env.example apps/backend/api-server/src/infrastructure/config/settings.py apps/backend/api-server/src/infrastructure/app_factory.py apps/backend/api-server/src/interfaces/api/dependencies.py apps/backend/api-server/tests/unit/infrastructure/test_knowledge_settings.py apps/backend/api-server/tests/unit/modules/knowledge/test_dependencies.py apps/backend/api-server/tests/unit/infrastructure/test_settings.py
git diff --cached
git commit -m "feat: configure knowledge ingestion capabilities"
```

Run only with separate Git authorization.

### Task 4: Model Knowledge Catalog, Versions, Jobs, and the PostgreSQL Migration

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/enums.py`
- Create: `apps/backend/api-server/src/modules/knowledge/models.py`
- Create: `apps/backend/api-server/src/modules/knowledge/schemas.py`
- Create: `apps/backend/api-server/src/modules/knowledge/crud.py`
- Modify: `apps/backend/api-server/migrations/env.py`
- Create: `apps/backend/api-server/migrations/versions/0005_create_knowledge_records.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_schemas.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_migrations.py`

**Interfaces and invariants:**

Create these five tables with UUID primary keys and named constraints:

```text
knowledge_bases
  id, name, description, sort_order, state, created_at, updated_at

knowledge_documents
  id, knowledge_base_id, source_kind, source_identity_sha256,
  display_name, display_url, current_version_id, state, created_at, updated_at

knowledge_document_versions
  id, document_id, version_number, source_sha256, content_fingerprint_sha256,
  source_mime_type, source_size_bytes, segmented, segment_count,
  mineru_model, mineru_output_version, artifact_manifest_sha256,
  block_count, chunk_count, point_count, publish_state, created_at, published_at

knowledge_ingestion_jobs
  id, knowledge_base_id, document_id, version_id, source_kind,
  idempotency_key, display_name, stage, progress, attempt, checkpoint_json,
  full_source_url_private, source_url_sha256, provider_request_ids_json,
  provider_models_json, expected_counts_json, safe_error_category,
  confirmation_required, confirmed_at, created_at, updated_at, terminal_at

knowledge_deletion_jobs
  id, knowledge_base_id, document_id, target_kind, state, attempt,
  target_version_ids_json, artifact_roots_json, checkpoint_json,
  writes_blocked, qdrant_deleted, artifacts_deleted, metadata_finalized,
  safe_error_category, created_at, updated_at, terminal_at
```

Use PostgreSQL `JSONB`, not serialized Python repr. `full_source_url_private` is nullable and cleared at terminal state. Constraints enforce known enum strings, nonnegative counts/progress, positive version/attempt, one `(document_id, version_number)`, one `(knowledge_base_id, idempotency_key)`, and at most one nonterminal deletion journal for the same base/document target. Deletion target arrays contain only UUIDs and validated relative artifact roots.

- [x] **Step 1: Write schema and migration tests first.**

Tests require:

- all API DTOs reject extra fields and serialize camelCase;
- knowledge base name is trimmed, 1–120 characters; description is at most 1000;
- URL request contains exactly `url`; confirm/retry bodies are empty;
- public views cannot be constructed with private URL/path/artifact/provider fields;
- Alembic upgrade creates exactly five tables plus constraints/indexes;
- downgrade removes only those five tables;
- migration round-trip leaves existing Project/Workspace tables and data intact;
- `Base.metadata` includes both Project and Knowledge models with one Alembic head.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_schemas.py tests/integration/knowledge/test_knowledge_migrations.py -q
```

Expected: fail because models/migration are absent.

- [x] **Step 2: Define enums as string enums shared only within api-server.**

At minimum define `KnowledgeBaseState`, `DocumentState`, `VersionPublishState`, `SourceKind`, `IngestionStage`, `DeletionState`, `PointKind`, and the complete stable `KnowledgeErrorCategory` list from Spec section 17.1. Do not duplicate these enums in infrastructure or hard-code route strings outside the module.

- [x] **Step 3: Implement SQLAlchemy models and indexes.**

Required indexes include:

```text
knowledge_bases(sort_order, created_at)
knowledge_documents(knowledge_base_id, state)
unique knowledge_documents(knowledge_base_id, source_identity_sha256) where state <> 'deleted'
knowledge_document_versions(document_id, version_number unique)
knowledge_ingestion_jobs(knowledge_base_id, updated_at)
unique knowledge_ingestion_jobs(knowledge_base_id, idempotency_key)
knowledge_ingestion_jobs(stage) where stage is nonterminal
knowledge_deletion_jobs(state) where state not in ('deleted')
unique knowledge_deletion_jobs(knowledge_base_id) where target_kind = 'knowledge_base' and state not in ('deleted')
unique knowledge_deletion_jobs(knowledge_base_id, document_id) where target_kind = 'document' and state not in ('deleted')
```

`current_version_id` uses a deferrable composite ownership constraint so it can point only to a version belonging to the same document; publication switches it in one PostgreSQL transaction.

- [x] **Step 4: Implement and run the migration against a disposable database.**

```powershell
if ([string]::IsNullOrWhiteSpace($env:API_SERVER_TEST_ADMIN_URL)) {
  throw 'Set API_SERVER_TEST_ADMIN_URL in this shell to a disposable PostgreSQL maintenance URL.'
}
uv run --frozen pytest tests/integration/knowledge/test_knowledge_migrations.py -q
uv run --frozen alembic heads
```

The shell value is operator-provided and never copied into the plan, `.env`, test snapshot or log. Expected: one head, clean upgrade/downgrade/upgrade, existing business tables preserved.

- [x] **Step 5: Run type/style gates.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_schemas.py -q
uv run --frozen ruff format --check src tests migrations
uv run --frozen ruff check src tests migrations
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

- [x] **Step 6: Proposed commit checkpoint (not committed; Git mutation was not authorized).**

```powershell
git add apps/backend/api-server/src/modules/knowledge/enums.py apps/backend/api-server/src/modules/knowledge/models.py apps/backend/api-server/src/modules/knowledge/schemas.py apps/backend/api-server/src/modules/knowledge/crud.py apps/backend/api-server/migrations/env.py apps/backend/api-server/migrations/versions/0005_create_knowledge_records.py apps/backend/api-server/tests/unit/modules/knowledge/test_schemas.py apps/backend/api-server/tests/integration/knowledge/test_knowledge_migrations.py
git diff --cached
git commit -m "feat: persist knowledge catalog and ingestion jobs"
```

Run only with separate Git authorization and use the reconciled migration filename from Task 1.

### Task 5: Build the Immutable Artifact Store and Archive Security Boundary

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/artifacts/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/artifacts/path_policy.py`
- Create: `apps/backend/api-server/src/modules/knowledge/artifacts/store.py`
- Create: `apps/backend/api-server/src/modules/knowledge/artifacts/manifest.py`
- Create: `apps/backend/api-server/src/modules/knowledge/artifacts/archive.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_path_policy.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_store.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_archive.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_manifest.py`

**Interfaces and invariants:**

```python
class ArtifactStore:
    def stage_source(self, job_id: UUID, source: BinaryIO, suffix: str) -> StagedSource: ...
    def commit_source(self, ids: ArtifactIds, staged: StagedSource) -> ArtifactRecord: ...
    def write_immutable(self, ids: ArtifactIds, relative_name: PurePosixPath, data: BinaryIO) -> ArtifactRecord: ...
    def open_verified(self, reference: ArtifactReference) -> BinaryIO: ...
    def delete_version_tree(self, ids: ArtifactIds) -> None: ...

class SafeArchiveExtractor:
    def extract(self, archive: Path, destination: Path) -> tuple[ArtifactRecord, ...]: ...
```

Callers identify artifacts only by UUIDs and fixed relative roles. No method accepts an arbitrary absolute deletion target or caller-supplied `../` path.

- [x] **Step 1: Write adversarial failing tests.**

Cover:

- path traversal, absolute paths, alternate data streams, Windows drive/UNC/device paths, reserved names, trailing dots/spaces and case-fold collisions;
- symlink, junction/reparse point, non-regular file and source replacement during copy;
- streaming SHA-256 and byte counting without `read()` of the full 2 GiB source;
- free-space preflight and mid-copy exhaustion while reserving room for the source, provider ZIP, extraction and derived staging; no partial batch may consume an unbounded disk budget;
- staging on the same volume, file flush + `fsync`, atomic rename, immutable destination and retry idempotency;
- ZIP `../`, absolute member, symlink/device mode, duplicate/case-fold path, excessive depth/count/entry/total bytes/compression ratio;
- extraction failure moves only the job-owned tree to `quarantine/{job_id}`;
- deletion resolves and rechecks the exact version path under `knowledge/artifacts`, never data dir/workspace/home root;
- manifest entries contain only relative POSIX references, media type, source stage, size and SHA-256.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_artifact_path_policy.py tests/unit/modules/knowledge/test_artifact_store.py tests/unit/modules/knowledge/test_artifact_archive.py tests/unit/modules/knowledge/test_artifact_manifest.py -q
```

Expected: fail because artifact boundary is absent.

- [x] **Step 2: Implement the fixed artifact layout.**

Use exactly:

```text
knowledge/artifacts/{base_id}/{document_id}/{version_id}/
  source/original.{ext}
  source/source.json
  mineru/segments/{segment_id}/raw-result.zip
  mineru/segments/{segment_id}/extracted/**
  derived/source-segments.json
  derived/segments/{segment_id}.pdf
  derived/normalized-blocks.jsonl
  derived/chunks.jsonl
  derived/visuals/**
  manifests/artifacts.json
  manifests/coverage.json
knowledge/staging/{job_id}/
  embedding-batches/{provider}-{ordinal}.json
knowledge/quarantine/{job_id}/
```

Unknown MinerU files remain in `extracted/**`; never select only known extensions during extraction or manifest generation.

- [x] **Step 3: Implement streaming commit and immutable writes.**

Copy in bounded chunks, compare pre/post metadata, hash during copy, reject empty/changed/oversized sources, flush, fsync and atomic rename. On Windows open the selected file without following reparse points and verify the final handle refers to a regular file. A failed operation cleans only its own staging file; a committed source is never overwritten.

- [x] **Step 4: Implement safe archive extraction with Task 2 limits.**

Validate the entire central directory before creating output, then stream each member with a second live byte counter. Generate an artifact manifest for the ZIP and every extracted/derived file. JSON serialization is deterministic (`sort_keys=True`, UTF-8, newline terminated) so manifest SHA-256 is reproducible.

- [x] **Step 5: Run tests and redaction scan.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_artifact_*.py -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
rg -n "absolute_path|selected_path|[A-Z]:\\\\|file://" apps/backend/api-server/src/modules/knowledge/artifacts apps/backend/api-server/tests/unit/modules/knowledge
git diff --check -- apps/backend/api-server
```

Expected: artifact tests pass. Any path-like values appear only in private boundary tests/implementation parameters, never manifest assertions, log text or public schemas.

- [x] **Step 6: Proposed commit checkpoint (not committed; Git mutation was not authorized).**

```powershell
git add apps/backend/api-server/src/modules/knowledge/artifacts apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_path_policy.py apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_store.py apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_archive.py apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_manifest.py
git diff --cached
git commit -m "feat: preserve immutable knowledge artifacts"
```

Run only with separate Git authorization.

### Task 6: Implement the Knowledge Catalog and Read-only Document APIs

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/service.py`
- Create: `apps/backend/api-server/src/modules/knowledge/routes.py`
- Modify: `apps/backend/api-server/src/interfaces/api/dependencies.py`
- Modify: `apps/backend/api-server/src/interfaces/api/v1/__init__.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_knowledge_service.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_catalog_api.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py`

**Interfaces and invariants:**

```python
class KnowledgeService:
    def get_ingestion_policy(self) -> KnowledgeIngestionPolicyView: ...
    async def create_base(self, request: KnowledgeBaseCreate) -> KnowledgeBaseView: ...
    async def list_bases(self, include_deleting: bool = False) -> list[KnowledgeBaseView]: ...
    async def get_base(self, knowledge_base_id: UUID) -> KnowledgeBaseDetailView: ...
    async def patch_base(self, knowledge_base_id: UUID, request: KnowledgeBasePatch) -> KnowledgeBaseView: ...
    async def list_documents(self, knowledge_base_id: UUID) -> list[KnowledgeDocumentView]: ...
    async def get_document(self, knowledge_base_id: UUID, document_id: UUID) -> KnowledgeDocumentDetailView: ...
    async def list_versions(self, knowledge_base_id: UUID, document_id: UUID) -> list[KnowledgeVersionView]: ...
```

Task 16 now wires document and knowledge-base deletion through the persisted deletion coordinator; DELETE routes return only its safe journal projection.

- [x] **Step 1: Write failing unit/integration tests.**

Require ingestion-policy/create/list/detail/rename/description/sort, deterministic extension and catalog ordering, not-found, deleting-state rejection, base/document ownership checks, document/version DTOs, public bearer auth, CORS/host behavior, and absence of internal/private fields in response and OpenAPI. The policy response must be derived from `MINERU_POLICY` plus app resource limits, never from a second route-local list.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_knowledge_service.py tests/integration/knowledge/test_knowledge_catalog_api.py tests/integration/knowledge/test_knowledge_security.py -q
```

Expected: fail because service/routes are absent.

- [x] **Step 2: Implement catalog transactions and safe views.**

Follow the existing Project service pattern: one `async_sessionmaker`, explicit transaction per mutation, row locks for state transitions, SQL ordering by `sort_order, created_at, id`, and typed domain exceptions. `KnowledgeService` returns Pydantic views, never ORM rows.

- [x] **Step 3: Register only implemented public routes.**

Add `/knowledge-ingestion-policy`, `/knowledge-bases` and nested GET routes under the existing `/api/v1` aggregator. Every route uses `require_public_principal`, includes `tags=["knowledge"]`, and contains no transaction or provider construction. The safe policy endpoint is the authoritative cross-language source for Tauri picker filters and frontend upload copy.

- [x] **Step 4: Verify API isolation and regression.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_knowledge_service.py -q
uv run --frozen pytest tests/integration/knowledge/test_knowledge_catalog_api.py tests/integration/knowledge/test_knowledge_security.py -q
uv run --frozen pytest tests/integration/test_projects_api.py tests/integration/test_project_security.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

Expected: knowledge catalog passes and Project API behavior is unchanged.

- [x] **Step 5: Proposed commit checkpoint (not committed; Git mutation was not authorized).**

```powershell
git add apps/backend/api-server/src/modules/knowledge/service.py apps/backend/api-server/src/modules/knowledge/routes.py apps/backend/api-server/src/interfaces/api/dependencies.py apps/backend/api-server/src/interfaces/api/v1/__init__.py apps/backend/api-server/tests/unit/modules/knowledge/test_knowledge_service.py apps/backend/api-server/tests/integration/knowledge/test_knowledge_catalog_api.py apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py
git diff --cached
git commit -m "feat: add global knowledge catalog APIs"
```

Run only with separate Git authorization.

### Task 7: Stage Native Files, Enforce the Accepted Matrix, and Deduplicate Safely

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/ports.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/sources/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/sources/local_file.py`
- Create: `apps/backend/api-server/src/modules/knowledge/internal_routes.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/service.py`
- Modify: `apps/backend/api-server/src/interfaces/api/internal/v1/__init__.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_local_file_source.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_local_file_ingestion_api.py`
- Modify: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py`

**Interfaces and invariants:**

```python
class LocalFileSource:
    def stage(self, job_id: UUID, selected_path: str) -> StagedSource: ...

class KnowledgeService:
    async def accept_local_files(
        self,
        knowledge_base_id: UUID,
        request: LocalFileIngestionRequest,
    ) -> tuple[KnowledgeIngestionView, ...]: ...
```

The internal HTTP response is returned only after every accepted file has been copied, hashed, fsynced/atomically renamed and committed to PostgreSQL. Provider work is not performed in the request.

- [x] **Step 1: Write failing source-policy tests.**

Cover regular files, symlink/reparse rejection, empty/unreadable/changed-during-copy, 2 GiB local ceiling, extension/signature mismatch, accepted extension set from `MINERU_POLICY`, 20-file request/ordinal uniqueness, safe per-file error mapping, and absence of raw path in `repr`, response, exception and captured logs.

Also assert:

- same knowledge base + same source SHA-256 returns `duplicate_content` referencing the existing document/version without provider work;
- same bytes in a different knowledge base create an independent version lifecycle;
- same display filename with changed bytes creates a new version;
- renamed file with identical bytes updates only safe display metadata and does not create another vector set.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_local_file_source.py tests/integration/knowledge/test_local_file_ingestion_api.py -q
```

Expected: fail because source acceptance/internal route do not exist.

- [x] **Step 2: Implement extension plus basic signature validation.**

Use one mapping derived from `MINERU_POLICY` for picker/API/source routing. Validate signatures for PDF and common image/container formats; legacy Office and HTML still receive bounded content checks. A suffix is never sufficient by itself. Excel and `.htm` are absent unless Task 2 proved them.

For local files, derive `source_identity_sha256` from `"local_file\0" + NFC(NFC(display_name).casefold())`, never from the selected path. Under a document row lock, the same identity with changed source bytes creates the next version. Independently search published versions by full source SHA-256 within the base so renamed identical bytes resolve to the existing version; update display identity only when the target identity is conflict-free.

- [x] **Step 3: Implement per-file transactions and staging.**

Process selections in ordinal order. Each file receives its own job/transaction/result so a bad sibling cannot erase a staged good file. Before each copy, use `shutil.disk_usage()` plus the measured Task 2 expansion policy to reserve task-owned staging space while preserving a configured safety floor; reject that file as `insufficient_storage` before provider work if the budget cannot be met. The idempotency key plus base ID returns the original ordered result on a retry and never reopens user paths. Startup recovery removes or quarantines only stale job-owned staging roots after reconciling their PostgreSQL checkpoint.

- [x] **Step 4: Add the Tauri-only endpoint and OpenAPI exclusion.**

Register only:

```python
router = APIRouter(
    prefix="/knowledge-bases",
    include_in_schema=False,
    dependencies=[Depends(require_tauri_principal)],
)
```

The exact route is `POST /{knowledge_base_id}/ingestions`; public and agent credentials receive 403, missing/wrong tokens receive the existing safe auth categories.

- [x] **Step 5: Run focused, security and Project intent regressions.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_local_file_source.py -q
uv run --frozen pytest tests/integration/knowledge/test_local_file_ingestion_api.py tests/integration/knowledge/test_knowledge_security.py tests/integration/test_workspace_intents.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

- [x] **Step 6: Proposed commit checkpoint (not committed; Git mutation was not authorized).**

```powershell
git add apps/backend/api-server/src/modules/knowledge/ingestion apps/backend/api-server/src/modules/knowledge/internal_routes.py apps/backend/api-server/src/modules/knowledge/service.py apps/backend/api-server/src/interfaces/api/internal/v1/__init__.py apps/backend/api-server/tests/unit/modules/knowledge/test_local_file_source.py apps/backend/api-server/tests/integration/knowledge/test_local_file_ingestion_api.py apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py
git diff --cached
git commit -m "feat: stage native knowledge sources"
```

Run only with separate Git authorization.

### Task 8: Segment Oversized PDFs Without Losing Page Ownership

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/sources/pdf_segments.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_pdf_segments.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_pdf_confirmation.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/service.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/routes.py`

**Interfaces and invariants:**

```python
@dataclass(frozen=True, slots=True)
class SourceSegment:
    id: UUID
    core_page_start: int
    core_page_end: int
    submitted_page_start: int
    submitted_page_end: int
    sha256: str
    size_bytes: int

class PdfSegmenter:
    def plan(self, source: Path) -> PdfSegmentPlan: ...
    def materialize(self, source: Path, plan: PdfSegmentPlan, output: Path) -> tuple[SourceSegment, ...]: ...
```

Submitted segments use the provider page ceiling from Task 2, target at most 180 MiB, and carry at most two overlap pages. Every original page has exactly one core owner.

- [x] **Step 1: Write failing deterministic segmentation tests.**

Generate synthetic PDFs in test temp directories for 200/201/401 pages plus the rejected documented 600/601-page cases, byte-only over-limit, both-over-limit, encrypted/unreadable, one-page >180 MiB and >2 GiB source metadata. Assert continuous core ranges, bounded submitted ranges, overlap, deterministic segment IDs/manifests, no duplicate core owner, and original-to-local page mapping.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_pdf_segments.py tests/integration/knowledge/test_pdf_confirmation.py -q
```

Expected: fail because segmenter and confirmation route do not exist.

- [x] **Step 2: Implement page-preserving segmentation and adaptive bisection.**

Use `pypdf` to copy original page objects without rasterization, print dialog or Office automation. If an initial segment exceeds the target, bisect its core range and recompute overlap until both page and byte ceilings pass. A one-page segment may receive lossless stream/object compaction; if it still exceeds the target, return `pdf_single_page_too_large` and preserve the original without Qdrant writes.

- [x] **Step 3: Persist `source-segments.json` and confirmation semantics.**

Every file, including a small PDF, gets a `full` segment record. If `segment_count > 5`, transition to `awaiting_confirmation` before any provider call. `POST /api/v1/knowledge-ingestions/{job_id}/confirm` atomically stamps `confirmed_at` only from that state and enqueues the existing job; replay is idempotent, and the body cannot alter ranges/models/limits.

- [x] **Step 4: Verify Office/image oversize behavior.**

Add cases that oversized Office/image inputs become `action_required/oversize_requires_pdf`; no binary splitting, external renderer, re-encoding or Qdrant write occurs.

- [x] **Step 5: Run focused checks.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_pdf_segments.py tests/integration/knowledge/test_pdf_confirmation.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

- [x] **Step 6: Proposed commit checkpoint (not committed; Git mutation was not authorized).**

```powershell
git add apps/backend/api-server/src/modules/knowledge/ingestion/sources/pdf_segments.py apps/backend/api-server/src/modules/knowledge/service.py apps/backend/api-server/src/modules/knowledge/routes.py apps/backend/api-server/tests/unit/modules/knowledge/test_pdf_segments.py apps/backend/api-server/tests/integration/knowledge/test_pdf_confirmation.py
git diff --cached
git commit -m "feat: segment oversized knowledge PDFs"
```

Run only with separate Git authorization.

### Task 9: Add Public HTTPS URL Sources With SSRF-safe Routing

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/sources/url.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/service.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/routes.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_url_source.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_url_ingestion_api.py`
- Modify: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py`

**Interfaces and invariants:**

```python
class UrlSourceRouter:
    async def prepare(self, url: SecretStr, job_id: UUID) -> PreparedUrlSource: ...

PreparedUrlSource = DirectFileSource | PublicWebPageSource
```

Direct files are streamed into the same immutable source path and file pipeline. Web pages are submitted to MinerU crawl without turning api-server into a generic HTTP proxy.

- [x] **Step 1: Write failing URL parser, DNS and redirect tests.**

Use a fake resolver/transport to cover the common preflight: one absolute HTTPS URL; no userinfo/fragment; no explicit non-443 port; reject IP literal, localhost, loopback, private, link-local, multicast, reserved and mixed public/private DNS answers. For api-server-owned direct-file downloads additionally cover IP pinning/connection verification, re-resolution on every redirect, maximum three redirects, DNS rebinding, missing/misleading Content-Length and streaming byte ceiling. Separately cover file-vs-HTML classification, unsupported content type and query-token redaction. Do not claim api-server controls redirects or DNS resolution performed later inside MinerU's external crawler.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_url_source.py tests/integration/knowledge/test_url_ingestion_api.py -q
```

Expected: fail because URL router/route do not exist.

- [x] **Step 2: Implement canonical identity and private URL lifetime.**

Normalize scheme, IDNA host, default port and path; preserve the query only in the private canonical identity because it can change content. Persist SHA-256 of `"url\0" + canonical_full_url` plus a display URL containing scheme/host/safe path only. Keep the full URL only in `full_source_url_private` while an active/retryable job needs it; clear it on `published`, `terminal_failed`, `action_required` that cannot retry, or deletion. Never echo it in API/errors/log/Qdrant/manifest.

- [x] **Step 3: Implement direct-file download.**

Use an `aiohttp.ClientSession(trust_env=False)` with no caller headers/cookies/auth, default certificate verification, `Accept-Encoding: identity`, bounded connect/read/overall deadlines and manual redirects. For each hop, resolve once, reject any non-public answer, then use a per-hop `TCPConnector` with a narrow `AbstractResolver` that returns only those approved addresses while retaining the original hostname for Host/SNI/certificate validation; force-close before the next hop. Stream bytes through `ArtifactStore.stage_source`; classify using response content type, content disposition, final safe path suffix and signature, then reuse local hash/PDF routing. Never fall back to a second unpinned resolver or environment proxy.

- [x] **Step 4: Implement web-page intent.**

For public HTML, create a `web_page` source record and hand only the preflight-validated URL to the fixed MinerU crawl integration in Task 10. Record this as an external-provider fetch boundary: api-server rejects obvious private/credential-bearing inputs but cannot pin MinerU's later DNS/redirect resolution, so tests and UI must not describe webpage crawl as equivalent to the direct-download SSRF guarantee. Do not reuse WebView cookies, browser screenshot, arbitrary headers or raw HTML fetched from a local/private address.

- [x] **Step 5: Register `POST .../url-ingestions` and verify security.**

The request schema has exactly `{ "url": "https://..." }`; one request creates one job and returns a safe view without URL echo. Require an idempotency header with a validated UUID.

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_url_source.py tests/integration/knowledge/test_url_ingestion_api.py tests/integration/knowledge/test_knowledge_security.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/ingestion/sources/url.py apps/backend/api-server/src/modules/knowledge/service.py apps/backend/api-server/src/modules/knowledge/routes.py apps/backend/api-server/tests/unit/modules/knowledge/test_url_source.py apps/backend/api-server/tests/integration/knowledge/test_url_ingestion_api.py apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py
git diff --cached
git commit -m "feat: accept safe knowledge URL sources"
```

Run only with separate Git authorization.

### Task 10: Integrate Official MinerU and Preserve Every Returned Artifact

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/integrations/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/integrations/mineru.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/parse.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_mineru_integration.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_mineru_stage.py`

**Interfaces and invariants:**

```python
class MinerUPort(Protocol):
    async def submit_file(self, segment: SourceSegmentInput) -> MinerUSubmission: ...
    async def submit_webpage(self, source: PublicWebPageSource) -> MinerUSubmission: ...
    async def poll(self, submission: MinerUSubmission) -> MinerUStatus: ...
    async def save_all(self, submission: MinerUSubmission, destination: Path) -> MinerUArtifactSet: ...
```

The concrete class is named by the official boundary, such as `MinerUClient`; do not create a product-prefixed Loader/Adapter and do not use `langchain-mineru` as the task/artifact owner.

`MinerUSubmission` is a tagged identity: local upload carries `batch_id` plus the
caller-generated `data_id` echoed by the provider; a single URL task carries the
official `task_id`. Persist the tag and identifiers privately. Batch rows need not
have a task ID or numeric `err_code`; classify their documented `err_msg` once at
the boundary without publishing raw text. HTML output requires `full.md` and
`main.html`, not the PDF content-list schema. Retain every returned file and derive
any application HTML blocks with explicit provenance rather than inventing provider JSON.

- [x] **Step 1: Write fake-port contract tests before concrete code.**

Cover file submit, HTML crawl, progress, terminal success, auth/rate-limit/unavailable/parse failure, corrupt/missing ZIP, `save_all` partial output, deadline, retry-after, provider request ID redaction, and per-segment resume. Assert no provider call before high-segment confirmation.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_mineru_integration.py tests/integration/knowledge/test_mineru_stage.py -q
```

Expected: fail because MinerU port/stage are absent.

- [x] **Step 2: Implement the official SDK wrapper from Task 2 evidence.**

Use only methods demonstrated by the pinned compatibility suite. Execute blocking SDK file/ZIP operations via `asyncio.to_thread`; use bounded polling with jitter and persisted tagged submission identity. Use documented HTTP where the SDK loses batch identity or hides raw ZIP bytes; never depend on private SDK fields. Map raw provider status/errors once into stable domain categories and never serialize raw exceptions.

- [x] **Step 3: Save and verify complete per-segment output.**

For every segment, save `raw-result.zip`, then use `SafeArchiveExtractor` to preserve all returned files. Cross-check SDK result fields, ZIP members, `content_list_v2.json`, `content_list.json`, `middle.json`, Markdown/HTML/LaTeX and every asset; missing referenced content returns `mineru_output_invalid`. Unknown files are manifested and retained.

- [x] **Step 4: Persist parse checkpoints.**

After submit write `mineru_submitted` with the tagged submission identity; polling writes `mineru_processing` progress without content; only after ZIP/extraction hashes are committed write `artifacts_saved`. A retry with a valid `artifacts_saved` checkpoint never resubmits MinerU.

- [x] **Step 5: Run focused and opt-in live contract tests.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_mineru_integration.py tests/integration/knowledge/test_mineru_stage.py -q
$env:RUN_KNOWLEDGE_PROVIDER_LIVE='1'
uv run --frozen pytest tests/compatibility/knowledge/test_mineru_contract.py -q -ra
Remove-Item Env:RUN_KNOWLEDGE_PROVIDER_LIVE
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

Expected: fakes and live synthetic fixture both prove full artifacts; any live skip is recorded as a release limitation.

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/integrations apps/backend/api-server/src/modules/knowledge/ingestion/stages apps/backend/api-server/tests/unit/modules/knowledge/test_mineru_integration.py apps/backend/api-server/tests/integration/knowledge/test_mineru_stage.py
git diff --cached
git commit -m "feat: preserve complete MinerU results"
```

Run only with separate Git authorization.

### Task 11: Normalize Every MinerU Boundary and Build the Coverage Ledger

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/normalize.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/coverage.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_normalize.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_coverage.py`
- Create: `apps/backend/api-server/tests/fixtures/knowledge/mineru-boundaries.json`

**Interfaces and invariants:**

```python
class NormalizedBlock(BaseModel):
    block_id: UUID
    source_format: Literal["content_list_v2", "content_list", "middle", "derived"]
    source_pointer: str
    type: str
    sub_type: str | None
    parent_block_id: UUID | None
    previous_block_id: UUID | None
    next_block_id: UUID | None
    page_index: int | None
    bbox: tuple[float, float, float, float] | None
    page_size: tuple[float, float] | None
    bbox_coordinate_space: str | None
    section_path: tuple[str, ...]
    reading_order: int
    text: str | None
    text_format: TextFormat | None
    captions: tuple[str, ...]
    footnotes: tuple[str, ...]
    asset_refs: tuple[ArtifactReference, ...]
    raw_block: dict[str, object]
    raw_block_sha256: str
```

Source priority is `content_list_v2` → `content_list` → `middle` → other returned representations. Lower-priority formats enrich/cross-check but never erase the exact raw object from the selected boundary.

- [x] **Step 1: Write a failing boundary matrix.**

Fixtures include text, title, image, standalone source image, chart, table with HTML/Markdown and screenshot, formula with LaTeX/image, code, list, header/footer/page number/aside/reference, nested caption/footnote and an unknown type. Assert deterministic IDs/pointers/hashes, relations, reading order, page remap across segments, overlap core-owner dedupe, and preservation of every field.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_normalize.py tests/unit/modules/knowledge/test_coverage.py -q
```

Expected: fail because normalizer/coverage types are absent.

- [x] **Step 2: Implement source-aware normalization.**

Derive child blocks for nested captions/footnotes instead of concatenating them away. Map segment-local pages to original pages using `source-segments.json`; only core-owner blocks become canonical while overlap observations are recorded as dedupe provenance. If the original is an image and MinerU provides no asset, reference the immutable source image.

- [x] **Step 3: Preserve unknown formats fail-closed.**

Unknown objects become `type="unknown"` with exact `raw_block`, extractable text/assets and stable pointer. If no searchable text or visual reference can be formed, return `mineru_output_unsupported`; never silently mark it complete.

- [x] **Step 4: Write immutable normalized JSONL and initial coverage records.**

Each JSONL line is canonical UTF-8 JSON. Initial coverage contains source pointer/hash, normalized block IDs, assets/hashes, empty chunk/point/vector arrays, warnings and `coverage_status="pending"`. The manifest itself is hashed and recorded in the artifact manifest.

- [x] **Step 5: Verify losslessness.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_normalize.py tests/unit/modules/knowledge/test_coverage.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

Expected: the number of raw content-bearing boundaries equals the number represented by coverage entries; auxiliary and unknown types are not dropped.

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/ingestion/stages/normalize.py apps/backend/api-server/src/modules/knowledge/ingestion/stages/coverage.py apps/backend/api-server/tests/unit/modules/knowledge/test_normalize.py apps/backend/api-server/tests/unit/modules/knowledge/test_coverage.py apps/backend/api-server/tests/fixtures/knowledge/mineru-boundaries.json
git diff --cached
git commit -m "feat: preserve MinerU knowledge boundaries"
```

Run only with separate Git authorization.

### Task 12: Create Structure-aware, Token-counted Chunks

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/chunk.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_chunk.py`
- Create: `apps/backend/api-server/tests/fixtures/knowledge/chunk-cases.json`

**Interfaces and invariants:**

```python
class KnowledgeChunk(BaseModel):
    chunk_id: UUID
    block_ids: tuple[UUID, ...]
    ordinal: int
    previous_chunk_id: UUID | None
    next_chunk_id: UUID | None
    section_path: tuple[str, ...]
    page_range: tuple[int, int] | None
    bbox_list: tuple[tuple[float, float, float, float], ...]
    content: str
    text_format: TextFormat
    token_count: int
```

Baseline target is 800 tokens with 120-token overlap measured by the tokenizer used for OpenAI inputs. No chunk crosses knowledge base, document, version, section or incompatible block type.

- [x] **Step 1: Write failing splitter tests.**

Cover Chinese/English mixed engineering text, Markdown headings, very long sections, tables with repeated caption/header, formulas, code language boundaries, lists, short auxiliary blocks, multi-page ranges and stable retry IDs. Assert token counts rather than character approximations.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_chunk.py -q
```

Expected: fail because chunk stage is absent.

- [x] **Step 2: Implement the two-stage official splitter composition.**

Use `MarkdownHeaderTextSplitter` to retain heading metadata, then `RecursiveCharacterTextSplitter.from_tiktoken_encoder()` for oversize sections. Keep table/formula/code-specific rules outside generic text concatenation. Tables split by row groups only when required and repeat column headers/caption; their full visual block remains separate.

- [x] **Step 3: Update coverage and persist chunks.**

Write canonical `derived/chunks.jsonl`; update each source boundary with all related chunk IDs. Empty textual blocks may have no text chunk only when their visual point requirement remains pending and explicit.

- [x] **Step 4: Run focused checks.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_chunk.py tests/unit/modules/knowledge/test_coverage.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

- [ ] **Step 5: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/ingestion/stages/chunk.py apps/backend/api-server/tests/unit/modules/knowledge/test_chunk.py apps/backend/api-server/tests/fixtures/knowledge/chunk-cases.json
git diff --cached
git commit -m "feat: chunk normalized knowledge content"
```

Run only with separate Git authorization.

### Task 13: Generate Text Dense, BM25 Sparse, and Multimodal Dense Embeddings

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/integrations/openai_embeddings.py`
- Create: `apps/backend/api-server/src/modules/knowledge/integrations/openrouter_embeddings.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/embed.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_openai_embeddings.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_openrouter_embeddings.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_sparse_embeddings.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_embedding_stage.py`

**Interfaces and invariants:**

```python
class TextEmbeddingPort(Protocol):
    async def embed_documents(self, inputs: tuple[TextEmbeddingInput, ...]) -> tuple[DenseEmbedding, ...]: ...

class SparseEmbeddingPort(Protocol):
    async def embed_documents(self, inputs: tuple[str, ...]) -> tuple[SparseEmbedding, ...]: ...

class MultimodalEmbeddingPort(Protocol):
    async def embed_assets(self, inputs: tuple[MultimodalEmbeddingInput, ...]) -> tuple[DenseEmbedding, ...]: ...
```

Every result carries `model`, `dimensions`, `input_sha256`, provider request ID/usage where available. Vector values live only in memory, a bounded job-private `knowledge/staging/{job_id}/embedding-batches` recovery cache, and Qdrant—not ordinary logs, PostgreSQL columns or published artifact manifests. Each cache file is atomically written, permission-restricted, hashed in the checkpoint and removed only after its Qdrant vector slots have been verified.

- [x] **Step 1: Write failing provider and orchestration tests.**

Require batching, order preservation, exact vector lengths, finite floats, atomic recovery-cache writes, input-hash cache reuse, cache corruption rejection, rate-limit/deadline/backoff mapping, partial batch rejection, request-ID/usage metadata, text-content redaction, and no retry of already verified embeddings. Cover image, chart, table and formula separately; never combine unrelated boundaries into one Gemini input.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_openai_embeddings.py tests/unit/modules/knowledge/test_openrouter_embeddings.py tests/unit/modules/knowledge/test_sparse_embeddings.py tests/integration/knowledge/test_embedding_stage.py -q
```

Expected: fail because integrations/stage are absent.

- [x] **Step 2: Implement OpenAI text dense.**

Use `OpenAIEmbeddings(model="text-embedding-3-small", dimensions=1536)` with the api-server key, batch only normalized chunk text plus necessary section context, validate 1536 finite values, and record usage if the pinned client exposes it. Never send paths/raw JSON/duplicate asset metadata.

- [x] **Step 3: Implement FastEmbed BM25 sparse.**

Instantiate the pinned FastEmbed sparse model as `Qdrant/bm25`, execute CPU work off the event loop, validate sorted indices and aligned finite values, and retain the exact model/tokenizer version in point metadata. Do not call Qdrant Cloud inference.

- [x] **Step 4: Implement OpenRouter Gemini multimodal dense.**

POST only to the fixed official embeddings endpoint with:

```json
{
  "model": "google/gemini-embedding-2",
  "dimensions": 768,
  "encoding_format": "float",
  "input": ["one independently attributable text/image/mixed item per boundary"]
}
```

Use the exact multimodal object/lifecycle proven in Task 2. If conversion is required, write a hashed PNG/JPEG compatibility copy under `derived/visuals` and preserve the raw asset. Data URLs/request bodies/vectors never enter logs/manifests/Qdrant payloads. Any missing visual vector fails the version.

- [x] **Step 5: Update coverage expectations and verify live contracts.**

Text-bearing boundaries expect `text_dense` and `text_sparse`; visual boundaries expect `multimodal_dense` plus text vectors when captions/OCR/context exist. Persist one verified recovery batch before advancing the embedding checkpoint; Task 14 consumes these batches idempotently and Task 15 removes them only after Qdrant verification. Run:

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_*embeddings.py tests/integration/knowledge/test_embedding_stage.py -q
$env:RUN_KNOWLEDGE_PROVIDER_LIVE='1'
uv run --frozen pytest tests/compatibility/knowledge/test_embedding_contracts.py -q -ra
Remove-Item Env:RUN_KNOWLEDGE_PROVIDER_LIVE
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

Expected: all fake tests pass; live evidence proves exact models/dimensions or is explicitly a release blocker.

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/integrations/openai_embeddings.py apps/backend/api-server/src/modules/knowledge/integrations/openrouter_embeddings.py apps/backend/api-server/src/modules/knowledge/ingestion/stages/embed.py apps/backend/api-server/tests/unit/modules/knowledge/test_openai_embeddings.py apps/backend/api-server/tests/unit/modules/knowledge/test_openrouter_embeddings.py apps/backend/api-server/tests/unit/modules/knowledge/test_sparse_embeddings.py apps/backend/api-server/tests/integration/knowledge/test_embedding_stage.py
git diff --cached
git commit -m "feat: embed multimodal knowledge content"
```

Run only with separate Git authorization.

### Task 14: Create and Validate the Qdrant Collection, Indexes, and Idempotent Points

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/stages/indexing.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_qdrant_integration.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_qdrant_indexing.py`

**Interfaces and invariants:**

```python
class VectorStorePort(Protocol):
    async def ensure_schema(self) -> None: ...
    async def upsert_points(self, knowledge_base_id: UUID, points: tuple[KnowledgePoint, ...]) -> None: ...
    async def verify_points(self, knowledge_base_id: UUID, point_ids: tuple[UUID, ...]) -> PointVerification: ...
    async def delete_document(self, knowledge_base_id: UUID, document_id: UUID) -> None: ...
    async def delete_base(self, knowledge_base_id: UUID) -> None: ...
```

No unfiltered query/delete method exists. This phase intentionally provides no similarity-search method.

- [x] **Step 1: Write failing schema and point tests.**

Using a fake client for unit tests and a unique live collection for integration, require exact three-vector schema, dimensions/distances/IDF modifier, indexes created before first point, `is_tenant=True`, partial named vectors, deterministic UUIDs, all eight point kinds, safe payload allowlist, oversized raw-block externalization without searchable-text loss, byte-aware batch upsert with wait, retry idempotency, tenant-isolated count/read/delete and schema mismatch refusal.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_qdrant_integration.py tests/integration/knowledge/test_qdrant_indexing.py -q
```

Expected: fail because Qdrant integration/index stage are absent.

- [x] **Step 2: Implement fail-closed collection reconciliation.**

If `knowledge` is absent, create it with exact dense/sparse configs, then create all payload indexes before data. If present, compare every vector name/type/dimension/distance/modifier and payload index. Any mismatch returns `qdrant_schema_mismatch`; never delete, recreate, rename or auto-upgrade an operator-owned collection.

- [x] **Step 3: Build allowlisted points.**

Map each chunk/block to `text_chunk`, `image`, `chart`, `table`, `formula`, `code`, `auxiliary` or `unknown`. Payload includes the Spec section 14.3 fields, relative artifact references and a Qdrant-safe canonical projection of the raw block. Original provider JSON bytes remain in extracted artifacts, and the unmodified parsed object remains in private `normalized-blocks.jsonl` under `raw_block_sha256`; locator/binary leaves such as absolute paths, presigned/provider URLs, data URLs, base64 blobs or credentials are replaced by relative `asset_refs` plus safe JSON-pointer redaction provenance, never silently discarded. A string/object leaf that would exceed the Task 2 safe payload ceiling is externalized by hash/pointer only after coverage maps all of its searchable text ranges to chunk points; no `slice(0, n)` truncation is allowed. Explicitly reject unaccounted extra keys, full URLs, secrets, request bodies and vector values. Table/formula points retain both textual and visual representations where available.

- [x] **Step 4: Batch, wait and verify.**

Read only hash-verified job-private embedding batches from Task 13. Use the Task 2 measured Qdrant batch size/concurrency; initial tuning range is 64–256 points and 2–4 upload streams, never one network request per point. Request write acknowledgement, then retrieve/count every deterministic ID and required named-vector slot under mandatory base/version filters before moving to `qdrant_staged`. A retry reuses the same cache and IDs; a missing/corrupt cache returns to the precise embedding batch rather than publishing partial points.

- [x] **Step 5: Run integration against the task-owned collection and clean exactly it.**

```powershell
$env:RUN_KNOWLEDGE_QDRANT_LIVE='1'
uv run --frozen pytest tests/integration/knowledge/test_qdrant_indexing.py tests/compatibility/knowledge/test_qdrant_contract.py -q -ra
Remove-Item Env:RUN_KNOWLEDGE_QDRANT_LIVE
uv run --frozen pytest tests/unit/modules/knowledge/test_qdrant_integration.py -q
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

Expected: unique test collection is removed by its fixture; operator `knowledge` remains untouched by destructive tests.

- [ ] **Step 6: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py apps/backend/api-server/src/modules/knowledge/ingestion/stages/indexing.py apps/backend/api-server/tests/unit/modules/knowledge/test_qdrant_integration.py apps/backend/api-server/tests/integration/knowledge/test_qdrant_indexing.py
git diff --cached
git commit -m "feat: index knowledge points in Qdrant"
```

Run only with separate Git authorization.

### Task 15: Orchestrate Persistent Checkpoints, Coverage-gated Publication, Retry, and Restart Recovery

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/checkpoints.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/pipeline.py`
- Create: `apps/backend/api-server/src/modules/knowledge/ingestion/worker.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/service.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/routes.py`
- Modify: `apps/backend/api-server/src/infrastructure/app_factory.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_checkpoints.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_pipeline.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_ingestion_recovery.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_ingestion_publication.py`

**Interfaces and invariants:**

```python
class KnowledgePipeline:
    async def run(self, job_id: UUID) -> None: ...

class KnowledgeWorker:
    async def start(self) -> None: ...
    async def enqueue(self, job_id: UUID) -> None: ...
    async def recover_nonterminal(self) -> int: ...
    async def stop(self) -> None: ...
```

The worker is one app-lifespan resource, not a deployable unit. Queue loss is harmless because PostgreSQL nonterminal jobs are authoritative.

- [x] **Step 1: Write failing state-machine and crash-boundary tests.**

Cover every legal/illegal transition, checkpoint hash/count validation, crash after each stage, retryable vs terminal mapping, exponential backoff/jitter/deadline caps, already-complete stage reuse, duplicate enqueue, concurrent worker claim, high-segment confirmation, missing credentials, partial segment/vector failure, stale task recovery and graceful stop.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_checkpoints.py tests/unit/modules/knowledge/test_pipeline.py tests/integration/knowledge/test_ingestion_recovery.py tests/integration/knowledge/test_ingestion_publication.py -q
```

Expected: fail because pipeline/worker do not exist.

- [x] **Step 2: Implement one claimed-job runner with persistent stage reuse.**

Claim via PostgreSQL row lock/`SKIP LOCKED`; validate the last checkpoint's artifact and private recovery-cache hashes before reuse. Each stage writes its artifact, verifies it, then commits the checkpoint. Provider calls use stage-specific bounded semaphores measured in Task 2; UI cannot change concurrency. After `qdrant_staged` verifies every vector slot, remove the embedding cache idempotently; restart can then recover from Qdrant point verification without another provider call.

- [x] **Step 3: Implement the final coverage gate.**

`CoverageVerifier` must prove raw ZIP/extracted hashes, referenced assets, all content-bearing blocks, required named vectors, correct dimensions/model metadata, retrievable point IDs/counts and zero silently skipped unknown blocks. On mismatch, set `coverage_incomplete`; never publish.

- [x] **Step 4: Publish the new version atomically.**

After Qdrant verification, use one PostgreSQL transaction to mark the new version `published`, switch the document's `current_version_id`, update counts/state and clear terminal private URL. The previous version stays current until this transaction. Old points/artifacts remain but future retrieval can select only PostgreSQL current version IDs.

- [x] **Step 5: Compose worker into the existing FastAPI lifespan.**

Extend the existing `@asynccontextmanager`:

```python
await health_check()
await knowledge_worker.start()
await knowledge_worker.recover_nonterminal()
try:
    yield
finally:
    await knowledge_worker.stop()
```

Tests inject a fake worker. Startup does not block on job completion; shutdown stops accepting new jobs and waits only for the documented bounded grace period.

- [x] **Step 6: Add safe status/retry endpoints.**

Implement GET status, POST retry and the already designed confirm endpoint. Retry only accepts retryable/actionable states, increments attempt, retains verified artifacts and enqueues once. Status polling is server-authoritative and response-safe.

- [x] **Step 7: Run focused, database and full api-server gates.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_checkpoints.py tests/unit/modules/knowledge/test_pipeline.py -q
uv run --frozen pytest tests/integration/knowledge/test_ingestion_recovery.py tests/integration/knowledge/test_ingestion_publication.py -q
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
git diff --check -- apps/backend/api-server
```

Expected: restart resumes from the last verified checkpoint and a failed new version never displaces the published one.

- [ ] **Step 8: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/ingestion/checkpoints.py apps/backend/api-server/src/modules/knowledge/ingestion/pipeline.py apps/backend/api-server/src/modules/knowledge/ingestion/worker.py apps/backend/api-server/src/modules/knowledge/service.py apps/backend/api-server/src/modules/knowledge/routes.py apps/backend/api-server/src/infrastructure/app_factory.py apps/backend/api-server/tests/unit/modules/knowledge/test_checkpoints.py apps/backend/api-server/tests/unit/modules/knowledge/test_pipeline.py apps/backend/api-server/tests/integration/knowledge/test_ingestion_recovery.py apps/backend/api-server/tests/integration/knowledge/test_ingestion_publication.py
git diff --cached
git commit -m "feat: publish recoverable knowledge ingestions"
```

Run only with separate Git authorization.

### Task 16: Make Document and Knowledge-base Deletion Verifiable and Restart-safe

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/deletion.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/service.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/routes.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/ingestion/worker.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/artifacts/store.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_deletion.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_deletion.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_deletion_recovery.py`

**Interfaces and invariants:**

```python
class KnowledgeDeletionCoordinator:
    async def request_document_delete(
        self, knowledge_base_id: UUID, document_id: UUID
    ) -> DeletionView: ...
    async def request_knowledge_base_delete(
        self, knowledge_base_id: UUID
    ) -> DeletionView: ...
    async def resume_pending(self) -> int: ...
```

Deletion is a persisted workflow. PostgreSQL tombstones the target and snapshots its exact document/version/artifact identifiers before any external mutation; Qdrant and artifact cleanup are then retried until independently verified.

- [x] **Step 1: Write failing deletion and crash-boundary tests.**

Cover document delete, whole-base delete, missing/foreign IDs, duplicate request, active ingestion cancellation, delete during retry, crash before/after each Qdrant/artifact/database step, partial Qdrant failure, missing artifact, symlink/path escape, restart recovery and concurrent delete. Assert a tombstoned target disappears from normal reads immediately and cannot accept new ingestion.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/unit/modules/knowledge/test_deletion.py tests/integration/knowledge/test_knowledge_deletion.py tests/integration/knowledge/test_deletion_recovery.py -q
```

Expected: fail because the coordinator and deletion endpoints do not exist.

- [x] **Step 2: Persist an exact deletion journal before side effects.**

In one PostgreSQL transaction set the target to `deleting`, invalidate pending worker claims, and record exact version IDs plus relative artifact roots. Do not derive deletion targets later from mutable current-version state. Keep the journal after success as a bounded audit record without paths, content or credentials.

- [x] **Step 3: Delete and verify Qdrant points with mandatory scope.**

Delete with `wait=True` and filters that always include `knowledge_base_id`; document deletion also includes `document_id`, and version cleanup includes the journaled `version_id` set. Scroll/count after acknowledgement to prove no matching point remains. Never delete the collection from a product path.

- [x] **Step 4: Remove only journaled artifact subtrees.**

Resolve each relative root beneath `API_SERVER_DATA_DIR/knowledge`, reject symlinks/reparse-point escapes, and remove only after the Qdrant step verifies. A missing target is idempotent success; an unexpected file or unsafe path is `delete_failed`, not a broader recursive delete.

- [x] **Step 5: Finalize PostgreSQL state and recover on startup.**

After both external stores verify, mark versions/documents/base deleted and the journal complete in one transaction. Extend `KnowledgeWorker.recover_nonterminal()` to resume `deleting`/`delete_failed` journals without exposing provider details. Public DELETE endpoints return the safe deletion state and replay the same journal.

- [x] **Step 6: Run focused and full api-server checks.**

```powershell
uv run --frozen pytest tests/unit/modules/knowledge/test_deletion.py tests/integration/knowledge/test_knowledge_deletion.py tests/integration/knowledge/test_deletion_recovery.py -q
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
git diff --check -- apps/backend/api-server
```

- [ ] **Step 7: Proposed commit checkpoint.**

```powershell
git add apps/backend/api-server/src/modules/knowledge/deletion.py apps/backend/api-server/src/modules/knowledge/service.py apps/backend/api-server/src/modules/knowledge/routes.py apps/backend/api-server/src/modules/knowledge/ingestion/worker.py apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py apps/backend/api-server/src/modules/knowledge/artifacts/store.py apps/backend/api-server/tests/unit/modules/knowledge/test_deletion.py apps/backend/api-server/tests/integration/knowledge/test_knowledge_deletion.py apps/backend/api-server/tests/integration/knowledge/test_deletion_recovery.py
git diff --cached
git commit -m "feat: make knowledge deletion recoverable"
```

Run only with separate Git authorization.

### Task 17: Add the Narrow Tauri Native-file Intake Boundary

**Files:**

- Create: `apps/desktop/src-tauri/src/knowledge/mod.rs`
- Create: `apps/desktop/src-tauri/src/knowledge/types.rs`
- Create: `apps/desktop/src-tauri/src/knowledge/dialog.rs`
- Create: `apps/desktop/src-tauri/src/knowledge/client.rs`
- Create: `apps/desktop/src-tauri/src/knowledge/commands.rs`
- Conditionally create after the Task 2 security GO: `apps/desktop/src-tauri/src/knowledge/drop_intents.rs`
- Modify: `apps/desktop/src-tauri/src/lib.rs`
- Modify: `apps/desktop/src-tauri/build.rs`
- Modify: `apps/desktop/src-tauri/capabilities/default.json`
- Create: `apps/desktop/src-tauri/tests/knowledge_commands.rs`
- Modify: `apps/desktop/src-tauri/tests/minimal_ipc_surface.rs`

**Interfaces and invariants:**

```rust
#[tauri::command]
async fn pick_knowledge_files(
    knowledge_base_id: String,
    idempotency_key: String,
    app: AppHandle,
    api_server: State<'_, ApiServerLifecycleState>,
) -> Result<KnowledgeFileIntakeOutcome, KnowledgeCommandError>;

// Registered only after Task 2 produces the path-secrecy GO.
#[tauri::command]
async fn consume_knowledge_drop_intent(
    intent_id: String,
    knowledge_base_id: String,
    idempotency_key: String,
    drop_intents: State<'_, KnowledgeDropIntents>,
    api_server: State<'_, ApiServerLifecycleState>,
) -> Result<KnowledgeFileIntakeOutcome, KnowledgeCommandError>;
```

`KnowledgeFileIntakeOutcome` is exactly `Cancelled` or `Accepted { ingestions: Vec<KnowledgeIngestionView> }`. It contains no selected path. If drag/drop receives GO, the only WebView event is a `KnowledgeDropIntentView { intent_id, display_names, count, expires_at, basic_rejections }`; Rust retains paths in a bounded TTL/single-consume store. Commands may send paths only to the loopback internal route with the existing Tauri bearer principal.

- [x] **Step 1: Write failing serialization, permission and secrecy tests.**

Cover cancel, 1/20/21 selections, wrong extension, malformed IDs, api-server not ready, safe backend errors, response-size cap and path-like strings in every success/error/event DTO. The conditional drag tests additionally cover TTL expiry, capacity eviction, single consume, wrong window/base, replay and window/app cleanup. Extend `minimal_ipc_surface` to require only the command set enabled by the Task 2 decision and to reject generic dialog/filesystem/http/shell/process exposure.

```powershell
Set-Location apps/desktop/src-tauri
cargo test --test knowledge_commands --test minimal_ipc_surface
```

Expected: fail because the knowledge module/permission are absent.

- [x] **Step 2: Implement the official native multi-file picker.**

Before opening, fetch and strictly parse the fixed public `/api/v1/knowledge-ingestion-policy` endpoint through the ready connection; use its accepted extensions with `tauri-plugin-dialog` `FileDialogBuilder` and enforce its 20-file post-selection cap. This avoids a second Rust format list. Validate IDs before opening the picker. Preserve picker order, send one internal batch request, and return only parsed safe DTOs. Use fixed loopback origin, the appropriate existing public/internal tokens, a 2-second connect timeout, 5-second policy timeout, 2-hour maximum intake timeout and 1 MiB response cap; timeout retry uses the same idempotency key because the server may have completed staging. If Task 2 large-file measurements invalidate the 2-hour cap, update the plan/contract before implementation rather than introducing an unbounded request. Never log either request body or token.

- [x] **Step 3: Apply the Task 2 drag/drop decision literally.**

If Task 2 proved a supported Rust-only path channel, add `drop_intents.rs`, emit only the safe intent view, store at most 20 regular candidate paths for 60 seconds, and register `consume_knowledge_drop_intent` with its smallest generated permission. Consumption removes the intent before internal submission; a bounded safe replay result may be keyed only by idempotency key. Otherwise leave the file, consume command, event and permission absent, keep Tauri drag/drop disabled, and expose only the picker. Do not implement COM/OLE hooks or consume `tauri://drag-drop` in React as a workaround.

- [x] **Step 4: Register composition and generated permissions once.**

Keep `lib.rs` as the only managed-state/plugin/command root. Add the responsibility-named permission produced through the existing build flow and add only that permission to the default capability. Do not expose the internal HTTP client as a command.

- [x] **Step 5: Run focused Rust and surface checks.**

```powershell
cargo fmt --check
cargo test --test knowledge_commands --test minimal_ipc_surface
cargo test
cargo clippy --all-targets --all-features -- -D warnings
git diff --check -- apps/desktop/src-tauri
```

- [ ] **Step 6: Perform a real development WebView smoke.**

Run the documented `pnpm run tauri dev` flow with api-server available. Select one synthetic supported file and cancel once; inspect WebView console/network/event listeners and Rust logs to prove the absolute path appears only in Rust-to-api-server traffic. If drag/drop received a GO, repeat with an OS drop and prove the WebView cannot observe raw paths. Record exact evidence or stop at NO-GO.

- [ ] **Step 7: Proposed commit checkpoint.**

```powershell
git add apps/desktop/src-tauri/src/knowledge apps/desktop/src-tauri/src/lib.rs apps/desktop/src-tauri/build.rs apps/desktop/src-tauri/capabilities/default.json apps/desktop/src-tauri/tests/knowledge_commands.rs apps/desktop/src-tauri/tests/minimal_ipc_surface.rs
git diff --cached
git commit -m "feat: add native knowledge file intake"
```

Run only with separate Git authorization.

### Task 18: Share the API Server Lifecycle and Add Exact Frontend Knowledge Contracts

**Files:**

- Create: `apps/desktop/src/components/api-server-provider.tsx`
- Create: `apps/desktop/src/components/__tests__/api-server-provider.test.tsx`
- Modify: `apps/desktop/src/app/layout.tsx`
- Modify: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`
- Create: `apps/desktop/src/lib/api-server/knowledge-contract.ts`
- Create: `apps/desktop/src/lib/api-server/knowledge-client.ts`
- Create: `apps/desktop/src/lib/api-server/__tests__/knowledge-contract.test.ts`
- Create: `apps/desktop/src/lib/api-server/__tests__/knowledge-client.test.ts`
- Create: `apps/desktop/src/lib/desktop/knowledge.ts`
- Create: `apps/desktop/src/lib/desktop/__tests__/knowledge.test.ts`
- Create: `apps/desktop/src/hooks/use-knowledge-catalog.ts`
- Create: `apps/desktop/src/hooks/use-knowledge-detail.ts`
- Create: `apps/desktop/src/hooks/use-knowledge-ingestions.ts`
- Create: `apps/desktop/src/hooks/__tests__/use-knowledge-catalog.test.tsx`
- Create: `apps/desktop/src/hooks/__tests__/use-knowledge-detail.test.tsx`
- Create: `apps/desktop/src/hooks/__tests__/use-knowledge-ingestions.test.tsx`

**Interfaces and invariants:**

```tsx
type ApiServerRuntimeContextValue = UseApiServerLifecycleResult;

export function ApiServerProvider({ children }: PropsWithChildren): ReactNode;
export function useApiServerRuntime(): ApiServerRuntimeContextValue;
```

`ApiServerProvider` owns the sole `useApiServerLifecycle()` call. `MyAssistantProvider` consumes it for Projects while remaining the sole assistant runtime owner. Knowledge hooks consume the same ready connection; no connection/token is persisted in browser storage.

- [x] **Step 1: Write failing provider ownership tests.**

Assert root provider order is `ApiServerProvider → MyAssistantProvider → SidebarProvider`, lifecycle retry/state reaches both Project and Knowledge consumers, Strict Mode does not start duplicate subscriptions, and `MyAssistant.tsx` still has exactly one `useStreamRuntime` plus one `AssistantRuntimeProvider` ownership path.

```powershell
Set-Location apps/desktop
pnpm exec jest src/components/__tests__/api-server-provider.test.tsx src/components/__tests__/MyAssistant.test.tsx --runInBand
```

Expected: fail because the shared provider does not exist.

- [x] **Step 2: Extract lifecycle ownership without changing Project behavior.**

Wrap `MyAssistantProvider` in `ApiServerProvider` at the root and replace its internal lifecycle hook call with `useApiServerRuntime()`. Preserve Project catalog, selection, preflight and assistant tests unchanged except for the explicit provider fixture.

- [x] **Step 3: Define exact runtime-validated knowledge contracts.**

Implement closed-key parsers for ingestion policy, base summary/detail, document summary/detail/version, ingestion state, deletion state and exact list arrays, matching the current api-server Project-list convention for Phase 1. Validate sorted safe extensions, fixed selection/confirmation semantics, UUIDs, UTC timestamps, bounded progress/counts, state-dependent nullability and the full enum set. Reject unknown keys, raw path/URL/provider fields, invalid transition combinations and unsafe error payloads.

- [x] **Step 4: Implement a narrow public `KnowledgeClient`.**

Use only the ready loopback connection, public bearer token, fixed route constructors, JSON content type, request abort/deadline and bounded response parsing. Expose one method per Public Contract endpoint; no arbitrary URL/method/header/body method. Map non-2xx safe envelopes into typed categories and discard raw bodies on contract failure.

- [x] **Step 5: Add the native picker wrapper and server-authoritative hooks.**

`lib/desktop/knowledge.ts` invokes only `pick_knowledge_files` and validates the path-free outcome. Catalog/detail hooks use request generation plus `AbortController` to defeat stale responses; ingestion polling backs off by stage, pauses while the document is hidden, stops at terminal states and refreshes catalog/detail after publish/delete. Hooks do not duplicate job state in local storage.

- [x] **Step 6: Run focused frontend regression checks.**

```powershell
pnpm exec jest src/components/__tests__/api-server-provider.test.tsx src/components/__tests__/MyAssistant.test.tsx src/lib/api-server/__tests__/knowledge-contract.test.ts src/lib/api-server/__tests__/knowledge-client.test.ts src/lib/desktop/__tests__/knowledge.test.ts src/hooks/__tests__/use-knowledge-catalog.test.tsx src/hooks/__tests__/use-knowledge-detail.test.tsx src/hooks/__tests__/use-knowledge-ingestions.test.tsx --runInBand
pnpm exec tsc --noEmit
pnpm exec eslint src/app/layout.tsx src/components/api-server-provider.tsx src/components/MyAssistant.tsx src/lib/api-server/knowledge-contract.ts src/lib/api-server/knowledge-client.ts src/lib/desktop/knowledge.ts src/hooks/use-knowledge-catalog.ts src/hooks/use-knowledge-detail.ts src/hooks/use-knowledge-ingestions.ts
pnpm exec prettier --check src/app/layout.tsx src/components/api-server-provider.tsx src/components/MyAssistant.tsx src/lib/api-server/knowledge-contract.ts src/lib/api-server/knowledge-client.ts src/lib/desktop/knowledge.ts src/hooks/use-knowledge-catalog.ts src/hooks/use-knowledge-detail.ts src/hooks/use-knowledge-ingestions.ts
git diff --check -- apps/desktop/src
```

- [ ] **Step 7: Proposed commit checkpoint.**

```powershell
git add apps/desktop/src/app/layout.tsx apps/desktop/src/components/api-server-provider.tsx apps/desktop/src/components/__tests__/api-server-provider.test.tsx apps/desktop/src/components/MyAssistant.tsx apps/desktop/src/components/__tests__/MyAssistant.test.tsx apps/desktop/src/lib/api-server/knowledge-contract.ts apps/desktop/src/lib/api-server/knowledge-client.ts apps/desktop/src/lib/api-server/__tests__/knowledge-contract.test.ts apps/desktop/src/lib/api-server/__tests__/knowledge-client.test.ts apps/desktop/src/lib/desktop/knowledge.ts apps/desktop/src/lib/desktop/__tests__/knowledge.test.ts apps/desktop/src/hooks/use-knowledge-catalog.ts apps/desktop/src/hooks/use-knowledge-detail.ts apps/desktop/src/hooks/use-knowledge-ingestions.ts apps/desktop/src/hooks/__tests__/use-knowledge-catalog.test.tsx apps/desktop/src/hooks/__tests__/use-knowledge-detail.test.tsx apps/desktop/src/hooks/__tests__/use-knowledge-ingestions.test.tsx
git diff --cached
git commit -m "feat: add shared knowledge API client"
```

Run only with separate Git authorization.

### Task 19: Build the Static Knowledge Workspace and Chinese Ingestion Experience

**Files:**

- Create: `apps/desktop/src/app/(knowledge)/layout.tsx`
- Create: `apps/desktop/src/app/(knowledge)/__tests__/layout.test.tsx`
- Create: `apps/desktop/src/app/(knowledge)/knowledge/page.tsx`
- Create: `apps/desktop/src/app/(knowledge)/knowledge/__tests__/page.test.tsx`
- Modify: `apps/desktop/src/components/app-sidebar.tsx`
- Modify: `apps/desktop/src/components/__tests__/app-sidebar.test.tsx`
- Create: `apps/desktop/src/components/knowledge/knowledge-page.tsx`
- Create: `apps/desktop/src/components/knowledge/catalog/knowledge-list.tsx`
- Create: `apps/desktop/src/components/knowledge/catalog/knowledge-empty-state.tsx`
- Create: `apps/desktop/src/components/knowledge/catalog/knowledge-form-dialog.tsx`
- Create: `apps/desktop/src/components/knowledge/detail/knowledge-header.tsx`
- Create: `apps/desktop/src/components/knowledge/detail/document-table.tsx`
- Create: `apps/desktop/src/components/knowledge/detail/document-details-sheet.tsx`
- Create: `apps/desktop/src/components/knowledge/ingestion/source-panel.tsx`
- Create: `apps/desktop/src/components/knowledge/ingestion/url-dialog.tsx`
- Create: `apps/desktop/src/components/knowledge/ingestion/oversize-dialog.tsx`
- Create: `apps/desktop/src/components/knowledge/ingestion/ingestion-list.tsx`
- Create: `apps/desktop/src/components/knowledge/shared/status-badge.tsx`
- Create: `apps/desktop/src/components/knowledge/shared/delete-dialog.tsx`
- Create: `apps/desktop/src/components/knowledge/__tests__/knowledge-page.test.tsx`
- Create: `apps/desktop/src/components/knowledge/__tests__/source-panel.test.tsx`
- Create: `apps/desktop/src/components/knowledge/__tests__/ingestion-list.test.tsx`
- Add through the pinned shadcn CLI only if still absent: `apps/desktop/src/components/ui/alert-dialog.tsx`
- Add through the pinned shadcn CLI only if still absent: `apps/desktop/src/components/ui/badge.tsx`
- Add through the pinned shadcn CLI only if still absent: `apps/desktop/src/components/ui/breadcrumb.tsx`
- Add through the pinned shadcn CLI only if still absent: `apps/desktop/src/components/ui/field.tsx`
- Add through the pinned shadcn CLI only if still absent: `apps/desktop/src/components/ui/progress.tsx`
- Add through the pinned shadcn CLI only if still absent: `apps/desktop/src/components/ui/table.tsx`

**Layout and behavior:**

The desktop workspace uses a compact catalog rail plus one primary detail surface, not a chat clone. The sidebar button “知识库” sits immediately below “新对话” and above Projects. `/knowledge?base=<uuid>` remains a static export; invalid/missing IDs safely show catalog/no selection rather than issuing a request with an unvalidated ID.

- [x] **Step 1: Inspect and dry-run official shadcn components.**

From `apps/desktop`, open the official docs and run the repository-locked CLI:

```powershell
pnpm exec shadcn info
pnpm exec shadcn view alert-dialog badge breadcrumb field progress table
pnpm exec shadcn add alert-dialog badge breadcrumb field progress table --dry-run
```

Compare generated files with current Base Nova ownership and current dependency versions. If the CLI would overwrite a user-modified component or introduce Radix conventions, stop and reconcile rather than forcing; do not switch to an unpinned `@latest` CLI during execution.

- [x] **Step 2: Write failing route, sidebar, state and accessibility tests.**

Cover the exact sidebar placement/active state, static Suspense boundary for `useSearchParams`, missing/invalid/stale `base`, loading/empty/error/ready catalog, create/rename, responsive rail, keyboard navigation, focus return, Chinese accessible names, high-contrast status text and no dependency on assistant runtime readiness.

```powershell
Set-Location apps/desktop
pnpm exec jest "src/app/(knowledge)/__tests__/layout.test.tsx" "src/app/(knowledge)/knowledge/__tests__/page.test.tsx" src/components/__tests__/app-sidebar.test.tsx src/components/knowledge/__tests__/knowledge-page.test.tsx --runInBand
```

Expected: fail because the route and components do not exist.

- [x] **Step 3: Build the catalog/detail shell with official primitives.**

Run `pnpm exec shadcn add alert-dialog badge breadcrumb field progress table` without `--overwrite`, then inspect the exact generated/dependency diff before hand edits. Abort if any path is outside the declared Base Nova component ownership.

Use semantic page regions, `Breadcrumb`, `Empty`, `Skeleton`, `Alert`, `Badge`, `Table`, `Sheet` and responsive stacking. The catalog row shows name, document count, updated time and health; the detail surface shows base actions, document status/version/chunk/vector counts and an accessible details sheet. Avoid gradients, decorative dashboards, excessive cards and product-name code prefixes.

- [x] **Step 4: Build file and URL source intake.**

The source panel has exactly two explicit actions: “选择文件” invokes the Tauri picker and “添加网页链接” opens a `Field`-based HTTPS URL dialog; there is no “截图” action or hidden placeholder. URL copy says one public HTTPS file/page per submission, no login session, site crawl or guarantee for every dynamic page. The panel renders the live policy response—accepted matrix, 20-file selection cap, local source cap and MinerU segmentation behavior—rather than duplicating constants in TSX. A persistent `Alert` states before either action that source data leaves the machine for MinerU parsing, normalized text goes to OpenAI, visual inputs go through OpenRouter to its Google provider, while Qdrant and retained artifacts are local; do not describe Phase 1 as fully local processing. If Task 2 ended NO-GO, the panel is not styled or announced as a dropzone and exposes no drag listener. If GO, the safe intent path has equivalent keyboard/status behavior.

- [x] **Step 5: Build progress, confirmation, retry and deletion flows.**

Render server stage plus percent, segment count, safe error category and per-file sibling outcomes. More than five PDF segments opens an `AlertDialog` describing count/overlap/cost before confirm. Retry calls the job endpoint once. Document/base deletion uses typed destructive confirmation, disables duplicate submit and remains visible as deleting/delete-failed until server verification.

- [x] **Step 6: Test the complete component state matrix.**

Add cases for the external-processing disclosure, supported image/Office/PDF names, oversize-to-action-required, URL failure without URL echo, complete MinerU image/table/formula counts, polling pause/resume, stale request race, multi-file partial rejection, retry, confirmation, deletion and every terminal status. Assert no path, full URL, token, artifact key or provider body renders in DOM/error snapshots.

- [x] **Step 7: Run focused and static-export gates.**

```powershell
pnpm exec jest "src/app/(knowledge)/__tests__/layout.test.tsx" "src/app/(knowledge)/knowledge/__tests__/page.test.tsx" src/components/__tests__/app-sidebar.test.tsx src/components/knowledge --runInBand
pnpm exec tsc --noEmit
pnpm exec eslint "src/app/(knowledge)" src/components/app-sidebar.tsx src/components/knowledge
pnpm exec prettier --check "src/app/(knowledge)" src/components/app-sidebar.tsx src/components/knowledge src/components/ui
pnpm run build
git diff --check -- apps/desktop/src
```

Expected: `out/knowledge.html` is generated and direct navigation plus `?base=<uuid>` selection works without a Next server runtime.

- [ ] **Step 8: Proposed commit checkpoint.**

```powershell
git add "apps/desktop/src/app/(knowledge)" apps/desktop/src/components/app-sidebar.tsx apps/desktop/src/components/__tests__/app-sidebar.test.tsx apps/desktop/src/components/knowledge apps/desktop/src/components/ui/alert-dialog.tsx apps/desktop/src/components/ui/badge.tsx apps/desktop/src/components/ui/breadcrumb.tsx apps/desktop/src/components/ui/field.tsx apps/desktop/src/components/ui/progress.tsx apps/desktop/src/components/ui/table.tsx
git diff --cached
git commit -m "feat: add knowledge ingestion workspace"
```

Run only with separate Git authorization.

### Task 20: Prove the End-to-end Slice and Reconcile Long-lived Documentation

**Files:**

- Create: `apps/desktop/tests/e2e/knowledge-ingestion.spec.ts`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_e2e.py`
- Create: `apps/backend/api-server/tests/fixtures/knowledge/README.md`
- Modify: `apps/backend/api-server/AGENTS.md`
- Modify: `apps/backend/api-server/docs/architecture.md`
- Verify; modify only if the durable rule is missing: `apps/desktop/AGENTS.md`
- Verify; modify only if the durable rule is missing: `apps/desktop/src/AGENTS.md`
- Verify; modify only if the durable rule is missing: `apps/desktop/src-tauri/AGENTS.md`
- Verify only: `apps/backend/agent-server/AGENTS.md`
- Verify only: `apps/backend/agent-server/docs/architecture.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/frontend-engineering.md`
- Modify: `apps/desktop/docs/tauri-engineering.md`
- Modify: `docs/status.md`
- Modify: `docs/architecture/overview.md`
- Modify: `docs/architecture/target-api-server.md`
- Verify only: `docs/architecture/adr/0011-use-qdrant-for-multimodal-knowledge-indexes.md`
- Verify only: `docs/architecture/adr/README.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Conditionally modify after Task 2 NO-GO: `docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md`

**Acceptance boundary:**

This task may document only evidence produced by fresh commands. Fake-provider tests prove deterministic orchestration; they do not prove MinerU/OpenAI/OpenRouter/Qdrant/PostgreSQL or a Tauri WebView. A skipped live suite remains a release blocker for the corresponding gate.

- [x] **Step 1: Add one deterministic full-pipeline API test.**

With fake provider ports, disposable PostgreSQL, temp artifact root and a task-owned Qdrant test collection, ingest one synthetic PDF containing text, image, table, formula and one oversized/unsafe raw locator boundary. Assert original/ZIP/all extracted files and manifests, page ownership, normalized-block coverage, chunks, safe loss-accounted Qdrant projection, all three named vectors, payload tenant fields, atomic current-version publish, restart idempotency, and verified delete.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/integration/knowledge/test_knowledge_e2e.py -q
```

- [x] **Step 2: Add browser E2E for the public UI contract.**

Use the existing browser-development seam with a deterministic safe API fixture; do not fake Tauri path selection as proof of native intake. Cover sidebar navigation, create/select base, URL submit, staged progress, segment confirmation, publish, details, retryable failure, retry and deletion. Assert direct `/knowledge?base=<uuid>` load and reload under static export.

```powershell
Set-Location apps/desktop
pnpm exec playwright test tests/e2e/knowledge-ingestion.spec.ts
```

- [x] **Step 3: Run opt-in live provider/store contracts with synthetic data.**

Set the documented `RUN_KNOWLEDGE_PROVIDER_LIVE=1`, `RUN_KNOWLEDGE_QDRANT_LIVE=1` and disposable database maintenance URL only in the shell. Prove MinerU file plus web-page output, OpenAI 1536 output, OpenRouter ordinary-model 768 text+image input, BM25 sparse output, exact Qdrant schema/indexes/batch upsert/retrieval/delete and PostgreSQL migration downgrade/upgrade. Use unique task IDs and clean only resources created by the test.

```powershell
Set-Location apps/backend/api-server
uv run --frozen pytest tests/compatibility/knowledge tests/integration/knowledge/test_knowledge_e2e.py -q -ra
```

- [ ] **Step 4: Run full deployable-unit gates.**

```powershell
Set-Location apps/backend/api-server
uv sync --frozen --python 3.12.10
uv lock --check
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src

Set-Location ../../desktop
pnpm test
pnpm exec tsc --noEmit
pnpm lint
pnpm format:check
pnpm run build
pnpm exec playwright test tests/e2e/knowledge-ingestion.spec.ts

Set-Location src-tauri
cargo fmt --check
cargo test
cargo clippy --all-targets --all-features -- -D warnings
```

If the repository's current scripts differ after Task 1 reconciliation, use the commands owned by the then-current `docs/development/testing.md` and update this plan before execution rather than inventing aliases.

- [x] **Step 5: Perform the real Tauri/WebView acceptance smoke.**

Start the actual desktop through the documented development command. Verify API lifecycle retry, sidebar navigation, native picker cancel and supported file, one public HTTPS URL, per-stage progress, image/table/formula coverage, >200-page segmentation confirmation, restart resume, publish, document delete and base delete. Inspect Qdrant dashboard/read-only queries, PostgreSQL and artifact manifests without exposing secrets or raw paths in the WebView. Record what was actually observed.

- [x] **Step 6: Update long-lived documentation with verified status only.**

Verify the Task 1 ADR still matches the delivered three-store boundary; do not rewrite an accepted ADR to hide an implementation deviation. Record api-server/Desktop ownership and contracts in architecture docs, independent `.env` keys and startup in setup, Qdrant operator prerequisites plus live/destructive test flags in testing, and separate UI/ingestion/Qdrant/Agent-retrieval evidence states in status. Verify all four local AGENTS/architecture scopes still state their real owner and keep Agent Server direct Qdrant access prohibited; change an AGENTS file only when a genuinely durable repository rule is absent. If the drag/drop gate was NO-GO, amend the Spec and every UI/status claim to picker+URL only before calling Phase 1 complete. Keep future Hybrid RAG and `knowledge-researcher` explicitly unimplemented.

- [x] **Step 7: Refresh Graphify and run documentation gates.**

```powershell
Set-Location D:/AI/Opendesign
graphify update .
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
git status --short
git diff --cached --name-only
```

Inspect Graphify changes as generated output and preserve unrelated pre-existing changes. The staged list must remain empty unless the user separately authorized a checkpoint.

- [ ] **Step 8: Proposed commit checkpoint.**

```powershell
git add apps/desktop/tests/e2e/knowledge-ingestion.spec.ts apps/backend/api-server/tests/integration/knowledge/test_knowledge_e2e.py apps/backend/api-server/tests/fixtures/knowledge/README.md apps/backend/api-server/AGENTS.md apps/backend/api-server/docs/architecture.md apps/desktop/docs/architecture.md apps/desktop/docs/frontend-engineering.md apps/desktop/docs/tauri-engineering.md docs/status.md docs/architecture/overview.md docs/architecture/target-api-server.md docs/development/setup.md docs/development/testing.md docs/superpowers/specs/2026-09-09-knowledge-base-ingestion-design.md
git diff --cached
git commit -m "docs: verify knowledge ingestion architecture"
```

Run only with separate Git authorization and omit the Spec path if Task 2 proved drag/drop GO without amendment.

## Completion Gates

| Gate                   | Required evidence                                                                                                         | Failure meaning                                     |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Architecture ownership | api-server is the only knowledge business runtime; Tauri owns paths; WebView receives safe DTOs; Agent Server unchanged   | Boundary is not shippable                           |
| PostgreSQL             | forward/backward migration, constraints, optimistic/version/concurrent tests, current-version atomicity                   | Catalog/publication is not authoritative            |
| Artifacts              | byte hashes, safe ZIP extraction, complete MinerU manifest, restart reuse, path-escape tests                              | Source truth is incomplete or unsafe                |
| Source intake          | live accepted-format matrix, 20-file partial outcomes, 2 GiB local guard, direct-file SSRF suite and webpage preflight    | Inputs are not safely bounded                       |
| PDF segmentation       | 180 MiB target, provider page ceiling, <=2 overlap pages, one core owner, >5 confirmation                                 | Oversized documents can lose or duplicate ownership |
| Normalization/chunking | golden text/image/table/formula/code/auxiliary/unknown fixtures and full coverage ledger                                  | MinerU boundaries were silently dropped             |
| Embeddings             | live OpenAI 1536, BM25 sparse, live OpenRouter ordinary-model 768 text+image and fixed-fixture cosine/ranking evidence    | Vector contract is unproven                         |
| Qdrant                 | exact named-vector schema, tenant/index creation before data, batch upsert, deterministic IDs, scoped verification/delete | Retrieval store is inconsistent or unsafe           |
| Pipeline               | crash-at-every-stage tests, persistent checkpoints, bounded retry, coverage-gated atomic publish                          | Jobs cannot recover or may publish partial data     |
| Deletion               | persisted journal, Qdrant/artifact verification, restart/concurrency tests, no collection-wide product delete             | User deletion is incomplete or destructive          |
| Tauri                  | generated narrow permission, native picker, path-free DTOs, minimal IPC test and real WebView path-secrecy smoke          | Local path boundary is violated                     |
| Frontend               | exact parser tests, Chinese state matrix, accessibility, static export/direct navigation, no duplicate lifecycle/runtime  | UI is not safe or production-compatible             |
| Live vertical slice    | real synthetic file and URL through MinerU → artifacts → embeddings → Qdrant → publish → delete                           | Phase 1 remains partially verified                  |
| Repository regression  | full api-server/Desktop/Rust gates, both docs checks, `git diff --check`, reviewed Graphify update                        | Existing behavior or governance regressed           |
| Explicit exclusions    | no Agent Server retrieval/tool route and no Neo4j/subagent removal in diff                                                | Phase boundary was violated                         |

Phase 1 is complete only when every applicable gate is green. A missing credential, unavailable local service, skipped live provider test, unproven WebView path boundary or parallel-file conflict produces a documented partial/NO-GO result; it cannot be converted into acceptance by mocks or prose.

## Plan Self-review

- [ ] Tasks are executed in numeric order after Task 1 has frozen the parallel baseline.
- [ ] Every file path resolves against the reconciled repository; migration revision and scripts were refreshed if the baseline changed.
- [ ] Every runtime task starts with a failing test and ends with focused checks before any broader gate.
- [ ] All Spec requirements map to at least one task and Completion Gate; future retrieval/Neo4j work maps to none.
- [ ] Provider names, vector names, models, dimensions, source caps, stage names and safe DTO fields are identical across Python, Rust, TypeScript, docs and tests.
- [ ] No placeholder value, unbounded client method, raw path/URL/secret field, product-name code prefix or silent MinerU boundary remains.
- [ ] The drag/drop decision is explicit and, on NO-GO, the Spec/UI/output map are amended before implementation continues.
- [ ] Final claims cite fresh code/config/test evidence and list every skipped live or external verification as a limitation.
