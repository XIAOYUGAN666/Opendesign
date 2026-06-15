# Knowledge Rebuild Design

Date: 2026-06-15
Status: Approved for planning
Owner: OpenDesign

## Context

The existing knowledge module and admin page are Dlubal-specific and centered around manually entered paths, URL lists, source scanning, and a simple Chroma index rebuild. The next version should remove the old knowledge implementation and rebuild the feature around a first-class RAG knowledge base.

The design follows two reference lines:

- LangChain provides the implementation building blocks: document loaders, text splitters, embeddings, vector stores, retrievers, Hybrid RAG, and Deep Agents subagents.
- RAGFlow provides the product pattern: files as manageable knowledge sources, parsing jobs, chunk inspection, retrieval testing, configuration, logs, and grounded citations.

RAGFlow packages and services will not be imported. We only borrow the workflow and product ideas.

## Goals

- Replace the old knowledge code under `backend/app/modules/knowledge` with a new first-phase main knowledge base.
- Replace the old admin knowledge page logic with a RAGFlow-style single knowledge-base workbench.
- Support three source types in phase one: files, local directories, and URLs.
- Support PDF, URL, TXT, MD, and DOCX ingestion. OCR and scanned images are not implemented in phase one, but the interfaces should allow adding them later.
- Build a hybrid retrieval foundation using SQLite metadata, SQLite FTS5 keyword search, and Chroma vector search.
- Provide a dedicated Knowledge Subagent for agent-side retrieval and citation-grounded answers.
- Keep boundaries clear enough to migrate later to Postgres/pgvector or Elasticsearch/Infinity without rewriting the product layer.

## Non-Goals

- No full RAGFlow clone.
- No multi-dataset platform, team permissions, sharing, or dataset-to-file linking.
- No built-in notes feature.
- No full website crawler or recursive site indexing.
- No OCR, table recognition, layout model, knowledge graph, RAPTOR, cross-language retrieval, or rerank model in phase one.
- No dependency on RAGFlow packages.

## User-Facing Workbench

The admin knowledge page becomes a single main knowledge-base workbench inspired by RAGFlow.

Recommended frontend structure:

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

The primary source tabs are:

- `文件`: file upload and selected-file ingestion.
- `目录`: local directory binding and scanning.
- `网址`: URL ingestion through a dedicated dialog.

The workbench also includes:

- File/source list with status, size, updated time, enabled state, parse progress, and actions.
- Chunk preview drawer for parsed sources.
- Retrieval test panel with query input and retrieval settings.
- Configuration panel for chunk and retrieval defaults.
- Logs panel for parse/index task history.

The previous admin workflow based on manual path/URL text input and source scanning is removed as the main flow.

## Source Management

### Files

Files can be added in two ways:

- Drag-and-drop onto the file panel.
- Click `+ 添加文件` to open a native file picker.

The frontend runs inside the Tauri desktop shell, so native file selection can use Tauri v2 dialog capabilities. Native file selection returns local paths that the backend can copy into the controlled knowledge storage directory. Drag-and-drop uploads use multipart form data. Both paths record metadata in SQLite.

Supported first-phase file extensions:

- `.pdf`
- `.txt`
- `.md`
- `.docx`

HTML, PPTX, XLSX, EPUB, images, and scanned documents are not first-phase requirements.

### Directories

Clicking `+ 添加目录` opens a native directory picker. The backend records the selected directory as a source root and scans supported files inside it. The directory itself is a tracked source, and each discovered supported file becomes a document record.

Directory ingestion should support:

- Manual scan.
- Optional parse-on-create behavior.
- Re-scan with changed-file detection using file size, modified time, and content hash.

### URLs

Clicking `+ 添加网址` opens a dedicated URL dialog. The dialog accepts one URL per line. Each URL becomes a source record.

URL ingestion should:

- Fetch the page content.
- Extract readable text.
- Store source URL and fetch metadata.
- Parse into a LangChain `Document`.

Recursive website crawling is not included. The old mixed textarea for local paths and URLs is removed.

## Ingestion Flow

All sources follow the same normalized pipeline:

```text
source -> parser adapter -> LangChain Document -> splitter -> chunks -> FTS5 + Chroma
```

Parser adapters are source/file-type specific:

```text
backend/app/modules/knowledge/ingestion/parsers/
  pdf.py
  text.py
  markdown.py
  docx.py
  url.py
```

Each parser outputs normalized documents with metadata:

- `source_id`
- `document_id`
- `source_type`
- `source_uri`
- `file_name`
- `page` when available
- `title` when available
- `created_at`
- `content_hash`

The splitter starts with a general configurable text splitter:

- `chunk_size`
- `chunk_overlap`
- `add_start_index`

RAGFlow-style parent-child chunking is not implemented in phase one, but chunk models should allow `parent_chunk_id` later.

## Storage and Indexing

First-phase index backend:

```text
SQLite metadata + SQLite FTS5 + Chroma
```

SQLite stores:

- sources
- documents
- chunks
- parse jobs
- index jobs
- configuration
- logs

