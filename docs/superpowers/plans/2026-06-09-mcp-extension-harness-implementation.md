# MCP 扩展 Harness Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个开发者配置、thread 级启用、工具级开关、可审计、可渲染的 MCP Extension Harness，并用 Mock MCP 与 RFEM/Dlubal 跑通 MVP。

**Architecture:** 后端新增 `app/mcp_extensions` 域，负责 manifest、adapter、capability catalog、thread settings、SecretStore、audit 和新 API；LangGraph 从 `AgentState.mcp` 快照选择 MCP 工具；前端升级 Connectors 页面并在聊天页新增 MCP dialog，工具渲染抽成 registry + descriptor fallback。

**Tech Stack:** Python 3.11、FastAPI、LangGraph、LangChain MCP adapters、SQLite、React 18、TypeScript、`@langchain/react useStream`、Vitest、pytest。

---

## 文件结构

后端新增文件：

- `backend/app/mcp_extensions/__init__.py`：MCP Extension domain package。
- `backend/app/mcp_extensions/models.py`：manifest、descriptor、thread settings、audit、secret 数据模型。
- `backend/app/mcp_extensions/manifest.py`：manifest loader 与 manifest override 合并逻辑。
- `backend/app/mcp_extensions/adapters.py`：adapter 协议、registry、Mock adapter、RFEM adapter wrapper。
- `backend/app/mcp_extensions/secrets.py`：`SecretStore` 抽象与本机文件实现。
- `backend/app/mcp_extensions/settings_store.py`：thread MCP settings SQLite repo。
- `backend/app/mcp_extensions/audit.py`：MCP tool call audit SQLite repo 和脱敏摘要。
- `backend/app/mcp_extensions/service.py`：连接器 catalog、capability catalog、thread settings、audit 的应用服务。
- `backend/app/api/routers/mcp_extensions.py`：新 `/api/mcp/extensions/...` API。
- `backend/app/integrations/mock_mcp/__init__.py`：Mock MCP connector package。
- `backend/app/integrations/mock_mcp/server.py`：测试用 Mock MCP capabilities。
- `backend/app/mcp_extensions/manifests/mock.yaml`：Mock connector manifest。
- `backend/app/mcp_extensions/manifests/rfem.yaml`：RFEM/Dlubal connector manifest。

后端修改文件：

- `backend/app/api/app.py`：替换旧 router import/include。
- `backend/app/agent/state.py`：加入结构化 `mcp` snapshot。
- `backend/app/agent/tools/mcp.py`：按 connector/tool snapshot 发现和过滤工具。
- `backend/app/agent/tools/registry.py`：从 MCP descriptor metadata 读取风险、display、默认策略。
- `backend/app/agent/tools/hooks.py`：加入 MCP audit hook 调用点。
- `backend/app/agent/graph.py`：把 audit repo 注入 tool hooks。
- `backend/app/agent/nodes.py`：模型绑定工具时使用同一 MCP selected tools。

后端测试文件：

- `backend/tests/test_mcp_extensions_manifest.py`
- `backend/tests/test_mcp_extensions_api.py`
- `backend/tests/test_mcp_extensions_runtime.py`
- `backend/tests/test_mcp_extensions_audit.py`

前端新增文件：

- `src/features/connectors/types.ts`：新 MCP Extension API 类型。
- `src/features/connectors/api.ts`：替换为新 API client。
- `src/features/chat/components/McpThreadDialog.tsx`：thread 级 connector/tool dialog。
- `src/features/chat/tools/registry.ts`：tool renderer registry。
- `src/features/chat/tools/renderers/GenericMcpToolCard.tsx`
- `src/features/chat/tools/renderers/WebSearchToolCard.tsx`
- `src/features/chat/tools/renderers/RfemToolCards.tsx`

前端修改文件：

- `src/features/connectors/pages/ConnectorsPage.tsx`：升级为全局 MCP 控制台。
- `src/features/chat/ChatLayout.tsx`：加载 thread MCP settings、提交时同步 snapshot、渲染 MCP dialog 入口。
- `src/features/chat/components/Composer.tsx` 或 `src/features/chat/components/ChatShell.tsx`：放置 plug 触发按钮。
- `src/features/chat/components/ToolTimeline.tsx`：改用 registry。
- `src/features/chat/types.ts`：加入 `mcp` snapshot 和 descriptor 类型。

前端测试文件：

- `src/test/connectors-ui.test.tsx`
- `src/test/chat-mcp-dialog.test.tsx`
- `src/test/tool-renderer-registry.test.tsx`
- `src/test/tool-timeline.test.tsx`

---

### Task 1: 后端 MCP Extension 数据模型与 manifest loader

**Files:**
- Create: `backend/app/mcp_extensions/__init__.py`
- Create: `backend/app/mcp_extensions/models.py`
- Create: `backend/app/mcp_extensions/manifest.py`
- Create: `backend/app/mcp_extensions/manifests/mock.yaml`
- Create: `backend/app/mcp_extensions/manifests/rfem.yaml`
- Test: `backend/tests/test_mcp_extensions_manifest.py`

- [ ] **Step 1: 写 manifest loader 失败测试**

Create `backend/tests/test_mcp_extensions_manifest.py`:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from app.mcp_extensions.manifest import (
    ManifestError,
    load_connector_manifests,
    merge_capability_descriptor,
)


def test_load_connector_manifests_reads_mock_and_rfem_defaults():
    manifests = {item.connector_id: item for item in load_connector_manifests()}

    assert set(manifests) >= {"mock", "rfem"}
    assert manifests["mock"].runtime_type == "local"
    assert manifests["mock"].capabilities.tools is True
    assert manifests["mock"].capabilities.resources is True
    assert manifests["mock"].capabilities.prompts is True
    assert manifests["mock"].auth_modes == ["none"]
    assert manifests["rfem"].runtime_type == "local"
    assert "local_secret" in manifests["rfem"].auth_modes


def test_manifest_loader_rejects_missing_required_fields(tmp_path: Path):
    bad_manifest = tmp_path / "bad.yaml"
    bad_manifest.write_text("connector_id: bad\n", encoding="utf-8")

    with pytest.raises(ManifestError, match="display_name"):
        load_connector_manifests(tmp_path)


def test_merge_capability_descriptor_uses_mcp_schema_and_manifest_override():
    merged = merge_capability_descriptor(
        connector_id="mock",
        capability_type="tool",
        name="create_design_item",
        description="MCP description",
        input_schema={"type": "object", "properties": {"name": {"type": "string"}}},
        override={
            "risk_level": "high",
            "requires_confirmation": True,
            "enabled_by_default": False,
            "display": {
                "title": "创建设计对象",
                "renderer_key": "mock.create_design_item",
                "summary_fields": ["name"],
            },
        },
    )

    assert merged.connector_id == "mock"
    assert merged.canonical_name == "mcp__mock__create_design_item"
    assert merged.input_schema == {
        "type": "object",
        "properties": {"name": {"type": "string"}},
    }
    assert merged.risk_level == "high"
    assert merged.requires_confirmation is True
    assert merged.enabled_by_default is False
    assert merged.display["title"] == "创建设计对象"


def test_merge_capability_descriptor_defaults_unknown_tool_to_high_risk_disabled():
    merged = merge_capability_descriptor(
        connector_id="mock",
        capability_type="tool",
        name="unconfigured_write",
        description="Unknown write tool",
        input_schema={"type": "object"},
        override=None,
    )

    assert merged.risk_level == "high"
    assert merged.requires_confirmation is True
    assert merged.enabled_by_default is False
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_manifest.py -q
```

Expected: fails with `ModuleNotFoundError: No module named 'app.mcp_extensions'`.

- [ ] **Step 3: 新增数据模型**

Create `backend/app/mcp_extensions/__init__.py`:

```python
"""MCP Extension Harness domain."""
```

Create `backend/app/mcp_extensions/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

CapabilityType = Literal["tool", "resource", "prompt"]
RuntimeType = Literal["local", "remote"]
TransportType = Literal["http", "stdio", "streamable-http"]
AuthMode = Literal["none", "local_secret", "bearer", "oauth_reserved"]
RiskLevel = Literal["read", "high"]


@dataclass(frozen=True, slots=True)
class ConnectorCapabilities:
    tools: bool = True
    resources: bool = False
    prompts: bool = False


@dataclass(frozen=True, slots=True)
class ConnectorManifest:
    connector_id: str
    display_name: str
    vendor: str
    runtime_type: RuntimeType
    transport: TransportType
    adapter_key: str
    auth_modes: list[AuthMode]
    capabilities: ConnectorCapabilities
    display: dict[str, Any] = field(default_factory=dict)
    defaults: dict[str, Any] = field(default_factory=dict)
    tool_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    resource_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    prompt_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CapabilityDescriptor:
    type: CapabilityType
    connector_id: str
    name: str
    canonical_name: str
    description: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    risk_level: RiskLevel = "high"
    requires_confirmation: bool = True
    enabled_by_default: bool = False
    display: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ThreadMcpSettings:
    thread_id: str
    enabled_connectors: list[str]
    enabled_tools: dict[str, list[str]]
    disabled_tools: dict[str, list[str]]
    updated_at: str


@dataclass(frozen=True, slots=True)
class AgentStateMcpSnapshot:
    enabled_connectors: list[str]
    enabled_tools: list[str]
    catalog_revision: str
```

- [ ] **Step 4: 新增 manifest 文件**

Create `backend/app/mcp_extensions/manifests/mock.yaml`:

```yaml
connector_id: mock
display_name: Mock MCP
vendor: OpenDesign
runtime_type: local
transport: http
adapter_key: mock
auth_modes:
  - none
capabilities:
  tools: true
  resources: true
  prompts: true
display:
  icon: flask
  category: testing
  description: Stable MCP connector used for extension harness tests.
defaults:
  enabled_in_new_threads: false
tools:
  search_catalog:
    risk_level: read
    requires_confirmation: false
    enabled_by_default: true
    display:
      title: 搜索 Mock 目录
      renderer_key: mock.search_catalog
      summary_fields:
        - query
  create_design_item:
    risk_level: high
    requires_confirmation: true
    enabled_by_default: false
    display:
      title: 创建 Mock 设计对象
      renderer_key: mock.create_design_item
      summary_fields:
        - name
  fail_with_error:
    risk_level: read
    requires_confirmation: false
    enabled_by_default: true
    display:
      title: Mock 错误工具
      renderer_key: mock.fail_with_error
      summary_fields:
        - reason
