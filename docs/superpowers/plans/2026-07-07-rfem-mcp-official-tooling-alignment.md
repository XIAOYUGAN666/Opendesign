# RFEM MCP Official Tooling Alignment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 `dlubal-rfem` MCP provider 迁到包内入口，改用官方短工具名，并补齐官方式工具审计、RFEM 脚本提示、orientation preamble 和 introspection 回归测试。

**Architecture:** Python MCP package 继续由 FastMCP 暴露 `/mcp` endpoint，Tauri Desktop Host 继续作为本地进程控制面。入口从顶层 `server.py` 改为 `python -m dlubal_rfem_mcp`，Agent Server 仍只通过固定 `http://127.0.0.1:8765/mcp` 和 MCP runtime discovery 使用工具。

**Tech Stack:** Python 3.12.10、uv、FastMCP 3.x、pytest、Tauri Rust、Cargo tests、Vitest、assistant-ui frontend tests。

## 全局约束

- MCP server 仍是 Tauri/Desktop 管理的本地子进程。
- Desktop/Tauri 继续采集 MCP 子进程 stdout/stderr 和生命周期日志。
- Agent Server 仍固定连接 `http://127.0.0.1:8765/mcp`，并通过 MCP `tools/list` runtime discovery 获取当前可见工具。
- 不引入 HTTP API key middleware、rate limit、诊断 CLI、远程 MCP endpoint 或用户自管理 MCP。
- 删除顶层 `apps/mcp-providers/dlubal-rfem/server.py`，不保留兼容 shim。
- 公开工具名只允许 `health_check`、`run_rfem_script`、`inspect_rfem_api`。
- 不保留旧 `dlubal_rfem_*` 工具名 alias。
- per-tool 审计日志只覆盖 `run_rfem_script` 和 `inspect_rfem_api`。
- per-tool 审计日志不记录 RFEM script `code`、RFEM API key、OpenDesign env file 内容、Dlubal `config.ini` 内容、用户 prompt、RFEM model/object 详情、client IP 或 `error_kind`。
- `run_rfem_script` 使用官方完整描述和官方 `_ORIENTATION_PREAMBLE` 行为。
- 对象 CRUD、Pydantic schema tools、RSTAB/RSECTION 合包不进入本次实现。

---

## 文件结构

创建：

- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/__main__.py`：包内进程入口，调用 `setup_logging()` 并启动 `mcp.run(transport="http", host="127.0.0.1", port=$PORT, path="/mcp")`。
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py`：官方式 JSON logging 和 `log_tool_call()`。

删除：

- `apps/mcp-providers/dlubal-rfem/server.py`：旧顶层 launcher，不保留 shim。

修改：

- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`：短工具名、官方描述、orientation preamble、工具审计。
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`：FastMCP server instructions 和 visibility snapshot 继续使用 `TOOL_DEFINITIONS`，但内容反映短工具名。
- `apps/mcp-providers/dlubal-rfem/tests/test_app.py`：工具名、入口、审计、preamble、描述测试。
- `apps/mcp-providers/dlubal-rfem/tests/test_introspection.py`：补齐 6 个官方回归场景。
- `apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py`：包内入口和无顶层 `server.py` contract。
- `apps/desktop-host/src-tauri/src/services/rfem_runtime.rs`：launch spec 改为 `python -m dlubal_rfem_mcp`，完整性检查改为包内入口。
- `apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`：installed 判定改为包内入口。
- `apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs`：测试夹具和断言改为包内入口。
- `apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs`：测试夹具和 installed 判定改为包内入口。
- `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`：测试夹具改为包内入口。
- `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`：visibility request 使用 `run_rfem_script`。
- `apps/desktop-host/src/test/commands.test.ts`：visibility command 测试使用 `run_rfem_script`。
- `apps/desktop-host/src/test/PluginWorkspace.test.tsx`：工具快照和 toggle 文案使用短工具名。
- `apps/desktop-host/src/test/tool-fallback.test.tsx`：示例 tool name 使用短工具名。
- `apps/mcp-providers/dlubal-rfem/README.md`：入口、工具名和审计说明。
- `docs/architecture/mcp-providers-architecture.md`：MCP server 目录结构、入口和工具名。
- `docs/architecture/windows-desktop-agent-core-loop.md`：RFEM 工具面和 Tauri 启动流程。
- `docs/current-architecture.md`：当前完成度中的 RFEM 工具面。

---

### Task 1: Python 包内入口迁移

**Files:**
- Create: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/__main__.py`
- Delete: `apps/mcp-providers/dlubal-rfem/server.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py`

**Interfaces:**
- Consumes: `dlubal_rfem_mcp.server.mcp`
- Produces: `dlubal_rfem_mcp.__main__.main() -> None`
- Produces: process command `python -m dlubal_rfem_mcp`

- [ ] **Step 1: 写失败测试，固定包内入口 contract**

在 `apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py` 中追加/替换入口结构断言：

```python
def test_rfem_mcp_package_has_module_entrypoint_and_no_top_level_server() -> None:
    package_root = Path(__file__).parents[1]
    package_dir = package_root / "dlubal_rfem_mcp"

    assert (package_dir / "__main__.py").is_file()
    assert not (package_root / "server.py").exists()