SQLite FTS5 stores keyword-searchable chunk text.

Chroma stores semantic vector embeddings for chunks.

The indexing layer exposes an adapter-style boundary:

```text
backend/app/modules/knowledge/indexing/
  fts.py
  vector.py
  hybrid.py
```

This keeps future migration possible:

- Postgres + pgvector + full-text search
- Elasticsearch/OpenSearch/Infinity style document engine

## Retrieval Test

The retrieval test panel mirrors the useful part of RAGFlow without copying its full platform.

Inputs:

- query
- similarity threshold
- vector similarity weight
- top K / top N
- source filters

Output:

- matched chunks
- source name
- page or URL
- keyword score
- vector score
- combined score
- highlighted text when cheap to support

Phase-one scoring:

```text
combined_score = keyword_score * (1 - vector_weight) + vector_score * vector_weight
```

Default values should align with the RAGFlow-style baseline:

- similarity threshold: `0.2`
- vector similarity weight: `0.3`
- keyword weight: `0.7`

Rerank model support is not included in phase one.

## Agent Retrieval

Knowledge answering is handled by a dedicated Knowledge Subagent rather than direct answer composition in the main agent.

Agent flow:

```text
user question
-> main agent decides whether knowledge is needed
-> Knowledge Subagent
-> query enhancement
-> hybrid retrieval
-> evidence check
-> answer with citations
-> structured result returned to main agent
```

Structured subagent result:

```text
answer
citations
chunks
confidence
missing_info
```

The main agent should avoid rewriting the knowledge answer when citations are present. It should forward or lightly frame the subagent result so citations remain aligned with the answer.

## Backend Directory Structure

The old files under `backend/app/modules/knowledge` are deleted and replaced with:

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

Module responsibilities:

- `api`: FastAPI admin and retrieval-test routes.
- `storage`: raw file persistence and SQLite repository access.
- `ingestion`: parse jobs, parser adapters, document normalization, splitting.
- `indexing`: FTS5, Chroma, and hybrid score coordination.
- `retrieval`: query search, evidence packaging, citations, confidence.
- `agent`: Knowledge Subagent, tool definitions, prompts.

## API Shape

First-phase admin APIs:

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

The API can be adjusted during implementation, but the product capabilities above are the contract.

## Tauri Desktop Integration

The frontend should use Tauri native dialogs for file and directory selection.

Required additions during implementation:

- Add Tauri dialog plugin.
- Add required Tauri permissions.
- Use file picker for files and directory picker for directories.

For drag-and-drop uploads, browser file APIs can still be used and sent as multipart form data. For native file and directory picker selections, the backend should receive selected paths from the desktop shell, copy supported files into controlled storage when needed, and scan directory contents on the backend side.

## Error Handling

Every source and job must expose a user-readable status:

- `pending`
- `uploading`
- `uploaded`
- `parsing`
- `indexed`
- `failed`
- `disabled`

Errors should be stored with:

- short message
- technical detail
- timestamp
- affected source/job id

The UI should surface failed rows and keep the rest of the knowledge base usable.

## Testing Strategy

Backend unit tests:

- parser adapters for PDF, TXT, MD, DOCX, URL
- chunk generation and metadata preservation
- SQLite repository and FTS5 search
- Chroma adapter mocked where needed
- hybrid score calculation
- retrieval result citation formatting

Backend API tests:

- file upload
- directory registration
- URL creation
- parse job creation
- chunk listing
- retrieval test response
- config read/write

Frontend tests:

- source tabs render and switch correctly
- file, directory, URL add flows call the expected API
- URL dialog validates one-URL-per-line input
- retrieval test displays chunk results
- config controls preserve values

Agent tests:

- Knowledge Subagent returns structured result
- no-hit cases return `missing_info`
- citation-bearing answers preserve source references

## Rollout

Implementation should proceed in thin vertical slices:

1. Storage schema and source APIs.
2. File/URL ingestion for TXT/MD/PDF with simple parsing.
3. FTS5 and Chroma indexing.
4. Retrieval test API and UI panel.
5. Knowledge Subagent integration.
6. Directory source and DOCX support.
7. UI polish, logs, and config persistence.

## References

- LangChain RAG: https://docs.langchain.com/oss/python/langchain/rag
- LangChain Hybrid RAG: https://docs.langchain.com/oss/python/langchain/retrieval#hybrid-rag
- LangChain retrieval building blocks: https://docs.langchain.com/oss/python/langchain/retrieval#building-blocks
- Deep Agents subagents: https://docs.langchain.com/oss/python/deepagents/subagents
- RAGFlow Files: https://ragflow.io/docs/manage_files
- RAGFlow Configure dataset: https://ragflow.io/docs/configure_knowledge_base
- RAGFlow Retrieval Test: https://ragflow.io/docs/run_retrieval_test
- Tauri Dialog plugin: https://v2.tauri.app/plugin/dialog/
- FastAPI file uploads: https://fastapi.tiangolo.com/tutorial/request-files/
