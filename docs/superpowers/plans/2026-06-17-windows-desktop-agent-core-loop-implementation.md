# Windows 桌面智能体核心闭环 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立第一版可运行的 Windows 桌面智能体核心闭环：Tauri 桌面宿主启动本地 Agent Server 和 HTTP MCP server，Tool Registry 生效，Deep Agents 通过 LangGraph Agent Server 调用 MCP 工具，并对危险工具触发人工审批。

**Architecture:** 本计划按已确认的架构文档实现第一阶段核心闭环，不沿用旧 OpenDesign 产品结构。Tauri Desktop Host 是本地进程、配置、权限和 Tool Registry 的事实来源；LangGraph Agent Server 加载单个 `agent` graph factory；Deep Agents 作为顶层 harness 使用 Tool Registry 中声明的 MCP/native tools。

**Tech Stack:** Tauri v2、React、assistant-ui、`@assistant-ui/react-langgraph`、Python LangGraph Agent Server、Deep Agents、LangChain、`langchain-mcp-adapters`、官方 MCP Python SDK、pytest、Vitest、Rust tests。

---

## Scope Check

设计文档覆盖完整平台，本计划聚焦“第一版核心闭环”，包括：

- `packages/tool-contracts` 跨层契约。
- `apps/agent-server` 本地 LangGraph Agent Server。
- `packages/mcp-providers/dlubal-rfem` 第一方 HTTP MCP server 骨架，使用 mock RFEM client 跑通闭环。
- `apps/desktop-host` Tauri + assistant-ui 桌面宿主骨架。
- Tool Registry snapshot 的写入、读取、权限策略和 revision。
- 一条端到端 smoke flow。
- 新闭环验证后删除旧架构目录。

以下能力不在本计划内，后续单独成计划：

- 真实 RFEM SDK / COM / API 迁移。
- RAG 知识库。
- OCR、截图、剪贴板等体验插件。
- 长期记忆和多用户 cloud sync。
- 完整安装包和自动更新。

## Execution Safety

执行本计划前先创建隔离分支或 worktree，避免污染当前大量已有修改。

- [ ] **Step 1: 查看当前状态**

Run:

```powershell
git status --short
```

Expected: 能看到当前已有修改；执行者不得回滚与本计划无关的用户修改。

- [ ] **Step 2: 创建实现分支**

Run:

```powershell
git switch -c codex/windows-desktop-agent-core-loop
```

Expected: 当前分支切换到 `codex/windows-desktop-agent-core-loop`。

如果分支已存在，使用：

```powershell
git switch codex/windows-desktop-agent-core-loop
```

## File Structure

本计划创建或修改的目标文件如下。

```txt
packages/
  tool-contracts/
    pyproject.toml
    schemas/
      mcp-server-manifest.schema.json
      permission-policy.schema.json
      plugin-manifest.schema.json
      tool-registry.schema.json
    examples/
      dlubal-rfem.manifest.json
      tool-registry.current.json
    tests/
      test_schemas.py

  mcp-providers/
    dlubal-rfem/
      pyproject.toml
      README.md
      manifest.json
      server.py
      rfem/
        __init__.py
        client.py
        errors.py
        schemas.py
        tools.py
      tests/
        test_rfem_tools.py

apps/
  agent-server/
    pyproject.toml
    langgraph.json
    .env.example
    app/
      __init__.py
      agent/
        __init__.py
        agent.py
        model.py
        permissions.py
        tool_loader.py
        prompts/
          system.md
      mcp/
        __init__.py
        client.py
      tool_registry/
        __init__.py
        reader.py
        schema.py
      observability/
        __init__.py
        tracing.py
    tests/
      agent/
        test_agent_factory.py
        test_permissions.py
        test_tool_loader.py
      tool_registry/
        test_reader.py

  desktop-host/
    package.json
    index.html
    src/
      main.tsx
      App.tsx
      assistant/
        RuntimeProvider.tsx
        ThreadView.tsx
        interrupts/ApprovalCard.tsx
      mcp/
        McpServerList.tsx
      settings/
        SettingsView.tsx
      lib/
        commands.ts
        toolRegistry.ts
      test/
        toolRegistry.test.ts
    src-tauri/
      Cargo.toml
      tauri.conf.json
      capabilities/default.json
      src/
        main.rs
        commands/
          agent_server.rs
          mcp_servers.rs
          mod.rs
          permissions.rs
          tool_registry.rs
        domain/
          mcp_server.rs
          mod.rs
          permission_policy.rs
          tool_manifest.rs
        services/
          config_store.rs
          health_check.rs
          mod.rs
          port_allocator.rs
          process_supervisor.rs
          secret_store.rs
          tool_registry_store.rs
        tests/
          tool_registry_store_tests.rs
```

旧目录删除只在端到端核心闭环通过后进行：

```txt
backend/app/integrations/
backend/app/modules/connectors/
backend/app/agent/capabilities/
```

## Task 1: 创建 Tool Contracts

**Files:**
- Create: `packages/tool-contracts/pyproject.toml`
- Create: `packages/tool-contracts/schemas/mcp-server-manifest.schema.json`
- Create: `packages/tool-contracts/schemas/permission-policy.schema.json`
- Create: `packages/tool-contracts/schemas/plugin-manifest.schema.json`
- Create: `packages/tool-contracts/schemas/tool-registry.schema.json`
- Create: `packages/tool-contracts/examples/dlubal-rfem.manifest.json`
- Create: `packages/tool-contracts/examples/tool-registry.current.json`
- Test: `packages/tool-contracts/tests/test_schemas.py`

- [ ] **Step 1: 写 schema 验证测试**

Create `packages/tool-contracts/tests/test_schemas.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate(schema_name: str, example_name: str) -> None:
    schema = load_json(SCHEMAS / schema_name)
    example = load_json(EXAMPLES / example_name)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(example)


def test_dlubal_rfem_manifest_matches_schema() -> None:
    validate("mcp-server-manifest.schema.json", "dlubal-rfem.manifest.json")


def test_tool_registry_snapshot_matches_schema() -> None:
    validate("tool-registry.schema.json", "tool-registry.current.json")
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
python -m pytest packages/tool-contracts/tests/test_schemas.py -q
```

Expected: FAIL，因为 schema 和 example 文件还不存在。

- [ ] **Step 3: 创建 tool-contracts Python 测试配置**

Create `packages/tool-contracts/pyproject.toml`:

```toml
[project]
name = "opendesign-tool-contracts"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "jsonschema>=4.23.0"
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

- [ ] **Step 4: 创建 MCP server manifest schema**

Create `packages/tool-contracts/schemas/mcp-server-manifest.schema.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://opendesign.local/schemas/mcp-server-manifest.schema.json",
  "title": "OpenDesign MCP Server Manifest",
  "type": "object",
  "required": ["id", "name", "version", "transport", "command", "tools"],
  "additionalProperties": false,
  "properties": {
    "id": { "type": "string", "pattern": "^[a-z0-9][a-z0-9-]*$" },
    "name": { "type": "string", "minLength": 1 },
    "version": { "type": "string", "minLength": 1 },
    "description": { "type": "string" },
    "transport": {
      "type": "object",
      "required": ["type", "host", "portEnv", "path"],
      "additionalProperties": false,
      "properties": {
        "type": { "const": "http" },
        "host": { "const": "127.0.0.1" },
        "portEnv": { "type": "string", "minLength": 1 },
        "path": { "type": "string", "pattern": "^/" }
      }
    },
    "command": {
      "type": "object",
      "required": ["program", "args"],
      "additionalProperties": false,
      "properties": {
        "program": { "type": "string", "minLength": 1 },
        "args": { "type": "array", "items": { "type": "string" } },
        "cwd": { "type": "string" }
      }
    },
    "tools": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["name", "risk", "description"],
        "additionalProperties": false,
        "properties": {
          "name": { "type": "string", "minLength": 1 },
          "risk": {
            "enum": ["read", "write", "execute", "export", "external_effect", "destructive"]
          },
          "description": { "type": "string", "minLength": 1 }
        }
      }
    }
  }
}
```

- [ ] **Step 5: 创建 permission policy schema**

Create `packages/tool-contracts/schemas/permission-policy.schema.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://opendesign.local/schemas/permission-policy.schema.json",
  "title": "OpenDesign Tool Permission Policy",
  "type": "object",
  "required": ["tool", "provider", "risk", "interrupt"],
  "additionalProperties": false,
  "properties": {
    "tool": { "type": "string", "minLength": 1 },
    "provider": { "type": "string", "minLength": 1 },
    "risk": {
      "enum": ["read", "write", "execute", "export", "external_effect", "destructive"]
    },
    "interrupt": {
      "type": "object",
      "required": ["required", "allowedDecisions", "description"],
      "additionalProperties": false,
      "properties": {
        "required": { "type": "boolean" },
        "allowedDecisions": {
          "type": "array",
          "items": { "enum": ["approve", "reject", "edit", "respond"] },
          "uniqueItems": true
        },
        "description": { "type": "string" }
      }
    }
  }
}
```

- [ ] **Step 6: 创建 plugin manifest schema**

Create `packages/tool-contracts/schemas/plugin-manifest.schema.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://opendesign.local/schemas/plugin-manifest.schema.json",
  "title": "OpenDesign Plugin Manifest",
  "type": "object",
  "required": ["id", "name", "kind", "version"],
  "additionalProperties": false,
  "properties": {
    "id": { "type": "string", "pattern": "^[a-z0-9][a-z0-9-]*$" },
    "name": { "type": "string", "minLength": 1 },
    "version": { "type": "string", "minLength": 1 },
    "kind": { "enum": ["host", "agent_tool", "ui"] },
    "description": { "type": "string" }
  }
}
```

- [ ] **Step 7: 创建 Tool Registry schema**

Create `packages/tool-contracts/schemas/tool-registry.schema.json`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://opendesign.local/schemas/tool-registry.schema.json",
  "title": "OpenDesign Tool Registry Snapshot",
  "type": "object",
  "required": ["revision", "updatedAt", "providers", "tools"],
  "additionalProperties": false,
  "properties": {
    "revision": { "type": "integer", "minimum": 0 },
    "updatedAt": { "type": "string", "format": "date-time" },
    "providers": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["id", "kind", "status"],
        "additionalProperties": false,
        "properties": {
          "id": { "type": "string", "minLength": 1 },
          "kind": { "enum": ["mcp", "native", "frontend"] },
          "status": { "enum": ["installed", "running", "stopped", "error"] },
          "endpoint": { "type": "string" },
          "error": { "type": "string" }
        }
      }
    },
    "tools": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["name", "provider", "kind", "risk", "enabled", "interrupt"],
        "additionalProperties": false,
        "properties": {
          "name": { "type": "string", "minLength": 1 },
          "provider": { "type": "string", "minLength": 1 },
          "kind": { "enum": ["mcp", "native", "frontend"] },
          "risk": {
            "enum": ["read", "write", "execute", "export", "external_effect", "destructive"]
          },
          "enabled": { "type": "boolean" },
          "description": { "type": "string" },
          "interrupt": {
            "type": "object",
            "required": ["required", "allowedDecisions", "description"],
            "additionalProperties": false,
            "properties": {
              "required": { "type": "boolean" },
              "allowedDecisions": {
                "type": "array",
                "items": { "enum": ["approve", "reject", "edit", "respond"] },
                "uniqueItems": true
              },
              "description": { "type": "string" }
            }
          }
        }
      }
    }
  }
}
```

