# Chat Attachments Extension Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 OpenDesign Chat 增加模块化附件扩展：支持图片、PDF、TXT/MD 上传，当前轮进入模型输入，历史附件通过工具读取和管理。

**Architecture:** 前端在 `src/features/chat/extensions/attachments/` 实现 draft、上传、预览和详情弹层；后端在 `backend/app/attachments/` 实现存储、转换、API、模型 content-block adapter 和工具。LangGraph checkpoint 只保存轻量附件引用，二进制和抽取文本放 `.langgraph_api/attachments` 与 SQLite metadata。

**Tech Stack:** React 18, TypeScript, `@langchain/react`, Vitest, Testing Library, FastAPI, SQLite, LangGraph, LangChain content blocks, `pypdf`, `Pillow`, `python-multipart`。

---

## 文件结构

新增后端文件：

- `backend/app/attachments/__init__.py`：附件包入口。
- `backend/app/attachments/models.py`：附件 dataclass、状态、kind、API schema 转换。
- `backend/app/attachments/store.py`：SQLite metadata store。
- `backend/app/attachments/storage.py`：安全路径、文件写入、下载路径、线程清理。
- `backend/app/attachments/validation.py`：后端允许列表、大小、MIME、签名校验。
- `backend/app/attachments/converters.py`：图片缩略图、PDF 文本抽取、文本读取。
- `backend/app/attachments/model_capabilities.py`：模型附件能力 registry。
- `backend/app/attachments/content_blocks.py`：`pending_attachments` / `pending_attachment_reads` 到模型 content blocks 的 adapter。
- `backend/app/attachments/tools.py`：`list_attachments`、`read_attachment`、`rename_attachment`、`delete_attachment`。
- `backend/app/api/routers/attachments.py`：线程附件 API。

修改后端文件：

- `backend/requirements.txt`：加入 `Pillow` 和 `python-multipart`。
- `backend/app/runtime/config.py`：加入附件 db/storage 路径。
- `backend/app/api/app.py`：挂载附件 router。
- `backend/app/api/deps.py`：增加 attachment store/storage factory。
- `backend/app/api/schemas.py`：增加附件 API schemas。
- `backend/app/agent/state.py`：加入附件 state 字段。
- `backend/app/agent/nodes.py`：模型调用前应用附件 content-block adapter。
- `backend/app/agent/context.py`：content-block-aware size/compaction。
- `backend/app/agent/tools/registry.py`：注册附件工具。
- `backend/app/runtime/model_factory.py`：保持非文本 block 不参与普通文本复杂度统计。

新增后端测试：

- `backend/tests/test_attachments_store.py`
- `backend/tests/test_attachments_converters.py`
- `backend/tests/test_attachments_api.py`
- `backend/tests/test_attachments_tools.py`
- `backend/tests/test_attachments_agent_adapter.py`

新增前端文件：

- `src/features/chat/extensions/attachments/types.ts`
- `src/features/chat/extensions/attachments/validation.ts`
- `src/features/chat/extensions/attachments/api.ts`
- `src/features/chat/extensions/attachments/useAttachmentDrafts.ts`
- `src/features/chat/extensions/attachments/AttachmentStrip.tsx`
- `src/features/chat/extensions/attachments/MessageAttachments.tsx`
- `src/features/chat/extensions/attachments/AttachmentDetailDialog.tsx`
- `src/features/chat/extensions/attachments/attachments.css`

修改前端文件：

- `src/features/chat/types.ts`：扩展 `AgentState` 和消息附件类型。
- `src/features/chat/ChatLayout.tsx`：接入 draft、发送前上传、显式创建 thread、删除线程后清理附件。
- `src/features/chat/components/Composer.tsx`：启用 plus、拖拽、粘贴、附件条。
- `src/features/chat/components/ConversationPane.tsx`：用户消息渲染附件轻量预览。
- `src/features/chat/components/composer.css` 或导入 `attachments.css`：附件 UI 样式。
- `src/features/chat/lib/messages.ts`：从 message/state 投影附件 metadata。
- `src/test/chat-harness.tsx`：mock attachment API、thread create、XHR。

新增前端测试：

- `src/test/chat-attachments-validation.test.ts`
- `src/test/chat-attachments-upload.test.tsx`
- `src/test/chat-attachments-preview.test.tsx`
- 在 `src/test/chat-layout.test.tsx` 增加 submit/thread delete 回归测试。

---

### Task 1: 依赖、配置和基础 wiring

**Files:**

- Modify: `backend/requirements.txt`
- Modify: `backend/app/runtime/config.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/api/app.py`
- Create: `backend/app/attachments/__init__.py`
- Test: `backend/tests/test_runtime_config.py`
- Test: `backend/tests/test_admin_api.py`

- [ ] **Step 1: 写失败测试，锁定附件路径配置**

在 `backend/tests/test_runtime_config.py` 增加：

```python
def test_runtime_config_exposes_attachment_paths(monkeypatch, tmp_path):
    from app.runtime import config as runtime_config

    db_path = tmp_path / "attachments.sqlite"
    storage_root = tmp_path / "attachment-files"
    monkeypatch.setenv("OPENDESIGN_ATTACHMENT_DB", str(db_path))
    monkeypatch.setenv("OPENDESIGN_ATTACHMENT_STORAGE_ROOT", str(storage_root))

    settings = runtime_config.load_settings()

    assert settings.attachment_db_path == db_path
    assert settings.attachment_storage_root == storage_root
```

在 `backend/tests/test_admin_api.py` 增加 router 挂载 smoke：

```python
def test_attachment_router_is_mounted():
    routes = {route.path for route in app.routes}

    assert "/api/threads/{thread_id}/attachments" in routes
    assert "/api/models/attachment-capabilities" in routes
```

- [ ] **Step 2: 运行后端聚焦测试，确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_runtime_config.py::test_runtime_config_exposes_attachment_paths backend/tests/test_admin_api.py::test_attachment_router_is_mounted -q
```

Expected: FAIL，原因是 `AppSettings` 没有 `attachment_db_path` / `attachment_storage_root`，附件 router 未挂载。

- [ ] **Step 3: 增加依赖**

修改 `backend/requirements.txt`，加入：

```text
Pillow>=10.0.0
python-multipart>=0.0.9
```

- [ ] **Step 4: 增加 settings 字段**

在 `backend/app/runtime/config.py` 的 `AppSettings` dataclass 增加：

```python
    attachment_db_path: Path
    attachment_storage_root: Path
```

在 `load_settings()` 中 `team_db_path` 后加入：

```python
    attachment_db_path = Path(
        os.getenv(
            "OPENDESIGN_ATTACHMENT_DB",
            str(repo_dir / ".langgraph_api" / "opendesign-attachments.sqlite"),
        )
    )
    attachment_storage_root = Path(
        os.getenv(
            "OPENDESIGN_ATTACHMENT_STORAGE_ROOT",
            str(repo_dir / ".langgraph_api" / "attachments"),
        )
    )
```

在 `return AppSettings(...)` 中加入：

```python
        attachment_db_path=attachment_db_path,
        attachment_storage_root=attachment_storage_root,
```

- [ ] **Step 5: 创建空附件包和临时 router**

创建 `backend/app/attachments/__init__.py`：

```python
"""Thread-scoped chat attachment extension."""
```

创建 `backend/app/api/routers/attachments.py`：

```python
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/api/models/attachment-capabilities")
async def get_attachment_capabilities():
    return {"models": []}


@router.get("/api/threads/{thread_id}/attachments")
async def list_thread_attachments(thread_id: str):
    return {"thread_id": thread_id, "items": []}
```

修改 `backend/app/api/app.py`，在 imports 中加入 `attachments`，并挂载：

```python
app.include_router(attachments.router)
```

- [ ] **Step 6: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_runtime_config.py::test_runtime_config_exposes_attachment_paths backend/tests/test_admin_api.py::test_attachment_router_is_mounted -q
```

Expected: PASS。

- [ ] **Step 7: 提交**

```powershell
git add backend/requirements.txt backend/app/runtime/config.py backend/app/api/app.py backend/app/api/routers/attachments.py backend/app/attachments/__init__.py backend/tests/test_runtime_config.py backend/tests/test_admin_api.py
git commit -m "feat: add attachment runtime wiring"
```

---

### Task 2: SQLite metadata store 和安全文件 storage

**Files:**

- Create: `backend/app/attachments/models.py`
- Create: `backend/app/attachments/store.py`
- Create: `backend/app/attachments/storage.py`
- Modify: `backend/app/api/deps.py`
- Test: `backend/tests/test_attachments_store.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_attachments_store.py`：

```python
from pathlib import Path

import pytest

from app.attachments.models import AttachmentRecord
from app.attachments.storage import AttachmentStorage
from app.attachments.store import AttachmentStore


def test_attachment_store_creates_lists_renames_and_soft_deletes(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    record = AttachmentRecord(
        attachment_id="att_1",
        thread_id="thread-a",
        message_id=None,
        original_name="方案.pdf",
        display_name="方案.pdf",
        kind="pdf",
        mime_type="application/pdf",
        size_bytes=18,
        sha256="abc123",
        status="ready",
        storage_path="thread-a/att_1/original",
        thumbnail_path=None,
        extracted_text_path="thread-a/att_1/extracted.txt",
        page_count=2,
        char_count=120,
        model_input_mode="pdf_file",
        error_message=None,
        created_at="2026-06-08T00:00:00+00:00",
        updated_at="2026-06-08T00:00:00+00:00",
        deleted_at=None,
    )

    store.upsert(record)
    assert [item.attachment_id for item in store.list_thread("thread-a")] == ["att_1"]

    renamed = store.rename("thread-a", "att_1", "结构方案.pdf")
    assert renamed.display_name == "结构方案.pdf"

    deleted = store.soft_delete("thread-a", "att_1")
    assert deleted.status == "deleted"
    assert store.list_thread("thread-a") == []
    assert store.list_thread("thread-a", include_deleted=True)[0].status == "deleted"


def test_attachment_storage_resolves_only_inside_root(tmp_path: Path):
    storage = AttachmentStorage(tmp_path / "files")
    path = storage.attachment_dir("thread-a", "att_1")

    assert path == tmp_path / "files" / "thread-a" / "att_1"

    with pytest.raises(ValueError):
        storage.safe_relative_path("../escape")
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_store.py -q
```

