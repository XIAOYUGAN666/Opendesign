# MCP Desktop 控制面 E2E 实施计划

> **给 agentic workers：** 必须使用子技能 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans`，按任务逐项执行本计划。所有步骤使用 checkbox（`- [ ]`）语法方便跟踪。

**目标：** 让 desktop-host 成为唯一的本地 MCP server process manager，并让 agent-server 只消费官方 MCP server config。

**架构：** Desktop-host 负责本地 MCP server 的 install/start/stop/health/port/process。Agent-server 只读取受信任的 `{"transport":"http","url":".../mcp"}` config，并通过 `MultiServerMCPClient` 加载 tools；它不启动本地进程、不猜测端口、不保存 endpoint registry，也不把 RFEM 当成默认主线 workflow。

**技术栈：** Tauri、Rust、FastMCP、uv、Python 3.12.10、`langchain-mcp-adapters`、pytest、Cargo tests、手动 RFEM E2E 证据。

---

## 范围检查

本计划假设后端主线计划已经引入 `app/agent/mainline/mcp.py`。它负责收紧 desktop 侧边界，并增加 E2E 证据模板。

本计划不把 RFEM 增加为默认 provider。`packages/mcp-servers/dlubal-rfem` 只是一个显式启用的外部 MCP server，用于 E2E。

本计划不延续旧 `provider_runtime` 命名。如果当前代码中仍存在 `provider_runtime.rs` / `provider_runtime_registry.rs`，执行本计划时必须重命名为 `mcp_server_runtime.rs` / `mcp_server_runtime_registry.rs`，并同步更新 module、tests 和 imports。

## 文件结构

- 修改：`apps/desktop-host/src-tauri/src/domain/mcp_manifest.rs`
- 修改：`apps/desktop-host/src-tauri/src/domain/mcp_server.rs`
- 重命名或修改：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime.rs`
- 重命名或修改：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- 修改：`apps/desktop-host/src-tauri/src/commands/mcp_servers.rs`
- 修改：`apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`
- 重命名或修改：`apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs`
- 修改：`packages/mcp-servers/dlubal-rfem/manifest.json`
- 修改：`packages/mcp-servers/dlubal-rfem/server.py`
- 新建：`docs/superpowers/evidence/dlubal-rfem-mcp-e2e-template.md`
- 新建：`apps/agent-server/tests/agent/mainline/test_mcp_missing_interrupt_contract.py`

## 任务 1：把 MCP Manifest 限定为 Desktop 部署元数据

**文件：**
- 修改：`packages/mcp-servers/dlubal-rfem/manifest.json`
- 修改：`apps/desktop-host/src-tauri/src/domain/mcp_manifest.rs`
- 修改：`apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`

- [ ] **步骤 1：写 manifest 边界测试**

把这个测试加入 `apps/desktop-host/src-tauri/tests/mcp_command_tests.rs`：

```rust
#[test]
fn dlubal_manifest_uses_streamable_http_mcp_path() {
    let manifest = std::fs::read_to_string("../../packages/mcp-servers/dlubal-rfem/manifest.json")
        .expect("manifest should be readable");
    let json: serde_json::Value = serde_json::from_str(&manifest).expect("valid manifest json");

    assert_eq!(json["transport"]["type"], "http");
    assert_eq!(json["transport"]["endpointMode"], "streamable_http");
    assert_eq!(json["transport"]["path"], "/mcp");
    assert!(json["transport"].get("command").is_none());
    assert!(json["transport"].get("cwd").is_none());
    assert!(json["transport"].get("env").is_none());
}
```

