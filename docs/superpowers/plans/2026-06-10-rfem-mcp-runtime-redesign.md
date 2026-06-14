# RFEM MCP Runtime 重构 Implementation Plan

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用新的 `backend/app/mcp_runtime` 直接替换旧 `mcp_connectors` / `mcp_extensions`，并把 RFEM MCP server 重构为第一个标准 local HTTP software connector。

**Architecture:** `mcp_runtime` 负责 manifest、profile、thread settings、secrets、process lifecycle、discovery、catalog、logs、audit 和 LangGraph 动态工具接入；RFEM MCP server 只负责通过 FastMCP 暴露标准 tools/resources/prompts。旧 connector/extension 模块不保留兼容层，API 改为 `/api/mcp/connectors` 与 `/api/threads/{thread_id}/mcp`。

**Tech Stack:** Python 3.11, FastAPI, SQLite, PyYAML, FastMCP 3.x, langchain-mcp-adapters 0.2.x, LangGraph 1.2.x, LangChain Core tools/messages, React/Vite/Vitest, `@langchain/react`.

---

## File Structure

Create:

- `backend/app/mcp_runtime/__init__.py`: MCP runtime package marker.
- `backend/app/mcp_runtime/models.py`: dataclasses and typed literals for connector manifests, runtime configs, capability descriptors, statuses, settings, logs, discovery, and audit rows.
- `backend/app/mcp_runtime/manifest.py`: YAML manifest loading, validation, safe canonical names, and descriptor merge helpers.
- `backend/app/mcp_runtime/manifests/rfem.yaml`: RFEM connector product manifest, profiles, skill injection levels, and tool overrides.
- `backend/app/mcp_runtime/profiles.py`: profile include resolution and final enabled tool calculation.
- `backend/app/mcp_runtime/thread_settings.py`: SQLite-backed thread MCP settings store.
- `backend/app/mcp_runtime/secrets.py`: file-backed runtime secret store.
- `backend/app/mcp_runtime/logs.py`: connector log path management, append/tail helpers, and size rotation.
- `backend/app/mcp_runtime/audit.py`: SQLite-backed MCP audit store.
- `backend/app/mcp_runtime/process.py`: local connector process manager with stdout/stderr log files.
- `backend/app/mcp_runtime/discovery.py`: MCP discovery using `langchain_mcp_adapters` / MCP client sessions and descriptor normalization.
- `backend/app/mcp_runtime/adapters/__init__.py`: adapter package marker.
- `backend/app/mcp_runtime/adapters/base.py`: `ConnectorAdapter` protocol and adapter registry helpers.
- `backend/app/mcp_runtime/adapters/rfem.py`: RFEM local HTTP adapter.
- `backend/app/mcp_runtime/adapters/remote_http.py`: remote HTTP adapter.
- `backend/app/mcp_runtime/catalog.py`: catalog merge, revision calculation, and state snapshot construction.
- `backend/app/mcp_runtime/tools.py`: agent-visible read-only MCP status tools.
- `backend/app/mcp_runtime/service.py`: application service facade used by routers and LangGraph.
- `backend/app/api/routers/mcp_connectors.py`: global connector API.
- `backend/app/api/routers/thread_mcp.py`: thread MCP settings API.
- `backend/skills/dlubal-rfem/SKILL.md`: RFEM backend skill loaded by `load_skill`.
- `backend/tests/test_mcp_runtime_manifest.py`: manifest, canonical names, and profile tests.
- `backend/tests/test_mcp_runtime_stores.py`: thread settings, secrets, logs, and audit tests.
- `backend/tests/test_mcp_runtime_adapters.py`: RFEM and remote adapter tests with mocked process/discovery.
- `backend/tests/test_mcp_runtime_api.py`: FastAPI connector and thread MCP API tests.
- `backend/tests/test_rfem_mcp_server_runtime.py`: RFEM server ToolResult, locking, resources, prompts, and friendly mapping tests.
- `backend/tests/test_mcp_runtime_langgraph.py`: LangGraph dynamic tools, status tools, skill injection, and audit hook tests.

Modify:

- `backend/app/api/app.py`: remove `mcp_extensions` router, include `mcp_connectors` and `thread_mcp`.
- `backend/app/agent/state.py`: keep `mcp` state but document/shape the new snapshot fields if needed.
- `backend/app/agent/tools/mcp.py`: use `mcp_runtime` client configs/catalog instead of old `mcp.json` and old snapshot shape.
- `backend/app/agent/tools/registry.py`: keep MCP descriptor logic but read new descriptor metadata fields.
- `backend/app/agent/tools/hooks.py`: record MCP audit through new audit store and enforce high-risk confirmation metadata.
- `backend/app/agent/prompting.py`: include RFEM skill injection text from `state["mcp"]["skill_injections"]`.
- `backend/app/agent/nodes.py`: pass enabled tool names and skill injection state into prompting.
- `backend/app/agent/graph.py`: initialize runtime hook registry and MCP provider from new service.
- `backend/app/integrations/dlubal/rfem_mcp_server/__main__.py`: import new main entrypoint.
- `backend/app/integrations/dlubal/rfem_mcp_server/main.py`: use new settings/auth/process arguments.
- `backend/app/integrations/dlubal/rfem_mcp_server/server.py`: become a compatibility-free app factory shim or be replaced by `app_factory.py`.
- `backend/app/integrations/dlubal/rfem_mcp_server/config.py`: move to or wrap `settings.py` with env-first secrets.
- `backend/app/integrations/dlubal/rfem_mcp_server/schema_tools.py`: split into `rfem/schema_resolver.py` and `rfem/object_codec.py`.
- `backend/app/integrations/dlubal/rfem_mcp_server/script_tools.py`: move sandbox behavior to `security/script_sandbox.py` and `tools/script.py`.
- `backend/tests/test_rfem_mcp_server.py`: replace old server tests with new runtime/server tests.
- `src/features/connectors/api.ts`: update API paths and new payload shapes.
- `src/features/connectors/types.ts`: add connector profile/status/log types and new thread settings shape.
- `src/features/connectors/pages/ConnectorsPage.tsx`: use new lifecycle/log/discovery APIs.
- `src/features/chat/components/McpThreadDialog.tsx`: support profile + tool override settings.
- `src/features/chat/ChatLayout.tsx`: stop relying on legacy thread settings shape once backend merges snapshot; keep client-side fallback for current useStream payload if tests require it.
- `src/test/chat-mcp-dialog.test.tsx`: update API mocks and profile expectations.
- `src/test/connectors-ui.test.tsx`: add start/stop/discover/log interactions.

Delete:

- `backend/app/mcp_connectors/`
- `backend/app/mcp_extensions/`
- `backend/tests/test_mcp_connectors.py`
- `backend/tests/test_mcp_extensions_api.py`
- `backend/tests/test_mcp_extensions_audit.py`
- `backend/tests/test_mcp_extensions_manifest.py`
- `backend/tests/test_mcp_extensions_runtime.py`

Do not modify unrelated files. The repository may already have dirty files; each task must stage only the files it touched.

---

### Task 1: Runtime Models, Manifest Loader, and RFEM YAML

**Files:**
- Create: `backend/app/mcp_runtime/__init__.py`
- Create: `backend/app/mcp_runtime/models.py`
- Create: `backend/app/mcp_runtime/manifest.py`
- Create: `backend/app/mcp_runtime/manifests/rfem.yaml`
- Create: `backend/tests/test_mcp_runtime_manifest.py`

- [ ] **Step 1: Write failing manifest and canonical-name tests**

Create `backend/tests/test_mcp_runtime_manifest.py`:

```python
from __future__ import annotations

from pathlib import Path

import pytest

from app.mcp_runtime.manifest import (
    ManifestError,
    canonical_capability_name,
    load_connector_manifests,
    safe_mcp_name,
)
from app.mcp_runtime.profiles import resolve_profile_tool_names


def test_safe_mcp_name_normalizes_connector_and_tool_names():
    assert safe_mcp_name("RFEM 6 / Dlubal") == "rfem_6_dlubal"
    assert safe_mcp_name("  !!!  ", fallback="connector") == "connector"
    assert canonical_capability_name("rfem", "create object") == "mcp__rfem__create_object"


def test_loads_rfem_manifest_with_profiles():
    manifest = load_connector_manifests()[0]

    assert manifest.id == "rfem"
    assert manifest.display_name == "RFEM 6"
    assert manifest.runtime.kind == "local_http"
    assert manifest.runtime.default_path == "/mcp"
    assert manifest.auth.internal_header == "Authorization"
    assert "read_only" in manifest.profiles
    assert "model_editing" in manifest.profiles
    assert "advanced_script" in manifest.profiles
    assert manifest.skill is not None
    assert manifest.skill.name == "dlubal-rfem"


def test_profile_resolution_includes_parent_and_blocks_script_by_default():
    manifest = load_connector_manifests()[0]
    discovered = {
        "mcp__rfem__health_check",
        "mcp__rfem__get_object",
        "mcp__rfem__create_nodes",
        "mcp__rfem__calculate_all",
        "mcp__rfem__run_rfem_script",
    }

    read_only = resolve_profile_tool_names(manifest, "read_only", discovered)
    editing = resolve_profile_tool_names(manifest, "model_editing", discovered)
    script = resolve_profile_tool_names(manifest, "advanced_script", discovered)

    assert "mcp__rfem__health_check" in read_only
    assert "mcp__rfem__get_object" in read_only
    assert "mcp__rfem__create_nodes" not in read_only
    assert "mcp__rfem__run_rfem_script" not in read_only
    assert "mcp__rfem__create_nodes" in editing
    assert "mcp__rfem__calculate_all" in editing
    assert "mcp__rfem__run_rfem_script" not in editing
    assert "mcp__rfem__run_rfem_script" in script


def test_invalid_manifest_rejects_unknown_runtime_kind(tmp_path: Path):
    manifest_path = tmp_path / "bad.yaml"
    manifest_path.write_text(
        """
id: bad
display_name: Bad
vendor: Test
runtime:
  kind: stdio
  adapter: bad
auth:
  modes: [none]
profiles: {}
""".strip(),
        encoding="utf-8",
    )

    with pytest.raises(ManifestError, match="runtime.kind"):
        load_connector_manifests(tmp_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_manifest.py -q
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.mcp_runtime'`.

- [ ] **Step 3: Create model dataclasses**

Create `backend/app/mcp_runtime/__init__.py`:

```python
"""OpenDesign MCP runtime package."""
```

Create `backend/app/mcp_runtime/models.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

RuntimeKind = Literal["local_http", "remote_http"]
TransportType = Literal["http", "streamable-http"]
AuthMode = Literal["none", "local_secret", "bearer", "oauth_reserved"]
CapabilityType = Literal["tool", "resource", "prompt"]
RiskLevel = Literal["read", "high"]
ConnectorStatusName = Literal[
    "stopped",
    "starting",
    "running_discovering",
    "ready",
    "discovery_failed",
    "error",
]


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    kind: RuntimeKind
    adapter: str
    default_host: str = "127.0.0.1"
    default_port: int = 8000
    default_path: str = "/mcp"
    default_transport: TransportType = "streamable-http"
    timeout_seconds: int = 1800
    module: str | None = None
    python: str | None = None
    url: str | None = None


@dataclass(frozen=True, slots=True)
class AuthConfig:
    modes: list[AuthMode]
    internal_header: str = "Authorization"
    internal_scheme: str = "Bearer"


@dataclass(frozen=True, slots=True)
class ProfileConfig:
    description: str = ""
    includes: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    disabled_tools: list[str] = field(default_factory=list)
    skill_injection: str | None = None


@dataclass(frozen=True, slots=True)
class SkillConfig:
    name: str
    injection: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ConnectorManifest:
    id: str
    display_name: str
    vendor: str
    runtime: RuntimeConfig
    auth: AuthConfig
    profiles: dict[str, ProfileConfig]
    skill: SkillConfig | None = None
    display: dict[str, Any] = field(default_factory=dict)
    tools: dict[str, dict[str, Any]] = field(default_factory=dict)
    resources: dict[str, dict[str, Any]] = field(default_factory=dict)
    prompts: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CapabilityDescriptor:
    type: CapabilityType
    connector_id: str
    name: str
    canonical_name: str
    description: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    annotations: dict[str, Any] = field(default_factory=dict)
    risk_level: RiskLevel = "high"
    requires_confirmation: bool = True
    enabled_by_default: bool = False
    disabled_by_default: bool = False
    profiles: list[str] = field(default_factory=list)
    display: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ConnectorStatus:
    connector_id: str
    status: ConnectorStatusName
    ready: bool = False
    running: bool = False
    pid: int | None = None
    auth_required: bool = False
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ThreadConnectorSettings:
    enabled: bool = False
    profile: str = "read_only"
    enabled_tools: list[str] = field(default_factory=list)
    disabled_tools: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ThreadMcpSettings:
    thread_id: str
    catalog_revision: str
    connectors: dict[str, ThreadConnectorSettings]
    updated_at: str
```

- [ ] **Step 4: Create manifest loader and profile resolver**

Create `backend/app/mcp_runtime/manifest.py`:

```python
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

import yaml

from app.mcp_runtime.models import (
    AuthConfig,
    AuthMode,
    ConnectorManifest,
    ProfileConfig,
    RuntimeConfig,
    RuntimeKind,
    SkillConfig,
)

_MANIFEST_DIR = Path(__file__).resolve().parent / "manifests"
_SAFE_RE = re.compile(r"[^a-zA-Z0-9_-]+")
_RUNTIME_KINDS = {"local_http", "remote_http"}
_AUTH_MODES = {"none", "local_secret", "bearer", "oauth_reserved"}


class ManifestError(RuntimeError):
    pass


def safe_mcp_name(value: str, fallback: str = "item") -> str:
    normalized = _SAFE_RE.sub("_", str(value or "").strip()).strip("_").lower()
    return normalized or fallback


def canonical_capability_name(connector_id: str, name: str) -> str:
    return f"mcp__{safe_mcp_name(connector_id, 'connector')}__{safe_mcp_name(name, 'tool')}"


def _read_yaml(path: Path) -> dict[str, Any]:
    parsed = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise ManifestError(f"{path.name} must contain a mapping")
    return parsed


def _required(data: dict[str, Any], key: str, path: Path) -> Any:
    value = data.get(key)
    if value in (None, ""):
        raise ManifestError(f"{path.name} missing required field: {key}")
    return value


def _string_list(raw: Any, *, field_name: str, path: Path) -> list[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ManifestError(f"{path.name} field {field_name} must be a list")
    return [str(item).strip() for item in raw if str(item).strip()]


def _runtime(data: dict[str, Any], path: Path) -> RuntimeConfig:
    raw = _required(data, "runtime", path)
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field runtime must be a mapping")
    kind = str(_required(raw, "kind", path)).strip()
    if kind not in _RUNTIME_KINDS:
        raise ManifestError(f"{path.name} runtime.kind must be local_http or remote_http")
    return RuntimeConfig(
        kind=cast(RuntimeKind, kind),
        adapter=str(_required(raw, "adapter", path)),
        default_host=str(raw.get("default_host") or "127.0.0.1"),
        default_port=int(raw.get("default_port") or 8000),
        default_path=str(raw.get("default_path") or "/mcp"),
        default_transport=str(raw.get("default_transport") or "streamable-http"),
        timeout_seconds=int(raw.get("timeout_seconds") or 1800),
        module=str(raw["module"]) if raw.get("module") else None,
        python=str(raw["python"]) if raw.get("python") else None,
        url=str(raw["url"]) if raw.get("url") else None,
    )


def _auth(data: dict[str, Any], path: Path) -> AuthConfig:
    raw = data.get("auth") or {"modes": ["none"]}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field auth must be a mapping")
    modes = _string_list(raw.get("modes") or ["none"], field_name="auth.modes", path=path)
    for mode in modes:
        if mode not in _AUTH_MODES:
            raise ManifestError(f"{path.name} auth.modes contains unsupported value: {mode}")
    return AuthConfig(
        modes=[cast(AuthMode, mode) for mode in modes],
        internal_header=str(raw.get("internal_header") or "Authorization"),
        internal_scheme=str(raw.get("internal_scheme") or "Bearer"),
    )


def _profiles(data: dict[str, Any], path: Path) -> dict[str, ProfileConfig]:
    raw = data.get("profiles") or {}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field profiles must be a mapping")
    profiles: dict[str, ProfileConfig] = {}
    for name, value in raw.items():
        if not isinstance(value, dict):
            raise ManifestError(f"{path.name} profile {name} must be a mapping")
        profiles[str(name)] = ProfileConfig(
            description=str(value.get("description") or ""),
            includes=_string_list(value.get("includes"), field_name=f"profiles.{name}.includes", path=path),
            tools=_string_list(value.get("tools"), field_name=f"profiles.{name}.tools", path=path),
            disabled_tools=_string_list(
                value.get("disabled_tools"),
                field_name=f"profiles.{name}.disabled_tools",
                path=path,
            ),
            skill_injection=str(value["skill_injection"]) if value.get("skill_injection") else None,
        )
    return profiles


def _optional_mapping(data: dict[str, Any], key: str, path: Path) -> dict[str, Any]:
    raw = data.get(key)
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field {key} must be a mapping")
    return dict(raw)


def _skill(data: dict[str, Any], path: Path) -> SkillConfig | None:
    raw = data.get("skill")
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ManifestError(f"{path.name} field skill must be a mapping")
    injection = raw.get("injection") or {}
    if not isinstance(injection, dict):
        raise ManifestError(f"{path.name} field skill.injection must be a mapping")
    return SkillConfig(
        name=str(_required(raw, "name", path)),
        injection={str(key): str(value) for key, value in injection.items()},
    )


def load_connector_manifests(directory: str | Path | None = None) -> list[ConnectorManifest]:
    base = Path(directory) if directory is not None else _MANIFEST_DIR
    manifests: list[ConnectorManifest] = []
    for path in sorted(base.glob("*.yaml")):
        data = _read_yaml(path)
        manifests.append(
            ConnectorManifest(
                id=str(_required(data, "id", path)),
                display_name=str(_required(data, "display_name", path)),
                vendor=str(_required(data, "vendor", path)),
                runtime=_runtime(data, path),
                auth=_auth(data, path),
                profiles=_profiles(data, path),
                skill=_skill(data, path),
                display=_optional_mapping(data, "display", path),
                tools=_optional_mapping(data, "tools", path),
                resources=_optional_mapping(data, "resources", path),
                prompts=_optional_mapping(data, "prompts", path),
            )
        )
    return manifests
```

Create `backend/app/mcp_runtime/profiles.py`:

```python
from __future__ import annotations

from app.mcp_runtime.manifest import canonical_capability_name
from app.mcp_runtime.models import ConnectorManifest


def _expand_tool_name(manifest: ConnectorManifest, name: str) -> str:
    text = str(name or "").strip()
    if text.startswith("mcp__"):
        return text
    return canonical_capability_name(manifest.id, text)


def resolve_profile_tool_names(
    manifest: ConnectorManifest,
    profile_name: str,
    discovered_tool_names: set[str],
) -> list[str]:
    resolved: list[str] = []
    seen_profiles: set[str] = set()

    def visit(name: str) -> None:
        if name in seen_profiles:
            return
        seen_profiles.add(name)
        profile = manifest.profiles.get(name)
        if profile is None:
            raise KeyError(f"Unknown profile for {manifest.id}: {name}")
        for parent in profile.includes:
            visit(parent)
        for raw_tool_name in profile.tools:
            canonical = _expand_tool_name(manifest, raw_tool_name)
            if canonical in discovered_tool_names and canonical not in resolved:
                resolved.append(canonical)
        for raw_tool_name in profile.disabled_tools:
            canonical = _expand_tool_name(manifest, raw_tool_name)
            if canonical in resolved:
                resolved.remove(canonical)

    visit(profile_name)
    return resolved
```

- [ ] **Step 5: Create RFEM manifest**

Create `backend/app/mcp_runtime/manifests/rfem.yaml`:

```yaml
id: rfem
display_name: RFEM 6
vendor: Dlubal
runtime:
  kind: local_http
  adapter: rfem
  module: app.integrations.dlubal.rfem_mcp_server
  default_host: 127.0.0.1
  default_port: 8000
  default_path: /mcp
  default_transport: streamable-http
  timeout_seconds: 1800
auth:
  modes:
    - local_secret
  internal_header: Authorization
  internal_scheme: Bearer
display:
  icon: building-2
  category: structural
  description: Dlubal RFEM 6 local MCP connector.
skill:
  name: dlubal-rfem
  injection:
    read_only: short
    model_editing: medium
    advanced_script: script
profiles:
  read_only:
    description: 只读 RFEM schema、对象和结果表。
    skill_injection: short
    tools:
      - health_check
      - list_dlubal_api_files
      - get_pydantic_schema
      - get_object_id_list
      - get_object
      - get_object_list
      - has_results
      - get_result_table
  model_editing:
    description: 建模、修改、检查、网格和计算。
    includes:
      - read_only
    skill_injection: medium
    tools:
      - start_rfem
      - close_all_models
      - create_model
      - create_object
      - update_object
      - delete_object
      - create_object_list
      - update_object_list
      - delete_object_list
      - create_material
      - create_cross_section
      - create_nodes
      - create_lines
      - create_members
      - create_nodal_supports
      - create_static_analysis_settings
      - create_load_case
      - create_member_loads
      - plausibility_check
      - generate_mesh
      - calculate_all
    disabled_tools:
      - run_rfem_script
  advanced_script:
    description: 显式启用 RFEM Python script escape hatch。
    includes:
      - model_editing
    skill_injection: script
    tools:
      - run_rfem_script
tools:
  run_rfem_script:
    risk_level: high
    requires_confirmation: true
    disabled_by_default: true
    display:
      title: 运行 RFEM Python 脚本
      category: advanced
  calculate_all:
    risk_level: high
    requires_confirmation: true
    display:
      title: 计算全部工况
      category: analysis
```

- [ ] **Step 6: Run manifest tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_manifest.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit Task 1**

Run:

```bash
git add backend/app/mcp_runtime backend/tests/test_mcp_runtime_manifest.py
git commit -m "feat: add mcp runtime manifest model"
```

Expected: commit contains only runtime model/manifest files and manifest tests.

---

### Task 2: Thread Settings, Secrets, Logs, and Audit Stores

**Files:**
- Create: `backend/app/mcp_runtime/thread_settings.py`
- Create: `backend/app/mcp_runtime/secrets.py`
- Create: `backend/app/mcp_runtime/logs.py`
- Create: `backend/app/mcp_runtime/audit.py`
- Create: `backend/tests/test_mcp_runtime_stores.py`
- Modify: `backend/app/mcp_runtime/models.py`

- [ ] **Step 1: Write failing store tests**

Create `backend/tests/test_mcp_runtime_stores.py`:

```python
from __future__ import annotations

from pathlib import Path

from app.mcp_runtime.audit import McpAuditStore
from app.mcp_runtime.logs import ConnectorLogStore
from app.mcp_runtime.secrets import FileSecretStore
from app.mcp_runtime.thread_settings import ThreadMcpSettingsStore


def test_thread_settings_round_trip_new_shape(tmp_path: Path):
    store = ThreadMcpSettingsStore(tmp_path / "runtime.sqlite")

    saved = store.save(
        thread_id="thread-1",
        catalog_revision="rev-1",
        connectors={
            "rfem": {
                "enabled": True,
                "profile": "model_editing",
                "enabled_tools": ["mcp__rfem__create_nodes"],
                "disabled_tools": ["mcp__rfem__run_rfem_script"],
            }
        },
    )
    loaded = store.get("thread-1")

    assert saved.thread_id == "thread-1"
    assert loaded.catalog_revision == "rev-1"
    assert loaded.connectors["rfem"].enabled is True
    assert loaded.connectors["rfem"].profile == "model_editing"
    assert loaded.connectors["rfem"].enabled_tools == ["mcp__rfem__create_nodes"]
    assert loaded.connectors["rfem"].disabled_tools == ["mcp__rfem__run_rfem_script"]


def test_file_secret_store_masks_and_reads_values(tmp_path: Path):
    store = FileSecretStore(tmp_path / "secrets")

    result = store.write_secret("rfem", "dlubal_api_key", "ak-secret")

    assert result["configured"] is True
    assert result["key"] == "dlubal_api_key"
    assert result["masked_value"].endswith("cret")
    assert store.read_secret("rfem", "dlubal_api_key") == "ak-secret"
    assert store.status("rfem", "missing") == {"configured": False, "key": "missing"}


def test_connector_logs_tail_server_and_runtime_logs(tmp_path: Path):
    store = ConnectorLogStore(tmp_path / "logs")
    for index in range(5):
        store.append("rfem", "server", f"server-{index}")
        store.append("rfem", "runtime", f"runtime-{index}")

    logs = store.tail("rfem", lines=2)

    assert logs["connector_id"] == "rfem"
    assert logs["server_log"] == ["server-3", "server-4"]
    assert logs["runtime_log"] == ["runtime-3", "runtime-4"]


def test_audit_store_records_started_finished_and_errors(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")
    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-1",
        connector_id="rfem",
        tool_name="mcp__rfem__create_nodes",
        canonical_name="mcp__rfem__create_nodes",
        profile="model_editing",
        risk_level="high",
        args={"nodes": [{"no": 1}]},
        approval_status="approved",
    )
    store.record_finished(call_id="call-1", output={"ok": True}, duration_ms=42)
    store.record_started(
        thread_id="thread-1",
        run_id="run-1",
        call_id="call-2",
        connector_id="rfem",
        tool_name="mcp__rfem__calculate_all",
        canonical_name="mcp__rfem__calculate_all",
        profile="model_editing",
        risk_level="high",
        args={},
        approval_status="approved",
    )
    store.record_error(call_id="call-2", error="RFEM failed", duration_ms=11)

    rows = store.query(thread_id="thread-1")

    assert [row["status"] for row in rows] == ["error", "finished"]
    assert rows[0]["error"] == "RFEM failed"
    assert rows[1]["duration_ms"] == 42
    assert "create_nodes" in rows[1]["args_json"]
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_stores.py -q
```

Expected: FAIL with missing modules.

- [ ] **Step 3: Implement thread settings store**

Create `backend/app/mcp_runtime/thread_settings.py`:

```python
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.mcp_runtime.models import ThreadConnectorSettings, ThreadMcpSettings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ThreadMcpSettingsStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS thread_mcp_settings (
                    thread_id TEXT PRIMARY KEY,
                    catalog_revision TEXT NOT NULL,
                    connectors_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def get(self, thread_id: str) -> ThreadMcpSettings:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT catalog_revision, connectors_json, updated_at
                FROM thread_mcp_settings
                WHERE thread_id = ?
                """,
                (thread_id,),
            ).fetchone()
        if row is None:
            return ThreadMcpSettings(
                thread_id=thread_id,
                catalog_revision="",
                connectors={},
                updated_at="",
            )
        return ThreadMcpSettings(
            thread_id=thread_id,
            catalog_revision=str(row[0]),
            connectors=self._parse_connectors(row[1]),
            updated_at=str(row[2]),
        )

    def save(
        self,
        *,
        thread_id: str,
        catalog_revision: str,
        connectors: dict[str, dict[str, Any]],
    ) -> ThreadMcpSettings:
        parsed = self._parse_connectors(json.dumps(connectors, ensure_ascii=False))
        updated_at = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO thread_mcp_settings
                    (thread_id, catalog_revision, connectors_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET
                    catalog_revision = excluded.catalog_revision,
                    connectors_json = excluded.connectors_json,
                    updated_at = excluded.updated_at
                """,
                (
                    thread_id,
                    catalog_revision,
                    json.dumps(
                        {key: value.__dict__ for key, value in parsed.items()},
                        ensure_ascii=False,
                    ),
                    updated_at,
                ),
            )
        return ThreadMcpSettings(
            thread_id=thread_id,
            catalog_revision=catalog_revision,
            connectors=parsed,
            updated_at=updated_at,
        )

    def _parse_connectors(self, raw_json: str) -> dict[str, ThreadConnectorSettings]:
        raw = json.loads(raw_json or "{}")
        if not isinstance(raw, dict):
            return {}
        result: dict[str, ThreadConnectorSettings] = {}
        for connector_id, value in raw.items():
            if not isinstance(value, dict):
                continue
            result[str(connector_id)] = ThreadConnectorSettings(
                enabled=bool(value.get("enabled", False)),
                profile=str(value.get("profile") or "read_only"),
                enabled_tools=[str(item) for item in value.get("enabled_tools") or []],
                disabled_tools=[str(item) for item in value.get("disabled_tools") or []],
            )
        return result
```

