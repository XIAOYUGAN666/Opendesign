# 知识库重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 删除旧 Dlubal 专项知识库实现，交付一个支持文件、目录、网址三类来源的主线 RAG 知识库薄切片。

**Architecture:** 后端按 `api / storage / ingestion / indexing / retrieval / agent` 分层；SQLite 保存元数据、任务、配置和 FTS5 全文索引，Chroma 保存 chunk 向量。前端替换为中文知识库工作台，Tauri 负责本机文件和目录选择，智能体通过专门的 Knowledge Subagent 使用带引用的混合检索结果。

**Tech Stack:** FastAPI、SQLite/FTS5、LangChain Document/Text Splitter/OpenAIEmbeddings、Chroma、Deep Agents subagents、React/Vitest、Tauri v2 dialog plugin、pytest。

---

## 执行原则

- 每个任务按 TDD 做：先写失败测试，再写实现，再跑对应测试。
- 每个任务完成后单独提交，提交信息使用 `feat:`、`test:`、`refactor:` 或 `docs:`。
- 执行前先用 `superpowers:using-git-worktrees` 创建隔离工作区，避免污染当前工作区。
- 不把 `.superpowers/brainstorm/` 临时目录加入提交。
- 不保留旧 Dlubal 知识库 API 作为主流程；旧测试要替换成新知识库测试。
- 真实 embedding 和 Chroma 写入在单元测试中使用 fake adapter，不调用外部模型。

## 文件结构总览

删除旧文件：

```text
backend/app/modules/knowledge/api.py
backend/app/modules/knowledge/indexer.py
backend/app/modules/knowledge/rag.py
backend/app/modules/knowledge/runtime.py
backend/app/modules/knowledge/sources.py
backend/app/modules/knowledge/store.py
backend/app/modules/knowledge/tools.py
backend/tests/modules/knowledge/test_dlubal_knowledge_tool.py
backend/tests/modules/knowledge/test_dlubal_rag.py
backend/tests/modules/knowledge/test_sources.py
```

创建后端文件：

```text
backend/app/modules/knowledge/api/__init__.py
backend/app/modules/knowledge/api/router.py
backend/app/modules/knowledge/api/schemas.py
backend/app/modules/knowledge/storage/files.py
backend/app/modules/knowledge/storage/repository.py
backend/app/modules/knowledge/storage/migrations.py
backend/app/modules/knowledge/ingestion/jobs.py
backend/app/modules/knowledge/ingestion/pipeline.py
backend/app/modules/knowledge/ingestion/splitters.py
backend/app/modules/knowledge/ingestion/parsers/__init__.py
backend/app/modules/knowledge/ingestion/parsers/base.py
backend/app/modules/knowledge/ingestion/parsers/pdf.py
backend/app/modules/knowledge/ingestion/parsers/text.py
backend/app/modules/knowledge/ingestion/parsers/markdown.py
backend/app/modules/knowledge/ingestion/parsers/docx.py
backend/app/modules/knowledge/ingestion/parsers/url.py
backend/app/modules/knowledge/indexing/fts.py
backend/app/modules/knowledge/indexing/vector.py
backend/app/modules/knowledge/indexing/hybrid.py
backend/app/modules/knowledge/retrieval/service.py
backend/app/modules/knowledge/retrieval/citations.py
backend/app/modules/knowledge/retrieval/evaluator.py
backend/app/modules/knowledge/agent/subagent.py
backend/app/modules/knowledge/agent/tools.py
backend/app/modules/knowledge/agent/prompts.py
backend/app/modules/knowledge/models.py
backend/app/modules/knowledge/settings.py
```

创建后端测试：

```text
backend/tests/modules/knowledge/test_repository.py
backend/tests/modules/knowledge/test_file_storage.py
backend/tests/modules/knowledge/test_api.py
backend/tests/modules/knowledge/test_parsers.py
backend/tests/modules/knowledge/test_pipeline.py
backend/tests/modules/knowledge/test_hybrid_retrieval.py
backend/tests/modules/knowledge/test_knowledge_agent.py
```

修改后端集成点：

```text
backend/app/api/app.py
backend/app/platform/config.py
backend/app/agent/coordinator/subagents.py
backend/app/agent/coordinator/tools.py
backend/app/agent/capabilities/catalog.py
backend/tests/api/test_admin.py
backend/tests/agent/test_coordinator_factory.py
backend/requirements.txt
```

创建前端文件：

```text
src/features/admin/knowledge/KnowledgeWorkbenchPage.tsx
src/features/admin/knowledge/api.ts
src/features/admin/knowledge/types.ts
src/features/admin/knowledge/components/SourceTabs.tsx
src/features/admin/knowledge/components/FileSourcePanel.tsx
src/features/admin/knowledge/components/DirectorySourcePanel.tsx
src/features/admin/knowledge/components/UrlSourcePanel.tsx
src/features/admin/knowledge/components/UrlDialog.tsx
src/features/admin/knowledge/components/ChunkPreviewDrawer.tsx
src/features/admin/knowledge/components/RetrievalTestPanel.tsx
src/features/admin/knowledge/components/KnowledgeConfigPanel.tsx
src/features/admin/knowledge/components/KnowledgeLogsPanel.tsx
src/features/admin/knowledge/nativeDialog.ts
src/test/knowledge-admin-workbench.test.tsx
```

修改前端和桌面文件：

```text
src/features/admin/pages/KnowledgeAdminPage.tsx
src/features/admin/pages/AdminPage.tsx
src/features/admin/api.ts
src/main.css
src/test/admin-ui.test.tsx
src/test/chat-harness.tsx
package.json
package-lock.json
src-tauri/Cargo.toml
src-tauri/Cargo.lock
src-tauri/src/main.rs
src-tauri/capabilities/default.json
```

## Task 1: 配置和依赖改成通用知识库

**Files:**
- Modify: `backend/app/platform/config.py`
- Modify: `backend/requirements.txt`
- Modify: `backend/tests/platform/test_config.py`
- Modify: `backend/tests/conftest.py`

- [ ] **Step 1: 写失败测试，确认新配置字段存在**

在 `backend/tests/platform/test_config.py` 增加：

```python
def test_settings_exposes_generic_knowledge_paths(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENDESIGN_KNOWLEDGE_STORAGE_ROOT", str(tmp_path / "knowledge-files"))
    monkeypatch.setenv("OPENDESIGN_KNOWLEDGE_VECTORSTORE_PATH", str(tmp_path / "knowledge-vector"))
    monkeypatch.setenv("OPENDESIGN_KNOWLEDGE_EMBEDDING_MODEL", "text-embedding-3-small")

    from app.platform.config import load_settings

    settings = load_settings()

    assert settings.knowledge_storage_root == tmp_path / "knowledge-files"
    assert settings.knowledge_vectorstore_path == tmp_path / "knowledge-vector"
    assert settings.knowledge_embedding_model == "text-embedding-3-small"
```

- [ ] **Step 2: 跑配置测试，确认失败点是字段不存在**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\platform\test_config.py::test_settings_exposes_generic_knowledge_paths -q
```

Expected: FAIL，错误包含 `AttributeError` 或 dataclass 初始化缺少字段。

- [ ] **Step 3: 修改 `AppSettings`**

在 `backend/app/platform/config.py` 中把 Dlubal 专项字段替换为通用字段：

```python
@dataclass(slots=True)
class AppSettings:
    default_model: str
    checkpoint_db_path: Path
    memory_store_db_path: Path
    admin_db_path: Path
    attachment_db_path: Path
    attachment_storage_root: Path
    knowledge_storage_root: Path
    knowledge_vectorstore_path: Path
    knowledge_embedding_model: str
    mcp_servers: dict[str, dict[str, Any]]
    mcp_config_path: Path
    attachment_capabilities: dict[str, Any]
    skills_dir: Path
