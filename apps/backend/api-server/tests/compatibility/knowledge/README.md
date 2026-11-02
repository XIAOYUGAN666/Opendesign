# Knowledge compatibility gates

Status (2026-09-16): **ingestion/publication/deletion and authenticated scoped retrieval are implemented; release retrieval profile remains unselected**.
The independent lock and qualified policy feed source acceptance and the durable
MinerU parse stage. The FastAPI lifespan now owns one composed worker for MinerU,
lossless normalization, token-counted chunks, three embedding paths, Qdrant verification,
coverage-gated atomic publication, restart recovery and verified deletion. Tauri native
picker and the static Desktop knowledge workspace are implemented, while real unlocked
Windows picker/WebView acceptance remains open.

## Offline checks

Run from `apps/backend/api-server`:

```powershell
uv run --frozen pytest tests/unit/modules/knowledge tests/compatibility/knowledge -q -ra
uv lock --check
```

Opt-in live modules skip before making provider or Qdrant calls when their flags are absent.
The remaining tests check this isolation, installed SDK interfaces and synthetic PDF
generation. They do not call providers, download models or write to Qdrant. Existing
default `testpaths` is unchanged.

## Opt-in checks

Set `MINERU_TOKEN`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY` in the api-server test process.
The historical provider probes use the Git-ignored api-server
`.env.knowledge-compatibility`; current typed Settings also supports the api-server's
own private `.env`. Do not copy credential values into this README, `.env.example`, or
another deployable runtime. Explicitly load the historical private test file with
`uv run --env-file .env.knowledge-compatibility` when reproducing those probes.
Set `RUN_KNOWLEDGE_PROVIDER_LIVE=1` for cloud calls and FastEmbed downloads, and
`RUN_KNOWLEDGE_QDRANT_LIVE=1` for an operator-managed loopback Qdrant **1.19.1**.
`QDRANT_URL` defaults to `http://127.0.0.1:6333`; `QDRANT_API_KEY` is optional.

```powershell
uv run --env-file .env.knowledge-compatibility --frozen pytest tests/compatibility/knowledge -q -ra --junitxml=knowledge-compatibility.xml -o junit_family=legacy
```

An enabled test with missing credentials fails explicitly. Review the upload/model
cost before enabling: the source suite submits a 200-page document, 201/600/601-page probes,
and two files exceeding 200 MiB. Each poll has a 600-second deadline; OpenRouter has
a 600-second response timeout. A timeout is inconclusive, never acceptance. Remote
jobs may continue after a timeout; the probes do not claim to cancel remote work.

Qdrant creates a unique `knowledge_test_<uuid>` collection and removes only that
collection in fixture cleanup. It refuses remote origins and other server versions.
Do not use a product collection or credentials from another runtime. No provisioning
or migration of the operator's stores is performed by these tests.

The separate `test_existing_corpus_retrieval_live.py` is an explicit
`RUN_KNOWLEDGE_EXISTING_DIAGNOSTIC=1` read-only diagnostic of an already published
disposable corpus. It requires an `api_server_test_` PostgreSQL database, exact marked
OS-temp data directory, loopback Qdrant at `127.0.0.1:6333`, the existing BM25 cache
and `HF_HUB_OFFLINE=1`. It compares non-answer query variants and bounded Qdrant
branches, records page/point hits in JUnit, and neither calls MinerU nor writes the
index. Query embeddings still incur cloud cost. Do not point it at a formal database
or use its one-case result to select a release retrieval profile.

Vendor exceptions and response bodies are suppressed at the reporting boundary.
Marked live-test captured stdout/stderr/log sections are removed from terminal and
JUnit reports; a subprocess regression checks this using a synthetic failure.
Do not use `-s`, live logging, `--showlocals`, or third-party report plugins: those
can bypass the tested reporting boundary. Warnings inside a probe are suppressed.
JUnit properties contain numeric measurements, status codes and cosine scores only;
never capture locals, debug HTTP bodies, tokens, vectors or presigned ZIP URLs.
Synthetic input and extracted files belong to pytest temporary directories. Do not
commit private test output or proprietary documents.