- [ ] **Step 4: Implement secrets and logs**

Create `backend/app/mcp_runtime/secrets.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from app.mcp_runtime.manifest import safe_mcp_name


class FileSecretStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, connector_id: str, key: str) -> Path:
        return self.root / safe_mcp_name(connector_id, "connector") / f"{safe_mcp_name(key, 'key')}.json"

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, object]:
        text = str(value or "")
        if not text.strip():
            raise ValueError("Secret value is required.")
        path = self._path(connector_id, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"value": text}, ensure_ascii=False), encoding="utf-8")
        return {
            "connector_id": connector_id,
            "key": key,
            "configured": True,
            "masked_value": self._mask(text),
        }

    def read_secret(self, connector_id: str, key: str) -> str | None:
        path = self._path(connector_id, key)
        if not path.exists():
            return None
        parsed = json.loads(path.read_text(encoding="utf-8"))
        value = parsed.get("value") if isinstance(parsed, dict) else None
        return str(value) if value is not None else None

    def status(self, connector_id: str, key: str) -> dict[str, object]:
        value = self.read_secret(connector_id, key)
        if value is None:
            return {"configured": False, "key": key}
        return {"configured": True, "key": key, "masked_value": self._mask(value)}

    def _mask(self, value: str) -> str:
        if len(value) <= 4:
            return "*" * len(value)
        return f"{'*' * max(4, len(value) - 4)}{value[-4:]}"
```

Create `backend/app/mcp_runtime/logs.py`:

```python
from __future__ import annotations

from pathlib import Path

from app.mcp_runtime.manifest import safe_mcp_name


class ConnectorLogStore:
    def __init__(self, root: str | Path, *, max_bytes: int = 10 * 1024 * 1024) -> None:
        self.root = Path(root)
        self.max_bytes = max_bytes
        self.root.mkdir(parents=True, exist_ok=True)

    def log_path(self, connector_id: str, stream: str) -> Path:
        connector_dir = self.root / safe_mcp_name(connector_id, "connector")
        connector_dir.mkdir(parents=True, exist_ok=True)
        return connector_dir / f"{safe_mcp_name(stream, 'log')}.log"

    def append(self, connector_id: str, stream: str, line: str) -> None:
        path = self.log_path(connector_id, stream)
        self._rotate_if_needed(path)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(str(line).rstrip("\n") + "\n")

    def tail(self, connector_id: str, *, lines: int = 200) -> dict[str, object]:
        return {
            "connector_id": connector_id,
            "server_log": self._tail_file(self.log_path(connector_id, "server"), lines),
            "runtime_log": self._tail_file(self.log_path(connector_id, "runtime"), lines),
        }

    def _tail_file(self, path: Path, lines: int) -> list[str]:
        if not path.exists():
            return []
        return path.read_text(encoding="utf-8", errors="replace").splitlines()[-max(1, lines):]

    def _rotate_if_needed(self, path: Path) -> None:
        if path.exists() and path.stat().st_size > self.max_bytes:
            rotated = path.with_suffix(path.suffix + ".1")
            if rotated.exists():
                rotated.unlink()
            path.rename(rotated)
```

- [ ] **Step 5: Implement audit store**

Create `backend/app/mcp_runtime/audit.py`:

```python
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class McpAuditStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mcp_tool_audit (
                    call_id TEXT PRIMARY KEY,
                    thread_id TEXT,
                    run_id TEXT,
                    connector_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    canonical_name TEXT NOT NULL,
                    profile TEXT,
                    risk_level TEXT NOT NULL,
                    approval_status TEXT,
                    args_json TEXT NOT NULL,
                    result_preview TEXT,
                    status TEXT NOT NULL,
                    error TEXT,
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
        canonical_name: str,
        profile: str | None,
        risk_level: str,
        args: Any,
        approval_status: str | None,
    ) -> None:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO mcp_tool_audit (
                    call_id, thread_id, run_id, connector_id, tool_name, canonical_name,
                    profile, risk_level, approval_status, args_json, result_preview,
                    status, error, duration_ms, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    call_id,
                    thread_id,
                    run_id,
                    connector_id,
                    tool_name,
                    canonical_name,
                    profile,
                    risk_level,
                    approval_status,
                    json.dumps(args, ensure_ascii=False, default=str),
                    None,
                    "started",
                    None,
                    None,
                    now,
                    now,
                ),
            )

    def record_finished(self, *, call_id: str, output: Any, duration_ms: int) -> None:
        self._finish(call_id=call_id, status="finished", output=output, error=None, duration_ms=duration_ms)

    def record_error(self, *, call_id: str, error: str, duration_ms: int) -> None:
        self._finish(call_id=call_id, status="error", output=None, error=error, duration_ms=duration_ms)

    def _finish(
        self,
        *,
        call_id: str,
        status: str,
        output: Any,
        error: str | None,
        duration_ms: int,
    ) -> None:
        preview = "" if output is None else json.dumps(output, ensure_ascii=False, default=str)[:4000]
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE mcp_tool_audit
                SET status = ?, result_preview = ?, error = ?, duration_ms = ?, updated_at = ?
                WHERE call_id = ?
                """,
                (status, preview, error, duration_ms, _utc_now(), call_id),
            )

    def query(self, *, thread_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        sql = "SELECT * FROM mcp_tool_audit"
        params: list[Any] = []
        if thread_id is not None:
            sql += " WHERE thread_id = ?"
            params.append(thread_id)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]
```

- [ ] **Step 6: Run store tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_stores.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit Task 2**

Run:

```bash
git add backend/app/mcp_runtime backend/tests/test_mcp_runtime_stores.py
git commit -m "feat: add mcp runtime stores"
```

Expected: commit contains only store code and tests.

---

### Task 3: Catalog, Discovery, Process, and Adapters

**Files:**
- Create: `backend/app/mcp_runtime/catalog.py`
- Create: `backend/app/mcp_runtime/discovery.py`
- Create: `backend/app/mcp_runtime/process.py`
- Create: `backend/app/mcp_runtime/adapters/__init__.py`
- Create: `backend/app/mcp_runtime/adapters/base.py`
- Create: `backend/app/mcp_runtime/adapters/rfem.py`
- Create: `backend/app/mcp_runtime/adapters/remote_http.py`
- Create: `backend/tests/test_mcp_runtime_adapters.py`
- Modify: `backend/app/mcp_runtime/models.py`

- [ ] **Step 1: Write failing adapter/catalog tests**

Create `backend/tests/test_mcp_runtime_adapters.py`:

```python
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from app.mcp_runtime.adapters.rfem import RfemAdapter
from app.mcp_runtime.adapters.remote_http import RemoteHttpAdapter
from app.mcp_runtime.catalog import build_catalog_revision, merge_discovered_capabilities
from app.mcp_runtime.manifest import load_connector_manifests
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorStatus
from app.mcp_runtime.process import LocalProcessManager
from app.mcp_runtime.secrets import FileSecretStore


class FakeProcessManager:
    def __init__(self) -> None:
        self.command = None
        self.env = None
        self.started = False

    def status(self, connector_id: str):
        return {"running": self.started, "pid": 123 if self.started else None}

    def start(self, connector_id: str, command, *, cwd, env, stdout_path, stderr_path):
        self.command = command
        self.env = env
        self.started = True
        return {"running": True, "pid": 123}

    def stop(self, connector_id: str):
        self.started = False
        return {"running": False, "pid": None}


def test_catalog_merge_uses_annotations_and_manifest_overrides():
    manifest = load_connector_manifests()[0]
    discovered = [
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="health_check",
            canonical_name="mcp__rfem__health_check",
            annotations={"readOnlyHint": True},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="calculate_all",
            canonical_name="mcp__rfem__calculate_all",
            annotations={"readOnlyHint": True},
        ),
        CapabilityDescriptor(
            type="tool",
            connector_id="rfem",
            name="run_rfem_script",
            canonical_name="mcp__rfem__run_rfem_script",
            annotations={"destructiveHint": True},
        ),
    ]

    catalog = merge_discovered_capabilities(manifest, discovered)
    by_name = {item.canonical_name: item for item in catalog}

    assert by_name["mcp__rfem__health_check"].risk_level == "read"
    assert by_name["mcp__rfem__health_check"].requires_confirmation is False
    assert by_name["mcp__rfem__calculate_all"].risk_level == "high"
    assert by_name["mcp__rfem__calculate_all"].requires_confirmation is True
    assert by_name["mcp__rfem__run_rfem_script"].disabled_by_default is True
    assert build_catalog_revision(manifest, catalog) == build_catalog_revision(manifest, catalog)


def test_rfem_adapter_start_injects_api_key_and_internal_token(tmp_path: Path):
    manifest = load_connector_manifests()[0]
    process_manager = FakeProcessManager()
    secrets = FileSecretStore(tmp_path / "secrets")
    secrets.write_secret("rfem", "dlubal_api_key", "ak-dlubal")
    secrets.write_secret("rfem", "internal_token", "token-rfem")
    adapter = RfemAdapter(
        process_manager=process_manager,
        secret_store=secrets,
        runtime_root=tmp_path,
    )

    status = adapter.start(manifest, {"host": "127.0.0.1", "port": 8999, "python": "python.exe"})

    assert isinstance(status, ConnectorStatus)
    assert status.running is True
    assert process_manager.command[:3] == ["python.exe", "-m", "app.integrations.dlubal.rfem_mcp_server"]
    assert "--port" in process_manager.command
    assert "8999" in process_manager.command
    assert process_manager.env["RFEM_API_KEY"] == "ak-dlubal"
    assert process_manager.env["RFEM_MCP_INTERNAL_TOKEN"] == "token-rfem"


def test_rfem_adapter_client_config_includes_auth_header(tmp_path: Path):
    manifest = load_connector_manifests()[0]
    secrets = FileSecretStore(tmp_path / "secrets")
    secrets.write_secret("rfem", "internal_token", "token-rfem")
    adapter = RfemAdapter(secret_store=secrets, runtime_root=tmp_path)

    config = adapter.build_client_config(manifest, {"host": "127.0.0.1", "port": 8999})

    assert config["transport"] == "http"
    assert config["url"] == "http://127.0.0.1:8999/mcp"
    assert config["headers"]["Authorization"] == "Bearer token-rfem"
    assert config["timeout_seconds"] == 1800


def test_remote_http_adapter_does_not_support_process_lifecycle():
    adapter = RemoteHttpAdapter()
    status = adapter.start(load_connector_manifests()[0], {})

    assert status.status == "error"
    assert status.running is False
    assert "remote_http" in str(status.error)
```

- [ ] **Step 2: Run adapter test to verify it fails**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_adapters.py -q
```

Expected: FAIL with missing adapter/catalog modules.

- [ ] **Step 3: Implement catalog merge**

Create `backend/app/mcp_runtime/catalog.py`:

```python
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from typing import Any

from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest, RiskLevel


def _bool_annotation(annotations: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key not in annotations:
            continue
        value = annotations[key]
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on"}
        return bool(value)
    return None


def _risk_from_descriptor(
    descriptor: CapabilityDescriptor,
    override: dict[str, Any],
) -> tuple[RiskLevel, bool]:
    override_risk = str(override.get("risk_level") or "").strip().lower()
    if override_risk == "read":
        return "read", bool(override.get("requires_confirmation", False))
    if override_risk == "high":
        return "high", True
    read_only = _bool_annotation(descriptor.annotations, "readOnlyHint", "read_only")
    destructive = _bool_annotation(descriptor.annotations, "destructiveHint", "destructive")
    if read_only is True and destructive is not True:
        return "read", False
    return "high", True


def merge_discovered_capabilities(
    manifest: ConnectorManifest,
    discovered: list[CapabilityDescriptor],
) -> list[CapabilityDescriptor]:
    result: list[CapabilityDescriptor] = []
    for item in discovered:
        override = manifest.tools.get(item.name) or manifest.tools.get(item.canonical_name) or {}
        risk_level, confirmation = _risk_from_descriptor(item, override)
        disabled = bool(override.get("disabled_by_default", False))
        display = dict(item.display)
        display.update(dict(override.get("display") or {}))
        result.append(
            replace(
                item,
                risk_level=risk_level,
                requires_confirmation=True if risk_level == "high" else confirmation,
                disabled_by_default=disabled,
                enabled_by_default=bool(override.get("enabled_by_default", item.enabled_by_default)),
                display=display,
            )
        )
    return result


def build_catalog_revision(
    manifest: ConnectorManifest,
    capabilities: list[CapabilityDescriptor],
) -> str:
    payload = {
        "connector_id": manifest.id,
        "profiles": {
            name: {
                "includes": profile.includes,
                "tools": profile.tools,
                "disabled_tools": profile.disabled_tools,
                "skill_injection": profile.skill_injection,
            }
            for name, profile in sorted(manifest.profiles.items())
        },
        "capabilities": [
            {
                "type": item.type,
                "name": item.name,
                "canonical_name": item.canonical_name,
                "risk_level": item.risk_level,
                "requires_confirmation": item.requires_confirmation,
                "disabled_by_default": item.disabled_by_default,
            }
            for item in sorted(capabilities, key=lambda value: value.canonical_name)
        ],
    }
    serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]
```

- [ ] **Step 4: Implement process manager and adapter base**

Create `backend/app/mcp_runtime/process.py`:

```python
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any