```

Create `backend/app/mcp_extensions/manifests/rfem.yaml`:

```yaml
connector_id: rfem
display_name: RFEM 6
vendor: Dlubal
runtime_type: local
transport: streamable-http
adapter_key: rfem
auth_modes:
  - local_secret
capabilities:
  tools: true
  resources: true
  prompts: true
display:
  icon: building-2
  category: structural
  description: Dlubal RFEM MCP connector.
defaults:
  enabled_in_new_threads: false
tools: {}
```

- [ ] **Step 5: 实现 manifest loader 与 descriptor merge**

Create `backend/app/mcp_extensions/manifest.py`:

```python
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.mcp_extensions.models import (
    CapabilityDescriptor,
    ConnectorCapabilities,
    ConnectorManifest,
)

_MANIFEST_DIR = Path(__file__).resolve().parent / "manifests"
_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9_-]+")


class ManifestError(RuntimeError):
    pass


def safe_mcp_name(value: str, fallback: str = "tool") -> str:
    text = _SAFE_NAME_RE.sub("_", str(value or "").strip()).strip("_").lower()
    return text or fallback


def canonical_tool_name(connector_id: str, tool_name: str) -> str:
    return f"mcp__{safe_mcp_name(connector_id, 'connector')}__{safe_mcp_name(tool_name, 'tool')}"