- [ ] **步骤 2：运行 Rust 测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_command_tests dlubal_manifest_uses_streamable_http_mcp_path
```

预期：如果 manifest 仍包含暗示 agent-server process control 的字段，测试失败。

- [ ] **步骤 3：规范化 manifest**

确保 `packages/mcp-servers/dlubal-rfem/manifest.json` 使用这个 transport 形状：

```json
{
  "id": "dlubal-rfem",
  "name": "Dlubal RFEM MCP Server",
  "runtime": "python",
  "transport": {
    "type": "http",
    "endpointMode": "streamable_http",
    "host": "127.0.0.1",
    "portEnv": "PORT",
    "path": "/mcp"
  }
}
```

保留 desktop-host 测试仍在使用的既有非 transport metadata 字段。

- [ ] **步骤 4：更新 Rust manifest parser**

在 `mcp_manifest.rs` 中，确保 `transport.path` 被解析为字面 endpoint path，并且 transport object 不接受 process 字段。

公开解析结构应暴露：

```rust
pub struct McpTransportManifest {
    pub transport_type: String,
    pub endpoint_mode: String,
    pub host: String,
    pub port_env: String,
    pub path: String,
}
```

- [ ] **步骤 5：运行 manifest 测试**

运行：

```powershell
cargo test --test mcp_command_tests dlubal_manifest_uses_streamable_http_mcp_path
```

预期：测试通过。

- [ ] **步骤 6：提交**

运行：

```powershell
git add packages/mcp-servers/dlubal-rfem/manifest.json apps/desktop-host/src-tauri/src/domain/mcp_manifest.rs apps/desktop-host/src-tauri/tests/mcp_command_tests.rs
git commit -m "feat(desktop): enforce mcp manifest deployment boundary"
```

## 任务 2：让 MCP Server Runtime 输出官方 MCP Config

**文件：**
- 重命名或修改：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime.rs`
- 重命名或修改：`apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- 重命名或修改：`apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs`

- [ ] **步骤 1：写官方 config 测试**

加入 `mcp_server_runtime_tests.rs`：

```rust
#[test]
fn running_mcp_server_exports_only_official_mcp_config() {
    let config = opendesign_desktop_host::services::mcp_server_runtime::official_mcp_config(
        "127.0.0.1",
        8765,
        "/mcp",
    );

    assert_eq!(config["transport"], "http");
    assert_eq!(config["url"], "http://127.0.0.1:8765/mcp");
    assert!(config.get("command").is_none());
    assert!(config.get("cwd").is_none());
    assert!(config.get("env").is_none());
    assert!(config.get("port").is_none());
}
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
cargo test --test mcp_server_runtime_tests running_mcp_server_exports_only_official_mcp_config
```

预期：失败，因为 helper 不存在。

- [ ] **步骤 3：实现 helper**

如果旧文件仍存在，先重命名：

```powershell
git mv apps/desktop-host/src-tauri/src/services/provider_runtime.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime.rs
git mv apps/desktop-host/src-tauri/src/services/provider_runtime_registry.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs
git mv apps/desktop-host/src-tauri/tests/provider_runtime_tests.rs apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs
```

在 `mcp_server_runtime.rs` 中增加：

```rust
pub fn official_mcp_config(host: &str, port: u16, path: &str) -> serde_json::Value {
    let normalized_path = if path.starts_with('/') {
        path.to_string()
    } else {
        format!("/{path}")
    };
    serde_json::json!({
        "transport": "http",
        "url": format!("http://{host}:{port}{normalized_path}")
    })
}
```

- [ ] **步骤 4：接入 runtime registry 输出**

当 MCP server 运行且 health check 通过时，只持久化或返回：

```json
{
  "transport": "http",
  "url": "http://127.0.0.1:<port>/mcp"
}
```

process id、port、command、cwd、env 只保存在 desktop-host 私有 runtime state 中。不要写入 agent-server 消费的 config 文件。

- [ ] **步骤 5：运行 runtime 测试**

运行：

```powershell
cargo test --test mcp_server_runtime_tests
```

预期：MCP server runtime tests 通过。

- [ ] **步骤 6：提交**

运行：

```powershell
git add apps/desktop-host/src-tauri/src/services/mcp_server_runtime.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs
git commit -m "feat(desktop): export official mcp server config"
```

## 任务 3：确保 Agent Server 不参与 Process Management

**文件：**
- 修改：`apps/agent-server/app/agent/mainline/mcp.py`
- 新建：`apps/agent-server/tests/agent/mainline/test_mcp_missing_interrupt_contract.py`

- [ ] **步骤 1：写缺失 MCP contract 测试**

新建 `apps/agent-server/tests/agent/mainline/test_mcp_missing_interrupt_contract.py`：

```python
from app.agent.mainline.mcp import missing_mcp_interrupt_value


