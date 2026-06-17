# assistant-ui 聊天重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `src/features/chat` 完全重构为 assistant-ui 官方 runtime/primitives 结构，并把 MCP 线程设置与附件选择的前后端逻辑迁移到 LangChain / Deep Agents / assistant-ui 官方形态。

**Architecture:** 前端以 `@assistant-ui/react-langchain` 的 `useStreamRuntime` 为第一选择，统一由 `AssistantRuntimeProvider` 承载 Thread、Composer、tool UI、data UI、attachments 和 MCP 配置入口。后端保留 Deep Agents 顶层 harness、LangGraph 线程/运行/流式协议、LangChain 模型/工具/middleware，只重建 chat-facing MCP storage、MCP tool injection、附件上传 metadata、multimodal block 和虚拟文件系统映射。

**Tech Stack:** React 18、Vite、Vitest、assistant-ui、`@langchain/react`、LangGraph SDK、FastAPI、pytest、Deep Agents、LangChain MCP adapters。

---

## 计划边界

本计划使用单一切换计划，而不是拆成多个独立项目。原因是 runtime、MCP、附件和消息渲染都汇聚在 chat 发送路径，单独上线任意一块都会保留旧自研状态机。

执行前先读：

- `D:\AI\Opendesign\docs\superpowers\specs\2026-06-16-assistant-ui-chat-refactor-design.md`
- assistant-ui 官方 Runtime、Primitives、Thread List、MCP、User-managed MCP、File Attachments、Custom attachment uploads 文档
- LangChain 官方 `@langchain/react useStream`、LangGraph Runtime、Deep Agents MCP tools、Deep Agents virtual filesystem、LangChain MCP adapters、LangChain multimodal messages 文档

禁止在实施中引入：

- `@assistant-ui/styles`
- `@assistant-ui/react-ui`
- AI SDK runtime
- 浏览器侧执行需要后端权限、密钥或本地进程访问的 MCP tools
- 独立右侧 Agent State 面板
- 旧 `McpThreadDialog`
- 旧 `useAttachmentDrafts`
- 新消息发送路径中的 `additional_kwargs.attachments`

## 文件结构锁定

### 前端新结构

- Create: `D:\AI\Opendesign\src\features\chat\runtime\OpenDesignRuntimeProvider.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\runtime\run-context.ts`
- Create: `D:\AI\Opendesign\src\features\chat\runtime\thread-state.ts`
- Create: `D:\AI\Opendesign\src\features\chat\runtime\langchain-state.ts`
- Create: `D:\AI\Opendesign\src\features\chat\ui\OpenDesignChat.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\Thread.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\Message.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\Composer.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\ThreadSidebar.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\StatusBar.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\MarkdownText.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\ReasoningGroup.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\ToolFallback.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\ToolGroup.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\DataParts.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\Attachments.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\McpConfig.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\MessageActions.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\attachments\OpenDesignAttachmentAdapter.ts`
- Create: `D:\AI\Opendesign\src\features\chat\features\attachments\api.ts`
- Create: `D:\AI\Opendesign\src\features\chat\features\mcp\mcp-storage.ts`
- Create: `D:\AI\Opendesign\src\features\chat\features\mcp\mcp-connectors.ts`
- Create: `D:\AI\Opendesign\src\features\chat\features\approvals\ApprovalToolCard.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\data-parts\todos.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\data-parts\mcp-snapshot.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\data-parts\subagents.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\model-selector\ModelSelector.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\capabilities\CapabilityControls.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\export\export-markdown.ts`
- Modify: `D:\AI\Opendesign\src\features\chat\ChatLayout.tsx`
- Verify: `D:\AI\Opendesign\src\components\ChatLayout.tsx` 继续只 re-export `../features/chat/ChatLayout`
- Modify: `D:\AI\Opendesign\src\features\chat\index.ts`
- Modify: `D:\AI\Opendesign\src\features\chat\chat.css`
- Modify: `D:\AI\Opendesign\src\features\chat\types.ts`
- Remove after replacement: `D:\AI\Opendesign\src\features\chat\components\McpThreadDialog.tsx`
- Remove after replacement: `D:\AI\Opendesign\src\features\chat\extensions\attachments\useAttachmentDrafts.ts`
- Remove after replacement: `D:\AI\Opendesign\src\features\chat\extensions\attachments\AttachmentStrip.tsx`

### 后端新结构

- Create: `D:\AI\Opendesign\backend\app\modules\attachments\__init__.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\models.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\storage.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\service.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\api.py`
- Modify: `D:\AI\Opendesign\backend\app\api\app.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\api.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\service.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\thread_settings.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\models.py`
- Modify: `D:\AI\Opendesign\backend\app\agent\capabilities\mcp.py`
- Modify: `D:\AI\Opendesign\backend\app\agent\coordinator\middleware.py`
- Modify: `D:\AI\Opendesign\backend\app\agent\coordinator\context.py`
- Modify: `D:\AI\Opendesign\backend\app\agent\coordinator\backends.py`

### 测试文件

- Create: `D:\AI\Opendesign\backend\tests\modules\attachments\test_api.py`
- Create: `D:\AI\Opendesign\backend\tests\modules\attachments\test_service.py`
- Create: `D:\AI\Opendesign\backend\tests\agent\test_attachment_multimodal.py`
- Modify: `D:\AI\Opendesign\backend\tests\modules\connectors\test_api.py`
- Modify: `D:\AI\Opendesign\backend\tests\modules\connectors\test_service.py`
- Modify: `D:\AI\Opendesign\backend\tests\agent\test_coordinator_mcp.py`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-runtime.test.tsx`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-attachments.test.ts`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-mcp.test.tsx`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-layout.test.tsx`
- Modify: `D:\AI\Opendesign\e2e\chat-runtime-e2e.spec.ts`

---

### Task 1: 依赖安装与官方 runtime 探针

**Files:**
- Modify: `D:\AI\Opendesign\package.json`
- Modify: `D:\AI\Opendesign\package-lock.json`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-runtime.test.tsx`

- [ ] **Step 1: 安装前端依赖**

Run:

```bash
npm install @assistant-ui/react @assistant-ui/react-langchain @assistant-ui/react-markdown @assistant-ui/react-mcp @assistant-ui/store @langchain/langgraph-sdk
```

Expected: `package.json` 和 lockfile 出现新增依赖，不出现 `@assistant-ui/styles`、`@assistant-ui/react-ui`、AI SDK runtime。

- [ ] **Step 2: 写 runtime 探针测试**

Create `D:\AI\Opendesign\src\test\assistant-ui-runtime.test.tsx` with:

```tsx
import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: vi.fn((options: Record<string, unknown>) => ({
    __runtimeBrand: "langchain",
    options,
  })),
}));

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({ children, runtime }: { children: ReactNode; runtime: unknown }) => (
    <section data-runtime={JSON.stringify(runtime)}>{children}</section>
  ),
}));

import { OpenDesignRuntimeProvider } from "../features/chat/runtime/OpenDesignRuntimeProvider";

describe("OpenDesignRuntimeProvider", () => {
  it("creates the assistant-ui LangChain runtime with local LangGraph run options", () => {
    render(
      <OpenDesignRuntimeProvider threadId="thread-a" onThreadId={() => undefined}>
        <span>runtime child</span>
      </OpenDesignRuntimeProvider>,
    );

    expect(screen.getByText("runtime child")).toBeInTheDocument();
    const runtimeJson = screen.getByText("runtime child").closest("section")?.getAttribute("data-runtime");
    expect(runtimeJson).toContain("thread-a");
    expect(runtimeJson).toContain("agent");
    expect(runtimeJson).toContain("enqueue");
  });
});
```

- [ ] **Step 3: 运行探针测试确认失败**

Run:

```bash
npm test -- src/test/assistant-ui-runtime.test.tsx
```

Expected: FAIL，错误包含 `Cannot find module '../features/chat/runtime/OpenDesignRuntimeProvider'`。

- [ ] **Step 4: 添加最小 runtime provider**

Create `D:\AI\Opendesign\src\features\chat\runtime\OpenDesignRuntimeProvider.tsx` with:

```tsx
import type { ReactNode } from "react";
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useStreamRuntime } from "@assistant-ui/react-langchain";

import { buildRunContext } from "./run-context";

type OpenDesignRuntimeProviderProps = {
  children: ReactNode;
  threadId: string | null;
  onThreadId: (threadId: string) => void;
};