def _read_manifest(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(raw)
    else:
        import yaml

        data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise ManifestError(f"{path} must contain an object")
    return data


def _required(data: dict[str, Any], key: str, path: Path) -> Any:
    value = data.get(key)
    if value in (None, ""):
        raise ManifestError(f"{path.name} missing required field: {key}")
    return value


def _capabilities(raw: Any) -> ConnectorCapabilities:
    data = raw if isinstance(raw, dict) else {}
    return ConnectorCapabilities(
        tools=bool(data.get("tools", True)),
        resources=bool(data.get("resources", False)),
        prompts=bool(data.get("prompts", False)),
    )


def load_connector_manifests(directory: Path | None = None) -> list[ConnectorManifest]:
    base = directory or _MANIFEST_DIR
    result: list[ConnectorManifest] = []
    for path in sorted(base.glob("*")):
        if path.suffix.lower() not in {".json", ".yaml", ".yml"}:
            continue
        data = _read_manifest(path)
        result.append(
            ConnectorManifest(
                connector_id=str(_required(data, "connector_id", path)),
                display_name=str(_required(data, "display_name", path)),
                vendor=str(_required(data, "vendor", path)),
                runtime_type=str(_required(data, "runtime_type", path)),  # type: ignore[arg-type]
                transport=str(_required(data, "transport", path)),  # type: ignore[arg-type]
                adapter_key=str(_required(data, "adapter_key", path)),
                auth_modes=[str(item) for item in data.get("auth_modes", ["none"])],
                capabilities=_capabilities(data.get("capabilities")),
                display=dict(data.get("display") or {}),
                defaults=dict(data.get("defaults") or {}),
                tool_overrides=dict(data.get("tools") or {}),
                resource_overrides=dict(data.get("resources") or {}),
                prompt_overrides=dict(data.get("prompts") or {}),
            )
        )
    return result


def merge_capability_descriptor(
    *,
    connector_id: str,
    capability_type: str,
    name: str,
    description: str,
    input_schema: dict[str, Any] | None = None,
    override: dict[str, Any] | None = None,
) -> CapabilityDescriptor:
    data = dict(override or {})
    risk_level = str(data.get("risk_level") or "high")
    requires_confirmation = bool(data.get("requires_confirmation", risk_level != "read"))
    enabled_by_default = bool(data.get("enabled_by_default", False))
    canonical_name = (
        canonical_tool_name(connector_id, name)
        if capability_type == "tool"
        else f"{connector_id}:{capability_type}:{name}"
    )
    return CapabilityDescriptor(
        type=capability_type,  # type: ignore[arg-type]
        connector_id=connector_id,
        name=name,
        canonical_name=canonical_name,
        description=str(data.get("description") or description or ""),
        input_schema=dict(input_schema or {}),
        risk_level="read" if risk_level == "read" else "high",
        requires_confirmation=requires_confirmation,
        enabled_by_default=enabled_by_default,
        display=dict(data.get("display") or {}),
    )
```

- [ ] **Step 6: 添加 PyYAML 依赖**

Modify `backend/requirements.txt` and add:

```text
PyYAML>=6.0.0
```

- [ ] **Step 7: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_manifest.py -q
```

Expected: `4 passed`.

- [ ] **Step 8: 提交**

```powershell
git add backend/app/mcp_extensions backend/tests/test_mcp_extensions_manifest.py backend/requirements.txt
git commit -m "feat: add mcp extension manifests"
```

---

### Task 2: SecretStore、thread settings store 与 audit repo

**Files:**
- Create: `backend/app/mcp_extensions/secrets.py`
- Create: `backend/app/mcp_extensions/settings_store.py`
- Create: `backend/app/mcp_extensions/audit.py`
- Test: `backend/tests/test_mcp_extensions_audit.py`

- [ ] **Step 1: 写持久化和脱敏失败测试**

Create `backend/tests/test_mcp_extensions_audit.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from app.mcp_extensions.audit import McpAuditStore, summarize_value
from app.mcp_extensions.secrets import FileSecretStore
from app.mcp_extensions.settings_store import ThreadMcpSettingsStore


def test_file_secret_store_writes_secret_and_returns_redacted_status(tmp_path: Path):
    store = FileSecretStore(tmp_path / "secrets")

    status = store.write_secret("rfem", "api_key", "REAL-SECRET")

    assert status == {
        "connector_id": "rfem",
        "key": "api_key",
        "configured": True,
    }
    assert "REAL-SECRET" in (tmp_path / "secrets" / "rfem.json").read_text(encoding="utf-8")
    assert "REAL-SECRET" not in json.dumps(status)


def test_thread_mcp_settings_store_round_trips_thread_settings(tmp_path: Path):
    store = ThreadMcpSettingsStore(tmp_path / "mcp-settings.sqlite")

    saved = store.save(
        thread_id="thread-1",
        enabled_connectors=["mock"],
        enabled_tools={"mock": ["mcp__mock__search_catalog"]},
        disabled_tools={"mock": ["mcp__mock__create_design_item"]},
    )
    loaded = store.get("thread-1")

    assert loaded == saved
    assert loaded.thread_id == "thread-1"
    assert loaded.enabled_connectors == ["mock"]
    assert loaded.enabled_tools == {"mock": ["mcp__mock__search_catalog"]}
    assert loaded.disabled_tools == {"mock": ["mcp__mock__create_design_item"]}


def test_summarize_value_redacts_secret_keys_and_limits_length():
    summary = summarize_value(
        {
            "query": "member",
            "api_key": "REAL-SECRET",
            "nested": {"authorization": "Bearer REAL-SECRET"},
            "large": "x" * 5000,
        },
        max_chars=240,
    )

    assert "REAL-SECRET" not in summary
    assert "***" in summary
    assert len(summary) <= 240


def test_mcp_audit_store_records_lifecycle(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")

    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-1",
        connector_id="mock",
        tool_name="mcp__mock__search_catalog",
        args={"query": "beam"},
    )
    store.record_finished(
        call_id="call-1",
        output={"status": "ok", "result": "found"},
        duration_ms=42,
    )

    rows = store.query(thread_id="thread-1")
    assert len(rows) == 1
    assert rows[0]["status"] == "finished"
    assert rows[0]["duration_ms"] == 42
    assert rows[0]["connector_id"] == "mock"
    assert "beam" in rows[0]["args_summary"]
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_audit.py -q
```

Expected: fails with missing modules.

- [ ] **Step 3: 实现 FileSecretStore**

Create `backend/app/mcp_extensions/secrets.py`:

```python
from __future__ import annotations

import json
from pathlib import Path


class FileSecretStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, object]:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f"{connector_id}.json"
        data = {}
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        data[str(key)] = str(value)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"connector_id": connector_id, "key": key, "configured": True}

    def status(self, connector_id: str, key: str) -> dict[str, object]:
        path = self.root / f"{connector_id}.json"
        configured = False
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            configured = isinstance(data, dict) and bool(data.get(key))
        return {"connector_id": connector_id, "key": key, "configured": configured}
```

- [ ] **Step 4: 实现 ThreadMcpSettingsStore**

Create `backend/app/mcp_extensions/settings_store.py`:

```python
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from app.mcp_extensions.models import ThreadMcpSettings


class ThreadMcpSettingsStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS thread_mcp_settings (
                    thread_id TEXT PRIMARY KEY,
                    enabled_connectors TEXT NOT NULL,
                    enabled_tools TEXT NOT NULL,
                    disabled_tools TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def save(
        self,
        *,
        thread_id: str,
        enabled_connectors: list[str],
        enabled_tools: dict[str, list[str]],
        disabled_tools: dict[str, list[str]],
    ) -> ThreadMcpSettings:
        updated_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO thread_mcp_settings
                    (thread_id, enabled_connectors, enabled_tools, disabled_tools, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                    enabled_connectors = excluded.enabled_connectors,
                    enabled_tools = excluded.enabled_tools,
                    disabled_tools = excluded.disabled_tools,
                    updated_at = excluded.updated_at
                """,
                (
                    thread_id,
                    json.dumps(enabled_connectors, ensure_ascii=False),
                    json.dumps(enabled_tools, ensure_ascii=False),
                    json.dumps(disabled_tools, ensure_ascii=False),
                    updated_at,
                ),
            )
        return self.get(thread_id)

    def get(self, thread_id: str) -> ThreadMcpSettings:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM thread_mcp_settings WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
        if row is None:
            return ThreadMcpSettings(
                thread_id=thread_id,
                enabled_connectors=[],
                enabled_tools={},
                disabled_tools={},
                updated_at="",
            )
        return ThreadMcpSettings(
            thread_id=row["thread_id"],
            enabled_connectors=json.loads(row["enabled_connectors"]),
            enabled_tools=json.loads(row["enabled_tools"]),
            disabled_tools=json.loads(row["disabled_tools"]),
            updated_at=row["updated_at"],
        )
```

- [ ] **Step 5: 实现 McpAuditStore**

Create `backend/app/mcp_extensions/audit.py`:

```python
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SECRET_KEYS = {"api_key", "apikey", "authorization", "auth", "token", "secret", "password"}


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "***" if key.lower() in SECRET_KEYS else _redact(entry)
            for key, entry in value.items()
        }
    if isinstance(value, list):
        return [_redact(entry) for entry in value]
    return value


def summarize_value(value: Any, *, max_chars: int = 2000) -> str:
    text = json.dumps(_redact(value), ensure_ascii=False, default=str)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


class McpAuditStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _ensure_schema(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS mcp_tool_audit (
                    call_id TEXT PRIMARY KEY,
                    thread_id TEXT,
                    run_id TEXT,
                    connector_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    args_summary TEXT NOT NULL,
                    output_summary TEXT,
                    error TEXT,
                    approval_decision TEXT,
                    duration_ms INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def record_started(
        self,
        *,
        thread_id: str | None,
        run_id: str | None,
        call_id: str,
        connector_id: str,
        tool_name: str,
        args: Any,
    ) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR REPLACE INTO mcp_tool_audit
                    (call_id, thread_id, run_id, connector_id, tool_name, status,
                     args_summary, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    call_id,
                    thread_id,
                    run_id,
                    connector_id,
                    tool_name,
                    "started",
                    summarize_value(args),
                    timestamp,
                    timestamp,
                ),
            )

    def record_finished(self, *, call_id: str, output: Any, duration_ms: int) -> None:
        self._update(
            call_id=call_id,
            status="finished",
            output_summary=summarize_value(output),
            duration_ms=duration_ms,
        )

    def record_error(self, *, call_id: str, error: str, duration_ms: int) -> None:
        self._update(call_id=call_id, status="error", error=error, duration_ms=duration_ms)

    def record_approval(self, *, call_id: str, decision: str) -> None:
        self._update(call_id=call_id, approval_decision=decision)

    def _update(self, *, call_id: str, **updates: Any) -> None:
        allowed = {
            "status",
            "output_summary",
            "error",
            "approval_decision",
            "duration_ms",
        }
        assignments = [f"{key} = ?" for key in updates if key in allowed]
        values = [updates[key] for key in updates if key in allowed]
        assignments.append("updated_at = ?")
        values.append(datetime.now(timezone.utc).isoformat())
        values.append(call_id)
        with self._connect() as connection:
            connection.execute(
                f"UPDATE mcp_tool_audit SET {', '.join(assignments)} WHERE call_id = ?",
                values,
            )

    def query(self, *, thread_id: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM mcp_tool_audit"
        params: list[Any] = []
        if thread_id:
            sql += " WHERE thread_id = ?"
            params.append(thread_id)
        sql += " ORDER BY created_at DESC"
        with self._connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
```

- [ ] **Step 6: 运行测试确认通过**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_audit.py -q
```

Expected: `4 passed`.

- [ ] **Step 7: 提交**

```powershell
git add backend/app/mcp_extensions/secrets.py backend/app/mcp_extensions/settings_store.py backend/app/mcp_extensions/audit.py backend/tests/test_mcp_extensions_audit.py
git commit -m "feat: add mcp extension stores"
```

---

### Task 3: Adapter registry、Mock connector 与 Extension service

**Files:**
- Create: `backend/app/mcp_extensions/adapters.py`
- Create: `backend/app/mcp_extensions/service.py`
- Create: `backend/app/integrations/mock_mcp/__init__.py`
- Create: `backend/app/integrations/mock_mcp/server.py`
- Test: `backend/tests/test_mcp_extensions_api.py`

- [ ] **Step 1: 写 service 和 API 失败测试**

Create `backend/tests/test_mcp_extensions_api.py`:

```python
from __future__ import annotations

from fastapi.testclient import TestClient

from app.api.app import app


def test_mcp_extensions_api_lists_connectors_and_capability_counts():
    client = TestClient(app)

    response = client.get("/api/mcp/extensions/connectors")

    assert response.status_code == 200
    mock = next(item for item in response.json()["items"] if item["connector_id"] == "mock")
    assert mock["display_name"] == "Mock MCP"
    assert mock["capability_counts"] == {"tools": 3, "resources": 1, "prompts": 1}
    assert mock["custom_server_supported"] is False


def test_mcp_extensions_api_returns_tools_resources_and_prompts():
    client = TestClient(app)

    response = client.get("/api/mcp/extensions/connectors/mock/capabilities")

    assert response.status_code == 200
    body = response.json()
    tool_names = {tool["canonical_name"] for tool in body["tools"]}
    assert "mcp__mock__search_catalog" in tool_names
    assert "mcp__mock__create_design_item" in tool_names
    assert body["resources"][0]["name"] == "mock://catalog"
    assert body["prompts"][0]["name"] == "mock_design_brief"


def test_mcp_extensions_thread_settings_round_trip():
    client = TestClient(app)

    response = client.put(
        "/api/mcp/extensions/threads/thread-api-1",
        json={
            "enabled_connectors": ["mock"],
            "enabled_tools": {"mock": ["mcp__mock__search_catalog"]},
            "disabled_tools": {"mock": ["mcp__mock__create_design_item"]},
        },
    )
    loaded = client.get("/api/mcp/extensions/threads/thread-api-1")

    assert response.status_code == 200
    assert loaded.status_code == 200
    assert loaded.json()["enabled_connectors"] == ["mock"]
    assert loaded.json()["enabled_tools"] == {"mock": ["mcp__mock__search_catalog"]}
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_api.py -q
```

Expected: fails with `404` or missing router.

- [ ] **Step 3: 实现 adapter registry 和 Mock adapter**

Create `backend/app/integrations/mock_mcp/__init__.py`:

```python
"""Mock MCP connector used by tests."""
```

Create `backend/app/integrations/mock_mcp/server.py`:

```python
from __future__ import annotations

MOCK_TOOLS = [
    {
        "name": "search_catalog",
        "description": "Search the mock design catalog.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "create_design_item",
        "description": "Create a mock design item.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "fail_with_error",
        "description": "Return a deterministic mock error.",
        "input_schema": {
            "type": "object",
            "properties": {"reason": {"type": "string"}},
        },
    },
]

MOCK_RESOURCES = [{"name": "mock://catalog", "description": "Mock design catalog"}]
MOCK_PROMPTS = [{"name": "mock_design_brief", "description": "Create a design brief"}]
```

Create `backend/app/mcp_extensions/adapters.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.integrations.mock_mcp.server import MOCK_PROMPTS, MOCK_RESOURCES, MOCK_TOOLS
from app.mcp_extensions.models import ConnectorManifest


class McpExtensionAdapter(Protocol):
    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        ...

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        ...


@dataclass(slots=True)
class MockMcpAdapter:
    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        return {
            "connector_id": manifest.connector_id,
            "ready": True,
            "running": True,
            "auth_required": False,
            "status": "running",
        }

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        return {
            "tools": list(MOCK_TOOLS),
            "resources": list(MOCK_RESOURCES),
            "prompts": list(MOCK_PROMPTS),
        }


@dataclass(slots=True)
class RfemAdapter:
    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        return {
            "connector_id": manifest.connector_id,
            "ready": False,
            "running": False,
            "auth_required": True,
            "status": "dependency_missing",
        }

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        return {"tools": [], "resources": [], "prompts": []}


def default_adapter_registry() -> dict[str, McpExtensionAdapter]:
    return {"mock": MockMcpAdapter(), "rfem": RfemAdapter()}
```

- [ ] **Step 4: 实现 Extension service**

Create `backend/app/mcp_extensions/service.py`:

```python
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.mcp_extensions.adapters import default_adapter_registry
from app.mcp_extensions.audit import McpAuditStore
from app.mcp_extensions.manifest import load_connector_manifests, merge_capability_descriptor
from app.mcp_extensions.models import CapabilityDescriptor, ConnectorManifest
from app.mcp_extensions.secrets import FileSecretStore
from app.mcp_extensions.settings_store import ThreadMcpSettingsStore


def _runtime_root() -> Path:
    return Path(__file__).resolve().parents[3] / ".langgraph_api" / "mcp-extensions"


class McpExtensionService:
    def __init__(
        self,
        *,
        settings_store: ThreadMcpSettingsStore | None = None,
        audit_store: McpAuditStore | None = None,
        secret_store: FileSecretStore | None = None,
    ) -> None:
        root = _runtime_root()
        self.manifests = {item.connector_id: item for item in load_connector_manifests()}
        self.adapters = default_adapter_registry()
        self.settings_store = settings_store or ThreadMcpSettingsStore(root / "thread-settings.sqlite")
        self.audit_store = audit_store or McpAuditStore(root / "audit.sqlite")
        self.secret_store = secret_store or FileSecretStore(root / "secrets")

    def list_connectors(self) -> list[dict[str, Any]]:
        return [self.connector_view(manifest) for manifest in self.manifests.values()]

    def connector_view(self, manifest: ConnectorManifest) -> dict[str, Any]:
        capabilities = self.capabilities(manifest.connector_id)
        adapter = self.adapters[manifest.adapter_key]
        status = adapter.status(manifest)
        return {
            "connector_id": manifest.connector_id,
            "display_name": manifest.display_name,
            "vendor": manifest.vendor,
            "runtime_type": manifest.runtime_type,
            "transport": manifest.transport,
            "auth_modes": manifest.auth_modes,
            "display": manifest.display,
            "status": status,
            "capability_counts": {
                "tools": len(capabilities["tools"]),
                "resources": len(capabilities["resources"]),
                "prompts": len(capabilities["prompts"]),
            },
            "custom_server_supported": False,
        }

    def capabilities(self, connector_id: str) -> dict[str, list[dict[str, Any]]]:
        manifest = self.manifests[connector_id]
        adapter = self.adapters[manifest.adapter_key]
        discovered = adapter.discover(manifest)
        tools = [
            self._descriptor_dict(
                merge_capability_descriptor(
                    connector_id=connector_id,
                    capability_type="tool",
                    name=str(item["name"]),
                    description=str(item.get("description") or ""),
                    input_schema=dict(item.get("input_schema") or {}),
                    override=manifest.tool_overrides.get(str(item["name"])),
                )
            )
            for item in discovered["tools"]
        ]
        resources = [
            {"connector_id": connector_id, **item}
            for item in discovered.get("resources", [])
        ]
        prompts = [
            {"connector_id": connector_id, **item}
            for item in discovered.get("prompts", [])
        ]
        return {"tools": tools, "resources": resources, "prompts": prompts}

    def catalog_revision(self) -> str:
        payload = json.dumps(self.list_connectors(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def thread_settings(self, thread_id: str):
        return self.settings_store.get(thread_id)

    def save_thread_settings(
        self,
        *,
        thread_id: str,
        enabled_connectors: list[str],
        enabled_tools: dict[str, list[str]],
        disabled_tools: dict[str, list[str]],
    ):
        return self.settings_store.save(
            thread_id=thread_id,
            enabled_connectors=enabled_connectors,
            enabled_tools=enabled_tools,
            disabled_tools=disabled_tools,
        )

    def _descriptor_dict(self, descriptor: CapabilityDescriptor) -> dict[str, Any]:
        return {
            "type": descriptor.type,
            "connector_id": descriptor.connector_id,
            "name": descriptor.name,
            "canonical_name": descriptor.canonical_name,
            "description": descriptor.description,
            "input_schema": descriptor.input_schema,
            "risk_level": descriptor.risk_level,
            "requires_confirmation": descriptor.requires_confirmation,
            "enabled_by_default": descriptor.enabled_by_default,
            "display": descriptor.display,
        }


def mcp_extension_service() -> McpExtensionService:
    return McpExtensionService()
```

- [ ] **Step 5: 实现 API router 并挂载**

Create `backend/app/api/routers/mcp_extensions.py`:

```python
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.mcp_extensions.service import McpExtensionService, mcp_extension_service

router = APIRouter(prefix="/api/mcp/extensions", tags=["mcp-extensions"])


class ThreadSettingsRequest(BaseModel):
    enabled_connectors: list[str] = []
    enabled_tools: dict[str, list[str]] = {}
    disabled_tools: dict[str, list[str]] = {}


def _service() -> McpExtensionService:
    return mcp_extension_service()


@router.get("/connectors")
def list_connectors() -> dict[str, Any]:
    return {"items": _service().list_connectors()}


@router.get("/connectors/{connector_id}/capabilities")
def connector_capabilities(connector_id: str) -> dict[str, Any]:
    try:
        return _service().capabilities(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Connector not found.") from exc


@router.get("/threads/{thread_id}")
def get_thread_settings(thread_id: str) -> dict[str, Any]:
    settings = _service().thread_settings(thread_id)
    return {
        "thread_id": settings.thread_id,
        "enabled_connectors": settings.enabled_connectors,
        "enabled_tools": settings.enabled_tools,
        "disabled_tools": settings.disabled_tools,
        "updated_at": settings.updated_at,
    }


@router.put("/threads/{thread_id}")
def put_thread_settings(thread_id: str, request: ThreadSettingsRequest) -> dict[str, Any]:
    settings = _service().save_thread_settings(
        thread_id=thread_id,
        enabled_connectors=request.enabled_connectors,
        enabled_tools=request.enabled_tools,
        disabled_tools=request.disabled_tools,
    )
    return {
        "thread_id": settings.thread_id,
        "enabled_connectors": settings.enabled_connectors,
        "enabled_tools": settings.enabled_tools,
        "disabled_tools": settings.disabled_tools,
        "updated_at": settings.updated_at,
    }
```

Modify `backend/app/api/app.py`:

```python
from app.api.routers import (
    attachments,
    health,
    knowledge_admin,
    mcp_extensions,
    models,
    thread_capabilities,
    thread_model_selection,
)

app.include_router(mcp_extensions.router)
```

Remove the `mcp_connectors` import and `app.include_router(mcp_connectors.router)`.

- [ ] **Step 6: 运行 API 测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_api.py -q
```

Expected: `3 passed`.

- [ ] **Step 7: 提交**

```powershell
git add backend/app/mcp_extensions/adapters.py backend/app/mcp_extensions/service.py backend/app/integrations/mock_mcp backend/app/api/routers/mcp_extensions.py backend/app/api/app.py backend/tests/test_mcp_extensions_api.py
git commit -m "feat: add mcp extension api"
```

---

### Task 4: LangGraph MCP snapshot、工具过滤与 audit hook

**Files:**
- Modify: `backend/app/agent/state.py`
- Modify: `backend/app/agent/tools/mcp.py`
- Modify: `backend/app/agent/tools/registry.py`
- Modify: `backend/app/agent/tools/hooks.py`
- Modify: `backend/app/agent/graph.py`
- Test: `backend/tests/test_mcp_extensions_runtime.py`

- [ ] **Step 1: 写运行时过滤和审计失败测试**

Create `backend/tests/test_mcp_extensions_runtime.py`:

```python
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from langchain_core.messages import ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.prebuilt.tool_node import ToolCallRequest

from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.mcp import McpToolProvider
from app.agent.tools.registry import describe_tool
from app.mcp_extensions.audit import McpAuditStore


def _tool(name: str, read_only: bool):
    tool = StructuredTool.from_function(
        func=lambda query="": f"result {query}",
        name=name,
        description=f"{name} description",
    )
    tool.metadata = {
        "connector_id": "mock",
        "mcp_tool_name": name,
        "readOnlyHint": read_only,
    }
    return tool


def test_mcp_tool_provider_filters_by_state_enabled_tools(monkeypatch):
    read_tool = _tool("search_catalog", True)
    write_tool = _tool("create_design_item", False)

    async def fake_load_mcp_tools(settings, force_enabled_names=()):
        return [read_tool, write_tool]

    monkeypatch.setattr("app.agent.tools.mcp.load_mcp_tools", fake_load_mcp_tools)
    settings = SimpleNamespace(mcp_servers={"mock": {"enabled": True}}, mcp_config_path=None)
    provider = McpToolProvider(settings)

    tools = asyncio.run(
        provider.tools_for_state(
            {
                "mcp": {
                    "enabled_connectors": ["mock"],
                    "enabled_tools": ["mcp__mock__search_catalog"],
                    "catalog_revision": "rev",
                }
            }
        )
    )

    assert [tool.name for tool in tools] == ["mcp__mock__search_catalog"]


def test_describe_tool_uses_mcp_descriptor_metadata():
    tool = _tool("create_design_item", False)
    tool.metadata = {
        **tool.metadata,
        "connector_id": "mock",
        "mcp_tool_name": "create_design_item",
        "risk_level": "high",
        "requires_confirmation": True,
        "display": {"title": "创建 Mock 设计对象"},
    }
    tool.name = "mcp__mock__create_design_item"

    descriptor = describe_tool(tool)

    assert descriptor.source == "mcp"
    assert descriptor.group == "mock"
    assert descriptor.risk_level == "high"
    assert descriptor.requires_confirmation is True


def test_tool_hook_registry_records_mcp_audit(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")
    registry = ToolHookRegistry(
        descriptors_by_name={
            "mcp__mock__search_catalog": describe_tool(
                _tool("mcp__mock__search_catalog", True)
            )
        },
        mcp_audit_store=store,
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content='{"status": "ok"}',
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    request = ToolCallRequest(
        tool_call={
            "name": "mcp__mock__search_catalog",
            "args": {"query": "beam"},
            "id": "call-audit-1",
        },
        tool=_tool("mcp__mock__search_catalog", True),
        state={"mcp": {"enabled_connectors": ["mock"], "enabled_tools": []}},
        runtime=SimpleNamespace(
            config={
                "configurable": {"thread_id": "thread-1"},
                "metadata": {"run_id": "run-1"},
            },
            context={},
            store=None,
        ),
    )

    result = asyncio.run(registry.awrap_tool_call(request, execute))

    rows = store.query(thread_id="thread-1")
    assert result.content == '{"status": "ok"}'
    assert rows[0]["status"] == "finished"
    assert rows[0]["connector_id"] == "mock"
    assert rows[0]["tool_name"] == "mcp__mock__search_catalog"
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_runtime.py -q
```

Expected: fails because provider and hook do not support new snapshot/audit.

- [ ] **Step 3: 修改 AgentState**

Modify `backend/app/agent/state.py` and add:

```python
    mcp: dict
```

Keep `mcp_enabled_servers: list[str]` temporarily so old checkpoints can still load.

- [ ] **Step 4: 修改 MCP tool canonical metadata 和过滤**

Modify `backend/app/agent/tools/mcp.py`:

```python
def _state_mcp_snapshot(state: dict[str, Any] | None) -> dict[str, Any]:
    raw = (state or {}).get("mcp")
    if isinstance(raw, dict):
        return raw
    legacy_servers = (state or {}).get(MCP_ENABLED_SERVERS_STATE_KEY) or []
    return {
        "enabled_connectors": [str(name) for name in legacy_servers],
        "enabled_tools": [],
        "catalog_revision": "legacy",
    }


def connected_mcp_server_names(
    settings: AppSettings,
    state: dict[str, Any] | None,
) -> list[str]:
    snapshot = _state_mcp_snapshot(state)
    requested = snapshot.get("enabled_connectors") or []
    configured_by_lower = {name.lower(): name for name in settings.mcp_servers}
    connected: list[str] = []
    for name in requested:
        resolved = configured_by_lower.get(str(name).lower())
        if resolved and resolved not in connected:
            connected.append(resolved)
    return connected
```

In `canonicalize_mcp_tool`, add:

```python
    metadata["connector_id"] = server_name
    metadata["canonical_name"] = canonical_name
```

In `McpToolProvider.tools_for_state`, after loading tools:

```python
        snapshot = _state_mcp_snapshot(state)
        enabled_tools = {
            str(name)
            for name in snapshot.get("enabled_tools") or []
            if str(name).strip()
        }
        tools = list(self._cache[server_names])
        if enabled_tools:
            tools = [tool for tool in tools if getattr(tool, "name", "") in enabled_tools]
        return tools
```

- [ ] **Step 5: 修改 ToolDescriptor 推断**

Modify `_mcp_server_name` and `describe_tool` in `backend/app/agent/tools/registry.py` so MCP tools read `connector_id`, `risk_level`, and `requires_confirmation`:

```python
def _mcp_server_name(tool: Any) -> str | None:
    metadata = _tool_metadata(tool)
    server = metadata.get("connector_id") or metadata.get("mcp_server") or metadata.get("server")
    if isinstance(server, str) and server.strip():
        return server.strip()
    parsed = parse_mcp_tool_name(str(getattr(tool, "name", "") or ""))
    if parsed is not None:
        return parsed[0]
    return None
```

In the MCP branch of `describe_tool`, before returning:

```python
        metadata_risk = str(metadata.get("risk_level") or "").strip().lower()
        inferred_risk: ToolRiskLevel = (
            "read"
            if metadata_risk == "read" or _mcp_read_only(tool)
            else "high"
        )
        metadata_confirmation = _metadata_bool(
            metadata,
            "requires_confirmation",
            "requiresConfirmation",
        )
```

Set `requires_confirmation` to:

```python
            requires_confirmation=(
                (inferred_risk == "high")
                if metadata_confirmation is None and requires_confirmation is None
                else (
                    metadata_confirmation
                    if requires_confirmation is None
                    else requires_confirmation
                )
            ),
```

- [ ] **Step 6: 增加 ToolHookRegistry audit 注入**

Modify `backend/app/agent/tools/hooks.py` constructor:

```python
    def __init__(
        self,
        descriptors_by_name: Mapping[str, Any] | None = None,
        background_task_manager: Any | None = None,
        mcp_audit_store: Any | None = None,
    ) -> None:
        self._descriptors_by_name = dict(descriptors_by_name or {})
        self._background_task_manager = background_task_manager
        self._mcp_audit_store = mcp_audit_store
```

Add helper methods:

```python
    def _audit_context_ids(self, context: ToolHookContext) -> tuple[str | None, str | None]:
        configurable = context.config.get("configurable") or {}
        metadata = context.config.get("metadata") or {}
        thread_id = configurable.get("thread_id") or metadata.get("thread_id")
        run_id = metadata.get("run_id") or configurable.get("run_id") or context.config.get("run_id")
        return (
            str(thread_id) if thread_id is not None else None,
            str(run_id) if run_id is not None else None,
        )

    def _is_mcp_context(self, context: ToolHookContext) -> bool:
        return context.source == "mcp" or context.tool_name.startswith("mcp__")
```

In `awrap_tool_call`, before pre hooks:

```python
        audit_started_at = None
        if self._mcp_audit_store is not None and self._is_mcp_context(context):
            import time

            audit_started_at = time.perf_counter()
            thread_id, run_id = self._audit_context_ids(context)
            self._mcp_audit_store.record_started(
                thread_id=thread_id,
                run_id=run_id,
                call_id=context.tool_call_id or context.tool_name,
                connector_id=context.group or "",
                tool_name=context.tool_name,
                args=context.args,
            )
```

In `execute_with_post_hooks`, wrap execute:

```python
            try:
                output = await self._maybe_await(execute(request))
            except Exception as exc:
                if self._mcp_audit_store is not None and audit_started_at is not None:
                    import time

                    self._mcp_audit_store.record_error(
                        call_id=context.tool_call_id or context.tool_name,
                        error=str(exc),
                        duration_ms=int((time.perf_counter() - audit_started_at) * 1000),
                    )
                raise
            if self._mcp_audit_store is not None and audit_started_at is not None:
                import time

                self._mcp_audit_store.record_finished(
                    call_id=context.tool_call_id or context.tool_name,
                    output=getattr(output, "content", output),
                    duration_ms=int((time.perf_counter() - audit_started_at) * 1000),
                )
```

- [ ] **Step 7: 在 graph hook registry 注入 audit store**

Modify `backend/app/agent/graph.py`:

```python
from app.mcp_extensions.audit import McpAuditStore
```

In `build_runtime_tool_hook_registry`:

```python
    hooks = ToolHookRegistry(
        tool_registry.descriptors_by_name(),
        background_task_manager=background_task_manager,
        mcp_audit_store=McpAuditStore(settings.admin_db_path.with_name("opendesign-mcp-audit.sqlite")),
    )
```

- [ ] **Step 8: 运行后端 runtime 测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_runtime.py backend/tests/test_tool_registry.py backend/tests/test_tool_hooks.py -q
```

Expected: all selected tests pass.

- [ ] **Step 9: 提交**

```powershell
git add backend/app/agent/state.py backend/app/agent/tools/mcp.py backend/app/agent/tools/registry.py backend/app/agent/tools/hooks.py backend/app/agent/graph.py backend/tests/test_mcp_extensions_runtime.py
git commit -m "feat: select mcp tools from thread snapshot"
```

---

### Task 5: 前端 MCP Extension API types 与 Connectors 页面升级

**Files:**
- Create: `src/features/connectors/types.ts`
- Modify: `src/features/connectors/api.ts`
- Modify: `src/features/connectors/pages/ConnectorsPage.tsx`
- Test: `src/test/connectors-ui.test.tsx`

- [ ] **Step 1: 改写 Connectors UI 失败测试到新 API**

Modify `src/test/connectors-ui.test.tsx` so `mockConnectorFetch` uses `/api/mcp/extensions`:

```ts
import type { McpConnector, McpCapabilityCatalog } from "../features/connectors/types";

const mockConnector: McpConnector = {
  connector_id: "mock",
  display_name: "Mock MCP",
  vendor: "OpenDesign",
  runtime_type: "local",
  transport: "http",
  auth_modes: ["none"],
  display: { icon: "flask", category: "testing", description: "Stable test connector" },
  status: {
    connector_id: "mock",
    ready: true,
    running: true,
    auth_required: false,
    status: "running",
  },
  capability_counts: { tools: 3, resources: 1, prompts: 1 },
  custom_server_supported: false,
};

const mockCatalog: McpCapabilityCatalog = {
  tools: [
    {
      type: "tool",
      connector_id: "mock",
      name: "search_catalog",
      canonical_name: "mcp__mock__search_catalog",
      description: "Search the mock design catalog.",
      input_schema: { type: "object" },
      risk_level: "read",
      requires_confirmation: false,
      enabled_by_default: true,
      display: { title: "搜索 Mock 目录", renderer_key: "mock.search_catalog" },
    },
  ],
  resources: [{ connector_id: "mock", name: "mock://catalog", description: "Mock catalog" }],
  prompts: [{ connector_id: "mock", name: "mock_design_brief", description: "Brief" }],
};

function mockConnectorFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/api/mcp/extensions/connectors") && method === "GET") {
      return jsonResponse({ items: [mockConnector] });
    }
    if (url.endsWith("/api/mcp/extensions/connectors/mock/capabilities") && method === "GET") {
      return jsonResponse(mockCatalog);
    }
    throw new Error(`Unexpected request: ${method} ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
```

Update assertions:

```ts
expect(await screen.findByRole("heading", { name: "Mock MCP" })).toBeInTheDocument();
expect(screen.getByText("tools 3")).toBeInTheDocument();
expect(screen.getByText("resources 1")).toBeInTheDocument();
expect(screen.getByText("prompts 1")).toBeInTheDocument();
fireEvent.click(screen.getByRole("button", { name: "查看能力目录" }));
expect(await screen.findByText("搜索 Mock 目录")).toBeInTheDocument();
expect(screen.getByText("mock://catalog")).toBeInTheDocument();
expect(screen.queryByText(/自定义 MCP URL/)).toBeNull();
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
npm test -- --run src/test/connectors-ui.test.tsx
```

Expected: fails because frontend still calls old API.

- [ ] **Step 3: 新增前端类型**

Create `src/features/connectors/types.ts`:

```ts
export type McpConnectorStatus = {
  connector_id: string;
  ready: boolean;
  running: boolean;
  auth_required: boolean;
  status: string;
};

export type McpCapabilityDescriptor = {
  type: "tool" | "resource" | "prompt";
  connector_id: string;
  name: string;
  canonical_name: string;
  description?: string;
  input_schema?: Record<string, unknown>;
  risk_level?: "read" | "high" | string;
  requires_confirmation?: boolean;
  enabled_by_default?: boolean;
  display?: {
    title?: string;
    icon?: string;
    renderer_key?: string;
    summary_fields?: string[];
    category?: string;
  };
};

export type McpCatalogEntry = {
  connector_id: string;
  name: string;
  description?: string;
};

export type McpCapabilityCatalog = {
  tools: McpCapabilityDescriptor[];
  resources: McpCatalogEntry[];
  prompts: McpCatalogEntry[];
};

export type McpConnector = {
  connector_id: string;
  display_name: string;
  vendor: string;
  runtime_type: "local" | "remote" | string;
  transport: string;
  auth_modes: string[];
  display: Record<string, unknown>;
  status: McpConnectorStatus;
  capability_counts: { tools: number; resources: number; prompts: number };
  custom_server_supported: boolean;
};

export type ThreadMcpSettings = {
  thread_id: string;
  enabled_connectors: string[];
  enabled_tools: Record<string, string[]>;
  disabled_tools: Record<string, string[]>;
  updated_at: string;
};
```

- [ ] **Step 4: 替换 connectors API client**

Modify `src/features/connectors/api.ts`:

```ts
import type {
  McpCapabilityCatalog,
  McpConnector,
  ThreadMcpSettings,
} from "./types";

const MCP_API_URL =
  (import.meta.env.VITE_OPENDESIGN_ADMIN_API_URL as string | undefined)?.replace(/\/$/, "") ||
  (import.meta.env.VITE_LANGGRAPH_API_URL as string | undefined)?.replace(/\/$/, "") ||
  "http://127.0.0.1:2024";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${MCP_API_URL}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(body || `MCP extension API request failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export async function fetchMcpConnectors(): Promise<McpConnector[]> {
  const data = await requestJson<{ items: McpConnector[] }>("/api/mcp/extensions/connectors");
  return data.items;
}

export async function fetchMcpCapabilities(id: string): Promise<McpCapabilityCatalog> {
  return requestJson<McpCapabilityCatalog>(
    `/api/mcp/extensions/connectors/${encodeURIComponent(id)}/capabilities`,
  );
}

export async function fetchThreadMcpSettings(threadId: string): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/mcp/extensions/threads/${encodeURIComponent(threadId)}`,
  );
}

export async function saveThreadMcpSettings(
  threadId: string,
  settings: Pick<ThreadMcpSettings, "enabled_connectors" | "enabled_tools" | "disabled_tools">,
): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/mcp/extensions/threads/${encodeURIComponent(threadId)}`,
    { method: "PUT", body: JSON.stringify(settings) },
  );
}
```

- [ ] **Step 5: 升级 ConnectorsPage**

Modify `src/features/connectors/pages/ConnectorsPage.tsx` to use:

```ts
import {
  fetchMcpCapabilities,
  fetchMcpConnectors,
} from "../api";
import type { McpCapabilityCatalog, McpConnector } from "../types";
```

Replace old connector status labels with:

```ts
function connectorId(connector: McpConnector): string {
  return connector.connector_id;
}

function connectorSummary(connector: McpConnector): string {
  if (connector.status.running) {
    return "MCP connector 已就绪，可以发现能力目录";
  }
  if (connector.status.auth_required) {
    return "需要先完成认证配置";
  }
  return connector.status.status || "等待连接器就绪";
}
```

Add capability loading:

```ts
const [catalogs, setCatalogs] = useState<Record<string, McpCapabilityCatalog>>({});

async function loadCapabilities(connectorId: string): Promise<void> {
  setBusyAction(`${connectorId}:capabilities`);
  setError("");
  try {
    const catalog = await fetchMcpCapabilities(connectorId);
    setCatalogs((current) => ({ ...current, [connectorId]: catalog }));
  } catch (nextError) {
    setError(nextError instanceof Error ? nextError.message : "能力目录加载失败");
  } finally {
    setBusyAction("");
  }
}
```

Render counts as visible text:

```tsx
<div className="connector-status-strip">
  <div className="status-badge is-ready">tools {connector.capability_counts.tools}</div>
  <div className="status-badge is-muted">resources {connector.capability_counts.resources}</div>
  <div className="status-badge is-muted">prompts {connector.capability_counts.prompts}</div>
</div>
```

Render catalog:

```tsx
<button
  type="button"
  className="connector-secondary-button"
  onClick={() => void loadCapabilities(connector.connector_id)}
>
  <Search size={14} />
  <span>查看能力目录</span>
</button>
```

For loaded catalog:

```tsx
{catalogs[connector.connector_id]?.tools.map((tool) => (
  <div key={tool.canonical_name}>
    <strong>{tool.display?.title || tool.name}</strong>
    <span>{tool.risk_level === "read" ? "只读" : "高风险"}</span>
  </div>
))}
{catalogs[connector.connector_id]?.resources.map((resource) => (
  <div key={resource.name}>{resource.name}</div>
))}
{catalogs[connector.connector_id]?.prompts.map((prompt) => (
  <div key={prompt.name}>{prompt.name}</div>
))}
```

- [ ] **Step 6: 运行前端连接器测试**

Run:

```powershell
npm test -- --run src/test/connectors-ui.test.tsx
```

Expected: test file passes.

- [ ] **Step 7: 提交**

```powershell
git add src/features/connectors src/test/connectors-ui.test.tsx
git commit -m "feat: upgrade connectors page to mcp extensions"
```

---

### Task 6: Chat MCP dialog 与 submit snapshot

**Files:**
- Create: `src/features/chat/components/McpThreadDialog.tsx`
- Modify: `src/features/chat/types.ts`
- Modify: `src/features/chat/ChatLayout.tsx`
- Modify: `src/features/chat/components/Composer.tsx` or `src/features/chat/components/ChatShell.tsx`
- Test: `src/test/chat-mcp-dialog.test.tsx`

- [ ] **Step 1: 写 dialog 失败测试**

Create `src/test/chat-mcp-dialog.test.tsx`:

```tsx
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChatLayout } from "../components/ChatLayout";
import { jsonResponse, mockAdminFetch, streamMocks } from "./chat-harness";

function mockMcpFetch() {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/api/mcp/extensions/connectors") && method === "GET") {
      return jsonResponse({
        items: [
          {
            connector_id: "mock",
            display_name: "Mock MCP",
            vendor: "OpenDesign",
            runtime_type: "local",
            transport: "http",
            auth_modes: ["none"],
            display: {},
            status: { connector_id: "mock", ready: true, running: true, auth_required: false, status: "running" },
            capability_counts: { tools: 2, resources: 1, prompts: 1 },
            custom_server_supported: false,
          },
        ],
      });
    }
    if (url.endsWith("/api/mcp/extensions/connectors/mock/capabilities") && method === "GET") {
      return jsonResponse({
        tools: [
          {
            type: "tool",
            connector_id: "mock",
            name: "search_catalog",
            canonical_name: "mcp__mock__search_catalog",
            risk_level: "read",
            requires_confirmation: false,
            enabled_by_default: true,
            display: { title: "搜索 Mock 目录" },
          },
          {
            type: "tool",
            connector_id: "mock",
            name: "create_design_item",
            canonical_name: "mcp__mock__create_design_item",
            risk_level: "high",
            requires_confirmation: true,
            enabled_by_default: false,
            display: { title: "创建 Mock 设计对象" },
          },
        ],
        resources: [{ connector_id: "mock", name: "mock://catalog" }],
        prompts: [{ connector_id: "mock", name: "mock_design_brief" }],
      });
    }
    if (url.includes("/api/mcp/extensions/threads/") && method === "GET") {
      return jsonResponse({
        thread_id: "thread-1",
        enabled_connectors: [],
        enabled_tools: {},
        disabled_tools: {},
        updated_at: "",
      });
    }
    if (url.includes("/api/mcp/extensions/threads/") && method === "PUT") {
      return jsonResponse({
        thread_id: "thread-1",
        enabled_connectors: ["mock"],
        enabled_tools: { mock: ["mcp__mock__search_catalog"] },
        disabled_tools: { mock: ["mcp__mock__create_design_item"] },
        updated_at: "now",
      });
    }
    return mockAdminFetch().mock.results[0]?.value ?? jsonResponse({});
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Chat MCP dialog", () => {
  beforeEach(() => {
    streamMocks.stream.threadId = "thread-1";
    mockMcpFetch();
  });

  it("saves connector and tool settings for the current thread", async () => {
    const fetchMock = mockMcpFetch();
    render(<ChatLayout />);

    fireEvent.click(await screen.findByRole("button", { name: "连接器" }));
    const dialog = await screen.findByRole("dialog", { name: "当前会话连接器" });
    fireEvent.click(within(dialog).getByRole("checkbox", { name: /Mock MCP/ }));
    fireEvent.click(await within(dialog).findByRole("checkbox", { name: /搜索 Mock 目录/ }));
    fireEvent.click(within(dialog).getByRole("button", { name: "保存" }));

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        "http://127.0.0.1:2024/api/mcp/extensions/threads/thread-1",
        expect.objectContaining({
          method: "PUT",
          body: JSON.stringify({
            enabled_connectors: ["mock"],
            enabled_tools: { mock: ["mcp__mock__search_catalog"] },
            disabled_tools: { mock: ["mcp__mock__create_design_item"] },
          }),
        }),
      );
    });
  });
});
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
npm test -- --run src/test/chat-mcp-dialog.test.tsx
```

Expected: fails because dialog does not exist.

- [ ] **Step 3: 扩展前端 AgentState 类型**

Modify `src/features/chat/types.ts`:

```ts
export type AgentStateMcpSnapshot = {
  enabled_connectors: string[];
  enabled_tools: string[];
  catalog_revision: string;
};