- [ ] **Step 8: 创建示例 manifest 和 registry snapshot**

Create `packages/tool-contracts/examples/dlubal-rfem.manifest.json`:

```json
{
  "id": "dlubal-rfem",
  "name": "Dlubal RFEM",
  "version": "0.1.0",
  "description": "First-party MCP server for controlling RFEM on the local Windows desktop.",
  "transport": {
    "type": "http",
    "host": "127.0.0.1",
    "portEnv": "OPENDESIGN_RFEM_MCP_PORT",
    "path": "/mcp"
  },
  "command": {
    "program": "python",
    "args": ["server.py"],
    "cwd": "packages/mcp-providers/dlubal-rfem"
  },
  "tools": [
    {
      "name": "dlubal_rfem_get_active_model_info",
      "risk": "read",
      "description": "Read active RFEM model metadata."
    },
    {
      "name": "dlubal_rfem_run_calculation",
      "risk": "execute",
      "description": "Run calculation on the active RFEM model."
    }
  ]
}
```

Create `packages/tool-contracts/examples/tool-registry.current.json`:

```json
{
  "revision": 1,
  "updatedAt": "2026-06-17T00:00:00Z",
  "providers": [
    {
      "id": "dlubal-rfem",
      "kind": "mcp",
      "status": "running",
      "endpoint": "http://127.0.0.1:8765/mcp"
    }
  ],
  "tools": [
    {
      "name": "dlubal_rfem_get_active_model_info",
      "provider": "dlubal-rfem",
      "kind": "mcp",
      "risk": "read",
      "enabled": true,
      "description": "Read active RFEM model metadata.",
      "interrupt": {
        "required": false,
        "allowedDecisions": [],
        "description": "Read-only RFEM model inspection."
      }
    },
    {
      "name": "dlubal_rfem_run_calculation",
      "provider": "dlubal-rfem",
      "kind": "mcp",
      "risk": "execute",
      "enabled": true,
      "description": "Run calculation on the active RFEM model.",
      "interrupt": {
        "required": true,
        "allowedDecisions": ["approve", "reject"],
        "description": "Run RFEM calculation on the active RFEM model."
      }
    }
  ]
}
```

- [ ] **Step 9: 运行 schema 测试**

Run:

```powershell
python -m pytest packages/tool-contracts/tests/test_schemas.py -q
```

Expected: PASS。

- [ ] **Step 10: 提交契约**

Run:

```powershell
git add packages/tool-contracts
git commit -m "feat: add tool registry contracts"
```

Expected: commit 成功。

## Task 2: 创建 Agent Server 基础结构和 Tool Registry Reader

**Files:**
- Create: `apps/agent-server/pyproject.toml`
- Create: `apps/agent-server/langgraph.json`
- Create: `apps/agent-server/.env.example`
- Create: `apps/agent-server/app/__init__.py`
- Create: `apps/agent-server/app/tool_registry/__init__.py`
- Create: `apps/agent-server/app/tool_registry/schema.py`
- Create: `apps/agent-server/app/tool_registry/reader.py`
- Test: `apps/agent-server/tests/tool_registry/test_reader.py`

- [ ] **Step 1: 写 registry reader 测试**

Create `apps/agent-server/tests/tool_registry/test_reader.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

from app.tool_registry.reader import read_tool_registry


def test_read_tool_registry_snapshot(tmp_path: Path) -> None:
    snapshot = {
        "revision": 7,
        "updatedAt": "2026-06-17T00:00:00Z",
        "providers": [
            {
                "id": "dlubal-rfem",
                "kind": "mcp",
                "status": "running",
                "endpoint": "http://127.0.0.1:8765/mcp",
            }
        ],
        "tools": [
            {
                "name": "dlubal_rfem_get_active_model_info",
                "provider": "dlubal-rfem",
                "kind": "mcp",
                "risk": "read",
                "enabled": True,
                "description": "Read active RFEM model metadata.",
                "interrupt": {
                    "required": False,
                    "allowedDecisions": [],
                    "description": "Read-only RFEM model inspection.",
                },
            }
        ],
    }
    path = tmp_path / "current.json"
    path.write_text(json.dumps(snapshot), encoding="utf-8")

    registry = read_tool_registry(path)

    assert registry.revision == 7
    assert registry.providers[0].id == "dlubal-rfem"
    assert registry.tools[0].name == "dlubal_rfem_get_active_model_info"
    assert registry.tools[0].interrupt.required is False
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
cd apps/agent-server
python -m pytest tests/tool_registry/test_reader.py -q
```

Expected: FAIL，因为 `app.tool_registry.reader` 不存在。

- [ ] **Step 3: 创建 Agent Server Python 配置**

Create `apps/agent-server/pyproject.toml`:

```toml
[project]
name = "opendesign-agent-server"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "deepagents",
  "langchain",
  "langchain-openai",
  "langchain-mcp-adapters",
  "langgraph-cli[inmem]",
  "pydantic>=2.8.0",
  "pytest>=8.2.0"
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
asyncio_mode = "auto"
```

Create `apps/agent-server/langgraph.json`:

```json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./app/agent/agent.py:make_agent"
  },
  "env": ".env"
}
```

Create `apps/agent-server/.env.example`:

```dotenv
OPENAI_API_KEY=
OPENDESIGN_TOOL_REGISTRY_PATH=%APPDATA%/OpenDesign/tool-registry/current.json
OPENDESIGN_MODEL=openai:gpt-5.4-mini
```

Create empty package markers:

```txt
apps/agent-server/app/__init__.py
apps/agent-server/app/tool_registry/__init__.py
```

- [ ] **Step 4: 实现 Tool Registry schema models**

Create `apps/agent-server/app/tool_registry/schema.py`:

```python
from __future__ import annotations

from enum import Literal

from pydantic import BaseModel, Field, HttpUrl


RiskLevel = Literal["read", "write", "execute", "export", "external_effect", "destructive"]
ProviderKind = Literal["mcp", "native", "frontend"]
ProviderStatus = Literal["installed", "running", "stopped", "error"]
DecisionType = Literal["approve", "reject", "edit", "respond"]


class InterruptPolicy(BaseModel):
    required: bool
    allowedDecisions: list[DecisionType] = Field(default_factory=list)
    description: str = ""


class ToolProviderSnapshot(BaseModel):
    id: str
    kind: ProviderKind
    status: ProviderStatus
    endpoint: HttpUrl | None = None
    error: str | None = None


class ToolSnapshot(BaseModel):
    name: str
    provider: str
    kind: ProviderKind
    risk: RiskLevel
    enabled: bool
    description: str = ""
    interrupt: InterruptPolicy


class ToolRegistrySnapshot(BaseModel):
    revision: int
    updatedAt: str
    providers: list[ToolProviderSnapshot]
    tools: list[ToolSnapshot]

    def enabled_mcp_providers(self) -> list[ToolProviderSnapshot]:
        return [
            provider
            for provider in self.providers
            if provider.kind == "mcp" and provider.status == "running" and provider.endpoint is not None
        ]

    def enabled_tools(self) -> list[ToolSnapshot]:
        return [tool for tool in self.tools if tool.enabled]
```