```

在 `load_settings()` 中增加：

```python
knowledge_storage_root = Path(
    os.getenv(
        "OPENDESIGN_KNOWLEDGE_STORAGE_ROOT",
        str(repo_dir / ".langgraph_api" / "knowledge" / "files"),
    )
)
knowledge_vectorstore_path = Path(
    os.getenv(
        "OPENDESIGN_KNOWLEDGE_VECTORSTORE_PATH",
        str(repo_dir / ".langgraph_api" / "knowledge" / "chroma"),
    )
)
knowledge_embedding_model = os.getenv(
    "OPENDESIGN_KNOWLEDGE_EMBEDDING_MODEL",
    "text-embedding-3-large",
).strip()
```

返回 `AppSettings` 时传入对应字段。

- [ ] **Step 4: 修改后端依赖**

在 `backend/requirements.txt` 增加：

```text
beautifulsoup4>=4.12.0
python-docx>=1.1.0
```

保持已有 `pypdf`、`python-multipart`、`langchain-chroma`、`langchain-text-splitters`。

- [ ] **Step 5: 更新测试默认环境**

在 `backend/tests/conftest.py` 增加：

```python
os.environ.setdefault(
    "OPENDESIGN_KNOWLEDGE_STORAGE_ROOT",
    str(_TEST_RUNTIME_DIR / "knowledge-files"),
)
os.environ.setdefault(
    "OPENDESIGN_KNOWLEDGE_VECTORSTORE_PATH",
    str(_TEST_RUNTIME_DIR / "knowledge-vector"),
)
os.environ.setdefault("OPENDESIGN_KNOWLEDGE_EMBEDDING_MODEL", "text-embedding-3-small")
```

- [ ] **Step 6: 跑配置测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\platform\test_config.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交**

```powershell
git add backend/app/platform/config.py backend/requirements.txt backend/tests/platform/test_config.py backend/tests/conftest.py
git commit -m "refactor: add generic knowledge settings"
```

## Task 2: 建立 SQLite schema、模型和 repository

**Files:**
- Delete: old `backend/app/modules/knowledge/store.py`
- Modify: `backend/app/modules/knowledge/models.py`
- Create: `backend/app/modules/knowledge/settings.py`
- Create: `backend/app/modules/knowledge/storage/migrations.py`
- Create: `backend/app/modules/knowledge/storage/repository.py`
- Test: `backend/tests/modules/knowledge/test_repository.py`

- [ ] **Step 1: 写 repository 失败测试**

创建 `backend/tests/modules/knowledge/test_repository.py`：

```python
from pathlib import Path

from app.modules.knowledge.models import (
    KnowledgeConfig,
    KnowledgeSourceCreate,
    SourceType,
)
from app.modules.knowledge.storage.repository import KnowledgeRepository


def test_repository_creates_source_document_chunk_and_fts_rows(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri=str(tmp_path / "guide.md"),
            display_name="guide.md",
            metadata={"origin": "test"},
        )
    )
    document = repo.upsert_document(
        source_id=source.id,
        uri=source.uri,
        file_name="guide.md",
        mime_type="text/markdown",
        content_hash="hash-1",
        size_bytes=42,
        metadata={"title": "Guide"},
    )
    chunk = repo.replace_document_chunks(
        document_id=document.id,
        source_id=source.id,
        chunks=[
            {
                "chunk_index": 0,
                "content": "OpenDesign 使用混合检索回答问题。",
                "content_hash": "chunk-hash-1",
                "metadata": {"page": None, "title": "Guide", "start_index": 0},
            }
        ],
    )[0]

    assert source.status == "pending"
    assert document.source_id == source.id
    assert chunk.document_id == document.id
    assert repo.search_fts("混合检索", limit=5)[0].chunk_id == chunk.id


