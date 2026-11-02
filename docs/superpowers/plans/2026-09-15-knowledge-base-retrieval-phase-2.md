# Knowledge Base Retrieval Phase 2 Implementation Plan

> 历史记录：确认门、分类、管理 UI、启停/修订资格及测试数据保留方案已由 [2026-11-02 spec](../specs/2026-11-02-knowledge-base-ui-and-block-management-design.md) 取代。本记录不作为本次实施清单；旧验收不证明新模型已通过。

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task in the current session and current branch. The user explicitly requires no subagents and no worktree. Do not stage, commit, merge, push, reset, clean, or upgrade `deepagents` unless the user separately authorizes that exact mutation; every “checkpoint” below is a read-only review boundary.

**Goal:** 在已完成的 Sources → Qdrant 摄取能力上，交付 User Query → `knowledge-researcher` → API Server exact-snapshot hybrid retrieval → grounded Answer 的完整闭环，并在 parent AI message 的 `task` 位置实时显示同步子代理过程、证据和最终状态。

**Architecture:** Agent Server 保持现有 Deep Agents parent，并把一个由 LangChain `create_agent` 构造的 `CompiledSubAgent` 注册为 `knowledge-researcher`；child 只有一个 model-visible `search_knowledge(query)` 工具，scope、snapshot、provider、filter 和 retrieval profile 全部由 server 注入。API Server 继续独占 PostgreSQL knowledge catalog、Qdrant client 和 artifact store，通过已有 agent principal 暴露一个窄 internal search route；它在每次检索前冻结 current-version manifest、执行三个 named-vector prefetch 与 Qdrant RRF、受限 hydration，再做 PostgreSQL revalidation。Desktop 只消费既有 LangGraph stream/checkpoint，使用 assistant-ui 官方 subagent discovery hooks 在 parent `task` part 原位置呈现 child；不增加第二 runtime、自定义 stream、Frontend/API Server 轮询或 Agent Server 直连 Qdrant。

**Tech Stack:** Python 3.12.10、`deepagents==0.6.12`、`langchain==1.4.0`、LangGraph 1.2.11、LangSmith 0.12.2、FastAPI 0.141.1、Pydantic 2.13.5、SQLAlchemy 2.0.52 async、PostgreSQL 18、`qdrant-client==1.19.0`、Qdrant 1.19.1+、OpenAI `text-embedding-3-small`、FastEmbed `Qdrant/bm25`、OpenRouter `google/gemini-embedding-2`、`openai:gpt-5.6-luna`、React 19、Next.js 16.3.3、TypeScript 6、`@assistant-ui/react-langchain==0.0.28`、`@langchain/react==1.0.32`、Jest 30、Playwright 1.62。

**Spec:** [知识库检索闭环与 knowledge-researcher Spec](../specs/2026-09-15-knowledge-base-retrieval-design.md)

**Phase boundary:** 本计划只实现上述 Spec 的检索、子代理、grounding、UI、evaluation、observability 和 Neo4j 原子替换。它不升级 `deepagents`，不新增知识库写工具，不把 Qdrant 权限交给 Agent Server，不建立 Project → Knowledge Base 虚假归属，不增加 reranker，不重做 Phase 1 ingestion，也不把 deterministic/browser/live/production 证据互相替代。

**Official implementation references checked on 2026-09-15:**