## Evidence and release boundaries

- On 2026-09-12, after the Task 6 public catalog API, the default api-server
  suite passed **212 tests / 38 skipped**.
  Skips include four gated provider modules, 27 PostgreSQL integration tests without
  `API_SERVER_TEST_ADMIN_URL`, and two unsupported filesystem fixtures. No cloud
  contract is inferred from these offline results.
- FastEmbed 0.8.0 `Qdrant/bm25` downloaded and generated a real sparse vector:
  **1 live test passed**. An earlier model download disconnected; the retry passed
  without changing TLS verification, model, library version or network configuration.
- Qdrant 1.19.1 in task-owned disposable loopback containers passed **3 live tests**:
  named/partial vectors, indexes, tenant-scoped IDF, idempotent writes, scoped reads
  and deletion, plus two parallel batches of 64 multimodal points with 65,536-byte
  synthetic payload leaves. A 131,072-byte JSON point was accepted; with the server
  explicitly configured to 33,554,432 bytes, that exact HTTP body size passed and one
  extra byte was rejected. Production policy remains conservatively bounded at 8 MiB
  per request, 64 points and two writers. All test collections and containers were removed.
- After the user provided private credentials, **6 live embedding tests passed** on
  both 2026-09-12 and the 2026-09-13 Task 15 recheck:
  OpenAI `text-embedding-3-small` returned 1536 dimensions; OpenRouter ordinary
  `google/gemini-embedding-2` returned 768 finite values for text/image/mixed inputs.
  The former `:batch` returned HTTP 404 even for a minimal text input, with and
  without `require_parameters`. It is absent from `/embeddings/models` despite a
  catalog endpoint entry. The user explicitly approved the ordinary model; this
  changes the model/billing contract, not the dimension or ownership boundary. Three
  fixed shape pairs ranked matching image and mixed inputs first in all six cases;
  HTTP 401/400 failures contained no vectors. One OpenAI call had a transient connection
  failure and the identical zero-retry probe passed immediately afterward.
- Precision API v4 documents 200 MB / 600 pages / 200 files, but the current token's
  real local-upload endpoint accepts **200 pages** and rejects **201, 600 and 601**
  whole-file submissions with a page-limit message mentioning 200. The 200-page
  archive contains every page index 0–199. Policy uses the live 200-page ceiling;
  600 is retained only as documented-versus-observed regression evidence. A 601-page
  source with `page_ranges=1-1` passed; this does not prove a byte-limit bypass.
- Size characterization: a 200,280,132-byte one-page PDF was accepted, whereas a
  209,717,316-byte one-page PDF was rejected with a byte-limit message. This brackets
  but does not prove an exact 200 MiB maximum. Keep **200,000,000 bytes** as the
  conservative application submission budget and 180 MiB as the segment target.
  The earlier both-over-limit input failed on pages, not an independently proven
  byte check. Error classification does not invent numeric codes when batch rows
  only return their documented `err_msg`; raw messages never enter reports.
- Batch-slot characterization rejects 201 entries, but the 200-entry request
  returned HTTP 429 on two attempts. No files were uploaded by those reservations.
  The 200-file acceptance gate is **inconclusive**, not passed or a proven smaller
  maximum. The probe stops explicitly on 429; do not repeatedly submit to clear it.
  The complete application envelope of 20 files passed reservation, upload, identity
  correlation, terminal polling and full archive verification for every document.
  Policy therefore uses 20 as the tested application cap; it does not claim 200.
- The user approved official-contract corrections on 2026-09-12. Local SDK upload
  supplies a generated `data_id` and returns `batch_id`; official batch HTTP polling
  verifies both identities. SDK 0.2.5 drops `data_id` and auto-downloads completed
  results, so the probe uses public SDK upload plus documented HTTP polling/download.
  Batch rows do not need `task_id`. Single-URL tasks remain a separate endpoint contract.