export type AgentState = {
  messages?: unknown[];
  mcp?: AgentStateMcpSnapshot;
  mcp_enabled_servers?: string[];
};
```

Merge with existing `AgentState` fields instead of replacing unrelated fields.

- [ ] **Step 4: 新增 McpThreadDialog**

Create `src/features/chat/components/McpThreadDialog.tsx`:

```tsx
import { useEffect, useMemo, useState } from "react";
import { PlugZap, X } from "lucide-react";

import {
  fetchMcpCapabilities,
  fetchMcpConnectors,
  fetchThreadMcpSettings,
  saveThreadMcpSettings,
} from "../../connectors/api";
import type {
  McpCapabilityCatalog,
  McpConnector,
  ThreadMcpSettings,
} from "../../connectors/types";

type Props = {
  threadId: string | null;
  onSaved: (settings: ThreadMcpSettings) => void;
};

export function McpThreadDialog({ threadId, onSaved }: Props) {
  const [open, setOpen] = useState(false);
  const [connectors, setConnectors] = useState<McpConnector[]>([]);
  const [catalogs, setCatalogs] = useState<Record<string, McpCapabilityCatalog>>({});
  const [settings, setSettings] = useState<ThreadMcpSettings>({
    thread_id: threadId ?? "",
    enabled_connectors: [],
    enabled_tools: {},
    disabled_tools: {},
    updated_at: "",
  });
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) {
      return;
    }
    void fetchMcpConnectors().then(setConnectors).catch((nextError) => {
      setError(nextError instanceof Error ? nextError.message : "连接器加载失败");
    });
    if (threadId) {
      void fetchThreadMcpSettings(threadId).then(setSettings).catch(() => undefined);
    }
  }, [open, threadId]);

  async function loadCatalog(connectorId: string): Promise<McpCapabilityCatalog> {
    if (catalogs[connectorId]) {
      return catalogs[connectorId];
    }
    const catalog = await fetchMcpCapabilities(connectorId);
    setCatalogs((current) => ({ ...current, [connectorId]: catalog }));
    return catalog;
  }

  async function toggleConnector(connectorId: string): Promise<void> {
    const enabled = settings.enabled_connectors.includes(connectorId);
    const catalog = await loadCatalog(connectorId);
    setSettings((current) => {
      const enabledConnectors = enabled
        ? current.enabled_connectors.filter((id) => id !== connectorId)
        : [...current.enabled_connectors, connectorId];
      const defaultTools = catalog.tools
        .filter((tool) => tool.enabled_by_default)
        .map((tool) => tool.canonical_name);
      return {
        ...current,
        enabled_connectors: enabledConnectors,
        enabled_tools: {
          ...current.enabled_tools,
          [connectorId]: enabled ? [] : defaultTools,
        },
        disabled_tools: {
          ...current.disabled_tools,
          [connectorId]: enabled
            ? []
            : catalog.tools
                .filter((tool) => !defaultTools.includes(tool.canonical_name))
                .map((tool) => tool.canonical_name),
        },
      };
    });
  }

  function toggleTool(connectorId: string, canonicalName: string): void {
    setSettings((current) => {
      const enabled = new Set(current.enabled_tools[connectorId] ?? []);
      const disabled = new Set(current.disabled_tools[connectorId] ?? []);
      if (enabled.has(canonicalName)) {
        enabled.delete(canonicalName);
        disabled.add(canonicalName);
      } else {
        enabled.add(canonicalName);
        disabled.delete(canonicalName);
      }
      return {
        ...current,
        enabled_tools: { ...current.enabled_tools, [connectorId]: [...enabled] },
        disabled_tools: { ...current.disabled_tools, [connectorId]: [...disabled] },
      };
    });
  }

  async function save(): Promise<void> {
    if (!threadId) {
      setError("需要先创建会话。");
      return;
    }
    const saved = await saveThreadMcpSettings(threadId, {
      enabled_connectors: settings.enabled_connectors,
      enabled_tools: settings.enabled_tools,
      disabled_tools: settings.disabled_tools,
    });
    onSaved(saved);
    setOpen(false);
  }

  const enabledCount = useMemo(
    () => Object.values(settings.enabled_tools).reduce((total, items) => total + items.length, 0),
    [settings.enabled_tools],
  );

  return (
    <>
      <button type="button" className="composer-icon-button" onClick={() => setOpen(true)}>
        <PlugZap size={16} />
        <span>连接器</span>
      </button>
      {open ? (
        <div role="dialog" aria-label="当前会话连接器" className="mcp-thread-dialog">
          <header>
            <strong>当前会话连接器</strong>
            <span>{enabledCount} 个工具已启用</span>
            <button type="button" aria-label="关闭" onClick={() => setOpen(false)}>
              <X size={16} />
            </button>
          </header>
          {error ? <div className="admin-error">{error}</div> : null}
          <div>
            {connectors.map((connector) => {
              const connectorId = connector.connector_id;
              const catalog = catalogs[connectorId];
              const isEnabled = settings.enabled_connectors.includes(connectorId);
              return (
                <section key={connectorId}>
                  <label>
                    <input
                      type="checkbox"
                      checked={isEnabled}
                      onChange={() => void toggleConnector(connectorId)}
                    />
                    {connector.display_name}
                  </label>
                  <span>{`tools ${connector.capability_counts.tools}`}</span>
                  <span>{`resources ${connector.capability_counts.resources}`}</span>
                  <span>{`prompts ${connector.capability_counts.prompts}`}</span>
                  {isEnabled && catalog
                    ? catalog.tools.map((tool) => (
                        <label key={tool.canonical_name}>
                          <input
                            type="checkbox"
                            checked={(settings.enabled_tools[connectorId] ?? []).includes(
                              tool.canonical_name,
                            )}
                            onChange={() => toggleTool(connectorId, tool.canonical_name)}
                          />
                          {tool.display?.title || tool.name}
                        </label>
                      ))
                    : null}
                </section>
              );
            })}
          </div>
          <footer>
            <button type="button" onClick={() => void save()}>
              保存
            </button>
          </footer>
        </div>
      ) : null}
    </>
  );
}
```

- [ ] **Step 5: 在 ChatLayout 中接入 settings 和 submit snapshot**

Modify `src/features/chat/ChatLayout.tsx`:

```ts
import { fetchThreadMcpSettings, type ThreadMcpSettings } from "../connectors/api";
import { McpThreadDialog } from "./components/McpThreadDialog";
```

Add state:

```ts
const [threadMcpSettings, setThreadMcpSettings] = useState<ThreadMcpSettings | null>(null);
```

Load on active thread:

```ts
useEffect(() => {
  if (!activeThreadId) {
    setThreadMcpSettings(null);
    return;
  }
  let cancelled = false;
  void fetchThreadMcpSettings(activeThreadId)
    .then((settings) => {
      if (!cancelled) {
        setThreadMcpSettings(settings);
      }
    })
    .catch(() => {
      if (!cancelled) {
        setThreadMcpSettings(null);
      }
    });
  return () => {
    cancelled = true;
  };
}, [activeThreadId]);
```

Add snapshot to submit values:

```ts
mcp: threadMcpSettings
  ? {
      enabled_connectors: threadMcpSettings.enabled_connectors,
      enabled_tools: Object.values(threadMcpSettings.enabled_tools).flat(),
      catalog_revision: threadMcpSettings.updated_at || "local",
    }
  : { enabled_connectors: [], enabled_tools: [], catalog_revision: "empty" },