class LocalProcessManager:
    def __init__(self) -> None:
        self._processes: dict[str, subprocess.Popen] = {}

    def status(self, connector_id: str) -> dict[str, Any]:
        process = self._processes.get(connector_id)
        if process is None:
            return {"running": False, "pid": None}
        if process.poll() is None:
            return {"running": True, "pid": process.pid}
        self._processes.pop(connector_id, None)
        return {"running": False, "pid": None}

    def start(
        self,
        connector_id: str,
        command: list[str],
        *,
        cwd: str | Path,
        env: dict[str, str],
        stdout_path: str | Path,
        stderr_path: str | Path,
    ) -> dict[str, Any]:
        existing = self.status(connector_id)
        if existing["running"]:
            return existing
        Path(stdout_path).parent.mkdir(parents=True, exist_ok=True)
        stdout = Path(stdout_path).open("a", encoding="utf-8")
        stderr = Path(stderr_path).open("a", encoding="utf-8")
        process = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=env,
            stdout=stdout,
            stderr=stderr,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        self._processes[connector_id] = process
        return {"running": True, "pid": process.pid}

    def stop(self, connector_id: str) -> dict[str, Any]:
        process = self._processes.get(connector_id)
        if process is None or process.poll() is not None:
            self._processes.pop(connector_id, None)
            return {"running": False, "pid": None}
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
        self._processes.pop(connector_id, None)
        return {"running": False, "pid": None}
```

Create `backend/app/mcp_runtime/adapters/base.py`:

```python
from __future__ import annotations

from typing import Any, Protocol

from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest, ConnectorStatus