def test_missing_mcp_interrupt_value_is_json_serializable() -> None:
    value = missing_mcp_interrupt_value("dlubal-rfem")
    assert value == {
        "type": "missing_mcp_server_config",
        "server": "dlubal-rfem",
        "required_action": "install_start_or_authorize_mcp_server",
        "resume_payload": {
            "transport": "http",
            "url": "http://127.0.0.1:<port>/mcp",
        },
    }
```

- [ ] **步骤 2：运行测试，确认先失败**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline/test_mcp_missing_interrupt_contract.py -q
```

预期：失败，因为 helper 不存在。

- [ ] **步骤 3：增加缺失 MCP interrupt payload helper**

加入 `apps/agent-server/app/agent/mainline/mcp.py`：

```python
def missing_mcp_interrupt_value(server_name: str) -> dict[str, object]:
    return {
        "type": "missing_mcp_server_config",
        "server": server_name,
        "required_action": "install_start_or_authorize_mcp_server",
        "resume_payload": {
            "transport": "http",
            "url": "http://127.0.0.1:<port>/mcp",
        },
    }
```

这个 helper 只负责构造 payload。真正的暂停必须由 LangGraph/Deep Agents 在 graph execution 中通过 interrupt handling 完成，不由 desktop-host 执行。

- [ ] **步骤 4：运行测试**

运行：

```powershell
uv run pytest tests/agent/mainline/test_mcp_missing_interrupt_contract.py -q
```

预期：1 个测试通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add apps/agent-server/app/agent/mainline/mcp.py apps/agent-server/tests/agent/mainline/test_mcp_missing_interrupt_contract.py
git commit -m "feat(agent-server): define missing mcp interrupt payload"
```

## 任务 4：验证 Dlubal RFEM FastMCP Entrypoint

**文件：**
- 修改：`packages/mcp-servers/dlubal-rfem/server.py`
- 修改：`packages/mcp-servers/dlubal-rfem/tests/test_app.py`

- [ ] **步骤 1：写 server entrypoint 测试**

加入 `packages/mcp-servers/dlubal-rfem/tests/test_app.py`：

```python
from dlubal_rfem_mcp_server.app import TOOL_NAMES, mcp


def test_tool_names_cover_manifest_e2e_contract() -> None:
    assert TOOL_NAMES == (
        "dlubal_rfem_start_rfem",
        "dlubal_rfem_health_check",
        "dlubal_rfem_get_active_model_info",
        "dlubal_rfem_run_calculation",
        "dlubal_rfem_run_rfem_script",
        "dlubal_rfem_close_all_models",
        "dlubal_rfem_create_model",
        "dlubal_rfem_get_object_list",
        "dlubal_rfem_get_object_id_list",
        "dlubal_rfem_get_object",
        "dlubal_rfem_update_object_list",
        "dlubal_rfem_update_object",
        "dlubal_rfem_delete_object_list",
        "dlubal_rfem_delete_object",
        "dlubal_rfem_create_object_list",
        "dlubal_rfem_create_object",
        "dlubal_rfem_list_dlubal_api_files",
        "dlubal_rfem_get_pydantic_schema",
    )


def test_fastmcp_app_is_named_for_desktop_provider() -> None:
    assert mcp.name == "dlubal-rfem"