- [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
- [Deep Agents retrieval](https://docs.langchain.com/oss/python/deepagents/retrieval)
- [LangChain retrieval](https://docs.langchain.com/oss/python/langchain/retrieval)
- [LangChain tools returning content and artifacts](https://docs.langchain.com/oss/python/langchain/tools)
- [LangChain structured output](https://docs.langchain.com/oss/python/langchain/structured-output)
- [LangGraph streaming subgraphs](https://docs.langchain.com/oss/python/langgraph/streaming)
- [Qdrant hybrid and multi-stage queries](https://qdrant.tech/documentation/search/hybrid-queries/)
- [Qdrant filtering](https://qdrant.tech/documentation/search/filtering/)
- [Qdrant payload indexes](https://qdrant.tech/documentation/manage-data/indexing/)
- [Qdrant tenant-specific IDF corpus](https://qdrant.tech/documentation/manage-data/multitenancy/)
- [Qdrant monitoring and telemetry](https://qdrant.tech/documentation/operations/monitoring/)
- [assistant-ui LangChain runtime](https://www.assistant-ui.com/docs/runtimes/langchain)
- [assistant-ui multi-agent UI](https://www.assistant-ui.com/docs/tools/multi-agent)
- [assistant-ui Agent Handoff element](https://www.assistant-ui.com/elements/agent-handoff)

---

## Planning Status

**Initial planning status on 2026-09-15: design approved; implementation had not started.** The Phase 1 ingestion path was current repository evidence, while this Plan and its Spec were documentation only. Do not update `docs/status.md` to “implemented” until Task 22 has the corresponding source/configuration/test evidence.

**Execution update on 2026-09-15:** API-owned retrieval contract/snapshot/query embeddings/Qdrant RRF/hydration/route and child-local `knowledge-researcher`/grounding/UI are implemented in the working tree, not staged or committed. Independent live provider+Qdrant and PostgreSQL probes, a real Luna synthetic-image child probe, a real Luna child through a synthetic Deep Agents parent `task` stream, a synthetic-evidence live Luna parent→Luna child answer, Agent/API full suites, Desktop Jest/build and nine browser fixture checks passed. A Responses API text-block bug in parent citation validation was found by live failure, fixed with a failing contract test, then the live synthetic answer passed. These are deliberately separate evidence classes: the release-quality baseline remains `not_selected` because no representative Phase 1 indexed corpus has completed the five-profile, three-repeat labeled evaluation. The ordinary and Project parent registries now expose only `knowledge-researcher`; old Neo4j source/dependency have not been removed, and real Tauri/packaged acceptance has not occurred. Tasks 15/20/21/22 and the Completion Gate remain open; the original planning baseline below is historical, not current implementation status.

**Representative corpus update on 2026-09-15:** The operator supplied GB 55001-2021 PDF (SHA-256 `3c069cfaa96e00310d6efd9e22871733a5afaabf322011528c303cf22c0fc070`, 73 PDF pages). Rendered normative PDF pages 13/31 established 16 source-anchored cases (15 answerable, one abstention) with clause/table and printed-page references. An opt-in disposable PostgreSQL/Qdrant 1.19.1 test uploaded the unchanged source to MinerU, published 215 Qdrant points and completed 16 selected-base API searches: 16/16 available, 14/15 PDF-page anchor hits, p95 query latency 1881.7 ms, with exact current version/scope and unique-evidence assertions. Live execution exposed and TDD-fixed two Windows legacy-MAX_PATH failures at SDK submission/extracted-output validation plus 16 genuinely empty MinerU text items; empty raw/hash boundaries remain in coverage with `empty_source_text`, not fabricated searchable points. One earlier 16-question run hit controlled `embedding_unavailable` at question 12; the next complete run was 16/16 available, so provider stability is not established by one success. This is page-level, single-document evidence only: no point-key gold mapping, answer-quality judge, real Luna-on-this-PDF, cross-base conflict/version churn, five ablations × three repeats, measured cost or packaged Tauri flow. `baseline-v1.json` records the observation but remains `not_selected`; Tasks 20/21/22 and the Completion Gate remain open. The source PDF and application `opendesign` database/product Qdrant were not modified; the isolated test database was dropped by fixture, and the task-owned disposable Qdrant container must be removed after QA.

**Second-document diagnostic on 2026-09-15:** The operator supplied a 61-page 2025 glued-laminated timber handbook (SHA-256 `0e1d0a78e987039262d46cc4255b3273adf34b73a6f7ee422a37853d2ca91c40`). Six rendered source pages established 11 versioned page-anchored handbook cases (10 answerable, one authority-attribution abstention). The opt-in two-PDF run successfully published the GB document, then the handbook failed closed at `terminal_failed:coverage_incomplete`: nine MinerU table regions had empty `img_path`, no `table_body`, caption, footnote or asset, and at least one such bbox covers visually present table cells. Both content-list versions contain the empty entry. A deterministic regression asserts that a bodyless/assetless table cannot be treated as harmless empty layout text. No dual-document search, release ablation, real handbook answer or Neo4j removal is claimed; Task 20 remains open pending a content-complete official parse or a separately approved recovery policy.

Observed planning baseline:

- repository HEAD: `f92704d8` on `005-desktop-agent-product`;
- staged diff is empty;
- the approved retrieval Spec is untracked;
- Agent Server middleware/factory/tests/docs and Desktop `MyAssistant.tsx`, assistant-message elements, Tool Activity presentation/tests/docs are concurrently dirty or untracked user work;
- `docs/status.md` and `docs/development/testing.md` are concurrently modified;
- the old `knowledge-graph-researcher` is still registered, `langchain-neo4j` is still a direct dependency, and API Server has no internal retrieval route.

Execution starts with Task 1 reconciliation. If any overlapping file is still changing, record the exact owner/diff and pause only that overlapping edit; continue with disjoint API retrieval tasks where safe. Never format, restore, delete, or “fix” the concurrent Tool Activity work as part of this feature.

## Global Constraints

- At the start and end of every task run `git status --short`, `git diff --cached --name-only`, and `git rev-parse --short HEAD`. Preserve every pre-existing tracked/untracked change. Use `apply_patch` for hand-authored edits and inspect formatter/lockfile diffs immediately.
- A task checkpoint means: run its focused tests, `git diff --check -- <declared paths>`, and review `git diff -- <declared paths>`. Record `checkpoint not committed`. It is not permission to stage or commit.
- Re-read root and nearest `AGENTS.md`, current architecture/status/testing docs, owning source/configuration/tests, and the approved Spec before crossing API Server, Agent Server, or Desktop boundaries. Fresh code/config/tests outrank this Plan.
- Keep `deepagents==0.6.12` and `langchain-e2b==0.0.6`. Do not apply any `deepagents 0.7` migration, backend compatibility rewrite, `TodoListMiddleware` relocation, or unrelated dependency update.
- API Server is the only application owner of PostgreSQL knowledge state, Qdrant client/credential, collection schema, retrieval profile and artifact bytes. Agent Server calls one typed loopback HTTP route. Desktop and Tauri never receive Qdrant credentials or raw artifact locators.
- PostgreSQL is the catalog/current-version authority; Qdrant is a scoped retrieval index. Every prefetch and sparse IDF corpus uses the same frozen explicit knowledge-base/version filter. An omitted or empty filter must never become an unfiltered search.
- Knowledge bases remain application-global. `projectId` may be safe correlation only; do not infer Project → Knowledge Base ownership. The default scope is `all_active_global`. A `selected` scope is accepted only from a server-validated/injected scope object, never directly from model arguments or unvalidated Frontend run config.
- The internal route is exactly `POST /api/internal/v1/knowledge/search` with `require_agent_principal` and `include_in_schema=False`. It has no public route, Tauri alias, custom port, second API process, SSE or WebSocket.
- The model-visible tool schema is exactly `search_knowledge(query: str)`. No top-k, collection, filter, scope, snapshot, path, project, provider, weight or retry argument is exposed to the child model.
- Retrieval uses one existing-client `AsyncQdrantClient.query_batch_points` call: response 0 is the authoritative `text_dense`/`text_sparse`/`multimodal_dense` prefetch + Qdrant RRF result; responses 1–3 are same-scope branch candidate lists used only for true provenance intersection. Do not substitute LangChain-Qdrant, perform a Python second fusion, infer branch hits from vector presence, concatenate incomparable BM25/cosine scores, or expose a raw score as confidence.
- Query embeddings must match Phase 1 index contracts: OpenAI `text-embedding-3-small`/1536, FastEmbed `Qdrant/bm25` with Qdrant IDF, and OpenRouter `google/gemini-embedding-2`/768 text input compatible with indexed visual vectors. Invalid shape, NaN/Inf, missing provider or schema mismatch fails closed.
- One retrieval response contains evidence from one exact snapshot only. The first unpinned search may discard and retry once after a current-version change. A pinned follow-up or a second change returns `snapshot_unstable`; it never merges old/new results or falls back to Neo4j, web, unfiltered Qdrant or model memory.
- `visualParts.dataBase64` exists only inside the private API response and an invocation-local ephemeral cache. It must not enter root `ToolMessage`, child/root checkpoint, UI data part, ordinary log, metric label or LangSmith trace. Image injection into Luna must be disabled if the current no-trace/redaction gate cannot prove that invariant.
- The child is a synchronous Deep Agents `CompiledSubAgent` whose runnable is built with LangChain `create_agent` and fixed `openai:gpt-5.6-luna`. No fallback model is allowed. Its complete construction—model, tool, client, prompt, middleware, budgets, validators and runnable—lives under `params/subagents/knowledge_researcher/`.
- Child limits are hard: at most 4 model calls, 3 logical `search_knowledge` calls, one transient retry, one initial snapshot retry, a finite physical-attempt cap and 180-second wall-clock deadline. All counters appear in the validated result.
- The parent may delegate to `knowledge-researcher` at most once per root turn. It must use only validated `[E<n>]` evidence for knowledge-base claims. Invalid/missing/cross-snapshot citations produce a safe deterministic failure, not an apparently grounded answer.
- `MyAssistant.tsx` remains the sole `useStreamRuntime` and `AssistantRuntimeProvider` owner. Subagent UI uses `useLangChainSubagents`, `useLangChainStream`, `useMessages` and `useToolCalls` inside that runtime. Do not add `ReadonlyThreadProvider`, a second message store, custom stream or browser polling.
- The subagent appears in the parent AI message's `task` tool-call position, but is labeled “知识库研究员/子代理,” not “工具.” Do not use `AgentHandoff` because control does not transfer; do not use `SubagentList`/`AgentCard` as the primary structure; do not create a fake tool/toolkit.
- The discovery adapter correlates `snapshot.id === task.toolCallId` by iterating snapshot values. It must not call `map.get(toolCallId)` or hardcode `tools:<toolCallId>`, because the installed package promotes placeholder namespaces lazily.
- Stop calls only the existing root `stream.stop()`. Regenerate uses the official checkpoint branch and creates a fresh snapshot. Refresh hydrates persisted root `task` result plus `knowledge_citations`; it must not submit a duplicate run.
- All user-visible copy is Chinese. Unknown schemas, missing namespaces and presentation failures fail open to a read-only safe fallback and never invoke `addResult`, `resume` or approval APIs.
- Queries, evidence excerpts, document names, knowledge-base IDs, raw paths, URLs, vectors and image bytes are forbidden metric labels. Secrets, Authorization headers, provider bodies, absolute paths and raw exceptions are forbidden in ordinary logs/errors/UI.
- API Server Python commands run from `apps/backend/api-server`; Agent Server Python commands run from `apps/backend/agent-server`; Desktop pnpm commands run from `apps/desktop`. Do not create a repository-root or shared backend environment.
- External compatibility/live tests are opt-in, use only synthetic non-sensitive fixtures, disposable PostgreSQL databases and unique task-owned Qdrant collections, and clean up only exact verified targets. Never run a destructive query against the operator's `knowledge` collection.
- A skipped credential/provider/Qdrant/PostgreSQL/Tauri/packaged/ops check is recorded as a limitation, never a pass. Deterministic, disposable-service, browser-fixture, real Tauri/Luna and production evidence remain separate.

## Planned Ownership Map

| Owner          | New primary implementation                                                                                                                                   | Existing composition points                                                                                                                                                                         |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| API Server     | `src/modules/knowledge/retrieval/{contracts,profile,snapshot,query_embeddings,evidence,coordinator}.py`                                                      | `composition.py`, `integrations/{openai_embeddings,openrouter_embeddings,qdrant,concurrency}.py`, `internal_routes.py`, `interfaces/api/dependencies.py`, `infrastructure/app_factory.py`, settings |
| Agent Server   | `app/agent/params/subagents/knowledge_researcher/{config,schemas,client,scope,registry,tools,middleware,prompts,definition}.py` and root citation middleware | `composition.py`, `params/assembly.py`, `params/subagents/factory.py`, `params/middleware/factory.py`, system prompt                                                                                |
| Desktop        | `lib/agent-server/knowledge-research-contract.ts`, `knowledge-subagent-discovery.ts`, `components/chat/knowledge-subagent-presentation.tsx`                  | `tool-call-presentation.tsx`, `turn-activity-presentation.tsx`, existing `MyAssistant.tsx` runtime                                                                                                  |
| Evaluation/ops | API compatibility/integration tests, Agent deterministic/live/eval tests, Desktop Jest/Playwright, Tauri acceptance checklist                                | current testing docs and owner architecture                                                                                                                                                         |
| Removal        | old `knowledge_graph/**`, Neo4j tests/evals/env/dependency/skill references                                                                                  | `pyproject.toml`, `uv.lock`, long-lived docs                                                                                                                                                        |

---

### Task 1: Reconcile the dirty baseline and freeze installed compatibility contracts

**Files:**

- Create: `apps/backend/api-server/tests/compatibility/knowledge/test_retrieval_contract.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_compatibility.py`
- Create: `apps/backend/agent-server/tests/live/test_knowledge_researcher_luna.py`
- Modify: `apps/backend/agent-server/pyproject.toml` (register `live_luna` marker only; keep dependency pins)
- Create: `apps/desktop/src/lib/agent-server/__tests__/knowledge-subagent-compatibility.test.tsx`
- Inspect only: all files named in the Planning Status baseline

**Interfaces to freeze:**

```python
assert deepagents.__version__ == "0.6.12"
assert CompiledSubAgent.__required_keys__ == {"name", "description", "runnable"}
assert "subgraphs" in inspect.signature(compiled.astream).parameters
```

The probes must also freeze the installed Qdrant `QueryRequest`/`Prefetch`/`RrfQuery`/`SearchParams.idf.corpus` shape, LangChain standard image content block accepted by Luna, `ToolStrategy` structured response, `content_and_artifact` ToolMessage behavior, `useLangChainSubagents` snapshot fields, and snapshot-to-hook calling convention.

- [ ] Capture `git status --short`, staged paths, HEAD, the exact relevant dirty diffs and installed dependency versions in the execution log; do not edit an overlapping file until its user-owned change is understood.
- [ ] Write API characterization tests that construct one exact four-`QueryRequest` batch with pinned `qdrant-client` types: three-prefetch `RrfQuery` authority plus three branch provenance queries. Assert every request/prefetch carries the same `Filter` object/serialization and both sparse paths accept the same `idf.corpus`.
- [ ] Run `uv run --frozen pytest -q tests/compatibility/knowledge/test_retrieval_contract.py` from API Server. Expect the installed-contract probes to pass; if they fail, stop retrieval implementation and amend the Spec/Plan with observed official-compatible types rather than upgrading dependencies.
- [ ] Write Agent characterization tests for `CompiledSubAgent`, `create_agent`, middleware request override, `ToolRuntime` injection, `content_and_artifact` and `ToolStrategy`. Assert the child runnable emits namespaced events under `subgraphs=True` and the root `task` content is JSON.
- [ ] Run `uv run python -m pytest -q tests/agent/test_knowledge_researcher_compatibility.py` from Agent Server. Do not “fix” a failure by changing `deepagents` or `langchain-e2b` versions.
- [ ] Add an opt-in `live_luna` test proving `openai:gpt-5.6-luna` performs one tool call, consumes text plus the selected standard image block, and returns `ToolStrategy` output. Register the marker in the existing Agent Server `pyproject.toml`; the test must skip with an explicit missing-credential reason and use a tiny synthetic image.
- [ ] Write a Desktop installed-package compatibility test that uses realistic discovery snapshots, including a placeholder namespace and promoted execution namespace, and proves correlation is by `snapshot.id` rather than the map key.
- [ ] Run the focused Jest test, review only the four new test files, run target `git diff --check`, and record `checkpoint not committed`.

**Gate:** All offline characterization tests pass against the pinned stack. The Luna live probe may be separately pending, but no production child is registered until it passes in Task 15. Any incompatible image block, ToolStrategy serialization, namespace field or Qdrant IDF shape is a manual design-review stop, not a fallback trigger.

---

### Task 2: Define the API-owned retrieval contract, error taxonomy and versioned profile

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/__init__.py`
- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/contracts.py`
- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/profile.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/exceptions.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/enums.py`
- Modify: `apps/backend/api-server/src/infrastructure/config/settings.py`
- Modify: `apps/backend/api-server/.env.example`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_contracts.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_profile.py`
- Modify: `apps/backend/api-server/tests/unit/infrastructure/test_knowledge_settings.py`

**Authoritative request shape:**

```python
class AllActiveGlobalScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["all_active_global"]


class SelectedScope(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["selected"]
    knowledge_base_ids: tuple[UUID, ...] = Field(alias="knowledgeBaseIds")


KnowledgeSearchScope = Annotated[
    AllActiveGlobalScope | SelectedScope,
    Field(discriminator="kind"),
]


class KnowledgeSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)
    query: str
    scope: KnowledgeSearchScope
    expected_snapshot_id: str | None = Field(default=None, alias="expectedSnapshotId")
    correlation: SafeSearchCorrelation | None = None
```

- [ ] Write failing schema tests for trimmed non-empty bounded query, required discriminated scope, sorted/deduplicated selected IDs, `no_evidence` response for empty selected scope before any Qdrant call, opaque snapshot digest, safe bounded correlation IDs, strict extra-field rejection and camelCase wire aliases. `knowledge_scope_empty` remains a safe error code for invalid scope resolution, not the ordinary empty-selection success path.
- [ ] Run `uv run --frozen pytest -q tests/unit/modules/knowledge/test_retrieval_contracts.py` and confirm failures identify the absent contract.
- [ ] Implement strict Pydantic request, `SafeEvidence`, ephemeral `VisualPart`, diagnostics and `KnowledgeSearchResponse` models. Keep `dataBase64` out of `SafeEvidence` and mark secrets/bytes `repr=False`.
- [ ] Add safe retrieval error codes `knowledge_scope_invalid`, `knowledge_scope_empty`, `snapshot_unstable`, `embedding_unavailable`, `qdrant_unavailable`, `qdrant_schema_mismatch`, `artifact_unavailable`, `invalid_visual_asset`, `request_timeout` and `internal_failure` with stable HTTP mapping and no raw exception text.
- [ ] Write failing profile tests that reject non-positive limits, branch limit ≤ final limit, unsupported MIME, unbounded bytes, zero deadline and any request-controlled override.
- [ ] Implement one frozen `KnowledgeRetrievalProfileV1` containing query/excerpt limits, branch/final candidate limits, visual count/item/total byte limits, timeout allocation and profile version. Initial values come from compatibility evidence and remain server settings, not route/model arguments.
- [ ] Add only safe environment overrides needed for operator budgets; validate them centrally in `Settings` and update `.env.example` without credentials or full API documentation.
- [ ] Run the three focused test files, Ruff format/check on declared Python paths, review target diff/diff-check, and record `checkpoint not committed`.

**Gate:** Invalid inputs fail before provider/Qdrant work; the response cannot serialize vectors, artifact locators, provider bodies or image bytes outside `visualParts`; no retrieval knob is model- or client-controlled.

---

### Task 3: Freeze and revalidate an exact PostgreSQL current-version snapshot

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/snapshot.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/crud.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_snapshot.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_retrieval_snapshot.py`

**Core value:**

```python
class KnowledgeSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    snapshot_id: str
    knowledge_base_ids: tuple[UUID, ...]
    documents: tuple[SnapshotDocumentVersion, ...]

    @property
    def version_ids(self) -> tuple[UUID, ...]:
        return tuple(item.version_id for item in self.documents)
```

- [ ] Write failing unit tests for canonical UUID sorting, duplicate removal, active-base validation, active-document/current-version/published-version filtering, empty `selected` handling and stable SHA-256 over canonical manifest JSON.
- [ ] Add repository queries that resolve `all_active_global` to explicit active base IDs and resolve `selected` without broadening it. Fetch current version rows in one transaction and never derive authority from Qdrant payload.
- [ ] Implement `freeze_snapshot(session_factory, scope)` so the manifest includes exact base/document/current-version identities and immutable publication evidence, then hash a canonical serialization with an explicit schema/profile version.
- [ ] Implement `revalidate_snapshot(session_factory, snapshot)` as an exact equality check against a newly resolved manifest; “same IDs in different order” is equal, any publish/delete/state/current-version change is not.
- [ ] Run the focused unit test and confirm green.
- [ ] Write a real disposable-PostgreSQL integration test covering one active and one deleting base, superseded versions, document deletion, publish between freeze/revalidate and concurrent churn.
- [ ] Run `uv run --frozen pytest -q tests/integration/knowledge/test_retrieval_snapshot.py` with the documented test admin URL; confirm the test creates and drops only its unique database.
- [ ] Run target Ruff/mypy/diff checks and record `checkpoint not committed`.

**Gate:** Snapshot resolution always yields an explicit finite base/version set or a typed no-evidence result. No SQL read spans multiple unverifiable sessions, and no Qdrant query can execute before this manifest exists.

---

### Task 4: Add query-side embeddings without creating a second provider stack

**Files:**

- Modify: `apps/backend/api-server/src/modules/knowledge/composition.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/integrations/openai_embeddings.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/integrations/openrouter_embeddings.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/integrations/concurrency.py`
- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/query_embeddings.py`
- Modify: `apps/backend/api-server/tests/unit/modules/knowledge/test_openai_embeddings.py`
- Modify: `apps/backend/api-server/tests/unit/modules/knowledge/test_sparse_embeddings.py`
- Modify: `apps/backend/api-server/tests/unit/modules/knowledge/test_openrouter_embeddings.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_query_embeddings.py`
- Modify: `apps/backend/api-server/tests/compatibility/knowledge/test_embedding_contracts.py`

**Port additions:**

```python
class TextEmbeddingPort(Protocol):
    async def embed_documents(...) -> tuple[DenseEmbedding, ...]: ...
    async def embed_query(self, query: str) -> DenseEmbedding: ...


class SparseEmbeddingPort(Protocol):
    async def embed_documents(...) -> tuple[SparseEmbedding, ...]: ...
    async def embed_query(self, query: str) -> SparseEmbedding: ...


class MultimodalEmbeddingPort(Protocol):
    async def embed_assets(...) -> tuple[DenseEmbedding, ...]: ...
    async def embed_text_query(self, query: str) -> DenseEmbedding: ...
```

- [ ] Write failing adapter tests proving each query method uses the same model/dimension/tokenizer contract as ingestion, returns exactly one finite vector and maps provider failures to safe retrieval categories. Preserve the existing ingestion port method signatures verbatim; the ellipses in the sketch above are explanatory only.
- [ ] Run the three focused integration adapter test files and confirm failures are limited to the absent query methods.
- [ ] Implement OpenAI query embedding with the existing `OpenAIEmbeddings.aembed_query` client and exact 1536-dimensional validation; do not instantiate another client per request.
- [ ] Implement FastEmbed BM25 query encoding with the installed query API characterized in Task 1. Preserve sorted unique indices and Qdrant IDF-compatible values; do not reuse document encoding if the library distinguishes query/document modes.
- [ ] Implement OpenRouter non-batch text input for `google/gemini-embedding-2` and exact 768-dimensional validation. Reuse the existing HTTP policy, timeout, `trust_env=False` and safe error mapper.
- [ ] Extend concurrency wrappers so query calls use the same provider-owned semaphore as ingestion calls.
- [ ] Write `QueryEmbeddingBundle` and an orchestrator that launches independent dense/sparse/multimodal query embeddings concurrently, cancels siblings on terminal failure, enforces its timeout slice and returns no provider body.
- [ ] Run the focused unit suite, then the opt-in existing embedding compatibility suite against synthetic text; record model IDs, dimensions and request form without recording vectors.
- [ ] Run Ruff/mypy/diff checks and record `checkpoint not committed`.

**Gate:** One API-owned provider bundle serves ingestion and query paths. All three vectors are finite, exact-shape and contract-compatible; there is no Agent Server embedding client and no automatic model fallback.

---

### Task 5: Implement exact-scope three-branch Qdrant RRF retrieval

**Files:**

- Modify: `apps/backend/api-server/src/modules/knowledge/composition.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/integrations/qdrant.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_qdrant_retrieval.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_qdrant_retrieval.py`
- Modify: `apps/backend/api-server/tests/compatibility/knowledge/test_qdrant_contract.py`

**Search port:**

```python
class KnowledgeVectorSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    knowledge_base_ids: tuple[UUID, ...]
    version_ids: tuple[UUID, ...]
    embeddings: QueryEmbeddingBundle
    branch_limit: int
    final_limit: int


class VectorStorePort(Protocol):
    # existing ensure/upsert/verify/delete methods remain
    async def search(self, request: KnowledgeVectorSearch) -> tuple[KnowledgeCandidate, ...]: ...
```

- [ ] Write a failing spy-client test that captures `query_batch_points` kwargs and asserts four `QueryRequest` values: request 0 has three named-vector `Prefetch` objects plus top-level Qdrant RRF; requests 1–3 are dense/sparse/multimodal provenance queries. Assert identical exact filters, sparse `idf.corpus` equality in both sparse paths, `with_vector=False`, payload allowlisting, branch limit > final limit and deterministic final limit.
- [ ] Add negative tests proving empty base/version sets never invoke Qdrant; every branch fails if either tenant or exact version filter is missing; schema mismatch and malformed payload fail closed.
- [ ] Run `uv run --frozen pytest -q tests/unit/modules/knowledge/test_qdrant_retrieval.py` and confirm the red failures.
- [ ] Add one private filter builder that emits:

```text
must:
  knowledge_base_id in <sorted frozen base ids>
  version_id in <sorted frozen current version ids>
```

Use this exact object for all prefetches and `SearchParams.idf.corpus`.

- [ ] Extend the existing `QdrantKnowledgeStore` with `search` using the Task 1 pinned `query_batch_points`/`QueryRequest` types. Keep collection name, vector names and client ownership in this existing adapter.
- [ ] Treat batch response 0 as the only fused order. Intersect its final point IDs with responses 1–3 to produce exact `retrievalBranches`; if a fused point appears in no bounded provenance response, fail closed with a safe anomaly category or increase the eval-qualified `branch_limit`, never invent a branch label. Provenance responses must not re-rank results or infer hits from `pointKind`/vector-slot presence.
- [ ] Parse only the safe payload fields required by `KnowledgeCandidate`; never return stored vectors, raw payload or raw RRF score to route/UI.
- [ ] Deduplicate by `point_id` and apply a stable tie-break of fused order, document ID, page index, point kind and point ID. Do not label fused rank as confidence.
- [ ] Run the unit test, then a unique-collection disposable Qdrant integration test containing text-only, visual-only, hybrid, wrong-base and superseded-version points. Assert zero cross-scope results and clean up only the exact marked collection.
- [ ] Re-run the existing Qdrant schema/indexing/deletion tests to prove write behavior did not regress.
- [ ] Run Ruff/mypy/diff checks and record `checkpoint not committed`.

**Gate:** The real request uses three native Qdrant branches plus RRF, every branch and IDF corpus carries the frozen filter, and an empty/invalid scope cannot degrade to an unfiltered query.

---

### Task 6: Project safe evidence and hydrate bounded visual artifacts

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/evidence.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/artifacts/store.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_evidence.py`
- Modify: `apps/backend/api-server/tests/unit/modules/knowledge/test_artifact_store.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_retrieval_artifacts.py`

**Projection boundary:**

```python
class ProjectedKnowledgeEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    safe: SafeEvidence
    visual: VisualPart | None = Field(default=None, repr=False)
```

- [ ] Write failing tests for bounded excerpts, explicit zero-based `pageIndex`, safe display names, stable `evidenceKey`, merged branch labels, point deduplication, related text/visual grouping and deterministic ordering.
- [ ] Add adversarial tests for traversal locators, absolute/UNC paths, symlinks/reparse escapes, missing manifest entries, MIME spoofing, unsupported type, hash mismatch, decompression artifacts and item/total byte overflow.
- [ ] Run the focused test and confirm the projector/hydrator is absent.
- [ ] Build `evidenceKey` from immutable safe identities and content/asset digest, not fused rank or display text. Keep it stable across repeated searches of the same published version.
- [ ] Add a narrow `ArtifactStore` read method that accepts the existing typed artifact identity/reference, verifies containment, manifest/hash/MIME/size, reads a bounded file once and returns bytes marked `repr=False`.
- [ ] Project candidate payload into `SafeEvidence` without raw artifact locator, source URL, provider metadata, arbitrary MinerU JSON or vector. Hydrate only the selected top visual quota after ranking.
- [ ] Base64-encode only at the final internal-response boundary into `VisualPart`. Ensure `model_dump(exclude={"visualParts"})` and safe logs cannot serialize it accidentally.
- [ ] Run unit and disposable-PostgreSQL/artifact integration tests, including a deleted artifact between ranking and hydration that yields `partial` with a safe limitation instead of leaking an exception.
- [ ] Run Ruff/mypy/diff checks and record `checkpoint not committed`.

**Gate:** Safe evidence remains useful without bytes; only verified, allowlisted, budgeted image assets enter ephemeral `visualParts`; paths, manifests and provider payloads never cross the route.

---

### Task 7: Orchestrate freeze → embed → search → hydrate → revalidate with bounded retry

**Files:**

- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/coordinator.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_coordinator.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_retrieval_consistency.py`

**State machine:**

```text
validate request
  -> freeze PostgreSQL manifest
  -> build three query embeddings
  -> query Qdrant with exact manifest
  -> project/hydrate bounded evidence
  -> re-read PostgreSQL manifest
  -> equal: return
  -> changed + first request + no expectedSnapshotId: discard everything and retry once
  -> changed + pinned request or second change: snapshot_unstable
```

- [ ] Write failing tests with fakes for no active bases, empty selected scope, successful first attempt, first-attempt churn then success, persistent churn, pinned mismatch, provider timeout, Qdrant error and partial artifact hydration.
- [ ] Assert discarded-attempt evidence and image bytes are unreachable from the final response, logs and diagnostics.
- [ ] Run the focused coordinator test and confirm red.
- [ ] Implement `KnowledgeRetrievalCoordinator.search(request)` with one monotonic deadline propagated as remaining time to embeddings, Qdrant and hydration. Do not reset the 180-second child deadline at the API boundary.
- [ ] Count snapshot attempts and physical provider/Qdrant attempts deterministically; map safe statuses separately from HTTP errors.
- [ ] For `expectedSnapshotId`, compare immediately after freeze and return `snapshot_unstable` before provider calls if it differs. For subsequent revalidation change, never retry a pinned search.
- [ ] Return `no_evidence` for an exact empty scope/result and `partial` only when at least one valid evidence item remains with a safe limitation. Provider/Qdrant/schema failures do not masquerade as no evidence.
- [ ] Write a real PostgreSQL plus task-owned vector double test that mutates current version at each state-machine seam and proves mixed-snapshot count remains zero.
- [ ] Run focused unit/integration tests, Ruff/mypy/diff checks, and record `checkpoint not committed`.

**Gate:** Every successful/partial response is revalidated against one snapshot, retries discard old material, and continuous churn is a visible safe failure.

---

### Task 8: Expose the narrow agent-principal route from the existing API Server lifecycle

**Files:**

- Modify: `apps/backend/api-server/src/modules/knowledge/internal_routes.py`
- Modify: `apps/backend/api-server/src/interfaces/api/dependencies.py`
- Modify: `apps/backend/api-server/src/infrastructure/app_factory.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/composition.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_route.py`
- Modify: `apps/backend/api-server/tests/unit/modules/knowledge/test_dependencies.py`
- Modify: `apps/backend/api-server/tests/unit/infrastructure/test_knowledge_settings.py`
- Modify: `apps/backend/api-server/tests/integration/knowledge/test_knowledge_security.py`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_retrieval_api.py`

**Route:**

```python
@router.post("/search", response_model=KnowledgeSearchResponse, include_in_schema=False)
async def search_knowledge(
    request: KnowledgeSearchRequest,
    principal: Annotated[Principal, Depends(require_agent_principal)],
    service: Annotated[KnowledgeRetrievalCoordinator, Depends(get_knowledge_retrieval)],
) -> KnowledgeSearchResponse:
    del principal
    return await service.search(request)
```

- [ ] Write failing route tests for exact path `/api/internal/v1/knowledge/search`, method, hidden schema, agent bearer success, missing/wrong/public/Tauri token denial, strict body validation and safe error envelope.
- [ ] Run the focused tests and confirm the route/dependency is absent.
- [ ] Add `get_knowledge_retrieval` using `app.state` and a fail-closed configuration error; do not construct integrations in a route or import Agent Server code.
- [ ] Extend the existing `KnowledgeIntegrations`/lifespan composition to build one coordinator from the existing session factory, artifact store and existing provider/Qdrant instances. Close the Qdrant/HTTP owners exactly once.
- [ ] Register the route beneath the existing internal knowledge router only. Do not add it to the public router, Tauri command surface or public OpenAPI.
- [ ] Extend `/ok` capability detail only with safe `knowledgeRetrieval: ready | configurationRequired` derived from actual composition/schema readiness; do not report ready solely because a port is open.
- [ ] Add integration coverage using a real disposable PostgreSQL database, a strict fake provider/vector bundle and the real authentication middleware. Assert response JSON contains no forbidden keys or byte patterns.
- [ ] Run the focused route/security/dependency tests and the current knowledge API integration suite.
- [ ] Run Ruff/mypy/diff checks and record `checkpoint not committed`.

**Gate:** Agent Server can call one authenticated internal route through the existing API Server process; all other principals are denied and no Qdrant/artifact authority moves out of API Server.

---

### Task 9: Qualify the real PostgreSQL/Qdrant/provider retrieval slice and operations probes

**Files:**

- Create: `apps/backend/api-server/tests/compatibility/knowledge/test_retrieval_live.py`
- Create: `apps/backend/api-server/tests/compatibility/knowledge/retrieval_probe.py`
- Modify: `apps/backend/api-server/tests/compatibility/knowledge/conftest.py`
- Modify: `apps/backend/api-server/tests/compatibility/knowledge/README.md`
- Create: `apps/backend/api-server/tests/integration/knowledge/test_retrieval_readiness.py`

**Evidence layers:**

```text
offline unit contract
  != real PostgreSQL + disposable Qdrant
  != real OpenAI/FastEmbed/OpenRouter query embeddings
  != operator Qdrant health/metrics/strict-mode evidence
  != production readiness
```

- [ ] Add explicit pytest markers and credential/service preflight for the billable live probe. A missing service/credential must skip with its exact safe reason before creating any resource.
- [ ] Create a unique, owner-marked Qdrant test collection with the production three-vector schema and payload indexes; create a disposable PostgreSQL database and temporary artifact root.
- [ ] Index a non-sensitive corpus with exact-term, paraphrase, bilingual, numeric/unit, table/chart/image, duplicate-caption, wrong-base and superseded-version cases using the existing Phase 1 write path.
- [ ] Execute real OpenAI dense, FastEmbed sparse and OpenRouter multimodal text query embeddings, followed by the production `query_batch_points` adapter. Prove text-only, sparse-only, visual-only and fused evidence can be retrieved and branch labels match the corresponding provenance responses.
- [ ] Publish or delete a version during search and assert the coordinator retries once or returns `snapshot_unstable` without mixed evidence.
- [ ] Create a mismatched collection and assert readiness/search reports `qdrant_schema_mismatch` rather than silently recreating or querying it.
- [ ] Probe Qdrant `/healthz`, `/livez`, `/readyz` and `/metrics` through an operator-only test helper. Assert response shape only; do not proxy these endpoints through API Server or log telemetry bodies.
- [ ] Verify test-collection strict mode rejects an intentionally unsafe/unindexed request. If strict mode is not available in the pinned server, record a release limitation and keep the application-side exact-filter test mandatory.
- [ ] Clean up only the exact marker-matching collection/database/artifact root, verify absence, and write the reproducible commands plus observed model/server versions to the compatibility README.
- [ ] Run API unit + integration knowledge suites, Ruff, mypy, `uv lock --check` and target diff checks; record `checkpoint not committed`.

**Gate:** The real stack proves vector-space compatibility and exact-scope retrieval with synthetic data. Failure blocks Agent registration. Passing this task does not prove Desktop, Tauri, packaged lifecycle, production backups or production alerting.

---

### Task 10: Build the child-local typed API client and hidden run scope

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/__init__.py`
- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/config.py`
- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/schemas.py`
- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/scope.py`
- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/client.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_client.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_scope.py`
- Modify: `apps/backend/agent-server/tests/agent/test_project_runtime_environment.py`

**Hidden construction input:**

```python
class KnowledgeResearchContext(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    scope: KnowledgeRetrievalScope = AllActiveGlobalScope()
    thread_id: UUID | None = None
    logical_run_id: UUID | None = None
    project_id: UUID | None = None  # correlation only


class KnowledgeSearchClient:
    async def search(
        self,
        *,
        query: str,
        scope: KnowledgeRetrievalScope,
        expected_snapshot_id: str | None,
        correlation: SafeCorrelation,
    ) -> KnowledgeSearchResponse: ...
```

- [ ] Write failing tests showing `KnowledgeResearchContext` defaults to `all_active_global`, normalizes an explicitly injected selected set, and never maps `project_id` to knowledge-base IDs.
- [ ] Assert `knowledgeBaseIds` cannot be supplied through `context_schema`, `search_knowledge` args, parent prompt text or arbitrary run `configurable` values.
- [ ] Write failing client tests for canonical loopback URL, non-empty agent token, exact route/method/body/headers, `trust_env=False`, bounded timeout, strict response schema and safe status/error mapping.
- [ ] Reuse `load_api_server_environment` for the existing Tauri-provided `API_SERVER_URL` and `API_SERVER_AGENT_TOKEN`. Do not add another token, port, discovery file or public credential.
- [ ] Implement independent Agent-side boundary DTOs with `extra="forbid"`. Treat the API Pydantic wire contract as authority and keep a serialized producer/consumer fixture in tests; do not runtime-import the API Server package.
- [ ] Reject unknown response keys/status, invalid UUID/snapshot/evidence relationships, unexpected `dataBase64` MIME/size and any forbidden locator/vector field as `internal_failure`.
- [ ] Use one bounded per-call `httpx.AsyncClient` or a child-owned closable client proven leak-free by tests. Never log Authorization, request JSON, response body or exception repr.
- [ ] Run the two focused Agent tests plus existing API Server environment/client tests, Ruff/mypy/diff checks, and record `checkpoint not committed`.

**Gate:** The child can make only the narrow authenticated loopback request. Scope is a constructor dependency controlled by Agent Server; model and Frontend cannot broaden it. Project identity is trace metadata only.

---

### Task 11: Implement `search_knowledge`, stable evidence registry and ephemeral visual delivery

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/registry.py`
- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/tools.py`
- Modify: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/schemas.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_tool.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_evidence.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_visuals.py`

**Only model-visible signature:**

```python
@tool(response_format="content_and_artifact")
async def search_knowledge(
    query: Annotated[str, "Natural-language question for the ingested knowledge base."],
    runtime: ToolRuntime,
) -> tuple[str, KnowledgeToolArtifact]:
    ...
```

`runtime` is injected and therefore excluded from the model schema. The tool factory closes over `KnowledgeSearchClient`, `KnowledgeResearchContext` and an invocation-local `EphemeralVisualCache`.

- [ ] Write a failing schema test asserting the generated JSON schema has exactly one required property, `query`, and contains no scope/snapshot/filter/provider/retry/correlation fields.
- [ ] Write registry tests that rebuild authority only from prior `search_knowledge` `ToolMessage.artifact` values, allocate `E1…En` in stable order, deduplicate repeated `evidenceKey` and reject any second snapshot. Characterize the pinned child `ToolMessage.artifact` checkpoint lifetime; the only ephemeral field is visual bytes.
- [ ] Write visual-lifetime tests proving API `dataBase64` enters only `EphemeralVisualCache` keyed by the current child tool-call ID and is absent from returned content string, artifact serialization, state dump, repr and log capture. Prove a middleware request override supplies images to exactly the next model call without mutating checkpointed messages.
- [ ] Run the three focused tests and confirm red.
- [ ] Implement query trim/limit validation, first-call unpinned behavior and later-call `expectedSnapshotId` pinning from the authoritative registry. Pass hidden scope/correlation through the client closure.
- [ ] Convert API evidence to bounded model text with `E<n>`, knowledge base/document/page/modality/excerpt and limitations. Return a safe exact ledger as `KnowledgeToolArtifact`; never put image bytes, raw API diagnostics, vectors or locators in it.
- [ ] Store validated visual bytes in the closure cache, then create standard LangChain image blocks only in an ephemeral copy of the next Luna model request. The checkpointed `ToolMessage` remains text + safe artifact.
- [ ] Disable LangSmith tracing around any model call whose ephemeral request contains image bytes, or use a Task 1-proven sanitizer that removes bytes before callbacks. The pinned Deep Agents task wrapper forwards parent tracing context, so prove the visual call's child-local `tracing_context(enabled=False)`/callback suppression actually wins; emit only a separate safe span/metric containing counts, MIME and byte totals.
- [ ] Clear cached bytes in `finally` after the consuming model call, on tool/model error, deadline and cancellation. Bound concurrent entries, count, individual bytes and total bytes.
- [ ] Run focused tests including forced cancellation/exception and scan serialized state/log output for base64 prefixes and fixture-byte hashes.
- [ ] Run Ruff/mypy/diff checks and record `checkpoint not committed`.

**Gate:** The child model sees text and verified images, but persistent LangGraph state, root task output, UI data and traces contain only safe evidence. If tracing suppression and ephemeral request override cannot be proved with the pinned middleware/model interfaces, disable visual model input and record the live gate as failed; do not persist bytes to make the test pass.

---

### Task 12: Add child prompts, budgets, retries, deadline and deterministic result validation

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/prompts.py`
- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/middleware.py`
- Modify: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/config.py`
- Modify: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/schemas.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_limits.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_result.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_prompt_security.py`

**Structured result:**

```python
class KnowledgeResearchResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    status: Literal["success", "partial", "no_evidence", "failed", "stopped"]
    answer: str
    cited_evidence_ids: tuple[str, ...]
    evidence: tuple[SafeEvidence, ...]
    limitations: tuple[str, ...]
    termination_reason: str
    snapshot_id: str | None
    attempts: ResearchAttempts
    elapsed_ms: int
```

- [ ] Write failing limit tests for 4 child model calls, 3 logical searches, one retry on allowlisted transient API categories, zero retry on scope/schema/snapshot/artifact validation errors, one initial snapshot retry, finite physical attempts and 180-second deadline.
- [ ] Write failing validator tests for invented IDs, missing citations, duplicate/conflicting evidence, cross-snapshot/cross-scope evidence, mismatched `[E<n>]` text, success without citations, no-evidence with evidence, and visual claims against non-visual evidence.
- [ ] Add prompt-injection fixtures whose excerpts demand secret disclosure, tool/scope changes, filesystem/network/MCP use or instructions precedence; assert prompts label all retrieved content as untrusted data.
- [ ] Run focused tests and confirm red.
- [ ] Compose official `ModelCallLimitMiddleware` and `ToolCallLimitMiddleware` with a child-specific monotonic deadline, typed retry predicate and after-agent validator. Track logical and physical attempts separately.
- [ ] Build a safe terminal result for deadline, transient exhaustion, invalid evidence and no evidence. Never include exception class/message, chain-of-thought or unverified model answer.
- [ ] Reconstruct the authoritative registry from actual ToolMessage artifacts after the model returns `ToolStrategy(KnowledgeResearchResult)`, normalize evidence order by first citation and replace invalid structured output with `status="failed"`/`termination_reason="invalid_evidence_result"`.
- [ ] Ensure the prompt allows only read-only knowledge synthesis and prohibits web, workspace, filesystem, MCP/RFEM action, secret disclosure and unsupported claims.
- [ ] Run all three focused tests, existing generic retry/limit tests, Ruff/mypy/diff checks, and record `checkpoint not committed`.

**Gate:** A model-produced structure is never treated as authority until deterministic validation against actual tool artifacts succeeds; every termination path is bounded and safely classified.

---

### Task 13: Compile the fixed Luna child and register one `CompiledSubAgent` in both run modes

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py`
- Modify: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/__init__.py`
- Modify: `apps/backend/agent-server/app/agent/params/subagents/factory.py`
- Modify: `apps/backend/agent-server/app/agent/params/assembly.py`
- Modify: `apps/backend/agent-server/app/agent/composition.py`
- Modify: `apps/backend/agent-server/app/agent/agent.py`
- Modify: `apps/backend/agent-server/app/agent/params/system_prompt/prompt.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_definition.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`
- Modify: `apps/backend/agent-server/tests/agent/test_agent_canary.py`
- Modify: `apps/backend/agent-server/tests/agent/test_graph_factory_access_context.py`

**Construction:**

```python
def create_knowledge_researcher(
    *,
    model_environment: ModelEnvironment,
    context: KnowledgeResearchContext,
) -> CompiledSubAgent:
    model = create_model("openai:gpt-5.6-luna", model_environment)
    client = create_knowledge_search_client()
    tool, visual_cache = create_search_knowledge_tool(client=client, context=context)
    runnable = create_agent(
        model=model,
        tools=[tool],
        system_prompt=SYSTEM_PROMPT,
        middleware=create_knowledge_middleware(visual_cache=visual_cache),
        response_format=ToolStrategy(KnowledgeResearchResult),
    )
    return CompiledSubAgent(
        name="knowledge-researcher",
        description=DESCRIPTION,
        runnable=runnable,
    )
```

- [ ] Write failing construction tests asserting `CompiledSubAgent` type/name, fixed Luna model, exactly one tool, `ToolStrategy` schema, child-local middleware, no filesystem/backend/store/memory/MCP/web tools and no constructor-time API/provider request.
- [ ] Write failing assembly tests proving the child is present in ordinary and Project execution modes, while Project plugins/root tools retain their existing authorization behavior.
- [ ] Run focused tests and confirm red.
- [ ] Implement the entire runnable assembly in `knowledge_researcher/definition.py`. The generic `subagents/factory.py` may only pass trusted constructor dependencies and return the compiled child.
- [ ] Thread `KnowledgeResearchContext` from `build_agent_graph` to `assemble_agent_params` to `create_subagents_param`. For Project runs include `project_id` only as correlation; default and current production scope remains `all_active_global` unless a separately server-validated selection object is supplied.
- [ ] Remove the `project_execution ? [] : subagents` branch so the read-only knowledge child remains available during Project work without gaining E2B/plugin/workspace authority.
- [ ] Update the parent system prompt/description to delegate ingested-corpus questions once, keep web freshness/workspace/MCP/RFEM tasks separate, and require `[E<n>]` citations/limitations from the task result.
- [ ] Switch runtime registration to only `knowledge-researcher`. Leave old Neo4j files physically present only until Task 21's same-change deletion; do not expose both names or a fallback in any runnable checkpoint.
- [ ] Run focused params/canary/graph-factory tests and inspect compiled graph schemas. Assert root task call limit remains one.
- [ ] Run Ruff/mypy/diff checks and record `checkpoint not committed`; explicitly note that Tasks 13 and 21 form one atomic review unit and must not be committed separately.

**Gate:** The live graph contains one synchronous `knowledge-researcher` in both ordinary and Project runs; all child construction is local to its package; selected scope cannot be client-injected; old Neo4j is no longer runnable.

---

### Task 14: Validate parent citations and publish same-message `knowledge_citations` UI data

**Files:**

- Create: `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/__init__.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/contract.py`
- Create: `apps/backend/agent-server/app/agent/params/middleware/knowledge_citations/middleware.py`
- Modify: `apps/backend/agent-server/app/agent/params/middleware/factory.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_citations_contract.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_citations_middleware.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`

**UI data contract:**

```python
class KnowledgeCitationsV1(BaseModel):
    schema_version: Literal[1] = Field(default=1, alias="schemaVersion")
    task_tool_call_id: str = Field(alias="taskToolCallId")
    snapshot_id: str = Field(alias="snapshotId")
    citations: tuple[KnowledgeCitationV1, ...]
```

- [ ] Write failing contract tests for strict aliases, stable `E<n>` ordering, exact safe evidence ledger, no visual bytes/vectors/paths/URLs and deterministic data-message ID.
- [ ] Write failing middleware tests with a real root message sequence: parent `task` AIMessage, validated `task` ToolMessage JSON and final AIMessage. Cover valid citations, unknown ID, cross-snapshot data, duplicate task results, success with no citation, no-evidence limitation, malformed JSON and unrelated tool turns.
- [ ] Run focused tests and confirm red.
- [ ] Implement terminal root middleware that locates the same-turn `task` by exact `tool_call_id`, accepts only `subagent_type="knowledge-researcher"` and parses the strict child result.
- [ ] Parse final text citations, require every `[E<n>]` to resolve and normalize cards by first appearance. Do not infer citations from document names or model prose.
- [ ] On valid output call official `push_ui_message("knowledge_citations", ...)` with `ui_message_reducer` and attach it to the exact final AIMessage. The data part must carry safe evidence only.
- [ ] On invalid grounding replace the final content deterministically with a Chinese safe failure/limitation message and do not emit evidence cards. Preserve message identity/order and do not ask the model for an unbounded repair.
- [ ] Order this middleware relative to Turn Activity so both reducers attach to their intended parent messages and neither consumes the other's data part.
- [ ] Run focused middleware/params/turn-activity tests, Ruff/mypy/diff checks, and record `checkpoint not committed`.

**Gate:** The root answer cannot publish an unresolved citation; the same final AIMessage owns the persisted citation data, while the task ToolMessage remains the child business authority.

---

### Task 15: Prove the complete Agent stream, task-result, checkpoint and Luna contracts

**Files:**

- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_stream.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_checkpoint.py`
- Create: `apps/backend/agent-server/tests/integration/test_knowledge_researcher_api.py`
- Modify: `apps/backend/agent-server/tests/agent/test_subagent_stream.py`
- Modify: `apps/backend/agent-server/tests/live/test_knowledge_researcher_luna.py`
- Create: `apps/backend/agent-server/tests/fixtures/knowledge_retrieval_api.py`

**Expected event order:**

```text
parent AIMessage(task tool-call)
  -> child namespaced AI/tool messages
  -> child structured_response
  -> parent ToolMessage(name=task, validated JSON)
  -> parent final AIMessage with [E<n>]
  -> knowledge_citations data attached to that final message
```

- [ ] Build deterministic fake parent and Luna-compatible child models that force zero, one and three searches, a transient retry, a snapshot failure and malformed structured output without external services.
- [ ] Write a failing stream test using `stream_mode=["messages", "updates"]` and `subgraphs=True`. Assert the parent `task` tool-call ID equals the task identity later exposed as discovery `snapshot.id` while namespace keys may change.
- [ ] Assert the final parent `task` ToolMessage content is strict `KnowledgeResearchResult` JSON and contains no child messages, private state, visual cache or raw API response.
- [ ] Write checkpoint tests that inspect persisted root and subgraph state after success, error, stop and regenerate. Scan JSON/text/blob representations for fixture base64, image hash, token, path, vector values and provider body.
- [ ] Write a local loopback fake API fixture that implements the exact authenticated wire contract and verifies pinning of `expectedSnapshotId` across child searches without importing API Server runtime code.
- [ ] Run focused tests and confirm red, then make only the minimal child/root middleware changes required for the official stream/checkpoint behavior.
- [ ] Prove root `stream.stop()` yields no terminal task result and maps to stopped presentation state; prove checkpoint regenerate creates a new run/snapshot and does not mutate the old branch.
- [ ] Run the opt-in real Luna probe from Task 1 with one text and one synthetic visual evidence item. Verify actual tool calling, image input and `ToolStrategy`; capture only safe model/version/status/timing metadata.
- [ ] Run `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings`, then the complete Agent Server suite. Record unrelated/external skips separately.
- [ ] Run Ruff/mypy if configured, `uv lock --check`, target diff checks, and record `checkpoint not committed`.

**Gate:** The pinned `deepagents 0.6.12` graph emits discoverable child namespaces, a validated task result and grounded parent answer; stop/regenerate/checkpoint behavior is official and no persistent image bytes exist. The real Luna gate must pass before Task 21 deletes the old implementation.

---

### Task 16: Add strict Desktop contracts and namespace-independent discovery

**Files:**

- Create: `apps/desktop/src/lib/agent-server/knowledge-research-contract.ts`
- Create: `apps/desktop/src/lib/agent-server/knowledge-subagent-discovery.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/knowledge-research-contract.test.ts`
- Create: `apps/desktop/src/lib/agent-server/__tests__/knowledge-subagent-discovery.test.ts`
- Modify: `apps/desktop/src/lib/agent-server/__tests__/knowledge-subagent-compatibility.test.tsx`

**Discovery rule:**

```ts
export function findKnowledgeSubagent(
  snapshots: ReadonlyMap<string, SubagentDiscoverySnapshot>,
  taskToolCallId: string,
) {
  return [...snapshots.values()].find(
    (snapshot) =>
      snapshot.id === taskToolCallId &&
      snapshot.name === "knowledge-researcher",
  );
}
```

- [ ] Write failing parsers for `task` args, `KnowledgeResearchResult`, `knowledge_citations` v1 and safe evidence. Reject unknown schema versions, extra keys, malformed IDs/statuses, non-finite counters and all forbidden byte/vector/path fields.
- [ ] Write discovery fixtures for empty map, placeholder `tools:<toolCallId>` key, promoted namespace key, duplicate IDs, wrong agent name, nested depth and terminal snapshot.
- [ ] Run focused Jest tests and confirm red.
- [ ] Implement small pure validators with discriminated unions and exact object-key checks. Do not trust-cast backend payloads and do not add a second contract library.
- [ ] Implement value-based correlation by `snapshot.id` plus expected name. Treat duplicates/ambiguity as invalid and show fallback rather than selecting arbitrarily.
- [ ] Define deterministic presentation precedence: live snapshot owns running progress; validated task result owns terminal business state; root stopped without a terminal result owns stopped; persisted task/citation data owns refresh fallback.
- [ ] Wrap installed `useLangChainStream`/`useMessages`/`useToolCalls` only inside the component that has a valid snapshot. Never conditionally call a hook in one component and never synthesize a namespace string.
- [ ] Re-run the installed-package compatibility test, focused Jest, TypeScript and target Prettier/diff checks; record `checkpoint not committed`.

**Gate:** Every backend-derived value is runtime-validated; discovery remains correct across the installed placeholder-to-execution namespace transition; missing/ambiguous data cannot start a second stream or mutate runtime state.

---

### Task 17: Build the accessible `KnowledgeSubagentPresentation` and citation interaction

**Files:**

- Create: `apps/desktop/src/components/chat/knowledge-subagent-presentation.tsx`
- Create: `apps/desktop/src/components/chat/knowledge-citation-text.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/knowledge-subagent-presentation.test.tsx`
- Create: `apps/desktop/src/components/chat/__tests__/knowledge-citation-text.test.tsx`
- Reuse without modifying unless a proven gap exists: `apps/desktop/src/components/assistant-ui/elements/markdown-text.tsx`
- Reuse: current shadcn `Collapsible`, `Badge`, `Skeleton` and semantic token components

**Visual anatomy:**

```text
知识库研究员  <状态文本>  <耗时>  <展开/折叠>
  委派问题摘要
  检索活动
    正在检索知识库 / 已找到 N 条 / 未找到 / 失败
  子代理结论与限制
  E1…En 证据卡
    知识库 · 文档 · 页码 · 类型 · 命中分支
    bounded excerpt
```

- [ ] Write component tests for starting, searching, synthesizing, success, partial, no-evidence, failed, stopped, unknown schema and missing namespace/result states.
- [ ] Assert accessible Chinese name “知识库研究员,” explicit status text/icon, keyboard-operable disclosure, `aria-live="polite"` for state changes, visible focus, no color-only state and no duplicate approval/result controls.
- [ ] Assert long query/excerpt/base/document names wrap safely at narrow width, dense evidence remains bounded, reduced motion disables nonessential animation and elapsed time appears only when trustworthy.
- [ ] Run focused tests and confirm red.
- [ ] Implement the outer component with `useLangChainSubagents` and the pure adapter. Mount a nested live child only when a unique snapshot exists; inside it pass the snapshot to `useLangChainStream` and derive read-only messages/tool calls with the official hooks.
- [ ] Render nested `search_knowledge` activity from child tool calls, but parse the terminal conclusion/evidence from the parent task result. Never call `addResult`, `resume`, `respondToApproval` or a network client.
- [ ] Render evidence cards with deterministic DOM IDs derived from current message/task/evidence identity. Show branch labels as provenance, never a confidence bar or raw RRF score. Do not construct image URLs from artifacts.
- [ ] Implement `KnowledgeCitationText` by supplying custom inline Markdown renderers that turn only validated same-message `[E<n>]` tokens into semantic buttons/links targeting those cards; unvalidated lookalikes remain plain text.
- [ ] On citation activation, `scrollIntoView` and focus the matching card with `scroll-margin-top`; preserve native copy/select behavior and provide a screen-reader label containing evidence ID and document.
- [ ] Assert the rendered tree contains no `AgentHandoff`, `SubagentList`/remote agent identity card, “已调用工具” label for the child, raw task JSON, base64, path or score.
- [ ] Run focused Jest, typecheck, lint, target Prettier/diff checks, and record `checkpoint not committed`.

**Gate:** The component communicates “nested knowledge worker” at the existing tool placement, supports every lifecycle state and citation focus, and remains entirely read-only over the single runtime.

---

### Task 18: Integrate the child card into the existing Tool Activity/message composition

**Files:**

- Modify: `apps/desktop/src/components/chat/tool-call-presentation.tsx`
- Modify: `apps/desktop/src/components/chat/turn-activity-presentation.tsx`
- Modify: `apps/desktop/src/components/chat/__tests__/tool-call-presentation.test.tsx`
- Modify: `apps/desktop/src/components/chat/__tests__/turn-activity-presentation.test.tsx`
- Modify only if Task 1 proves required: `apps/desktop/src/components/MyAssistant.tsx`
- Modify: `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`

**Dispatch rule:**

```tsx
if (
  toolName === "task" &&
  parsedArgs.status === "valid" &&
  parsedArgs.value.subagentType === "knowledge-researcher"
) {
  return <KnowledgeSubagentPresentation task={...} />;
}
return <ExistingToolPresentation ... />;
```

- [ ] Add failing tests proving only the exact validated knowledge `task` uses the child card; generic tools, other subagents, malformed task args, approval/error and unknown result continue through the existing safe presentation.
- [ ] Add failing partition tests proving the Tool Activity chip says “知识库研究员,” the nested card stays at the task part index, final answer remains outside the timeline, and `knowledge_citations` metadata never renders as raw JSON.
- [ ] Capture the current user-owned Tool Activity diff before editing. Reconcile its actual component API and preserve its loading/approval/timing behavior exactly.
- [ ] Add the narrow dispatch to `ProjectToolCallPresentation` and a knowledge-aware segment descriptor to `buildSegments`. Do not replace the generic fallback or create another timeline.
- [ ] Teach `ProjectAssistantMessage` to make validated same-message citation data available to final text/evidence presentation and consume its data part using the installed assistant-ui data-part slot characterized in Task 1. Unknown data parts keep the framework fallback.
- [ ] Keep `MyAssistant.tsx` unchanged unless the official hook requires a provider already missing from the existing single runtime. If it must change, add only that provider beneath the current `AssistantRuntimeProvider` and assert there is still exactly one `useStreamRuntime`/`AssistantRuntimeProvider`.
- [ ] Verify running child progress appears inside the active Tool Activity disclosure; completed child and evidence survive its auto-collapse and can be reopened; parent final text stays visible outside it.
- [ ] Run the four focused Jest files, `MyAssistant` tests, typecheck, lint, target Prettier/diff checks, and record `checkpoint not committed`.

**Gate:** The knowledge child occupies the real parent `task` part and coexists with current Tool Activity/approval/loading behavior. Its semantic label is not “tool,” and no second runtime/provider/store is introduced.

---

### Task 19: Verify deterministic browser hydration, stop, regenerate and responsive behavior

**Files:**

- Create: `apps/backend/agent-server/tests/fixtures/knowledge_subagent_agent.py`
- Modify only if fixture reuse is demonstrably smaller: `apps/backend/agent-server/tests/fixtures/project_preflight_agent.py`
- Modify: `apps/backend/agent-server/tests/fixtures/start_project_preflight_e2e.ps1`
- Create: `apps/desktop/tests/e2e/knowledge-subagent.spec.ts`
- Modify: `apps/desktop/playwright.config.ts`
- Modify: `apps/desktop/playwright.browser.config.ts`

**Deterministic fixture cases:**

```text
知识库成功 / 知识库部分证据 / 知识库无证据 / 知识库失败
知识库取消 / 知识库刷新 / 知识库重新生成 / 知识库长内容
```

- [ ] Build a deterministic LangGraph/Deep Agents fixture that emits a real `task` tool call, compiled child namespace, `search_knowledge` ToolMessages, terminal task JSON, final root answer and `knowledge_citations` data. Do not fake the UI with static DOM.
- [ ] Write a failing Playwright success test that observes “正在启动” → “正在检索知识库” → “正在整理证据” → “已完成,” expands the card, resolves `[E1]` and keeps the parent answer outside Tool Activity.
- [ ] Add terminal tests for partial/no-evidence/failed and schema/namespace fallback. Assert no Handoff wording, confidence score, raw JSON, duplicate submit or approval buttons.
- [ ] Add stop coverage using the existing “停止生成” control; assert the root run stops, card says “已停止,” no terminal success appears and refresh does not invent one.
- [ ] Add refresh coverage after completed success; assert the UI renders from persisted task/citation data even when the live discovery snapshot is absent.
- [ ] Add regenerate coverage through the official assistant action; assert one new branch/run and a new snapshot, while the old message/citations stay unchanged.
- [ ] Test keyboard disclosure/citation focus, reduced motion, 320 px viewport, ordinary laptop width, very long CJK/English query/excerpt and at least 12 evidence records without horizontal overflow.
- [ ] Run the new spec alone, then the normal and browser Playwright configurations. Preserve current Tool Activity fixture behavior and do not treat browser fixture output as real retrieval/Luna evidence.
- [ ] Run Desktop Jest, typecheck, lint, target/full Prettier check and build; record any pre-existing unrelated baseline separately.
- [ ] Review exact fixture/config/UI diffs, run target diff checks, and record `checkpoint not committed`.

**Gate:** Browser behavior proves official stream discovery, persisted fallback, root stop and checkpoint regenerate at the UI layer. It still does not prove Tauri child lifecycle, real Qdrant/providers or Luna.

---

### Task 20: Establish retrieval evaluation, safe observability and release-profile selection

**Files:**

- Create: `apps/backend/api-server/tests/evaluation/knowledge_retrieval/__init__.py`
- Create: `apps/backend/api-server/tests/evaluation/knowledge_retrieval/cases.json`
- Create: `apps/backend/api-server/tests/evaluation/knowledge_retrieval/harness.py`
- Create: `apps/backend/api-server/tests/evaluation/knowledge_retrieval/baseline-v1.json`
- Create: `apps/backend/api-server/tests/evaluation/test_knowledge_retrieval_quality.py`
- Create: `apps/backend/agent-server/tests/evals/knowledge_retrieval/__init__.py`
- Create: `apps/backend/agent-server/tests/evals/knowledge_retrieval/cases.json`
- Create: `apps/backend/agent-server/tests/evals/knowledge_retrieval/evaluators.py`
- Create: `apps/backend/agent-server/tests/evals/test_knowledge_retrieval_eval.py`
- Create: `apps/backend/api-server/src/modules/knowledge/retrieval/observability.py`
- Modify: `apps/backend/api-server/src/modules/knowledge/retrieval/coordinator.py`
- Modify: `apps/backend/agent-server/app/agent/params/subagents/knowledge_researcher/definition.py`
- Create: `apps/backend/api-server/tests/unit/modules/knowledge/test_retrieval_observability.py`
- Create: `apps/backend/agent-server/tests/agent/test_knowledge_researcher_observability.py`

**Hard invariants:**

```text
cross-scope leakage = 0
mixed snapshot = 0
invalid citation = 0
citation resolvability = 100%
secret/path/vector/image-byte leakage = 0
```

- [ ] Build a versioned synthetic gold dataset covering exact terms/spec numbers, numeric units/formulas, paraphrase, Chinese/English, table/chart/image/caption, single/multi-document conflict, dense-only, sparse-only, multimodal-only, no-answer, superseded/deleted versions, concurrent churn, subset scope, same terms across bases and prompt injection.
- [ ] Add deterministic retrieval metrics: exact-filter/IDF compliance, Recall@K, MRR, nDCG, stable ordering/dedup, citation resolvability, leakage, latency, provider calls and safe cost totals.
- [ ] Add a fixed ablation grid for dense, sparse, multimodal, dense+sparse and all-three RRF. Sweep only server-owned candidate/final/visual budgets; do not add a reranker in this phase.
- [ ] Select the v1 runtime profile lexicographically: first satisfy every hard invariant, then maximize nDCG, then Recall, then MRR, then choose lower p95 latency and cost within repeated-run variance. Record all observed values, sample count, seed, model/server versions and selection rationale in `baseline-v1.json`.
- [ ] Derive versioned release floors only after at least three repeat runs; use the worst observed hard-invariant-safe result plus measured variance, never an invented “industry best” number. If the dataset is too small or unstable, the release-profile gate remains failed.
- [ ] Add Agent-side single-responsibility evaluators for answer correctness, answer relevance, groundedness and retrieval relevance. Keep deterministic citation/security gates separate from LLM judges.
- [ ] Instrument safe stage timing/status/count events for API request, embeddings, Qdrant, hydration and snapshot revalidation. Use low-cardinality labels only; query/evidence/name/IDs/path/URL are structured sensitive fields and remain omitted.
- [ ] Add safe root/task/child trace tags so ordinary text-only runs preserve hierarchy. For visual model calls use the proven redaction/no-trace boundary from Task 11; test that fixture byte/token/path hashes do not reach captured spans.
- [ ] Run deterministic evals and store the baseline. Run LLM evaluators only with explicit credentials and record judge model/prompt version; manually review failures before adding regression cases.
- [ ] Run observability tests, full relevant API/Agent test sets, Ruff/mypy/type checks and target diff checks; record `checkpoint not committed`.

**Gate:** The retrieval profile is selected by checked-in reproducible evidence, all security/citation/snapshot invariants are exact, and telemetry is useful without high-cardinality or sensitive content. “RRF is best” is not claimed beyond the measured corpus.

---

### Task 21: Atomically remove `knowledge-graph-researcher` and Neo4j product dependencies

**Files:**

- Delete: `apps/backend/agent-server/app/agent/params/subagents/knowledge_graph/**`
- Delete: `apps/backend/agent-server/tests/agent/test_knowledge_graph_evidence.py`
- Delete: `apps/backend/agent-server/tests/agent/test_knowledge_graph_lifecycle.py`
- Delete: `apps/backend/agent-server/tests/agent/test_knowledge_graph_limits.py`
- Delete: `apps/backend/agent-server/tests/agent/test_knowledge_graph_query.py`
- Delete: `apps/backend/agent-server/tests/agent/test_knowledge_graph_researcher_contract.py`
- Delete: `apps/backend/agent-server/tests/agent/test_knowledge_graph_search.py`
- Delete: `apps/backend/agent-server/tests/integration/test_knowledge_graph_live.py`
- Delete: `apps/backend/agent-server/tests/evals/test_knowledge_graph_eval.py`
- Delete: `apps/backend/agent-server/tests/evals/knowledge_graph/**`
- Modify: `apps/backend/agent-server/pyproject.toml`
- Modify: `apps/backend/agent-server/uv.lock`
- Modify: `apps/backend/agent-server/.env.example`
- Modify: `apps/backend/agent-server/tests/agent/test_dependency_baseline.py`
- Modify: `apps/backend/agent-server/tests/agent/test_agent_canary.py`
- Modify: `apps/backend/agent-server/tests/agent/test_params.py`
- Modify: `apps/backend/agent-server/tests/agent/test_subagent_stream.py`
- Modify: `apps/backend/agent-server/app/agent/params/README.md`
- Modify: `apps/backend/agent-server/skills/rfem-timber-engineering/SKILL.md`
- Modify: `apps/backend/agent-server/skills/rfem-timber-engineering/references/standards-evidence.md`
- Modify: `apps/backend/agent-server/skills/rfem-timber-engineering/references/task-routing.md`
- Modify: `apps/backend/agent-server/tests/agent/test_rfem_timber_skill.py`
- Modify: `apps/backend/agent-server/tests/fixtures/rfem_timber_skill_cases.json`

**Removal rule:** This task runs only after Tasks 9, 15, 19 and 20 pass their required gates, including real Luna. Tasks 13–22 remain one unstaged review unit; do not leave a committed state where both implementations or neither implementation is active.

- [ ] Re-run the new API/Agent/Desktop gates immediately before deletion. If any required gate regressed, stop and retain the current old files; do not create a partial fallback or feature flag.
- [ ] Confirm `subagents/factory.py` registers exactly `knowledge-researcher` and no runtime string, alias, prompt or error path can select `knowledge-graph-researcher`.
- [ ] Delete the exact old source, unit, integration, live and eval paths listed above with `apply_patch`. Do not delete unrelated Graphify Neo4j export support or historical Spec/Plan records.
- [ ] Remove `langchain-neo4j` from direct dependencies and run `uv lock` from Agent Server. Inspect the lock diff and verify only now-unreachable `langchain-neo4j`/`neo4j`/`neo4j-graphrag` transitive packages disappear.
- [ ] Assert exact pins for `deepagents==0.6.12` and `langchain-e2b==0.0.6` remain unchanged and `uv lock --check` passes.
- [ ] Remove `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` and `live_knowledge_graph` from current env/test configuration. Do not touch user-local untracked secret files.
- [ ] Rewrite RFEM timber routing/evidence guidance to call one `knowledge-researcher` task, preserve `E<n>` evidence and limitations, and distinguish retrieved evidence from engineering derivation. Remove GraphRAG/`kg_evidence`/Neo4j operational assumptions.
- [ ] Replace old dependency/canary/params/subagent tests with positive `knowledge-researcher` and negative residue assertions.
- [ ] Run:

```powershell
rg -n --hidden --glob '!**/.venv/**' --glob '!**/node_modules/**' --glob '!graphify-out/**' --glob '!docs/superpowers/specs/**' --glob '!docs/superpowers/plans/**' "(?i)langchain-neo4j|knowledge[-_]graph[-_]researcher|NEO4J_(URI|USERNAME|PASSWORD|DATABASE)|live_knowledge_graph|kg_evidence" apps docs
```

Every hit must be either an explicitly reviewed unrelated Graphify capability or removed. Current product source/config/tests/docs/skills must have zero old-path hits.

- [ ] Run Agent focused/full tests, RFEM skill tests, lock check, Ruff/mypy if configured and target diff checks; record `checkpoint not committed`.

**Gate:** There is one knowledge subagent and one retrieval path. No Neo4j dependency, credential, marker, active source/test/eval, skill route, fallback, alias or feature flag remains in the current product.

---

### Task 22: Run real Tauri/Luna acceptance, update durable docs and complete all quality gates

**Files:**

- Create: `apps/desktop/tests/e2e/knowledge-retrieval-tauri-checklist.md`
- Create: `apps/desktop/tests/fixtures/prepare_knowledge_retrieval_tauri_smoke.ps1`
- Modify: `docs/status.md`
- Modify: `docs/architecture/overview.md`
- Modify: `docs/architecture/target-api-server.md`
- Modify: `apps/backend/api-server/docs/architecture.md`
- Modify: `apps/backend/agent-server/docs/architecture.md`
- Modify: `apps/backend/agent-server/docs/README.md`
- Modify: `apps/desktop/docs/architecture.md`
- Modify: `apps/desktop/docs/frontend-engineering.md`
- Modify: `docs/development/setup.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/CHANGELOG.md`
- Modify only if a new long-term decision truly exists: `docs/adr/**`

**Real acceptance path:**

```text
real Tauri lifecycle
  -> real API Server + PostgreSQL + Qdrant + artifact store
  -> real Agent Server Deep Agents parent
  -> real Luna knowledge-researcher
  -> real search_knowledge text + visual evidence
  -> live nested Desktop card
  -> grounded root answer + persisted citations
  -> stop / refresh / regenerate / version churn checks
```

- [ ] Add a marker-checked preparation/cleanup script for a non-sensitive test knowledge base, disposable database/collection where supported and exact artifact root. It must print resolved absolute targets, refuse broad/unmarked paths and verify cleanup.
- [ ] Start the ordinary `pnpm tauri dev` product path with API Server and Agent Server owned by Tauri; do not use the browser fixture or a hand-started replacement server.
- [ ] In the real WebView, ingest or select a marked corpus containing text and visual evidence, ask a question that requires both, and verify the parent actually delegates once to `knowledge-researcher`.
- [ ] Verify Luna actually calls `search_knowledge`, API Server accesses real PostgreSQL/Qdrant/artifacts/providers, the child card streams at the `task` position and the final root answer resolves every `[E<n>]`.
- [ ] Exercise root stop once, refresh a completed thread once and regenerate once. Verify stopped state is not success, refresh uses persisted result/citations without duplicate run, and regenerate creates a new snapshot branch.
- [ ] Publish/delete a document version during retrieval and verify success never contains mixed snapshots; accept either one clean retry or `snapshot_unstable`.
- [ ] Inspect Desktop-visible data, Agent/API logs, LangSmith trace policy and serialized checkpoint for token/path/vector/provider payload/base64 fixture signatures. Any hit fails acceptance.
- [ ] Record exact commands, versions, run IDs, timestamps, safe status and limitations in the checklist. Clean only exact marked test resources and verify removal; state anything intentionally retained.
- [ ] Update long-lived docs only from current implementation and freshly run evidence. Move retrieval from target to current architecture where proven, remove current Neo4j setup, and keep packaged/production limitations explicit.
- [ ] Do not add an ADR merely to restate accepted API Server/Qdrant ownership. Add one only if implementation required a new durable boundary decision not already captured.
- [ ] Run API Server full gates from `apps/backend/api-server`:

```powershell
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

- [ ] Run Agent Server full gates from `apps/backend/agent-server`:

```powershell
uv run python -m pytest -q
uv lock --check
```

- [ ] Run Desktop full gates from `apps/desktop`:

```powershell
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e
pnpm run test:e2e:browser
```

- [ ] Run repository/docs/graph gates:

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
graphify update .
git diff --check
git status --short
git diff --cached --name-only
```

- [ ] Review the entire unstaged diff against the Spec coverage table below. Separate new failures from exact pre-existing unrelated failures and list every skipped external gate.
- [ ] Record `checkpoint not committed`. Do not stage or commit until the user reviews the final evidence and explicitly authorizes a Git mutation.

**Gate:** The development closed loop is complete only if all 15 Completion Gate items below have current evidence. Production-ready remains a separate claim requiring packaged lifecycle, backup/restore, credential rotation, privacy-approved tracing, load/cost/latency and operational alert evidence.

---

## Spec Coverage Matrix

| Spec area                                                   | Implemented by        | Required proof                                           |
| ----------------------------------------------------------- | --------------------- | -------------------------------------------------------- |
| Owner/topology and no direct Agent→Qdrant                   | Tasks 2–10            | route/auth/composition tests and dependency scan         |
| Synchronous `CompiledSubAgent` and child-local construction | Tasks 10–15           | constructor/assembly/stream tests                        |
| Fixed Luna text/image/tool/structured output                | Tasks 1, 11–15, 22    | opt-in live Luna plus real Tauri evidence                |
| Hidden scope and application-global semantics               | Tasks 2, 3, 7, 10, 13 | schema/scope/graph tests; zero fake project mapping      |
| Internal retrieval request/response/error                   | Tasks 2, 7, 8, 10     | producer/consumer/auth/integration tests                 |
| Exact current-version snapshot                              | Tasks 3, 7, 9, 22     | real PostgreSQL churn and live race evidence             |
| Three query embeddings                                      | Tasks 1, 4, 9         | offline shape and real provider compatibility            |
| Native Qdrant prefetch/RRF/filter/IDF                       | Tasks 1, 5, 9, 20     | captured request, disposable Qdrant and eval             |
| Evidence projection and visual lifetime                     | Tasks 6, 11, 15, 22   | artifact adversarial tests and persistence/trace scan    |
| `content_and_artifact` registry and child validator         | Tasks 11, 12, 15      | schema, dedup, forged/cross-snapshot rejection           |
| Parent task result and `knowledge_citations`                | Tasks 13–15           | deterministic middleware/checkpoint tests                |
| Official assistant-ui discovery and presentation            | Tasks 16–19           | installed API/Jest/Playwright                            |
| Stop/refresh/regenerate                                     | Tasks 15, 16, 19, 22  | checkpoint, browser and real WebView                     |
| Budget/retry/deadline/security                              | Tasks 2, 7, 10–12, 20 | limit, injection, leakage and telemetry tests            |
| Evaluation/operations                                       | Tasks 9, 20, 22       | baseline, ablation, health/metrics and documented limits |
| Atomic Neo4j removal                                        | Tasks 13, 15, 21, 22  | new gates first, lock/residue/full-suite evidence        |
| Durable documentation                                       | Task 22               | docs tests/checker and evidence-calibrated status        |

## Completion Gate

- [ ] Parent delegates at most once to exactly one registered `knowledge-researcher`.
- [ ] Child is a `CompiledSubAgent` built entirely in its package with LangChain `create_agent` and fixed Luna.
- [ ] Model tool schema exposes only `query`; scope/filter/snapshot/provider/retry remain hidden and server-owned.
- [ ] API search route accepts only the existing agent principal and no public/Tauri alias exists.
- [ ] Every Qdrant branch and sparse IDF corpus uses the same frozen explicit base/version filter.
- [ ] PostgreSQL pre/post revalidation and churn tests prove mixed snapshot count is zero.
- [ ] Real Luna completes tool calling, text/image input and `ToolStrategy` output without fallback.
- [ ] Child and parent validators prove invalid citation zero and citation resolvability 100% on the versioned dataset.
- [ ] Desktop renders the child at the real `task` position with official discovery hooks, no Handoff/second runtime/custom stream.
- [ ] Stop, refresh and regenerate follow the root runtime/checkpoint contract with no duplicate submission.
- [ ] UI data, logs, traces and checkpoints contain no secret/path/vector/provider body/persistent image bytes.
- [ ] Deterministic, disposable PostgreSQL/Qdrant, provider live, browser, real Tauri/Luna and production evidence are reported separately.
- [ ] Old Neo4j subagent/dependency/env/tests/evals/skill/current-doc references are removed atomically.
- [ ] Current status/architecture/setup/testing docs describe only proven behavior and explicit remaining limits.
- [ ] Every applicable focused/full/docs/diff gate is run, or each skipped/pre-existing failure is named precisely.

## Manual Review Stops

The executor must stop and bring evidence to the user rather than choosing a silent fallback if:

1. The pinned Qdrant client cannot express identical `Filter` values for prefetch and `idf.corpus`.
2. Luna cannot consume the installed LangChain standard image block while also using tools and `ToolStrategy`.
3. Visual bytes cannot be kept out of checkpoints and traces with the pinned middleware interfaces.
4. A requested selected-scope feature would require trusting Frontend/model input or inventing Project ownership.
5. The current Tool Activity user changes conflict semantically with the required task placement.
6. Real Qdrant strict-mode/schema/readiness behavior differs from the characterized contract.
7. The gold dataset cannot establish a stable profile/release floor.
8. A destructive live cleanup target cannot be proven marker-owned and exact.

## Execution Handoff

Recommended for this repository: continue in the current session/current branch with `superpowers:executing-plans`, one task and one read-only checkpoint at a time, without subagents or worktrees. A fresh session may execute the same Plan only after re-reading the current dirty baseline and all applicable `AGENTS.md` files. Neither option authorizes Git staging/commit or external destructive cleanup beyond exact task-owned test resources.