class ConnectorAdapter(Protocol):
    def status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus: ...
    def dependency_status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> dict[str, Any]: ...
    def build_client_config(self, manifest: ConnectorManifest, config: dict[str, Any]) -> dict[str, Any]: ...
    def start(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus: ...
    def stop(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus: ...
    def restart(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus: ...
    async def discover(self, manifest: ConnectorManifest, config: dict[str, Any]) -> list[CapabilityDescriptor]: ...
    def write_secret(self, manifest: ConnectorManifest, key: str, value: str) -> dict[str, Any]: ...
    def logs(self, manifest: ConnectorManifest, lines: int) -> dict[str, Any]: ...
```

Create `backend/app/mcp_runtime/adapters/__init__.py`:

```python
"""MCP runtime adapter implementations."""
```

- [ ] **Step 5: Implement RFEM and remote adapters**

Create `backend/app/mcp_runtime/adapters/rfem.py`:

```python
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.mcp_runtime.logs import ConnectorLogStore
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest, ConnectorStatus
from app.mcp_runtime.process import LocalProcessManager
from app.mcp_runtime.secrets import FileSecretStore


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _default_runtime_root() -> Path:
    return _repo_root() / ".run" / "mcp-runtime"


class RfemAdapter:
    def __init__(
        self,
        *,
        process_manager: Any | None = None,
        secret_store: FileSecretStore | None = None,
        log_store: ConnectorLogStore | None = None,
        runtime_root: str | Path | None = None,
    ) -> None:
        self.runtime_root = Path(runtime_root) if runtime_root is not None else _default_runtime_root()
        self.process_manager = process_manager or LocalProcessManager()
        self.secret_store = secret_store or FileSecretStore(self.runtime_root / "secrets")
        self.log_store = log_store or ConnectorLogStore(self.runtime_root / "logs")

    def status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        process = self.process_manager.status(manifest.id)
        running = bool(process.get("running"))
        return ConnectorStatus(
            connector_id=manifest.id,
            status="ready" if running else "stopped",
            ready=running,
            running=running,
            pid=process.get("pid"),
            auth_required=self.secret_store.read_secret(manifest.id, "dlubal_api_key") is None,
        )

    def dependency_status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> dict[str, Any]:
        python = Path(str(config.get("python") or manifest.runtime.python or ""))
        requirements = _repo_root() / "backend" / "requirements-rfem.txt"
        return {
            "ok": python.exists() and requirements.exists(),
            "python_exists": python.exists(),
            "requirements_exists": requirements.exists(),
            "install_command": f"{python} -m pip install -r {requirements}",
        }

    def build_client_config(self, manifest: ConnectorManifest, config: dict[str, Any]) -> dict[str, Any]:
        host = str(config.get("host") or manifest.runtime.default_host)
        port = int(config.get("port") or manifest.runtime.default_port)
        token = self.secret_store.read_secret(manifest.id, "internal_token")
        headers = {}
        if token:
            headers[manifest.auth.internal_header] = f"{manifest.auth.internal_scheme} {token}"
        return {
            "transport": "http",
            "url": f"http://{host}:{port}{manifest.runtime.default_path}",
            "headers": headers,
            "timeout_seconds": manifest.runtime.timeout_seconds,
        }

    def start(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        api_key = self.secret_store.read_secret(manifest.id, "dlubal_api_key")
        internal_token = self.secret_store.read_secret(manifest.id, "internal_token")
        if not api_key:
            return ConnectorStatus(
                connector_id=manifest.id,
                status="error",
                auth_required=True,
                error="RFEM Dlubal API key is not configured.",
            )
        if not internal_token:
            self.secret_store.write_secret(manifest.id, "internal_token", os.urandom(24).hex())
            internal_token = self.secret_store.read_secret(manifest.id, "internal_token")
        python = str(config.get("python") or manifest.runtime.python or "python")
        host = str(config.get("host") or manifest.runtime.default_host)
        port = int(config.get("port") or manifest.runtime.default_port)
        command = [
            python,
            "-m",
            str(manifest.runtime.module),
            "--host",
            host,
            "--port",
            str(port),
            "--transport",
            manifest.runtime.default_transport,
            "--require-auth",
        ]
        env = os.environ.copy()
        env["RFEM_API_KEY"] = api_key
        env["RFEM_API_KEY_NAME"] = str(config.get("key_name") or "default")
        env["RFEM_MCP_INTERNAL_TOKEN"] = str(internal_token)
        backend_root = str(_repo_root() / "backend")
        env["PYTHONPATH"] = f"{backend_root}{os.pathsep}{env.get('PYTHONPATH', '')}".rstrip(os.pathsep)
        result = self.process_manager.start(
            manifest.id,
            command,
            cwd=backend_root,
            env=env,
            stdout_path=self.log_store.log_path(manifest.id, "server"),
            stderr_path=self.log_store.log_path(manifest.id, "server"),
        )
        return ConnectorStatus(
            connector_id=manifest.id,
            status="running_discovering",
            ready=False,
            running=bool(result.get("running")),
            pid=result.get("pid"),
        )

    def stop(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        result = self.process_manager.stop(manifest.id)
        return ConnectorStatus(
            connector_id=manifest.id,
            status="stopped",
            ready=False,
            running=bool(result.get("running")),
            pid=result.get("pid"),
        )

    def restart(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        self.stop(manifest, config)
        return self.start(manifest, config)

    async def discover(self, manifest: ConnectorManifest, config: dict[str, Any]) -> list[CapabilityDescriptor]:
        from app.mcp_runtime.discovery import discover_http_capabilities

        return await discover_http_capabilities(manifest, self.build_client_config(manifest, config))

    def write_secret(self, manifest: ConnectorManifest, key: str, value: str) -> dict[str, Any]:
        return self.secret_store.write_secret(manifest.id, key, value)

    def logs(self, manifest: ConnectorManifest, lines: int) -> dict[str, Any]:
        return self.log_store.tail(manifest.id, lines=lines)
```

Create `backend/app/mcp_runtime/adapters/remote_http.py`:

```python
from __future__ import annotations

from typing import Any

from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest, ConnectorStatus


class RemoteHttpAdapter:
    def status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        configured = bool(config.get("url") or manifest.runtime.url)
        return ConnectorStatus(
            connector_id=manifest.id,
            status="ready" if configured else "error",
            ready=configured,
            running=False,
            error=None if configured else "Remote MCP URL is not configured.",
        )

    def dependency_status(self, manifest: ConnectorManifest, config: dict[str, Any]) -> dict[str, Any]:
        return {"ok": bool(config.get("url") or manifest.runtime.url)}

    def build_client_config(self, manifest: ConnectorManifest, config: dict[str, Any]) -> dict[str, Any]:
        headers = dict(config.get("headers") or {})
        return {
            "transport": "http",
            "url": str(config.get("url") or manifest.runtime.url),
            "headers": headers,
            "timeout_seconds": manifest.runtime.timeout_seconds,
        }

    def start(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        return ConnectorStatus(
            connector_id=manifest.id,
            status="error",
            running=False,
            error="remote_http connectors do not support local process lifecycle.",
        )

    def stop(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        return self.start(manifest, config)

    def restart(self, manifest: ConnectorManifest, config: dict[str, Any]) -> ConnectorStatus:
        return self.start(manifest, config)

    async def discover(self, manifest: ConnectorManifest, config: dict[str, Any]) -> list[CapabilityDescriptor]:
        from app.mcp_runtime.discovery import discover_http_capabilities

        return await discover_http_capabilities(manifest, self.build_client_config(manifest, config))

    def write_secret(self, manifest: ConnectorManifest, key: str, value: str) -> dict[str, Any]:
        return {"connector_id": manifest.id, "key": key, "configured": False}

    def logs(self, manifest: ConnectorManifest, lines: int) -> dict[str, Any]:
        return {"connector_id": manifest.id, "server_log": [], "runtime_log": []}
```

- [ ] **Step 6: Implement discovery wrapper**

Create `backend/app/mcp_runtime/discovery.py`:

```python
from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from app.mcp_runtime.manifest import canonical_capability_name
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest


async def discover_http_capabilities(
    manifest: ConnectorManifest,
    client_config: dict[str, Any],
) -> list[CapabilityDescriptor]:
    client = MultiServerMCPClient({manifest.id: client_config})
    tools = await client.get_tools(server_name=manifest.id)
    descriptors: list[CapabilityDescriptor] = []
    for tool in tools:
        if not isinstance(tool, BaseTool):
            continue
        name = str(getattr(tool, "name", "") or "")
        metadata = dict(getattr(tool, "metadata", None) or {})
        annotations = dict(metadata)
        descriptors.append(
            CapabilityDescriptor(
                type="tool",
                connector_id=manifest.id,
                name=name,
                canonical_name=canonical_capability_name(manifest.id, name),
                description=str(getattr(tool, "description", "") or ""),
                input_schema=dict(getattr(tool, "args_schema", None).model_json_schema())
                if getattr(tool, "args_schema", None) is not None
                else {},
                annotations=annotations,
                display={},
            )
        )
    return descriptors
```

- [ ] **Step 7: Run adapter tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_adapters.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit Task 3**

Run:

```bash
git add backend/app/mcp_runtime backend/tests/test_mcp_runtime_adapters.py
git commit -m "feat: add mcp runtime adapters"
```

Expected: commit contains catalog/discovery/process/adapter code and tests.

---

### Task 4: Runtime Service and FastAPI Routers

**Files:**
- Create: `backend/app/mcp_runtime/service.py`
- Create: `backend/app/api/routers/mcp_connectors.py`
- Create: `backend/app/api/routers/thread_mcp.py`
- Create: `backend/tests/test_mcp_runtime_api.py`
- Modify: `backend/app/api/app.py`

- [ ] **Step 1: Write failing API tests**

Create `backend/tests/test_mcp_runtime_api.py`:

```python
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.app import app
from app.mcp_runtime.service import McpRuntimeService


def test_connector_list_uses_new_api_paths(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr("app.api.routers.mcp_connectors.mcp_runtime_service", lambda: service)

    response = TestClient(app).get("/api/mcp/connectors")

    assert response.status_code == 200
    body = response.json()
    assert "catalog_revision" in body
    assert body["items"][0]["connector_id"] == "rfem"
    assert body["items"][0]["runtime_type"] == "local_http"


def test_thread_mcp_settings_round_trip(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr("app.api.routers.thread_mcp.mcp_runtime_service", lambda: service)
    client = TestClient(app)

    saved = client.put(
        "/api/threads/thread-1/mcp",
        json={
            "catalog_revision": "rev-1",
            "connectors": {
                "rfem": {
                    "enabled": True,
                    "profile": "model_editing",
                    "enabled_tools": ["mcp__rfem__create_nodes"],
                    "disabled_tools": ["mcp__rfem__run_rfem_script"],
                }
            },
        },
    )
    loaded = client.get("/api/threads/thread-1/mcp")

    assert saved.status_code == 200
    assert loaded.status_code == 200
    assert loaded.json()["connectors"]["rfem"]["profile"] == "model_editing"
    assert loaded.json()["connectors"]["rfem"]["enabled_tools"] == ["mcp__rfem__create_nodes"]


def test_connector_secret_and_logs(monkeypatch, tmp_path: Path):
    service = McpRuntimeService(runtime_root=tmp_path)
    monkeypatch.setattr("app.api.routers.mcp_connectors.mcp_runtime_service", lambda: service)
    client = TestClient(app)

    secret = client.post(
        "/api/mcp/connectors/rfem/secrets",
        json={"key": "dlubal_api_key", "value": "ak-secret"},
    )
    logs = client.get("/api/mcp/connectors/rfem/logs?lines=20")

    assert secret.status_code == 200
    assert secret.json()["configured"] is True
    assert logs.status_code == 200
    assert logs.json()["connector_id"] == "rfem"
```

- [ ] **Step 2: Run API tests to verify they fail**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_api.py -q
```

Expected: FAIL because routers/service are not implemented or not included.

- [ ] **Step 3: Implement runtime service**

Create `backend/app/mcp_runtime/service.py`:

```python
from __future__ import annotations

import asyncio
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.mcp_runtime.adapters.rfem import RfemAdapter
from app.mcp_runtime.adapters.remote_http import RemoteHttpAdapter
from app.mcp_runtime.catalog import build_catalog_revision, merge_discovered_capabilities
from app.mcp_runtime.manifest import load_connector_manifests
from app.mcp_runtime.models import CapabilityDescriptor, ConnectorManifest
from app.mcp_runtime.thread_settings import ThreadMcpSettingsStore


def default_runtime_root() -> Path:
    return Path(__file__).resolve().parents[3] / ".run" / "mcp-runtime"


class McpRuntimeService:
    def __init__(self, *, runtime_root: str | Path | None = None) -> None:
        self.runtime_root = Path(runtime_root) if runtime_root is not None else default_runtime_root()
        self.manifests = {manifest.id: manifest for manifest in load_connector_manifests()}
        self.thread_store = ThreadMcpSettingsStore(self.runtime_root / "runtime.sqlite")
        self.adapters = {
            "rfem": RfemAdapter(runtime_root=self.runtime_root),
            "remote_http": RemoteHttpAdapter(),
        }
        self._catalog_cache: dict[str, list[CapabilityDescriptor]] = {}

    def list_connectors(self) -> list[dict[str, Any]]:
        return [self.connector_view(manifest.id) for manifest in self.manifests.values()]

    def connector_view(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        adapter = self._adapter(manifest)
        status = adapter.status(manifest, {})
        capabilities = self._catalog_cache.get(connector_id, [])
        return {
            "connector_id": manifest.id,
            "display_name": manifest.display_name,
            "vendor": manifest.vendor,
            "runtime_type": manifest.runtime.kind,
            "transport": manifest.runtime.default_transport,
            "auth_modes": manifest.auth.modes,
            "display": manifest.display,
            "status": asdict(status),
            "profiles": list(manifest.profiles),
            "capability_counts": {
                "tools": len([item for item in capabilities if item.type == "tool"]),
                "resources": len([item for item in capabilities if item.type == "resource"]),
                "prompts": len([item for item in capabilities if item.type == "prompt"]),
            },
        }

    def catalog_revision(self) -> str:
        parts = [
            build_catalog_revision(manifest, self._catalog_cache.get(manifest.id, []))
            for manifest in self.manifests.values()
        ]
        return "-".join(parts) if parts else ""

    def capabilities(self, connector_id: str) -> dict[str, list[dict[str, Any]]]:
        capabilities = self._catalog_cache.get(connector_id, [])
        return {
            "tools": [asdict(item) for item in capabilities if item.type == "tool"],
            "resources": [asdict(item) for item in capabilities if item.type == "resource"],
            "prompts": [asdict(item) for item in capabilities if item.type == "prompt"],
        }

    def save_thread_settings(
        self,
        *,
        thread_id: str,
        catalog_revision: str,
        connectors: dict[str, dict[str, Any]],
    ):
        return self.thread_store.save(
            thread_id=thread_id,
            catalog_revision=catalog_revision,
            connectors=connectors,
        )

    def thread_settings(self, thread_id: str):
        return self.thread_store.get(thread_id)

    def write_secret(self, connector_id: str, key: str, value: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return self._adapter(manifest).write_secret(manifest, key, value)

    def start(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return asdict(self._adapter(manifest).start(manifest, {}))

    def stop(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return asdict(self._adapter(manifest).stop(manifest, {}))

    def restart(self, connector_id: str) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return asdict(self._adapter(manifest).restart(manifest, {}))

    async def discover(self, connector_id: str) -> dict[str, list[dict[str, Any]]]:
        manifest = self._manifest(connector_id)
        discovered = await self._adapter(manifest).discover(manifest, {})
        self._catalog_cache[connector_id] = merge_discovered_capabilities(manifest, discovered)
        return self.capabilities(connector_id)

    def logs(self, connector_id: str, lines: int) -> dict[str, Any]:
        manifest = self._manifest(connector_id)
        return self._adapter(manifest).logs(manifest, lines)

    def _manifest(self, connector_id: str) -> ConnectorManifest:
        try:
            return self.manifests[connector_id]
        except KeyError as exc:
            raise KeyError(f"Unknown connector: {connector_id}") from exc

    def _adapter(self, manifest: ConnectorManifest):
        if manifest.runtime.adapter == "rfem":
            return self.adapters["rfem"]
        return self.adapters["remote_http"]


def mcp_runtime_service() -> McpRuntimeService:
    return McpRuntimeService()
```

- [ ] **Step 4: Implement routers and include them**

Create `backend/app/api/routers/mcp_connectors.py`:

```python
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.mcp_runtime.service import mcp_runtime_service

router = APIRouter(prefix="/api/mcp/connectors", tags=["mcp-connectors"])


class SecretRequest(BaseModel):
    key: str
    value: str


@router.get("")
def list_connectors() -> dict[str, Any]:
    service = mcp_runtime_service()
    return {"catalog_revision": service.catalog_revision(), "items": service.list_connectors()}


@router.get("/{connector_id}")
def get_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().connector_view(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/secrets")
def save_secret(connector_id: str, request: SecretRequest) -> dict[str, Any]:
    try:
        return mcp_runtime_service().write_secret(connector_id, request.key, request.value)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{connector_id}/start")
def start_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().start(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/stop")
def stop_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().stop(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/restart")
def restart_connector(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().restart(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{connector_id}/discover")
async def discover_connector(connector_id: str) -> dict[str, Any]:
    try:
        return await mcp_runtime_service().discover(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{connector_id}/capabilities")
def connector_capabilities(connector_id: str) -> dict[str, Any]:
    try:
        return mcp_runtime_service().capabilities(connector_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{connector_id}/logs")
def connector_logs(
    connector_id: str,
    lines: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    try:
        return mcp_runtime_service().logs(connector_id, lines)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
```

Create `backend/app/api/routers/thread_mcp.py`:

```python
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.mcp_runtime.service import mcp_runtime_service

router = APIRouter(prefix="/api/threads", tags=["thread-mcp"])


class ThreadConnectorSettingsRequest(BaseModel):
    enabled: bool = False
    profile: str = "read_only"
    enabled_tools: list[str] = Field(default_factory=list)
    disabled_tools: list[str] = Field(default_factory=list)


class ThreadMcpSettingsRequest(BaseModel):
    catalog_revision: str = ""
    connectors: dict[str, ThreadConnectorSettingsRequest] = Field(default_factory=dict)


@router.get("/{thread_id}/mcp")
def get_thread_mcp_settings(thread_id: str) -> dict[str, Any]:
    return asdict(mcp_runtime_service().thread_settings(thread_id))


@router.put("/{thread_id}/mcp")
def put_thread_mcp_settings(
    thread_id: str,
    request: ThreadMcpSettingsRequest,
) -> dict[str, Any]:
    saved = mcp_runtime_service().save_thread_settings(
        thread_id=thread_id,
        catalog_revision=request.catalog_revision,
        connectors={
            connector_id: value.model_dump()
            for connector_id, value in request.connectors.items()
        },
    )
    return asdict(saved)
```

Modify `backend/app/api/app.py` imports and includes:

```python
from app.api.routers import (
    attachments,
    health,
    knowledge_admin,
    mcp_connectors,
    models,
    thread_capabilities,
    thread_mcp,
    thread_model_selection,
)

app.include_router(attachments.router)
app.include_router(health.router)
app.include_router(knowledge_admin.router)
app.include_router(mcp_connectors.router)
app.include_router(models.router)
app.include_router(thread_capabilities.router)
app.include_router(thread_mcp.router)
app.include_router(thread_model_selection.router)
```

- [ ] **Step 5: Run API tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_api.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit Task 4**

Run:

```bash
git add backend/app/mcp_runtime/service.py backend/app/api/routers/mcp_connectors.py backend/app/api/routers/thread_mcp.py backend/app/api/app.py backend/tests/test_mcp_runtime_api.py
git commit -m "feat: expose mcp runtime api"
```

Expected: commit contains runtime service, routers, and API tests.

---

### Task 5: RFEM Server Core Runtime, ToolResult, Auth, Locking, and Schema Cache

**Files:**
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/app_factory.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/settings.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/responses.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/rfem/session.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/rfem/locking.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/rfem/schema_resolver.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/rfem/object_codec.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/security/auth.py`
- Create: `backend/tests/test_rfem_mcp_server_runtime.py`
- Modify: `backend/app/integrations/dlubal/rfem_mcp_server/main.py`
- Modify: `backend/app/integrations/dlubal/rfem_mcp_server/__main__.py`

- [ ] **Step 1: Write failing RFEM server runtime tests**

Create `backend/tests/test_rfem_mcp_server_runtime.py`:

```python
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.rfem.locking import RFEMExecutionLock
from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


def _structured(result):
    return getattr(result, "structured_content", None) or getattr(result, "structuredContent", None)


def test_success_and_error_tool_results_are_structured():
    ok = success_result("health_check", "RFEM ready", data={"ready": True})
    error = error_result(
        "create_nodes",
        "RFEM 当前忙碌。",
        code="RFEM_BUSY",
        detail="Could not acquire lock.",
    )

    assert "RFEM ready" in str(ok.content)
    assert _structured(ok)["ok"] is True
    assert _structured(ok)["data"] == {"ready": True}
    assert _structured(error)["ok"] is False
    assert _structured(error)["error_code"] == "RFEM_BUSY"


def test_rfem_execution_lock_times_out_when_busy():
    lock = RFEMExecutionLock(wait_timeout_seconds=0.05)
    release = lock.acquire("first")
    try:
        with pytest.raises(TimeoutError, match="RFEM_BUSY"):
            lock.acquire("second")
    finally:
        release()


def test_settings_load_api_key_and_internal_token_from_environment(monkeypatch):
    monkeypatch.setenv("RFEM_API_KEY", "ak-env")
    monkeypatch.setenv("RFEM_MCP_INTERNAL_TOKEN", "token-env")

    settings = RFEMServerSettings.from_env()

    assert settings.api_key == "ak-env"
    assert settings.internal_token == "token-env"
    assert settings.require_auth is True
```

- [ ] **Step 2: Run RFEM runtime tests to verify they fail**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_rfem_mcp_server_runtime.py -q
```

Expected: FAIL because new RFEM modules do not exist.

- [ ] **Step 3: Implement settings and responses**

Create `backend/app/integrations/dlubal/rfem_mcp_server/settings.py`:

```python
from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_RFEM_EXE = r"C:\Program Files\Dlubal\RFEM 6\bin\RFEM6.exe"


def _bool_env(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class RFEMServerSettings:
    api_key: str
    api_key_name: str = "default"
    api_url: str = "localhost"
    internal_token: str | None = None
    host: str = "127.0.0.1"
    port: int = 8000
    path: str = "/mcp"
    transport: str = "streamable-http"
    rfem_exe: str = DEFAULT_RFEM_EXE
    require_auth: bool = True
    lock_wait_timeout_seconds: float = 15.0
    enable_script_tool: bool = False
    log_level: str = "INFO"

    @classmethod
    def from_env(cls) -> RFEMServerSettings:
        token = os.environ.get("RFEM_MCP_INTERNAL_TOKEN")
        return cls(
            api_key=os.environ.get("RFEM_API_KEY") or os.environ.get("API_KEY") or "",
            api_key_name=os.environ.get("RFEM_API_KEY_NAME") or "default",
            api_url=os.environ.get("RFEM_API_URL") or "localhost",
            internal_token=token,
            host=os.environ.get("RFEM_MCP_HOST") or "127.0.0.1",
            port=int(os.environ.get("RFEM_MCP_PORT") or "8000"),
            path=os.environ.get("RFEM_MCP_PATH") or "/mcp",
            transport=os.environ.get("RFEM_MCP_TRANSPORT") or "streamable-http",
            rfem_exe=os.environ.get("RFEM_EXE_PATH") or DEFAULT_RFEM_EXE,
            require_auth=_bool_env("RFEM_MCP_REQUIRE_AUTH", bool(token)),
            lock_wait_timeout_seconds=float(os.environ.get("RFEM_LOCK_WAIT_SECONDS") or "15"),
            enable_script_tool=_bool_env("RFEM_ENABLE_SCRIPT_TOOL", False),
            log_level=os.environ.get("RFEM_MCP_LOG_LEVEL") or "INFO",
        )
```

Create `backend/app/integrations/dlubal/rfem_mcp_server/responses.py`:

```python
from __future__ import annotations

from typing import Any


try:
    from fastmcp import ToolResult
except Exception:
    class ToolResult:  # type: ignore[no-redef]
        def __init__(
            self,
            content: str,
            structured_content: dict[str, Any] | None = None,
            meta: dict[str, Any] | None = None,
        ) -> None:
            self.content = content
            self.structured_content = structured_content or {}
            self.meta = meta or {}


def success_result(
    action: str,
    message: str,
    *,
    data: Any = None,
    warnings: list[dict[str, Any]] | None = None,
    meta: dict[str, Any] | None = None,
) -> ToolResult:
    return ToolResult(
        content=message,
        structured_content={
            "ok": True,
            "action": action,
            "data": data,
            "errors": [],
            "warnings": warnings or [],
        },
        meta=meta or {"connector_id": "rfem"},
    )


def error_result(
    action: str,
    message: str,
    *,
    code: str,
    detail: str,
    data: Any = None,
    meta: dict[str, Any] | None = None,
) -> ToolResult:
    return ToolResult(
        content=message,
        structured_content={
            "ok": False,
            "action": action,
            "error_code": code,
            "data": data,
            "errors": [{"code": code, "message": detail}],
            "warnings": [],
        },
        meta=meta or {"connector_id": "rfem"},
    )
```

- [ ] **Step 4: Implement execution lock and session**

Create `backend/app/integrations/dlubal/rfem_mcp_server/rfem/locking.py`:

```python
from __future__ import annotations

import threading
from collections.abc import Callable


class RFEMExecutionLock:
    def __init__(self, *, wait_timeout_seconds: float = 15.0) -> None:
        self._lock = threading.Lock()
        self.wait_timeout_seconds = wait_timeout_seconds

    def acquire(self, action: str) -> Callable[[], None]:
        acquired = self._lock.acquire(timeout=self.wait_timeout_seconds)
        if not acquired:
            raise TimeoutError(f"RFEM_BUSY: could not acquire RFEM lock for {action}")
        return self._lock.release
```

Create `backend/app/integrations/dlubal/rfem_mcp_server/rfem/session.py`:

```python
from __future__ import annotations

import threading
from typing import Any

from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


class RFEMSession:
    def __init__(self, settings: RFEMServerSettings, *, application_cls: type | None = None) -> None:
        self.settings = settings
        self.application_cls = application_cls
        self._app: Any = None
        self._lock = threading.Lock()

    def _application_class(self):
        if self.application_cls is not None:
            return self.application_cls
        from dlubal.api.rfem.application import Application

        return Application

    def get_active_app(self):
        with self._lock:
            if self._app is None:
                app_cls = self._application_class()
                self._app = app_cls(
                    api_key_name=self.settings.api_key_name,
                    api_key_value=self.settings.api_key,
                )
                return self._app
            try:
                self._app.get_application_info()
            except Exception:
                app_cls = self._application_class()
                self._app = app_cls(
                    api_key_name=self.settings.api_key_name,
                    api_key_value=self.settings.api_key,
                )
            return self._app

    @property
    def is_connected(self) -> bool:
        if self._app is None:
            return False
        try:
            self._app.get_application_info()
            return True
        except Exception:
            return False
```

Add empty package files:

```text
backend/app/integrations/dlubal/rfem_mcp_server/rfem/__init__.py
backend/app/integrations/dlubal/rfem_mcp_server/security/__init__.py
```

- [ ] **Step 5: Implement auth middleware**

Create `backend/app/integrations/dlubal/rfem_mcp_server/security/auth.py`:

```python
from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class InternalBearerAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, token: str | None, require_auth: bool = True) -> None:
        super().__init__(app)
        self.token = token
        self.require_auth = require_auth

    async def dispatch(self, request: Request, call_next):
        if not self.require_auth:
            return await call_next(request)
        expected = f"Bearer {self.token}" if self.token else ""
        supplied = request.headers.get("Authorization", "")
        if not expected:
            return JSONResponse({"detail": "RFEM MCP auth token is not configured."}, status_code=500)
        if supplied != expected:
            return JSONResponse({"detail": "Invalid RFEM MCP token."}, status_code=401)
        return await call_next(request)
```

- [ ] **Step 6: Run RFEM runtime tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_rfem_mcp_server_runtime.py -q
```

Expected: PASS for the first three runtime tests.

- [ ] **Step 7: Commit Task 5**

Run:

```bash
git add backend/app/integrations/dlubal/rfem_mcp_server backend/tests/test_rfem_mcp_server_runtime.py
git commit -m "feat: add rfem mcp runtime core"
```

Expected: commit contains RFEM settings/responses/lock/session/auth files and tests.

---

### Task 6: RFEM Tools, Resources, Prompts, and Friendly Modeling

**Files:**
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/__init__.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/lifecycle.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/schemas.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/objects.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/modeling.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/analysis.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/tools/script.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/resources/__init__.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/resources/status.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/resources/schemas.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/resources/model.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/prompts/__init__.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/prompts/workflows.py`
- Create: `backend/app/integrations/dlubal/rfem_mcp_server/security/script_sandbox.py`
- Modify: `backend/app/integrations/dlubal/rfem_mcp_server/app_factory.py`
- Modify: `backend/tests/test_rfem_mcp_server_runtime.py`

- [ ] **Step 1: Extend failing tests for app registration and friendly mapping**

Append to `backend/tests/test_rfem_mcp_server_runtime.py`:

```python
class FakeMCP:
    def __init__(self, name: str):
        self.name = name
        self.tools = {}
        self.resources = {}
        self.prompts = {}

    def tool(self, name_or_fn=None, **kwargs):
        def decorate(fn):
            self.tools[kwargs.get("name") or fn.__name__] = {"fn": fn, **kwargs}
            return fn
        return decorate(name_or_fn) if callable(name_or_fn) else decorate

    def resource(self, uri: str, **kwargs):
        def decorate(fn):
            self.resources[uri] = {"fn": fn, **kwargs}
            return fn
        return decorate

    def prompt(self, name_or_fn=None, **kwargs):
        def decorate(fn):
            self.prompts[kwargs.get("name") or fn.__name__] = {"fn": fn, **kwargs}
            return fn
        return decorate(name_or_fn) if callable(name_or_fn) else decorate


class FakeApplication:
    def __init__(self, **kwargs):
        self.calls = []

    def get_application_info(self):
        return {"name": "RFEM 6"}

    def create_model(self, name):
        self.calls.append(("create_model", name))

    def create_object(self, obj):
        self.calls.append(("create_object", obj))

    def plausibility_check(self):
        self.calls.append(("plausibility_check",))
        return "ok"


def test_create_app_registers_tools_resources_and_prompts(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "fastmcp", SimpleNamespace(FastMCP=FakeMCP))

    from app.integrations.dlubal.rfem_mcp_server.app_factory import create_app

    mcp = create_app(
        RFEMServerSettings(api_key="ak", internal_token="token"),
        application_cls=FakeApplication,
    )

    assert "health_check" in mcp.tools
    assert "create_nodes" in mcp.tools
    assert "calculate_all" in mcp.tools
    assert "run_rfem_script" not in mcp.tools
    assert "rfem://status" in mcp.resources
    assert "rfem_modeling_workflow" in mcp.prompts


def test_create_nodes_maps_friendly_fields(monkeypatch):
    from app.integrations.dlubal.rfem_mcp_server.tools.modeling import build_node_payloads

    payloads = build_node_payloads(
        [
            {
                "no": 1,
                "x": 0.0,
                "y": 2.0,
                "z": 3.0,
                "raw_overrides": {"comment": "start"},
            }
        ]
    )

    assert payloads == [
        {
            "no": 1,
            "coordinate_1": 0.0,
            "coordinate_2": 2.0,
            "coordinate_3": 3.0,
            "comment": "start",
        }
    ]
```

- [ ] **Step 2: Run RFEM registration tests to verify they fail**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_rfem_mcp_server_runtime.py -q
```

Expected: FAIL with missing `app_factory`, `tools.modeling`, resources, and prompts.

- [ ] **Step 3: Implement app factory and register modules**

Create `backend/app/integrations/dlubal/rfem_mcp_server/app_factory.py`:

```python
from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.rfem.locking import RFEMExecutionLock
from app.integrations.dlubal.rfem_mcp_server.rfem.session import RFEMSession
from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


def create_app(
    settings: RFEMServerSettings | None = None,
    *,
    application_cls: type | None = None,
):
    from fastmcp import FastMCP

    settings = settings or RFEMServerSettings.from_env()
    mcp = FastMCP("dlubal-rfem")
    session = RFEMSession(settings, application_cls=application_cls)
    execution_lock = RFEMExecutionLock(wait_timeout_seconds=settings.lock_wait_timeout_seconds)

    from app.integrations.dlubal.rfem_mcp_server.prompts.workflows import register_prompts
    from app.integrations.dlubal.rfem_mcp_server.resources.model import register_model_resources
    from app.integrations.dlubal.rfem_mcp_server.resources.schemas import register_schema_resources
    from app.integrations.dlubal.rfem_mcp_server.resources.status import register_status_resources
    from app.integrations.dlubal.rfem_mcp_server.tools.analysis import register_analysis_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import register_lifecycle_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.modeling import register_modeling_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.objects import register_object_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.schemas import register_schema_tools
    from app.integrations.dlubal.rfem_mcp_server.tools.script import register_script_tools

    register_lifecycle_tools(mcp, settings, session, execution_lock)
    register_schema_tools(mcp)
    register_object_tools(mcp, session, execution_lock)
    register_modeling_tools(mcp, session, execution_lock)
    register_analysis_tools(mcp, session, execution_lock)
    if settings.enable_script_tool:
        register_script_tools(mcp, session, execution_lock)
    register_status_resources(mcp, settings, session, execution_lock)
    register_schema_resources(mcp)
    register_model_resources(mcp, session)
    register_prompts(mcp)
    return mcp
```

Create `backend/app/integrations/dlubal/rfem_mcp_server/tools/__init__.py`, `resources/__init__.py`, and `prompts/__init__.py` as package markers.

- [ ] **Step 4: Implement lifecycle, schema, object, and analysis tool modules**

Create `backend/app/integrations/dlubal/rfem_mcp_server/tools/lifecycle.py`:

```python
from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result

READ = {"readOnlyHint": True, "destructiveHint": False}
WRITE = {"readOnlyHint": False, "destructiveHint": True}


def register_lifecycle_tools(mcp, settings, session, execution_lock) -> None:
    @mcp.tool(description="Returns RFEM MCP server health status.", annotations=READ)
    def health_check():
        return success_result(
            "health_check",
            "RFEM MCP server health returned.",
            data={
                "rfem_api_connected": session.is_connected,
                "busy": execution_lock._lock.locked(),
                "script_tool_available": settings.enable_script_tool,
                "auth_required": settings.require_auth,
            },
            meta={"connector_id": "rfem", "risk_level": "read"},
        )

    @mcp.tool(description="Start RFEM 6 if needed and connect to the RFEM API.", annotations=WRITE)
    def start_rfem():
        release = None
        try:
            release = execution_lock.acquire("start_rfem")
            session.get_active_app()
            return success_result(
                "start_rfem",
                "RFEM API connected.",
                data={"api_connected": True},
                meta={"connector_id": "rfem", "risk_level": "high"},
            )
        except TimeoutError as exc:
            return error_result("start_rfem", "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
        except Exception as exc:
            return error_result("start_rfem", "RFEM API 连接失败。", code="RFEM_API_UNAVAILABLE", detail=str(exc))
        finally:
            if release is not None:
                release()
```

Create minimal `tools/schemas.py`, `tools/objects.py`, and `tools/analysis.py` with registered functions using `success_result` / `error_result`, then move existing schema/object logic from `server.py` into these files. Keep public tool names unchanged.

The object write wrapper must use this pattern:

```python
def _with_rfem_lock(action: str, execution_lock, fn):
    release = None
    try:
        release = execution_lock.acquire(action)
        return fn()
    except TimeoutError as exc:
        return error_result(action, "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
    except Exception as exc:
        return error_result(action, "RFEM 操作失败。", code="RFEM_OPERATION_FAILED", detail=str(exc))
    finally:
        if release is not None:
            release()
```

`analysis.py` must register:

```text
plausibility_check
generate_mesh
calculate_all
has_results
get_result_table
```

and must mark `has_results` / `get_result_table` as `READ`, the other three as `WRITE`.

- [ ] **Step 5: Implement friendly modeling field mapping**

Create `backend/app/integrations/dlubal/rfem_mcp_server/tools/modeling.py`:

```python
from __future__ import annotations

from typing import Any

from app.integrations.dlubal.rfem_mcp_server.responses import error_result, success_result
from app.integrations.dlubal.rfem_mcp_server.tools.lifecycle import WRITE

_NODE_CORE_FIELDS = {"no", "coordinate_1", "coordinate_2", "coordinate_3"}


def _merge_overrides(base: dict[str, Any], raw_overrides: dict[str, Any] | None, blocked: set[str]) -> dict[str, Any]:
    result = dict(base)
    for key, value in dict(raw_overrides or {}).items():
        if key in blocked:
            raise ValueError(f"raw_overrides cannot override core field: {key}")
        result[key] = value
    return result


def build_node_payloads(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payloads: list[dict[str, Any]] = []
    for item in nodes:
        base = {
            "no": item["no"],
            "coordinate_1": item["x"],
            "coordinate_2": item.get("y", 0.0),
            "coordinate_3": item.get("z", 0.0),
        }
        payloads.append(_merge_overrides(base, item.get("raw_overrides"), _NODE_CORE_FIELDS))
    return payloads


def register_modeling_tools(mcp, session, execution_lock) -> None:
    @mcp.tool(description="Create RFEM nodes from friendly x/y/z fields.", annotations=WRITE)
    def create_nodes(nodes: list[dict[str, Any]]):
        try:
            payloads = build_node_payloads(nodes)
        except Exception as exc:
            return error_result(
                "create_nodes",
                "节点参数校验失败。",
                code="RFEM_SCHEMA_VALIDATION_FAILED",
                detail=str(exc),
            )
        release = None
        try:
            release = execution_lock.acquire("create_nodes")
            app = session.get_active_app()
            for payload in payloads:
                app.create_object(payload)
            return success_result(
                "create_nodes",
                f"已创建 {len(payloads)} 个 RFEM 节点。",
                data={"created": [item["no"] for item in payloads]},
                meta={"connector_id": "rfem", "risk_level": "high"},
            )
        except TimeoutError as exc:
            return error_result("create_nodes", "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
        except Exception as exc:
            return error_result("create_nodes", "创建 RFEM 节点失败。", code="RFEM_OPERATION_FAILED", detail=str(exc))
        finally:
            if release is not None:
                release()

    def _register_payload_tool(tool_name: str, payload_builder):
        @mcp.tool(name=tool_name, description=f"Create RFEM objects for {tool_name}.", annotations=WRITE)
        def create_payload_tool(items: list[dict[str, Any]]):
            try:
                payloads = payload_builder(items)
            except Exception as exc:
                return error_result(
                    tool_name,
                    f"{tool_name} 参数校验失败。",
                    code="RFEM_SCHEMA_VALIDATION_FAILED",
                    detail=str(exc),
                )
            release = None
            try:
                release = execution_lock.acquire(tool_name)
                app = session.get_active_app()
                for payload in payloads:
                    app.create_object(payload)
                return success_result(
                    tool_name,
                    f"{tool_name} 已创建 {len(payloads)} 个对象。",
                    data={"created": [payload.get("no") for payload in payloads]},
                    meta={"connector_id": "rfem", "risk_level": "high"},
                )
            except TimeoutError as exc:
                return error_result(tool_name, "RFEM 当前忙碌。", code="RFEM_BUSY", detail=str(exc))
            except Exception as exc:
                return error_result(tool_name, f"{tool_name} 执行失败。", code="RFEM_OPERATION_FAILED", detail=str(exc))
            finally:
                if release is not None:
                    release()

    _register_payload_tool("create_material", lambda items: [_merge_overrides({"no": item["no"], "name": item["name"]}, item.get("raw_overrides"), {"no", "name"}) for item in items])
    _register_payload_tool("create_cross_section", lambda items: [_merge_overrides({"no": item["no"], "name": item["name"], "material": item["material_no"]}, item.get("raw_overrides"), {"no", "name", "material"}) for item in items])
    _register_payload_tool("create_lines", lambda items: [_merge_overrides({"no": item["no"], "definition_nodes": [item["start_node"], item["end_node"]]}, item.get("raw_overrides"), {"no", "definition_nodes"}) for item in items])
    _register_payload_tool("create_members", lambda items: [_merge_overrides({"no": item["no"], "line": item["line_no"], "cross_section_start": item["cross_section_no"]}, item.get("raw_overrides"), {"no", "line", "cross_section_start"}) for item in items])
    _register_payload_tool("create_nodal_supports", lambda items: [_merge_overrides({"no": item["no"], "nodes": item["node_nos"]}, item.get("raw_overrides"), {"no", "nodes"}) for item in items])
    _register_payload_tool("create_static_analysis_settings", lambda items: [_merge_overrides({"no": item["no"], "analysis_type": item["analysis_type"]}, item.get("raw_overrides"), {"no", "analysis_type"}) for item in items])
    _register_payload_tool("create_load_case", lambda items: [_merge_overrides({"no": item["no"], "name": item["name"], "static_analysis_settings": item["static_analysis_settings_no"], "to_solve": item.get("to_solve", True)}, item.get("raw_overrides"), {"no", "name", "static_analysis_settings"}) for item in items])
    _register_payload_tool("create_member_loads", lambda items: [_merge_overrides({"no": item["no"], "members": item["member_nos"], "load_case": item["load_case_no"], "load_type": item["load_type"], "load_distribution": item["load_distribution"], "load_direction": item["load_direction"], "magnitude": item["magnitude"]}, item.get("raw_overrides"), {"no", "members", "load_case", "load_type", "load_distribution", "load_direction", "magnitude"}) for item in items])
```

The `_register_payload_tool` helper gives every friendly tool the same lock, validation, success, and error behavior while keeping each field mapping explicit in the registration table.

- [ ] **Step 6: Implement resources and prompts**

Create `backend/app/integrations/dlubal/rfem_mcp_server/resources/status.py`:

```python
from __future__ import annotations


def register_status_resources(mcp, settings, session, execution_lock) -> None:
    @mcp.resource("rfem://status")
    def rfem_status() -> dict:
        return {
            "rfem_api_connected": session.is_connected,
            "busy": execution_lock._lock.locked(),
            "script_tool_available": settings.enable_script_tool,
            "auth_required": settings.require_auth,
        }
```

Create `backend/app/integrations/dlubal/rfem_mcp_server/prompts/workflows.py`:

```python
from __future__ import annotations


def register_prompts(mcp) -> None:
    @mcp.prompt(name="rfem_modeling_workflow")
    def rfem_modeling_workflow() -> str:
        return (
            "Plan RFEM modeling in this order: inspect schemas, create materials and "
            "cross-sections, create nodes, create lines, create members, add supports, "
            "add load cases and loads, run plausibility_check, then calculate_all."
        )

    @mcp.prompt(name="rfem_schema_first_workflow")
    def rfem_schema_first_workflow(object_name: str = "") -> str:
        return (
            f"Before writing RFEM object {object_name or 'data'}, call list_dlubal_api_files "
            "and get_pydantic_schema. Do not guess enum values or list element types."
        )

    @mcp.prompt(name="rfem_safe_edit_checklist")
    def rfem_safe_edit_checklist() -> str:
        return "Read existing objects before updates, summarize intended changes, wait for approval, then execute."

    @mcp.prompt(name="rfem_script_generation_rules")
    def rfem_script_generation_rules() -> str:
        return "Prefer structured tools. Use scripts only as an approved escape hatch with no imports or file/system access."
```

Create `resources/schemas.py` and `resources/model.py` with `rfem://schemas`, `rfem://schema/{path}`, and `rfem://current-model` resources returning dictionaries.

- [ ] **Step 7: Run RFEM server tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_rfem_mcp_server_runtime.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit Task 6**

Run:

```bash
git add backend/app/integrations/dlubal/rfem_mcp_server backend/tests/test_rfem_mcp_server_runtime.py
git commit -m "feat: modularize rfem mcp server"
```

Expected: commit contains RFEM tool/resource/prompt modules and tests.

---

### Task 7: LangGraph Runtime Integration, Status Tools, Skill Injection, and Audit

**Files:**
- Create: `backend/app/mcp_runtime/tools.py`
- Create: `backend/skills/dlubal-rfem/SKILL.md`
- Create: `backend/tests/test_mcp_runtime_langgraph.py`
- Modify: `backend/app/agent/tools/mcp.py`
- Modify: `backend/app/agent/tools/registry.py`
- Modify: `backend/app/agent/tools/hooks.py`
- Modify: `backend/app/agent/prompting.py`
- Modify: `backend/app/agent/nodes.py`
- Modify: `backend/app/agent/graph.py`

- [ ] **Step 1: Write failing LangGraph integration tests**

Create `backend/tests/test_mcp_runtime_langgraph.py`:

```python
from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.tools import StructuredTool

from app.agent.tools.mcp import McpToolProvider
from app.agent.tools.registry import describe_tool
from app.mcp_runtime.tools import build_mcp_runtime_status_tools


def _tool(name: str):
    tool = StructuredTool.from_function(
        func=lambda value="": value,
        name=name,
        description=f"{name} description",
    )
    tool.metadata = {"connector_id": "rfem", "mcp_tool_name": name}
    return tool


def test_status_tools_are_read_only_and_default_enabled():
    tools = build_mcp_runtime_status_tools(SimpleNamespace(list_connectors=lambda: []))
    descriptors = [describe_tool(tool) for tool in tools]

    assert [tool.name for tool in tools] == [
        "mcp_list_connectors",
        "mcp_get_connector_status",
        "mcp_get_thread_settings",
    ]
    assert all(descriptor.read_only for descriptor in descriptors)
    assert all(descriptor.enabled_by_default for descriptor in descriptors)


def test_mcp_tool_provider_filters_new_snapshot_shape(monkeypatch):
    async def fake_load_tools_for_connectors(settings, connector_ids):
        return [_tool("mcp__rfem__health_check"), _tool("mcp__rfem__create_nodes")]

    monkeypatch.setattr(
        "app.agent.tools.mcp.load_tools_for_connectors",
        fake_load_tools_for_connectors,
        raising=False,
    )
    provider = McpToolProvider(SimpleNamespace())

    tools = asyncio.run(
        provider.tools_for_state(
            {
                "mcp": {
                    "catalog_revision": "rev",
                    "enabled_connectors": ["rfem"],
                    "enabled_tools": ["mcp__rfem__health_check"],
                }
            }
        )
    )

    assert [tool.name for tool in tools] == ["mcp__rfem__health_check"]


def test_mcp_descriptor_marks_high_risk_tools_for_confirmation():
    tool = _tool("mcp__rfem__create_nodes")
    tool.metadata = {
        "connector_id": "rfem",
        "mcp_tool_name": "create_nodes",
        "risk_level": "high",
        "requires_confirmation": True,
        "profile": "model_editing",
    }

    descriptor = describe_tool(tool)

    assert descriptor.source == "mcp"
    assert descriptor.group == "rfem"
    assert descriptor.risk_level == "high"
    assert descriptor.requires_confirmation is True
```

- [ ] **Step 2: Run LangGraph integration test to verify it fails**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_langgraph.py -q
```

Expected: FAIL because status tools and new provider shape are not implemented.

- [ ] **Step 3: Implement MCP runtime status tools**

Create `backend/app/mcp_runtime/tools.py`:

```python
from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import StructuredTool
from langgraph.prebuilt import InjectedState
from typing_extensions import Annotated


def build_mcp_runtime_status_tools(service: Any) -> list[StructuredTool]:
    def mcp_list_connectors() -> str:
        """List MCP connectors configured in OpenDesign."""

        return json.dumps({"items": service.list_connectors()}, ensure_ascii=False)

    def mcp_get_connector_status(connector_id: str) -> str:
        """Return status for one MCP connector."""

        return json.dumps(service.connector_view(connector_id), ensure_ascii=False)

    def mcp_get_thread_settings(state: Annotated[dict[str, Any], InjectedState]) -> str:
        """Return MCP settings snapshot for this LangGraph thread."""

        return json.dumps({"mcp": state.get("mcp") or {}}, ensure_ascii=False)

    result = [
        StructuredTool.from_function(mcp_list_connectors, name="mcp_list_connectors"),
        StructuredTool.from_function(mcp_get_connector_status, name="mcp_get_connector_status"),
        StructuredTool.from_function(mcp_get_thread_settings, name="mcp_get_thread_settings"),
    ]
    for tool in result:
        tool.metadata = {
            "source": "mcp_runtime",
            "readOnlyHint": True,
            "risk_level": "read",
            "enabled_by_default": True,
        }
    return result
```

- [ ] **Step 4: Update `McpToolProvider` to use new snapshot**

Modify `backend/app/agent/tools/mcp.py`:

```python
async def load_tools_for_connectors(settings: AppSettings, connector_ids: list[str]) -> list[BaseTool]:
    from app.mcp_runtime.service import mcp_runtime_service

    service = mcp_runtime_service()
    tools: list[BaseTool] = []
    from langchain_mcp_adapters.client import MultiServerMCPClient

    client_servers = {
        connector_id: service._adapter(service._manifest(connector_id)).build_client_config(
            service._manifest(connector_id),
            {},
        )
        for connector_id in connector_ids
    }
    if not client_servers:
        return []
    client = MultiServerMCPClient(client_servers)
    for connector_id in connector_ids:
        for tool in await client.get_tools(server_name=connector_id):
            if isinstance(tool, BaseTool):
                tools.append(canonicalize_mcp_tool(tool, connector_id))
    return tools
```

Update `McpToolProvider.tools_for_state` to read:

```python
snapshot = _state_mcp_snapshot(state)
server_names = tuple(str(name) for name in snapshot.get("enabled_connectors") or [])
enabled_tools = {str(name) for name in snapshot.get("enabled_tools") or []}
```

and to call `load_tools_for_connectors(self.settings, list(server_names))`.

- [ ] **Step 5: Add RFEM skill file and prompt injection support**

Create `backend/skills/dlubal-rfem/SKILL.md`:

```markdown
---
name: dlubal-rfem
description: Dlubal RFEM schema-first modeling, safe edit, and script usage rules.
---

# Dlubal RFEM Skill

Use RFEM tools schema-first. Before creating or updating RFEM objects, inspect available schema names and load the exact pydantic schema for the object type.

For read-only tasks, use `health_check`, `list_dlubal_api_files`, `get_pydantic_schema`, `get_object_id_list`, `get_object`, `get_object_list`, `has_results`, and `get_result_table`.

For model editing tasks, read the current objects before changing them. Prefer friendly modeling tools for materials, cross-sections, nodes, lines, members, supports, load cases, and member loads. Use generic CRUD only when the friendly tool does not cover the object type.

Dlubal protobuf list fields such as `definition_nodes`, `nodes`, `members`, and `member_nos` must be integer lists, not strings. Enum values must use exact Dlubal enum labels from the schema.

All write, delete, mesh, calculation, and script tools require user approval. Explain the intended change before the tool call.

Use `run_rfem_script` only as an approved escape hatch. Prefer structured tools. Do not import modules, read or write files, access the operating system, or execute dynamic Python.
```

Modify `backend/app/agent/prompting.py` so `assemble_system_prompt` reads `state["mcp"]["skill_injections"]` and adds a concise system block:

```python
skill_injections = []
raw_mcp = context.state.get("mcp")
if isinstance(raw_mcp, dict):
    skill_injections = list(raw_mcp.get("skill_injections") or [])
if skill_injections:
    sections.append(
        SystemMessage(
            name="mcp_skill_injections",
            content=(
                "已启用 MCP 专用技能摘要：\n"
                + "\n".join(
                    f"- {item.get('name')}: injection={item.get('level')}"
                    for item in skill_injections
                    if isinstance(item, dict)
                )
                + "\n当任务需要完整规则时，调用 load_skill 精确加载对应技能。"
            ),
        )
    )
```

- [ ] **Step 6: Update registry and hooks metadata handling**

Modify `backend/app/agent/tools/registry.py` MCP descriptor logic so metadata keys `risk_level`, `requires_confirmation`, `enabled_by_default`, `profile`, `connector_id` are preserved. Ensure high risk always implies `requires_confirmation=True`.

Modify `backend/app/agent/tools/hooks.py` audit calls to import `app.mcp_runtime.audit.McpAuditStore` through graph setup, and include:

```python
profile = getattr(context.descriptor, "profile", None) or context.args.get("_profile")
canonical_name = context.tool_name
risk_level = context.risk_level or "high"
approval_status = "approved" if context.requires_confirmation else "not_required"
```

Use these fields in `record_started`.

- [ ] **Step 7: Run LangGraph integration tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_langgraph.py backend/tests/test_tool_registry.py backend/tests/test_tool_hooks.py -q
```

Expected: PASS.

- [ ] **Step 8: Commit Task 7**

Run:

```bash
git add backend/app/mcp_runtime/tools.py backend/skills/dlubal-rfem backend/app/agent/tools/mcp.py backend/app/agent/tools/registry.py backend/app/agent/tools/hooks.py backend/app/agent/prompting.py backend/app/agent/nodes.py backend/app/agent/graph.py backend/tests/test_mcp_runtime_langgraph.py
git commit -m "feat: wire mcp runtime into langgraph"
```

Expected: commit contains LangGraph runtime integration, RFEM skill, and tests.

---

### Task 8: Frontend Connector API Paths and Profile Settings

**Files:**
- Modify: `src/features/connectors/api.ts`
- Modify: `src/features/connectors/types.ts`
- Modify: `src/features/connectors/pages/ConnectorsPage.tsx`
- Modify: `src/features/chat/components/McpThreadDialog.tsx`
- Modify: `src/features/chat/ChatLayout.tsx`
- Modify: `src/test/chat-mcp-dialog.test.tsx`
- Modify: `src/test/connectors-ui.test.tsx`

- [ ] **Step 1: Write failing frontend API expectations**

Modify `src/test/chat-mcp-dialog.test.tsx` mock URLs:

```ts
if (url.endsWith("/api/mcp/connectors") && method === "GET") {
  return jsonResponse({
    catalog_revision: "test-revision",
    items: [
      {
        connector_id: "mock",
        display_name: "Mock MCP",
        vendor: "OpenDesign",
        runtime_type: "local_http",
        transport: "streamable-http",
        auth_modes: ["none"],
        profiles: ["read_only", "model_editing"],
        display: {},
        status: {
          connector_id: "mock",
          ready: true,
          running: true,
          auth_required: false,
          status: "ready",
        },
        capability_counts: { tools: 2, resources: 1, prompts: 1 },
      },
    ],
  });
}

if (url.includes("/api/threads/") && url.endsWith("/mcp") && method === "PUT") {
  const savedSettings = JSON.parse(String(init?.body ?? "{}"));
  expect(savedSettings.connectors.mock.profile).toBe("read_only");
}
```

Update expected saved payloads to:

```ts
{
  catalog_revision: "test-revision",
  connectors: {
    mock: {
      enabled: true,
      profile: "read_only",
      enabled_tools: ["mcp__mock__search_catalog"],
      disabled_tools: ["mcp__mock__create_design_item"],
    },
  },
}
```

- [ ] **Step 2: Run frontend tests to verify they fail**

Run:

```bash
npm test -- --run src/test/chat-mcp-dialog.test.tsx src/test/connectors-ui.test.tsx
```

Expected: FAIL because frontend still calls `/api/mcp/extensions/...` and old thread settings shape.

- [ ] **Step 3: Update frontend types**

Modify `src/features/connectors/types.ts`:

```ts
export type ThreadConnectorMcpSettings = {
  enabled: boolean;
  profile: string;
  enabled_tools: string[];
  disabled_tools: string[];
};

export type ThreadMcpSettings = {
  catalog_revision?: string;
  thread_id: string;
  connectors: Record<string, ThreadConnectorMcpSettings>;
  updated_at: string;
};
```

Extend `McpConnector`:

```ts
profiles?: string[];
```

- [ ] **Step 4: Update frontend API paths**

Modify `src/features/connectors/api.ts`:

```ts
export async function fetchMcpConnectors(): Promise<McpConnector[]> {
  const data = await requestJson<{ catalog_revision?: string; items: McpConnector[] }>(
    "/api/mcp/connectors",
  );
  return data.items;
}

export async function fetchMcpCapabilities(id: string): Promise<McpCapabilityCatalog> {
  return requestJson<McpCapabilityCatalog>(
    `/api/mcp/connectors/${encodeURIComponent(id)}/capabilities`,
  );
}

export async function fetchThreadMcpSettings(threadId: string): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/threads/${encodeURIComponent(threadId)}/mcp`,
  );
}

export async function saveThreadMcpSettings(
  threadId: string,
  settings: Pick<ThreadMcpSettings, "catalog_revision" | "connectors">,
): Promise<ThreadMcpSettings> {
  return requestJson<ThreadMcpSettings>(
    `/api/threads/${encodeURIComponent(threadId)}/mcp`,
    { method: "PUT", body: JSON.stringify(settings) },
  );
}
```

Add lifecycle functions:

```ts
export async function startMcpConnector(id: string): Promise<McpConnectorStatus> {
  return requestJson<McpConnectorStatus>(`/api/mcp/connectors/${encodeURIComponent(id)}/start`, {
    method: "POST",
  });
}

export async function stopMcpConnector(id: string): Promise<McpConnectorStatus> {
  return requestJson<McpConnectorStatus>(`/api/mcp/connectors/${encodeURIComponent(id)}/stop`, {
    method: "POST",
  });
}

export async function discoverMcpConnector(id: string): Promise<McpCapabilityCatalog> {
  return requestJson<McpCapabilityCatalog>(`/api/mcp/connectors/${encodeURIComponent(id)}/discover`, {
    method: "POST",
  });
}

export async function fetchMcpConnectorLogs(id: string, lines = 200): Promise<{
  connector_id: string;
  server_log: string[];
  runtime_log: string[];
}> {
  return requestJson(`/api/mcp/connectors/${encodeURIComponent(id)}/logs?lines=${lines}`);
}
```

- [ ] **Step 5: Update dialog save/load logic**

In `src/features/chat/components/McpThreadDialog.tsx`, replace old settings helpers with:

```ts
function emptySettings(threadId: string): ThreadMcpSettings {
  return {
    catalog_revision: "",
    thread_id: threadId,
    connectors: {},
    updated_at: "",
  };
}

function enabledToolNames(settings: ThreadMcpSettings, connectorId: string): string[] {
  return settings.connectors[connectorId]?.enabled_tools ?? [];
}

function disabledToolNames(settings: ThreadMcpSettings, connectorId: string): string[] {
  return settings.connectors[connectorId]?.disabled_tools ?? [];
}
```

When saving, send:

```ts
await saveThreadMcpSettings(threadId, {
  catalog_revision: settings.catalog_revision ?? "",
  connectors: settings.connectors,
});
```

When enabling a connector, initialize:

```ts
connectors: {
  ...current.connectors,
  [connectorId]: {
    enabled: true,
    profile: connector.profiles?.[0] ?? "read_only",
    enabled_tools: defaultToolNames(catalog),
    disabled_tools: connectorToolNames(catalog).filter(
      (toolName) => !defaultToolNames(catalog).includes(toolName),
    ),
  },
}
```

- [ ] **Step 6: Update ChatLayout MCP snapshot fallback**

Modify `src/features/chat/ChatLayout.tsx`:

```ts
function mcpSnapshotFromSettings(settings: ThreadMcpSettings | null): AgentStateMcpSnapshot {
  if (!settings) {
    return { enabled_connectors: [], enabled_tools: [], catalog_revision: "" };
  }
  const enabledConnectors = Object.entries(settings.connectors)
    .filter(([, value]) => value.enabled)
    .map(([connectorId]) => connectorId);
  const enabledTools = Object.values(settings.connectors).flatMap((value) =>
    value.enabled ? value.enabled_tools : [],
  );
  return {
    enabled_connectors: enabledConnectors,
    enabled_tools: enabledTools,
    catalog_revision: settings.catalog_revision ?? "",
  };
}
```

- [ ] **Step 7: Update connectors page lifecycle controls**

In `src/features/connectors/pages/ConnectorsPage.tsx`, import lifecycle APIs and add Start / Stop / Discover / Logs buttons. Button handlers must call the API and then `refreshConnectors()`.

Use labels:

```text
启动
停止
重新发现
查看日志
```

Display logs in a simple `<pre>` section inside the connector detail panel.

- [ ] **Step 8: Run frontend tests**

Run:

```bash
npm test -- --run src/test/chat-mcp-dialog.test.tsx src/test/connectors-ui.test.tsx
```

Expected: PASS.

- [ ] **Step 9: Commit Task 8**

Run:

```bash
git add src/features/connectors src/features/chat/components/McpThreadDialog.tsx src/features/chat/ChatLayout.tsx src/test/chat-mcp-dialog.test.tsx src/test/connectors-ui.test.tsx
git commit -m "feat: update mcp connector frontend"
```

Expected: commit contains frontend API/path/profile updates and tests.

---

### Task 9: Delete Old MCP Modules and Update Remaining Imports

**Files:**
- Delete: `backend/app/mcp_connectors/`
- Delete: `backend/app/mcp_extensions/`
- Delete: old MCP extension/connector tests listed in File Structure.
- Modify: any remaining imports found by search.

- [ ] **Step 1: Search for old imports and paths**

Run:

```bash
Get-ChildItem -Recurse -File backend,src | Select-String -Pattern "mcp_extensions","mcp_connectors","/api/mcp/extensions" -CaseSensitive:$false | Select-Object Path,LineNumber,Line
```

Expected: output lists old modules/tests/frontend references.

- [ ] **Step 2: Remove old modules and tests**

Use native PowerShell removal after verifying paths are within `D:\AI\Opendesign`:

```bash
Remove-Item -Recurse -Force -LiteralPath "D:\AI\Opendesign\backend\app\mcp_connectors"
Remove-Item -Recurse -Force -LiteralPath "D:\AI\Opendesign\backend\app\mcp_extensions"
Remove-Item -Force -LiteralPath "D:\AI\Opendesign\backend\tests\test_mcp_connectors.py"
Remove-Item -Force -LiteralPath "D:\AI\Opendesign\backend\tests\test_mcp_extensions_api.py"
Remove-Item -Force -LiteralPath "D:\AI\Opendesign\backend\tests\test_mcp_extensions_audit.py"
Remove-Item -Force -LiteralPath "D:\AI\Opendesign\backend\tests\test_mcp_extensions_manifest.py"
Remove-Item -Force -LiteralPath "D:\AI\Opendesign\backend\tests\test_mcp_extensions_runtime.py"
```

- [ ] **Step 3: Replace remaining references**

For any source import still pointing to old modules, replace with `app.mcp_runtime`. Known expected replacements:

```text
app.mcp_extensions.audit.McpAuditStore -> app.mcp_runtime.audit.McpAuditStore
app.mcp_extensions.service.McpExtensionService -> app.mcp_runtime.service.McpRuntimeService
app.mcp_connectors.service.ConnectorService -> app.mcp_runtime.service.McpRuntimeService
```

If a stale reference is inside docs or old committed plans, leave it unchanged unless it is an active runbook or current architecture document.

- [ ] **Step 4: Verify old imports are gone from active code**

Run:

```bash
Get-ChildItem -Recurse -File backend/app src | Select-String -Pattern "mcp_extensions","mcp_connectors","/api/mcp/extensions" -CaseSensitive:$false | Select-Object Path,LineNumber,Line
```

Expected: no output.

- [ ] **Step 5: Run focused backend and frontend tests**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_runtime_manifest.py backend/tests/test_mcp_runtime_stores.py backend/tests/test_mcp_runtime_adapters.py backend/tests/test_mcp_runtime_api.py backend/tests/test_mcp_runtime_langgraph.py backend/tests/test_rfem_mcp_server_runtime.py -q
npm test -- --run src/test/chat-mcp-dialog.test.tsx src/test/connectors-ui.test.tsx
```

Expected: PASS.

- [ ] **Step 6: Commit Task 9**

Run:

```bash
git add -A backend/app/mcp_connectors backend/app/mcp_extensions backend/tests src/features src/test backend/app src/features
git status --short
git commit -m "refactor: remove legacy mcp connector modules"
```

Expected: commit includes old module/test deletions and remaining import replacements.

---

### Task 10: Full Verification and Documentation Updates

**Files:**
- Modify: `docs/architecture/backend.md`
- Modify: `docs/reference/configuration.md`
- Modify: `docs/CHANGELOG.md`
- Modify: `docs/superpowers/plans/2026-06-10-rfem-mcp-runtime-redesign.md` only if verification findings require exact command updates.

- [ ] **Step 1: Update backend architecture docs**

In `docs/architecture/backend.md`, add a section:

```markdown
### MCP Runtime

OpenDesign MCP connectors are managed by `backend/app/mcp_runtime`. The runtime loads connector manifests, starts local HTTP connector processes, discovers MCP tools/resources/prompts, resolves thread profiles into enabled tool allowlists, exposes read-only MCP status tools to the agent, and records MCP tool audit rows.

RFEM is the first local HTTP connector. Its FastMCP server lives under `backend/app/integrations/dlubal/rfem_mcp_server` and exposes RFEM tools/resources/prompts. The runtime owns OpenDesign-specific behavior such as profiles, strict high-risk approval, logs, secrets, and thread settings.
```

- [ ] **Step 2: Update configuration docs**

In `docs/reference/configuration.md`, document:

```markdown
### MCP Runtime Paths

- Runtime DB: `.run/mcp-runtime/runtime.sqlite`
- Audit DB: `.run/mcp-runtime/audit.sqlite`
- Secrets: `.run/mcp-runtime/secrets`
- Logs: `.run/mcp-runtime/logs/{connector_id}/server.log` and `runtime.log`

### RFEM Connector Secrets

The RFEM connector stores the Dlubal API key in the MCP runtime secret store. At process start the runtime injects `RFEM_API_KEY`, `RFEM_API_KEY_NAME`, and `RFEM_MCP_INTERNAL_TOKEN` into the RFEM MCP server environment.
```

- [ ] **Step 3: Update changelog**

In `docs/CHANGELOG.md`, add an unreleased entry:

```markdown
- 重构 MCP connector 运行时：新增 `backend/app/mcp_runtime`，以 `/api/mcp/connectors` 和 `/api/threads/{thread_id}/mcp` 取代旧 `mcp_connectors` / `mcp_extensions`。
- RFEM MCP server 模块化为 FastMCP tools/resources/prompts，并加入 profile、skill 注入、严格审批、结构化 ToolResult、日志和审计。
```

- [ ] **Step 4: Run full backend test suite**

Run:

```bash
backend\.venv\Scripts\python.exe -m pytest backend/tests -q
```

Expected: PASS.

- [ ] **Step 5: Run full frontend test suite**

Run:

```bash
npm test -- --run
```

Expected: PASS.

- [ ] **Step 6: Run lint/type/build checks available in package scripts**

Run:

```bash
npm run build
```

Expected: PASS and Vite build output generated.

If the repository has a Python lint/type command in project scripts, run it and record the exact command and result in the final implementation summary.

- [ ] **Step 7: Final search for stale API paths**

Run:

```bash
Get-ChildItem -Recurse -File backend/app src docs | Select-String -Pattern "/api/mcp/extensions","mcp_extensions","mcp_connectors" -CaseSensitive:$false | Select-Object Path,LineNumber,Line
```

Expected: active code has no old references. Historical docs under `docs/superpowers/plans` may mention old names as past plans.

- [ ] **Step 8: Commit Task 10**

Run:

```bash
git add docs/architecture/backend.md docs/reference/configuration.md docs/CHANGELOG.md docs/superpowers/plans/2026-06-10-rfem-mcp-runtime-redesign.md
git commit -m "docs: document mcp runtime architecture"
```

Expected: commit contains documentation updates only.

---

## Self-Review

Spec coverage:

- New `backend/app/mcp_runtime`: Tasks 1-4.
- Direct replacement and deletion of old modules: Task 9.
- `/api/mcp/connectors` and `/api/threads/{thread_id}/mcp`: Task 4 and Task 8.
- `local_http` and `remote_http`: Task 3.
- RFEM adapter startup, secrets, logs, discovery client config: Task 3 and Task 4.
- RFEM server ToolResult, single lock, auth, schema cache foundation: Task 5.
- RFEM tools/resources/prompts and friendly modeling: Task 6.
- Profiles, strict high-risk approval, tool filtering: Task 1, Task 3, Task 7, Task 8.
- RFEM skill and automatic injection: Task 7.
- Audit store and hook integration: Task 2 and Task 7.
- Frontend API path/profile updates: Task 8.
- Unit and FastMCP-style in-process tests: Tasks 1-7.
- Full verification and docs: Task 10.

Placeholder scan:

- This plan has no unresolved placeholder markers.
- Every task has concrete files, commands, expected results, and implementation snippets.
- Task 6 includes the shared helper and concrete registration table for every first-version friendly RFEM modeling tool.

Type consistency:

- Canonical tool names use `mcp__{connector_id}__{tool_name}` throughout.
- Thread settings use `connectors.{connector_id}.{enabled, profile, enabled_tools, disabled_tools}` throughout backend and frontend tasks.
- Risk levels use `read | high` throughout catalog, registry, and audit.
- RFEM API key secret key is consistently `dlubal_api_key`; internal token key is consistently `internal_token`.