```

Render the dialog in the composer or shell actions:

```tsx
<McpThreadDialog
  threadId={activeThreadId}
  onSaved={setThreadMcpSettings}
/>
```

- [ ] **Step 6: 运行 dialog 测试**

Run:

```powershell
npm test -- --run src/test/chat-mcp-dialog.test.tsx
```

Expected: test passes.

- [ ] **Step 7: 提交**

```powershell
git add src/features/chat/components/McpThreadDialog.tsx src/features/chat/ChatLayout.tsx src/features/chat/types.ts src/test/chat-mcp-dialog.test.tsx
git commit -m "feat: add thread mcp dialog"
```

---

### Task 7: Tool renderer registry 与 descriptor fallback

**Files:**
- Create: `src/features/chat/tools/registry.ts`
- Create: `src/features/chat/tools/renderers/GenericMcpToolCard.tsx`
- Create: `src/features/chat/tools/renderers/WebSearchToolCard.tsx`
- Create: `src/features/chat/tools/renderers/RfemToolCards.tsx`
- Modify: `src/features/chat/components/ToolTimeline.tsx`
- Test: `src/test/tool-renderer-registry.test.tsx`
- Test: `src/test/tool-timeline.test.tsx`

- [ ] **Step 1: 写 registry 失败测试**

Create `src/test/tool-renderer-registry.test.tsx`:

```tsx
import { describe, expect, it } from "vitest";