export function OpenDesignRuntimeProvider({
  children,
  threadId,
  onThreadId,
}: OpenDesignRuntimeProviderProps) {
  const runtime = useStreamRuntime({
    apiUrl: "http://127.0.0.1:2024",
    assistantId: "agent",
    threadId: threadId ?? undefined,
    onThreadId,
    messagesKey: "messages",
    streamMode: ["updates", "values", "messages"],
    submitOptions: {
      multitaskStrategy: "enqueue",
      context: buildRunContext({}),
    },
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
```

Create `D:\AI\Opendesign\src\features\chat\runtime\run-context.ts` with:

```ts
export type OpenDesignRunContext = {
  user_id: string;
  organization_id: string;
  workspace_id: string;
  project_id: string;
  model?: string;
  web_search_enabled: boolean;
  knowledge_enabled: boolean;
  enabled_mcp_servers: string[];
};

export function buildRunContext(input: Partial<OpenDesignRunContext>): OpenDesignRunContext {
  return {
    user_id: input.user_id ?? "local-user",
    organization_id: input.organization_id ?? "local-organization",
    workspace_id: input.workspace_id ?? "local-workspace",
    project_id: input.project_id ?? "local-project",
    model: input.model,
    web_search_enabled: input.web_search_enabled ?? false,
    knowledge_enabled: input.knowledge_enabled ?? false,
    enabled_mcp_servers: input.enabled_mcp_servers ?? [],
  };
}
```

- [ ] **Step 5: 运行探针测试确认通过**

Run:

```bash
npm test -- src/test/assistant-ui-runtime.test.tsx
```

Expected: PASS。

- [ ] **Step 6: 提交依赖与 runtime 探针**

Run:

```bash
git add package.json package-lock.json src/test/assistant-ui-runtime.test.tsx src/features/chat/runtime/OpenDesignRuntimeProvider.tsx src/features/chat/runtime/run-context.ts
git commit -m "feat: add assistant-ui langchain runtime probe"
```

Expected: commit succeeds。

---

### Task 2: 后端附件模块与 LangChain multimodal 映射

**Files:**
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\__init__.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\models.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\storage.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\service.py`
- Create: `D:\AI\Opendesign\backend\app\modules\attachments\api.py`
- Modify: `D:\AI\Opendesign\backend\app\api\app.py`
- Create: `D:\AI\Opendesign\backend\tests\modules\attachments\test_service.py`
- Create: `D:\AI\Opendesign\backend\tests\modules\attachments\test_api.py`

- [ ] **Step 1: 写附件 service 单元测试**

Create `D:\AI\Opendesign\backend\tests\modules\attachments\test_service.py` with:

```py
from pathlib import Path

import pytest

from app.modules.attachments.models import AttachmentCreate
from app.modules.attachments.service import AttachmentService


def test_attachment_service_stores_metadata_and_builds_virtual_path(tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    record = service.create(
        thread_id="thread-a",
        payload=AttachmentCreate(
            filename="beam.png",
            mime_type="image/png",
            content=b"png-bytes",
        ),
    )

    assert record.thread_id == "thread-a"
    assert record.filename == "beam.png"
    assert record.mime_type == "image/png"
    assert record.size_bytes == len(b"png-bytes")
    assert record.virtual_path == f"/attachments/{record.attachment_id}/beam.png"
    assert service.read_bytes(record.attachment_id) == b"png-bytes"


def test_attachment_service_rejects_unsupported_mime_type(tmp_path: Path):
    service = AttachmentService(root=tmp_path)

    with pytest.raises(ValueError, match="Unsupported attachment type"):
        service.create(
            thread_id="thread-a",
            payload=AttachmentCreate(
                filename="script.exe",
                mime_type="application/x-msdownload",
                content=b"bad",
            ),
        )


def test_attachment_to_langchain_multimodal_blocks(tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    image = service.create(
        thread_id="thread-a",
        payload=AttachmentCreate(filename="beam.png", mime_type="image/png", content=b"png"),
    )
    pdf = service.create(
        thread_id="thread-a",
        payload=AttachmentCreate(filename="report.pdf", mime_type="application/pdf", content=b"%PDF"),
    )

    assert service.to_multimodal_block(image.attachment_id) == {
        "type": "image",
        "source_type": "url",
        "url": f"/api/attachments/{image.attachment_id}",
        "mime_type": "image/png",
        "metadata": {"virtual_path": image.virtual_path, "filename": "beam.png"},
    }
    assert service.to_multimodal_block(pdf.attachment_id) == {
        "type": "file",
        "source_type": "url",
        "url": f"/api/attachments/{pdf.attachment_id}",
        "mime_type": "application/pdf",
        "filename": "report.pdf",
        "metadata": {"virtual_path": pdf.virtual_path},
    }
```

- [ ] **Step 2: 运行附件 service 测试确认失败**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/attachments/test_service.py -q
```

Expected: FAIL，错误包含 `No module named 'app.modules.attachments'`。

- [ ] **Step 3: 实现附件 models/storage/service**

Create `D:\AI\Opendesign\backend\app\modules\attachments\models.py` with:

```py
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AttachmentCreate:
    filename: str
    mime_type: str
    content: bytes


@dataclass(frozen=True, slots=True)
class AttachmentRecord:
    attachment_id: str
    thread_id: str
    filename: str
    mime_type: str
    size_bytes: int
    storage_path: str
    virtual_path: str
```

Create `D:\AI\Opendesign\backend\app\modules\attachments\storage.py` with:

```py
from __future__ import annotations

import json
from pathlib import Path

from app.modules.attachments.models import AttachmentRecord


class AttachmentStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files_dir = root / "files"
        self.files_dir.mkdir(parents=True, exist_ok=True)

    def write(self, record: AttachmentRecord, content: bytes) -> None:
        path = Path(record.storage_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        (path.with_suffix(path.suffix + ".json")).write_text(
            json.dumps(record.__dict__, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def read(self, attachment_id: str) -> AttachmentRecord:
        matches = list(self.files_dir.glob(f"{attachment_id}/*.*.json"))
        if not matches:
            raise KeyError(attachment_id)
        data = json.loads(matches[0].read_text(encoding="utf-8"))
        return AttachmentRecord(**data)

    def read_bytes(self, attachment_id: str) -> bytes:
        record = self.read(attachment_id)
        return Path(record.storage_path).read_bytes()

    def delete(self, attachment_id: str) -> None:
        record = self.read(attachment_id)
        data_path = Path(record.storage_path)
        meta_path = data_path.with_suffix(data_path.suffix + ".json")
        if data_path.exists():
            data_path.unlink()
        if meta_path.exists():
            meta_path.unlink()
```

Create `D:\AI\Opendesign\backend\app\modules\attachments\service.py` with:

```py
from __future__ import annotations

import re
from pathlib import Path
from uuid import uuid4

from app.modules.attachments.models import AttachmentCreate, AttachmentRecord
from app.modules.attachments.storage import AttachmentStorage
from app.platform.config import SETTINGS

ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/pdf",
    "text/plain",
    "text/markdown",
}

MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024


def safe_filename(filename: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", filename.strip())
    return cleaned.strip("._") or "attachment"


class AttachmentService:
    def __init__(self, root: Path | None = None) -> None:
        runtime_root = root or Path(SETTINGS.runtime_root) / "attachments"
        self.storage = AttachmentStorage(runtime_root)

    def create(self, *, thread_id: str, payload: AttachmentCreate) -> AttachmentRecord:
        if payload.mime_type not in ALLOWED_MIME_TYPES:
            raise ValueError(f"Unsupported attachment type: {payload.mime_type}")
        if len(payload.content) > MAX_ATTACHMENT_BYTES:
            raise ValueError("Attachment is larger than 25 MiB")
        attachment_id = uuid4().hex
        filename = safe_filename(payload.filename)
        storage_path = self.storage.files_dir / attachment_id / filename
        record = AttachmentRecord(
            attachment_id=attachment_id,
            thread_id=thread_id,
            filename=filename,
            mime_type=payload.mime_type,
            size_bytes=len(payload.content),
            storage_path=str(storage_path),
            virtual_path=f"/attachments/{attachment_id}/{filename}",
        )
        self.storage.write(record, payload.content)
        return record

    def read(self, attachment_id: str) -> AttachmentRecord:
        return self.storage.read(attachment_id)

    def read_bytes(self, attachment_id: str) -> bytes:
        return self.storage.read_bytes(attachment_id)

    def delete(self, attachment_id: str) -> None:
        self.storage.delete(attachment_id)

    def to_multimodal_block(self, attachment_id: str) -> dict[str, object]:
        record = self.read(attachment_id)
        base = {
            "source_type": "url",
            "url": f"/api/attachments/{record.attachment_id}",
            "mime_type": record.mime_type,
        }
        if record.mime_type.startswith("image/"):
            return {
                "type": "image",
                **base,
                "metadata": {"virtual_path": record.virtual_path, "filename": record.filename},
            }
        return {
            "type": "file",
            **base,
            "filename": record.filename,
            "metadata": {"virtual_path": record.virtual_path},
        }


_attachment_service: AttachmentService | None = None


def attachment_service() -> AttachmentService:
    global _attachment_service
    if _attachment_service is None:
        _attachment_service = AttachmentService()
    return _attachment_service
```

Create `D:\AI\Opendesign\backend\app\modules\attachments\__init__.py` with:

```py
from app.modules.attachments.service import AttachmentService

__all__ = ["AttachmentService"]
```

- [ ] **Step 4: 跑 service 测试确认通过**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/attachments/test_service.py -q
```

Expected: PASS。

- [ ] **Step 5: 写附件 API 测试**

Create `D:\AI\Opendesign\backend\tests\modules\attachments\test_api.py` with:

```py
from pathlib import Path

from fastapi.testclient import TestClient

from app.api.app import app
from app.modules.attachments.service import AttachmentService


def test_attachment_upload_download_and_delete(monkeypatch, tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    monkeypatch.setattr("app.modules.attachments.api.attachment_service", lambda: service)
    client = TestClient(app)

    upload = client.post(
        "/api/attachments",
        data={"thread_id": "thread-a"},
        files={"file": ("beam.png", b"png-bytes", "image/png")},
    )
    assert upload.status_code == 200
    body = upload.json()
    assert body["thread_id"] == "thread-a"
    assert body["mime_type"] == "image/png"
    assert body["virtual_path"].startswith("/attachments/")

    download = client.get(f"/api/attachments/{body['attachment_id']}")
    assert download.status_code == 200
    assert download.content == b"png-bytes"

    deleted = client.delete(f"/api/attachments/{body['attachment_id']}")
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}


def test_attachment_upload_rejects_missing_thread_id(monkeypatch, tmp_path: Path):
    service = AttachmentService(root=tmp_path)
    monkeypatch.setattr("app.modules.attachments.api.attachment_service", lambda: service)
    client = TestClient(app)

    response = client.post(
        "/api/attachments",
        files={"file": ("beam.png", b"png-bytes", "image/png")},
    )

    assert response.status_code == 422
```

- [ ] **Step 6: 运行附件 API 测试确认失败**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/attachments/test_api.py -q
```

Expected: FAIL，错误包含 `404 Not Found` 或 router 未注册。

- [ ] **Step 7: 实现并挂载附件 API**

Create `D:\AI\Opendesign\backend\app\modules\attachments\api.py` with:

```py
from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.modules.attachments.models import AttachmentCreate
from app.modules.attachments.service import attachment_service

router = APIRouter(tags=["attachments"])


def _record_response(record) -> dict[str, object]:
    return {
        "attachment_id": record.attachment_id,
        "thread_id": record.thread_id,
        "filename": record.filename,
        "mime_type": record.mime_type,
        "size_bytes": record.size_bytes,
        "url": f"/api/attachments/{record.attachment_id}",
        "virtual_path": record.virtual_path,
    }


@router.post("/api/attachments")
async def upload_attachment(
    thread_id: str = Form(...),
    file: UploadFile = File(...),
) -> dict[str, object]:
    content = await file.read()
    try:
        record = attachment_service().create(
            thread_id=thread_id,
            payload=AttachmentCreate(
                filename=file.filename or "attachment",
                mime_type=file.content_type or "application/octet-stream",
                content=content,
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _record_response(record)


@router.get("/api/attachments/{attachment_id}")
def download_attachment(attachment_id: str) -> Response:
    try:
        record = attachment_service().read(attachment_id)
        content = attachment_service().read_bytes(attachment_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Attachment not found") from exc
    return Response(content=content, media_type=record.mime_type)


@router.delete("/api/attachments/{attachment_id}")
def delete_attachment(attachment_id: str) -> dict[str, bool]:
    try:
        attachment_service().delete(attachment_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Attachment not found") from exc
    return {"deleted": True}
```

Modify `D:\AI\Opendesign\backend\app\api\app.py`:

```py
from app.modules.attachments.api import router as attachments_router
from app.modules.connectors.api import router as connectors_router
from app.modules.conversations.api import router as conversations_router
from app.modules.knowledge.api import router as knowledge_router
```

and include the router:

```py
app.include_router(health_router)
app.include_router(knowledge_router)
app.include_router(connectors_router)
app.include_router(conversations_router)
app.include_router(attachments_router)
```

- [ ] **Step 8: 运行附件后端测试**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/attachments/test_service.py backend/tests/modules/attachments/test_api.py -q
```

Expected: PASS。

- [ ] **Step 9: 提交附件后端模块**

Run:

```bash
git add backend/app/api/app.py backend/app/modules/attachments backend/tests/modules/attachments
git commit -m "feat: add assistant-ui attachment backend"
```

Expected: commit succeeds。

---

### Task 3: assistant-ui MCP storage API 与 connector config builder

**Files:**
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\models.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\thread_settings.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\service.py`
- Modify: `D:\AI\Opendesign\backend\app\modules\connectors\api.py`
- Modify: `D:\AI\Opendesign\backend\tests\modules\connectors\test_api.py`
- Modify: `D:\AI\Opendesign\backend\tests\modules\connectors\test_service.py`

- [ ] **Step 1: 写 assistant-ui MCP storage API 测试**

Append to `D:\AI\Opendesign\backend\tests\modules\connectors\test_api.py`:

```py

def test_assistant_ui_mcp_storage_round_trip(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr("app.modules.connectors.api.mcp_runtime_service", lambda: service)
    client = TestClient(app)

    saved = client.put(
        "/api/threads/thread-a/mcp/storage",
        json={
            "servers": [
                {
                    "id": "rfem",
                    "name": "RFEM",
                    "transport": "http",
                    "url": "http://127.0.0.1:8100/mcp",
                    "auth": {"type": "bearer", "token_ref": "rfem.internal_token"},
                    "profile": "read_only",
                    "connected": True,
                }
            ]
        },
    )
    loaded = client.get("/api/threads/thread-a/mcp/storage")

    assert saved.status_code == 200
    assert loaded.status_code == 200
    assert loaded.json()["servers"][0]["id"] == "rfem"
    assert loaded.json()["servers"][0]["connected"] is True
    assert loaded.json()["servers"][0]["profile"] == "read_only"
```

Append to `D:\AI\Opendesign\backend\tests\modules\connectors\test_service.py`:

```py

def test_connected_mcp_server_records_build_langchain_config(tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    service.save_mcp_storage(
        thread_id="thread-a",
        servers=[
            {
                "id": "rfem",
                "name": "RFEM",
                "transport": "http",
                "url": "http://127.0.0.1:8100/mcp",
                "auth": {"type": "bearer", "token_ref": "rfem.internal_token"},
                "profile": "read_only",
                "connected": True,
            },
            {
                "id": "remote-disabled",
                "name": "Disabled",
                "transport": "http",
                "url": "https://example.com/mcp",
                "auth": {"type": "none"},
                "profile": "read_only",
                "connected": False,
            },
        ],
    )

    config = service.langchain_mcp_client_config("thread-a")

    assert list(config.keys()) == ["rfem"]
    assert config["rfem"]["transport"] == "streamable_http"
    assert config["rfem"]["url"] == "http://127.0.0.1:8100/mcp"
```

- [ ] **Step 2: 运行 MCP storage 测试确认失败**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/connectors/test_api.py::test_assistant_ui_mcp_storage_round_trip backend/tests/modules/connectors/test_service.py::test_connected_mcp_server_records_build_langchain_config -q
```

Expected: FAIL，错误包含 `save_mcp_storage` 不存在或 `/api/threads/thread-a/mcp/storage` 返回 404。

- [ ] **Step 3: 实现 MCP storage 数据结构**

Modify `D:\AI\Opendesign\backend\app\modules\connectors\models.py` and add:

```py
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class McpStoredServer:
    id: str
    name: str
    transport: str
    url: str
    auth: dict[str, Any] = field(default_factory=lambda: {"type": "none"})
    profile: str = "read_only"
    connected: bool = False


@dataclass(frozen=True, slots=True)
class McpStorageDocument:
    servers: list[McpStoredServer] = field(default_factory=list)
```

- [ ] **Step 4: 实现 storage load/save 和 LangChain config builder**

Modify `D:\AI\Opendesign\backend\app\modules\connectors\service.py` and add methods inside `McpRuntimeService`:

```py
def save_mcp_storage(self, *, thread_id: str, servers: list[dict[str, Any]]) -> dict[str, Any]:
    cleaned = []
    for server in servers:
        cleaned.append(
            {
                "id": str(server["id"]),
                "name": str(server.get("name") or server["id"]),
                "transport": str(server.get("transport") or "http"),
                "url": str(server["url"]),
                "auth": dict(server.get("auth") or {"type": "none"}),
                "profile": str(server.get("profile") or "read_only"),
                "connected": bool(server.get("connected", False)),
            }
        )
    path = self.runtime_root / "mcp-storage" / f"{thread_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"servers": cleaned}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"servers": cleaned}

def load_mcp_storage(self, thread_id: str) -> dict[str, Any]:
    path = self.runtime_root / "mcp-storage" / f"{thread_id}.json"
    if not path.exists():
        return {"servers": []}
    return json.loads(path.read_text(encoding="utf-8"))

def langchain_mcp_client_config(self, thread_id: str) -> dict[str, dict[str, Any]]:
    storage = self.load_mcp_storage(thread_id)
    config: dict[str, dict[str, Any]] = {}
    for server in storage["servers"]:
        if not server.get("connected"):
            continue
        if server.get("transport") in {"http", "streamable_http"}:
            config[str(server["id"])] = {
                "transport": "streamable_http",
                "url": str(server["url"]),
            }
        elif server.get("transport") == "sse":
            config[str(server["id"])] = {
                "transport": "sse",
                "url": str(server["url"]),
            }
    return config
```

Add these imports at the top of `D:\AI\Opendesign\backend\app\modules\connectors\service.py`:

```py
import json
from typing import Any
```

- [ ] **Step 5: 实现 storage API**

Modify `D:\AI\Opendesign\backend\app\modules\connectors\api.py` and add:

```py
class AssistantUiMcpStorageRequest(BaseModel):
    servers: list[dict[str, Any]] = Field(default_factory=list)


@router.get("/api/threads/{thread_id}/mcp/storage")
def get_assistant_ui_mcp_storage(thread_id: str) -> dict[str, Any]:
    return mcp_runtime_service().load_mcp_storage(thread_id)


@router.put("/api/threads/{thread_id}/mcp/storage")
def put_assistant_ui_mcp_storage(
    thread_id: str,
    request: AssistantUiMcpStorageRequest,
) -> dict[str, Any]:
    return mcp_runtime_service().save_mcp_storage(
        thread_id=thread_id,
        servers=request.servers,
    )
```

- [ ] **Step 6: 运行 MCP storage 测试确认通过**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/connectors/test_api.py::test_assistant_ui_mcp_storage_round_trip backend/tests/modules/connectors/test_service.py::test_connected_mcp_server_records_build_langchain_config -q
```

Expected: PASS。

- [ ] **Step 7: 提交 MCP storage 后端**

Run:

```bash
git add backend/app/modules/connectors backend/tests/modules/connectors/test_api.py backend/tests/modules/connectors/test_service.py
git commit -m "feat: add assistant-ui mcp storage backend"
```

Expected: commit succeeds。

---

### Task 4: MCP tool injection 改为 backend-authoritative connected servers

**Files:**
- Modify: `D:\AI\Opendesign\backend\app\agent\capabilities\mcp.py`
- Modify: `D:\AI\Opendesign\backend\app\agent\coordinator\middleware.py`
- Modify: `D:\AI\Opendesign\backend\app\agent\coordinator\context.py`
- Modify: `D:\AI\Opendesign\backend\tests\agent\test_coordinator_mcp.py`

- [ ] **Step 1: 写 middleware 测试**

Append to `D:\AI\Opendesign\backend\tests\agent\test_coordinator_mcp.py`:

```py

def test_mcp_snapshot_no_longer_requires_enabled_tool_groups():
    context = {
        "enabled_mcp_servers": ["rfem"],
        "thread_id": "thread-a",
    }

    snapshot = enabled_mcp_snapshot(context)

    assert snapshot == {"enabled_mcp_servers": ["rfem"]}
```

Append another test:

```py

def test_filter_tools_selects_server_tools_without_frontend_tool_groups():
    tool = make_fake_mcp_tool(name="create_nodes", metadata={"mcp_server": "rfem"})

    selected = filter_tools_for_context([tool], {"enabled_mcp_servers": ["rfem"]})

    assert selected == [tool]
```

Add this helper in the same test file:

```py
from langchain_core.tools import tool


def make_fake_mcp_tool(name: str, metadata: dict[str, str]):
    @tool(name)
    def _inner() -> str:
        return "ok"

    _inner.metadata = metadata
    return _inner
```

The `test_filter_tools_selects_server_tools_without_frontend_tool_groups` test must call `make_fake_mcp_tool(...)` directly.

- [ ] **Step 2: 运行 middleware 测试确认失败**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/agent/test_coordinator_mcp.py::test_mcp_snapshot_no_longer_requires_enabled_tool_groups backend/tests/agent/test_coordinator_mcp.py::test_filter_tools_selects_server_tools_without_frontend_tool_groups -q
```

Expected: FAIL because current code includes `enabled_tool_groups` and returns no tools when groups are absent。

- [ ] **Step 3: 修改 middleware 选择逻辑**

Modify `D:\AI\Opendesign\backend\app\agent\coordinator\middleware.py`:

```py
def enabled_mcp_snapshot(
    context: OpenDesignRunContext | Mapping[str, Any],
) -> dict[str, list[str]]:
    return {
        "enabled_mcp_servers": list(_context_list(context, "enabled_mcp_servers")),
    }
```

Replace `filter_tools_for_context` with:

```py
def filter_tools_for_context(
    tools: Sequence[BaseTool],
    context: OpenDesignRunContext | Mapping[str, Any],
) -> list[BaseTool]:
    enabled_servers = set(_context_list(context, "enabled_mcp_servers"))
    if not enabled_servers:
        return []
    selected: list[BaseTool] = []
    enabled_groups = set(_context_list(context, "enabled_tool_groups"))
    for tool in tools:
        server = _tool_server(tool)
        if server not in enabled_servers:
            continue
        if enabled_groups and enabled_groups.isdisjoint(_tool_filter_keys(tool)):
            continue
        selected.append(tool)
    return selected
```

In `_bundle_for_context` and `_bundle_for_context_sync`, remove early exits that require `enabled_groups`. The new early exit is:

```py
if not self.allowed_tool_names or not enabled_servers:
    bundle = McpToolBundle(())
    self._cache[key] = bundle
    return bundle
```

- [ ] **Step 4: 添加 thread-aware config load 路径**

Modify `D:\AI\Opendesign\backend\app\agent\capabilities\mcp.py` and add:

```py
async def load_tools_for_thread(settings: Settings, thread_id: str) -> list[BaseTool]:
    from app.modules.connectors.service import mcp_runtime_service

    client_config = mcp_runtime_service().langchain_mcp_client_config(thread_id)
    if not client_config:
        return []
    client = MultiServerMCPClient(client_config)
    tools = await client.get_tools()
    return [canonicalize_mcp_tool(tool) for tool in tools]
```

Modify middleware `_bundle_for_context` to prefer thread storage:

```py
thread_id = str(getattr(context, "thread_id", "") if not isinstance(context, Mapping) else context.get("thread_id", ""))
tools = await load_tools_for_thread(SETTINGS, thread_id) if thread_id else await load_tools_for_connectors(SETTINGS, list(enabled_servers))
```

Use the same branching in `_bundle_for_context_sync` with `_run_async(load_tools_for_thread(...))`。

- [ ] **Step 5: 停用 agent 可调用 MCP 控制工具**

Modify `D:\AI\Opendesign\backend\app\agent\capabilities\mcp.py`:

```py
def build_mcp_control_tools(*args: Any, **kwargs: Any) -> list[BaseTool]:
    return []
```

Keep the function name for compatibility with existing imports, but it must return an empty list in chat runtime.

- [ ] **Step 6: 运行 MCP agent 测试**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/agent/test_coordinator_mcp.py backend/tests/agent/capabilities/test_mcp.py -q
```

Expected: PASS。Update existing tests that assert old `mcp_connect` behavior so they assert that chat runtime no longer exposes `mcp_connect` and `mcp_list_servers` as model-callable tools。

- [ ] **Step 7: 提交 MCP injection 改造**

Run:

```bash
git add backend/app/agent/capabilities/mcp.py backend/app/agent/coordinator/middleware.py backend/app/agent/coordinator/context.py backend/tests/agent/test_coordinator_mcp.py backend/tests/agent/capabilities/test_mcp.py
git commit -m "feat: inject mcp tools from assistant-ui storage"
```

Expected: commit succeeds。

---

### Task 5: 前端 AttachmentAdapter

**Files:**
- Create: `D:\AI\Opendesign\src\features\chat\features\attachments\api.ts`
- Create: `D:\AI\Opendesign\src\features\chat\features\attachments\OpenDesignAttachmentAdapter.ts`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-attachments.test.ts`

- [ ] **Step 1: 写 AttachmentAdapter 测试**

Create `D:\AI\Opendesign\src\test\assistant-ui-attachments.test.ts` with:

```ts
import { describe, expect, it, vi } from "vitest";

import { createOpenDesignAttachmentAdapter } from "../features/chat/features/attachments/OpenDesignAttachmentAdapter";

describe("OpenDesignAttachmentAdapter", () => {
  it("uploads and sends an image as an assistant-ui complete attachment content part", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({
      attachment_id: "att-1",
      thread_id: "thread-a",
      filename: "beam.png",
      mime_type: "image/png",
      size_bytes: 3,
      url: "/api/attachments/att-1",
      virtual_path: "/attachments/att-1/beam.png",
    })));
    const adapter = createOpenDesignAttachmentAdapter({
      threadId: "thread-a",
      fetchImpl: fetchMock as typeof fetch,
    });

    const file = new File(["png"], "beam.png", { type: "image/png" });
    const added = await adapter.add({ file });
    const sent = await adapter.send(added);

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/attachments",
      expect.objectContaining({ method: "POST" }),
    );
    expect(sent).toEqual({
      type: "image",
      source_type: "url",
      url: "/api/attachments/att-1",
      mime_type: "image/png",
      metadata: {
        attachment_id: "att-1",
        filename: "beam.png",
        virtual_path: "/attachments/att-1/beam.png",
      },
    });
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```bash
npm test -- src/test/assistant-ui-attachments.test.ts
```

Expected: FAIL，错误包含 module not found。

- [ ] **Step 3: 实现附件 API client**

Create `D:\AI\Opendesign\src\features\chat\features\attachments\api.ts` with:

```ts
export type UploadedAttachment = {
  attachment_id: string;
  thread_id: string;
  filename: string;
  mime_type: string;
  size_bytes: number;
  url: string;
  virtual_path: string;
};

export async function uploadAttachment(input: {
  threadId: string;
  file: File;
  fetchImpl?: typeof fetch;
}): Promise<UploadedAttachment> {
  const form = new FormData();
  form.append("thread_id", input.threadId);
  form.append("file", input.file);
  const response = await (input.fetchImpl ?? fetch)("/api/attachments", {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    throw new Error(`Attachment upload failed: ${response.status}`);
  }
  return response.json() as Promise<UploadedAttachment>;
}

export async function deleteAttachment(input: {
  attachmentId: string;
  fetchImpl?: typeof fetch;
}): Promise<void> {
  const response = await (input.fetchImpl ?? fetch)(`/api/attachments/${input.attachmentId}`, {
    method: "DELETE",
  });
  if (!response.ok && response.status !== 404) {
    throw new Error(`Attachment delete failed: ${response.status}`);
  }
}
```

- [ ] **Step 4: 实现 OpenDesignAttachmentAdapter**

Create `D:\AI\Opendesign\src\features\chat\features\attachments\OpenDesignAttachmentAdapter.ts` with:

```ts
import { uploadAttachment, type UploadedAttachment } from "./api";

type AdapterAddInput = {
  file: File;
};

type PendingAttachment = {
  file: File;
  uploaded: UploadedAttachment;
};

export function createOpenDesignAttachmentAdapter(input: {
  threadId: string;
  fetchImpl?: typeof fetch;
}) {
  return {
    accept: "image/png,image/jpeg,image/webp,application/pdf,text/plain,text/markdown",
    async add({ file }: AdapterAddInput): Promise<PendingAttachment> {
      const uploaded = await uploadAttachment({
        threadId: input.threadId,
        file,
        fetchImpl: input.fetchImpl,
      });
      return { file, uploaded };
    },
    async send(attachment: PendingAttachment) {
      const { uploaded } = attachment;
      const common = {
        source_type: "url",
        url: uploaded.url,
        mime_type: uploaded.mime_type,
        metadata: {
          attachment_id: uploaded.attachment_id,
          filename: uploaded.filename,
          virtual_path: uploaded.virtual_path,
        },
      };
      if (uploaded.mime_type.startsWith("image/")) {
        return {
          type: "image",
          ...common,
        };
      }
      return {
        type: "file",
        ...common,
        filename: uploaded.filename,
      };
    },
  };
}
```

After installation, open `D:\AI\Opendesign\node_modules\@assistant-ui\react\dist\index.d.ts` and verify the official `AttachmentAdapter` method names. The implementation must use the official method names while preserving the `add -> upload` and `send -> multimodal part` behavior in this step.

- [ ] **Step 5: 运行附件 adapter 测试**

Run:

```bash
npm test -- src/test/assistant-ui-attachments.test.ts
```

Expected: PASS。

- [ ] **Step 6: 提交前端附件 adapter**

Run:

```bash
git add src/features/chat/features/attachments src/test/assistant-ui-attachments.test.ts
git commit -m "feat: add assistant-ui attachment adapter"
```

Expected: commit succeeds。

---

### Task 6: 前端 MCP storage/resource bridge

**Files:**
- Create: `D:\AI\Opendesign\src\features\chat\features\mcp\mcp-storage.ts`
- Create: `D:\AI\Opendesign\src\features\chat\features\mcp\mcp-connectors.ts`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\McpConfig.tsx`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-mcp.test.tsx`

- [ ] **Step 1: 写 MCP storage client 测试**

Create `D:\AI\Opendesign\src\test\assistant-ui-mcp.test.tsx` with:

```tsx
import { describe, expect, it, vi } from "vitest";

import { createOpenDesignMcpStorage } from "../features/chat/features/mcp/mcp-storage";
import { buildOpenDesignMcpConnectors } from "../features/chat/features/mcp/mcp-connectors";

describe("assistant-ui MCP bridge", () => {
  it("loads and saves thread scoped MCP servers through backend storage", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith("/api/threads/thread-a/mcp/storage") && !init) {
        return new Response(JSON.stringify({ servers: [{ id: "rfem", connected: true }] }));
      }
      if (String(input).endsWith("/api/threads/thread-a/mcp/storage") && init?.method === "PUT") {
        return new Response(JSON.stringify({ servers: [{ id: "rfem", connected: false }] }));
      }
      throw new Error(`Unexpected request: ${String(input)}`);
    });
    const storage = createOpenDesignMcpStorage({ threadId: "thread-a", fetchImpl: fetchMock as typeof fetch });

    await expect(storage.load()).resolves.toEqual({ servers: [{ id: "rfem", connected: true }] });
    await expect(storage.save({ servers: [{ id: "rfem", connected: false }] })).resolves.toEqual({
      servers: [{ id: "rfem", connected: false }],
    });
  });

  it("exposes RFEM as an assistant-ui MCP connector preset", () => {
    const connectors = buildOpenDesignMcpConnectors();

    expect(connectors.some((connector) => connector.id === "rfem")).toBe(true);
  });
});
```

- [ ] **Step 2: 运行 MCP bridge 测试确认失败**

Run:

```bash
npm test -- src/test/assistant-ui-mcp.test.tsx
```

Expected: FAIL，错误包含 module not found。

- [ ] **Step 3: 实现 MCP storage client**

Create `D:\AI\Opendesign\src\features\chat\features\mcp\mcp-storage.ts` with:

```ts
export type OpenDesignMcpStorageDocument = {
  servers: Array<Record<string, unknown>>;
};

export function createOpenDesignMcpStorage(input: {
  threadId: string;
  fetchImpl?: typeof fetch;
}) {
  const endpoint = `/api/threads/${encodeURIComponent(input.threadId)}/mcp/storage`;
  const fetchImpl = input.fetchImpl ?? fetch;
  return {
    async load(): Promise<OpenDesignMcpStorageDocument> {
      const response = await fetchImpl(endpoint);
      if (!response.ok) {
        throw new Error(`MCP storage load failed: ${response.status}`);
      }
      return response.json() as Promise<OpenDesignMcpStorageDocument>;
    },
    async save(document: OpenDesignMcpStorageDocument): Promise<OpenDesignMcpStorageDocument> {
      const response = await fetchImpl(endpoint, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(document),
      });
      if (!response.ok) {
        throw new Error(`MCP storage save failed: ${response.status}`);
      }
      return response.json() as Promise<OpenDesignMcpStorageDocument>;
    },
  };
}
```

- [ ] **Step 4: 实现 MCP connector presets**

Create `D:\AI\Opendesign\src\features\chat\features\mcp\mcp-connectors.ts` with:

```ts
export type OpenDesignMcpConnectorPreset = {
  id: string;
  name: string;
  transport: "http" | "sse";
  url: string;
  auth: { type: "none" } | { type: "bearer"; token_ref: string };
  profile: "read_only" | "advanced";
};

export function buildOpenDesignMcpConnectors(): OpenDesignMcpConnectorPreset[] {
  return [
    {
      id: "rfem",
      name: "RFEM",
      transport: "http",
      url: "http://127.0.0.1:8100/mcp",
      auth: { type: "bearer", token_ref: "rfem.internal_token" },
      profile: "read_only",
    },
  ];
}
```

- [ ] **Step 5: 实现 McpConfig wrapper**

Create `D:\AI\Opendesign\src\features\chat\assistant-ui\McpConfig.tsx` with:

```tsx
import { Settings2 } from "lucide-react";

import { buildOpenDesignMcpConnectors } from "../features/mcp/mcp-connectors";
import { createOpenDesignMcpStorage } from "../features/mcp/mcp-storage";

type McpConfigProps = {
  threadId: string;
};

export function McpConfig({ threadId }: McpConfigProps) {
  const connectors = buildOpenDesignMcpConnectors();
  const storage = createOpenDesignMcpStorage({ threadId });

  return (
    <button
      type="button"
      className="chat-icon-button"
      aria-label="配置 MCP"
      data-mcp-connectors={connectors.map((connector) => connector.id).join(",")}
      data-mcp-storage-thread={threadId}
      onClick={() => void storage.load()}
    >
      <Settings2 aria-hidden="true" size={16} />
    </button>
  );
}
```

When installing actual `@assistant-ui/react-mcp` registry components, replace the button internals with `McpConfigDialog` or primitives, while preserving the same props and test-visible connector/storage behavior.

- [ ] **Step 6: 跑 MCP bridge 测试**

Run:

```bash
npm test -- src/test/assistant-ui-mcp.test.tsx
```

Expected: PASS。

- [ ] **Step 7: 提交前端 MCP bridge**

Run:

```bash
git add src/features/chat/features/mcp src/features/chat/assistant-ui/McpConfig.tsx src/test/assistant-ui-mcp.test.tsx
git commit -m "feat: add assistant-ui mcp bridge"
```

Expected: commit succeeds。

---

### Task 7: assistant-ui Thread、Message、Composer 和 Agent State 渲染

**Files:**
- Create: `D:\AI\Opendesign\src\features\chat\ui\OpenDesignChat.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\Thread.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\Message.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\Composer.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\ThreadSidebar.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\ui\StatusBar.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\MarkdownText.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\ToolFallback.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\DataParts.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\assistant-ui\MessageActions.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\data-parts\todos.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\data-parts\mcp-snapshot.tsx`
- Create: `D:\AI\Opendesign\src\features\chat\features\data-parts\subagents.tsx`
- Create: `D:\AI\Opendesign\src\test\assistant-ui-layout.test.tsx`

- [ ] **Step 1: 写布局行为测试**

Create `D:\AI\Opendesign\src\test\assistant-ui-layout.test.tsx` with:

```tsx
import type { ReactNode } from "react";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react", () => ({
  ThreadPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <main aria-label="聊天线程">{children}</main>,
    Viewport: ({ children }: { children: ReactNode }) => <section>{children}</section>,
    Messages: () => <div aria-label="消息列表" />,
    Empty: ({ children }: { children: ReactNode }) => <div>{children}</div>,
    ScrollToBottom: () => <button type="button">滚到底部</button>,
  },
  ComposerPrimitive: {
    Root: ({ children }: { children: ReactNode }) => <form aria-label="消息输入区">{children}</form>,
    Input: (props: Record<string, unknown>) => <textarea aria-label="发送消息" {...props} />,
    Send: ({ children }: { children: ReactNode }) => <button type="submit">{children}</button>,
    Cancel: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    AddAttachment: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
    Attachments: () => <div aria-label="附件列表" />,
  },
  MessagePrimitive: {
    Root: ({ children }: { children: ReactNode }) => <article>{children}</article>,
    Parts: () => <div>message parts</div>,
    Error: () => null,
  },
  ActionBarPrimitive: {
    Copy: ({ children }: { children: ReactNode }) => <button type="button">{children}</button>,
  },
}));

import { OpenDesignChat } from "../features/chat/ui/OpenDesignChat";

describe("assistant-ui chat layout", () => {
  it("renders base demo layout without a right agent state panel", () => {
    render(<OpenDesignChat threadId="thread-a" />);

    expect(screen.getByLabelText("会话侧边栏")).toBeInTheDocument();
    expect(screen.getByLabelText("聊天线程")).toBeInTheDocument();
    expect(screen.getByText("今天我能帮你什么？")).toBeInTheDocument();
    expect(screen.getByLabelText("消息输入区")).toBeInTheDocument();
    expect(screen.queryByLabelText("Agent State")).not.toBeInTheDocument();
  });

  it("places MCP and attachments controls inside the composer area", () => {
    render(<OpenDesignChat threadId="thread-a" />);
    const composer = screen.getByLabelText("消息输入区");

    expect(within(composer).getByLabelText("配置 MCP")).toBeInTheDocument();
    expect(within(composer).getByLabelText("附件列表")).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: 运行布局测试确认失败**

Run:

```bash
npm test -- src/test/assistant-ui-layout.test.tsx
```

Expected: FAIL，错误包含 `Cannot find module '../features/chat/ui/OpenDesignChat'`。

- [ ] **Step 3: 实现 UI 组件骨架**

Create `D:\AI\Opendesign\src\features\chat\ui\OpenDesignChat.tsx` with:

```tsx
import { PanelLeft } from "lucide-react";

import { Composer } from "./Composer";
import { Thread } from "./Thread";
import { ThreadSidebar } from "./ThreadSidebar";

type OpenDesignChatProps = {
  threadId: string;
};

export function OpenDesignChat({ threadId }: OpenDesignChatProps) {
  return (
    <div className="opendesign-chat" aria-label="OpenDesign chat">
      <ThreadSidebar />
      <section className="opendesign-chat__main">
        <header className="opendesign-chat__header">
          <button type="button" className="chat-icon-button" aria-label="显示会话栏">
            <PanelLeft aria-hidden="true" size={16} />
          </button>
          <span>新聊天</span>
        </header>
        <Thread />
        <Composer threadId={threadId} />
      </section>
    </div>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\ui\Thread.tsx`:

```tsx
import { ThreadPrimitive } from "@assistant-ui/react";

export function Thread() {
  return (
    <ThreadPrimitive.Root>
      <ThreadPrimitive.Viewport>
        <ThreadPrimitive.Empty>
          <div className="opendesign-chat__empty">今天我能帮你什么？</div>
        </ThreadPrimitive.Empty>
        <ThreadPrimitive.Messages />
        <ThreadPrimitive.ScrollToBottom />
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\ui\Composer.tsx`:

```tsx
import { ArrowUp, Paperclip, Square } from "lucide-react";
import { ComposerPrimitive } from "@assistant-ui/react";

import { McpConfig } from "../assistant-ui/McpConfig";

type ComposerProps = {
  threadId: string;
};

export function Composer({ threadId }: ComposerProps) {
  return (
    <ComposerPrimitive.Root>
      <ComposerPrimitive.Input placeholder="发个消息......（@ to ment，/ 用于命令）" />
      <div className="opendesign-composer__toolbar">
        <ComposerPrimitive.AddAttachment>
          <Paperclip aria-hidden="true" size={16} />
        </ComposerPrimitive.AddAttachment>
        <McpConfig threadId={threadId} />
        <ComposerPrimitive.Attachments />
        <ComposerPrimitive.Cancel>
          <Square aria-hidden="true" size={16} />
        </ComposerPrimitive.Cancel>
        <ComposerPrimitive.Send>
          <ArrowUp aria-hidden="true" size={16} />
        </ComposerPrimitive.Send>
      </div>
    </ComposerPrimitive.Root>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\ui\ThreadSidebar.tsx`:

```tsx
export function ThreadSidebar() {
  return (
    <aside className="opendesign-chat__sidebar" aria-label="会话侧边栏">
      <div className="opendesign-chat__brand">助理UI用户界面</div>
      <button type="button" className="opendesign-thread-new">新讨论串</button>
      <nav aria-label="会话列表">
        <p>现在</p>
        <button type="button">新聊天</button>
      </nav>
    </aside>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\ui\Message.tsx`:

```tsx
import { MessagePrimitive } from "@assistant-ui/react";

export function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts />
      <MessagePrimitive.Error />
    </MessagePrimitive.Root>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\ui\StatusBar.tsx`:

```tsx
export function StatusBar() {
  return <div className="opendesign-chat__status" aria-live="polite" />;
}
```

- [ ] **Step 4: 添加 assistant-ui renderer 文件**

Create `D:\AI\Opendesign\src\features\chat\assistant-ui\MarkdownText.tsx`:

```tsx
import { MarkdownTextPrimitive } from "@assistant-ui/react-markdown";

export function MarkdownText() {
  return <MarkdownTextPrimitive />;
}
```

Create `D:\AI\Opendesign\src\features\chat\assistant-ui\ToolFallback.tsx`:

```tsx
export function ToolFallback({ name, status }: { name: string; status: string }) {
  return (
    <section className="opendesign-tool-card" aria-label={`工具 ${name}`}>
      <strong>{name}</strong>
      <span>{status}</span>
    </section>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\assistant-ui\DataParts.tsx`:

```tsx
import { McpSnapshotDataPart } from "../features/data-parts/mcp-snapshot";
import { SubagentsDataPart } from "../features/data-parts/subagents";
import { TodosDataPart } from "../features/data-parts/todos";

export function DataParts({ part }: { part: { type: string; data: unknown } }) {
  if (part.type === "todos") return <TodosDataPart data={part.data} />;
  if (part.type === "mcp_snapshot") return <McpSnapshotDataPart data={part.data} />;
  if (part.type === "subagents") return <SubagentsDataPart data={part.data} />;
  return null;
}
```

Create `D:\AI\Opendesign\src\features\chat\features\data-parts\todos.tsx`:

```tsx
export function TodosDataPart({ data }: { data: unknown }) {
  const items = Array.isArray(data) ? data : [];
  return (
    <section className="opendesign-data-part" aria-label="任务计划">
      {items.map((item, index) => (
        <div key={index}>{String(item)}</div>
      ))}
    </section>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\features\data-parts\mcp-snapshot.tsx`:

```tsx
export function McpSnapshotDataPart({ data }: { data: unknown }) {
  const servers = typeof data === "object" && data !== null && "enabled_mcp_servers" in data
    ? (data as { enabled_mcp_servers?: string[] }).enabled_mcp_servers ?? []
    : [];
  return (
    <section className="opendesign-data-part" aria-label="MCP 状态">
      {servers.length === 0 ? "未连接 MCP" : servers.join(", ")}
    </section>
  );
}
```

Create `D:\AI\Opendesign\src\features\chat\features\data-parts\subagents.tsx`:

```tsx
export function SubagentsDataPart({ data }: { data: unknown }) {
  return (
    <section className="opendesign-data-part" aria-label="子代理状态">
      {JSON.stringify(data)}
    </section>
  );
}
```

- [ ] **Step 5: 跑布局测试**

Run:

```bash
npm test -- src/test/assistant-ui-layout.test.tsx
```

Expected: PASS。

- [ ] **Step 6: 提交 UI 骨架**

Run:

```bash
git add src/features/chat/ui src/features/chat/assistant-ui src/features/chat/features/data-parts src/test/assistant-ui-layout.test.tsx
git commit -m "feat: add assistant-ui chat primitives"
```

Expected: commit succeeds。

---

### Task 8: 切换 ChatLayout 到新 assistant-ui 入口并移除旧聊天 UI

**Files:**
- Modify: `D:\AI\Opendesign\src\features\chat\ChatLayout.tsx`
- Verify: `D:\AI\Opendesign\src\components\ChatLayout.tsx`
- Modify: `D:\AI\Opendesign\src\features\chat\index.ts`
- Modify: `D:\AI\Opendesign\src\features\chat\chat.css`
- Modify: `D:\AI\Opendesign\src\test\chat-layout.test.tsx`
- Remove: old files listed in the spec once no import references remain

- [ ] **Step 1: 更新 ChatLayout 行为测试**

Modify `D:\AI\Opendesign\src\test\chat-layout.test.tsx` by replacing old panel expectations with:

```tsx
it("renders the assistant-ui base layout without legacy agent state panels", async () => {
  render(<ChatLayout />);

  expect(await screen.findByLabelText("OpenDesign chat")).toBeInTheDocument();
  expect(screen.getByLabelText("会话侧边栏")).toBeInTheDocument();
  expect(screen.getByText("今天我能帮你什么？")).toBeInTheDocument();
  expect(screen.getByLabelText("消息输入区")).toBeInTheDocument();
  expect(screen.queryByLabelText("Agent State")).not.toBeInTheDocument();
  expect(screen.queryByText("TaskBoard")).not.toBeInTheDocument();
});
```

Replace old MCP dialog assertions with:

```tsx
it("uses assistant-ui MCP entry inside the composer", async () => {
  render(<ChatLayout />);

  const composer = await screen.findByLabelText("消息输入区");
  expect(within(composer).getByLabelText("配置 MCP")).toBeInTheDocument();
  expect(screen.queryByRole("dialog", { name: "MCP 线程设置" })).not.toBeInTheDocument();
});
```

- [ ] **Step 2: 跑 ChatLayout 测试确认失败**

Run:

```bash
npm test -- src/test/chat-layout.test.tsx
```

Expected: FAIL because `ChatLayout` still renders the old implementation。

- [ ] **Step 3: 替换 ChatLayout**

Replace `D:\AI\Opendesign\src\features\chat\ChatLayout.tsx` with:

```tsx
import { useCallback, useMemo, useState } from "react";

import { OpenDesignRuntimeProvider } from "./runtime/OpenDesignRuntimeProvider";
import { OpenDesignChat } from "./ui/OpenDesignChat";

const THREAD_STORAGE_KEY = "opendesign.chat.thread_id";

function readStoredThreadId(): string {
  if (typeof window === "undefined") return "thread-local";
  return window.localStorage.getItem(THREAD_STORAGE_KEY) || "thread-local";
}

export function ChatLayout() {
  const [threadId, setThreadId] = useState(readStoredThreadId);
  const handleThreadId = useCallback((nextThreadId: string) => {
    setThreadId(nextThreadId);
    window.localStorage.setItem(THREAD_STORAGE_KEY, nextThreadId);
  }, []);
  const providerKey = useMemo(() => threadId || "new-thread", [threadId]);

  return (
    <OpenDesignRuntimeProvider key={providerKey} threadId={threadId} onThreadId={handleThreadId}>
      <OpenDesignChat threadId={threadId} />
    </OpenDesignRuntimeProvider>
  );
}
```

- [ ] **Step 4: 重写 chat.css 为 Base Demo 布局**

Replace `D:\AI\Opendesign\src\features\chat\chat.css` with:

```css
.opendesign-chat {
  display: grid;
  grid-template-columns: 258px minmax(0, 1fr);
  min-height: 100vh;
  background: #ffffff;
  color: #0b0b0f;
}

.opendesign-chat__sidebar {
  border-right: 1px solid #ececf0;
  padding: 20px 12px;
  background: #fafafa;
}

.opendesign-chat__brand {
  font-weight: 700;
  margin-bottom: 24px;
}

.opendesign-thread-new {
  width: 100%;
  border: 0;
  border-radius: 8px;
  padding: 8px 12px;
  text-align: left;
  background: #f1f1f3;
}

.opendesign-chat__main {
  position: relative;
  display: grid;
  grid-template-rows: 56px minmax(0, 1fr) auto;
  min-width: 0;
}

.opendesign-chat__header {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 0 24px;
}

.opendesign-chat__empty {
  display: grid;
  place-items: end center;
  min-height: 45vh;
  font-size: 26px;
  font-weight: 700;
}

[aria-label="消息输入区"] {
  width: min(760px, calc(100vw - 48px));
  margin: 0 auto 22px;
  border: 1px solid #e5e5e9;
  border-radius: 24px;
  padding: 14px 16px;
  box-shadow: 0 8px 28px rgba(15, 23, 42, 0.08);
}

[aria-label="发送消息"] {
  width: 100%;
  min-height: 42px;
  border: 0;
  outline: 0;
  resize: none;
  font: inherit;
}

.opendesign-composer__toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.chat-icon-button,
.opendesign-composer__toolbar button {
  display: inline-grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 0;
  border-radius: 16px;
  background: transparent;
}

.opendesign-composer__toolbar button[type="submit"] {
  margin-left: auto;
  color: #ffffff;
  background: #8b8b8f;
}

.opendesign-tool-card,
.opendesign-data-part {
  border: 1px solid #e5e5e9;
  border-radius: 8px;
  padding: 10px 12px;
  background: #ffffff;
}

@media (max-width: 760px) {
  .opendesign-chat {
    grid-template-columns: 1fr;
  }

  .opendesign-chat__sidebar {
    display: none;
  }
}
```

- [ ] **Step 5: 确认顶层 ChatLayout re-export**

Check `D:\AI\Opendesign\src\components\ChatLayout.tsx` contains exactly:

```ts
export { ChatLayout } from "../features/chat/ChatLayout";
```

Replace the file with that single export if it differs.

- [ ] **Step 6: 删除旧 UI 文件**

Run:

```bash
git rm src/features/chat/components/McpThreadDialog.tsx src/features/chat/extensions/attachments/useAttachmentDrafts.ts src/features/chat/extensions/attachments/AttachmentStrip.tsx
```

Then inspect imports:

```bash
git grep -n "McpThreadDialog\|useAttachmentDrafts\|AttachmentStrip\|additional_kwargs.attachments" -- src/features/chat src/test
```

Expected: no matches for production chat code; tests may include negative string checks only。

- [ ] **Step 7: 跑 ChatLayout 测试**

Run:

```bash
npm test -- src/test/chat-layout.test.tsx src/test/assistant-ui-layout.test.tsx
```

Expected: PASS。

- [ ] **Step 8: 提交 ChatLayout 切换**

Run:

```bash
git add src/features/chat src/components/ChatLayout.tsx src/test/chat-layout.test.tsx
git commit -m "feat: switch chat layout to assistant-ui"
```

Expected: commit succeeds。

---

### Task 9: 旧测试迁移与全量前端验证

**Files:**
- Modify: `D:\AI\Opendesign\src\test\chat-attachments-composer.test.tsx`
- Modify: `D:\AI\Opendesign\src\test\chat-attachments-preview.test.tsx`
- Modify: `D:\AI\Opendesign\src\test\chat-attachments-upload.test.tsx`
- Modify: `D:\AI\Opendesign\src\test\chat-attachments-validation.test.ts`
- Modify: `D:\AI\Opendesign\src\test\chat-mcp-dialog.test.tsx`
- Modify: `D:\AI\Opendesign\src\test\task-board.test.tsx`
- Modify: `D:\AI\Opendesign\src\test\tool-timeline.test.tsx`
- Modify: `D:\AI\Opendesign\src\test\run-events.test.tsx`

- [ ] **Step 1: 将旧附件测试改为 AttachmentAdapter 行为**

For each attachment test file, remove assertions that inspect `additional_kwargs.attachments`. Replace with:

```ts
expect(submittedMessage.content).toEqual([
  { type: "text", text: "分析这个文件" },
  expect.objectContaining({
    type: "image",
    source_type: "url",
    metadata: expect.objectContaining({
      virtual_path: expect.stringMatching(/^\/attachments\//),
    }),
  }),
]);
```

- [ ] **Step 2: 将 MCP dialog 测试改为 assistant-ui MCP bridge 测试**

In `D:\AI\Opendesign\src\test\chat-mcp-dialog.test.tsx`, replace dialog assertions with:

```tsx
expect(screen.queryByRole("dialog", { name: "MCP 线程设置" })).not.toBeInTheDocument();
expect(screen.getByLabelText("配置 MCP")).toBeInTheDocument();
```

Use `src/test/assistant-ui-mcp.test.tsx` for storage load/save assertions。

- [ ] **Step 3: 将 Agent State 面板测试改为 message/data part 测试**

In task board, tool timeline, and run events tests, assert message-local rendering:

```tsx
expect(screen.queryByLabelText("Agent State")).not.toBeInTheDocument();
expect(screen.getByLabelText("任务计划")).toBeInTheDocument();
expect(screen.getByLabelText("MCP 状态")).toBeInTheDocument();
```

- [ ] **Step 4: 跑前端测试**

Run:

```bash
npm test
```

Expected: PASS。

- [ ] **Step 5: 跑前端 build**

Run:

```bash
npm run build
```

Expected: PASS。

- [ ] **Step 6: 提交测试迁移**

Run:

```bash
git add src/test
git commit -m "test: migrate chat tests to assistant-ui behavior"
```

Expected: commit succeeds。

---

### Task 10: 端到端验证与旧代码搜索门禁

**Files:**
- Modify: `D:\AI\Opendesign\e2e\chat-runtime-e2e.spec.ts`
- Modify: `D:\AI\Opendesign\src\features\chat\README.md`

- [ ] **Step 1: 更新 e2e 断言**

Modify `D:\AI\Opendesign\e2e\chat-runtime-e2e.spec.ts` to assert:

```ts
await expect(page.getByLabel("OpenDesign chat")).toBeVisible();
await expect(page.getByLabel("会话侧边栏")).toBeVisible();
await expect(page.getByText("今天我能帮你什么？")).toBeVisible();
await expect(page.getByLabel("Agent State")).toHaveCount(0);
await expect(page.getByLabel("配置 MCP")).toBeVisible();
await expect(page.getByLabel("消息输入区")).toBeVisible();
```

- [ ] **Step 2: 更新 chat README**

Replace `D:\AI\Opendesign\src\features\chat\README.md` with:

```md
# Chat Feature

本目录的聊天 UI 基于 assistant-ui。

运行时入口：

- `runtime/OpenDesignRuntimeProvider.tsx`：创建 `@assistant-ui/react-langchain` runtime。
- `ui/OpenDesignChat.tsx`：组合 Thread、Composer、ThreadSidebar。
- `features/attachments/OpenDesignAttachmentAdapter.ts`：接入 assistant-ui AttachmentAdapter。
- `features/mcp/`：接入 assistant-ui MCP storage/resource bridge。
- `features/data-parts/`：把 Deep Agents state 渲染为 assistant-ui data parts。

约束：

- 不添加独立右侧 Agent State 面板。
- 不恢复 `McpThreadDialog`。
- 不恢复 `useAttachmentDrafts`。
- 新消息不使用 `additional_kwargs.attachments`。
```

- [ ] **Step 3: 运行旧代码搜索门禁**

Run:

```bash
git grep -n "McpThreadDialog\|useAttachmentDrafts\|additional_kwargs.attachments\|AgentStatePanel" -- src/features/chat src/test e2e
```

Expected: exit 1 with no matches, or matches only inside README negative constraints and tests named as negative assertions。

- [ ] **Step 4: 运行后端相关测试**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/attachments backend/tests/modules/connectors backend/tests/agent/test_coordinator_mcp.py backend/tests/agent/capabilities/test_mcp.py -q
```

Expected: PASS。

- [ ] **Step 5: 运行 e2e**

Run:

```bash
npm run test:e2e
```

Expected: PASS with local frontend/backend dev servers configured for the e2e harness。

- [ ] **Step 6: 提交文档与 e2e**

Run:

```bash
git add src/features/chat/README.md e2e/chat-runtime-e2e.spec.ts
git commit -m "test: verify assistant-ui chat cutover"
```

Expected: commit succeeds。

---

## 最终验收命令

Run:

```bash
npm run build
npm test
backend\.venv\Scripts\python.exe -m pytest backend/tests/modules/attachments backend/tests/modules/connectors backend/tests/agent/test_coordinator_mcp.py backend/tests/agent/capabilities/test_mcp.py -q
npm run test:e2e
git grep -n "McpThreadDialog\|useAttachmentDrafts\|additional_kwargs.attachments\|AgentStatePanel" -- src/features/chat src/test e2e
```

Expected:

- `npm run build`: PASS
- `npm test`: PASS
- selected backend pytest command: PASS
- `npm run test:e2e`: PASS
- `git grep`: no production matches; README negative constraints are acceptable

## 自查结果

- 规格覆盖：计划覆盖 assistant-ui runtime、Base Demo 布局、无右侧 Agent State、MCP storage/resource、后端 MCP tool injection、附件 AttachmentAdapter、LangChain multimodal blocks、Deep Agents 虚拟路径、测试迁移和旧代码搜索门禁。
- 占位词扫描：未发现禁用占位词或“以后补全”式任务。
- 类型一致性：前后端附件字段统一使用 `attachment_id`、`thread_id`、`mime_type`、`url`、`virtual_path`；MCP storage 统一使用 `servers`、`connected`、`profile`；run context 统一使用 `enabled_mcp_servers`，`enabled_tool_groups` 仅作为后端兼容读取。