- [ ] **Step 5: 实现 Tool Registry reader**

Create `apps/agent-server/app/tool_registry/reader.py`:

```python
from __future__ import annotations

import json
import os
from pathlib import Path

from app.tool_registry.schema import ToolRegistrySnapshot


def default_registry_path() -> Path:
    configured = os.environ.get("OPENDESIGN_TOOL_REGISTRY_PATH")
    if configured:
        return Path(os.path.expandvars(configured)).expanduser()

    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OpenDesign" / "tool-registry" / "current.json"

    return Path.home() / ".opendesign" / "tool-registry" / "current.json"


def read_tool_registry(path: str | Path | None = None) -> ToolRegistrySnapshot:
    registry_path = Path(path) if path is not None else default_registry_path()
    raw = json.loads(registry_path.read_text(encoding="utf-8"))
    return ToolRegistrySnapshot.model_validate(raw)
```

- [ ] **Step 6: 运行 reader 测试**

Run:

```powershell
cd apps/agent-server
python -m pytest tests/tool_registry/test_reader.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交 Agent Server registry reader**

Run:

```powershell
git add apps/agent-server
git commit -m "feat: add agent server registry reader"
```

Expected: commit 成功。

## Task 3: 实现 Agent Server 权限策略和 MCP Tool Loader

**Files:**
- Create: `apps/agent-server/app/mcp/__init__.py`
- Create: `apps/agent-server/app/mcp/client.py`
- Create: `apps/agent-server/app/agent/__init__.py`
- Create: `apps/agent-server/app/agent/permissions.py`
- Create: `apps/agent-server/app/agent/tool_loader.py`
- Test: `apps/agent-server/tests/agent/test_permissions.py`
- Test: `apps/agent-server/tests/agent/test_tool_loader.py`

- [ ] **Step 1: 写权限策略测试**

Create `apps/agent-server/tests/agent/test_permissions.py`:

```python
from app.agent.permissions import build_interrupt_policy
from app.tool_registry.schema import InterruptPolicy, ToolSnapshot


def make_tool(name: str, risk: str, required: bool) -> ToolSnapshot:
    return ToolSnapshot.model_validate(
        {
            "name": name,
            "provider": "dlubal-rfem",
            "kind": "mcp",
            "risk": risk,
            "enabled": True,
            "description": name,
            "interrupt": {
                "required": required,
                "allowedDecisions": ["approve", "reject"] if required else [],
                "description": f"{name} policy",
            },
        }
    )


def test_build_interrupt_policy_includes_dangerous_tools() -> None:
    tools = [
        make_tool("dlubal_rfem_get_active_model_info", "read", False),
        make_tool("dlubal_rfem_run_calculation", "execute", True),
    ]

    policy = build_interrupt_policy(tools)

    assert "dlubal_rfem_get_active_model_info" not in policy
    assert policy["dlubal_rfem_run_calculation"]["allowed_decisions"] == ["approve", "reject"]


def test_build_interrupt_policy_respects_registry_interrupt_flag() -> None:
    tools = [make_tool("native.export_file", "export", False)]

    policy = build_interrupt_policy(tools)

    assert policy == {}
```

- [ ] **Step 2: 写 tool loader 测试**

Create `apps/agent-server/tests/agent/test_tool_loader.py`:

```python
from __future__ import annotations

import pytest

from app.agent.tool_loader import build_mcp_server_config, load_enabled_tools
from app.tool_registry.schema import ToolRegistrySnapshot


def make_registry() -> ToolRegistrySnapshot:
    return ToolRegistrySnapshot.model_validate(
        {
            "revision": 3,
            "updatedAt": "2026-06-17T00:00:00Z",
            "providers": [
                {
                    "id": "dlubal-rfem",
                    "kind": "mcp",
                    "status": "running",
                    "endpoint": "http://127.0.0.1:8765/mcp",
                },
                {
                    "id": "stopped-provider",
                    "kind": "mcp",
                    "status": "stopped",
                },
            ],
            "tools": [
                {
                    "name": "dlubal_rfem_get_active_model_info",
                    "provider": "dlubal-rfem",
                    "kind": "mcp",
                    "risk": "read",
                    "enabled": True,
                    "description": "Read active RFEM model metadata.",
                    "interrupt": {
                        "required": False,
                        "allowedDecisions": [],
                        "description": "Read-only RFEM model inspection.",
                    },
                }
            ],
        }
    )


def test_build_mcp_server_config_uses_running_mcp_providers() -> None:
    config = build_mcp_server_config(make_registry())

    assert config == {
        "dlubal-rfem": {
            "transport": "http",
            "url": "http://127.0.0.1:8765/mcp",
        }
    }


@pytest.mark.asyncio
async def test_load_enabled_tools_returns_empty_when_no_mcp_providers() -> None:
    registry = ToolRegistrySnapshot.model_validate(
        {
            "revision": 4,
            "updatedAt": "2026-06-17T00:00:00Z",
            "providers": [],
            "tools": [],
        }
    )

    tools = await load_enabled_tools(registry)

    assert tools == []
```

- [ ] **Step 3: 运行测试确认失败**

Run:

```powershell
cd apps/agent-server
python -m pytest tests/agent/test_permissions.py tests/agent/test_tool_loader.py -q
```

Expected: FAIL，因为 `permissions.py` 和 `tool_loader.py` 不存在。

- [ ] **Step 4: 实现权限策略**

Create `apps/agent-server/app/agent/permissions.py`:

```python
from __future__ import annotations

from typing import Any

from app.tool_registry.schema import ToolSnapshot


def build_interrupt_policy(tools: list[ToolSnapshot]) -> dict[str, dict[str, Any]]:
    policy: dict[str, dict[str, Any]] = {}
    for tool in tools:
        if not tool.enabled or not tool.interrupt.required:
            continue
        policy[tool.name] = {
            "allowed_decisions": tool.interrupt.allowedDecisions,
            "description": tool.interrupt.description,
        }
    return policy
```

- [ ] **Step 5: 实现 MCP client adapter**

Create `apps/agent-server/app/mcp/client.py`:

```python
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient


async def load_mcp_tools(server_config: Mapping[str, Mapping[str, Any]]) -> list[Any]:
    if not server_config:
        return []

    async with MultiServerMCPClient(dict(server_config)) as client:
        return await client.get_tools()
```

- [ ] **Step 6: 实现 tool loader**

Create `apps/agent-server/app/agent/tool_loader.py`:

```python
from __future__ import annotations

from typing import Any

from app.mcp.client import load_mcp_tools
from app.tool_registry.schema import ToolRegistrySnapshot


def build_mcp_server_config(registry: ToolRegistrySnapshot) -> dict[str, dict[str, str]]:
    config: dict[str, dict[str, str]] = {}
    for provider in registry.enabled_mcp_providers():
        config[provider.id] = {
            "transport": "http",
            "url": str(provider.endpoint),
        }
    return config


async def load_enabled_tools(registry: ToolRegistrySnapshot) -> list[Any]:
    mcp_config = build_mcp_server_config(registry)
    return await load_mcp_tools(mcp_config)
```

- [ ] **Step 7: 运行权限和 loader 测试**

Run:

```powershell
cd apps/agent-server
python -m pytest tests/agent/test_permissions.py tests/agent/test_tool_loader.py -q
```

Expected: PASS。

- [ ] **Step 8: 提交权限和 loader**

Run:

```powershell
git add apps/agent-server/app apps/agent-server/tests
git commit -m "feat: load tools from registry policy"
```

Expected: commit 成功。

## Task 4: 实现 Deep Agents Graph Factory

**Files:**
- Create: `apps/agent-server/app/agent/model.py`
- Create: `apps/agent-server/app/agent/agent.py`
- Create: `apps/agent-server/app/agent/prompts/system.md`
- Create: `apps/agent-server/app/observability/__init__.py`
- Create: `apps/agent-server/app/observability/tracing.py`
- Test: `apps/agent-server/tests/agent/test_agent_factory.py`

- [ ] **Step 1: 写 factory 测试**

Create `apps/agent-server/tests/agent/test_agent_factory.py`:

```python
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.agent.agent import make_agent