import { findToolRenderer } from "../features/chat/tools/registry";
import type { ToolCallSnapshot } from "../features/chat/lib/toolCalls";

const snapshot: ToolCallSnapshot = {
  callId: "call-1",
  name: "mcp__mock__search_catalog",
  input: { query: "beam" },
  output: { status: "ok" },
  status: "finished",
};

describe("tool renderer registry", () => {
  it("matches renderer_key before canonical name and fallback", () => {
    const renderer = findToolRenderer({
      snapshot,
      descriptor: {
        type: "tool",
        connector_id: "mock",
        name: "search_catalog",
        canonical_name: "mcp__mock__search_catalog",
        display: { renderer_key: "mock.search_catalog" },
      },
    });

    expect(renderer.id).toBe("generic-mcp");
  });

  it("falls back to generic mcp renderer for unknown mcp tools", () => {
    const renderer = findToolRenderer({
      snapshot: { ...snapshot, name: "mcp__future__unknown_tool" },
    });

    expect(renderer.id).toBe("generic-mcp");
  });
});
```

- [ ] **Step 2: 运行失败测试**

Run:

```powershell
npm test -- --run src/test/tool-renderer-registry.test.tsx
```

Expected: fails because registry module does not exist.

- [ ] **Step 3: 新增 registry**

Create `src/features/chat/tools/registry.ts`:

```tsx
import type { ReactNode } from "react";