```

在 `apps/mcp-providers/dlubal-rfem/tests/test_app.py` 中移除 `import server`，新增包内入口测试：

```python
def test_package_main_runs_package_mcp_without_loading_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dlubal_rfem_mcp import __main__ as package_main

    calls: list[dict[str, object]] = []
    setup_calls: list[object] = []
    monkeypatch.setenv("PORT", "9876")
    monkeypatch.setattr(
        package_main,
        "mcp",
        SimpleNamespace(run=lambda **kwargs: calls.append(kwargs)),
    )
    monkeypatch.setattr(
        package_main,
        "setup_logging",
        lambda: setup_calls.append(True),
    )

    package_main.main()

    assert setup_calls == [True]
    assert calls == [
        {
            "transport": "http",
            "host": "127.0.0.1",
            "port": 9876,
            "path": "/mcp",
        }
    ]
```

- [ ] **Step 2: 运行失败测试确认当前入口不满足 contract**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_package_structure.py tests/test_app.py::test_package_main_runs_package_mcp_without_loading_settings -q
```

Expected: fails because `dlubal_rfem_mcp/__main__.py` does not exist and top-level `server.py` still exists.

- [ ] **Step 3: 创建 `dlubal_rfem_mcp/__main__.py`**

Create `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/__main__.py`:

```python
from __future__ import annotations

import os

from .logging_config import setup_logging
from .server import mcp


def main() -> None:
    setup_logging()
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "8765")),
        path="/mcp",
    )


if __name__ == "__main__":
    main()
```

This imports `logging_config.py`, which is created in Task 4. Until Task 4 lands, add the minimal temporary module in Step 4.

- [ ] **Step 4: 创建临时 `logging_config.py` 让入口测试可导入**

Create `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py` with the temporary content below. Task 4 replaces it with the full implementation.

```python
from __future__ import annotations


def setup_logging() -> None:
    return None
```

- [ ] **Step 5: 删除顶层 `server.py`**

Delete `apps/mcp-providers/dlubal-rfem/server.py`.

- [ ] **Step 6: 运行入口相关测试确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_package_structure.py tests/test_app.py::test_package_main_runs_package_mcp_without_loading_settings -q
```

Expected: pass.

- [ ] **Step 7: 提交入口迁移**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/__main__.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py apps/mcp-providers/dlubal-rfem/tests/test_app.py apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py
git add -u apps/mcp-providers/dlubal-rfem/server.py
git commit -m "refactor: move rfem mcp entrypoint into package"
```

---

### Task 2: Tauri 启动与安装判定迁移

**Files:**
- Modify: `apps/desktop-host/src-tauri/src/services/rfem_runtime.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`
- Modify: `apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs`
- Modify: `apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`

**Interfaces:**
- Consumes: package entrypoint `dlubal_rfem_mcp/__main__.py`
- Produces: `RfemRuntime::launch_spec(port).args == ["-m", "dlubal_rfem_mcp"]`
- Produces: package completeness predicate based on `dlubal_rfem_mcp/__main__.py`

- [ ] **Step 1: 写/更新 Rust 测试，固定新 launch spec**

在 `apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs` 增加测试 helper：

```rust
fn write_rfem_package_entry(package_dir: &std::path::Path) {
    fs::create_dir_all(package_dir.join("dlubal_rfem_mcp")).expect("package module");
    fs::write(package_dir.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");
    fs::write(package_dir.join("dlubal_rfem_mcp").join("server.py"), "").expect("server module");
}
```

将该文件中所有：

```rust
fs::write(package_dir.join("server.py"), "").expect("server");
```

替换为：

```rust
write_rfem_package_entry(&package_dir);
```

将 `launch_spec_passes_env_file_path_without_expanding_secret` 的 args 断言改为：

```rust
assert_eq!(
    spec.args,
    vec!["-m".to_string(), "dlubal_rfem_mcp".to_string()]
);
```

- [ ] **Step 2: 更新 plugin catalog 测试夹具**

在 `apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs` 中将 `copy_rfem_package` 的 `include_server` 改名为 `include_entrypoint`，并写入包内入口：

```rust
fn copy_rfem_package(target: &std::path::Path, include_entrypoint: bool) {
    fs::create_dir_all(target.join("dlubal_rfem_mcp")).expect("package");
    fs::write(
        target.join("pyproject.toml"),
        r#"[project]
name = "opendesign-dlubal-rfem-mcp"
version = "0.2.0"
description = "Dlubal RFEM FastMCP server"
"#,
    )
    .expect("pyproject");
    if include_entrypoint {
        fs::write(target.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");
    }
}
```

将 later install-state setup 改为：

```rust
fs::write(package.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");
```

- [ ] **Step 3: 更新 mcp command 测试夹具**

在 `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs` 中将：

```rust
fs::write(package_dir.join("server.py"), "").expect("server");
```

替换为：

```rust
fs::create_dir_all(package_dir.join("dlubal_rfem_mcp")).expect("package module");
fs::write(package_dir.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");
```

- [ ] **Step 4: 运行 Rust 测试确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test rfem_runtime_tests
cargo test --test plugin_catalog_tests
cargo test --test mcp_command_tests
```

Expected: failures in runtime/catalog implementation because production code still checks and launches `server.py`.

- [ ] **Step 5: 修改 `rfem_runtime.rs` launch spec**

In `apps/desktop-host/src-tauri/src/services/rfem_runtime.rs`, change:

```rust
args: vec!["server.py".to_string()],
```

to:

```rust
args: vec!["-m".to_string(), "dlubal_rfem_mcp".to_string()],
```

Add helper:

```rust
fn rfem_package_entrypoint(package_dir: &Path) -> PathBuf {
    package_dir.join("dlubal_rfem_mcp").join("__main__.py")
}
```

Change both package completeness checks:

```rust
if !package_dir.join("server.py").is_file() {
    return Err(anyhow!("RFEM MCP runtime package directory is incomplete"));
}
```

to:

```rust
if !rfem_package_entrypoint(&package_dir).is_file() {
    return Err(anyhow!("RFEM MCP runtime package directory is incomplete"));
}
```

- [ ] **Step 6: 修改 `plugin_catalog.rs` installed 判定**

In `apps/desktop-host/src-tauri/src/services/plugin_catalog.rs`, change:

```rust
let installed = package_dir.join("server.py").is_file();
```

to:

```rust
let installed = package_dir
    .join("dlubal_rfem_mcp")
    .join("__main__.py")
    .is_file();