def test_repository_updates_config_and_job_status(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    config = repo.save_config(
        KnowledgeConfig(chunk_size=800, chunk_overlap=120, similarity_threshold=0.2, vector_weight=0.3)
    )
    job = repo.create_job(source_id=None, job_type="parse")
    repo.update_job(job.id, status="running", progress=0.5)
    repo.update_job(job.id, status="completed", progress=1.0, finished=True)

    assert config.chunk_size == 800
    assert repo.get_config().vector_weight == 0.3
    assert repo.list_jobs()[0].status == "completed"
```

- [ ] **Step 2: 跑 repository 测试，确认失败**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_repository.py -q
```

Expected: FAIL，错误为模块或类型不存在。

- [ ] **Step 3: 定义模型**

在 `backend/app/modules/knowledge/models.py` 写入这些核心类型：

```python
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class SourceType(StrEnum):
    FILE = "file"
    DIRECTORY = "directory"
    URL = "url"


class SourceStatus(StrEnum):
    PENDING = "pending"
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    PARSING = "parsing"
    INDEXED = "indexed"
    FAILED = "failed"
    DISABLED = "disabled"


@dataclass(slots=True)
class KnowledgeConfig:
    chunk_size: int = 1000
    chunk_overlap: int = 150
    similarity_threshold: float = 0.2
    vector_weight: float = 0.3
    top_k: int = 8


@dataclass(slots=True)
class KnowledgeSourceCreate:
    source_type: SourceType
    uri: str
    display_name: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class KnowledgeSource:
    id: str
    source_type: SourceType
    uri: str
    display_name: str
    enabled: bool
    status: SourceStatus
    metadata: dict[str, Any]
    size_bytes: int | None
    content_hash: str | None
    error_message: str | None
    error_detail: str | None
    created_at: str
    updated_at: str
```

同文件继续定义这些 dataclass：

- `KnowledgeDocument`：`id`、`source_id`、`uri`、`file_name`、`mime_type`、`content_hash`、`size_bytes`、`metadata`、`created_at`、`updated_at`。
- `KnowledgeChunk`：`id`、`document_id`、`source_id`、`chunk_index`、`content`、`content_hash`、`metadata`、`created_at`。
- `KnowledgeJob`：`id`、`source_id`、`job_type`、`status`、`progress`、`started_at`、`finished_at`、`error_message`、`error_detail`。
- `FtsHit`：`chunk_id`、`source_id`、`document_id`、`keyword_score`。
- `RetrievalHit`：`chunk_id`、`source_id`、`document_id`、`content`、`citation`、`keyword_score`、`vector_score`、`combined_score`、`metadata`。
- `RetrievalResult`：`query`、`hits`。

- [ ] **Step 4: 实现 migrations**

在 `backend/app/modules/knowledge/storage/migrations.py` 提供 `setup_database(conn)`，创建：

```sql
CREATE TABLE IF NOT EXISTS knowledge_sources (
  id TEXT PRIMARY KEY,
  source_type TEXT NOT NULL,
  uri TEXT NOT NULL,
  display_name TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  size_bytes INTEGER,
  content_hash TEXT,
  error_message TEXT,
  error_detail TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_documents (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  uri TEXT NOT NULL,
  file_name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  size_bytes INTEGER,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(source_id) REFERENCES knowledge_sources(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
  id TEXT PRIMARY KEY,
  document_id TEXT NOT NULL,
  source_id TEXT NOT NULL,
  chunk_index INTEGER NOT NULL,
  content TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  FOREIGN KEY(document_id) REFERENCES knowledge_documents(id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES knowledge_sources(id) ON DELETE CASCADE
);

CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_chunks_fts
USING fts5(chunk_id UNINDEXED, source_id UNINDEXED, document_id UNINDEXED, content);

CREATE TABLE IF NOT EXISTS knowledge_jobs (
  id TEXT PRIMARY KEY,
  source_id TEXT,
  job_type TEXT NOT NULL,
  status TEXT NOT NULL,
  progress REAL NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  error_message TEXT,
  error_detail TEXT
);

CREATE TABLE IF NOT EXISTS knowledge_config (
  id TEXT PRIMARY KEY,
  chunk_size INTEGER NOT NULL,
  chunk_overlap INTEGER NOT NULL,
  similarity_threshold REAL NOT NULL,
  vector_weight REAL NOT NULL,
  top_k INTEGER NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_logs (
  id TEXT PRIMARY KEY,
  source_id TEXT,
  job_id TEXT,
  level TEXT NOT NULL,
  message TEXT NOT NULL,
  detail TEXT,
  created_at TEXT NOT NULL
);
```

`knowledge_config` 只保留一行 `id = 'default'`。

- [ ] **Step 5: 实现 repository**

`backend/app/modules/knowledge/storage/repository.py` 需要包含：

`KnowledgeRepository` 需要包含这些公开方法：

- `__init__(self, db_path: str | Path) -> None`
- `create_source(self, source: KnowledgeSourceCreate) -> KnowledgeSource`
- `get_source(self, source_id: str) -> KnowledgeSource`
- `list_sources(self) -> list[KnowledgeSource]`
- `set_source_enabled(self, source_id: str, enabled: bool) -> KnowledgeSource`
- `delete_source(self, source_id: str) -> None`
- `update_source_status(self, source_id: str, *, status: SourceStatus, error_message: str | None = None, error_detail: str | None = None) -> None`
- `upsert_document(self, *, source_id: str, uri: str, file_name: str, mime_type: str, content_hash: str, size_bytes: int | None, metadata: dict[str, object]) -> KnowledgeDocument`
- `replace_document_chunks(self, *, document_id: str, source_id: str, chunks: list[dict[str, object]]) -> list[KnowledgeChunk]`
- `list_chunks(self, source_id: str) -> list[KnowledgeChunk]`
- `get_chunks_by_ids(self, chunk_ids: list[str]) -> list[KnowledgeChunk]`
- `search_fts(self, query: str, limit: int) -> list[FtsHit]`
- `create_job(self, source_id: str | None, job_type: str) -> KnowledgeJob`
- `update_job(self, job_id: str, *, status: str, progress: float, error_message: str | None = None, error_detail: str | None = None, finished: bool = False) -> None`
- `list_jobs(self) -> list[KnowledgeJob]`
- `save_config(self, config: KnowledgeConfig) -> KnowledgeConfig`
- `get_config(self) -> KnowledgeConfig`

所有 JSON metadata 用 `json.dumps(value, ensure_ascii=False)` 保存，读取时还原为 `dict`。

- [ ] **Step 6: 跑 repository 测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_repository.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交**

```powershell
git add backend/app/modules/knowledge/models.py backend/app/modules/knowledge/settings.py backend/app/modules/knowledge/storage backend/tests/modules/knowledge/test_repository.py
git rm backend/app/modules/knowledge/store.py
git commit -m "feat: add knowledge repository schema"
```

## Task 3: 文件、目录、网址来源 API 和受控文件存储

**Files:**
- Delete: old `backend/app/modules/knowledge/api.py`
- Delete: old `backend/app/modules/knowledge/sources.py`
- Create: `backend/app/modules/knowledge/api/__init__.py`
- Create: `backend/app/modules/knowledge/api/router.py`
- Create: `backend/app/modules/knowledge/api/schemas.py`
- Create: `backend/app/modules/knowledge/storage/files.py`
- Modify: `backend/app/api/app.py`
- Test: `backend/tests/modules/knowledge/test_file_storage.py`
- Test: `backend/tests/modules/knowledge/test_api.py`
- Modify: `backend/tests/api/test_admin.py`

- [ ] **Step 1: 写文件存储失败测试**

创建 `backend/tests/modules/knowledge/test_file_storage.py`：

```python
from pathlib import Path

from app.modules.knowledge.storage.files import KnowledgeFileStorage


def test_storage_copies_selected_file_into_controlled_root(tmp_path: Path):
    source = tmp_path / "案例.md"
    source.write_text("# 标题\n内容", encoding="utf-8")
    storage = KnowledgeFileStorage(tmp_path / "store")

    stored = storage.copy_local_file(source)

    assert stored.storage_path.is_file()
    assert stored.original_path == source
    assert stored.display_name == "案例.md"
    assert stored.size_bytes == source.stat().st_size
    assert stored.content_hash
    assert stored.storage_path.read_text(encoding="utf-8") == "# 标题\n内容"


def test_storage_rejects_unsupported_extension(tmp_path: Path):
    source = tmp_path / "image.png"
    source.write_bytes(b"png")
    storage = KnowledgeFileStorage(tmp_path / "store")

    try:
        storage.copy_local_file(source)
    except ValueError as exc:
        assert "不支持的文件类型" in str(exc)
    else:
        raise AssertionError("png 文件必须被拒绝")
```

- [ ] **Step 2: 写 API 失败测试**

创建 `backend/tests/modules/knowledge/test_api.py`：

```python
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.api.app import app
from app.modules.knowledge.api import router as knowledge_router


def settings_for(tmp_path):
    return SimpleNamespace(
        admin_db_path=tmp_path / "admin.sqlite",
        knowledge_storage_root=tmp_path / "knowledge-files",
        knowledge_vectorstore_path=tmp_path / "knowledge-vector",
        knowledge_embedding_model="text-embedding-3-small",
    )


def test_admin_api_adds_urls_and_lists_sources(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as router_module

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/urls",
        json={"urls": ["https://example.com/a", "https://example.com/b"], "parse_now": False},
    )

    assert response.status_code == 200
    assert response.json()["summary"]["url"] == 2
    sources = client.get("/api/admin/knowledge/sources").json()["items"]
    assert [item["source_type"] for item in sources] == ["url", "url"]


def test_admin_api_imports_local_file_paths(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as router_module

    file_path = tmp_path / "guide.md"
    file_path.write_text("hello", encoding="utf-8")
    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["file"] == 1
    assert body["items"][0]["display_name"] == "guide.md"


def test_admin_api_accepts_multipart_file_upload(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as router_module

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/files/upload",
        files={"files": ("guide.md", b"# title\ncontent", "text/markdown")},
        data={"parse_now": "false"},
    )

    assert response.status_code == 200
    assert response.json()["summary"]["file"] == 1
```

- [ ] **Step 3: 跑 API 测试，确认失败**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_file_storage.py tests\modules\knowledge\test_api.py -q
```

Expected: FAIL，错误为 API、storage 模块或路由不存在。

- [ ] **Step 4: 实现文件存储**

`backend/app/modules/knowledge/storage/files.py` 提供：

```python
SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}

@dataclass(slots=True)
class StoredKnowledgeFile:
    original_path: Path
    storage_path: Path
    display_name: str
    size_bytes: int
    content_hash: str
    mime_type: str


class KnowledgeFileStorage:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def copy_local_file(self, path: str | Path) -> StoredKnowledgeFile:
        path = Path(path)
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError("不支持的文件类型")
        data = path.read_bytes()
        return self._write_bytes(path, data)

    async def save_upload(self, upload: UploadFile) -> StoredKnowledgeFile:
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise ValueError("不支持的文件类型")
        data = await upload.read()
        return self._write_bytes(Path(upload.filename or "upload"), data)

    def scan_directory(self, root: str | Path) -> list[Path]:
        base = Path(root)
        return sorted(
            path for path in base.rglob("*")
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        )
```

存储路径使用 `root / content_hash[:2] / f"{content_hash}{suffix}"`，避免同名文件覆盖。

- [ ] **Step 5: 实现 API schemas**

`backend/app/modules/knowledge/api/schemas.py` 定义：

```python
class UrlCreateRequest(BaseModel):
    urls: list[str]
    parse_now: bool = False


class ImportPathsRequest(BaseModel):
    paths: list[str]
    parse_now: bool = False


class DirectoryCreateRequest(BaseModel):
    path: str
    parse_now: bool = False


class ToggleSourceRequest(BaseModel):
    enabled: bool