Expected: FAIL，模块不存在。

- [ ] **Step 3: 创建 models**

创建 `backend/app/attachments/models.py`：

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AttachmentKind = Literal["image", "pdf", "text"]
AttachmentStatus = Literal["uploading", "stored", "processing", "ready", "rejected", "error", "deleted"]


@dataclass(frozen=True, slots=True)
class AttachmentRecord:
    attachment_id: str
    thread_id: str
    message_id: str | None
    original_name: str
    display_name: str
    kind: AttachmentKind
    mime_type: str
    size_bytes: int
    sha256: str
    status: AttachmentStatus
    storage_path: str
    thumbnail_path: str | None
    extracted_text_path: str | None
    page_count: int | None
    char_count: int | None
    model_input_mode: str | None
    error_message: str | None
    created_at: str
    updated_at: str
    deleted_at: str | None

    def to_dict(self) -> dict:
        return {
            "attachment_id": self.attachment_id,
            "thread_id": self.thread_id,
            "message_id": self.message_id,
            "original_name": self.original_name,
            "display_name": self.display_name,
            "kind": self.kind,
            "mime_type": self.mime_type,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "status": self.status,
            "storage_path": self.storage_path,
            "thumbnail_path": self.thumbnail_path,
            "extracted_text_path": self.extracted_text_path,
            "page_count": self.page_count,
            "char_count": self.char_count,
            "model_input_mode": self.model_input_mode,
            "error_message": self.error_message,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "deleted_at": self.deleted_at,
        }