```

- [ ] **步骤 2：运行 RFEM MCP 测试**

运行：

```powershell
cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
uv run pytest tests/test_app.py -q
```

预期：app name 和 `TOOL_NAMES` 对齐后测试通过。

- [ ] **步骤 3：验证 server entrypoint 使用 FastMCP app**

`server.py` 应 import 既有 FastMCP app，并通过 package 的真实 entrypoint 运行。命令细节保留在 desktop-host manifest/runtime code 中，不放进 agent-server。

预期文件形状：

```python
from dlubal_rfem_mcp_server.app import mcp


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", path="/mcp")
```

如果当前安装的 FastMCP API 对 HTTP transport 使用不同参数名，则通过不触发网络的单元路径更新测试，断言该 package 实际支持的 entrypoint 行为。

- [ ] **步骤 4：运行 package 测试**

运行：

```powershell
uv run pytest -q
```

预期：RFEM MCP package tests 通过。

- [ ] **步骤 5：提交**

运行：

```powershell
git add packages/mcp-servers/dlubal-rfem/server.py packages/mcp-servers/dlubal-rfem/tests/test_app.py
git commit -m "test(mcp): lock dlubal rfem fastmcp e2e contract"
```

## 任务 5：增加手动 RFEM E2E 证据模板

**文件：**
- 新建：`docs/superpowers/evidence/dlubal-rfem-mcp-e2e-template.md`

- [ ] **步骤 1：创建 evidence 目录和模板**

新建 `docs/superpowers/evidence/dlubal-rfem-mcp-e2e-template.md`：

````markdown
# Dlubal RFEM MCP E2E 证据

日期：
执行人：
Opendesign 分支：
Agent Server URL：
assistant_id：agent
thread_id：
LangSmith project：opendesign-mainline-local
LangSmith root run id / trace URL：
RFEM version：
MCP server config：

```json
{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}
```

## Tool 结果

| Tool | 输入摘要 | 结果摘要 | 是否触发审批 | LangSmith run id / trace URL | 失败原因 |
| --- | --- | --- | --- | --- | --- |
| dlubal_rfem_start_rfem | | | | | |
| dlubal_rfem_health_check | | | | | |
| dlubal_rfem_get_active_model_info | | | | | |
| dlubal_rfem_run_calculation | | | | | |
| dlubal_rfem_run_rfem_script | | | | | |
| dlubal_rfem_close_all_models | | | | | |
| dlubal_rfem_create_model | | | | | |
| dlubal_rfem_get_object_list | | | | | |
| dlubal_rfem_get_object_id_list | | | | | |
| dlubal_rfem_get_object | | | | | |
| dlubal_rfem_update_object_list | | | | | |
| dlubal_rfem_update_object | | | | | |
| dlubal_rfem_delete_object_list | | | | | |
| dlubal_rfem_delete_object | | | | | |
| dlubal_rfem_create_object_list | | | | | |
| dlubal_rfem_create_object | | | | | |
| dlubal_rfem_list_dlubal_api_files | | | | | |
| dlubal_rfem_get_pydantic_schema | | | | | |

## 验收说明

- Agent Server 只消费官方 MCP config。
- Desktop-host 执行 install/start/stop/health。
- Side-effect tools 使用官方 HITL decision types。
- 未使用 RFEM workflow、RFEM skill 或 RFEM default provider path。
````

- [ ] **步骤 2：提交**

运行：

```powershell
git add docs/superpowers/evidence/dlubal-rfem-mcp-e2e-template.md
git commit -m "docs(mcp): add rfem e2e evidence template"
```

## 任务 6：更新 MCP 与 Desktop 控制面当前态文档

**文件：**
- 读取：`docs/DOCS_UPDATE_PLAYBOOK.md`
- 读取：`docs/DOCS_GOVERNANCE.md`
- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`packages/mcp-servers/dlubal-rfem/README.md`
- 修改：`docs/CHANGELOG.md`

- [ ] **步骤 1：确认 MCP 文档更新范围**

运行：

```powershell
cd D:\AI\Opendesign
Get-Content -Raw docs/DOCS_UPDATE_PLAYBOOK.md
Get-Content -Raw docs/DOCS_GOVERNANCE.md
```

预期：确认 MCP server 新增或协议变化需要更新对应 provider README、架构说明和 `[未发布]` changelog。

- [ ] **步骤 2：更新架构文档中的 MCP 边界**

在 `docs/architecture/windows-desktop-agent-core-loop.md` 中更新 MCP 相关段落，确保当前态包含：

```markdown
### MCP Server 控制面边界