```

响应模型保持普通 dict，先让 API 快速稳定。

- [ ] **Step 6: 实现 router**

`backend/app/modules/knowledge/api/router.py` 提供：

`backend/app/modules/knowledge/api/router.py` 需要暴露这些 route 函数：

- `list_sources()`：`GET /api/admin/knowledge/sources`，返回 `{"items": sources}`，其中 `sources` 是 `KnowledgeSource` 字典列表。
- `upload_files(files: list[UploadFile], parse_now: bool)`：`POST /api/admin/knowledge/files/upload`，保存 multipart 文件。
- `import_file_paths(request: ImportPathsRequest)`：`POST /api/admin/knowledge/files/import-paths`，复制本机文件路径。
- `add_directory(request: DirectoryCreateRequest)`：`POST /api/admin/knowledge/directories`，记录目录并扫描支持文件。
- `add_urls(request: UrlCreateRequest)`：`POST /api/admin/knowledge/urls`，一行一个 URL 入库。
- `toggle_source(source_id: str, request: ToggleSourceRequest)`：`POST /api/admin/knowledge/sources/{source_id}/toggle`。
- `delete_source(source_id: str)`：`DELETE /api/admin/knowledge/sources/{source_id}`。

`backend/app/modules/knowledge/api/__init__.py`：

```python
from app.modules.knowledge.api.router import router

__all__ = ["router"]
```

这样 `backend/app/api/app.py` 的 `from app.modules.knowledge.api import router` 继续可用。

- [ ] **Step 7: 更新旧 admin API 测试**

在 `backend/tests/api/test_admin.py` 中删除对 `/api/admin/knowledge/sources/scan`、`/api/admin/knowledge/sources/import`、`/api/admin/knowledge/index/rebuild` 的旧断言，改为新端点：

```python
def test_admin_api_exposes_main_knowledge_source_routes(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as knowledge_router

    monkeypatch.setattr(knowledge_router, "SETTINGS", SETTINGS_WITH_ADMIN_DB(tmp_path / "admin.db"))
    md_path = tmp_path / "案例.md"
    md_path.write_text("hello", encoding="utf-8")
    client = TestClient(app)

    response = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(md_path)], "parse_now": False},
    )

    assert response.status_code == 200
    assert response.json()["summary"]["file"] == 1
```

- [ ] **Step 8: 跑 API 测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_file_storage.py tests\modules\knowledge\test_api.py tests\api\test_admin.py -q
```

Expected: PASS。

- [ ] **Step 9: 提交**

```powershell
git add backend/app/modules/knowledge/api backend/app/modules/knowledge/storage/files.py backend/tests/modules/knowledge/test_file_storage.py backend/tests/modules/knowledge/test_api.py backend/tests/api/test_admin.py
git rm backend/app/modules/knowledge/api.py backend/app/modules/knowledge/sources.py
git commit -m "feat: add knowledge source management api"
```

## Task 4: 解析器、分块和入库 pipeline

**Files:**
- Delete: old `backend/app/modules/knowledge/indexer.py`
- Create: parser files under `backend/app/modules/knowledge/ingestion/parsers/`
- Create: `backend/app/modules/knowledge/ingestion/splitters.py`
- Create: `backend/app/modules/knowledge/ingestion/pipeline.py`
- Create: `backend/app/modules/knowledge/ingestion/jobs.py`
- Test: `backend/tests/modules/knowledge/test_parsers.py`
- Test: `backend/tests/modules/knowledge/test_pipeline.py`

- [ ] **Step 1: 写 parser 失败测试**

创建 `backend/tests/modules/knowledge/test_parsers.py`：

```python
from pathlib import Path

from app.modules.knowledge.ingestion.parsers.markdown import MarkdownParser
from app.modules.knowledge.ingestion.parsers.text import TextParser
from app.modules.knowledge.ingestion.parsers.url import UrlParser


def test_text_and_markdown_parsers_return_langchain_documents(tmp_path: Path):
    txt = tmp_path / "note.txt"
    md = tmp_path / "guide.md"
    txt.write_text("第一段\n第二段", encoding="utf-8")
    md.write_text("# 标题\n正文", encoding="utf-8")

    txt_doc = TextParser().parse(txt, metadata={"source_id": "s1"})[0]
    md_doc = MarkdownParser().parse(md, metadata={"source_id": "s2"})[0]

    assert txt_doc.page_content == "第一段\n第二段"
    assert txt_doc.metadata["source_id"] == "s1"
    assert md_doc.metadata["title"] == "标题"
    assert md_doc.page_content.startswith("# 标题")


def test_url_parser_extracts_readable_text(monkeypatch):
    class FakeResponse:
        def read(self):
            return b"<html><head><title>Example</title></head><body><h1>Hello</h1><p>World</p></body></html>"

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr("urllib.request.urlopen", lambda request, timeout=15: FakeResponse())

    docs = UrlParser().parse("https://example.com", metadata={"source_id": "url-1"})

    assert docs[0].metadata["title"] == "Example"
    assert "Hello" in docs[0].page_content
    assert "World" in docs[0].page_content
```

- [ ] **Step 2: 写 pipeline 失败测试**

创建 `backend/tests/modules/knowledge/test_pipeline.py`：

```python
from pathlib import Path

from app.modules.knowledge.ingestion.pipeline import KnowledgeIngestionPipeline
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


def test_pipeline_parses_splits_and_persists_chunks(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    md = tmp_path / "guide.md"
    md.write_text("OpenDesign 知识库\n\n混合检索可以结合关键词和向量。", encoding="utf-8")
    source = repo.create_source(
        KnowledgeSourceCreate(
            source_type=SourceType.FILE,
            uri=str(md),
            display_name="guide.md",
        )
    )

    result = KnowledgeIngestionPipeline(repo).parse_source(source.id)

    assert result.chunk_count >= 1
    stored_chunks = repo.list_chunks(source.id)
    assert stored_chunks[0].metadata["source_id"] == source.id
    assert "混合检索" in stored_chunks[0].content
```

- [ ] **Step 2.5: 给 parse endpoint 写 API 失败测试**

在 `backend/tests/modules/knowledge/test_api.py` 增加：

```python
def test_parse_source_endpoint_creates_job(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as router_module

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)
    file_path = tmp_path / "guide.md"
    file_path.write_text("hello", encoding="utf-8")
    created = client.post(
        "/api/admin/knowledge/files/import-paths",
        json={"paths": [str(file_path)], "parse_now": False},
    ).json()["items"][0]

    response = client.post(f"/api/admin/knowledge/sources/{created['id']}/parse")

    assert response.status_code == 200
    assert response.json()["job"]["job_type"] == "parse"
```

- [ ] **Step 3: 跑 parser/pipeline 测试，确认失败**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_parsers.py tests\modules\knowledge\test_pipeline.py -q
```

Expected: FAIL，错误为 parser 或 pipeline 不存在。

- [ ] **Step 4: 实现 parser base**

`backend/app/modules/knowledge/ingestion/parsers/base.py`：

```python
from pathlib import Path
from typing import Protocol

from langchain_core.documents import Document


class KnowledgeParser(Protocol):
    def parse(self, source: str | Path, *, metadata: dict[str, object]) -> list[Document]:
        pass
```

- [ ] **Step 5: 实现 TXT/MD/PDF/DOCX/URL parser**

关键行为：

```text
TextParser.parse(path, metadata=base_metadata) 返回一个 Document，page_content 是 UTF-8 文本，metadata 合并 base_metadata、file_name、source_uri。
MarkdownParser.parse(path, metadata=base_metadata) 返回一个 Document，title 使用第一个 "# " 标题，找不到标题时使用文件名。
PdfParser.parse(path, metadata=base_metadata) 使用 langchain_community.document_loaders.PyPDFLoader，保留 page metadata。
DocxParser.parse(path, metadata=base_metadata) 使用 docx.Document 读取段落，空段落跳过。
UrlParser.parse(url, metadata=base_metadata) 使用 urllib.request.urlopen + BeautifulSoup 提取 title 和 body 文本。
```

所有 parser 都必须保留 `source_id`、`document_id`、`source_type`、`source_uri`。

- [ ] **Step 6: 实现 splitter**

`backend/app/modules/knowledge/ingestion/splitters.py`：

```python
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.modules.knowledge.models import KnowledgeConfig