- Default CDN downloads failed TLS because local DNS returned a fake-IP address.
  Public DNS-over-HTTPS resolution plus an exact-host test-only resolver recovered
  the download with normal certificate verification and the official hostname/SNI.
  `KNOWLEDGE_TEST_CDN_IP` optionally supplies a freshly verified public CDN address;
  it is not a production fallback, persistent IP pin, or permission to change DNS/VPN.
  The helper rejects private/reserved addresses, unexpected origins and redirects;
  it never sends the API Authorization header to the artifact CDN.
- The 2026-09-13 Task 15 MinerU recheck first failed all 19 cases because the local
  resolver again returned reserved `198.18.0.70`. With a freshly resolved public IP
  confined to the exact-host test resolver, 18 cases passed; one JPG CDN connection
  failed transiently and its isolated retry through the second current public address
  passed. This is live provider/format evidence, not proof that the unmodified local DNS
  environment can download production artifacts.
- Real format probes passed: **PDF (1), PNG/JPG/JPEG/JP2/WebP/GIF/BMP (7),
  DOC/DOCX/PPT/PPTX/XLS/XLSX (6), HTML/HTM (2)**. Every ZIP member is retained byte-for-byte after
  bounded path/size validation. Non-HTML requires nonempty Markdown and content-list
  JSON; official HTML requires `full.md + main.html`, without fabricated PDF blocks.
  The PDF fixture now has visible body paragraphs, a table and calculation text;
  it was rendered and visually inspected. Its earlier single-line predecessor
  produced empty output and is not counted as successful parsing.
- The 200-page archive measured 206 entries, a largest entry of 5,165,171 bytes,
  13,332,901 expanded bytes, depth 2, maximum compression ratio 93.425, and 1,800
  content blocks. The plan formula freezes archive budgets at 4,096 entries,
  536,870,912 bytes per entry, 4,294,967,296 expanded bytes, depth 32 and ratio 374.
- DOCX/PPTX/XLSX are generated with pinned dev-only official file libraries and
  checked for expected content and absence of external package relationships.
  Legacy DOC/PPT/XLS fixtures were produced with LibreOffice 25.2.3 official filters,
  visually reviewed after PDF rendering, pinned by SHA-256, checked as native OLE files,
  and scanned for attribution, VBA and external metadata before provider upload.
- The rich three-page VLM fixture retained 37 blocks: chart, code, equation, image,
  two tables, header/footer/page-number on every page, text and four existing asset
  references. A controlled public HTTPS HTML source passed single-task `task_id + data_id`
  correlation and complete archive verification.
- OpenRouter uses its official embeddings `input: [{content: [...]}]` schema for
  separate text/image/mixed inputs and verifies the synchronous response. It records
  pairwise cosine observations, not retrieval-quality acceptance or an asynchronous
  Google Batch API lifecycle. No model fallback is implemented.
- Qdrant's tenant payload index does not automatically scope sparse IDF. The probe
  sends both the retrieval filter and `SearchParams.idf.corpus` and checks an expected
  single-tenant IDF score. Raw vectors are generated locally for this database probe.
- Native drag/drop is NO-GO from locked Tauri 2.11.2 source: Enter/Drop paths are
  emitted to the WebView. The main window explicitly disables that handler and the
  Spec uses picker + URL. The focused locked Rust test passed; actual picker behavior
  remains a later implementation and Windows acceptance concern.
- The 2026-09-13 Task 20 live gate first returned 21 MinerU connection failures under
  the local fake-IP DNS result and one Qdrant boundary-fixture `KeyError`. After resolving
  the exact official CDN host through Google Public DNS, the existing exact-host,
  certificate-verifying test resolver used `47.251.5.11`; the Qdrant test declared the
  documented 32 MiB request limit. The complete rerun was **70 passed, 1 skipped** in
  533.80 seconds. The skip is the optional 200-file vendor characterization outside the
  tested 20-file application cap; all enabled provider, Qdrant and deterministic E2E
  tests passed. This does not repair the machine-wide fake-IP DNS path.

## Phase 2 retrieval qualification (2026-09-15, partial)

