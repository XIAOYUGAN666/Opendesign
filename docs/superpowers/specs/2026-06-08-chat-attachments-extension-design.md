# Chat Attachments Extension Design

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

## Goal

Build the first OpenDesign chat attachment module as a local, modular frontend and backend extension.

The feature learns from assistant-ui and AI Elements composition ideas, but it must not install or import their packages. The attachment module should fit the current React `@langchain/react` `useStream` frontend and LangGraph Agent Server backend without rewriting the chat runtime.

The first version must let image, PDF, and text/Markdown attachments participate in the current model turn. Historical attachments are stored at thread scope and exposed to the agent through attachment tools.

## Current Context

The current chat runtime is already functional:

- `src/features/chat/ChatLayout.tsx` owns `useStream`, thread lifecycle, capability persistence, run cancellation, approval responses, and tool-call grouping.
- `src/features/chat/components/Composer.tsx` owns the textarea, send/stop action, tools menu, and currently disabled plus button.
- `src/features/chat/components/ConversationPane.tsx` renders messages, run events, and tool timelines.
- `backend/app/agent/state.py` defines graph state.
- `backend/app/agent/nodes.py` builds model input and binds selected tools.
- `backend/app/agent/context.py` compacts messages before model calls.
- `backend/app/agent/graph.py` wires the LangGraph agent/tool loop, knowledge branch, task snapshots, and team/background snapshots.

The attachment feature must extend this runtime through a narrow adapter boundary. It should not move ownership of `useStream` out of `ChatLayout`, and it should not store large binary or extracted file content inside LangGraph checkpoints.

## References

- assistant-ui Attachments guide: https://www.assistant-ui.com/docs/guides/attachments
- AI Elements component composition reference: https://elements.ai-sdk.dev/
- LangChain messages and content blocks: https://docs.langchain.com/oss/python/langchain/messages
- LangChain tools: https://docs.langchain.com/oss/python/langchain/tools
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- FastAPI request files: https://fastapi.tiangolo.com/tutorial/request-files/
- FastAPI FileResponse: https://fastapi.tiangolo.com/advanced/custom-response/
- OWASP File Upload Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
- WAI-ARIA modal dialog pattern: https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/

## Confirmed Scope

In scope:

- Attach files from the composer through the plus button, drag and drop, and paste.
- Supported file types:
  - Images: PNG, JPEG, WebP.
  - Documents: PDF.
  - Text: TXT, MD, Markdown.
- Per-message limits:
  - At most 5 attachments.
  - Single file at most 20 MB.
  - Total attachment payload at most 50 MB.
- Thread-scoped persistent attachment storage.
- Local file storage plus SQLite metadata.
- Send-time upload.
- Per-file upload progress, retry, remove, and failure states.
- Backend synchronous storage and conversion during upload.
- Model capability registry for attachment support and per-model budgets.
- Current-turn content-block injection into model input.
- Historical attachment tools:
  - `list_attachments`
  - `read_attachment`
  - `rename_attachment`
  - `delete_attachment`
- Soft delete for individual attachment deletion.
- Physical cleanup when the thread is deleted.
- Lightweight message previews and a central detail dialog.

Out of scope:

- Importing `assistant-ui`, AI Elements, or a new UI component runtime.
- A complete extension manifest/registry platform.
- Cross-thread/global attachment library.
- OCR for scanned PDFs.
- GIF and SVG uploads.
- CSV, JSON, HTML, code, or arbitrary `text/*` uploads.
- Antivirus or malware scanning integration.
- Message-level physical attachment deletion.
- Automatic re-injection of historical attachments every turn.
- Built-in model switching UI in the attachment error state.
- Full PDF/text inline preview inside the message stream.

## Architecture

The feature should be implemented as a paired Attachment Extension.

Frontend module:

```text
src/features/chat/extensions/attachments/
  AttachmentDraftManager
  AttachmentUploadClient
  AttachmentStrip
  MessageAttachments
  AttachmentDetailDialog
  attachmentTypes
  attachmentValidation
```

Backend module:

```text
backend/app/attachments/
  router.py
  models.py
  store.py
  storage.py
  converters.py
  content_blocks.py
  model_capabilities.py
  tools.py
```

`ChatLayout` should integrate the extension through a narrow surface:

- draft attachment state
- upload actions
- submitted `pending_attachments`
- rendered message attachment metadata
- thread cleanup after thread deletion

The backend LangGraph agent should integrate through an attachment adapter:

- `AgentState` adds lightweight attachment fields.
- The model-input path converts the latest human message plus pending attachment refs into LangChain content blocks.
- Attachment tools are registered in the existing Tool Registry path.

## Data Model

SQLite metadata should be the source of truth for thread attachment records.

Attachment fields:

- `attachment_id`
- `thread_id`
- `message_id`
- `original_name`
- `display_name`
- `kind`: `image`, `pdf`, or `text`
- `mime_type`
- `size_bytes`
- `sha256`
- `status`: `uploading`, `stored`, `processing`, `ready`, `rejected`, `error`, or `deleted`
- `storage_path`
- `thumbnail_path`
- `page_count`
- `char_count`
- `extracted_text_path`
- `model_input_mode`
- `error_message`
- `created_at`
- `updated_at`
- `deleted_at`

Binary storage:

```text
.langgraph_api/attachments/{thread_id}/{attachment_id}/original
.langgraph_api/attachments/{thread_id}/{attachment_id}/thumbnail
.langgraph_api/attachments/{thread_id}/{attachment_id}/extracted.txt
```

The user-provided filename is never used as a filesystem path. It is stored only as metadata.

LangGraph state fields:

```python
pending_attachments: list[dict]
pending_attachment_reads: list[dict]
message_attachments: list[dict]
thread_attachments_snapshot: list[dict]
```

These fields store only lightweight refs and render metadata. They must not contain base64 payloads, original file bytes, full PDF text, or large extracted content.

## Upload And Submit Flow

When a user sends a message with attachments:

1. Frontend validates local draft attachments.
2. If there is no active `thread_id`, frontend explicitly creates one with the LangGraph client.
3. Frontend uploads each attachment to `POST /api/threads/{thread_id}/attachments`.
4. Upload uses XHR so each attachment card can show progress.
5. Backend synchronously stores and converts the file.
6. Backend returns final `ready`, `rejected`, or `error`.
7. If any attachment is not `ready`, frontend blocks send until the user removes or retries it.
8. Frontend calls `stream.submit(...)` with:

```ts
{
  messages: [{ type: "human", content: draftText }],
  pending_attachments: [
    { attachment_id, name, mime_type, size, kind, status: "ready" }
  ],
  ...capabilities
}
```

9. Backend consumes `pending_attachments` for the latest human message and records message-level attachment refs.
10. The model receives a temporary content-block view of the latest user message.
11. `pending_attachments` is cleared or marked consumed so the next run does not inject the same files again.

## Model Input Adapter

The current agent can accept this design because model input is eventually a list of LangChain messages.

Required backend changes:

- Add an attachment adapter before `build_model_input(...)` finalizes the model messages in `backend/app/agent/nodes.py`.
- The adapter takes the latest human message, `pending_attachments`, and tool-requested `pending_attachment_reads`.
- It builds a model-call-only message with content blocks.
- The checkpointed message/state keeps refs and metadata, not binary payloads.
- `backend/app/agent/context.py` must become content-block aware so compaction and size estimation do not stringify image/file blocks as ordinary text.
- `backend/app/runtime/model_factory.py` already extracts text from list content blocks using `text`/`content`; it should continue to ignore non-text blocks for intent and complexity heuristics unless a future model policy needs multimodal-aware scoring.

Content-block strategy:

- Images:
  - Store original and thumbnail.
  - Use original or model-specific converted image block for model input.
- PDF:
  - Extract page count and text with `pypdf`.
  - Do not run OCR.
  - If the model supports native PDF/file blocks, include the original PDF file block.
  - If the selected model does not support PDF attachments, block send and show supported models.