import type { McpCapabilityDescriptor } from "../../connectors/types";
import type { ToolCallSnapshot } from "../lib/toolCalls";
import { parseMcpToolName } from "../lib/toolCalls";
import { GenericMcpToolCard } from "./renderers/GenericMcpToolCard";

export type ToolRendererContext = {
  snapshot: ToolCallSnapshot;
  descriptor?: Partial<McpCapabilityDescriptor>;
};

export type ToolRenderer = {
  id: string;
  matches: (context: ToolRendererContext) => boolean;
  render: (context: ToolRendererContext) => ReactNode;
};

const genericMcpRenderer: ToolRenderer = {
  id: "generic-mcp",
  matches: ({ snapshot }) => parseMcpToolName(snapshot.name) !== null,
  render: (context) => <GenericMcpToolCard {...context} />,
};

const renderers: ToolRenderer[] = [genericMcpRenderer];

export function findToolRenderer(context: ToolRendererContext): ToolRenderer {
  return renderers.find((renderer) => renderer.matches(context)) ?? genericMcpRenderer;
}

export function renderToolWithRegistry(context: ToolRendererContext): ReactNode | null {
  const renderer = findToolRenderer(context);
  return renderer.render(context);
}
```

- [ ] **Step 4: 新增 GenericMcpToolCard**

Create `src/features/chat/tools/renderers/GenericMcpToolCard.tsx`:

```tsx
import { PlugZap } from "lucide-react";

import type { McpCapabilityDescriptor } from "../../../connectors/types";
import type { ToolCallSnapshot } from "../../lib/toolCalls";
import { formatToolValue, parseMcpToolName, truncateText } from "../../lib/toolCalls";

export function GenericMcpToolCard({
  snapshot,
  descriptor,
}: {
  snapshot: ToolCallSnapshot;
  descriptor?: Partial<McpCapabilityDescriptor>;
}) {
  const parts = parseMcpToolName(snapshot.name);
  const title = descriptor?.display?.title || descriptor?.name || parts?.tool || snapshot.name;
  const connector = descriptor?.connector_id || parts?.server || "mcp";
  const result =
    snapshot.error ||
    (typeof snapshot.output === "string"
      ? snapshot.output
      : snapshot.output
        ? formatToolValue(snapshot.output)
        : "");

  return (
    <section
      className="grid gap-2 rounded-md border border-cyan-200/80 bg-cyan-50/60 p-3 text-xs shadow-sm"
      data-testid="generic-mcp-tool-card"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1 font-bold text-cyan-700">
          <PlugZap size={13} />
          {title}
        </span>
        <span className="rounded-full border border-cyan-200 bg-white/80 px-2 py-1 font-semibold text-cyan-800">
          {connector}
        </span>
      </div>
      {descriptor?.risk_level ? (
        <span className="w-fit rounded-full border border-line/70 bg-white/80 px-2 py-1 font-semibold text-slate-600">
          {descriptor.risk_level === "read" ? "只读" : "高风险"}
        </span>
      ) : null}
      {result ? (
        <p className="m-0 rounded-md border border-cyan-200 bg-white/80 px-3 py-2 leading-5 text-slate-700">
          {truncateText(result, 220)}
        </p>
      ) : (
        <p className="m-0 text-cyan-700">MCP 工具正在执行或等待结果。</p>
      )}
    </section>
  );
}
```

Create minimal wrapper files:

```tsx
// src/features/chat/tools/renderers/WebSearchToolCard.tsx
export { GenericMcpToolCard as WebSearchToolCard } from "./GenericMcpToolCard";
```

```tsx
// src/features/chat/tools/renderers/RfemToolCards.tsx
export { GenericMcpToolCard as RfemToolCard } from "./GenericMcpToolCard";
```

- [ ] **Step 5: 接入 ToolTimeline**

Modify `src/features/chat/components/ToolTimeline.tsx`:

```ts
import { renderToolWithRegistry } from "../tools/registry";
```

In `ToolResultSummary`, before old MCP-specific branch:

```ts
  const registryCard = renderToolWithRegistry({ snapshot });
  if (registryCard) {
    return <>{registryCard}</>;
  }