```

- [ ] **Step 7: 运行 Rust 测试确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test rfem_runtime_tests
cargo test --test plugin_catalog_tests
cargo test --test mcp_command_tests
```

Expected: pass, unless the known local `STATUS_ENTRYPOINT_NOT_FOUND` binary-startup issue appears. If that blocker appears, record that compilation succeeded and the binary startup blocker is the same known environment issue.

- [ ] **Step 8: 提交 Tauri 入口迁移**

```powershell
git add apps/desktop-host/src-tauri/src/services/rfem_runtime.rs apps/desktop-host/src-tauri/src/services/plugin_catalog.rs apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs apps/desktop-host/src-tauri/tests/plugin_catalog_tests.rs apps/desktop-host/src-tauri/tests/mcp_command_tests.rs
git commit -m "refactor: launch rfem mcp via package module"
```

---

### Task 3: 官方短工具名 Contract 与可见性链路

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`
- Modify: `apps/desktop-host/src/test/commands.test.ts`
- Modify: `apps/desktop-host/src/test/PluginWorkspace.test.tsx`
- Modify: `apps/desktop-host/src/test/tool-fallback.test.tsx`

**Interfaces:**
- Produces: `TOOL_NAMES == ("health_check", "run_rfem_script", "inspect_rfem_api")`
- Produces: visibility keys `tool:health_check`, `tool:run_rfem_script`, `tool:inspect_rfem_api`
- Produces: FastMCP app instructions that mention `inspect_rfem_api` and `run_rfem_script`

- [ ] **Step 1: 更新 Python 工具名测试**

In `apps/mcp-providers/dlubal-rfem/tests/test_app.py`, change `test_tool_names_define_fastmcp_provider_contract`:

```python
def test_tool_names_define_fastmcp_provider_contract() -> None:
    assert TOOL_NAMES == (
        "health_check",
        "run_rfem_script",
        "inspect_rfem_api",
    )
```

Update all client calls and assertions:

```python
tools["health_check"]
tools["inspect_rfem_api"]
tools["run_rfem_script"]
app.disable(names={"run_rfem_script"}, components={"tool"})
await client.call_tool("run_rfem_script", {"code": "print('blocked')"})
await client.call_tool("inspect_rfem_api", {"query": "LoadCase"})
```

Add an explicit no-alias test:

```python
@pytest.mark.asyncio
async def test_old_prefixed_tool_names_are_not_exposed(tmp_path: Path) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    tools = await list_tools_by_name(app)

    assert "dlubal_rfem_health_check" not in tools
    assert "dlubal_rfem_run_rfem_script" not in tools
    assert "dlubal_rfem_inspect_rfem_api" not in tools
```

- [ ] **Step 2: 更新 Desktop visibility/frontend 测试**

In `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`, use:

```rust
let body = visibility_request_body("run_rfem_script", false);

assert_eq!(
    body,
    r#"{"toolName":"run_rfem_script","enabled":false}"#
);
```

In `apps/desktop-host/src/test/commands.test.ts`, use:

```ts
setMcpToolVisibility("server-a", "run_rfem_script", false)
```

and assert:

```ts
toolName: "run_rfem_script",
```

In `apps/desktop-host/src/test/PluginWorkspace.test.tsx`, change visible tools to:

```ts
mocks.visibleTools = [
  {
    key: "tool:health_check",
    name: "health_check",
    title: "Read RFEM health",
    description: "Read MCP server and RFEM connection health.",
    tags: ["rfem", "read", "health"],
    enabled: true,
  },
  {
    key: "tool:run_rfem_script",
    name: "run_rfem_script",
    title: "Run RFEM script",
    description: "Execute validated Python with app, rfem, common, and math.",
    tags: ["rfem", "execute", "script", "destructive"],
    enabled: false,
  },
];
```

Update switch names and assertions:

```ts
await user.click(screen.getByRole("switch", { name: "禁用 health_check" }));
expect(mocks.setToolVisibility).toHaveBeenCalledWith(RFEM_SERVER_ID, "health_check", false);

await user.click(screen.getByRole("switch", { name: "启用 run_rfem_script" }));
expect(mocks.setToolVisibility).toHaveBeenCalledWith(RFEM_SERVER_ID, "run_rfem_script", true);
```

In `apps/desktop-host/src/test/tool-fallback.test.tsx`, change the RFEM example to:

```ts
toolName: "run_rfem_script",
```

- [ ] **Step 3: 运行 contract 测试确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q

cd D:\AI\Opendesign\apps\desktop-host
npm test -- commands PluginWorkspace tool-fallback

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_tool_visibility_tests
```

Expected: Python tests fail until `tools.py` and `server.py` are updated. Desktop tests may pass immediately if only test literals changed around generic plumbing; keep them in this task because they protect against old literals.

- [ ] **Step 4: 修改 `tools.py` 工具定义 keys**

In `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`, change `TOOL_DEFINITIONS` keys/names:

```python
TOOL_DEFINITIONS = {
    "health_check": RfemToolDefinition(
        name="health_check",
        description="Read MCP server and RFEM connection health.",
        annotations=read_annotations("Read RFEM health"),
        tags={"rfem", "read", "health"},
    ),
    "run_rfem_script": RfemToolDefinition(
        name="run_rfem_script",
        description=RFEM_SCRIPT_TOOL_DESCRIPTION,
        annotations=destructive_annotations("Run RFEM script"),
        tags={"rfem", "execute", "script", "destructive"},
    ),
    "inspect_rfem_api": RfemToolDefinition(
        name="inspect_rfem_api",
        description=RFEM_INSPECT_TOOL_DESCRIPTION,
        annotations=read_annotations("Inspect RFEM API"),
        tags={"rfem", "read", "schema"},
    ),
}
```

Update lookups:

```python
health_tool = TOOL_DEFINITIONS["health_check"]
script_tool = TOOL_DEFINITIONS["run_rfem_script"]
inspect_tool = TOOL_DEFINITIONS["inspect_rfem_api"]
```

- [ ] **Step 5: 修改 `server.py` FastMCP instructions**

In `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`, change instructions:

```python
instructions=(
    "RFEM 6 MCP server. Use inspect_rfem_api to discover exact installed "
    "API names, then run_rfem_script to execute Python against the running "
    "RFEM gRPC API."
),
```

- [ ] **Step 6: 运行 contract 测试确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q

cd D:\AI\Opendesign\apps\desktop-host
npm test -- commands PluginWorkspace tool-fallback

cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_tool_visibility_tests
```

Expected: pass, subject to the known local Rust binary-startup blocker if it occurs after compilation.

- [ ] **Step 7: 搜索旧工具名残留**

Run:

```powershell
Select-String -Path 'D:\AI\Opendesign\apps\**\*','D:\AI\Opendesign\docs\**\*.md' -Pattern 'dlubal_rfem_health_check|dlubal_rfem_run_rfem_script|dlubal_rfem_inspect_rfem_api' -ErrorAction SilentlyContinue
```

Expected: only historical specs/plans may mention old names as migration context. Runtime code, active tests, README, and active architecture docs must not claim old names are current.

- [ ] **Step 8: 提交短工具名 contract**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py apps/mcp-providers/dlubal-rfem/tests/test_app.py apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs apps/desktop-host/src/test/commands.test.ts apps/desktop-host/src/test/PluginWorkspace.test.tsx apps/desktop-host/src/test/tool-fallback.test.tsx
git commit -m "refactor: use official rfem mcp tool names"
```

---

### Task 4: 官方式 Per-Tool 审计日志

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`

**Interfaces:**
- Produces: `setup_logging(level: str = "INFO", json_output: bool = True) -> None`
- Produces: `log_tool_call(tool_name: str, duration_ms: float, success: bool) -> None`
- Produces: audit logger name `dlubal_rfem_mcp.audit`

- [ ] **Step 1: 写 logging_config 单元测试**

Add imports in `tests/test_app.py`:

```python
import json
import logging
```

Add tests:

```python
def test_json_formatter_emits_safe_audit_fields() -> None:
    from dlubal_rfem_mcp.logging_config import JSONFormatter

    record = logging.LogRecord(
        "dlubal_rfem_mcp.audit",
        logging.INFO,
        __file__,
        1,
        "Tool call: %s (%.0fms, %s)",
        ("run_rfem_script", 12.3, "ok"),
        None,
    )
    record.tool_name = "run_rfem_script"
    record.duration_ms = 12
    record.success = True

    payload = json.loads(JSONFormatter().format(record))

    assert payload["logger"] == "dlubal_rfem_mcp.audit"
    assert payload["tool_name"] == "run_rfem_script"
    assert payload["duration_ms"] == 12
    assert payload["success"] is True
    assert "api_key" not in payload
    assert "client_ip" not in payload
    assert "error_kind" not in payload
```

- [ ] **Step 2: 写工具审计行为测试**

Add helper in `tests/test_app.py`:

```python
def audit_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [
        record
        for record in caplog.records
        if record.name == "dlubal_rfem_mcp.audit"
    ]