```

- [ ] **Step 4: 创建 store**

创建 `backend/app/attachments/store.py`，实现表结构和 CRUD。核心结构：

```python
from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from app.attachments.models import AttachmentRecord


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class AttachmentStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        self._setup(conn)
        return conn

    def _setup(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS attachments (
              attachment_id TEXT PRIMARY KEY,
              thread_id TEXT NOT NULL,
              message_id TEXT,
              original_name TEXT NOT NULL,
              display_name TEXT NOT NULL,
              kind TEXT NOT NULL,
              mime_type TEXT NOT NULL,
              size_bytes INTEGER NOT NULL,
              sha256 TEXT NOT NULL,
              status TEXT NOT NULL,
              storage_path TEXT NOT NULL,
              thumbnail_path TEXT,
              extracted_text_path TEXT,
              page_count INTEGER,
              char_count INTEGER,
              model_input_mode TEXT,
              error_message TEXT,
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL,
              deleted_at TEXT
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_attachments_thread_id ON attachments(thread_id)"
        )
        conn.commit()

    def upsert(self, record: AttachmentRecord) -> AttachmentRecord:
        values = record.to_dict()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO attachments (
                  attachment_id, thread_id, message_id, original_name, display_name,
                  kind, mime_type, size_bytes, sha256, status, storage_path,
                  thumbnail_path, extracted_text_path, page_count, char_count,
                  model_input_mode, error_message, created_at, updated_at, deleted_at
                ) VALUES (
                  :attachment_id, :thread_id, :message_id, :original_name, :display_name,
                  :kind, :mime_type, :size_bytes, :sha256, :status, :storage_path,
                  :thumbnail_path, :extracted_text_path, :page_count, :char_count,
                  :model_input_mode, :error_message, :created_at, :updated_at, :deleted_at
                )
                ON CONFLICT(attachment_id) DO UPDATE SET
                  message_id=excluded.message_id,
                  display_name=excluded.display_name,
                  status=excluded.status,
                  thumbnail_path=excluded.thumbnail_path,
                  extracted_text_path=excluded.extracted_text_path,
                  page_count=excluded.page_count,
                  char_count=excluded.char_count,
                  model_input_mode=excluded.model_input_mode,
                  error_message=excluded.error_message,
                  updated_at=excluded.updated_at,
                  deleted_at=excluded.deleted_at
                """,
                values,
            )
            conn.commit()
        return record

    def get(self, thread_id: str, attachment_id: str) -> AttachmentRecord:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM attachments WHERE thread_id = ? AND attachment_id = ?",
                (thread_id, attachment_id),
            ).fetchone()
        if row is None:
            raise KeyError(f"Attachment not found: {attachment_id}")
        return self._row_to_record(row)

    def list_thread(self, thread_id: str, *, include_deleted: bool = False) -> list[AttachmentRecord]:
        query = "SELECT * FROM attachments WHERE thread_id = ?"
        params: tuple[object, ...] = (thread_id,)
        if not include_deleted:
            query += " AND status != ?"
            params = (thread_id, "deleted")
        query += " ORDER BY created_at ASC, attachment_id ASC"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [self._row_to_record(row) for row in rows]

    def rename(self, thread_id: str, attachment_id: str, display_name: str) -> AttachmentRecord:
        clean_name = display_name.strip()
        if not clean_name:
            raise ValueError("display_name must not be empty")
        current = self.get(thread_id, attachment_id)
        updated = replace(current, display_name=clean_name, updated_at=utc_now())
        return self.upsert(updated)

    def soft_delete(self, thread_id: str, attachment_id: str) -> AttachmentRecord:
        current = self.get(thread_id, attachment_id)
        now = utc_now()
        updated = replace(current, status="deleted", updated_at=now, deleted_at=now)
        return self.upsert(updated)

    def delete_thread_records(self, thread_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM attachments WHERE thread_id = ?", (thread_id,))
            conn.commit()

    def _row_to_record(self, row: sqlite3.Row) -> AttachmentRecord:
        return AttachmentRecord(**dict(row))
```

- [ ] **Step 5: 创建 storage**

创建 `backend/app/attachments/storage.py`：

```python
from __future__ import annotations

import shutil
from pathlib import Path


class AttachmentStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def attachment_dir(self, thread_id: str, attachment_id: str) -> Path:
        return self.safe_relative_path(f"{thread_id}/{attachment_id}")

    def safe_relative_path(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise ValueError("Attachment path escapes storage root") from exc
        return candidate

    def write_bytes(self, relative_path: str, data: bytes) -> Path:
        path = self.safe_relative_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def read_bytes(self, relative_path: str) -> bytes:
        return self.safe_relative_path(relative_path).read_bytes()

    def delete_thread(self, thread_id: str) -> None:
        path = self.safe_relative_path(thread_id)
        if path.exists():
            shutil.rmtree(path)
```

- [ ] **Step 6: 增加 deps factory**

修改 `backend/app/api/deps.py`：

```python
from app.attachments.storage import AttachmentStorage
from app.attachments.store import AttachmentStore


def attachment_store() -> AttachmentStore:
    return AttachmentStore(SETTINGS.attachment_db_path)


def attachment_storage() -> AttachmentStorage:
    return AttachmentStorage(SETTINGS.attachment_storage_root)
```

- [ ] **Step 7: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_store.py -q
```

Expected: PASS。

- [ ] **Step 8: 提交**

```powershell
git add backend/app/attachments/models.py backend/app/attachments/store.py backend/app/attachments/storage.py backend/app/api/deps.py backend/tests/test_attachments_store.py
git commit -m "feat: add attachment metadata storage"
```

---

### Task 3: 后端校验、转换和模型能力 registry

**Files:**

- Create: `backend/app/attachments/validation.py`
- Create: `backend/app/attachments/converters.py`
- Create: `backend/app/attachments/model_capabilities.py`
- Test: `backend/tests/test_attachments_converters.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_attachments_converters.py`：

```python
from pathlib import Path

import pytest
from PIL import Image

from app.attachments.converters import convert_image, convert_text
from app.attachments.model_capabilities import AttachmentCapabilityRegistry
from app.attachments.validation import validate_upload


def test_validate_upload_rejects_svg_even_when_mime_claims_image():
    with pytest.raises(ValueError, match="unsupported"):
        validate_upload(
            filename="icon.svg",
            mime_type="image/svg+xml",
            data=b"<svg></svg>",
            current_count=0,
            current_total_bytes=0,
        )


def test_convert_image_generates_thumbnail(tmp_path: Path):
    original = tmp_path / "original.png"
    thumbnail = tmp_path / "thumb.png"
    Image.new("RGB", (320, 160), "red").save(original)

    result = convert_image(original, thumbnail)

    assert result.kind == "image"
    assert result.thumbnail_path == thumbnail
    assert thumbnail.exists()
    with Image.open(thumbnail) as image:
        assert image.width <= 256
        assert image.height <= 256


def test_convert_text_rejects_over_budget(tmp_path: Path):
    text_path = tmp_path / "notes.md"
    text_path.write_text("A" * 20, encoding="utf-8")

    with pytest.raises(ValueError, match="too long"):
        convert_text(text_path, max_chars=10)


def test_model_capability_registry_lists_supported_models():
    registry = AttachmentCapabilityRegistry.from_policy(
        {
            "models": {
                "mock:assistant": {"image": False, "pdf": False, "text": True, "max_text_chars": 1000},
                "openai:gpt-4.1": {"image": True, "pdf": True, "text": True, "max_text_chars": 80000},
            }
        },
        default_model="mock:assistant",
    )

    assert registry.default_model.name == "mock:assistant"
    assert registry.supporting_models("pdf") == ["openai:gpt-4.1"]
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_converters.py -q
```

Expected: FAIL，模块不存在。

- [ ] **Step 3: 创建 validation**

创建 `backend/app/attachments/validation.py`：

```python
from __future__ import annotations

from dataclasses import dataclass

MAX_ATTACHMENTS_PER_MESSAGE = 5
MAX_SINGLE_FILE_BYTES = 20 * 1024 * 1024
MAX_TOTAL_BYTES = 50 * 1024 * 1024

ALLOWED_BY_EXTENSION = {
    ".png": ("image", "image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image", "image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image", "image/jpeg", b"\xff\xd8\xff"),
    ".webp": ("image", "image/webp", b"RIFF"),
    ".pdf": ("pdf", "application/pdf", b"%PDF"),
    ".txt": ("text", "text/plain", None),
    ".md": ("text", "text/markdown", None),
    ".markdown": ("text", "text/markdown", None),
}


@dataclass(frozen=True, slots=True)
class UploadValidationResult:
    kind: str
    normalized_mime_type: str


def validate_upload(
    *,
    filename: str,
    mime_type: str,
    data: bytes,
    current_count: int,
    current_total_bytes: int,
) -> UploadValidationResult:
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_BY_EXTENSION:
        raise ValueError("unsupported attachment type")
    if current_count >= MAX_ATTACHMENTS_PER_MESSAGE:
        raise ValueError("too many attachments")
    if len(data) > MAX_SINGLE_FILE_BYTES:
        raise ValueError("single attachment too large")
    if current_total_bytes + len(data) > MAX_TOTAL_BYTES:
        raise ValueError("attachment total too large")

    kind, expected_mime, signature = ALLOWED_BY_EXTENSION[suffix]
    if mime_type and mime_type != expected_mime:
        raise ValueError("mime type does not match extension")
    if signature is not None and not data.startswith(signature):
        raise ValueError("file signature does not match type")
    return UploadValidationResult(kind=kind, normalized_mime_type=expected_mime)
```

- [ ] **Step 4: 创建 converters**

创建 `backend/app/attachments/converters.py`：

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from pypdf import PdfReader


@dataclass(frozen=True, slots=True)
class ConversionResult:
    kind: str
    thumbnail_path: Path | None = None
    extracted_text_path: Path | None = None
    page_count: int | None = None
    char_count: int | None = None


def convert_image(original_path: Path, thumbnail_path: Path) -> ConversionResult:
    thumbnail_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(original_path) as image:
        image.thumbnail((256, 256))
        image.save(thumbnail_path)
    return ConversionResult(kind="image", thumbnail_path=thumbnail_path)


def convert_text(original_path: Path, *, max_chars: int) -> ConversionResult:
    content = original_path.read_text(encoding="utf-8")
    if len(content) > max_chars:
        raise ValueError("text attachment too long")
    extracted_path = original_path.parent / "extracted.txt"
    extracted_path.write_text(content, encoding="utf-8")
    return ConversionResult(kind="text", extracted_text_path=extracted_path, char_count=len(content))


def convert_pdf(original_path: Path, *, max_pages: int, max_chars: int) -> ConversionResult:
    reader = PdfReader(str(original_path))
    page_count = len(reader.pages)
    if page_count > max_pages:
        raise ValueError("pdf attachment has too many pages")
    parts: list[str] = []
    for index, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if text:
            parts.append(f"[page {index}]\n{text}")
    content = "\n\n".join(parts).strip()
    if not content:
        raise ValueError("pdf attachment has no extractable text")
    if len(content) > max_chars:
        raise ValueError("pdf extracted text too long")
    extracted_path = original_path.parent / "extracted.txt"
    extracted_path.write_text(content, encoding="utf-8")
    return ConversionResult(
        kind="pdf",
        extracted_text_path=extracted_path,
        page_count=page_count,
        char_count=len(content),
    )
```

- [ ] **Step 5: 创建 model capability registry**

创建 `backend/app/attachments/model_capabilities.py`：

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

AttachmentKind = Literal["image", "pdf", "text"]


@dataclass(frozen=True, slots=True)
class ModelAttachmentCapability:
    name: str
    image: bool
    pdf: bool
    text: bool
    max_file_bytes: int = 20 * 1024 * 1024
    max_pdf_pages: int = 20
    max_text_chars: int = 80_000
    native_pdf: bool = False

    def supports(self, kind: AttachmentKind) -> bool:
        return bool(getattr(self, kind))


class AttachmentCapabilityRegistry:
    def __init__(self, models: list[ModelAttachmentCapability], default_model: str) -> None:
        self.models = models
        self._by_name = {model.name: model for model in models}
        self.default_model = self._by_name.get(default_model) or ModelAttachmentCapability(
            name=default_model,
            image=False,
            pdf=False,
            text=True,
        )

    @classmethod
    def from_policy(cls, policy: dict[str, Any], *, default_model: str) -> "AttachmentCapabilityRegistry":
        raw_models = policy.get("models", {})
        models: list[ModelAttachmentCapability] = []
        if isinstance(raw_models, dict):
            for name, raw in raw_models.items():
                data = raw if isinstance(raw, dict) else {}
                models.append(
                    ModelAttachmentCapability(
                        name=str(name),
                        image=bool(data.get("image", False)),
                        pdf=bool(data.get("pdf", False)),
                        text=bool(data.get("text", True)),
                        max_file_bytes=int(data.get("max_file_bytes", 20 * 1024 * 1024)),
                        max_pdf_pages=int(data.get("max_pdf_pages", 20)),
                        max_text_chars=int(data.get("max_text_chars", 80_000)),
                        native_pdf=bool(data.get("native_pdf", False)),
                    )
                )
        if not models:
            models.append(ModelAttachmentCapability(name=default_model, image=False, pdf=False, text=True))
        return cls(models, default_model)

    def for_model(self, model_name: str) -> ModelAttachmentCapability:
        return self._by_name.get(model_name) or self.default_model

    def supporting_models(self, kind: AttachmentKind) -> list[str]:
        return [model.name for model in self.models if model.supports(kind)]

    def to_dict(self) -> dict[str, Any]:
        return {"models": [model.__dict__ for model in self.models]}
```

- [ ] **Step 6: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_converters.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交**

```powershell
git add backend/app/attachments/validation.py backend/app/attachments/converters.py backend/app/attachments/model_capabilities.py backend/tests/test_attachments_converters.py
git commit -m "feat: add attachment validation and conversion"
```

---

### Task 4: 附件 API router

**Files:**

- Modify: `backend/app/api/routers/attachments.py`
- Modify: `backend/app/api/schemas.py`
- Modify: `backend/app/api/deps.py`
- Test: `backend/tests/test_attachments_api.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_attachments_api.py`：

```python
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend.main import app
import app.api.deps as api_deps


def test_attachment_upload_list_download_and_soft_delete(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        api_deps,
        "SETTINGS",
        SimpleNamespace(
            attachment_db_path=tmp_path / "attachments.sqlite",
            attachment_storage_root=tmp_path / "files",
            default_model="mock:assistant",
            model_policy={
                "attachment_capabilities": {
                    "models": {
                        "mock:assistant": {
                            "image": False,
                            "pdf": False,
                            "text": True,
                            "max_text_chars": 1000,
                        }
                    }
                }
            },
        ),
    )
    client = TestClient(app)

    upload = client.post(
        "/api/threads/thread-a/attachments",
        files={"file": ("notes.md", b"# Notes\nhello", "text/markdown")},
    )
    assert upload.status_code == 200
    uploaded = upload.json()
    attachment_id = uploaded["attachment_id"]
    assert uploaded["status"] == "ready"
    assert uploaded["kind"] == "text"
    assert uploaded["char_count"] == 13

    listed = client.get("/api/threads/thread-a/attachments").json()
    assert [item["attachment_id"] for item in listed["items"]] == [attachment_id]

    content = client.get(f"/api/threads/thread-a/attachments/{attachment_id}/content")
    assert content.status_code == 200
    assert "hello" in content.json()["text"]

    download = client.get(f"/api/threads/thread-a/attachments/{attachment_id}/download")
    assert download.status_code == 200
    assert download.content == b"# Notes\nhello"

    renamed = client.patch(
        f"/api/threads/thread-a/attachments/{attachment_id}",
        json={"display_name": "project-notes.md"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["display_name"] == "project-notes.md"

    deleted = client.delete(f"/api/threads/thread-a/attachments/{attachment_id}")
    assert deleted.status_code == 200
    assert deleted.json()["status"] == "deleted"
    assert client.get("/api/threads/thread-a/attachments").json()["items"] == []
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_api.py -q
```

Expected: FAIL，上传/metadata endpoint 尚未实现。

- [ ] **Step 3: 增加 schemas**

修改 `backend/app/api/schemas.py`：

```python
class AttachmentRenameRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=255)
```

- [ ] **Step 4: 实现 router**

在 `backend/app/api/routers/attachments.py` 中替换临时实现。核心结构：

```python
from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import replace
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse

import app.api.deps as deps
from app.api.schemas import AttachmentRenameRequest
from app.attachments.converters import convert_image, convert_pdf, convert_text
from app.attachments.model_capabilities import AttachmentCapabilityRegistry
from app.attachments.models import AttachmentRecord
from app.attachments.store import utc_now
from app.attachments.validation import validate_upload

router = APIRouter()


def _new_attachment_id() -> str:
    return f"att_{time.time_ns()}_{uuid.uuid4().hex[:8]}"


def _relative(thread_id: str, attachment_id: str, name: str) -> str:
    return f"{thread_id}/{attachment_id}/{name}"


def _registry() -> AttachmentCapabilityRegistry:
    policy = getattr(deps.SETTINGS, "model_policy", {}) or {}
    raw = policy.get("attachment_capabilities", {}) if isinstance(policy, dict) else {}
    return AttachmentCapabilityRegistry.from_policy(raw, default_model=deps.SETTINGS.default_model)


@router.get("/api/models/attachment-capabilities")
async def get_attachment_capabilities():
    return _registry().to_dict()


@router.post("/api/threads/{thread_id}/attachments")
async def upload_attachment(thread_id: str, file: UploadFile):
    data = await file.read()
    store = deps.attachment_store()
    storage = deps.attachment_storage()
    existing = store.list_thread(thread_id, include_deleted=False)
    validation = validate_upload(
        filename=file.filename or "attachment",
        mime_type=file.content_type or "",
        data=data,
        current_count=len(existing),
        current_total_bytes=sum(item.size_bytes for item in existing),
    )
    attachment_id = _new_attachment_id()
    original_rel = _relative(thread_id, attachment_id, "original")
    original_path = storage.write_bytes(original_rel, data)
    sha256 = hashlib.sha256(data).hexdigest()
    now = utc_now()
    record = AttachmentRecord(
        attachment_id=attachment_id,
        thread_id=thread_id,
        message_id=None,
        original_name=file.filename or "attachment",
        display_name=file.filename or "attachment",
        kind=validation.kind,
        mime_type=validation.normalized_mime_type,
        size_bytes=len(data),
        sha256=sha256,
        status="processing",
        storage_path=original_rel,
        thumbnail_path=None,
        extracted_text_path=None,
        page_count=None,
        char_count=None,
        model_input_mode=None,
        error_message=None,
        created_at=now,
        updated_at=now,
        deleted_at=None,
    )
    registry = _registry()
    capability = registry.for_model(deps.SETTINGS.default_model)
    try:
        if record.kind == "image":
            if not capability.image:
                raise ValueError("current model does not support image attachments")
            thumb_rel = _relative(thread_id, attachment_id, "thumbnail.png")
            conversion = convert_image(original_path, storage.safe_relative_path(thumb_rel))
            record = replace(record, thumbnail_path=thumb_rel, status="ready", updated_at=utc_now())
        elif record.kind == "pdf":
            if not capability.pdf:
                raise ValueError("current model does not support pdf attachments")
            conversion = convert_pdf(
                original_path,
                max_pages=capability.max_pdf_pages,
                max_chars=capability.max_text_chars,
            )
            extracted_rel = _relative(thread_id, attachment_id, "extracted.txt")
            record = replace(
                record,
                extracted_text_path=extracted_rel,
                page_count=conversion.page_count,
                char_count=conversion.char_count,
                model_input_mode="pdf_file" if capability.native_pdf else "text",
                status="ready",
                updated_at=utc_now(),
            )
        else:
            conversion = convert_text(original_path, max_chars=capability.max_text_chars)
            extracted_rel = _relative(thread_id, attachment_id, "extracted.txt")
            record = replace(
                record,
                extracted_text_path=extracted_rel,
                char_count=conversion.char_count,
                model_input_mode="text",
                status="ready",
                updated_at=utc_now(),
            )
    except ValueError as exc:
        record = replace(record, status="rejected", error_message=str(exc), updated_at=utc_now())

    store.upsert(record)
    return record.to_dict()


@router.get("/api/threads/{thread_id}/attachments")
async def list_thread_attachments(thread_id: str):
    return {"thread_id": thread_id, "items": [item.to_dict() for item in deps.attachment_store().list_thread(thread_id)]}


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}")
async def get_attachment(thread_id: str, attachment_id: str):
    try:
        return deps.attachment_store().get(thread_id, attachment_id).to_dict()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Attachment not found") from exc


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}/content")
async def get_attachment_content(thread_id: str, attachment_id: str):
    record = deps.attachment_store().get(thread_id, attachment_id)
    if not record.extracted_text_path:
        return {"text": ""}
    text = deps.attachment_storage().safe_relative_path(record.extracted_text_path).read_text(encoding="utf-8")
    return {"text": text}


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}/download")
async def download_attachment(thread_id: str, attachment_id: str):
    record = deps.attachment_store().get(thread_id, attachment_id)
    path = deps.attachment_storage().safe_relative_path(record.storage_path)
    return FileResponse(path, media_type=record.mime_type, filename=record.display_name)


@router.get("/api/threads/{thread_id}/attachments/{attachment_id}/thumbnail")
async def attachment_thumbnail(thread_id: str, attachment_id: str):
    record = deps.attachment_store().get(thread_id, attachment_id)
    if not record.thumbnail_path:
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    return FileResponse(deps.attachment_storage().safe_relative_path(record.thumbnail_path), media_type="image/png")


@router.patch("/api/threads/{thread_id}/attachments/{attachment_id}")
async def rename_attachment(thread_id: str, attachment_id: str, request: AttachmentRenameRequest):
    return deps.attachment_store().rename(thread_id, attachment_id, request.display_name).to_dict()


@router.delete("/api/threads/{thread_id}/attachments/{attachment_id}")
async def delete_attachment(thread_id: str, attachment_id: str):
    return deps.attachment_store().soft_delete(thread_id, attachment_id).to_dict()


@router.delete("/api/threads/{thread_id}/attachments")
async def cleanup_thread_attachments(thread_id: str):
    deps.attachment_storage().delete_thread(thread_id)
    deps.attachment_store().delete_thread_records(thread_id)
    return {"thread_id": thread_id, "deleted": True}
```

- [ ] **Step 5: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_api.py -q
```

Expected: PASS。

- [ ] **Step 6: 提交**

```powershell
git add backend/app/api/routers/attachments.py backend/app/api/schemas.py backend/tests/test_attachments_api.py
git commit -m "feat: expose thread attachment api"
```

---

### Task 5: 附件工具和 Tool Registry 接入

**Files:**

- Create: `backend/app/attachments/tools.py`
- Modify: `backend/app/agent/tools/registry.py`
- Test: `backend/tests/test_attachments_tools.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_attachments_tools.py`：

```python
from pathlib import Path

from langchain_core.messages import ToolMessage
from langgraph.types import Command

from app.attachments.models import AttachmentRecord
from app.attachments.store import AttachmentStore, utc_now
from app.attachments.tools import build_attachment_tools


def seed_attachment(store: AttachmentStore, tmp_path: Path) -> None:
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.parent.mkdir(parents=True)
    extracted.write_text("attachment text", encoding="utf-8")
    now = utc_now()
    store.upsert(
        AttachmentRecord(
            attachment_id="att_1",
            thread_id="thread-a",
            message_id=None,
            original_name="notes.md",
            display_name="notes.md",
            kind="text",
            mime_type="text/markdown",
            size_bytes=15,
            sha256="hash",
            status="ready",
            storage_path="thread-a/att_1/original",
            thumbnail_path=None,
            extracted_text_path="thread-a/att_1/extracted.txt",
            page_count=None,
            char_count=15,
            model_input_mode="text",
            error_message=None,
            created_at=now,
            updated_at=now,
            deleted_at=None,
        )
    )


def test_attachment_tools_list_read_rename_and_soft_delete(tmp_path: Path):
    store = AttachmentStore(tmp_path / "attachments.sqlite")
    seed_attachment(store, tmp_path)
    tools = {tool.name: tool for tool in build_attachment_tools(store=store, storage_root=tmp_path)}

    listed = tools["list_attachments"].invoke({"thread_id": "thread-a"})
    assert "notes.md" in listed

    read = tools["read_attachment"].invoke({"thread_id": "thread-a", "attachment_id": "att_1"})
    assert "attachment text" in str(read)

    renamed = tools["rename_attachment"].invoke(
        {"thread_id": "thread-a", "attachment_id": "att_1", "display_name": "renamed.md"}
    )
    assert "renamed.md" in str(renamed)

    deleted = tools["delete_attachment"].invoke({"thread_id": "thread-a", "attachment_id": "att_1"})
    assert isinstance(deleted, Command)
    assert store.get("thread-a", "att_1").status == "deleted"
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_tools.py -q
```

Expected: FAIL，工具模块不存在。

- [ ] **Step 3: 实现工具**

创建 `backend/app/attachments/tools.py`：

```python
from __future__ import annotations

from pathlib import Path

from langchain_core.tools import StructuredTool
from langgraph.types import Command

from app.attachments.store import AttachmentStore


def _snapshot(store: AttachmentStore, thread_id: str) -> list[dict]:
    return [record.to_dict() for record in store.list_thread(thread_id)]


def build_attachment_tools(*, store: AttachmentStore, storage_root: str | Path):
    root = Path(storage_root)

    def list_attachments(thread_id: str) -> str:
        items = _snapshot(store, thread_id)
        if not items:
            return "当前线程没有可用附件。"
        return "\n".join(
            f"- {item['attachment_id']}: {item['display_name']} ({item['kind']}, {item['status']})"
            for item in items
        )

    def read_attachment(thread_id: str, attachment_id: str) -> Command | str:
        record = store.get(thread_id, attachment_id)
        if record.status == "deleted":
            return "附件已删除，不能读取。"
        if record.kind == "image":
            return Command(
                update={
                    "pending_attachment_reads": [record.to_dict()],
                    "thread_attachments_snapshot": _snapshot(store, thread_id),
                }
            )
        if record.extracted_text_path:
            path = (root / record.extracted_text_path).resolve()
            try:
                path.relative_to(root.resolve())
            except ValueError as exc:
                raise ValueError("Attachment path escapes storage root") from exc
            return path.read_text(encoding="utf-8")
        return "附件没有可读取的抽取文本。"

    def rename_attachment(thread_id: str, attachment_id: str, display_name: str) -> str:
        record = store.rename(thread_id, attachment_id, display_name)
        return f"附件已重命名为 {record.display_name}。"

    def delete_attachment(thread_id: str, attachment_id: str) -> Command:
        store.soft_delete(thread_id, attachment_id)
        return Command(update={"thread_attachments_snapshot": _snapshot(store, thread_id)})

    return [
        StructuredTool.from_function(func=list_attachments, name="list_attachments", description="列出当前 LangGraph thread 的附件。"),
        StructuredTool.from_function(func=read_attachment, name="read_attachment", description="读取当前 thread 中的附件内容或请求多模态重新注入。"),
        StructuredTool.from_function(func=rename_attachment, name="rename_attachment", description="重命名当前 thread 中的附件显示名。"),
        StructuredTool.from_function(func=delete_attachment, name="delete_attachment", description="软删除当前 thread 中的附件。"),
    ]
```

- [ ] **Step 4: 注册工具**

修改 `backend/app/agent/tools/registry.py`：

```python
from app.attachments.store import AttachmentStore
from app.attachments.tools import build_attachment_tools
```

在 `build_runtime_tool_registry(...)` 中创建 registry 后注册：

```python
    attachment_tools = build_attachment_tools(
        store=AttachmentStore(settings.attachment_db_path),
        storage_root=settings.attachment_storage_root,
    )
```

并把 `attachment_tools` 传入 `build_tool_registry(... builtin_tools=attachment_tools ...)`。

- [ ] **Step 5: 运行工具测试和 registry smoke**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_tools.py backend/tests/test_langgraph_agent.py::test_make_graph_loads_tools_from_runtime_registry -q
```

Expected: PASS。

- [ ] **Step 6: 提交**

```powershell
git add backend/app/attachments/tools.py backend/app/agent/tools/registry.py backend/tests/test_attachments_tools.py backend/tests/test_langgraph_agent.py
git commit -m "feat: add attachment agent tools"
```

---

### Task 6: LangGraph state、content-block adapter 和 compaction 安全

**Files:**

- Create: `backend/app/attachments/content_blocks.py`
- Modify: `backend/app/agent/state.py`
- Modify: `backend/app/agent/nodes.py`
- Modify: `backend/app/agent/context.py`
- Test: `backend/tests/test_attachments_agent_adapter.py`
- Test: `backend/tests/test_langgraph_agent.py`

- [ ] **Step 1: 写失败测试**

创建 `backend/tests/test_attachments_agent_adapter.py`：

```python
import asyncio
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes


def test_pending_attachment_is_projected_into_model_call(monkeypatch, tmp_path):
    captured_messages = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            captured_messages.append(messages)
            return AIMessage(content="saw attachment")

    def fake_bind_tools(model, tools):
        return CapturingRunnable()

    original = tmp_path / "thread-a" / "att_1" / "original"
    original.parent.mkdir(parents=True)
    original.write_text("attached text", encoding="utf-8")
    extracted = tmp_path / "thread-a" / "att_1" / "extracted.txt"
    extracted.write_text("attached text", encoding="utf-8")

    settings = SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": ["mock:assistant"],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={"max_retries": 0, "initial_delay": 0, "backoff_factor": 1, "max_delay": 0},
        model_auto_fallback=False,
        context_policy={},
        attachment_storage_root=tmp_path,
    )

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="阅读附件")],
                "pending_attachments": [
                    {
                        "attachment_id": "att_1",
                        "kind": "text",
                        "display_name": "notes.md",
                        "mime_type": "text/markdown",
                        "extracted_text_path": "thread-a/att_1/extracted.txt",
                        "status": "ready",
                    }
                ],
            },
            {"configurable": {"thread_id": "thread-a"}},
        )
    )

    human_messages = [message for message in captured_messages[0] if isinstance(message, HumanMessage)]
    assert isinstance(human_messages[-1].content, list)
    assert any(part.get("type") == "text" and "attached text" in part.get("text", "") for part in human_messages[-1].content)
    assert result["messages"][-1].content == "saw attachment"


def test_context_size_ignores_non_text_content_blocks():
    from app.agent.context import estimate_messages_size

    message = HumanMessage(
        content=[
            {"type": "text", "text": "hello"},
            {"type": "image", "source_type": "base64", "data": "A" * 1000000},
        ]
    )

    assert estimate_messages_size([message]) == len("hello")
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_agent_adapter.py -q
```

Expected: FAIL，adapter 不存在且 context size 仍会 stringify list。

- [ ] **Step 3: 扩展 AgentState**

修改 `backend/app/agent/state.py`：

```python
    pending_attachments: list[dict]
    pending_attachment_reads: list[dict]
    message_attachments: list[dict]
    thread_attachments_snapshot: list[dict]
```

- [ ] **Step 4: 实现 content_blocks adapter**

创建 `backend/app/attachments/content_blocks.py`：

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage


def _read_text(root: Path, relative_path: str) -> str:
    path = (root / relative_path).resolve()
    path.relative_to(root.resolve())
    return path.read_text(encoding="utf-8")


def build_attachment_content_blocks(
    *,
    text: str,
    attachments: list[dict[str, Any]],
    storage_root: str | Path,
) -> list[dict[str, Any]]:
    root = Path(storage_root)
    blocks: list[dict[str, Any]] = [{"type": "text", "text": text}]
    for attachment in attachments:
        if attachment.get("status") != "ready":
            continue
        kind = attachment.get("kind")
        if kind in {"text", "pdf"} and attachment.get("extracted_text_path"):
            extracted = _read_text(root, str(attachment["extracted_text_path"]))
            blocks.append(
                {
                    "type": "text",
                    "text": f"[附件: {attachment.get('display_name') or attachment.get('attachment_id')}]\n{extracted}",
                }
            )
        elif kind == "image" and attachment.get("storage_path"):
            blocks.append(
                {
                    "type": "image",
                    "source_type": "path",
                    "path": str((root / str(attachment["storage_path"])).resolve()),
                    "mime_type": attachment.get("mime_type") or "image/png",
                }
            )
    return blocks


def project_latest_human_with_attachments(
    messages: list[Any],
    *,
    pending_attachments: list[dict[str, Any]],
    pending_attachment_reads: list[dict[str, Any]],
    storage_root: str | Path,
) -> list[Any]:
    attachments = [*pending_attachments, *pending_attachment_reads]
    if not attachments:
        return list(messages)
    projected = list(messages)
    for index in range(len(projected) - 1, -1, -1):
        message = projected[index]
        if not isinstance(message, HumanMessage):
            continue
        base_text = message.content if isinstance(message.content, str) else ""
        projected[index] = message.model_copy(
            update={
                "content": build_attachment_content_blocks(
                    text=base_text,
                    attachments=attachments,
                    storage_root=storage_root,
                )
            }
        )
        break
    return projected
```

- [ ] **Step 5: 接入 nodes**

修改 `backend/app/agent/nodes.py`，导入：

```python
from app.attachments.content_blocks import project_latest_human_with_attachments
```

在 `call_model(...)` 中，`compacted_state_messages = compact_messages_for_model(...)` 后加入：

```python
        compacted_state_messages = project_latest_human_with_attachments(
            compacted_state_messages,
            pending_attachments=list(state.get("pending_attachments", []) or []),
            pending_attachment_reads=list(state.get("pending_attachment_reads", []) or []),
            storage_root=getattr(settings, "attachment_storage_root", ".langgraph_api/attachments"),
        )
```

在成功返回时补充清理字段：

```python
                    return {
                        "messages": [response],
                        "todo_rounds_since_update": todo_rounds_since_update,
                        "pending_attachments": [],
                        "pending_attachment_reads": [],
                    }
```

- [ ] **Step 6: 修复 context content-block size**

修改 `backend/app/agent/context.py` 的 `_content_text`：

```python
def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, dict):
                text = part.get("text") or part.get("content")
                if isinstance(text, str):
                    parts.append(text)
            elif isinstance(part, str):
                parts.append(part)
        return "\n".join(parts)
    return str(content or "")
```

- [ ] **Step 7: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_agent_adapter.py backend/tests/test_langgraph_agent.py::test_agent_model_input_applies_context_compaction_policy -q
```

Expected: PASS。

- [ ] **Step 8: 提交**

```powershell
git add backend/app/attachments/content_blocks.py backend/app/agent/state.py backend/app/agent/nodes.py backend/app/agent/context.py backend/tests/test_attachments_agent_adapter.py backend/tests/test_langgraph_agent.py
git commit -m "feat: project attachments into agent model input"
```

---

### Task 7: 前端附件类型、校验和上传 client

**Files:**

- Create: `src/features/chat/extensions/attachments/types.ts`
- Create: `src/features/chat/extensions/attachments/validation.ts`
- Create: `src/features/chat/extensions/attachments/api.ts`
- Test: `src/test/chat-attachments-validation.test.ts`
- Test: `src/test/chat-attachments-upload.test.tsx`

- [ ] **Step 1: 写校验失败测试**

创建 `src/test/chat-attachments-validation.test.ts`：

```ts
import { describe, expect, it } from "vitest";

import { validateDraftFiles } from "../features/chat/extensions/attachments/validation";

function file(name: string, type: string, size: number): File {
  return new File([new Uint8Array(size)], name, { type });
}

describe("attachment validation", () => {
  it("accepts png pdf and markdown within limits", () => {
    const result = validateDraftFiles(
      [
        file("site.png", "image/png", 20),
        file("方案.pdf", "application/pdf", 20),
        file("notes.md", "text/markdown", 20),
      ],
      [],
      { supports: { image: true, pdf: true, text: true }, supportedModels: [] },
    );

    expect(result.errors).toEqual([]);
  });

  it("rejects unsupported svg and reports supported models for model mismatch", () => {
    const unsupported = validateDraftFiles(
      [file("icon.svg", "image/svg+xml", 20)],
      [],
      { supports: { image: true, pdf: true, text: true }, supportedModels: [] },
    );
    expect(unsupported.errors[0].code).toBe("unsupported_type");

    const pdfMismatch = validateDraftFiles(
      [file("方案.pdf", "application/pdf", 20)],
      [],
      { supports: { image: true, pdf: false, text: true }, supportedModels: ["openai:gpt-4.1"] },
    );
    expect(pdfMismatch.errors[0]).toMatchObject({
      code: "model_unsupported",
      supportedModels: ["openai:gpt-4.1"],
    });
  });
});
```

- [ ] **Step 2: 写上传 client 失败测试**

创建 `src/test/chat-attachments-upload.test.tsx`：

```ts
import { describe, expect, it, vi } from "vitest";

import { uploadAttachment } from "../features/chat/extensions/attachments/api";

class MockXHR {
  static latest: MockXHR | null = null;
  upload = new EventTarget();
  status = 200;
  responseText = JSON.stringify({ attachment_id: "att_1", status: "ready" });
  method = "";
  url = "";
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor() {
    MockXHR.latest = this;
  }

  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }

  send() {
    this.onload?.();
  }
}

describe("attachment upload client", () => {
  it("uses XMLHttpRequest and reports progress", async () => {
    vi.stubGlobal("XMLHttpRequest", MockXHR);
    const progress: number[] = [];

    const result = await uploadAttachment({
      apiUrl: "http://127.0.0.1:2024",
      threadId: "thread-a",
      file: new File(["hello"], "notes.md", { type: "text/markdown" }),
      onProgress: (value) => progress.push(value),
    });

    MockXHR.latest?.upload.dispatchEvent(
      new ProgressEvent("progress", { lengthComputable: true, loaded: 5, total: 10 }),
    );

    expect(MockXHR.latest?.method).toBe("POST");
    expect(MockXHR.latest?.url).toBe("http://127.0.0.1:2024/api/threads/thread-a/attachments");
    expect(result.attachment_id).toBe("att_1");
  });
});
```

- [ ] **Step 3: 运行测试确认失败**

Run:

```powershell
npm run test -- src/test/chat-attachments-validation.test.ts src/test/chat-attachments-upload.test.tsx
```

Expected: FAIL，前端附件模块不存在。

- [ ] **Step 4: 实现 types**

创建 `src/features/chat/extensions/attachments/types.ts`：

```ts
export type AttachmentKind = "image" | "pdf" | "text";
export type AttachmentStatus = "pending" | "uploading" | "stored" | "processing" | "ready" | "rejected" | "error" | "deleted";

export type AttachmentRecord = {
  attachment_id: string;
  thread_id?: string;
  message_id?: string | null;
  original_name?: string;
  display_name: string;
  kind: AttachmentKind;
  mime_type: string;
  size_bytes: number;
  status: AttachmentStatus;
  thumbnail_url?: string | null;
  page_count?: number | null;
  char_count?: number | null;
  error_message?: string | null;
};

export type DraftAttachment = {
  id: string;
  file: File;
  kind: AttachmentKind;
  status: AttachmentStatus;
  progress: number;
  error?: string;
  record?: AttachmentRecord;
};

export type AttachmentModelCapability = {
  supports: Record<AttachmentKind, boolean>;
  supportedModels: string[];
};
```

- [ ] **Step 5: 实现 validation**

创建 `src/features/chat/extensions/attachments/validation.ts`：

```ts
import type { AttachmentKind, AttachmentModelCapability } from "./types";

const MAX_ATTACHMENTS = 5;
const MAX_SINGLE_BYTES = 20 * 1024 * 1024;
const MAX_TOTAL_BYTES = 50 * 1024 * 1024;

const ALLOWED: Record<string, { kind: AttachmentKind; mime: string[] }> = {
  png: { kind: "image", mime: ["image/png"] },
  jpg: { kind: "image", mime: ["image/jpeg"] },
  jpeg: { kind: "image", mime: ["image/jpeg"] },
  webp: { kind: "image", mime: ["image/webp"] },
  pdf: { kind: "pdf", mime: ["application/pdf"] },
  txt: { kind: "text", mime: ["text/plain"] },
  md: { kind: "text", mime: ["text/markdown", "text/plain"] },
  markdown: { kind: "text", mime: ["text/markdown", "text/plain"] },
};

export type AttachmentValidationError = {
  code: "too_many" | "too_large" | "total_too_large" | "unsupported_type" | "model_unsupported";
  message: string;
  fileName?: string;
  supportedModels?: string[];
};

export function kindForFile(file: File): AttachmentKind | null {
  const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
  const entry = ALLOWED[extension];
  if (!entry || !entry.mime.includes(file.type)) {
    return null;
  }
  return entry.kind;
}

export function validateDraftFiles(
  files: File[],
  existing: Array<{ file: File }>,
  capability: AttachmentModelCapability,
) {
  const errors: AttachmentValidationError[] = [];
  if (files.length + existing.length > MAX_ATTACHMENTS) {
    errors.push({ code: "too_many", message: "每条消息最多 5 个附件。" });
  }
  const total = [...existing.map((item) => item.file), ...files].reduce((sum, file) => sum + file.size, 0);
  if (total > MAX_TOTAL_BYTES) {
    errors.push({ code: "total_too_large", message: "附件总大小不能超过 50MB。" });
  }
  for (const file of files) {
    if (file.size > MAX_SINGLE_BYTES) {
      errors.push({ code: "too_large", fileName: file.name, message: "单个附件不能超过 20MB。" });
      continue;
    }
    const kind = kindForFile(file);
    if (!kind) {
      errors.push({ code: "unsupported_type", fileName: file.name, message: "不支持的附件类型。" });
      continue;
    }
    if (!capability.supports[kind]) {
      errors.push({
        code: "model_unsupported",
        fileName: file.name,
        message: "当前模型不支持该附件类型。",
        supportedModels: capability.supportedModels,
      });
    }
  }
  return { errors };
}
```

- [ ] **Step 6: 实现 upload client**

创建 `src/features/chat/extensions/attachments/api.ts`：

```ts
import type { AttachmentRecord } from "./types";

export function uploadAttachment(options: {
  apiUrl: string;
  threadId: string;
  file: File;
  onProgress: (progress: number) => void;
}): Promise<AttachmentRecord> {
  const form = new FormData();
  form.append("file", options.file);
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${options.apiUrl}/api/threads/${options.threadId}/attachments`);
    xhr.upload.addEventListener("progress", (event) => {
      if (event.lengthComputable) {
        options.onProgress(Math.round((event.loaded / event.total) * 100));
      }
    });
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText) as AttachmentRecord);
        return;
      }
      reject(new Error(xhr.responseText || "附件上传失败"));
    };
    xhr.onerror = () => reject(new Error("附件上传失败"));
    xhr.send(form);
  });
}
```

- [ ] **Step 7: 运行测试确认通过**

Run:

```powershell
npm run test -- src/test/chat-attachments-validation.test.ts src/test/chat-attachments-upload.test.tsx
```

Expected: PASS。

- [ ] **Step 8: 提交**

```powershell
git add src/features/chat/extensions/attachments/types.ts src/features/chat/extensions/attachments/validation.ts src/features/chat/extensions/attachments/api.ts src/test/chat-attachments-validation.test.ts src/test/chat-attachments-upload.test.tsx
git commit -m "feat: add frontend attachment validation and upload client"
```

---

### Task 8: Composer draft UI 和发送前上传流程

**Files:**

- Create: `src/features/chat/extensions/attachments/useAttachmentDrafts.ts`
- Create: `src/features/chat/extensions/attachments/AttachmentStrip.tsx`
- Create: `src/features/chat/extensions/attachments/attachments.css`
- Modify: `src/features/chat/components/Composer.tsx`
- Modify: `src/features/chat/ChatLayout.tsx`
- Modify: `src/features/chat/types.ts`
- Modify: `src/test/chat-harness.tsx`
- Test: `src/test/chat-layout.test.tsx`

- [ ] **Step 1: 写失败测试**

在 `src/test/chat-layout.test.tsx` 增加：

```tsx
it("uploads ready attachments before submitting pending attachment refs", async () => {
  const fetchMock = mockAdminFetch();
  streamMocks.stream.threadId = "thread-a";
  const xhrResponse = {
    attachment_id: "att_1",
    display_name: "notes.md",
    kind: "text",
    mime_type: "text/markdown",
    size_bytes: 5,
    status: "ready",
  };
  const xhrInstances = mockAttachmentXhr(JSON.stringify(xhrResponse));

  render(<ChatLayout />);

  const input = await screen.findByLabelText("添加附件");
  fireEvent.change(input, {
    target: {
      files: [new File(["hello"], "notes.md", { type: "text/markdown" })],
    },
  });
  expect(await screen.findByText("notes.md")).toBeInTheDocument();

  fireEvent.change(screen.getByTestId("conversation-input"), {
    target: { value: "阅读附件" },
  });
  fireEvent.click(screen.getByTestId("conversation-send"));

  await waitFor(() => expect(xhrInstances).toHaveLength(1));
  await waitFor(() => {
    expect(submitMock).toHaveBeenCalledWith(
      expect.objectContaining({
        messages: [{ type: "human", content: "阅读附件" }],
        pending_attachments: [expect.objectContaining({ attachment_id: "att_1" })],
      }),
      expect.any(Object),
    );
  });
  expect(fetchMock).toHaveBeenCalled();
});
```

在 `src/test/chat-harness.tsx` 增加 helper：

```ts
function mockAttachmentXhr(responseText: string) {
  const instances: Array<{ upload: EventTarget; responseText: string; status: number; onload?: () => void }> = [];
  class MockXHR {
    upload = new EventTarget();
    responseText = responseText;
    status = 200;
    onload?: () => void;
    onerror?: () => void;
    open = vi.fn();
    send = vi.fn(() => {
      instances.push(this);
      this.onload?.();
    });
  }
  vi.stubGlobal("XMLHttpRequest", MockXHR);
  return instances;
}
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
npm run test -- src/test/chat-layout.test.tsx
```

Expected: FAIL，附件输入不存在。

- [ ] **Step 3: 实现 `useAttachmentDrafts`**

创建 `src/features/chat/extensions/attachments/useAttachmentDrafts.ts`：

```ts
import { useCallback, useState } from "react";

import { uploadAttachment } from "./api";
import type { AttachmentModelCapability, DraftAttachment } from "./types";
import { kindForFile, validateDraftFiles } from "./validation";

export function useAttachmentDrafts(capability: AttachmentModelCapability) {
  const [drafts, setDrafts] = useState<DraftAttachment[]>([]);
  const [error, setError] = useState("");

  const addFiles = useCallback((files: File[]) => {
    const validation = validateDraftFiles(files, drafts, capability);
    if (validation.errors.length > 0) {
      setError(validation.errors[0].message);
      return;
    }
    setError("");
    setDrafts((current) => [
      ...current,
      ...files.map((file) => ({
        id: `${file.name}-${file.size}-${crypto.randomUUID()}`,
        file,
        kind: kindForFile(file)!,
        status: "pending" as const,
        progress: 0,
      })),
    ]);
  }, [capability, drafts]);

  const removeDraft = useCallback((id: string) => {
    setDrafts((current) => current.filter((draft) => draft.id !== id));
  }, []);

  const uploadReadyDrafts = useCallback(async (apiUrl: string, threadId: string) => {
    const results = [];
    for (const draft of drafts) {
      setDrafts((current) => current.map((item) => item.id === draft.id ? { ...item, status: "uploading", progress: 0 } : item));
      try {
        const record = await uploadAttachment({
          apiUrl,
          threadId,
          file: draft.file,
          onProgress: (progress) => {
            setDrafts((current) => current.map((item) => item.id === draft.id ? { ...item, progress } : item));
          },
        });
        setDrafts((current) => current.map((item) => item.id === draft.id ? { ...item, status: record.status, progress: 100, record } : item));
        if (record.status !== "ready") {
          throw new Error(record.error_message || "附件不可用");
        }
        results.push(record);
      } catch (error) {
        const message = error instanceof Error ? error.message : "附件上传失败";
        setDrafts((current) => current.map((item) => item.id === draft.id ? { ...item, status: "error", error: message } : item));
        throw error;
      }
    }
    return results;
  }, [drafts]);

  const clearDrafts = useCallback(() => setDrafts([]), []);

  return { drafts, error, addFiles, removeDraft, uploadReadyDrafts, clearDrafts };
}
```

- [ ] **Step 4: 实现 AttachmentStrip**

创建 `src/features/chat/extensions/attachments/AttachmentStrip.tsx`：

```tsx
import { FileText, ImageIcon, RotateCcw, X } from "lucide-react";

import type { DraftAttachment } from "./types";
import "./attachments.css";

export function AttachmentStrip({
  drafts,
  onRemove,
}: {
  drafts: DraftAttachment[];
  onRemove: (id: string) => void;
}) {
  if (drafts.length === 0) {
    return null;
  }
  return (
    <div className="attachment-strip" aria-label="待发送附件">
      {drafts.map((draft) => (
        <div key={draft.id} className={`attachment-draft-card is-${draft.status}`}>
          {draft.kind === "image" ? <ImageIcon size={16} /> : <FileText size={16} />}
          <span className="attachment-draft-name">{draft.file.name}</span>
          <span className="attachment-draft-status">{draft.status}</span>
          {draft.status === "uploading" ? <span>{draft.progress}%</span> : null}
          <button type="button" aria-label={`移除附件 ${draft.file.name}`} onClick={() => onRemove(draft.id)}>
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
```

创建 `src/features/chat/extensions/attachments/attachments.css`：

```css
.attachment-strip {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding: 0 4px 6px;
}

.attachment-draft-card {
  min-width: 150px;
  border: 1px solid #d4d4d8;
  border-radius: 10px;
  background: #fafafa;
  display: grid;
  grid-template-columns: 18px minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 7px;
  padding: 7px 8px;
  font-size: 12px;
}

.attachment-draft-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attachment-draft-status {
  color: #71717a;
  font-size: 11px;
}
```

- [ ] **Step 5: 修改 Composer**

给 `ComposerProps` 增加：

```ts
  attachmentStrip?: ReactNode;
  onAddAttachmentFiles?: (files: File[]) => void;
```

导入 `ReactNode` 和 `useRef` 已有；把 disabled plus 改成真实 input：

```tsx
const fileInputRef = useRef<HTMLInputElement | null>(null);
```

在 textarea 前渲染：

```tsx
{attachmentStrip}
<input
  ref={fileInputRef}
  className="assistant-sr-only"
  type="file"
  multiple
  accept=".png,.jpg,.jpeg,.webp,.pdf,.txt,.md,.markdown,image/png,image/jpeg,image/webp,application/pdf,text/plain,text/markdown"
  aria-label="添加附件"
  onChange={(event) => {
    onAddAttachmentFiles?.(Array.from(event.target.files ?? []));
    event.currentTarget.value = "";
  }}
/>
```

plus button 改为：

```tsx
<button
  type="button"
  className="assistant-plus-button"
  aria-label="添加附件"
  title="添加附件"
  onClick={() => fileInputRef.current?.click()}
>
  <Plus size={18} />
</button>
```

给 composer form 增加 drop/paste：

```tsx
onPaste={(event) => {
  const files = Array.from(event.clipboardData.files ?? []);
  if (files.length) onAddAttachmentFiles?.(files);
}}
onDrop={(event) => {
  const files = Array.from(event.dataTransfer.files ?? []);
  if (files.length) {
    event.preventDefault();
    onAddAttachmentFiles?.(files);
  }
}}
onDragOver={(event) => event.preventDefault()}
```

- [ ] **Step 6: 修改 ChatLayout submit 流程**

在 `ChatLayout.tsx` 导入：

```ts
import { AttachmentStrip } from "./extensions/attachments/AttachmentStrip";
import { useAttachmentDrafts } from "./extensions/attachments/useAttachmentDrafts";
```

先用固定 capability 作为第一版前端门槛，后续 Task 10 再接 API：

```ts
const attachmentDrafts = useAttachmentDrafts({
  supports: { image: true, pdf: true, text: true },
  supportedModels: [],
});
```

在 `submitMessage()` 里 `stream.submit` 前加入：

```ts
      const uploadedAttachments = attachmentDrafts.drafts.length
        ? await attachmentDrafts.uploadReadyDrafts(AGENT_SERVER_URL, activeThreadIdRef.current ?? threadId ?? "thread-a")
        : [];
```

提交 payload 增加：

```ts
          pending_attachments: uploadedAttachments,
```

成功后：

```ts
      attachmentDrafts.clearDrafts();
```

把 `Composer` props 加入：

```tsx
          attachmentStrip={
            <AttachmentStrip drafts={attachmentDrafts.drafts} onRemove={attachmentDrafts.removeDraft} />
          }
          onAddAttachmentFiles={attachmentDrafts.addFiles}
```

- [ ] **Step 7: 运行测试确认通过**

Run:

```powershell
npm run test -- src/test/chat-layout.test.tsx src/test/chat-attachments-validation.test.ts src/test/chat-attachments-upload.test.tsx
```

Expected: PASS。

- [ ] **Step 8: 提交**

```powershell
git add src/features/chat/extensions/attachments/useAttachmentDrafts.ts src/features/chat/extensions/attachments/AttachmentStrip.tsx src/features/chat/extensions/attachments/attachments.css src/features/chat/components/Composer.tsx src/features/chat/ChatLayout.tsx src/features/chat/types.ts src/test/chat-harness.tsx src/test/chat-layout.test.tsx
git commit -m "feat: attach files from chat composer"
```

---

### Task 9: 已发送附件轻量预览和详情弹层

**Files:**

- Create: `src/features/chat/extensions/attachments/MessageAttachments.tsx`
- Create: `src/features/chat/extensions/attachments/AttachmentDetailDialog.tsx`
- Modify: `src/features/chat/components/ConversationPane.tsx`
- Modify: `src/features/chat/lib/messages.ts`
- Test: `src/test/chat-attachments-preview.test.tsx`

- [ ] **Step 1: 写失败测试**

创建 `src/test/chat-attachments-preview.test.tsx`：

```tsx
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { mockAdminFetch, streamMocks } from "./chat-harness";
import { ChatLayout } from "../components/ChatLayout";

describe("message attachment preview", () => {
  it("renders lightweight previews and opens detail dialog", async () => {
    mockAdminFetch();
    streamMocks.stream.messages = [
      {
        id: "human-with-attachment",
        type: "human",
        content: "看附件",
        additional_kwargs: {
          attachments: [
            {
              attachment_id: "att_1",
              display_name: "notes.md",
              kind: "text",
              mime_type: "text/markdown",
              size_bytes: 12,
              status: "ready",
              char_count: 12,
            },
          ],
        },
      },
    ] as never;

    render(<ChatLayout />);

    const row = await screen.findByTestId("conversation-message-item");
    const card = within(row).getByRole("button", { name: /notes.md/ });
    fireEvent.click(card);

    const dialog = await screen.findByRole("dialog", { name: /notes.md/ });
    expect(dialog).toHaveTextContent("复制提取文本");
    expect(dialog).toHaveTextContent("下载");
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
npm run test -- src/test/chat-attachments-preview.test.tsx
```

Expected: FAIL，预览组件不存在。

- [ ] **Step 3: 扩展 message helper**

在 `src/features/chat/lib/messages.ts` 增加：

```ts
export function messageAttachments(message: BaseMessage): unknown[] {
  const raw = message as { additional_kwargs?: { attachments?: unknown[] }; attachments?: unknown[] };
  if (Array.isArray(raw.additional_kwargs?.attachments)) {
    return raw.additional_kwargs.attachments;
  }
  if (Array.isArray(raw.attachments)) {
    return raw.attachments;
  }
  return [];
}
```

- [ ] **Step 4: 实现 MessageAttachments**

创建 `src/features/chat/extensions/attachments/MessageAttachments.tsx`：

```tsx
import { FileText, ImageIcon } from "lucide-react";
import { useState } from "react";

import { AttachmentDetailDialog } from "./AttachmentDetailDialog";
import type { AttachmentRecord } from "./types";

export function MessageAttachments({ attachments }: { attachments: unknown[] }) {
  const records = attachments.filter(Boolean) as AttachmentRecord[];
  const [active, setActive] = useState<AttachmentRecord | null>(null);
  if (records.length === 0) {
    return null;
  }
  return (
    <div className="message-attachments" aria-label="消息附件">
      {records.map((attachment) => (
        <button
          key={attachment.attachment_id}
          type="button"
          className="message-attachment-card"
          onClick={() => setActive(attachment)}
        >
          {attachment.kind === "image" ? <ImageIcon size={16} /> : <FileText size={16} />}
          <span>{attachment.display_name}</span>
          <small>
            {attachment.kind === "pdf" && attachment.page_count ? `${attachment.page_count} 页` : null}
            {attachment.kind === "text" && attachment.char_count ? `${attachment.char_count} 字符` : null}
            {attachment.status === "deleted" ? "已删除" : null}
          </small>
        </button>
      ))}
      {active ? <AttachmentDetailDialog attachment={active} onClose={() => setActive(null)} /> : null}
    </div>
  );
}
```

- [ ] **Step 5: 实现 DetailDialog**

创建 `src/features/chat/extensions/attachments/AttachmentDetailDialog.tsx`：

```tsx
import { useEffect, useRef, useState } from "react";

import type { AttachmentRecord } from "./types";

const API_URL = import.meta.env.VITE_LANGGRAPH_API_URL || "http://127.0.0.1:2024";

export function AttachmentDetailDialog({
  attachment,
  onClose,
}: {
  attachment: AttachmentRecord;
  onClose: () => void;
}) {
  const closeRef = useRef<HTMLButtonElement | null>(null);
  const [status, setStatus] = useState("");

  useEffect(() => {
    closeRef.current?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [onClose]);

  async function copyExtractedText() {
    try {
      const response = await fetch(`${API_URL}/api/threads/${attachment.thread_id}/attachments/${attachment.attachment_id}/content`);
      const body = await response.json();
      await navigator.clipboard.writeText(String(body.text ?? ""));
      setStatus("已复制提取文本");
    } catch {
      setStatus("复制失败");
    }
  }

  return (
    <div className="attachment-dialog-backdrop">
      <section role="dialog" aria-modal="true" aria-label={attachment.display_name} className="attachment-dialog">
        <header>
          <h2>{attachment.display_name}</h2>
          <button ref={closeRef} type="button" onClick={onClose} aria-label="关闭附件详情">关闭</button>
        </header>
        <div className="attachment-dialog-preview">
          <p>{attachment.kind} · {attachment.status}</p>
        </div>
        <footer>
          <a href={`${API_URL}/api/threads/${attachment.thread_id}/attachments/${attachment.attachment_id}/download`} download>
            下载
          </a>
          <button type="button" onClick={() => void copyExtractedText()}>
            复制提取文本
          </button>
        </footer>
        {status ? <p role="status">{status}</p> : null}
      </section>
    </div>
  );
}
```

- [ ] **Step 6: 接入 ConversationPane**

在 `ConversationPane.tsx` 导入：

```tsx
import { MessageAttachments } from "../extensions/attachments/MessageAttachments";
import { messageAttachments } from "../lib/messages";
```

在用户消息 bubble 后渲染：

```tsx
{isUser ? <MessageAttachments attachments={messageAttachments(message)} /> : null}
```

- [ ] **Step 7: 补充 CSS**

在 `attachments.css` 增加：

```css
.message-attachments {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.message-attachment-card {
  border: 1px solid #d4d4d8;
  border-radius: 10px;
  background: #fff;
  padding: 8px 10px;
  display: inline-grid;
  grid-template-columns: 16px minmax(0, 1fr);
  gap: 7px;
  align-items: center;
  color: #27272a;
}

.attachment-dialog-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100;
  background: rgba(24, 24, 27, 0.35);
  display: grid;
  place-items: center;
}

.attachment-dialog {
  width: min(720px, calc(100vw - 28px));
  max-height: calc(100vh - 40px);
  overflow: auto;
  border-radius: 12px;
  background: #fff;
  padding: 16px;
}
```

- [ ] **Step 8: 运行测试确认通过**

Run:

```powershell
npm run test -- src/test/chat-attachments-preview.test.tsx src/test/chat-layout.test.tsx
```

Expected: PASS。

- [ ] **Step 9: 提交**

```powershell
git add src/features/chat/extensions/attachments/MessageAttachments.tsx src/features/chat/extensions/attachments/AttachmentDetailDialog.tsx src/features/chat/extensions/attachments/attachments.css src/features/chat/components/ConversationPane.tsx src/features/chat/lib/messages.ts src/test/chat-attachments-preview.test.tsx
git commit -m "feat: render chat attachment previews"
```

---

### Task 10: 模型能力 API、thread cleanup 和全量验证

**Files:**

- Modify: `backend/app/api/routers/attachments.py`
- Modify: `src/features/chat/extensions/attachments/api.ts`
- Modify: `src/features/chat/ChatLayout.tsx`
- Modify: `src/test/chat-harness.tsx`
- Modify: `src/test/chat-layout.test.tsx`
- Test: existing focused suites

- [ ] **Step 1: 写失败测试：thread 删除清理附件**

在 `src/test/chat-layout.test.tsx` 增加：

```tsx
it("cleans up thread attachments after deleting a thread", async () => {
  const fetchMock = mockAdminFetch();
  render(<ChatLayout />);

  const deleteButtons = await screen.findAllByRole("button", { name: /删除会话/ });
  fireEvent.click(deleteButtons[0]);

  await waitFor(() => {
    expect(streamMocks.threadsDelete).toHaveBeenCalled();
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/api/threads/thread-a/attachments",
      expect.objectContaining({ method: "DELETE" }),
    );
  });
});
```

如果现有 sidebar 测试数据没有 thread，可在 harness 中设置 `streamMocks.threadsSearch.mockResolvedValue([{ thread_id: "thread-a", values: { messages: [] } }])` 后渲染。

- [ ] **Step 2: 写失败测试：模型能力错误**

在 `src/test/chat-layout.test.tsx` 增加：

```tsx
it("shows supported models when current model cannot handle an attachment", async () => {
  mockAdminFetch();
  mockAttachmentCapabilities({
    supports: { image: true, pdf: false, text: true },
    supportedModels: ["openai:gpt-4.1"],
  });
  render(<ChatLayout />);

  const input = await screen.findByLabelText("添加附件");
  fireEvent.change(input, {
    target: { files: [new File([new Uint8Array([37, 80, 68, 70])], "方案.pdf", { type: "application/pdf" })] },
  });

  expect(await screen.findByRole("alert")).toHaveTextContent("openai:gpt-4.1");
  expect(submitMock).not.toHaveBeenCalled();
});
```

- [ ] **Step 3: 实现前端 capability fetch**

在 `src/features/chat/extensions/attachments/api.ts` 增加：

```ts
import type { AttachmentModelCapability } from "./types";

export async function fetchAttachmentCapabilities(apiUrl: string): Promise<AttachmentModelCapability> {
  const response = await fetch(`${apiUrl}/api/models/attachment-capabilities`);
  if (!response.ok) {
    throw new Error("无法加载附件模型能力");
  }
  const body = await response.json();
  const defaultModel = body.models?.[0] ?? {};
  return {
    supports: {
      image: Boolean(defaultModel.image),
      pdf: Boolean(defaultModel.pdf),
      text: Boolean(defaultModel.text ?? true),
    },
    supportedModels: Array.isArray(body.models)
      ? body.models.filter((model: { pdf?: boolean; image?: boolean; text?: boolean }) => model.pdf || model.image || model.text).map((model: { name: string }) => model.name)
      : [],
  };
}
```

- [ ] **Step 4: ChatLayout 加载 capability 并清理附件**

在 `ChatLayout.tsx` 增加 capability state：

```ts
const [attachmentCapability, setAttachmentCapability] = useState({
  supports: { image: true, pdf: true, text: true },
  supportedModels: [],
});
```

mount 时加载：

```ts
useEffect(() => {
  void fetchAttachmentCapabilities(AGENT_SERVER_URL)
    .then(setAttachmentCapability)
    .catch(() => {
      setAttachmentCapability({
        supports: { image: false, pdf: false, text: true },
        supportedModels: [],
      });
    });
}, []);
```

把 `useAttachmentDrafts(...)` 的固定 capability 替换为 `attachmentCapability`。

在 `deleteThread(...)` 成功删除 LangGraph thread 后调用：

```ts
await fetch(`${AGENT_SERVER_URL}/api/threads/${nextThreadId}/attachments`, {
  method: "DELETE",
}).catch(() => undefined);
```

- [ ] **Step 5: 完善 backend capability API**

确保 `GET /api/models/attachment-capabilities` 返回：

```json
{
  "models": [
    {
      "name": "mock:assistant",
      "image": false,
      "pdf": false,
      "text": true,
      "max_file_bytes": 20971520,
      "max_pdf_pages": 20,
      "max_text_chars": 80000,
      "native_pdf": false
    }
  ]
}
```

- [ ] **Step 6: 运行前后端聚焦测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_attachments_store.py backend/tests/test_attachments_converters.py backend/tests/test_attachments_api.py backend/tests/test_attachments_tools.py backend/tests/test_attachments_agent_adapter.py -q
npm run test -- src/test/chat-attachments-validation.test.ts src/test/chat-attachments-upload.test.tsx src/test/chat-attachments-preview.test.tsx src/test/chat-layout.test.tsx
```

Expected: 全部 PASS。

- [ ] **Step 7: 运行构建**

Run:

```powershell
npm run build
```

Expected: TypeScript 和 Vite build 成功。

- [ ] **Step 8: 提交**

```powershell
git add backend/app/api/routers/attachments.py src/features/chat/extensions/attachments/api.ts src/features/chat/ChatLayout.tsx src/test/chat-harness.tsx src/test/chat-layout.test.tsx
git commit -m "feat: enforce attachment model capabilities"
```

---

### Task 11: 最终回归和文档同步

**Files:**

- Modify: `docs/reference/api-chat-runtime.md`
- Modify: `docs/reference/configuration.md`
- Modify: `docs/CHANGELOG.md`

- [ ] **Step 1: 更新 API runtime 文档**

在 `docs/reference/api-chat-runtime.md` 增加附件章节，写入：

```markdown
## Thread Attachments

聊天附件使用线程级持久存储。前端发送带附件消息时先上传附件，再通过 `stream.submit` 提交 `pending_attachments`。LangGraph checkpoint 只保存附件引用和轻量 metadata。

主要接口：

- `POST /api/threads/{thread_id}/attachments`
- `GET /api/threads/{thread_id}/attachments`
- `GET /api/threads/{thread_id}/attachments/{attachment_id}`
- `GET /api/threads/{thread_id}/attachments/{attachment_id}/content`
- `GET /api/threads/{thread_id}/attachments/{attachment_id}/download`
- `GET /api/threads/{thread_id}/attachments/{attachment_id}/thumbnail`
- `PATCH /api/threads/{thread_id}/attachments/{attachment_id}`
- `DELETE /api/threads/{thread_id}/attachments/{attachment_id}`
- `DELETE /api/threads/{thread_id}/attachments`
- `GET /api/models/attachment-capabilities`
```

- [ ] **Step 2: 更新配置文档**

在 `docs/reference/configuration.md` 增加：

```markdown
### Attachments

- `OPENDESIGN_ATTACHMENT_DB`
  - 默认：`.langgraph_api/opendesign-attachments.sqlite`
- `OPENDESIGN_ATTACHMENT_STORAGE_ROOT`
  - 默认：`.langgraph_api/attachments`

附件二进制和抽取文本不进入 LangGraph checkpoint。
```

- [ ] **Step 3: 更新 changelog**

在 `docs/CHANGELOG.md` 顶部新增：

```markdown
- 新增 Chat Attachments Extension：支持线程级图片/PDF/TXT/MD 附件上传、轻量预览、详情弹层、后端转换、模型能力校验和历史附件工具。
```

- [ ] **Step 4: 运行全量测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
npm run test
npm run build
```

Expected: 全部 PASS。

- [ ] **Step 5: 检查没有第三方 UI 包**

Run:

```powershell
Select-String -Path package.json,src\\**\\*.ts,src\\**\\*.tsx -Pattern "assistant-ui|elements.ai-sdk" -CaseSensitive
```

Expected: `package.json` 和源代码没有新增 `assistant-ui` 或 AI Elements import；文档引用可以存在于 `docs/`。

- [ ] **Step 6: 最终提交**

```powershell
git add docs/reference/api-chat-runtime.md docs/reference/configuration.md docs/CHANGELOG.md
git commit -m "docs: document chat attachment runtime"
```

---

## 自检清单

- [ ] Spec 中的类型、限制、存储、工具、UI、测试都有对应 task。
- [ ] 每个 task 都有失败测试、运行命令、实现步骤、通过验证和提交步骤。
- [ ] 没有引入 `assistant-ui` 或 AI Elements 运行时依赖。
- [ ] 后端 checkpoint 只保存轻量 refs。
- [ ] 图片历史读取通过 `pending_attachment_reads` 可重新注入模型视图。
- [ ] PDF 不做 OCR，扫描版无文本 PDF 返回明确错误。
- [ ] `delete_attachment` 是软删除，thread 删除才物理清理。
- [ ] 现有 chat、Dlubal、MCP、审批、task/team 流程都有回归验证。