- Desktop-host 是本地 MCP server 的唯一 process manager，负责 install/start/stop/health/port/process。
- Agent Server 不安装、启动、停止或管理本地 MCP 进程，只读取 official MCP server config：`{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}`。
- 本地 MCP server 的 command、cwd、env、port 和 process id 只存在 desktop-host 私有 runtime state 中，不写入 Agent Server 消费的 config。
- `dlubal-rfem` 只作为显式启用的外部 MCP provider 和 E2E 验收对象，不是主线内置工具、默认 provider、内置 skill 或业务 workflow。
```

如果已有 MCP 段落，更新旧事实，不重复新增同义段落。

- [ ] **步骤 3：更新 RFEM MCP README**

在 `packages/mcp-servers/dlubal-rfem/README.md` 中增加或更新“Desktop 集成边界”小节：

```markdown
## Desktop 集成边界

- 该 package 提供 Dlubal RFEM FastMCP server，本地进程生命周期由 `apps/desktop-host` 管理。
- Agent Server 只消费 desktop-host 输出的 official MCP config：`{"transport":"http","url":"http://127.0.0.1:<port>/mcp"}`。
- `command`、`cwd`、`env`、`port` 和 process metadata 不写入 Agent Server config。
- RFEM provider 不是默认主线能力；必须由用户显式启用，并通过 E2E 证据覆盖 `dlubal_rfem_mcp_server.app.TOOL_NAMES` 的全部 tools。
```

- [ ] **步骤 4：更新 changelog**

在 `docs/CHANGELOG.md` 的 `[未发布]` 区追加：

```markdown
### 修改

- Desktop-host 成为本地 MCP server process manager，Agent Server 只消费 official HTTP `/mcp` config。
- `dlubal-rfem` 被限定为显式启用的外部 MCP provider，并新增真实 RFEM E2E 证据模板。
```

如果 `[未发布]` 下已经有 `### 修改`，把 bullet 加到已有小节。

- [ ] **步骤 5：扫描 MCP 文档中的错误边界**

运行：

```powershell
Select-String -Path docs/architecture/windows-desktop-agent-core-loop.md,packages/mcp-servers/dlubal-rfem/README.md -Pattern 'agent-server.*start','agent-server.*启动','endpoint registry','RFEM 默认','内置 RFEM'
```

预期：没有把 Agent Server 描述成本地 MCP 进程管理者，也没有把 RFEM 描述为默认主线能力。允许出现明确否定说明。

- [ ] **步骤 6：提交文档更新**

运行：

```powershell
git add docs/architecture/windows-desktop-agent-core-loop.md packages/mcp-servers/dlubal-rfem/README.md docs/CHANGELOG.md
git commit -m "docs(mcp): document desktop control plane boundary"
```

## 最终验证

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test

cd D:\AI\Opendesign\apps\agent-server
uv run pytest tests/agent/mainline/test_mcp.py tests/agent/mainline/test_mcp_missing_interrupt_contract.py -q

cd D:\AI\Opendesign\packages\mcp-servers\dlubal-rfem
uv run pytest -q
```

预期：列出的所有测试通过。真实 RFEM E2E 仍是手动 gate，需要用 evidence template 记录。

## 自检

- MCP Streamable HTTP 边界由任务 1-2 覆盖。
- agent-server 不参与 process control 由任务 3 覆盖。
- Dlubal RFEM 只作为外部 provider 由任务 4-5 覆盖。
- spec 对真实 RFEM E2E evidence 的要求由任务 5 覆盖。
- 完成后的当前态文档更新由任务 6 覆盖，并引用 `docs/DOCS_UPDATE_PLAYBOOK.md` / `docs/DOCS_GOVERNANCE.md`。
