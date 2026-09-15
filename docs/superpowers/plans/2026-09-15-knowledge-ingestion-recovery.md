# Knowledge Ingestion Recovery Implementation Plan

> 当前会话/当前分支直接执行；不使用子智能体、工作树、stage、commit 或本地 MinerU 模型。与既有未提交 Phase 1/2 工作重叠时仅作小范围增量。每任务先写能观察到缺失行为的失败测试，运行 RED，再实现并运行 GREEN。

**Goal:** 每份工程 PDF 保留原页视觉证据；对 MinerU 云解析缺口自动有界按页恢复；允许带清晰限制的视觉证据发布；在现有 knowledge-researcher/API search/Desktop UI 中传递该质量，不放宽权威 coverage。

**Spec:** [Knowledge Ingestion Recovery and Source-Page Evidence](../specs/2026-09-15-knowledge-ingestion-recovery-design.md)

## Task 1 — PDF page ledger and renderer

- Owners: `apps/backend/api-server/src/modules/knowledge/ingestion/sources/pdf_segments.py`, new `ingestion/sources/pdf_visual.py`, artifact/checkpoint writer; tests under `tests/unit/modules/knowledge/`.
- Add fixed renderer policy/limits. For every core original page, record exact source SHA/page/image SHA/size and private immutable PNG/WebP artifact. Reject mismatched PDF page, missing image, over-budget or path escape. Dependency is a narrowly pinned PDF renderer only, not a local MinerU model; inspect lock changes and package size before installation.
- RED: source pages missing from ledger cannot pass; duplicate overlap never owns a second page; tampered PNG fails.

## Task 2 — Deficit audit and official cloud page recovery

- Owners: `integrations/mineru.py`, `ingestion/stages/parse.py`, `ingestion/pipeline.py`, new recovery module; API tests/fake provider.
- Detect bodyless/assetless visual boundary and source-page unobserved deficit before publication. Use unique `data_id`, isolated one-page PDF and SDK/API-supported page selection, bounded recovery attempts, resume checkpoints and append-only recovery ZIP. Never alter original raw hash or silently classify cloud no-result as semantic coverage.
- RED: nine empty tables trigger page recovery; return with valid table asset becomes semantic evidence; still-empty cloud returns source visual; provider timeout preserves retry category; repeated worker resume never resubmits completed page.

## Task 3 — Source visual embedding/index/coverage

- Owners: `stages/normalize.py`, `embed.py`, `indexing.py`, `coverage.py`, `pipeline.py`, `integrations/qdrant.py`; scoped Qdrant tests.
- Index each core source page into existing `multimodal_dense` named vector with safe asset reference and deterministic point ID. Keep provider block ledger and independent page ledger. Coverage requires all core pages with verified page vector, and still requires every non-empty raw block/asset to be covered. Persist `semantic_complete/source_visual_only/unresolved` separately from process stage.
- RED: wholly omitted page cannot be labeled semantic_complete; missing image vector or cross-version point fails; bodyless table may publish only as source_visual_only; raw SHA mismatch always fails.

## Task 4 — Reprocess same source without unsafe duplicate or current switch

- Owners: `models.py`, Alembic migration, `service.py`, `schemas.py`, pipeline/checkpoints and public API; real disposable PostgreSQL integration tests.
- Separate source-byte identity from processing revision and attempt. Failed same-SHA source can create a new revision/job; published revision stays current until new revision passes coverage. Idempotent ordinary upload still returns duplicate without rerunning. Expose bounded recovery/status/quality fields via safe DTO.
- RED: same-SHA failed reprocess, concurrent attempts, crash before/after switch, previous current remains queryable and scoped delete cleans every revision.

## Task 5 — Retrieval quality/child grounding/Desktop display

- Owners: API `retrieval/contracts.py`/`evidence.py`, Agent `knowledge_researcher/schemas.py`/prompt/tests, Desktop `lib/api-server/knowledge-contract.ts` and knowledge ingestion components/tests.
- API evidence carries safe `evidence_mode`, original PDF page and limitation. Child keeps current ephemeral image injection and tightens abstention/citation for `source_visual`; no Qdrant/API scope arguments exposed to model. Desktop presents recovery progress and visible visual-only quality warning, leaves parent AI `task` presentation in place. Runtime-validate every new DTO field.
- RED: visual-only without page/image cannot be cited as semantic; unknown quality/unsafe locator rejected; UI has text warning independent of color.

## Task 6 — Verification and documentation

- API focused/full `uv run --frozen pytest`, Ruff, mypy, `uv lock --check`; Agent focused/full `uv run python -m pytest`; Desktop typecheck/Jest/lint/format/build/browser fixture; repository docs check, `git diff --check`, `graphify update .` after code changes.
- Live tests only opt-in after deterministic green, using task-owned isolated provider/Qdrant/PostgreSQL and the two user-supplied PDFs; no local model or corpus download. Record actual PDF-page gold hits, visual-only warning, abstention, latency and cost. A deterministic test or cloud SDK call alone does not prove native WebView/production readiness.
- Sync `docs/status.md`, API/Agent/Desktop current architecture and testing docs with actual implemented/partial/live boundary. Audit all plan tasks; report any unfinished task or manual review instead of claiming completion.