def split_documents(documents: list[Document], config: KnowledgeConfig) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.chunk_size,
        chunk_overlap=config.chunk_overlap,
        add_start_index=True,
    )
    return splitter.split_documents(documents)
```

- [ ] **Step 7: 实现 pipeline**

`KnowledgeIngestionPipeline.parse_source(source_id)` 流程：

```text
读取 source -> upsert document -> 选择 parser -> split_documents -> replace_document_chunks -> 更新 source 状态
```

返回对象包含：

```python
@dataclass(slots=True)
class ParseResult:
    source_id: str
    document_count: int
    chunk_count: int
```

失败时：

```python
repo.update_source_status(source_id, status=SourceStatus.FAILED, error_message="解析失败", error_detail=str(exc))
```

- [ ] **Step 8: 实现后台任务入口**

`backend/app/modules/knowledge/ingestion/jobs.py` 提供：

```python
async def parse_source_job(repo: KnowledgeRepository, source_id: str) -> None:
    await asyncio.to_thread(KnowledgeIngestionPipeline(repo).parse_source, source_id)
```

API 的 `parse_now` 后续可以调用这个入口。

- [ ] **Step 8.5: 接入 parse endpoint**

在 `backend/app/modules/knowledge/api/router.py` 中实现 `POST /api/admin/knowledge/sources/{source_id}/parse`：

```python
@router.post("/api/admin/knowledge/sources/{source_id}/parse")
async def parse_source(source_id: str, background_tasks: BackgroundTasks):
    repo = knowledge_repository()
    job = await asyncio.to_thread(repo.create_job, source_id, "parse")
    background_tasks.add_task(parse_source_job, repo, source_id)
    return {"job": job_to_dict(job)}
```

`files/import-paths`、`files/upload`、`directories`、`urls` 的 `parse_now=True` 分支也复用 `parse_source_job`。

- [ ] **Step 9: 跑 parser/pipeline/API 测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_parsers.py tests\modules\knowledge\test_pipeline.py tests\modules\knowledge\test_api.py -q
```

Expected: PASS。

- [ ] **Step 10: 提交**

```powershell
git add backend/app/modules/knowledge/ingestion backend/tests/modules/knowledge/test_parsers.py backend/tests/modules/knowledge/test_pipeline.py
git rm backend/app/modules/knowledge/indexer.py
git commit -m "feat: add knowledge ingestion pipeline"
```

## Task 5: FTS5 + Chroma 混合检索和检索测试 API

**Files:**
- Create: `backend/app/modules/knowledge/indexing/fts.py`
- Create: `backend/app/modules/knowledge/indexing/vector.py`
- Create: `backend/app/modules/knowledge/indexing/hybrid.py`
- Create: `backend/app/modules/knowledge/retrieval/service.py`
- Create: `backend/app/modules/knowledge/retrieval/citations.py`
- Create: `backend/app/modules/knowledge/retrieval/evaluator.py`
- Modify: `backend/app/modules/knowledge/api/router.py`
- Modify: `backend/app/modules/knowledge/api/schemas.py`
- Test: `backend/tests/modules/knowledge/test_hybrid_retrieval.py`
- Test: `backend/tests/modules/knowledge/test_api.py`

- [ ] **Step 1: 写混合检索失败测试**

在 `backend/tests/modules/knowledge/test_hybrid_retrieval.py`：

```python
from pathlib import Path

from app.modules.knowledge.indexing.hybrid import HybridRetriever
from app.modules.knowledge.models import KnowledgeSourceCreate, SourceType
from app.modules.knowledge.storage.repository import KnowledgeRepository


class FakeVectorIndex:
    def search(self, query: str, *, k: int):
        return [
            {"chunk_id": "chunk-b", "vector_score": 0.9},
            {"chunk_id": "chunk-a", "vector_score": 0.4},
        ]

    def upsert_chunks(self, chunks):
        self.last_chunks = list(chunks)


def test_hybrid_retriever_combines_keyword_and_vector_scores(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / "knowledge.sqlite")
    source = repo.create_source(
        KnowledgeSourceCreate(source_type=SourceType.FILE, uri="file:///a.md", display_name="a.md")
    )
    doc = repo.upsert_document(
        source_id=source.id,
        uri="file:///a.md",
        file_name="a.md",
        mime_type="text/markdown",
        content_hash="doc-hash",
        size_bytes=100,
        metadata={},
    )
    chunks = repo.replace_document_chunks(
        document_id=doc.id,
        source_id=source.id,
        chunks=[
            {"chunk_index": 0, "content": "关键词 检索", "content_hash": "a", "metadata": {"title": "A"}},
            {"chunk_index": 1, "content": "向量 语义", "content_hash": "b", "metadata": {"title": "B"}},
        ],
    )

    result = HybridRetriever(repo, FakeVectorIndex()).search(
        "关键词",
        top_k=5,
        vector_weight=0.3,
        similarity_threshold=0.0,
    )

    assert {hit.chunk_id for hit in result.hits} == {chunks[0].id, chunks[1].id}
    assert result.hits[0].combined_score >= result.hits[-1].combined_score
    assert result.hits[0].citation
```

- [ ] **Step 2: 写检索测试 API 失败测试**

在 `backend/tests/modules/knowledge/test_api.py` 增加：

```python
def test_retrieval_test_endpoint_returns_hits(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as router_module

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)
    client.post("/api/admin/knowledge/urls", json={"urls": ["https://example.com"], "parse_now": False})

    def fake_search(query, *, top_k, vector_weight, similarity_threshold, source_ids=None):
        return {
            "query": query,
            "hits": [
                {
                    "chunk_id": "chunk-1",
                    "content": "命中的内容",
                    "citation": "https://example.com",
                    "keyword_score": 0.8,
                    "vector_score": 0.4,
                    "combined_score": 0.68,
                }
            ],
        }

    monkeypatch.setattr(router_module, "run_retrieval_test", fake_search)
    response = client.post("/api/admin/knowledge/retrieval-test", json={"query": "内容"})

    assert response.status_code == 200
    assert response.json()["hits"][0]["citation"] == "https://example.com"
```

- [ ] **Step 3: 跑失败测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_hybrid_retrieval.py tests\modules\knowledge\test_api.py -q
```

Expected: FAIL，错误为检索模块或 endpoint 不存在。

- [ ] **Step 4: 实现 vector adapter**

`backend/app/modules/knowledge/indexing/vector.py`：

`ChromaVectorIndex` 公开方法：

- `__init__(self, persist_directory: Path, embedding_model: str, collection_name: str = "opendesign_knowledge") -> None`
- `upsert_chunks(self, chunks: list[KnowledgeChunk]) -> None`
- `search(self, query: str, *, k: int) -> list[dict[str, float | str]]`

测试中继续使用 fake vector，不直接调用 OpenAI。

- [ ] **Step 5: 实现 hybrid scoring**

`backend/app/modules/knowledge/indexing/hybrid.py`：

`HybridRetriever` 公开方法：

- `__init__(self, repo: KnowledgeRepository, vector_index: VectorIndexProtocol) -> None`
- `search(self, query: str, *, top_k: int, vector_weight: float, similarity_threshold: float, source_ids: list[str] | None = None) -> RetrievalResult`

评分公式：

```python
combined_score = keyword_score * (1 - vector_weight) + vector_score * vector_weight
```

FTS5 分数需要归一化到 `0..1`。Chroma 距离如果是距离值，要转换为相似度：

```python
vector_score = max(0.0, 1.0 - distance)
```

- [ ] **Step 6: 实现 citation 和 retrieval service**

`citations.py`：

```python
def format_citation(hit: KnowledgeChunk) -> str:
    if hit.metadata.get("page") is not None:
        return f"{hit.metadata.get('file_name') or hit.source_id} p.{int(hit.metadata['page']) + 1}"
    return str(hit.metadata.get("source_uri") or hit.metadata.get("url") or hit.source_id)
