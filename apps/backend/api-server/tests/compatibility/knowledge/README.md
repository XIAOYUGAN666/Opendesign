# Knowledge compatibility gates

Status (2026-09-12): **Task 2 partial / NO-GO for production ingestion**.
The independent lock and candidate policy are preparatory artifacts. No ingestion
route, worker, archive expansion policy or provider contract is production-enabled.

## Offline checks

Run from `apps/backend/api-server`:

```powershell
uv run --frozen pytest tests/unit/modules/knowledge tests/compatibility/knowledge -q -ra
uv lock --check
```

The four live modules skip before importing any provider when their flags are absent.
The remaining tests check this isolation, installed SDK interfaces and synthetic PDF
generation. They do not call providers, download models or write to Qdrant. Existing
default `testpaths` is unchanged.

## Opt-in checks

Set `MINERU_TOKEN`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY` in the api-server test process.
The probes deliberately do not discover/import secrets from other projects or `.env`.
For this Task 2 checkpoint, the user-supplied credentials are stored only in the
Git-ignored api-server `.env.knowledge-compatibility`. The production `.env` cannot
accept these keys until Task 3 declares typed Settings fields (`extra="forbid"`).
Explicitly load the private test file with `uv run --env-file .env.knowledge-compatibility`;
never copy its values into this README, `.env.example`, or another runtime.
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

Vendor exceptions and response bodies are suppressed at the reporting boundary.
Marked live-test captured stdout/stderr/log sections are removed from terminal and
JUnit reports; a subprocess regression checks this using a synthetic failure.
Do not use `-s`, live logging, `--showlocals`, or third-party report plugins: those
can bypass the tested reporting boundary. Warnings inside a probe are suppressed.
JUnit properties contain numeric measurements, status codes and cosine scores only;
never capture locals, debug HTTP bodies, tokens, vectors or presigned ZIP URLs.
Synthetic input and extracted files belong to pytest temporary directories. Do not
commit private test output or proprietary documents.

## Evidence and outstanding work

- On 2026-09-12, the default api-server suite passed **141 tests / 33 skipped**.
  Skips include four gated provider modules, 27 PostgreSQL integration tests without
  `API_SERVER_TEST_ADMIN_URL`, and two unsupported filesystem fixtures. No cloud
  contract is inferred from these offline results.
- FastEmbed 0.8.0 `Qdrant/bm25` downloaded and generated a real sparse vector:
  **1 live test passed**. An earlier model download disconnected; the retry passed
  without changing TLS verification, model, library version or network configuration.
- Qdrant 1.19.1 in a task-owned disposable loopback container passed **2 live tests**:
  named/partial vectors, indexes, tenant-scoped IDF, idempotent writes, scoped reads
  and deletion, plus two parallel batches of 64 multimodal points with 65,536-byte
  synthetic payload leaves. This is a tested envelope, not a measured maximum or
  acceptance of the operator's production configuration. Both test collections were
  deleted by their fixtures; the task-owned container was removed after verification.
- After the user provided private credentials, **2 live embedding tests passed**:
  OpenAI `text-embedding-3-small` returned 1536 dimensions; OpenRouter ordinary
  `google/gemini-embedding-2` returned 768 finite values for text/image/mixed inputs.
  The former `:batch` returned HTTP 404 even for a minimal text input, with and
  without `require_parameters`. It is absent from `/embeddings/models` despite a
  catalog endpoint entry. The user explicitly approved the ordinary model; this
  changes the model/billing contract, not the dimension or ownership boundary.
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
- Real format probes passed: **PDF (1), PNG/JPG/JPEG/JP2/WebP/GIF/BMP (7),
  DOCX/PPTX/XLSX (3), HTML/HTM (2)**. Every ZIP member is retained byte-for-byte after
  bounded path/size validation. Non-HTML requires nonempty Markdown and content-list
  JSON; official HTML requires `full.md + main.html`, without fabricated PDF blocks.
  The PDF fixture now has visible body paragraphs, a table and calculation text;
  it was rendered and visually inspected. Its earlier single-line predecessor
  produced empty output and is not counted as successful parsing.
- The 200-page archive measured 206 entries, a largest entry of 5,165,171 bytes,
  13,332,901 expanded bytes, depth 2, maximum compression ratio 93.425, and 1,800
  content blocks. These observations do not freeze the safety policy before the
  richer image/chart/formula/unknown-shape matrix passes.
- DOCX/PPTX/XLSX are generated with pinned dev-only official file libraries and
  checked for expected content and absence of external package relationships.
  Genuine legacy DOC/PPT/XLS fixtures remain pending in the manifest. Word generated
  a task-private DOC, but its application-added personal metadata has not yet been
  sanitized/reviewed, so it was not uploaded or copied into repository fixtures.
  The task-owned Word window was closed. Conditional `.htm/.xls/.xlsx` stay closed
  in candidate policy until the full fixture/coverage decision is recorded.
- Rich VLM image/chart/table/formula/code/header/footer output, a controlled public
  HTTPS page, the rate-limited 200-file acceptance boundary, OpenRouter failure lifecycle/ranking dataset,
  and Qdrant point/request ceilings remain outstanding. The present probes are not
  the whole release matrix; a green subset must not be reported as Task 2 complete.
- OpenRouter uses its official embeddings `input: [{content: [...]}]` schema for
  separate text/image/mixed inputs and verifies the synchronous response. It records
  pairwise cosine observations, not retrieval-quality acceptance or an asynchronous
  Google Batch API lifecycle. No model fallback is implemented.
- Qdrant's tenant payload index does not automatically scope sparse IDF. The probe
  sends both the retrieval filter and `SearchParams.idf.corpus` and checks an expected
  single-tenant IDF score. Raw vectors are generated locally for this database probe.
- ZIP expansion limits are deliberately **not frozen**: they require observed real
  ZIP counts/sizes/ratios and the formulas in Task 2.
- Native drag/drop is NO-GO from locked Tauri 2.11.2 source: Enter/Drop paths are
  emitted to the WebView. The main window explicitly disables that handler and the
  Spec uses picker + URL. Configuration tests do not replace a real Windows smoke.

## Official references

- [MinerU Precision API](https://mineru.net/doc/docs/)
- [Official Python SDK](https://github.com/opendatalab/MinerU-Ecosystem/tree/main/sdk/python)
- [OpenRouter embeddings OpenAPI](https://openrouter.ai/openapi.json)
- [Gemini Embedding 2](https://openrouter.ai/google/gemini-embedding-2)
- [Qdrant per-tenant IDF](https://qdrant.tech/documentation/manage-data/multitenancy/#per-tenant-idf-statistics)
- [Tauri 2.11.2 WebView event bridge](https://docs.rs/crate/tauri/2.11.2/source/src/manager/webview.rs)