The new internal `/api/internal/v1/knowledge/search` code and deterministic
contract tests are present. The production Agent graph now registers only
`knowledge-researcher` in ordinary and Workspace modes; old Neo4j-specific source,
tests and direct dependency have been removed from the development worktree.
The Qdrant checks below are synthetic, isolated compatibility evidence, not an
ingestion-to-answer or packaged Desktop acceptance claim.

- A disposable, mount-free `qdrant/qdrant:v1.19.1` loopback container passed
  three-space query embedding compatibility, filtered four-request RRF,
  five fixed server-owned ablations, provenance, `/healthz`, `/livez`,
  `/readyz`, `/metrics`, strict-mode unindexed-filter rejection and mismatched
  schema fail-closed checks. The test-owned collections were absent at cleanup;
  the container was stopped and auto-removed.
- A PostgreSQL fixture created and dropped a uniquely named sibling database
  after an exact-current-version publish/supersede churn test passed. The test
  admin URL must point to the maintenance `postgres` database, never the
  application database. For credentialed local probes, disable traceback
  rendering with `--tb=no --show-capture=no`; a failed preflight otherwise may
  print a test DSN.
- The versioned 16-case synthetic gold set, deterministic security/ranking
  metrics and five-profile selector are checked in under
  `tests/evaluation/knowledge_retrieval/`. `baseline-v1.json` is explicitly
  `not_selected`: a three-repeat local-Qdrant page-label proxy comparison now
  exists, but point-key/visual answer gold, independent end-to-end repeats,
  measured provider cost and version churn are absent. No release floor is inferred.

### Representative PDF opt-in gate (2026-09-16)

`tests/compatibility/knowledge/test_representative_corpus_live.py` accepts only
an operator-supplied `KNOWLEDGE_EVAL_PDF` whose SHA-256 equals the versioned
`gb55001-2021-gold-v1.json` fingerprint. Enable it explicitly with
`RUN_KNOWLEDGE_CORPUS_LIVE=1`, a disposable PostgreSQL fixture admin URL,
`QDRANT_URL=http://127.0.0.1:6334` on a dedicated, mount-free Qdrant 1.19.1
container, and a currently verified public
`KNOWLEDGE_EVAL_MINERU_CDN_ADDRESS`. The MinerU API HTTP client uses the
validated local loopback proxy; artifact download pins the official CDN host
and checks TLS. This test uploads the selected PDF(s) to MinerU and calls three query
embedding providers per question; review external-processing/cost and never point
it at the product collection or application database. The test report includes
only numeric/count/status properties and safe failure categories. Use
`--tb=short --show-capture=no -o log_cli=false -o junit_family=legacy`; do not
enable `-s`, `--showlocals` or raw vendor logging.

One fully complete isolated run published 215 points and returned 16/16 safe
scoped query results. Among 15 PDF-page source anchors, 14 appeared in the
returned evidence page indexes; p95 query latency was 1881.7 ms. This is
page-anchor hit, not chunk Recall@K, final answer correctness or a selected
release profile. An earlier run failed one query with safe
`embedding_unavailable`, so availability stability also needs repeats. The
PDF original is never modified; pytest copies/parse artifacts and the
task-owned Qdrant container must be cleaned up after verification.

The optional `KNOWLEDGE_EVAL_GLULAM_PDF` must match the separately versioned
`glulam-handbook-2025-gold-v1.json` fingerprint. When present, the same test
attempts handbook publication into a second base, followed by per-base and
dual-base selected-scope searches. On the first real two-PDF run, GB 55001
published, but the handbook reached `terminal_failed:coverage_incomplete`
before any two-document search. MinerU returned nine `table` regions with
empty `img_path`, no `table_body`, caption/footnote or asset; one bbox covers
visually present cells on PDF page 10. Both content-list versions contained the
empty entry. The product correctly rejected that historical incomplete corpus
instead of silently dropping a potentially content-bearing table. Following
strict cross-page owner linkage, a new real cloud run of the unchanged two
source SHA values published both PDFs: 27/27 selected-base queries succeeded,
22/25 source pages were present in returned evidence, p95 end-to-end search
was 3448.87 ms, and the dual selected-scope result contained both bases.
This does not validate every table cell or a Luna answer.