```

`service.py` 提供 `run_retrieval_test(query: str, *, top_k: int | None, vector_weight: float | None, similarity_threshold: float | None, source_ids: list[str] | None) -> RetrievalResult`，读取 config 默认值，调用 `HybridRetriever`。

- [ ] **Step 7: 加 API**

`schemas.py` 增加：

```python
class RetrievalTestRequest(BaseModel):
    query: str
    similarity_threshold: float | None = None
    vector_weight: float | None = None
    top_k: int | None = None
    source_ids: list[str] | None = None
```

`router.py` 增加：

`router.py` 增加：

- `retrieval_test(request: RetrievalTestRequest)`：`POST /api/admin/knowledge/retrieval-test`，返回 `RetrievalResult` 字典。
- `list_source_chunks(source_id: str)`：`GET /api/admin/knowledge/sources/{source_id}/chunks`，返回 `{"items": chunks}`。

- [ ] **Step 8: 跑检索测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_hybrid_retrieval.py tests\modules\knowledge\test_api.py -q
```

Expected: PASS。

- [ ] **Step 9: 提交**

```powershell
git add backend/app/modules/knowledge/indexing backend/app/modules/knowledge/retrieval backend/app/modules/knowledge/api backend/tests/modules/knowledge/test_hybrid_retrieval.py backend/tests/modules/knowledge/test_api.py
git commit -m "feat: add hybrid knowledge retrieval"
```

## Task 6: Knowledge Subagent 和工具接入

**Files:**
- Delete: old `backend/app/modules/knowledge/rag.py`
- Delete: old `backend/app/modules/knowledge/runtime.py`
- Delete: old `backend/app/modules/knowledge/tools.py`
- Create: `backend/app/modules/knowledge/agent/subagent.py`
- Create: `backend/app/modules/knowledge/agent/tools.py`
- Create: `backend/app/modules/knowledge/agent/prompts.py`
- Modify: `backend/app/agent/coordinator/subagents.py`
- Modify: `backend/app/agent/coordinator/tools.py`
- Modify: `backend/app/agent/capabilities/catalog.py`
- Test: `backend/tests/modules/knowledge/test_knowledge_agent.py`
- Modify: `backend/tests/agent/test_coordinator_factory.py`

- [ ] **Step 1: 写工具和 subagent 失败测试**

创建 `backend/tests/modules/knowledge/test_knowledge_agent.py`：

```python
import json

from app.modules.knowledge.agent.tools import build_knowledge_search_tool


class FakeRetrievalService:
    def search(self, query, *, top_k, vector_weight, similarity_threshold, source_ids=None):
        return {
            "query": query,
            "hits": [
                {
                    "chunk_id": "chunk-1",
                    "content": "OpenDesign 支持混合检索。",
                    "citation": "guide.md",
                    "combined_score": 0.91,
                }
            ],
        }


def test_knowledge_search_tool_returns_structured_json():
    tool = build_knowledge_search_tool(FakeRetrievalService())

    payload = json.loads(tool.invoke({"query": "混合检索", "k": 3}))

    assert payload["status"] == "ready"
    assert payload["query"] == "混合检索"
    assert payload["hits"][0]["citation"] == "guide.md"
    assert payload["answer_policy"]
```

- [ ] **Step 2: 跑失败测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_knowledge_agent.py -q
```

Expected: FAIL，错误为 agent 工具不存在。

- [ ] **Step 3: 实现知识库工具**

`backend/app/modules/knowledge/agent/tools.py`：

```python
ANSWER_POLICY = "只使用检索返回的知识库证据回答；必须保留 citation；证据不足时说明缺少信息。"


def build_knowledge_search_tool(service):
    def search_knowledge(query: str, k: int = 8) -> str:
        result = service.search(
            query,
            top_k=k,
            vector_weight=0.3,
            similarity_threshold=0.2,
        )
        hits = result.get("hits", [])
        status = "ready" if hits else "no_hits"
        return json.dumps(
            {
                "status": status,
                "query": query,
                "hits": hits,
                "answer_policy": ANSWER_POLICY,
                "error": None if hits else "知识库没有命中足够相关的内容",
            },
            ensure_ascii=False,
        )

    return StructuredTool.from_function(
        func=search_knowledge,
        name="search_knowledge",
        description="搜索 OpenDesign 主知识库，返回带 citation 的证据片段。",
    )
```

- [ ] **Step 4: 实现 subagent 描述**

`backend/app/modules/knowledge/agent/subagent.py`：

```python
KNOWLEDGE_SUBAGENT_NAME = "knowledge-researcher"


def build_knowledge_subagent(knowledge_tools, interrupt_on):
    return {
        "name": KNOWLEDGE_SUBAGENT_NAME,
        "description": "检索 OpenDesign 主知识库，回答需要项目文档、PDF、URL、目录资料支撑的问题。",
        "system_prompt": KNOWLEDGE_SUBAGENT_PROMPT,
        "tools": list(knowledge_tools),
        "interrupt_on": interrupt_on,
    }
```

`prompts.py` 中要求输出包含 `answer`、`citations`、`confidence`、`missing_info`。

- [ ] **Step 5: 替换 coordinator subagents**

在 `backend/app/agent/coordinator/subagents.py` 中：

```python
from app.modules.knowledge.agent.subagent import build_knowledge_subagent
```

把旧的 `knowledge-researcher` 与 `rfem-docs-researcher` 两个知识类 subagent 合并为一个通用 Knowledge Subagent。RFEM 工程 subagent 和附件 subagent 保留。

- [ ] **Step 6: 更新工具分组**

在 `backend/app/agent/coordinator/tools.py` 中，`group_tools_for_coordinator` 继续把 metadata group 为 `knowledge` 的工具放入 `knowledge_tools`。删除 `dlubal_knowledge` 专项判断。

`backend/app/agent/capabilities/catalog.py` 中把 `is_dlubal_knowledge_tool` 替换为 `is_knowledge_tool`，识别 `search_knowledge`。

- [ ] **Step 7: 跑 agent 测试**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge\test_knowledge_agent.py tests\agent\test_coordinator_factory.py -q
```

Expected: PASS。

- [ ] **Step 8: 提交**

```powershell
git add backend/app/modules/knowledge/agent backend/app/agent/coordinator/subagents.py backend/app/agent/coordinator/tools.py backend/app/agent/capabilities/catalog.py backend/tests/modules/knowledge/test_knowledge_agent.py backend/tests/agent/test_coordinator_factory.py
git rm backend/app/modules/knowledge/rag.py backend/app/modules/knowledge/runtime.py backend/app/modules/knowledge/tools.py
git commit -m "feat: add knowledge subagent retrieval tool"
```

## Task 7: 前端中文知识库工作台

**Files:**
- Replace: `src/features/admin/pages/KnowledgeAdminPage.tsx`
- Create: `src/features/admin/knowledge/*`
- Modify: `src/features/admin/pages/AdminPage.tsx`
- Modify: `src/features/admin/api.ts`
- Modify: `src/main.css`
- Modify: `src/test/chat-harness.tsx`
- Replace old admin assertions in `src/test/admin-ui.test.tsx`
- Test: `src/test/knowledge-admin-workbench.test.tsx`

- [ ] **Step 1: 写工作台失败测试**