- Text/Markdown:
  - Read as UTF-8.
  - Include as a text content block if within the selected model's configured budget.

Historical content-block reads:

- Current-turn uploads use `pending_attachments`.
- Historical attachment reads use `pending_attachment_reads`.
- `read_attachment` can update `pending_attachment_reads` when the model asks to visually inspect an existing image or re-open a PDF/file attachment.
- The next agent model call consumes `pending_attachment_reads` and injects the corresponding content blocks into the model-call-only view.
- Text/PDF extracted content may also be returned directly as a normal tool result when that is sufficient.
- After a pending historical read has been injected, it is cleared or marked consumed to avoid repeated automatic injection.

Model capability registry:

- Backend owns a registry keyed by model identifier.
- Each model declares support for image, PDF, and text attachments.
- Each model declares budgets such as max file size, max PDF pages, max extracted characters, and whether native PDF/file block is supported.
- Frontend reads capability data and blocks incompatible sends.
- Error UI lists models that support the rejected attachment type, but it does not implement model switching in this version.

## Backend API

Thread attachment endpoints:

- `POST /api/threads/{thread_id}/attachments`
  - multipart upload
  - stores file and metadata
  - synchronously converts
  - returns final metadata and status
- `GET /api/threads/{thread_id}/attachments`
  - lists non-deleted attachments by default
- `GET /api/threads/{thread_id}/attachments/{attachment_id}`
  - returns metadata
- `GET /api/threads/{thread_id}/attachments/{attachment_id}/content`
  - returns extracted text or preview content when available
- `GET /api/threads/{thread_id}/attachments/{attachment_id}/download`
  - returns original file through `FileResponse`
- `GET /api/threads/{thread_id}/attachments/{attachment_id}/thumbnail`
  - returns thumbnail when available
- `PATCH /api/threads/{thread_id}/attachments/{attachment_id}`
  - renames display name
- `DELETE /api/threads/{thread_id}/attachments/{attachment_id}`
  - soft deletes the attachment
- `DELETE /api/threads/{thread_id}/attachments`
  - physically removes thread attachment files and metadata during thread cleanup
- `GET /api/models/attachment-capabilities`
  - returns model attachment capabilities and supported-model lists

All endpoints must re-check thread ID and attachment ID ownership. No endpoint may return files outside the attachment storage root.

## Attachment Tools

The agent should receive attachment tools through the existing runtime tool registry.

Tools:

- `list_attachments`
  - lists current thread attachments and metadata
- `read_attachment`
  - reads extracted text for PDF/text attachments by page or range where possible
  - for image attachments, requests model-call content-block injection through `pending_attachment_reads` when the selected model supports image attachments
  - for PDF/file attachments, either returns extracted text directly or requests content-block injection when native file/PDF input is supported and needed
- `rename_attachment`
  - updates `display_name`
  - no user confirmation required
- `delete_attachment`
  - soft deletes the attachment
  - no user confirmation required
  - returns a `Command(update=...)` or equivalent state update to refresh attachment snapshots

Historical attachments are not automatically injected into model context. The model must call tools when it needs old attachments.

## Frontend UX

Composer:

- The plus button opens the file picker.
- Drag and drop onto the composer adds files.
- Paste adds files from the clipboard.
- All entry paths use the same validation queue.
- Attachment cards render above the textarea inside the composer box.
- Draft cards show type icon/thumbnail, filename, size, status, progress, remove, and retry.
- Send is blocked while any attachment is uploading, rejected, errored, or incompatible.

Message preview:

- Sent user messages show lightweight attachment previews.
- Images show thumbnails.
- PDF/text attachments show file cards with size, page count or character count, and status.
- Deleted attachments show a clear deleted/unavailable state.

Detail dialog:

- Central modal dialog.
- Supports preview, download, and copy extracted text.
- Uses accessible modal behavior: focus moves into the dialog, Escape closes it, close button is keyboard reachable, and focus returns to the triggering attachment card.
- Clipboard and download failures are visible to the user.

## File Validation And Security