```

Remove the old `McpToolSummary` registration after the new generic card is verified by tests.

- [ ] **Step 6: 更新 tool timeline 测试**

In `src/test/tool-timeline.test.tsx`, change generic MCP expectation:

```ts
const summary = within(conversation).getByTestId("generic-mcp-tool-card");
expect(within(summary).getByText("search_docs")).toBeInTheDocument();
expect(within(summary).getByText("docs")).toBeInTheDocument();
expect(within(summary).getByText(/Found 3 docs/)).toBeInTheDocument();
```

- [ ] **Step 7: 运行前端工具渲染测试**

Run:

```powershell
npm test -- --run src/test/tool-renderer-registry.test.tsx src/test/tool-timeline.test.tsx
```

Expected: tests pass.

- [ ] **Step 8: 提交**

```powershell
git add src/features/chat/tools src/features/chat/components/ToolTimeline.tsx src/test/tool-renderer-registry.test.tsx src/test/tool-timeline.test.tsx
git commit -m "feat: add mcp tool renderer registry"
```

---

### Task 8: RFEM/Dlubal 迁移到新 Extension facade

**Files:**
- Modify: `backend/app/mcp_extensions/adapters.py`
- Modify: `backend/app/mcp_extensions/service.py`
- Modify: `backend/app/mcp_connectors/*` only as compatibility internals
- Test: `backend/tests/test_mcp_connectors.py`
- Test: `backend/tests/test_mcp_extensions_api.py`

- [ ] **Step 1: 写 RFEM facade 测试**

Extend `backend/tests/test_mcp_extensions_api.py`:

```python
def test_rfem_extension_connector_uses_new_api_shape():
    client = TestClient(app)

    response = client.get("/api/mcp/extensions/connectors")

    assert response.status_code == 200
    rfem = next(item for item in response.json()["items"] if item["connector_id"] == "rfem")
    assert rfem["display_name"] == "RFEM 6"
    assert rfem["vendor"] == "Dlubal"
    assert rfem["custom_server_supported"] is False
    assert rfem["runtime_type"] == "local"
```

- [ ] **Step 2: 运行失败或确认当前最小 facade 行为**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_api.py::test_rfem_extension_connector_uses_new_api_shape -q
```

Expected: passes if Task 3 facade already exposes rfem, otherwise fails on missing RFEM shape.

- [ ] **Step 3: 包装现有 RFEM lifecycle 和 secrets**

Modify `backend/app/mcp_extensions/adapters.py` `RfemAdapter` to reuse existing service:

```python
from app.mcp_connectors.service import ConnectorService


@dataclass(slots=True)
class RfemAdapter:
    connector_service: ConnectorService = ConnectorService()

    def status(self, manifest: ConnectorManifest) -> dict[str, object]:
        view = self.connector_service.get_connector("rfem")
        return {
            "connector_id": manifest.connector_id,
            "ready": view["status"] in {"enabled", "running"},
            "running": bool(view["running"]),
            "auth_required": not bool(view["secret"]["configured"]),
            "status": view["status"],
            "last_error": view.get("last_error"),
        }

    def discover(self, manifest: ConnectorManifest) -> dict[str, list[dict[str, object]]]:
        return {"tools": [], "resources": [], "prompts": []}
```

Keep tool discovery empty until the real RFEM server is running; the API remains stable.

- [ ] **Step 4: 新 API secret endpoint delegates to SecretStore or RFEM wrapper**

Extend `backend/app/api/routers/mcp_extensions.py`:

```python
class SecretRequest(BaseModel):
    key: str = "api_key"
    value: str


@router.post("/connectors/{connector_id}/secrets")
def save_secret(connector_id: str, request: SecretRequest) -> dict[str, Any]:
    service = _service()
    if connector_id == "rfem":
        from app.mcp_connectors.service import connector_service

        return connector_service().write_secret(
            "rfem",
            key_name="default",
            api_key=request.value,
        )
    return service.secret_store.write_secret(connector_id, request.key, request.value)
```

- [ ] **Step 5: 运行 RFEM 和旧 connector 测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_api.py backend/tests/test_mcp_connectors.py -q
```

Expected: tests pass. Old `/api/mcp/connectors` tests may fail after final removal; at this task keep existing internals usable.

- [ ] **Step 6: 提交**

```powershell
git add backend/app/mcp_extensions/adapters.py backend/app/api/routers/mcp_extensions.py backend/tests/test_mcp_extensions_api.py
git commit -m "feat: expose rfem through mcp extensions"
```

---

### Task 9: 删除旧前端 API 使用并完成旧 API 替换

**Files:**
- Modify: `src/features/connectors/api.ts`
- Modify: `src/features/connectors/pages/ConnectorsPage.tsx`
- Modify: `backend/app/api/app.py`
- Delete or stop importing: `backend/app/api/routers/mcp_connectors.py`
- Test: `src/test/connectors-ui.test.tsx`
- Test: `backend/tests/test_mcp_connectors.py`

- [ ] **Step 1: 搜索旧 API 字符串**

Run:

```powershell
Get-ChildItem -Path src,backend\app,backend\tests -Recurse -File -Include *.ts,*.tsx,*.py | Select-String -Pattern '/api/mcp/connectors','mcp_connectors' -SimpleMatch
```

Expected: only migration notes or deleted old tests reference old route.

- [ ] **Step 2: 更新旧测试到新 API 或删除旧 API 断言**

In `backend/tests/test_mcp_connectors.py`, replace `test_user_mcp_connector_api_lists_rfem_and_writes_secret` with:

```python
def test_mcp_extension_api_lists_rfem_and_writes_secret(
    monkeypatch,
    tmp_path: Path,
):
    import app.integrations.dlubal.rfem_mcp_server.manifest as rfem_manifest_module

    fake_repo_root = tmp_path / "repo"
    package_config_ini = (
        fake_repo_root
        / ".run"
        / "venvs"
        / "rfem-mcp"
        / "Lib"
        / "site-packages"
        / "dlubal"
        / "api"
        / "config.ini"
    )
    monkeypatch.setenv("OPENDESIGN_MCP_CONNECTORS_CONFIG", str(tmp_path / "connectors.json"))
    monkeypatch.setenv("OPENDESIGN_MCP_CONFIG_PATH", str(tmp_path / "mcp.json"))
    monkeypatch.setattr(rfem_manifest_module, "_repo_root", lambda: fake_repo_root)
    client = TestClient(app)

    list_response = client.get("/api/mcp/extensions/connectors")
    secret_response = client.post(
        "/api/mcp/extensions/connectors/rfem/secrets",
        json={"key": "api_key", "value": "REAL-DLUBAL-KEY"},
    )

    assert list_response.status_code == 200
    assert any(item["connector_id"] == "rfem" for item in list_response.json()["items"])
    assert secret_response.status_code == 200
    assert "REAL-DLUBAL-KEY" not in secret_response.text
    assert "REAL-DLUBAL-KEY" in package_config_ini.read_text(encoding="utf-8")
```

- [ ] **Step 3: 移除旧 router 挂载**

Ensure `backend/app/api/app.py` imports and includes only `mcp_extensions`, not `mcp_connectors`.

- [ ] **Step 4: 运行旧 API 清理测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_connectors.py backend/tests/test_mcp_extensions_api.py -q
npm test -- --run src/test/connectors-ui.test.tsx src/test/chat-mcp-dialog.test.tsx
```

Expected: selected backend and frontend tests pass.

- [ ] **Step 5: 提交**

```powershell
git add backend/app/api/app.py backend/tests/test_mcp_connectors.py src/features/connectors src/test/connectors-ui.test.tsx
git commit -m "refactor: replace legacy mcp connector api"
```

---

### Task 10: 端到端验证、文档索引与最终清理

**Files:**
- Modify: `src/features/chat/README.md`
- Modify: `src/features/admin/README.md` only if it references old MCP route
- Modify: `docs/superpowers/specs/2026-06-09-mcp-extension-harness-design.md` only for implementation-discovered naming corrections
- Test: existing backend and frontend suites

- [ ] **Step 1: 更新 chat README MCP 说明**

Add to `src/features/chat/README.md`:

```md
### MCP Extension Harness

The chat surface uses the MCP Extension API for thread-scoped connector and tool selection.
`ChatLayout.tsx` loads thread MCP settings from `/api/mcp/extensions/threads/{thread_id}`,
passes the `mcp` snapshot in `useStream.submit`, and renders MCP tool calls through the tool
renderer registry under `src/features/chat/tools`.
```

- [ ] **Step 2: 运行后端 MCP 相关测试**

Run:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_extensions_manifest.py backend/tests/test_mcp_extensions_audit.py backend/tests/test_mcp_extensions_api.py backend/tests/test_mcp_extensions_runtime.py backend/tests/test_mcp_connectors.py backend/tests/test_tool_registry.py backend/tests/test_tool_hooks.py -q
```

Expected: all selected tests pass.

- [ ] **Step 3: 运行前端 MCP 相关测试**

Run:

```powershell
npm test -- --run src/test/connectors-ui.test.tsx src/test/chat-mcp-dialog.test.tsx src/test/tool-renderer-registry.test.tsx src/test/tool-timeline.test.tsx
```

Expected: all selected tests pass.

- [ ] **Step 4: 运行全量静态构建验证**

Run:

```powershell
npm run build
```

Expected: TypeScript and Vite build pass.

- [ ] **Step 5: 检查旧路由残留**

Run:

```powershell
Get-ChildItem -Path src,backend\app,backend\tests -Recurse -File -Include *.ts,*.tsx,*.py,*.md | Select-String -Pattern '/api/mcp/connectors' -SimpleMatch
```

Expected: no active code references old `/api/mcp/connectors` route.

- [ ] **Step 6: 提交最终清理**

```powershell
git add src/features/chat/README.md docs/superpowers/specs/2026-06-09-mcp-extension-harness-design.md
git commit -m "docs: document mcp extension harness usage"
```

---

## 执行顺序与检查点

1. Task 1-3 完成后，Mock connector 的后端 catalog、capabilities、thread settings API 应可用。
2. Task 4 完成后，LangGraph 应只向模型和 ToolNode 暴露 thread snapshot 中启用的 MCP tools，并记录 MCP audit。
3. Task 5-7 完成后，前端 Connectors 页面、Chat MCP dialog、tool renderer registry 应可用。
4. Task 8-9 完成后，RFEM/Dlubal 通过新 Extension facade 暴露，旧 API 调用路径被替换。
5. Task 10 完成后，执行最终验证并准备代码评审。

## 自审

- Spec 覆盖：计划覆盖 manifest/adapter、tools/resources/prompts catalog、thread settings、SecretStore、audit、LangGraph snapshot、Connectors 页面、Chat MCP dialog、renderer registry、Mock + RFEM 样板、旧 API 替换。
- 范围控制：MVP 不实现用户自定义 MCP URL、不实现 OAuth、不让 resources/prompts 进入模型调用、不实现右侧常驻面板。
- 类型一致性：后端统一使用 `connector_id`、`canonical_name`、`enabled_tools`；前端类型与 API response 保持同名字段；LangGraph state 使用 `mcp.enabled_connectors`、`mcp.enabled_tools`、`mcp.catalog_revision`。