创建 `src/test/knowledge-admin-workbench.test.tsx`：

```tsx
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import KnowledgeAdminPage from "../features/admin/pages/KnowledgeAdminPage";
import { jsonResponse } from "./chat-harness";

function mockKnowledgeFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/api/admin/knowledge/sources") && method === "GET") {
      return jsonResponse({
        items: [
          {
            id: "source-1",
            source_type: "file",
            display_name: "案例2 柔性光伏支架.pdf",
            uri: "file:///case.pdf",
            enabled: true,
            status: "indexed",
            chunk_count: 12,
            updated_at: "2026-05-27T17:12:00Z",
          },
        ],
      });
    }
    if (url.endsWith("/api/admin/knowledge/retrieval-test") && method === "POST") {
      return jsonResponse({
        query: "支架",
        hits: [{ chunk_id: "c1", content: "命中片段", citation: "case.pdf p.1", combined_score: 0.9 }],
      });
    }
    if (url.endsWith("/api/admin/knowledge/urls") && method === "POST") {
      return jsonResponse({ summary: { url: 1 }, items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/jobs")) {
      return jsonResponse({ items: [] });
    }
    if (url.endsWith("/api/admin/knowledge/config")) {
      return jsonResponse({ chunk_size: 1000, chunk_overlap: 150, similarity_threshold: 0.2, vector_weight: 0.3, top_k: 8 });
    }
    throw new Error(`Unexpected request: ${method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Knowledge workbench", () => {
  it("renders source tabs and loaded file rows in Chinese", async () => {
    mockKnowledgeFetch();
    render(<KnowledgeAdminPage />);

    expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
    expect(await screen.findByRole("tab", { name: /文件/ })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /目录/ })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /网址/ })).toBeInTheDocument();
    expect(screen.getByText("案例2 柔性光伏支架.pdf")).toBeInTheDocument();
    expect(screen.queryByText("System health")).toBeNull();
  });

  it("opens url dialog and submits one url per line", async () => {
    const fetchMock = mockKnowledgeFetch();
    render(<KnowledgeAdminPage />);

    fireEvent.click(await screen.findByRole("tab", { name: /网址/ }));
    fireEvent.click(screen.getByRole("button", { name: "添加网址" }));
    fireEvent.change(screen.getByLabelText("网址"), { target: { value: "https://example.com/a" } });
    fireEvent.click(screen.getByRole("button", { name: "确定" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/admin/knowledge/urls",
        expect.objectContaining({
          method: "POST",
          body: JSON.stringify({ urls: ["https://example.com/a"], parse_now: false }),
        }),
      );
    });
  });
});
```

- [ ] **Step 2: 跑前端失败测试**

Run:

```powershell
cd D:\AI\Opendesign
npm test -- src/test/knowledge-admin-workbench.test.tsx
```

Expected: FAIL，旧页面没有新标签和 URL 弹窗。

- [ ] **Step 3: 建立前端类型和 API**

`src/features/admin/knowledge/types.ts`：

```ts
export type SourceType = "file" | "directory" | "url";
export type SourceStatus = "pending" | "uploading" | "uploaded" | "parsing" | "indexed" | "failed" | "disabled";

export type KnowledgeSource = {
  id: string;
  source_type: SourceType;
  uri: string;
  display_name: string;
  enabled: boolean;
  status: SourceStatus;
  chunk_count?: number;
  size_bytes?: number | null;
  updated_at?: string;
  error_message?: string | null;
};

export type RetrievalHit = {
  chunk_id: string;
  content: string;
  citation: string;
  keyword_score?: number;
  vector_score?: number;
  combined_score: number;
};
```

`api.ts` 包装这些端点：

```ts
fetchKnowledgeSources()
uploadKnowledgeFiles(files: File[], parseNow: boolean)
importKnowledgeFilePaths(paths: string[], parseNow: boolean)
addKnowledgeDirectory(path: string, parseNow: boolean)
addKnowledgeUrls(urls: string[], parseNow: boolean)
runRetrievalTest(request)
fetchKnowledgeJobs()
fetchKnowledgeConfig()
saveKnowledgeConfig(config)
```

- [ ] **Step 4: 创建工作台组件**

`KnowledgeWorkbenchPage.tsx` 负责加载 sources/jobs/config，保存 active tab，组合：

```tsx
<SourceTabs activeTab={activeTab} counts={counts} onChange={setActiveTab} />
{activeTab === "file" && <FileSourcePanel sources={fileSources} onRefresh={loadData} />}
{activeTab === "directory" && <DirectorySourcePanel sources={directorySources} onRefresh={loadData} />}
{activeTab === "url" && <UrlSourcePanel sources={urlSources} onRefresh={loadData} />}
<RetrievalTestPanel sources={sources} />
<KnowledgeConfigPanel config={config} onSaved={loadData} />
<KnowledgeLogsPanel jobs={jobs} />
```

页面所有可见文本使用中文，例如 `知识库`、`文件`、`目录`、`网址`、`添加文件`、`添加目录`、`添加网址`、`暂无数据`、`检索测试`、`运行`。

- [ ] **Step 5: 替换旧页面入口**

`src/features/admin/pages/KnowledgeAdminPage.tsx` 改成：

```tsx
import KnowledgeWorkbenchPage from "../knowledge/KnowledgeWorkbenchPage";

export default function KnowledgeAdminPage() {
  return <KnowledgeWorkbenchPage />;
}
```

`AdminPage.tsx` 的描述改为：

```ts
description: "管理文件、目录、网址来源，以及解析、检索测试和知识库配置。"
```

- [ ] **Step 6: 写样式**

在 `src/main.css` 增加知识库工作台样式，类名统一 `knowledge-*`：

```css
.knowledge-workbench {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.knowledge-source-tabs {
  display: flex;
  gap: 8px;
  border-bottom: 1px solid var(--border-subtle);
}
.knowledge-source-tab[aria-selected="true"] {
  color: #00a86b;
  border-bottom: 2px solid #00a86b;
}
.knowledge-dropzone {
  border: 1px dashed var(--border-strong);
  border-radius: 8px;
  min-height: 96px;
  display: grid;
  place-items: center;
}
```

避免大面积英文文案和旧 Dlubal 文案。

- [ ] **Step 7: 更新前端 mock**

在 `src/test/chat-harness.tsx` 中把旧 `/sources/scan`、`/sources/import`、`/index/rebuild` mock 改为新端点 mock。保留 thread capabilities mock，因为聊天页仍使用。

- [ ] **Step 8: 跑前端测试**

Run:

```powershell
cd D:\AI\Opendesign
npm test -- src/test/knowledge-admin-workbench.test.tsx src/test/admin-ui.test.tsx
```

Expected: PASS。

- [ ] **Step 9: 提交**

```powershell
git add src/features/admin/pages/KnowledgeAdminPage.tsx src/features/admin/pages/AdminPage.tsx src/features/admin/knowledge src/features/admin/api.ts src/main.css src/test/chat-harness.tsx src/test/admin-ui.test.tsx src/test/knowledge-admin-workbench.test.tsx
git commit -m "feat: rebuild knowledge admin workbench"
```

## Task 8: Tauri 文件和目录选择

**Files:**
- Modify: `package.json`
- Modify: `package-lock.json`
- Modify: `src-tauri/Cargo.toml`
- Modify: `src-tauri/Cargo.lock`
- Modify: `src-tauri/src/main.rs`
- Modify: `src-tauri/capabilities/default.json`
- Create/Modify: `src/features/admin/knowledge/nativeDialog.ts`
- Modify: `src/features/admin/knowledge/components/FileSourcePanel.tsx`
- Modify: `src/features/admin/knowledge/components/DirectorySourcePanel.tsx`
- Test: `src/test/knowledge-admin-workbench.test.tsx`

- [ ] **Step 1: 写 native dialog 单元测试**

在 `src/test/knowledge-admin-workbench.test.tsx` 增加：

```tsx
vi.mock("@tauri-apps/plugin-dialog", () => ({
  open: vi.fn(async (options) => {
    if (options.directory) {
      return "D:\\AI\\Dlubal\\知识库合集";
    }
    return ["D:\\AI\\Dlubal\\知识库合集\\案例.md"];
  }),
}));

it("uses native file picker when adding files", async () => {
  const fetchMock = mockKnowledgeFetch();
  render(<KnowledgeAdminPage />);

  fireEvent.click(await screen.findByRole("button", { name: "添加文件" }));

  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:2024/api/admin/knowledge/files/import-paths",
      expect.objectContaining({ method: "POST" }),
    );
  });
});
```

- [ ] **Step 2: 安装前端和 Rust dialog 插件**

Run:

```powershell
cd D:\AI\Opendesign
npm install @tauri-apps/plugin-dialog@^2.0.0
```

然后在 `src-tauri/Cargo.toml` 增加：

```toml
tauri-plugin-dialog = "2"
```

- [ ] **Step 3: 注册 Tauri 插件**

`src-tauri/src/main.rs`：

```rust
tauri::Builder::default()
    .plugin(tauri_plugin_shell::init())
    .plugin(tauri_plugin_dialog::init())