Frontend validation improves UX but is not trusted.

Backend validation is authoritative:

- Enforce attachment count, single file size, total size, allowed extensions, allowed MIME types, and file signatures.
- Store files under randomized attachment IDs.
- Never execute, import, or serve user files from executable paths.
- Serve downloads and thumbnails only through controlled endpoints.
- Do not support SVG, HTML, arbitrary text files, archives, or executable formats in this version.
- Do not integrate antivirus in this version.

Allowed types:

- `image/png`
- `image/jpeg`
- `image/webp`
- `application/pdf`
- `text/plain`
- `text/markdown`

## Error Handling

Frontend errors:

- Too many files.
- Single file too large.
- Total upload too large.
- Unsupported type.
- Model does not support the attachment type.
- Upload failed.
- Conversion failed.
- Attachment rejected by model budget.
- Clipboard copy failed.
- Download failed.

Backend statuses:

- `stored`: binary stored before conversion
- `processing`: conversion in progress inside upload request
- `ready`: usable by the model and UI
- `rejected`: valid upload transport, but not acceptable for model use
- `error`: unexpected storage or conversion failure
- `deleted`: soft deleted

For the first version the upload endpoint returns final `ready`, `rejected`, or `error`; `stored` and `processing` can still appear in internal metadata or future async flows.

## Testing Plan

Frontend tests:

- File picker adds valid files.
- Drag and drop adds valid files.
- Paste adds valid files.
- Unsupported file types are rejected.
- Quantity, single-size, and total-size limits are enforced.
- Per-file progress is rendered.
- Failed uploads can be retried or removed.
- Send is blocked when any attachment is not ready.
- Successful submit sends `pending_attachments`.
- New thread with attachments explicitly creates a thread before upload.
- Sent messages render lightweight previews.
- Detail dialog opens, closes, restores focus, downloads, and copies extracted text.
- Model incompatibility error lists supported models.

Backend tests:

- Multipart upload stores metadata and files.
- Illegal extension, MIME, signature, and size are rejected.
- PNG/JPEG/WebP thumbnails are generated.
- PDF page count and text are extracted.
- Scanned/no-text PDFs produce a clear rejected or error state.
- TXT/MD/Markdown are decoded as UTF-8 and budget checked.
- Download, thumbnail, metadata, list, rename, and soft-delete endpoints work.
- Thread cleanup removes physical files.
- Paths cannot escape the attachment storage root.

Agent tests:

- `pending_attachments` is converted into model-call content blocks.
- `pending_attachments` is consumed after model input is built.
- Checkpoint state does not store binary, base64, or large extracted text.
- Unsupported model/attachment combinations are blocked before model invocation.
- `list_attachments`, `read_attachment`, `rename_attachment`, and `delete_attachment` work through the existing ToolNode path.
- Context compaction handles content-block messages without stringifying image/file payloads as ordinary text.
- Existing no-attachment chat, tool calls, Dlubal RAG, approvals, task snapshots, and thread switching still work.

Manual verification:

- Start the frontend and LangGraph server.
- Upload one image, one PDF, and one Markdown file.
- Send a message and confirm the model receives attachment content.
- Switch thread and confirm previews persist.
- Use an agent prompt that asks it to list and read a historical attachment.
- Delete a thread and confirm attachment files are cleaned up.

## Acceptance Criteria

- Attachments are a modular frontend/backend extension, not a third-party UI package.
- The composer supports plus, drag/drop, and paste.
- Images, PDFs, and TXT/MD/Markdown files can be uploaded within confirmed limits.
- Upload progress, retry, remove, and failure states are visible per file.
- The first model turn receives current attachments through a backend model-input adapter.
- Historical attachments persist at thread scope and can be read or managed through tools.
- LangGraph checkpoint state remains lightweight.
- Unsupported models or attachment types are blocked before send and show supported models.
- Sent message previews are lightweight.
- The central detail dialog supports preview, download, and copy extracted text.
- Backend storage validates files securely and keeps binary content out of checkpoints.
- Existing chat runtime behavior remains intact.