Set `RUN_KNOWLEDGE_CORPUS_ABLATION=1` alongside the above opt-in only when a
real five-combination × three-repeat page-anchor comparison is intended.
Each of 25 answerable questions obtains one live three-space query embedding;
the three local-Qdrant repeats reuse that embedding. The JUnit report records
per-profile/per-seed page Recall proxy, MRR proxy, nDCG proxy, Qdrant-only p95
and exact base/version/dedup checks. One observed run favored text dense on
page labels (0.96 hit) over all-three RRF (0.88 hit). Neither the proxy labels
nor reused-provider repeats justify changing the product profile; the result
is versioned in `baseline-v1.json` with `status=not_selected`.

The Qdrant probes require an explicitly owned local test server and
`RUN_KNOWLEDGE_RETRIEVAL_QDRANT_LIVE=1`. Real query embedding probes additionally
require `RUN_KNOWLEDGE_RETRIEVAL_EMBEDDINGS_LIVE=1`, scoped API Server test
credentials and operator review of provider cost. They never use a product
collection. The PostgreSQL fixture requires `API_SERVER_TEST_ADMIN_URL` aimed
at a maintenance database. Do not place credentials or actual URLs in reports.

- [Qdrant monitoring endpoints](https://qdrant.tech/documentation/operations/monitoring/)
- [Qdrant strict-mode indexed filtering](https://qdrant.tech/documentation/manage-data/indexing/#block-queries-that-filter-on-unindexed-fields)
- [Qdrant hybrid queries and RRF](https://qdrant.tech/documentation/search/hybrid-queries/)

## Official references

## 2026-11-02 current format qualification

After network routing was repaired, the unmodified SDK upload/poll/download/ZIP
probe passed for all 16 supported input-format cases and the rich synthetic PDF
(17 passed). The installed SDK is 0.2.5; task metadata reported engine 3.4.4,
with hybrid/office backends. This is cloud metadata, not a claim that public
release-3.0.0 source is the same deployed engine.

Current V2 output is a list of page lists; block fields are inside `content`.
Observed types include paragraph, title, image, chart, table, equation_interline,
code, page_header, page_footer and page_number. The full 16-type mapping also
uses official documented structures; this run did not emit every declared type.
The synthetic field-variant manifest records optional/empty fields separately
from captured producer evidence. No cloud archive is committed as a fixture.

Archives supplied full Markdown, layout JSON and V2 lists; HTML also supplied
main.html. No origin.pdf was observed. Therefore an Office/image full PDF preview
must not be inferred from successful parsing. Source availability and application
publication, embeddings, current-version retrieval and native viewing remain
separate gates.

2026-11-02 current-model live gate `test_current_revision_edit_and_exclusion_reach_real_retrieval`
passed with actual MinerU/OpenAI/OpenRouter/Qdrant: synthetic PDF publication,
edited text retrieved from the new current version, then all-disabled content
excluded from retrieval. It owns a disposable PostgreSQL database and a unique
collection; it does not reuse the deleted developer corpus. The final rerun took
63.90 seconds. This does not prove the Windows OS picker/save dialogs or emission
of all 16 documented producer types.

- [MinerU Precision API](https://mineru.net/doc/docs/)
- [Official Python SDK](https://github.com/opendatalab/MinerU-Ecosystem/tree/main/sdk/python)
- [OpenRouter embeddings OpenAPI](https://openrouter.ai/openapi.json)
- [Gemini Embedding 2](https://openrouter.ai/google/gemini-embedding-2)
- [Qdrant per-tenant IDF](https://qdrant.tech/documentation/manage-data/multitenancy/#per-tenant-idf-statistics)
- [Tauri 2.11.2 WebView event bridge](https://docs.rs/crate/tauri/2.11.2/source/src/manager/webview.rs)