```

- [ ] **Step 4: 增加权限**

`src-tauri/capabilities/default.json` 的 permissions 增加：

```json
"dialog:default"
```

- [ ] **Step 5: 实现 nativeDialog.ts**

`src/features/admin/knowledge/nativeDialog.ts`：

```ts
import { open } from "@tauri-apps/plugin-dialog";

export async function pickKnowledgeFiles(): Promise<string[]> {
  const selected = await open({
    multiple: true,
    directory: false,
    filters: [{ name: "知识库文件", extensions: ["pdf", "txt", "md", "docx"] }],
  });
  if (!selected) return [];
  return Array.isArray(selected) ? selected : [selected];
}

export async function pickKnowledgeDirectory(): Promise<string | null> {
  const selected = await open({ multiple: false, directory: true });
  return typeof selected === "string" ? selected : null;
}
```

- [ ] **Step 6: 接入文件和目录按钮**

`FileSourcePanel` 点击 `添加文件`：

```ts
const paths = await pickKnowledgeFiles();
if (paths.length > 0) {
  await importKnowledgeFilePaths(paths, false);
  await onRefresh();
}
```

`DirectorySourcePanel` 点击 `添加目录`：

```ts
const path = await pickKnowledgeDirectory();
if (path) {
  await addKnowledgeDirectory(path, false);
  await onRefresh();
}
```

- [ ] **Step 7: 跑前端和 Tauri 编译检查**

Run:

```powershell
cd D:\AI\Opendesign
npm test -- src/test/knowledge-admin-workbench.test.tsx
npm run build
npm run tauri -- info
```

Expected: tests PASS，build PASS，`tauri info` 能正常输出环境信息。

- [ ] **Step 8: 提交**

```powershell
git add package.json package-lock.json src-tauri/Cargo.toml src-tauri/Cargo.lock src-tauri/src/main.rs src-tauri/capabilities/default.json src/features/admin/knowledge src/test/knowledge-admin-workbench.test.tsx
git commit -m "feat: add native knowledge source pickers"
```

## Task 9: 配置、日志、状态和最终清理

**Files:**
- Modify: `backend/app/modules/knowledge/api/router.py`
- Modify: `backend/app/modules/knowledge/storage/repository.py`
- Modify: `src/features/admin/knowledge/components/KnowledgeConfigPanel.tsx`
- Modify: `src/features/admin/knowledge/components/KnowledgeLogsPanel.tsx`
- Modify: old tests under `backend/tests/modules/knowledge/`
- Modify: docs if endpoint names differ from design

- [ ] **Step 1: 写配置和日志 API 测试**

在 `backend/tests/modules/knowledge/test_api.py` 增加：

```python
def test_config_and_logs_endpoints(monkeypatch, tmp_path):
    import app.modules.knowledge.api.router as router_module

    monkeypatch.setattr(router_module, "SETTINGS", settings_for(tmp_path))
    client = TestClient(app)

    get_config = client.get("/api/admin/knowledge/config")
    assert get_config.status_code == 200
    assert get_config.json()["similarity_threshold"] == 0.2

    put_config = client.put(
        "/api/admin/knowledge/config",
        json={"chunk_size": 900, "chunk_overlap": 100, "similarity_threshold": 0.25, "vector_weight": 0.4, "top_k": 6},
    )
    assert put_config.status_code == 200
    assert put_config.json()["chunk_size"] == 900

    logs = client.get("/api/admin/knowledge/logs")
    assert logs.status_code == 200
    assert "items" in logs.json()
```

- [ ] **Step 2: 实现 config/log endpoints**

`router.py`：

`router.py` 增加这些 route 函数：

- `get_config()`：`GET /api/admin/knowledge/config`，返回当前 `KnowledgeConfig`。
- `put_config(request: KnowledgeConfigRequest)`：`PUT /api/admin/knowledge/config`，保存并返回新配置。
- `list_jobs()`：`GET /api/admin/knowledge/jobs`，返回 `{"items": jobs}`。
- `list_logs()`：`GET /api/admin/knowledge/logs`，返回 `{"items": logs}`。

`KnowledgeConfigPanel` 和 `KnowledgeLogsPanel` 使用这些端点显示中文内容。

- [ ] **Step 3: 删除旧 Dlubal 测试文件**

执行：

```powershell
git rm backend/tests/modules/knowledge/test_dlubal_knowledge_tool.py backend/tests/modules/knowledge/test_dlubal_rag.py backend/tests/modules/knowledge/test_sources.py
```

确认新测试覆盖了：

```text
repository
file storage
source API
parser
pipeline
hybrid retrieval
knowledge agent tool
frontend workbench
```

- [ ] **Step 4: 全量验证**

Run:

```powershell
cd D:\AI\Opendesign\backend
.\.venv\Scripts\python.exe -m pytest tests\modules\knowledge tests\api\test_admin.py tests\agent -q
```

Run:

```powershell
cd D:\AI\Opendesign
npm test -- src/test/admin-ui.test.tsx src/test/knowledge-admin-workbench.test.tsx
npm run build
```

Expected: all commands PASS。

- [ ] **Step 5: 启动本地页面做人工检查**

Run:

```powershell
cd D:\AI\Opendesign
npm run dev
```

浏览器打开 `http://127.0.0.1:1420/admin/knowledge`，检查：

- 页面全部中文。
- 顶部有 `文件 / 目录 / 网址`。
- `添加文件` 触发本机文件选择。
- `添加目录` 触发本机目录选择。
- `添加网址` 打开弹窗，一行一个 URL。
- 检索测试能展示命中片段和引用。

- [ ] **Step 6: 提交**

```powershell
git add backend/app/modules/knowledge src/features/admin/knowledge src/test backend/tests docs/superpowers/specs/2026-06-15-knowledge-rebuild-design.md
git commit -m "feat: complete knowledge rebuild thin slice"
```

## 最终自检清单

- [ ] `backend/app/modules/knowledge` 不再包含旧 Dlubal 专项文件。
- [ ] 管理端没有旧的“扫描来源 / 重建 Dlubal 索引 / 每行 PDF 路径和 URL 混输”主流程。
- [ ] 后端 API 覆盖文件、目录、网址、解析、chunks、检索测试、jobs、logs、config。
- [ ] 前端知识库页面全部中文。
- [ ] Tauri dialog 插件已加入 npm、Cargo、main.rs、capabilities。
- [ ] 知识库检索工具名是 `search_knowledge`，不是 `search_dlubal_knowledge`。
- [ ] 单元测试不需要真实 OpenAI embedding。
- [ ] 全量后端和前端验证命令已通过。