```

Add success and no-sensitive-content test:

```python
@pytest.mark.asyncio
async def test_run_rfem_script_audits_success_without_script_body(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(FakeApp()),
        rfem_module=SimpleNamespace(),
        common_module=SimpleNamespace(),
        api_inspector=lambda query: query,
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            result = await client.call_tool(
                "run_rfem_script",
                {"code": "print('secret-script-body')"},
            )

    assert "secret-script-body" in result.data
    records = audit_records(caplog)
    assert len(records) == 1
    assert records[0].tool_name == "run_rfem_script"
    assert records[0].success is True
    assert isinstance(records[0].duration_ms, int)
    assert "secret-script-body" not in records[0].getMessage()
    assert not hasattr(records[0], "api_key")
    assert not hasattr(records[0], "client_ip")
    assert not hasattr(records[0], "error_kind")
```

Add failure/no-health audit tests:

```python
@pytest.mark.asyncio
async def test_run_rfem_script_audits_sandbox_rejection(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(FakeApp()),
        rfem_module=SimpleNamespace(),
        common_module=SimpleNamespace(),
        api_inspector=lambda query: query,
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            result = await client.call_tool("run_rfem_script", {"code": "open('secret.txt')"})

    assert "Access to 'open' is not allowed." in result.data
    records = audit_records(caplog)
    assert len(records) == 1
    assert records[0].tool_name == "run_rfem_script"
    assert records[0].success is False
    assert "secret.txt" not in records[0].getMessage()


@pytest.mark.asyncio
async def test_inspect_rfem_api_audits_success_and_failure(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: "LoadCase fields",
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            result = await client.call_tool("inspect_rfem_api", {"query": "LoadCase"})

    assert result.data == "LoadCase fields"
    records = audit_records(caplog)
    assert len(records) == 1
    assert records[0].tool_name == "inspect_rfem_api"
    assert records[0].success is True

    def failing_inspector(_: str) -> str:
        raise RuntimeError("inspect boom")

    failing_app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=failing_inspector,
    )
    caplog.clear()

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(failing_app) as client:
            failed = await client.call_tool("inspect_rfem_api", {"query": "LoadCase"})

    assert "inspect_rfem_api error: inspect boom" == failed.data
    records = audit_records(caplog)
    assert len(records) == 1
    assert records[0].tool_name == "inspect_rfem_api"
    assert records[0].success is False


@pytest.mark.asyncio
async def test_health_check_does_not_emit_tool_audit_log(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            await client.call_tool("health_check", {})

    assert audit_records(caplog) == []
```

- [ ] **Step 3: 运行测试确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

Expected: audit tests fail until full `logging_config.py` and tool calls are implemented.

- [ ] **Step 4: 实现 `logging_config.py`**

Replace `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py`:

```python
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0]:
            entry["exception"] = self.formatException(record.exc_info)
        for key in ("tool_name", "duration_ms", "success"):
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        return json.dumps(entry, ensure_ascii=False)


def setup_logging(level: str = "INFO", json_output: bool = True) -> None:
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if json_output:
        handler.setFormatter(JSONFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
    root.addHandler(handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def log_tool_call(tool_name: str, duration_ms: float, success: bool) -> None:
    logger = logging.getLogger("dlubal_rfem_mcp.audit")
    logger.info(
        "Tool call: %s (%.0fms, %s)",
        tool_name,
        duration_ms,
        "ok" if success else "error",
        extra={
            "tool_name": tool_name,
            "duration_ms": round(duration_ms),
            "success": success,
        },
    )
```

- [ ] **Step 5: 在 `tools.py` 接入审计**

Add import:

```python
import time
```

Add:

```python
from .logging_config import log_tool_call
```

In `tool_run_rfem_script`, add:

```python
start = time.monotonic()
```

Before each return path:

```python
log_tool_call("run_rfem_script", (time.monotonic() - start) * 1000, False)
return error
```

For success:

```python
duration_ms = (time.monotonic() - start) * 1000
...
if status == "Success":
    log_tool_call("run_rfem_script", duration_ms, True)
    ...
log_tool_call("run_rfem_script", duration_ms, False)
return status
```

For exceptions:

```python
except RuntimeError as exc:
    log_tool_call("run_rfem_script", (time.monotonic() - start) * 1000, False)
    return f"CRITICAL: {exc}"
except Exception as exc:
    log_tool_call("run_rfem_script", (time.monotonic() - start) * 1000, False)
    return f"CRITICAL: Could not connect to RFEM. Is it running? Error: {exc}"
```

In `tool_inspect_rfem_api`, change:

```python
def tool_inspect_rfem_api(query: str) -> str:
    start = time.monotonic()
    try:
        result = api_inspector(query)
        log_tool_call("inspect_rfem_api", (time.monotonic() - start) * 1000, True)
        return result
    except Exception as exc:
        log_tool_call("inspect_rfem_api", (time.monotonic() - start) * 1000, False)
        return f"inspect_rfem_api error: {exc}"
```

Do not add audit logging to `tool_health_check`.

- [ ] **Step 6: 运行审计测试确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

Expected: pass.

- [ ] **Step 7: 提交审计日志**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py apps/mcp-providers/dlubal-rfem/tests/test_app.py
git commit -m "feat: audit rfem mcp tool calls"
```

---

### Task 5: 官方 RFEM 描述与 Orientation Preamble

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`

**Interfaces:**
- Produces: `RFEM_SCRIPT_TOOL_DESCRIPTION: str`
- Produces: `RFEM_INSPECT_TOOL_DESCRIPTION: str`
- Produces: `_ORIENTATION_PREAMBLE: str`

- [ ] **Step 1: 写描述和 preamble 行为测试**

Add to `tests/test_app.py`:

```python
@pytest.mark.asyncio
async def test_run_rfem_script_description_matches_official_guidance(
    tmp_path: Path,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(),
        api_inspector=lambda query: query,
    )

    tools = await list_tools_by_name(app)
    description = tools["run_rfem_script"].description

    assert "CRITICAL DATA TYPES (Protobuf gRPC)" in description
    assert "definition_nodes, nodes, members: ALWAYS int lists" in description
    assert "Example" in description
    assert "simply supported beam" in description
    assert "inspect_rfem_api" in description
    assert "dlubal_rfem_inspect_rfem_api" not in description
```

Add a fake app that supports official orientation lookup:

```python
class FakeGeneralSettings:
    GLOBAL_AXES_ORIENTATION_ZUP = "ZUP"

    def __init__(self, orientation: str) -> None:
        self.global_axes_orientation = orientation


class FakeBaseData:
    def __init__(self, orientation: str) -> None:
        self.general_settings = FakeGeneralSettings(orientation)


class FakeRfemModule:
    answer = 7

    class BaseData:
        GeneralSettings = FakeGeneralSettings


class FakeApp:
    def __init__(self, orientation: str = "DOWN") -> None:
        self.orientation = orientation

    def value(self) -> int:
        return 42

    def get_base_data(self) -> FakeBaseData:
        return FakeBaseData(self.orientation)
```

Update existing expected output tests:

```python
assert result.data == "Output:\n[Z-axis: DOWN, gravity_sign=1]\n42 7\n"
```

Add helper behavior test:

```python
@pytest.mark.asyncio
async def test_run_rfem_script_exposes_official_orientation_helpers(
    tmp_path: Path,
) -> None:
    app = create_app(
        make_settings(tmp_path),
        session=make_session(FakeApp("ZUP")),
        rfem_module=FakeRfemModule,
        common_module=SimpleNamespace(),
        api_inspector=lambda query: query,
    )

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print(z_up, gravity_sign, z(3))"},
        )

    assert result.data == "Output:\n[Z-axis: UP, gravity_sign=-1]\nTrue -1 3\n"
```

- [ ] **Step 2: 运行测试确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

Expected: description and output assertions fail until official content and preamble are implemented.

- [ ] **Step 3: 在 `tools.py` 添加官方描述常量**

Add near tool definitions:

```python
RFEM_SCRIPT_TOOL_DESCRIPTION = """Executes Python code against RFEM 6. Use this as the FIRST tool for any RFEM interaction — it connects internally and returns a clear error if RFEM is unreachable.

Available objects: 'app' (RFEM Application), 'rfem' (dlubal.api.rfem module), 'common' (dlubal.api.common module), 'math'.
No imports or 'with' blocks needed.

CRITICAL DATA TYPES (Protobuf gRPC):
- definition_nodes, nodes, members: ALWAYS int lists e.g. [1, 2] — NEVER strings!
- Enum fields: full label string e.g. "ANALYSIS_TYPE_GEOMETRICALLY_LINEAR", "TYPE_BEAM"
- load_direction: "LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH"

Example — create a simply supported beam:
  app.delete_all_objects()
  app.create_object(rfem.structure_core.Material(no=1, name="S235"))
  app.create_object(rfem.structure_core.CrossSection(no=1, name="IPE 240", material=1))
  app.create_object(rfem.structure_core.Node(no=1, coordinate_1=0.0, coordinate_2=0.0, coordinate_3=0.0))
  app.create_object(rfem.structure_core.Node(no=2, coordinate_1=6.0, coordinate_2=0.0, coordinate_3=0.0))
  app.create_object(rfem.structure_core.Line(no=1, definition_nodes=[1, 2]))
  app.create_object(rfem.structure_core.Member(no=1, line=1, cross_section_start=1))
  app.create_object(rfem.types_for_nodes.NodalSupport(no=1, nodes=[1], spring_x=float('inf'), spring_y=float('inf'), spring_z=float('inf')))
  app.create_object(rfem.types_for_nodes.NodalSupport(no=2, nodes=[2], spring_y=float('inf'), spring_z=float('inf')))
  app.create_object(rfem.loading.StaticAnalysisSettings(no=1, analysis_type="ANALYSIS_TYPE_GEOMETRICALLY_LINEAR"))
  app.create_object(rfem.loading.LoadCase(no=1, name="LC1", static_analysis_settings=1, to_solve=True))
  app.create_object(rfem.loads.MemberLoad(no=1, load_type="LOAD_TYPE_FORCE", members=[1], load_case=1, load_distribution="LOAD_DISTRIBUTION_UNIFORM", load_direction="LOAD_DIRECTION_GLOBAL_Z_OR_USER_DEFINED_W_TRUE_LENGTH", magnitude=-10000))

Use inspect_rfem_api first to confirm exact installed classes, fields, enum values, relation fields, and app method signatures.
"""
```

Add inspect description:

```python
RFEM_INSPECT_TOOL_DESCRIPTION = """Look up the EXACT RFEM API field names, types, enum values, AND app method signatures from the INSTALLED RFEM build — copy them verbatim into run_rfem_script. Deterministic and version-exact; works even when RFEM is NOT running (no connection needed).

Use this to find the precise identifier/signature to type.

Query forms:
- Object:            inspect_rfem_api("LoadCase")              -> fields with types, enums, relations
- Object (filtered): inspect_rfem_api("LoadCase weight")       -> only fields matching the term(s)
- Enum (filtered):   inspect_rfem_api("ActionCategory office") -> matching enum value names (never dumps all 400+)
- Method:            inspect_rfem_api("set_base_data")         -> the app.* method signature (e.g. keyword-only args)
- Keyword search:    inspect_rfem_api("concrete addon")        -> ranked matches across classes/fields/enums/methods

Examples that prevent common mistakes:
- inspect_rfem_api("concrete addon")  -> base_data.addons.concrete_design_active
- inspect_rfem_api("stress")          -> stress_strain_analysis_active  (NOT stress_analysis_active)
- inspect_rfem_api("set_base_data")   -> set_base_data(*, base_data=..., ...) — base_data is KEYWORD-only
- inspect_rfem_api("ActionCategory office") -> the exact enum value to assign to LoadCase.action_category
"""
```

- [ ] **Step 4: 添加官方 `_ORIENTATION_PREAMBLE` 并拼接执行**

Add constant:

```python
_ORIENTATION_PREAMBLE = """\
try:
    _bd_orient = app.get_base_data()
    z_up = (_bd_orient.general_settings.global_axes_orientation ==
            rfem.BaseData.GeneralSettings.GLOBAL_AXES_ORIENTATION_ZUP)
except Exception:
    z_up = False
gravity_sign = -1 if z_up else 1
z = (lambda h: h) if z_up else (lambda h: -h)
print("[Z-axis: " + ("UP" if z_up else "DOWN") + ", gravity_sign=" + str(gravity_sign) + "]")

def refresh_orientation():
    global z_up, gravity_sign, z
    try:
        _bd2 = app.get_base_data()
        z_up = (_bd2.general_settings.global_axes_orientation ==
                rfem.BaseData.GeneralSettings.GLOBAL_AXES_ORIENTATION_ZUP)
    except Exception:
        z_up = False
    gravity_sign = -1 if z_up else 1
    z = (lambda h: h) if z_up else (lambda h: -h)
    print("[Orientation refreshed: Z-" + ("UP" if z_up else "DOWN") + "]")

"""
```

Change script execution:

```python
exec(_ORIENTATION_PREAMBLE + code, safe_globals, safe_globals)
```

- [ ] **Step 5: 运行 Python package tests**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

Expected: pass.

- [ ] **Step 6: 提交官方描述和 preamble**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py apps/mcp-providers/dlubal-rfem/tests/test_app.py
git commit -m "feat: align rfem script tool guidance"
```

---

### Task 6: Introspection 官方回归测试补齐

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_introspection.py`

**Interfaces:**
- Consumes: `load_inspector() -> Callable[[str], str]`
- Produces: 6 additional skip-aware tests

- [ ] **Step 1: 添加 6 个官方回归测试**

Append to `apps/mcp-providers/dlubal-rfem/tests/test_introspection.py`:

```python
def test_concrete_addon_keyword_search() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("concrete addon")
    assert "concrete_design_active" in out


def test_qualified_enum_path_lookup() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("rfem.loading.LoadCase.ActionCategory office")
    assert "rfem.loading.LoadCase.ActionCategory" in out
    assert "OFFICE" in out.upper()


def test_delete_object_signature_is_obj_not_kwargs() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("delete_object")
    assert "delete_object(obj" in out


def test_coordinate_system_local_enum_value() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("CoordinateSystemType local")
    assert "COORDINATE_SYSTEM_TYPE_LOCAL" in out


def test_tree_table_helper_functions_are_indexed() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("get_value_by_path")
    assert "common.tree_table.get_value_by_path" in out
    assert "path" in out


def test_tree_table_helpers_findable_by_topic() -> None:
    inspect_rfem_api = load_inspector()
    out = inspect_rfem_api("tree table")
    assert "get_value_by_path" in out or "get_values_by_key" in out
```

- [ ] **Step 2: 运行 introspection 测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_introspection.py -q
```

Expected: pass on machines with `dlubal.api.rfem`; skip on machines without RFEM API descriptors.

- [ ] **Step 3: 提交 introspection 回归覆盖**

```powershell
git add apps/mcp-providers/dlubal-rfem/tests/test_introspection.py
git commit -m "test: cover official rfem introspection cases"
```

---

### Task 7: 文档同步

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/README.md`
- Modify: `docs/architecture/mcp-providers-architecture.md`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify: `docs/current-architecture.md`
- Inspect and modify when matched: `docs/architecture/desktop-host-tauri-architecture.md`
- Inspect and modify when matched: `docs/DEVELOPMENT_TESTING.md`

**Interfaces:**
- Produces: active docs that describe `python -m dlubal_rfem_mcp`
- Produces: active docs that describe tools `health_check`, `inspect_rfem_api`, `run_rfem_script`

- [ ] **Step 1: 更新 RFEM README**

In `apps/mcp-providers/dlubal-rfem/README.md`, replace current tools list with:

```markdown
当前工具面收敛为官方最小闭环：

- `health_check`：读取 MCP server / RFEM API 连接状态。
- `inspect_rfem_api`：反射本机已安装 `dlubal.api.rfem` 的对象字段、enum、关系和 `app.*` 方法签名；不连接 RFEM。
- `run_rfem_script`：在已运行 RFEM API 会话上执行受限 Python 脚本，使用官方 RFEM 脚本提示和 orientation preamble。
```

Update package layout:

```markdown
apps/mcp-providers/dlubal-rfem/
  pyproject.toml
  dlubal_rfem_mcp/
    __main__.py          # python -m dlubal_rfem_mcp entrypoint
    logging_config.py    # per-tool audit logging
    server.py            # FastMCP app factory and visibility route
    tools.py             # public tool registration, TOOL_NAMES, script execution
    sandbox.py           # AST validator and SAFE_BUILTINS
    settings.py          # env/config.ini settings
    session.py           # per-call RFEM API connection wrapper
    lifecycle.py         # health/install helpers
    introspection/       # installed dlubal.api.rfem reflection
```

Add audit note:

```markdown
`run_rfem_script` 和 `inspect_rfem_api` 会输出结构化 per-tool 审计日志到 stdout；Desktop/Tauri 通过现有 MCP 子进程日志采集展示这些日志。审计日志不记录脚本内容、API key、prompt、RFEM 对象详情、client IP 或 `error_kind`。`health_check` 不输出 per-tool 审计日志。
```

- [ ] **Step 2: 更新 MCP servers architecture**

In `docs/architecture/mcp-providers-architecture.md`, update current implementation bullets:

```markdown
- `apps/mcp-providers/dlubal-rfem` 已存在，包含 `pyproject.toml`、`uv.lock`、`dlubal_rfem_mcp/` 和 tests；进程入口是 `python -m dlubal_rfem_mcp`。
- `dlubal_rfem_mcp.__main__` 使用 FastMCP HTTP transport，默认 host 为 `127.0.0.1`，endpoint path 为 `/mcp`，端口从 `PORT` 环境变量读取，默认 `8765`。
- `dlubal_rfem_mcp.tools.TOOL_NAMES` 当前列出 3 个 RFEM tools：`health_check`、`inspect_rfem_api`、`run_rfem_script`。
```

Update directory examples to remove top-level `server.py` and include `__main__.py` / `logging_config.py`.

Update development flow step 4:

```markdown
4. 在 provider package 内提供 `__main__.py`，通过 `python -m <provider_python_package>` 启动 FastMCP HTTP server，并使用 `/mcp` path。
```

- [ ] **Step 3: 更新 core loop 和 current architecture**

In `docs/architecture/windows-desktop-agent-core-loop.md`, update the RFEM tool surface line:

```markdown
- `dlubal-rfem` 当前工具面是官方最小闭环：`health_check`、`inspect_rfem_api`、`run_rfem_script`。对象 CRUD / Pydantic schema tools 已移除，后续如恢复必须重新设计并提供真实 RFEM E2E 证据。
```

Update sequence diagram process line:

```mermaid
Runtime->>Proc: python -m dlubal_rfem_mcp with PORT
```

In `docs/current-architecture.md`, update the RFEM completion bullet:

```markdown
- 第一方 RFEM MCP server 已迁到 `apps/mcp-providers/dlubal-rfem` 的 `dlubal_rfem_mcp` 包，使用包内入口 `python -m dlubal_rfem_mcp` 启动 FastMCP HTTP `/mcp`，并暴露官方最小闭环 3 个 tools：`health_check`、`inspect_rfem_api`、`run_rfem_script`；tools 带有 FastMCP annotations/tags，并提供本地 `/opendesign/visibility/tools` custom route。
```

- [ ] **Step 4: 搜索并更新其他 active docs**

Run:

```powershell
Select-String -Path 'D:\AI\Opendesign\docs\**\*.md','D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem\README.md' -Pattern 'dlubal_rfem_health_check|dlubal_rfem_run_rfem_script|dlubal_rfem_inspect_rfem_api|start server.py| server.py' -ErrorAction SilentlyContinue
```

For active architecture/testing docs, replace old tool names and old entrypoint facts. Leave historical specs/plans untouched unless they claim to be current source of truth.

- [ ] **Step 5: 提交文档同步**

```powershell
git add apps/mcp-providers/dlubal-rfem/README.md docs/architecture/mcp-providers-architecture.md docs/architecture/windows-desktop-agent-core-loop.md docs/current-architecture.md
git add docs/architecture/desktop-host-tauri-architecture.md docs/DEVELOPMENT_TESTING.md
git commit -m "docs: update rfem mcp entrypoint and tools"
```

如果 `docs/architecture/desktop-host-tauri-architecture.md` 或 `docs/DEVELOPMENT_TESTING.md` 没有命中当前事实引用，不要把它们加入 `git add`。

---

### Task 8: 全量验证与图谱更新

**Files:**
- Modify: `graphify-out/**` via `graphify update .`

**Interfaces:**
- Consumes: completed Tasks 1-7
- Produces: verified RFEM MCP package, desktop runtime tests, frontend tests, active docs, updated graphify output

- [ ] **Step 1: 运行 RFEM MCP Python tests**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

Expected: pass, with existing introspection skips only when `dlubal.api.rfem` is unavailable.

- [ ] **Step 2: 运行 Desktop frontend tests touched by tool names**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- commands PluginWorkspace tool-fallback
```

Expected: pass.

- [ ] **Step 3: 运行 Tauri focused checks**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo check --tests
cargo test --test rfem_runtime_tests
cargo test --test plugin_catalog_tests
cargo test --test mcp_tool_visibility_tests
cargo test --test mcp_command_tests
```

Expected: pass. If local Rust test binaries block with the known `STATUS_ENTRYPOINT_NOT_FOUND` startup issue after compilation, record the exact command and that no Rust assertion failure was observed.

- [ ] **Step 4: 搜索旧 contract 残留**

Run:

```powershell
Select-String -Path 'D:\AI\Opendesign\apps\agent-server\**\*.py','D:\AI\Opendesign\apps\desktop-host\**\*','D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem\**\*','D:\AI\Opendesign\docs\**\*.md' -Pattern 'dlubal_rfem_health_check|dlubal_rfem_run_rfem_script|dlubal_rfem_inspect_rfem_api|python server.py|start server.py' -ErrorAction SilentlyContinue
```

Expected: old tool names and old entrypoint are absent from runtime code, active tests, README, and active architecture docs. Historical specs/plans may retain old terms as historical context.

- [ ] **Step 5: 更新 graphify**

Run:

```powershell
cd D:\AI\Opendesign
graphify update .
```

Expected: graph update completes. Dirty graphify output is expected and should be included only if project convention requires it for graph currency.

- [ ] **Step 6: 最终提交验证后变更**

If graphify output is tracked and should be included, stage it with the code/docs changes. Otherwise stage only source, tests, and docs:

```powershell
git status --short
git add apps/mcp-providers/dlubal-rfem apps/desktop-host/src-tauri/src/services/rfem_runtime.rs apps/desktop-host/src-tauri/src/services/plugin_catalog.rs apps/desktop-host/src-tauri/tests apps/desktop-host/src/test docs/architecture docs/current-architecture.md
git commit -m "chore: verify rfem mcp tooling alignment"
```

If there are already task-level commits, use this final commit only for graph/docs cleanup left after verification.

---

## 自检清单

- 规格覆盖：
  - Entry migration: Tasks 1-2.
  - Short official tool names: Task 3.
  - Per-tool audit logging: Task 4.
  - Official run script description and preamble: Task 5.
  - Six introspection regression tests: Task 6.
  - Docs update: Task 7.
  - Verification and graph update: Task 8.
- 占位符扫描：
  - 计划中没有占位章节，也没有未指定的测试命令。
  - 每个任务都列出明确文件和具体预期输出。
- 类型一致性：
  - 公开工具名统一为 `health_check`、`run_rfem_script`、`inspect_rfem_api`。
  - Python 入口统一为 `dlubal_rfem_mcp.__main__.main()`。
  - Rust 启动参数统一为 `["-m", "dlubal_rfem_mcp"]`。