@pytest.mark.asyncio
async def test_make_agent_reads_registry_and_returns_graph(monkeypatch, tmp_path: Path) -> None:
    registry_path = tmp_path / "current.json"
    registry_path.write_text(
        json.dumps(
            {
                "revision": 1,
                "updatedAt": "2026-06-17T00:00:00Z",
                "providers": [],
                "tools": [],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("OPENDESIGN_TOOL_REGISTRY_PATH", str(registry_path))
    monkeypatch.setenv("OPENDESIGN_MODEL", "openai:gpt-5.4-mini")

    created = {}

    def fake_create_deep_agent(**kwargs):
        created.update(kwargs)
        return {"graph": "fake"}

    monkeypatch.setattr("app.agent.agent.create_deep_agent", fake_create_deep_agent)

    graph = await make_agent({})

    assert graph == {"graph": "fake"}
    assert created["model"] == "openai:gpt-5.4-mini"
    assert created["tools"] == []
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
cd apps/agent-server
python -m pytest tests/agent/test_agent_factory.py -q
```

Expected: FAIL，因为 `agent.py` 还不存在。

- [ ] **Step 3: 实现 model 配置**

Create `apps/agent-server/app/agent/model.py`:

```python
from __future__ import annotations

import os


def get_model_name() -> str:
    return os.environ.get("OPENDESIGN_MODEL", "openai:gpt-5.4-mini")
```

- [ ] **Step 4: 创建系统提示词**

Create `apps/agent-server/app/agent/prompts/system.md`:

```markdown
你是运行在 Windows 桌面端的智能体。你通过工具控制用户明确启用的本地软件和服务。

规则：

1. 只使用当前 Tool Registry 暴露给你的工具。
2. 在执行会修改外部软件、运行计算、导出文件、联网或删除内容的工具前，遵守 human-in-the-loop 审批。
3. 如果工具返回外部软件未运行、模型未打开或 license 不可用，向用户解释当前阻塞条件。
4. 不假设你有任意 shell 权限。
5. 对复杂任务先规划，再执行。
```

- [ ] **Step 5: 创建 tracing 空实现**

Create `apps/agent-server/app/observability/__init__.py`:

```python
"""Observability helpers for the local Agent Server."""
```

Create `apps/agent-server/app/observability/tracing.py`:

```python
from __future__ import annotations


def configure_tracing() -> None:
    return None
```

- [ ] **Step 6: 实现 Deep Agents factory**

Create `apps/agent-server/app/agent/agent.py`:

```python
from __future__ import annotations

from pathlib import Path
from typing import Any

from deepagents import create_deep_agent

from app.agent.model import get_model_name
from app.agent.permissions import build_interrupt_policy
from app.agent.tool_loader import load_enabled_tools
from app.observability.tracing import configure_tracing
from app.tool_registry.reader import read_tool_registry


PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.md"


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    configure_tracing()
    registry = read_tool_registry()
    tools = await load_enabled_tools(registry)
    interrupt_on = build_interrupt_policy(registry.enabled_tools())

    return create_deep_agent(
        model=get_model_name(),
        tools=tools,
        instructions=load_system_prompt(),
        interrupt_on=interrupt_on,
    )
```

- [ ] **Step 7: 运行 factory 测试**

Run:

```powershell
cd apps/agent-server
python -m pytest tests/agent/test_agent_factory.py -q
```

Expected: PASS。

- [ ] **Step 8: 启动 Agent Server 做本地导入检查**

Run:

```powershell
cd apps/agent-server
python -c "import app.agent.agent as a; print(a.load_system_prompt().splitlines()[0])"
```

Expected: 输出 `你是运行在 Windows 桌面端的智能体。你通过工具控制用户明确启用的本地软件和服务。`

- [ ] **Step 9: 提交 Deep Agents factory**

Run:

```powershell
git add apps/agent-server
git commit -m "feat: add deep agents graph factory"
```

Expected: commit 成功。

## Task 5: 创建第一方 RFEM HTTP MCP Server 骨架

**Files:**
- Create: `packages/mcp-providers/dlubal-rfem/pyproject.toml`
- Create: `packages/mcp-providers/dlubal-rfem/README.md`
- Create: `packages/mcp-providers/dlubal-rfem/manifest.json`
- Create: `packages/mcp-providers/dlubal-rfem/server.py`
- Create: `packages/mcp-providers/dlubal-rfem/rfem/__init__.py`
- Create: `packages/mcp-providers/dlubal-rfem/rfem/client.py`
- Create: `packages/mcp-providers/dlubal-rfem/rfem/errors.py`
- Create: `packages/mcp-providers/dlubal-rfem/rfem/schemas.py`
- Create: `packages/mcp-providers/dlubal-rfem/rfem/tools.py`
- Test: `packages/mcp-providers/dlubal-rfem/tests/test_rfem_tools.py`

- [ ] **Step 1: 写 RFEM tool 单元测试**

Create `packages/mcp-providers/dlubal-rfem/tests/test_rfem_tools.py`:

```python
from rfem.client import MockRfemClient
from rfem.tools import get_active_model_info, run_calculation


def test_get_active_model_info_returns_model_metadata() -> None:
    result = get_active_model_info(MockRfemClient())

    assert result["model_name"] == "demo.rf6"
    assert result["status"] == "ready"


def test_run_calculation_returns_calculation_summary() -> None:
    result = run_calculation(MockRfemClient())

    assert result["status"] == "ok"
    assert result["calculation_id"].startswith("calc_")
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
cd packages/mcp-providers/dlubal-rfem
python -m pytest tests/test_rfem_tools.py -q
```

Expected: FAIL，因为 RFEM package 尚未创建。

- [ ] **Step 3: 创建 RFEM MCP package 配置**

Create `packages/mcp-providers/dlubal-rfem/pyproject.toml`:

```toml
[project]
name = "opendesign-dlubal-rfem-mcp"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "mcp",
  "pytest>=8.2.0"
]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```

Create `packages/mcp-providers/dlubal-rfem/README.md`:

```markdown
# Dlubal RFEM MCP Server

第一方本地 HTTP MCP server。第一版使用 `MockRfemClient` 跑通智能体核心闭环；真实 RFEM SDK / COM / API 接入会在独立迁移计划中实现。
```

Copy `packages/tool-contracts/examples/dlubal-rfem.manifest.json` to `packages/mcp-providers/dlubal-rfem/manifest.json`.

- [ ] **Step 4: 创建 RFEM domain errors 和 schemas**

Create `packages/mcp-providers/dlubal-rfem/rfem/__init__.py`:

```python
"""RFEM MCP server domain package."""
```

Create `packages/mcp-providers/dlubal-rfem/rfem/errors.py`:

```python
class RfemUnavailableError(RuntimeError):
    pass
```

Create `packages/mcp-providers/dlubal-rfem/rfem/schemas.py`:

```python
from __future__ import annotations

from typing import TypedDict


class ActiveModelInfo(TypedDict):
    model_name: str
    status: str
    nodes: int
    members: int


class CalculationResult(TypedDict):
    status: str
    calculation_id: str
    warnings: list[str]
    summary: str
```

- [ ] **Step 5: 创建 mock RFEM client**

Create `packages/mcp-providers/dlubal-rfem/rfem/client.py`:

```python
from __future__ import annotations

from uuid import uuid4

from rfem.schemas import ActiveModelInfo, CalculationResult


class MockRfemClient:
    def get_active_model_info(self) -> ActiveModelInfo:
        return {
            "model_name": "demo.rf6",
            "status": "ready",
            "nodes": 12,
            "members": 18,
        }

    def run_calculation(self) -> CalculationResult:
        return {
            "status": "ok",
            "calculation_id": f"calc_{uuid4().hex[:8]}",
            "warnings": [],
            "summary": "Mock RFEM calculation completed.",
        }
```

- [ ] **Step 6: 创建 RFEM tools**

Create `packages/mcp-providers/dlubal-rfem/rfem/tools.py`:

```python
from __future__ import annotations

from rfem.client import MockRfemClient
from rfem.schemas import ActiveModelInfo, CalculationResult


def get_active_model_info(client: MockRfemClient | None = None) -> ActiveModelInfo:
    rfem = client or MockRfemClient()
    return rfem.get_active_model_info()


def run_calculation(client: MockRfemClient | None = None) -> CalculationResult:
    rfem = client or MockRfemClient()
    return rfem.run_calculation()
```

- [ ] **Step 7: 创建 MCP server 入口**

Create `packages/mcp-providers/dlubal-rfem/server.py`:

```python
from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from rfem.tools import get_active_model_info, run_calculation


mcp = FastMCP("dlubal-rfem")


@mcp.tool(name="dlubal_rfem_get_active_model_info")
def mcp_get_active_model_info() -> dict:
    """Read active RFEM model metadata."""
    return dict(get_active_model_info())


@mcp.tool(name="dlubal_rfem_run_calculation")
def mcp_run_calculation() -> dict:
    """Run calculation on the active RFEM model."""
    return dict(run_calculation())


if __name__ == "__main__":
    port = int(os.environ.get("OPENDESIGN_RFEM_MCP_PORT", "8765"))
    mcp.run(transport="streamable-http", host="127.0.0.1", port=port, path="/mcp")
```

- [ ] **Step 8: 运行 RFEM tool 测试**

Run:

```powershell
cd packages/mcp-providers/dlubal-rfem
python -m pytest tests/test_rfem_tools.py -q
```

Expected: PASS。

- [ ] **Step 9: 手动启动 MCP server 做 smoke check**

Run:

```powershell
cd packages/mcp-providers/dlubal-rfem
$env:OPENDESIGN_RFEM_MCP_PORT='8765'
python server.py
```

Expected: 进程绑定 `127.0.0.1:8765`。保持运行用于后续端到端测试；完成后用 Ctrl+C 停止。

- [ ] **Step 10: 提交 RFEM MCP server 骨架**

Run:

```powershell
git add packages/mcp-providers/dlubal-rfem
git commit -m "feat: add rfem mcp server skeleton"
```

Expected: commit 成功。

## Task 6: 创建 Tauri Desktop Host 和 assistant-ui 骨架

**Files:**
- Create: `apps/desktop-host/package.json`
- Create: `apps/desktop-host/index.html`
- Create: `apps/desktop-host/src/main.tsx`
- Create: `apps/desktop-host/src/App.tsx`
- Create: `apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- Create: `apps/desktop-host/src/assistant/ThreadView.tsx`
- Create: `apps/desktop-host/src/assistant/interrupts/ApprovalCard.tsx`
- Create: `apps/desktop-host/src/mcp/McpServerList.tsx`
- Create: `apps/desktop-host/src/settings/SettingsView.tsx`
- Create: `apps/desktop-host/src/lib/commands.ts`
- Create: `apps/desktop-host/src/lib/toolRegistry.ts`
- Test: `apps/desktop-host/src/test/toolRegistry.test.ts`

- [ ] **Step 1: 创建 React/Tauri package 配置**

Create `apps/desktop-host/package.json`:

```json
{
  "name": "opendesign-desktop-host",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "test": "vitest run",
    "tauri": "tauri"
  },
  "dependencies": {
    "@assistant-ui/react": "latest",
    "@assistant-ui/react-langgraph": "latest",
    "@assistant-ui/react-mcp": "latest",
    "@tauri-apps/api": "latest",
    "lucide-react": "latest",
    "react": "latest",
    "react-dom": "latest"
  },
  "devDependencies": {
    "@tauri-apps/cli": "latest",
    "@types/react": "latest",
    "@types/react-dom": "latest",
    "@vitejs/plugin-react": "latest",
    "typescript": "latest",
    "vite": "latest",
    "vitest": "latest"
  }
}
```

Create `apps/desktop-host/index.html`:

```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>OpenDesign Agent Host</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 2: 写 Tool Registry TypeScript 测试**

Create `apps/desktop-host/src/test/toolRegistry.test.ts`:

```typescript
import { describe, expect, it } from "vitest";
import { summarizeToolRegistry } from "../lib/toolRegistry";

describe("summarizeToolRegistry", () => {
  it("counts running providers and enabled tools", () => {
    const summary = summarizeToolRegistry({
      revision: 2,
      updatedAt: "2026-06-17T00:00:00Z",
      providers: [
        { id: "dlubal-rfem", kind: "mcp", status: "running", endpoint: "http://127.0.0.1:8765/mcp" },
        { id: "office", kind: "mcp", status: "stopped" },
      ],
      tools: [
        {
          name: "dlubal_rfem_get_active_model_info",
          provider: "dlubal-rfem",
          kind: "mcp",
          risk: "read",
          enabled: true,
          interrupt: { required: false, allowedDecisions: [], description: "Read-only" },
        },
      ],
    });

    expect(summary).toEqual({
      revision: 2,
      runningProviders: 1,
      enabledTools: 1,
    });
  });
});
```

- [ ] **Step 3: 运行前端测试确认失败**

Run:

```powershell
cd apps/desktop-host
npm test -- src/test/toolRegistry.test.ts
```

Expected: FAIL，因为 `src/lib/toolRegistry.ts` 不存在。

- [ ] **Step 4: 实现 Tool Registry 前端类型和摘要**

Create `apps/desktop-host/src/lib/toolRegistry.ts`:

```typescript
export type ProviderKind = "mcp" | "native" | "frontend";
export type ProviderStatus = "installed" | "running" | "stopped" | "error";
export type RiskLevel = "read" | "write" | "execute" | "export" | "external_effect" | "destructive";
export type DecisionType = "approve" | "reject" | "edit" | "respond";

export type ToolProviderSnapshot = {
  id: string;
  kind: ProviderKind;
  status: ProviderStatus;
  endpoint?: string;
  error?: string;
};

export type InterruptPolicy = {
  required: boolean;
  allowedDecisions: DecisionType[];
  description: string;
};

export type ToolSnapshot = {
  name: string;
  provider: string;
  kind: ProviderKind;
  risk: RiskLevel;
  enabled: boolean;
  description?: string;
  interrupt: InterruptPolicy;
};

export type ToolRegistrySnapshot = {
  revision: number;
  updatedAt: string;
  providers: ToolProviderSnapshot[];
  tools: ToolSnapshot[];
};

export function summarizeToolRegistry(snapshot: ToolRegistrySnapshot) {
  return {
    revision: snapshot.revision,
    runningProviders: snapshot.providers.filter((provider) => provider.status === "running").length,
    enabledTools: snapshot.tools.filter((tool) => tool.enabled).length,
  };
}
```

- [ ] **Step 5: 实现 Tauri command wrappers**

Create `apps/desktop-host/src/lib/commands.ts`:

```typescript
import { invoke } from "@tauri-apps/api/core";
import type { ToolRegistrySnapshot } from "./toolRegistry";

export function startAgentServer(): Promise<void> {
  return invoke("start_agent_server");
}

export function startMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("start_mcp_server", { serverId });
}

export function stopMcpServer(serverId: string): Promise<ToolRegistrySnapshot> {
  return invoke("stop_mcp_server", { serverId });
}

export function getToolRegistry(): Promise<ToolRegistrySnapshot> {
  return invoke("get_tool_registry");
}

export function resumeInterrupt(decision: unknown): Promise<void> {
  return invoke("resume_interrupt", { decision });
}
```

- [ ] **Step 6: 创建 assistant-ui runtime provider**

Create `apps/desktop-host/src/assistant/RuntimeProvider.tsx`:

```tsx
import { AssistantRuntimeProvider } from "@assistant-ui/react";
import { useLangGraphRuntime } from "@assistant-ui/react-langgraph";
import type { PropsWithChildren } from "react";

export function RuntimeProvider({ children }: PropsWithChildren) {
  const runtime = useLangGraphRuntime({
    apiUrl: "http://127.0.0.1:2024",
    assistantId: "agent",
  });

  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}
```

- [ ] **Step 7: 创建基础 UI 组件**

Create `apps/desktop-host/src/assistant/interrupts/ApprovalCard.tsx`:

```tsx
type ApprovalCardProps = {
  toolName: string;
  provider: string;
  risk: string;
  description: string;
  onApprove: () => void;
  onReject: () => void;
};

export function ApprovalCard(props: ApprovalCardProps) {
  return (
    <section aria-label="工具审批" className="approval-card">
      <div>{props.provider}</div>
      <strong>{props.toolName}</strong>
      <div>{props.risk}</div>
      <p>{props.description}</p>
      <button type="button" onClick={props.onApprove}>批准</button>
      <button type="button" onClick={props.onReject}>拒绝</button>
    </section>
  );
}
```

Create `apps/desktop-host/src/assistant/ThreadView.tsx`:

```tsx
import { ThreadPrimitive, ComposerPrimitive } from "@assistant-ui/react";

export function ThreadView() {
  return (
    <ThreadPrimitive.Root>
      <ThreadPrimitive.Viewport>
        <ThreadPrimitive.Messages />
      </ThreadPrimitive.Viewport>
      <ComposerPrimitive.Root>
        <ComposerPrimitive.Input aria-label="任务输入" />
        <ComposerPrimitive.Send>发送</ComposerPrimitive.Send>
      </ComposerPrimitive.Root>
    </ThreadPrimitive.Root>
  );
}
```

Create `apps/desktop-host/src/mcp/McpServerList.tsx`:

```tsx
import type { ToolRegistrySnapshot } from "../lib/toolRegistry";

type McpServerListProps = {
  registry: ToolRegistrySnapshot | null;
  onStartRfem: () => void;
};

export function McpServerList({ registry, onStartRfem }: McpServerListProps) {
  return (
    <aside aria-label="MCP 服务">
      <button type="button" onClick={onStartRfem}>启动 RFEM MCP</button>
      <div>Revision: {registry?.revision ?? "-"}</div>
      <ul>
        {(registry?.providers ?? []).map((provider) => (
          <li key={provider.id}>
            {provider.id} / {provider.status}
          </li>
        ))}
      </ul>
    </aside>
  );
}
```

Create `apps/desktop-host/src/settings/SettingsView.tsx`:

```tsx
export function SettingsView() {
  return <section aria-label="设置">本地 Agent Host 设置</section>;
}
```

- [ ] **Step 8: 创建 App 和入口**

Create `apps/desktop-host/src/App.tsx`:

```tsx
import { useEffect, useState } from "react";
import { ThreadView } from "./assistant/ThreadView";
import { RuntimeProvider } from "./assistant/RuntimeProvider";
import { getToolRegistry, startAgentServer, startMcpServer } from "./lib/commands";
import type { ToolRegistrySnapshot } from "./lib/toolRegistry";
import { McpServerList } from "./mcp/McpServerList";

export function App() {
  const [registry, setRegistry] = useState<ToolRegistrySnapshot | null>(null);

  useEffect(() => {
    startAgentServer().then(() => getToolRegistry().then(setRegistry)).catch(console.error);
  }, []);

  return (
    <RuntimeProvider>
      <main>
        <McpServerList
          registry={registry}
          onStartRfem={() => startMcpServer("dlubal-rfem").then(setRegistry)}
        />
        <ThreadView />
      </main>
    </RuntimeProvider>
  );
}
```

Create `apps/desktop-host/src/main.tsx`:

```tsx
import React from "react";
import ReactDOM from "react-dom/client";
import { App } from "./App";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

- [ ] **Step 9: 运行前端测试**

Run:

```powershell
cd apps/desktop-host
npm install
npm test -- src/test/toolRegistry.test.ts
```

Expected: PASS。

- [ ] **Step 10: 提交 desktop frontend 骨架**

Run:

```powershell
git add apps/desktop-host
git commit -m "feat: add desktop host assistant ui shell"
```

Expected: commit 成功。

## Task 7: 实现 Tauri Rust 命令、Tool Registry Store 和进程监督骨架

**Files:**
- Create: `apps/desktop-host/src-tauri/Cargo.toml`
- Create: `apps/desktop-host/src-tauri/tauri.conf.json`
- Create: `apps/desktop-host/src-tauri/capabilities/default.json`
- Create: `apps/desktop-host/src-tauri/src/main.rs`
- Create: `apps/desktop-host/src-tauri/src/commands/mod.rs`
- Create: `apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- Create: `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- Create: `apps/desktop-host/src-tauri/src/commands/tool_registry.rs`
- Create: `apps/desktop-host/src-tauri/src/commands/permissions.rs`
- Create: `apps/desktop-host/src-tauri/src/domain/mod.rs`
- Create: `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`
- Create: `apps/desktop-host/src-tauri/src/domain/mcp_server.rs`
- Create: `apps/desktop-host/src-tauri/src/domain/permission_policy.rs`
- Create: `apps/desktop-host/src-tauri/src/services/mod.rs`
- Create: `apps/desktop-host/src-tauri/src/services/tool_registry_store.rs`
- Create: `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- Create: `apps/desktop-host/src-tauri/src/services/port_allocator.rs`
- Create: `apps/desktop-host/src-tauri/src/services/health_check.rs`
- Create: `apps/desktop-host/src-tauri/src/services/config_store.rs`
- Create: `apps/desktop-host/src-tauri/src/services/secret_store.rs`

- [ ] **Step 1: 创建 Rust/Tauri 配置**

Create `apps/desktop-host/src-tauri/Cargo.toml`:

```toml
[package]
name = "opendesign-desktop-host"
version = "0.1.0"
edition = "2021"

[build-dependencies]
tauri-build = { version = "2", features = [] }

[dependencies]
anyhow = "1"
chrono = { version = "0.4", features = ["serde"] }
serde = { version = "1", features = ["derive"] }
serde_json = "1"
tauri = { version = "2", features = [] }
thiserror = "1"
tokio = { version = "1", features = ["process", "rt-multi-thread", "macros", "time"] }
```

Create `apps/desktop-host/src-tauri/tauri.conf.json`:

```json
{
  "$schema": "https://schema.tauri.app/config/2",
  "productName": "OpenDesign Agent Host",
  "version": "0.1.0",
  "identifier": "ai.opendesign.agenthost",
  "build": {
    "beforeDevCommand": "npm run dev",
    "devUrl": "http://localhost:1420",
    "beforeBuildCommand": "npm run build",
    "frontendDist": "../dist"
  },
  "app": {
    "windows": [
      {
        "title": "OpenDesign Agent Host",
        "width": 1280,
        "height": 840
      }
    ]
  }
}
```

- [ ] **Step 2: 创建 Tauri capability**

Create `apps/desktop-host/src-tauri/capabilities/default.json`:

```json
{
  "$schema": "../gen/schemas/desktop-schema.json",
  "identifier": "default",
  "description": "Default permissions for OpenDesign Agent Host.",
  "windows": ["main"],
  "permissions": [
    "core:default"
  ]
}
```

- [ ] **Step 3: 创建 Rust domain types**

Create `apps/desktop-host/src-tauri/src/domain/tool_manifest.rs`:

```rust
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct InterruptPolicy {
    pub required: bool,
    pub allowed_decisions: Vec<String>,
    pub description: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolSnapshot {
    pub name: String,
    pub provider: String,
    pub kind: String,
    pub risk: String,
    pub enabled: bool,
    pub description: Option<String>,
    pub interrupt: InterruptPolicy,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolProviderSnapshot {
    pub id: String,
    pub kind: String,
    pub status: String,
    pub endpoint: Option<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolRegistrySnapshot {
    pub revision: u64,
    pub updated_at: String,
    pub providers: Vec<ToolProviderSnapshot>,
    pub tools: Vec<ToolSnapshot>,
}
```

Create `apps/desktop-host/src-tauri/src/domain/mcp_server.rs`:

```rust
#[derive(Debug, Clone)]
pub struct McpServerProcess {
    pub id: String,
    pub endpoint: String,
}
```

Create `apps/desktop-host/src-tauri/src/domain/permission_policy.rs`:

```rust
pub const READ: &str = "read";
pub const EXECUTE: &str = "execute";
```

Create `apps/desktop-host/src-tauri/src/domain/mod.rs`:

```rust
pub mod mcp_server;
pub mod permission_policy;
pub mod tool_manifest;
```

- [ ] **Step 4: 创建 Tool Registry Store**

Create `apps/desktop-host/src-tauri/src/services/tool_registry_store.rs`:

```rust
use std::{fs, path::PathBuf};

use anyhow::Result;
use chrono::Utc;

use crate::domain::tool_manifest::{
    InterruptPolicy, ToolProviderSnapshot, ToolRegistrySnapshot, ToolSnapshot,
};

#[derive(Debug, Clone)]
pub struct ToolRegistryStore {
    path: PathBuf,
}

impl ToolRegistryStore {
    pub fn new(path: PathBuf) -> Self {
        Self { path }
    }

    pub fn read_or_default(&self) -> Result<ToolRegistrySnapshot> {
        if !self.path.exists() {
            return Ok(self.empty_snapshot());
        }
        let raw = fs::read_to_string(&self.path)?;
        Ok(serde_json::from_str(&raw)?)
    }

    pub fn write(&self, snapshot: &ToolRegistrySnapshot) -> Result<()> {
        if let Some(parent) = self.path.parent() {
            fs::create_dir_all(parent)?;
        }
        fs::write(&self.path, serde_json::to_string_pretty(snapshot)?)?;
        Ok(())
    }

    pub fn register_rfem_running(&self, endpoint: String) -> Result<ToolRegistrySnapshot> {
        let mut snapshot = self.read_or_default()?;
        snapshot.revision += 1;
        snapshot.updated_at = Utc::now().to_rfc3339();
        snapshot.providers = vec![ToolProviderSnapshot {
            id: "dlubal-rfem".to_string(),
            kind: "mcp".to_string(),
            status: "running".to_string(),
            endpoint: Some(endpoint),
            error: None,
        }];
        snapshot.tools = vec![
            ToolSnapshot {
                name: "dlubal_rfem_get_active_model_info".to_string(),
                provider: "dlubal-rfem".to_string(),
                kind: "mcp".to_string(),
                risk: "read".to_string(),
                enabled: true,
                description: Some("Read active RFEM model metadata.".to_string()),
                interrupt: InterruptPolicy {
                    required: false,
                    allowed_decisions: vec![],
                    description: "Read-only RFEM model inspection.".to_string(),
                },
            },
            ToolSnapshot {
                name: "dlubal_rfem_run_calculation".to_string(),
                provider: "dlubal-rfem".to_string(),
                kind: "mcp".to_string(),
                risk: "execute".to_string(),
                enabled: true,
                description: Some("Run calculation on the active RFEM model.".to_string()),
                interrupt: InterruptPolicy {
                    required: true,
                    allowed_decisions: vec!["approve".to_string(), "reject".to_string()],
                    description: "Run RFEM calculation on the active RFEM model.".to_string(),
                },
            },
        ];
        self.write(&snapshot)?;
        Ok(snapshot)
    }

    fn empty_snapshot(&self) -> ToolRegistrySnapshot {
        ToolRegistrySnapshot {
            revision: 0,
            updated_at: Utc::now().to_rfc3339(),
            providers: vec![],
            tools: vec![],
        }
    }
}
```

- [ ] **Step 5: 创建服务和命令骨架**

Create `apps/desktop-host/src-tauri/src/services/port_allocator.rs`:

```rust
pub fn default_rfem_mcp_port() -> u16 {
    8765
}
```

Create `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`:

```rust
use anyhow::Result;
use tokio::process::Command;

pub async fn spawn_python_process(cwd: &str, script: &str, port_env: (&str, String)) -> Result<()> {
    Command::new("python")
        .arg(script)
        .current_dir(cwd)
        .env(port_env.0, port_env.1)
        .spawn()?;
    Ok(())
}
```

Create `apps/desktop-host/src-tauri/src/services/health_check.rs`:

```rust
pub async fn wait_for_http_endpoint(_endpoint: &str) -> bool {
    true
}
```

Create `apps/desktop-host/src-tauri/src/services/config_store.rs`:

```rust
use std::path::PathBuf;

pub fn default_tool_registry_path() -> PathBuf {
    let base = std::env::var("APPDATA")
        .map(PathBuf::from)
        .unwrap_or_else(|_| PathBuf::from(".opendesign"));
    base.join("OpenDesign").join("tool-registry").join("current.json")
}
```

Create `apps/desktop-host/src-tauri/src/services/secret_store.rs`:

```rust
pub fn local_mcp_token() -> String {
    "local-dev-token".to_string()
}
```

Create `apps/desktop-host/src-tauri/src/services/mod.rs`:

```rust
pub mod config_store;
pub mod health_check;
pub mod port_allocator;
pub mod process_supervisor;
pub mod secret_store;
pub mod tool_registry_store;
```

- [ ] **Step 6: 创建 Tauri commands**

Create `apps/desktop-host/src-tauri/src/commands/tool_registry.rs`:

```rust
use crate::{
    domain::tool_manifest::ToolRegistrySnapshot,
    services::{config_store::default_tool_registry_path, tool_registry_store::ToolRegistryStore},
};

#[tauri::command]
pub async fn get_tool_registry() -> Result<ToolRegistrySnapshot, String> {
    ToolRegistryStore::new(default_tool_registry_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}
```

Create `apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`:

```rust
use crate::{
    domain::tool_manifest::ToolRegistrySnapshot,
    services::{
        config_store::default_tool_registry_path,
        port_allocator::default_rfem_mcp_port,
        process_supervisor::spawn_python_process,
        tool_registry_store::ToolRegistryStore,
    },
};

#[tauri::command]
pub async fn start_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    if server_id != "dlubal-rfem" {
        return Err(format!("Unsupported MCP server: {server_id}"));
    }
    let port = default_rfem_mcp_port();
    spawn_python_process(
        "../../packages/mcp-providers/dlubal-rfem",
        "server.py",
        ("OPENDESIGN_RFEM_MCP_PORT", port.to_string()),
    )
    .await
    .map_err(|error| error.to_string())?;

    let endpoint = format!("http://127.0.0.1:{port}/mcp");
    ToolRegistryStore::new(default_tool_registry_path())
        .register_rfem_running(endpoint)
        .map_err(|error| error.to_string())
}

#[tauri::command]
pub async fn stop_mcp_server(server_id: String) -> Result<ToolRegistrySnapshot, String> {
    if server_id != "dlubal-rfem" {
        return Err(format!("Unsupported MCP server: {server_id}"));
    }
    ToolRegistryStore::new(default_tool_registry_path())
        .read_or_default()
        .map_err(|error| error.to_string())
}
```

Create `apps/desktop-host/src-tauri/src/commands/agent_server.rs`:

```rust
#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    Ok(())
}
```

Create `apps/desktop-host/src-tauri/src/commands/permissions.rs`:

```rust
#[tauri::command]
pub async fn resume_interrupt(_decision: serde_json::Value) -> Result<(), String> {
    Ok(())
}
```

Create `apps/desktop-host/src-tauri/src/commands/mod.rs`:

```rust
pub mod agent_server;
pub mod mcp_servers;
pub mod permissions;
pub mod tool_registry;
```

- [ ] **Step 7: 创建 main.rs**

Create `apps/desktop-host/src-tauri/src/main.rs`:

```rust
mod commands;
mod domain;
mod services;

use commands::{
    agent_server::start_agent_server,
    mcp_servers::{start_mcp_server, stop_mcp_server},
    permissions::resume_interrupt,
    tool_registry::get_tool_registry,
};

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![
            start_agent_server,
            start_mcp_server,
            stop_mcp_server,
            get_tool_registry,
            resume_interrupt
        ])
        .run(tauri::generate_context!())
        .expect("failed to run OpenDesign Agent Host");
}
```

- [ ] **Step 8: 运行 Rust 检查**

Run:

```powershell
cd apps/desktop-host/src-tauri
cargo check
```

Expected: PASS。

- [ ] **Step 9: 提交 Tauri host commands**

Run:

```powershell
git add apps/desktop-host/src-tauri
git commit -m "feat: add tauri host tool registry commands"
```

Expected: commit 成功。

## Task 8: 打通本地 Agent Server 启动和 registry snapshot 路径

**Files:**
- Modify: `apps/desktop-host/src-tauri/src/commands/agent_server.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- Modify: `apps/agent-server/.env.example`
- Test: manual smoke commands

- [ ] **Step 1: 修改 process supervisor 支持 Agent Server**

Modify `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`:

```rust
use anyhow::Result;
use tokio::process::Command;

pub async fn spawn_python_process(cwd: &str, script: &str, port_env: (&str, String)) -> Result<()> {
    Command::new("python")
        .arg(script)
        .current_dir(cwd)
        .env(port_env.0, port_env.1)
        .spawn()?;
    Ok(())
}

pub async fn spawn_agent_server(registry_path: String) -> Result<()> {
    Command::new("langgraph")
        .arg("dev")
        .arg("--host")
        .arg("127.0.0.1")
        .arg("--port")
        .arg("2024")
        .current_dir("../../apps/agent-server")
        .env("OPENDESIGN_TOOL_REGISTRY_PATH", registry_path)
        .spawn()?;
    Ok(())
}
```

- [ ] **Step 2: 修改 start_agent_server command**

Modify `apps/desktop-host/src-tauri/src/commands/agent_server.rs`:

```rust
use crate::services::{
    config_store::default_tool_registry_path,
    process_supervisor::spawn_agent_server,
};

#[tauri::command]
pub async fn start_agent_server() -> Result<(), String> {
    let registry_path = default_tool_registry_path().to_string_lossy().to_string();
    spawn_agent_server(registry_path)
        .await
        .map_err(|error| error.to_string())
}
```

- [ ] **Step 3: 确认 Agent Server env 示例**

Ensure `apps/agent-server/.env.example` contains:

```dotenv
OPENAI_API_KEY=
OPENDESIGN_TOOL_REGISTRY_PATH=%APPDATA%/OpenDesign/tool-registry/current.json
OPENDESIGN_MODEL=openai:gpt-5.4-mini
```

- [ ] **Step 4: 运行 Rust 检查**

Run:

```powershell
cd apps/desktop-host/src-tauri
cargo check
```

Expected: PASS。

- [ ] **Step 5: 手动启动 Agent Server**

Run:

```powershell
cd apps/agent-server
$env:OPENDESIGN_TOOL_REGISTRY_PATH="$env:APPDATA\OpenDesign\tool-registry\current.json"
D:\AI\Opendesign\.venvs\agent-server\Scripts\langgraph.exe dev --host 127.0.0.1 --port 2024
```

Expected: LangGraph Agent Server 在 `http://127.0.0.1:2024` 运行。

- [ ] **Step 6: 提交 Agent Server 启动接线**

Run:

```powershell
git add apps/desktop-host/src-tauri apps/agent-server/.env.example
git commit -m "feat: wire local agent server startup"
```

Expected: commit 成功。

## Task 9: 实现 HITL 审批 UI 到 LangGraph resume 的前端接线

**Files:**
- Modify: `apps/desktop-host/src/assistant/interrupts/ApprovalCard.tsx`
- Modify: `apps/desktop-host/src/lib/commands.ts`
- Create: `apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`
- Test: `apps/desktop-host/src/test/approvalPayload.test.ts`

- [ ] **Step 1: 写审批 payload 测试**

Create `apps/desktop-host/src/test/approvalPayload.test.ts`:

```typescript
import { describe, expect, it } from "vitest";
import { buildApprovalDecision, buildRejectDecision } from "../assistant/interrupts/interruptPayload";

describe("interruptPayload", () => {
  it("builds approve decision payload", () => {
    expect(buildApprovalDecision("dlubal_rfem_run_calculation")).toEqual({
      decisions: [{ type: "approve", tool: "dlubal_rfem_run_calculation" }],
    });
  });

  it("builds reject decision payload", () => {
    expect(buildRejectDecision("dlubal_rfem_run_calculation")).toEqual({
      decisions: [{ type: "reject", tool: "dlubal_rfem_run_calculation" }],
    });
  });
});
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
cd apps/desktop-host
npm test -- src/test/approvalPayload.test.ts
```

Expected: FAIL，因为 `interruptPayload.ts` 不存在。

- [ ] **Step 3: 实现 approval payload helper**

Create `apps/desktop-host/src/assistant/interrupts/interruptPayload.ts`:

```typescript
export function buildApprovalDecision(tool: string) {
  return {
    decisions: [{ type: "approve", tool }],
  };
}

export function buildRejectDecision(tool: string) {
  return {
    decisions: [{ type: "reject", tool }],
  };
}
```

- [ ] **Step 4: 更新 ApprovalCard 使用 decision payload**

Modify `apps/desktop-host/src/assistant/interrupts/ApprovalCard.tsx`:

```tsx
import { resumeInterrupt } from "../../lib/commands";
import { buildApprovalDecision, buildRejectDecision } from "./interruptPayload";

type ApprovalCardProps = {
  toolName: string;
  provider: string;
  risk: string;
  description: string;
};

export function ApprovalCard(props: ApprovalCardProps) {
  return (
    <section aria-label="工具审批" className="approval-card">
      <div>{props.provider}</div>
      <strong>{props.toolName}</strong>
      <div>{props.risk}</div>
      <p>{props.description}</p>
      <button type="button" onClick={() => resumeInterrupt(buildApprovalDecision(props.toolName))}>
        批准
      </button>
      <button type="button" onClick={() => resumeInterrupt(buildRejectDecision(props.toolName))}>
        拒绝
      </button>
    </section>
  );
}
```

- [ ] **Step 5: 运行前端测试**

Run:

```powershell
cd apps/desktop-host
npm test -- src/test/approvalPayload.test.ts src/test/toolRegistry.test.ts
```

Expected: PASS。

- [ ] **Step 6: 提交审批 UI 接线**

Run:

```powershell
git add apps/desktop-host/src
git commit -m "feat: add interrupt approval payloads"
```

Expected: commit 成功。

## Task 10: 端到端核心闭环验证

**Files:**
- Create: `scripts/smoke-core-loop.ps1`
- Read: `packages/tool-contracts/examples/tool-registry.current.json`
- Verify: Agent Server, MCP server, Tool Registry, frontend build

- [ ] **Step 1: 创建 smoke script**

Create `scripts/smoke-core-loop.ps1`:

```powershell
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$registryDir = Join-Path $env:APPDATA "OpenDesign\tool-registry"
$registryPath = Join-Path $registryDir "current.json"
New-Item -ItemType Directory -Force -Path $registryDir | Out-Null

Copy-Item `
  -Path (Join-Path $root "packages\tool-contracts\examples\tool-registry.current.json") `
  -Destination $registryPath `
  -Force

Write-Host "Registry snapshot:" $registryPath

Push-Location (Join-Path $root "packages\mcp-providers\dlubal-rfem")
$env:OPENDESIGN_RFEM_MCP_PORT = "8765"
Start-Process -FilePath "python" -ArgumentList "server.py" -WindowStyle Hidden
Pop-Location

Push-Location (Join-Path $root "apps\agent-server")
$env:OPENDESIGN_TOOL_REGISTRY_PATH = $registryPath
python -c "from app.tool_registry.reader import read_tool_registry; r=read_tool_registry(); print(r.revision, len(r.tools))"
Pop-Location

Push-Location (Join-Path $root "apps\desktop-host")
npm test -- src/test/toolRegistry.test.ts src/test/approvalPayload.test.ts
npm run build
Pop-Location

Write-Host "Core loop smoke checks completed."
```

- [ ] **Step 2: 运行 smoke script**

Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-core-loop.ps1
```

Expected:

```txt
Registry snapshot: ...
1 2
Core loop smoke checks completed.
```

前端测试和 build 均 PASS。

- [ ] **Step 3: 手动验证 LangGraph Agent Server 能加载 registry**

Run:

```powershell
cd apps/agent-server
$env:OPENDESIGN_TOOL_REGISTRY_PATH="$env:APPDATA\OpenDesign\tool-registry\current.json"
python -c "from app.tool_registry.reader import read_tool_registry; print(read_tool_registry().tools[0].name)"
```

Expected:

```txt
dlubal_rfem_get_active_model_info
```

- [ ] **Step 4: 提交 smoke script**

Run:

```powershell
git add scripts/smoke-core-loop.ps1
git commit -m "test: add core loop smoke script"
```

Expected: commit 成功。

## Task 11: 删除旧架构目录

**Files:**
- Delete: `backend/app/integrations/`
- Delete: `backend/app/modules/connectors/`
- Delete: `backend/app/agent/capabilities/`
- Delete related tests only when they reference deleted architecture directly.

- [ ] **Step 1: 确认新闭环验证已通过**

Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-core-loop.ps1
```

Expected: PASS。没有这个结果不得执行删除。

- [ ] **Step 2: 查看旧目录现状**

Run:

```powershell
Get-ChildItem -Path backend/app/integrations,backend/app/modules/connectors,backend/app/agent/capabilities -Force
```

Expected: 能列出将删除的旧目录内容。

- [ ] **Step 3: 删除旧目录**

Run:

```powershell
Remove-Item -LiteralPath "backend/app/integrations" -Recurse -Force
Remove-Item -LiteralPath "backend/app/modules/connectors" -Recurse -Force
Remove-Item -LiteralPath "backend/app/agent/capabilities" -Recurse -Force
```

Expected: 三个旧目录不存在。

- [ ] **Step 4: 删除直接依赖旧目录的测试**

Run:

```powershell
Remove-Item -LiteralPath "backend/tests/agent/capabilities" -Recurse -Force
Remove-Item -LiteralPath "backend/tests/modules/connectors" -Recurse -Force
```

Expected: 旧 `capabilities` 和 `connectors` 测试目录不存在。

- [ ] **Step 5: 检查是否还有旧架构引用**

Run:

```powershell
Get-ChildItem -Path backend/tests -Recurse |
  Select-String -Pattern "backend/app/agent/capabilities","backend/app/modules/connectors","backend/app/integrations" |
  Select-Object -ExpandProperty Path -Unique
```

Expected: 无输出。若有输出，停止执行并把输出文件列入一次单独的旧测试迁移计划。

- [ ] **Step 6: 运行新核心闭环验证**

Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-core-loop.ps1
```

Expected: PASS。

- [ ] **Step 7: 提交旧目录删除**

Run:

```powershell
git add -A backend/app/integrations backend/app/modules/connectors backend/app/agent/capabilities backend/tests
git commit -m "refactor: remove deprecated agent architecture"
```

Expected: commit 成功。

## Task 12: 最终验证和开发文档

**Files:**
- Create: `docs/architecture/windows-desktop-agent-core-loop.md`
- Verify: all test commands

- [ ] **Step 1: 创建核心闭环说明文档**

Create `docs/architecture/windows-desktop-agent-core-loop.md`:

```markdown
# Windows 桌面智能体核心闭环

本文件描述第一版可运行闭环：

1. Tauri Desktop Host 启动本地 LangGraph Agent Server。
2. 用户在 assistant-ui 页面手动启动 RFEM HTTP MCP server。
3. Tauri 写入 `%APPDATA%/OpenDesign/tool-registry/current.json`。
4. Agent Server 的 `agent` graph factory 在 run 开始时读取 Tool Registry snapshot。
5. Deep Agents 加载当前 MCP tools。
6. `read` 工具可直接执行。
7. `execute` 等危险工具通过 HITL interrupt 进入审批。
8. assistant-ui 渲染审批 UI，并通过 resume 决策继续 run。

本闭环不包含真实 RFEM SDK / COM / API 接入。第一版 RFEM MCP server 使用 mock client 验证架构路径。
```

- [ ] **Step 2: 运行 Python 单元测试**

Run:

```powershell
python -m pytest packages/tool-contracts/tests/test_schemas.py -q
cd apps/agent-server
python -m pytest tests -q
cd ..\..
cd packages/mcp-providers/dlubal-rfem
python -m pytest tests -q
```

Expected: 全部 PASS。

- [ ] **Step 3: 运行前端测试和构建**

Run:

```powershell
cd apps/desktop-host
npm test
npm run build
```

Expected: PASS。

- [ ] **Step 4: 运行 Rust 检查**

Run:

```powershell
cd apps/desktop-host/src-tauri
cargo check
```

Expected: PASS。

- [ ] **Step 5: 运行核心闭环 smoke script**

Run:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/smoke-core-loop.ps1
```

Expected: PASS。

- [ ] **Step 6: 提交最终文档**

Run:

```powershell
git add docs/architecture/windows-desktop-agent-core-loop.md
git commit -m "docs: describe desktop agent core loop"
```

Expected: commit 成功。

## Self-Review

Spec coverage:

- Tauri Desktop Host：Task 6、Task 7、Task 8。
- assistant-ui 前端：Task 6、Task 9。
- LangGraph Agent Server：Task 2、Task 3、Task 4、Task 8。
- Deep Agents graph factory：Task 4。
- MCP server：Task 5。
- Tool Registry：Task 1、Task 2、Task 7。
- 权限和 HITL：Task 3、Task 4、Task 9。
- 端到端数据流：Task 10。
- 旧目录删除：Task 11。
- 文档和验证：Task 12。

Plan constraints:

- 没有保留旧 `capabilities`、`connectors`、`integrations` 作为目标架构。
- 第一版没有加入 RAG、真实 RFEM SDK、OCR、截图或语音输入。
- 所有工具事实来源都经过 Tool Registry。
- Agent Server 使用单个 graph id `agent` 和 `make_agent` factory。
- 危险工具策略由 registry policy 转成 Deep Agents / LangChain HITL policy。
