# RFEM MCP Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在保持 Dlubal 官方三工具体验、FastMCP 官方协议面和现有 Desktop/Tauri/Agent Server 边界的前提下，把 RFEM 脚本执行改成可终止的一次性 worker，补齐严格错误、health、visibility 鉴权、进程树回收和 introspection 正确性。

**Architecture:** RFEM provider 继续是独立 FastMCP 包，只把 `run_rfem_script` 的不可信执行下沉到 provider-owned 的短生命周期 `python -m dlubal_rfem_mcp.worker`；`RfemScriptRunner` 统一拥有 validator、单执行门禁、deadline、bounded IPC、错误映射和 reap 不变量。Tauri 仍是外层 provider 生命周期控制面，为每次 spawn 生成私有 control token，并用 Windows Job Object 回收 provider 及其 descendants。Agent Server 仍只读取标准 loopback MCP config、从 `tools/list` 发现工具并依据官方 annotations 做 HITL，不增加 RFEM 专用 runtime。

**Tech Stack:** Python 3.12.10、uv、FastMCP 3.4.3+、Pydantic 2、pytest、Starlette/httpx、Rust 2021、Tauri 2、Tokio、Windows Job Objects、Cargo tests、LangChain MCP adapters、Graphify。

## Global Constraints

- 事实源是 `docs/superpowers/specs/2026-07-13-rfem-mcp-hardening-design.md` 与 `docs/architecture/windows-desktop-agent-core-loop.md`；冲突时先停下并修正文档，不自行扩大实现。
- 保留 Dlubal 官方源码值得吸收的部分：三个短工具、fresh `Application` connection、orientation helpers、descriptor/reflection introspection、best-effort close；不复制官方源码中的线程 timeout、无界 `StringIO` 或 AST=sandbox 安全声明。
- 只使用 FastMCP 的 `FastMCP`、`ToolError`、`ToolResult`、output schema、middleware、annotations 和 server-level visibility；不增加自定义 MCP manifest、tool-contract、私有错误协议或 schema registry。
- worker stdin/stdout JSON 只是 provider 私有 IPC，不进入 `.mcp.json`、MCP schema、Tauri snapshot 或 Agent Server。
- provider 同时最多运行一个 script worker；busy 立即失败，不排长队。
- 120 秒 deadline 覆盖 spawn、import、连接、orientation、用户代码和 cleanup；timeout 返回前必须确认 worker 已退出并被 reap。
- 用户 stdout 在写入时最多保留 262,144 UTF-8 bytes；worker stderr 最多保留 65,536 bytes，且不原样返回客户端。
- AST 组件命名和说明固定为 validator/guardrail，不宣称完整恶意代码 sandbox；不以扩大 denylist 替代进程隔离。
- Tauri control token 每次实际 spawn 使用 OS CSPRNG 生成 32 bytes，只存在 tracked-process state 和 provider 环境；不进入 env file、`.mcp.json`、UI、日志、错误或 worker 环境。
- Windows Job Object 第一版只保证进程树回收，不增加未经 RFEM 基准验证的 CPU/内存 quota。
- Agent Server 生产代码原则上不变；若回归测试暴露官方 adapter 的真实兼容缺口，先记录证据并回到 spec，不添加 RFEM 专用解析器。
- 每个任务按红—绿—重构执行，并只提交该任务列出的文件；不要把 `graphify-out/` 生成物混入功能提交。
- Python 只使用 provider/Agent Server 各自 `.venv`；不得创建根目录环境。
- 真实 RFEM E2E 在具备 RFEM 6、有效 API key 和人工证据前必须标记为 blocked/未完成。
- 当前用户已明确要求本任务不使用子智能体；执行本计划时选择 `superpowers:executing-plans` 的当前会话 inline 路径，文档头部的通用 subagent 选项不适用于本次执行。

---

## 文件结构

创建：

- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py`：外部 `execute(code) -> ScriptExecutionResult` 深模块、门禁、domain errors、私有 IPC models 与 production launcher。
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/worker.py`：一次性 worker 入口、bounded stdout、RFEM connection/orientation/user-code 执行和单 JSON response。
- `apps/mcp-providers/dlubal-rfem/tests/test_script_runner.py`：runner gate、timeout、reap、protocol、output 和环境隔离测试。
- `apps/mcp-providers/dlubal-rfem/tests/test_worker.py`：worker/session/orientation/bounded buffer 测试。
- `apps/mcp-providers/dlubal-rfem/tests/worker_subprocess_fixture.py`：只供真实 child-process isolation 测试使用的 fake RFEM worker fixture。
- `apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py`：custom route 的 ASGI 鉴权与严格 payload 测试。
- `apps/desktop-host/src-tauri/src/services/process_tree.rs`：Windows Job Object RAII adapter；非 Windows 为 no-op guard。
- `docs/superpowers/evidence/rfem-mcp-hardening-implementation-evidence.md`：实际验证命令、结果和真实 RFEM E2E 状态。

重点修改：

- `apps/mcp-providers/dlubal-rfem/pyproject.toml`、`uv.lock`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/session.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/lifecycle.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/settings.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection/index.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection/render.py`
- `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection/resolve.py`
- `apps/mcp-providers/dlubal-rfem/tests/test_app.py`
- `apps/mcp-providers/dlubal-rfem/tests/test_config.py`
- `apps/mcp-providers/dlubal-rfem/tests/test_introspection.py`
- `apps/mcp-providers/dlubal-rfem/tests/test_session.py`
- `apps/desktop-host/src-tauri/Cargo.toml`、`Cargo.lock`
- `apps/desktop-host/src-tauri/src/services/health_check.rs`
- `apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs`
- `apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- `apps/desktop-host/src-tauri/src/services/mod.rs`
- `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`
- `apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs`
- `apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs`
- `apps/agent-server/tests/agent/test_mcp.py`
- `apps/agent-server/tests/agent/test_runtime_mcp_config.py`
- `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`
- provider README、当前架构文档、开发测试文档和相关 `CONTEXT.md`

删除（再次确认只有测试 caller 后）：

- `dlubal_rfem_mcp.lifecycle.launch_rfem`
- `dlubal_rfem_mcp.lifecycle.start_rfem`
- 对应 provider 自启动 RFEM 的实现级测试

---

### Task 1: 固化 FastMCP 3.4.3+ server 基线

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/pyproject.toml`
- Modify: `apps/mcp-providers/dlubal-rfem/uv.lock`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_config.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`

**Interfaces:**
- Consumes: `dlubal_rfem_mcp.SERVER_VERSION`
- Produces: `FastMCP.version == SERVER_VERSION`
- Produces: `mask_error_details=True`、`strict_input_validation=True`
- Preserves: provider id、`/mcp`、三个工具名

- [ ] **Step 1: 写失败测试，固定依赖下限和 server metadata**

在 `tests/test_config.py` 将 FastMCP 依赖断言改为：

```python
def test_project_uses_patched_fastmcp_3_dependency() -> None:
    project = tomllib.loads(
        (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )

    assert "fastmcp>=3.4.3,<4" in project["project"]["dependencies"]
```

在 `tests/test_app.py` 追加：

```python
def test_fastmcp_server_exposes_provider_version_and_safe_validation() -> None:
    from dlubal_rfem_mcp import SERVER_VERSION

    app = create_app()

    assert app.version == SERVER_VERSION
    assert app.strict_input_validation is True
    assert app._mask_error_details is True
```

- [ ] **Step 2: 运行测试，确认现状失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_config.py::test_project_uses_patched_fastmcp_3_dependency tests/test_app.py::test_fastmcp_server_exposes_provider_version_and_safe_validation -q
```

Expected: dependency 仍为 `fastmcp>=3.0.0,<4`，`app.version` 仍是 FastMCP package version，strict/masking 未开启。

- [ ] **Step 3: 更新依赖与 FastMCP 构造参数**

将 `pyproject.toml` 对应依赖改为：

```toml
"fastmcp>=3.4.3,<4",
```

将 `server.py` 的构造改为：

```python
from . import PROVIDER_ID, SERVER_VERSION

app = FastMCP(
    PROVIDER_ID,
    version=SERVER_VERSION,
    mask_error_details=True,
    strict_input_validation=True,
    instructions=(
        "RFEM 6 MCP server. Use inspect_rfem_api when an API identifier or "
        "signature is uncertain, then use run_rfem_script for actual RFEM operations."
    ),
)
```

- [ ] **Step 4: 只升级 FastMCP lock entry 并验证版本**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv lock --upgrade-package fastmcp
uv run --extra test python -c "import fastmcp; print(fastmcp.__version__)"
```

Expected: 输出 `3.4.3` 或更高的 `3.x`，不出现 `4.x`。

- [ ] **Step 5: 运行聚焦测试**

Run:

```powershell
uv run --extra test python -m pytest tests/test_config.py tests/test_app.py::test_fastmcp_server_exposes_provider_version_and_safe_validation -q
```

Expected: PASS；原有 Dlubal pin `dlubal.api==2.14.13` 仍通过。

- [ ] **Step 6: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/pyproject.toml apps/mcp-providers/dlubal-rfem/uv.lock apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py apps/mcp-providers/dlubal-rfem/tests/test_config.py apps/mcp-providers/dlubal-rfem/tests/test_app.py
git commit -m "fix: harden rfem fastmcp baseline"
```

---

### Task 2: 建立 `RfemScriptRunner` 结果、错误和单执行门禁

**Files:**
- Create: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py`
- Create: `apps/mcp-providers/dlubal-rfem/tests/test_script_runner.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py`

**Interfaces:**
- Produces: `RfemScriptRunner.execute(code: str) -> ScriptExecutionResult`
- Produces: `ExecutionGate.status -> idle | busy | faulted`
- Consumes: existing `sandbox.validate_code_ast`
- Internal seam: `WorkerLauncher.run(request, deadline_monotonic, environment) -> WorkerProcessResult`

- [ ] **Step 1: 写结果 schema、validator rejection、busy 和 faulted 的失败测试**

创建 `tests/test_script_runner.py`：

```python
from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import pytest

from dlubal_rfem_mcp.sandbox import validate_code_ast
from dlubal_rfem_mcp.script_runner import (
    ExecutionGate,
    RfemBusy,
    RfemScriptRunner,
    ScriptExecutionResult,
    ScriptRejected,
    WorkerProcessResult,
    WorkerTerminationFailed,
)


@dataclass
class FakeLauncher:
    response: dict[str, object]
    calls: int = 0

    def run(self, request, *, deadline_monotonic, environment):
        del request, deadline_monotonic, environment
        self.calls += 1
        return WorkerProcessResult(
            returncode=0,
            stdout=json.dumps(self.response).encode("utf-8"),
            stderr=b"",
            stdout_truncated=False,
            stderr_truncated=False,
        )


def completed_response() -> dict[str, object]:
    return {
        "status": "completed",
        "stdout": "[Z-axis: UP, gravity_sign=-1]\n42\n",
        "stdoutTruncated": False,
        "orientation": "zUp",
        "warnings": [],
    }


def test_execute_returns_external_camel_case_result() -> None:
    runner = RfemScriptRunner(launcher=FakeLauncher(completed_response()))

    result = runner.execute("print(42)")

    assert isinstance(result, ScriptExecutionResult)
    assert result.model_dump(by_alias=True) == {
        "status": "completed",
        "stdout": "[Z-axis: UP, gravity_sign=-1]\n42\n",
        "stdoutTruncated": False,
        "durationMs": result.duration_ms,
        "orientation": "zUp",
        "warnings": [],
    }
    assert result.duration_ms >= 0


def test_validator_rejection_does_not_start_worker() -> None:
    launcher = FakeLauncher(completed_response())
    runner = RfemScriptRunner(launcher=launcher)

    with pytest.raises(ScriptRejected, match="open"):
        runner.execute("open('secret.txt')")

    assert launcher.calls == 0


def test_gate_rejects_second_execution_without_queueing() -> None:
    gate = ExecutionGate()
    assert gate.try_enter() is True
    runner = RfemScriptRunner(
        launcher=FakeLauncher(completed_response()),
        gate=gate,
    )

    with pytest.raises(RfemBusy):
        runner.execute("print(42)")

    assert gate.status == "busy"


def test_faulted_gate_rejects_all_future_execution() -> None:
    gate = ExecutionGate()
    gate.mark_faulted()
    runner = RfemScriptRunner(
        launcher=FakeLauncher(completed_response()),
        gate=gate,
    )

    with pytest.raises(WorkerTerminationFailed):
        runner.execute("print(42)")
```

并在 `test_package_structure.py` 的 package modules 断言中加入 `script_runner.py`。

- [ ] **Step 2: 运行测试，确认 module 尚不存在**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_script_runner.py tests/test_package_structure.py -q
```

Expected: collection fails because `dlubal_rfem_mcp.script_runner` 尚不存在。

- [ ] **Step 3: 创建 Pydantic models、稳定 domain errors 和 gate**

在 `script_runner.py` 先实现以下拥有不变量的类型：

```python
from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic import ValidationError

from .sandbox import validate_code_ast

SCRIPT_TIMEOUT_SECONDS = 120.0
SCRIPT_STDOUT_LIMIT = 262_144
WORKER_STDERR_LIMIT = 65_536


class ScriptExecutionResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    status: Literal["completed"] = "completed"
    stdout: str
    stdout_truncated: bool = Field(alias="stdoutTruncated")
    duration_ms: int = Field(alias="durationMs", ge=0)
    orientation: Literal["zUp", "zDown"]
    warnings: list[Literal["connectionCleanupFailed"]]


class WorkerSuccessPayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    status: Literal["completed"]
    stdout: str
    stdout_truncated: bool = Field(alias="stdoutTruncated")
    orientation: Literal["zUp", "zDown"]
    warnings: list[Literal["connectionCleanupFailed"]]


class WorkerErrorPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["error"]
    code: Literal[
        "RfemUnavailable",
        "OrientationUnavailable",
        "UserScriptError",
    ]
    message: str = Field(max_length=2048)


class WorkerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str


@dataclass(frozen=True)
class WorkerProcessResult:
    returncode: int
    stdout: bytes
    stderr: bytes
    stdout_truncated: bool
    stderr_truncated: bool


class RfemMcpError(RuntimeError):
    client_message = "RFEM MCP operation failed"


class ScriptRejected(RfemMcpError):
    pass


class RfemBusy(RfemMcpError):
    client_message = "RFEM is executing another script; retry later."


class RfemUnavailable(RfemMcpError):
    client_message = "RFEM is unavailable; check that RFEM 6 is running and its API is configured."


class OrientationUnavailable(RfemMcpError):
    client_message = "Unable to determine RFEM global axes; the script was not executed."


class ScriptTimedOut(RfemMcpError):
    client_message = "The RFEM script exceeded 120 seconds and its worker was terminated."


class UserScriptError(RfemMcpError):
    pass


class WorkerProtocolError(RfemMcpError):
    client_message = "RFEM script worker failed."


class WorkerTerminationFailed(RfemMcpError):
    client_message = "RFEM script worker could not be terminated; restart the provider."


class WorkerLauncher(Protocol):
    def run(
        self,
        request: WorkerRequest,
        *,
        deadline_monotonic: float,
        environment: Mapping[str, str],
    ) -> WorkerProcessResult:
        raise NotImplementedError


class ExecutionGate:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status: Literal["idle", "busy", "faulted"] = "idle"

    @property
    def status(self) -> Literal["idle", "busy", "faulted"]:
        with self._lock:
            return self._status

    def try_enter(self) -> bool:
        with self._lock:
            if self._status != "idle":
                return False
            self._status = "busy"
            return True

    def mark_completed(self) -> None:
        with self._lock:
            if self._status != "faulted":
                self._status = "idle"

    def mark_faulted(self) -> None:
        with self._lock:
            self._status = "faulted"
```

`WorkerLauncher` 是唯一内部变化点；production adapter 在 Task 3 提供，FastMCP schema 不暴露它。

- [ ] **Step 4: 实现 runner orchestration 和严格 response decode**

在同一文件加入：

```python
ERROR_TYPES: dict[str, type[RfemMcpError]] = {
    "RfemUnavailable": RfemUnavailable,
    "OrientationUnavailable": OrientationUnavailable,
    "UserScriptError": UserScriptError,
}


class RfemScriptRunner:
    def __init__(
        self,
        *,
        launcher: WorkerLauncher,
        gate: ExecutionGate | None = None,
        timeout_seconds: float = SCRIPT_TIMEOUT_SECONDS,
    ) -> None:
        self.launcher = launcher
        self.gate = gate or ExecutionGate()
        self.timeout_seconds = timeout_seconds

    def execute(self, code: str) -> ScriptExecutionResult:
        if self.gate.status == "faulted":
            raise WorkerTerminationFailed(WorkerTerminationFailed.client_message)
        if not self.gate.try_enter():
            raise RfemBusy(RfemBusy.client_message)

        started = time.monotonic()
        completed = False
        try:
            rejection = validate_code_ast(
                code,
                available_objects="app, rfem, common, math, z_up, gravity_sign, z, refresh_orientation",
            )
            if rejection is not None:
                raise ScriptRejected(rejection)

            environment = dict(os.environ)
            environment.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
            process_result = self.launcher.run(
                WorkerRequest(code=code),
                deadline_monotonic=started + self.timeout_seconds,
                environment=environment,
            )
            result = self._decode(process_result, started)
            completed = True
            return result
        except WorkerTerminationFailed:
            self.gate.mark_faulted()
            raise
        finally:
            if completed or self.gate.status != "faulted":
                self.gate.mark_completed()

    @staticmethod
    def _decode(
        process_result: WorkerProcessResult,
        started: float,
    ) -> ScriptExecutionResult:
        if process_result.returncode != 0:
            raise WorkerProtocolError(WorkerProtocolError.client_message)
        if process_result.stdout_truncated or not process_result.stdout.strip():
            raise WorkerProtocolError(WorkerProtocolError.client_message)
        try:
            raw = json.loads(process_result.stdout.decode("utf-8"))
            if not isinstance(raw, dict):
                raise TypeError("worker response must be an object")
            if raw.get("status") == "error":
                payload = WorkerErrorPayload.model_validate(raw)
                error_type = ERROR_TYPES[payload.code]
                message = (
                    payload.message
                    if payload.code == "UserScriptError"
                    else error_type.client_message
                )
                raise error_type(message)
            payload = WorkerSuccessPayload.model_validate(raw)
        except RfemMcpError:
            raise
        except (
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
            ValidationError,
        ) as exc:
            raise WorkerProtocolError(WorkerProtocolError.client_message) from exc
        if len(payload.stdout.encode("utf-8")) > SCRIPT_STDOUT_LIMIT:
            raise WorkerProtocolError(WorkerProtocolError.client_message)
        return ScriptExecutionResult(
            stdout=payload.stdout,
            stdoutTruncated=payload.stdout_truncated,
            durationMs=max(0, round((time.monotonic() - started) * 1000)),
            orientation=payload.orientation,
            warnings=payload.warnings,
        )
```

上述 decode 已把 Pydantic `ValidationError` 转换成 `WorkerProtocolError`，确保非法、重复/非 object、缺字段 response 不泄露 validation detail。

- [ ] **Step 5: 补齐 protocol error 参数化测试并运行**

追加空 response、非法 JSON、错误 shape、非零 return code 和 worker domain error 测试；每个断言都应得到稳定 `RfemMcpError` 子类，不匹配原始 stderr。

再用 blocking fake launcher 固定真实并发不变量：

```python
class BlockingLauncher:
    def __init__(self) -> None:
        self.started = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def run(self, request, *, deadline_monotonic, environment):
        del request, deadline_monotonic, environment
        self.calls += 1
        self.started.set()
        assert self.release.wait(timeout=2)
        return WorkerProcessResult(
            returncode=0,
            stdout=json.dumps(completed_response()).encode("utf-8"),
            stderr=b"",
            stdout_truncated=False,
            stderr_truncated=False,
        )


def test_concurrent_execute_starts_exactly_one_worker() -> None:
    launcher = BlockingLauncher()
    runner = RfemScriptRunner(launcher=launcher)

    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(runner.execute, "print(1)")
        assert launcher.started.wait(timeout=2)
        with pytest.raises(RfemBusy):
            runner.execute("print(2)")
        launcher.release.set()
        assert first.result().status == "completed"

    assert launcher.calls == 1
    assert runner.gate.status == "idle"
```

另用 sequence fake launcher 第一次抛 `ScriptTimedOut`、第二次返回 completed response，断言 timeout 后第二次可以成功；termination failure case 则 gate=`faulted` 且后续不调用 launcher。

Run:

```powershell
uv run --extra test python -m pytest tests/test_script_runner.py tests/test_sandbox.py tests/test_package_structure.py -q
```

Expected: PASS；validator 仍允许官方 helper surface，runner contract 无 subprocess 依赖。

- [ ] **Step 6: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py apps/mcp-providers/dlubal-rfem/tests/test_script_runner.py apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py
git commit -m "feat: define rfem script runner contract"
```

---

### Task 3: 实现 bounded subprocess launcher、deadline、terminate/kill/reap

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_script_runner.py`

**Interfaces:**
- Produces: `ProductionWorkerLauncher`
- Spawns: `[sys.executable, "-m", "dlubal_rfem_mcp.worker"]`
- Guarantees: stdout/stderr 持续 drain、timeout 后 terminate→2s wait→kill→wait、所有正常/失败路径 reap

- [ ] **Step 1: 写真实子进程的失败测试**

在 `test_script_runner.py` 追加：

```python
import os
import sys
import time

from dlubal_rfem_mcp.script_runner import (
    ProductionWorkerLauncher,
    ScriptTimedOut,
    WorkerRequest,
)


def process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_launcher_drains_large_stderr_without_deadlock() -> None:
    command = (
        sys.executable,
        "-c",
        "import json,sys; sys.stdin.read(); sys.stderr.write('x' * 200000); "
        "print(json.dumps({'status':'completed','stdout':'ok','stdoutTruncated':False,"
        "'orientation':'zUp','warnings':[]}))",
    )
    launcher = ProductionWorkerLauncher(command=command)

    result = launcher.run(
        WorkerRequest(code="print(1)"),
        deadline_monotonic=time.monotonic() + 5,
        environment=os.environ.copy(),
    )

    assert result.returncode == 0
    assert result.stderr_truncated is True
    assert len(result.stderr) == 65_536


def test_timeout_is_reported_only_after_child_is_reaped() -> None:
    launcher = ProductionWorkerLauncher(
        command=(sys.executable, "-c", "import sys,time; sys.stdin.read(); time.sleep(30)")
    )

    with pytest.raises(ScriptTimedOut):
        launcher.run(
            WorkerRequest(code="print(1)"),
            deadline_monotonic=time.monotonic() + 0.1,
            environment=os.environ.copy(),
        )

    assert launcher.last_pid is not None
    assert process_exists(launcher.last_pid) is False


def test_control_token_is_removed_from_worker_environment() -> None:
    command = (
        sys.executable,
        "-c",
        "import json,os,sys; sys.stdin.read(); print(json.dumps({"
        "'status':'completed','stdout':os.getenv('OPENDESIGN_MCP_CONTROL_TOKEN','missing'),"
        "'stdoutTruncated':False,'orientation':'zUp','warnings':[]}))",
    )
    runner = RfemScriptRunner(launcher=ProductionWorkerLauncher(command=command))
    previous = os.environ.get("OPENDESIGN_MCP_CONTROL_TOKEN")
    os.environ["OPENDESIGN_MCP_CONTROL_TOKEN"] = "must-not-cross-worker-boundary"
    try:
        result = runner.execute("print(1)")
    finally:
        if previous is None:
            os.environ.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
        else:
            os.environ["OPENDESIGN_MCP_CONTROL_TOKEN"] = previous

    assert result.stdout == "missing"
```

测试文件中的 helper 使用 `os.kill(pid, 0)` 并把 `OSError` 转成 `False`；Windows 若权限行为不稳定，则用 `psutil` 不是本项目依赖，改为 Win32 `OpenProcess` test helper，仍只断言 bool，不断言平台错误文案。

- [ ] **Step 2: 运行聚焦测试确认 launcher 尚不存在**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_script_runner.py -q
```

Expected: import/attribute failure for `ProductionWorkerLauncher`。

- [ ] **Step 3: 实现写入时有界的 pipe collector**

在 `script_runner.py` 增加：

```python
import subprocess
import sys

WORKER_PROTOCOL_STDOUT_LIMIT = SCRIPT_STDOUT_LIMIT + 16_384
TERMINATE_GRACE_SECONDS = 2.0


class BoundedBytesCollector:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.data = bytearray()
        self.truncated = False
        self.error: OSError | None = None

    def drain(self, stream) -> None:
        try:
            while True:
                chunk = stream.read(8192)
                if not chunk:
                    return
                remaining = self.limit - len(self.data)
                if remaining > 0:
                    self.data.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    self.truncated = True
        except OSError as exc:
            self.error = exc
```

collector 在达到 limit 后仍继续读取并丢弃后续 bytes，避免 pipe backpressure；不得先无界收集再切片。

- [ ] **Step 4: 实现 production launcher**

核心流程固定为：

```python
class ProductionWorkerLauncher:
    def __init__(
        self,
        *,
        command: tuple[str, ...] | None = None,
        popen_factory=subprocess.Popen,
    ) -> None:
        self.command = command or (sys.executable, "-m", "dlubal_rfem_mcp.worker")
        self.popen_factory = popen_factory
        self.last_pid: int | None = None

    def run(self, request, *, deadline_monotonic, environment):
        worker_environment = dict(environment)
        worker_environment.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
        try:
            process = self.popen_factory(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=worker_environment,
            )
        except OSError as exc:
            raise WorkerProtocolError(WorkerProtocolError.client_message) from exc
        self.last_pid = process.pid
        assert process.stdin is not None
        assert process.stdout is not None
        assert process.stderr is not None

        stdout = BoundedBytesCollector(WORKER_PROTOCOL_STDOUT_LIMIT)
        stderr = BoundedBytesCollector(WORKER_STDERR_LIMIT)
        stdout_thread = threading.Thread(target=stdout.drain, args=(process.stdout,))
        stderr_thread = threading.Thread(target=stderr.drain, args=(process.stderr,))
        stdout_thread.start()
        stderr_thread.start()

        try:
            try:
                process.stdin.write(request.model_dump_json().encode("utf-8"))
                process.stdin.close()
            except (BrokenPipeError, OSError) as exc:
                if not self._terminate_and_reap(process):
                    raise WorkerTerminationFailed(
                        WorkerTerminationFailed.client_message
                    ) from exc
                self._join_collectors(process, stdout_thread, stderr_thread)
                raise WorkerProtocolError(WorkerProtocolError.client_message) from exc

            try:
                process.wait(
                    timeout=max(0.0, deadline_monotonic - time.monotonic())
                )
            except subprocess.TimeoutExpired:
                if not self._terminate_and_reap(process):
                    raise WorkerTerminationFailed(
                        WorkerTerminationFailed.client_message
                    )
                self._join_collectors(process, stdout_thread, stderr_thread)
                raise ScriptTimedOut(ScriptTimedOut.client_message)

            self._join_collectors(process, stdout_thread, stderr_thread)
        except RfemMcpError:
            raise
        except Exception as exc:
            if process.poll() is None and not self._terminate_and_reap(process):
                raise WorkerTerminationFailed(
                    WorkerTerminationFailed.client_message
                ) from exc
            self._join_collectors(process, stdout_thread, stderr_thread)
            raise WorkerProtocolError(WorkerProtocolError.client_message) from exc

        if stdout.error is not None or stderr.error is not None:
            raise WorkerProtocolError(WorkerProtocolError.client_message)
        return WorkerProcessResult(
            returncode=process.returncode,
            stdout=bytes(stdout.data),
            stderr=bytes(stderr.data),
            stdout_truncated=stdout.truncated,
            stderr_truncated=stderr.truncated,
        )

    @staticmethod
    def _terminate_and_reap(process) -> bool:
        try:
            process.terminate()
        except OSError:
            return process.poll() is not None
        try:
            process.wait(timeout=TERMINATE_GRACE_SECONDS)
            return True
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except OSError:
                return process.poll() is not None
            try:
                process.wait(timeout=TERMINATE_GRACE_SECONDS)
                return True
            except subprocess.TimeoutExpired:
                return False

    @staticmethod
    def _join_collectors(process, *threads) -> None:
        for thread in threads:
            thread.join(timeout=TERMINATE_GRACE_SECONDS)
        if any(thread.is_alive() for thread in threads):
            if process.stdout is not None:
                process.stdout.close()
            if process.stderr is not None:
                process.stderr.close()
            for thread in threads:
                thread.join(timeout=TERMINATE_GRACE_SECONDS)
        if any(thread.is_alive() for thread in threads):
            raise WorkerProtocolError(WorkerProtocolError.client_message)
```

测试分别覆盖 request write 失败、spawn 失败和 normal exit 后 collector thread 未结束；任何可恢复路径先 terminate/reap 再转换为 `WorkerProtocolError`，无法确认退出则只返回 `WorkerTerminationFailed` 并让 runner 进入 faulted。

- [ ] **Step 5: 补齐 fake process 的 termination failure 测试**

用一个 `wait()` 始终抛 `subprocess.TimeoutExpired`、记录 `terminate/kill` 次数的 fake process 注入 `popen_factory`，断言：

```python
assert fake_process.terminate_calls == 1
assert fake_process.kill_calls == 1
assert runner.gate.status == "faulted"
with pytest.raises(WorkerTerminationFailed):
    runner.execute("print(2)")
```

- [ ] **Step 6: 运行 runner 测试并检查父进程 stdout**

Run:

```powershell
uv run --extra test python -m pytest tests/test_script_runner.py -q
```

Expected: PASS；测试需保存 `parent_stdout = sys.stdout` 并在 success、protocol error、timeout 后断言 `sys.stdout is parent_stdout`。

- [ ] **Step 7: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py apps/mcp-providers/dlubal-rfem/tests/test_script_runner.py
git commit -m "feat: run rfem scripts in reaped workers"
```

---

### Task 4: 实现一次性 worker、fresh RFEM session、orientation fail-closed 与 bounded stdout

**Files:**
- Create: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/worker.py`
- Create: `apps/mcp-providers/dlubal-rfem/tests/test_worker.py`
- Create: `apps/mcp-providers/dlubal-rfem/tests/worker_subprocess_fixture.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/session.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_session.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py`

**Interfaces:**
- Produces: process entry `python -m dlubal_rfem_mcp.worker`
- Consumes: `WorkerRequest`
- Produces: exactly one `WorkerSuccessPayload | WorkerErrorPayload` JSON object
- Preserves: `app`、`rfem`、`common`、`math`、`z_up`、`gravity_sign`、`z(h)`、`refresh_orientation()`

- [ ] **Step 1: 写 session cleanup 和 retry boundary 的失败测试**

在 `tests/test_session.py` 追加：

```python
def test_close_failure_becomes_warning_without_overwriting_success() -> None:
    class CloseFails(FakeApplication):
        def close_connection(self) -> None:
            self.close_calls += 1
            raise RuntimeError("close failed")

    app = CloseFails()
    session = make_session(application_factory=lambda **kwargs: app)
    warnings: list[str] = []

    with session.connection(cleanup_warnings=warnings) as active:
        assert active is app

    assert app.close_calls == 1
    assert warnings == ["connectionCleanupFailed"]


def test_user_code_is_never_retried_by_session() -> None:
    factory_calls = 0

    def factory(**kwargs):
        nonlocal factory_calls
        del kwargs
        factory_calls += 1
        return FakeApplication()

    session = make_session(application_factory=factory)

    with pytest.raises(ValueError, match="user failure"):
        with session.connection():
            raise ValueError("user failure")

    assert factory_calls == 1
```

保留现有“连接创建最多 3 次、间隔只在 yield 前”的测试。

- [ ] **Step 2: 写 worker 的 orientation、helpers、截断和 token 测试**

创建 `tests/test_worker.py`，用 fake `Settings`/`RfemSession`/modules 直接测试 `execute_request()`：

```python
from __future__ import annotations

import os
from contextlib import contextmanager
from types import SimpleNamespace

from dlubal_rfem_mcp.script_runner import (
    SCRIPT_STDOUT_LIMIT,
    WorkerRequest,
    WorkerSuccessPayload,
)
from dlubal_rfem_mcp.worker import BoundedTextBuffer, execute_request, main


class FakeGeneralSettings:
    GLOBAL_AXES_ORIENTATION_ZUP = "ZUP"

    def __init__(self, orientation: str) -> None:
        self.global_axes_orientation = orientation


class FakeApp:
    def __init__(self, orientation: str = "ZUP", *, fail_orientation: bool = False) -> None:
        self.orientation = orientation
        self.fail_orientation = fail_orientation
        self.user_code_calls = 0

    def get_base_data(self):
        if self.fail_orientation:
            raise RuntimeError("base data unavailable")
        return SimpleNamespace(
            general_settings=FakeGeneralSettings(self.orientation)
        )

    def mark_user_code(self) -> None:
        self.user_code_calls += 1


class FakeRfem:
    class BaseData:
        GeneralSettings = FakeGeneralSettings


def session_for(app: FakeApp, warnings: list[str] | None = None):
    @contextmanager
    def connection(*, cleanup_warnings):
        yield app
        if warnings:
            cleanup_warnings.extend(warnings)

    return SimpleNamespace(connection=connection)


def test_worker_exposes_official_orientation_helpers() -> None:
    app = FakeApp("ZUP")
    response = execute_request(
        WorkerRequest(code="print(z_up, gravity_sign, z(3)); app.mark_user_code()"),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "completed"
    assert response.orientation == "zUp"
    assert response.stdout == (
        "[Z-axis: UP, gravity_sign=-1]\nTrue -1 3\n"
    )
    assert app.user_code_calls == 1


def test_refresh_orientation_updates_helpers_and_result_orientation() -> None:
    app = FakeApp("ZUP")
    response = execute_request(
        WorkerRequest(
            code=(
                "app.orientation = 'DOWN'; refresh_orientation(); "
                "print(z_up, gravity_sign, z(3))"
            )
        ),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "completed"
    assert response.orientation == "zDown"
    assert "False 1 -3" in response.stdout


def test_refresh_orientation_failure_is_user_script_error_not_z_down() -> None:
    app = FakeApp("ZUP")
    response = execute_request(
        WorkerRequest(
            code="app.fail_orientation = True; refresh_orientation()"
        ),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "error"
    assert response.code == "UserScriptError"
    assert "base data unavailable" in response.message


def test_orientation_failure_prevents_user_code() -> None:
    app = FakeApp(fail_orientation=True)
    response = execute_request(
        WorkerRequest(code="app.mark_user_code()"),
        session=session_for(app),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "error"
    assert response.code == "OrientationUnavailable"
    assert app.user_code_calls == 0


def test_cleanup_failure_is_stable_success_warning() -> None:
    response = execute_request(
        WorkerRequest(code="print('done')"),
        session=session_for(FakeApp(), ["connectionCleanupFailed"]),
        rfem_module=FakeRfem,
        common_module=SimpleNamespace(),
    )

    assert response.status == "completed"
    assert response.warnings == ["connectionCleanupFailed"]


def test_bounded_text_buffer_limits_utf8_bytes_at_write_time() -> None:
    capture = BoundedTextBuffer(SCRIPT_STDOUT_LIMIT)

    capture.write("鱼" * SCRIPT_STDOUT_LIMIT)

    assert len(capture.getvalue().encode("utf-8")) <= SCRIPT_STDOUT_LIMIT
    assert capture.truncated is True


def test_worker_removes_control_token_before_loading_settings(monkeypatch) -> None:
    observed: list[str | None] = []
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "desktop-only")

    def fake_run(request):
        del request
        observed.append(os.getenv("OPENDESIGN_MCP_CONTROL_TOKEN"))
        return WorkerSuccessPayload(
            status="completed",
            stdout="",
            stdoutTruncated=False,
            orientation="zUp",
            warnings=[],
        )

    monkeypatch.setattr(
        "dlubal_rfem_mcp.worker.run_from_installed_rfem",
        fake_run,
    )
    monkeypatch.setattr("sys.stdin.read", lambda: '{"code":"print(1)"}')

    exit_code = main()

    assert exit_code == 0
    assert observed == [None]
```

再创建 `tests/worker_subprocess_fixture.py`，它只供 child-process tests 使用：

```python
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from types import SimpleNamespace

from dlubal_rfem_mcp.script_runner import WorkerRequest
from dlubal_rfem_mcp.worker import execute_request


class FixtureGeneralSettings:
    GLOBAL_AXES_ORIENTATION_ZUP = "ZUP"

    def __init__(self) -> None:
        self.global_axes_orientation = "ZUP"


class FixtureRfem:
    class BaseData:
        GeneralSettings = FixtureGeneralSettings


class FixtureApp:
    def get_base_data(self):
        return SimpleNamespace(general_settings=FixtureGeneralSettings())

    def pollute(self) -> None:
        os.environ["RFEM_WORKER_POLLUTION"] = "child-only"


class FixtureSession:
    @contextmanager
    def connection(self, *, cleanup_warnings):
        del cleanup_warnings
        yield FixtureApp()


def main() -> int:
    request = WorkerRequest.model_validate_json(sys.stdin.read())
    response = execute_request(
        request,
        session=FixtureSession(),
        rfem_module=FixtureRfem,
        common_module=SimpleNamespace(),
    )
    sys.stdout.write(response.model_dump_json(by_alias=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

在 `test_script_runner.py` 加入已知 dynamic-reflection corpus：

```python
def test_reflection_payload_is_contained_by_worker_process(monkeypatch) -> None:
    payload = (
        "klass = getattr((), '__' + 'class__')\n"
        "base = getattr(klass, '__' + 'base__')\n"
        "subclasses = getattr(base, '__' + 'subclasses__')()\n"
        "app.pollute()\n"
        "print(len(subclasses))"
    )
    assert validate_code_ast(payload) is None
    monkeypatch.delenv("RFEM_WORKER_POLLUTION", raising=False)
    fixture = Path(__file__).with_name("worker_subprocess_fixture.py")
    runner = RfemScriptRunner(
        launcher=ProductionWorkerLauncher(command=(sys.executable, str(fixture)))
    )

    result = runner.execute(payload)

    assert result.stdout.splitlines()[-1].isdigit()
    assert os.environ.get("RFEM_WORKER_POLLUTION") is None


def test_infinite_loop_cannot_bypass_parent_deadline() -> None:
    fixture = Path(__file__).with_name("worker_subprocess_fixture.py")
    runner = RfemScriptRunner(
        launcher=ProductionWorkerLauncher(command=(sys.executable, str(fixture))),
        timeout_seconds=0.1,
    )

    with pytest.raises(ScriptTimedOut):
        runner.execute("while True:\n    pass")

    assert runner.gate.status == "idle"
```

corpus 的目的正是证明 validator 不是安全边界：payload 可以通过 AST，但污染留在 child，deadline 仍由 parent 强制执行。不要把测试改成“必须由 denylist 拒绝”。

- [ ] **Step 3: 运行测试确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_session.py tests/test_worker.py -q
```

Expected: worker module 不存在，session close exception 仍覆盖成功。

- [ ] **Step 4: 将 session cleanup 改成 best-effort warning**

在 `session.py` 增加 logger，并将 context manager 签名/cleanup 改为：

```python
import logging

logger = logging.getLogger("dlubal_rfem_mcp.worker")


@contextmanager
def connection(
    self,
    timeout: float = 600.0,
    *,
    cleanup_warnings: list[str] | None = None,
):
    acquired = self._lock.acquire(timeout=timeout)
    if not acquired:
        raise RuntimeError("RFEM is busy executing another request. Try again later.")
    app: ApplicationLike | None = None
    try:
        for attempt in range(3):
            try:
                app = self._application_factory(
                    api_key_name=self._api_key_name,
                    api_key_value=self._api_key_value,
                    url=self._api_url,
                    port=self._api_port,
                )
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(0.5)
        if app is None:
            raise RuntimeError("RFEM connection was not created")
        yield app
    finally:
        try:
            if app is not None and hasattr(app, "close_connection"):
                app.close_connection()
        except Exception as exc:
            if cleanup_warnings is not None:
                cleanup_warnings.append("connectionCleanupFailed")
            logger.warning(
                "RFEM connection cleanup failed",
                extra={"error_kind": type(exc).__name__},
            )
        finally:
            self._lock.release()
```

实际编辑时保留该方法在 `RfemSession` class 内的缩进；不要改变 connection factory 参数和 3×0.5s pre-yield retry。

- [ ] **Step 5: 实现 `BoundedTextBuffer` 与 orientation helpers**

在 `worker.py` 建立以下核心：

```python
from __future__ import annotations

import io
import json
import math
import os
import sys
from contextlib import redirect_stdout
from typing import Any

from .sandbox import SAFE_BUILTINS, validate_code_ast
from .script_runner import (
    SCRIPT_STDOUT_LIMIT,
    WorkerErrorPayload,
    WorkerRequest,
    WorkerSuccessPayload,
)
from .session import RfemSession
from .settings import Settings


class BoundedTextBuffer(io.TextIOBase):
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._bytes = bytearray()
        self.truncated = False

    def writable(self) -> bool:
        return True

    def write(self, value: str) -> int:
        encoded = value.encode("utf-8")
        remaining = self.limit - len(self._bytes)
        if remaining > 0:
            self._bytes.extend(encoded[:remaining])
        if len(encoded) > remaining:
            self.truncated = True
        return len(value)

    def getvalue(self) -> str:
        return bytes(self._bytes).decode("utf-8", errors="ignore")


def _read_orientation(app: Any, rfem_module: Any) -> tuple[bool, str]:
    base_data = app.get_base_data()
    current = base_data.general_settings.global_axes_orientation
    z_up_value = rfem_module.BaseData.GeneralSettings.GLOBAL_AXES_ORIENTATION_ZUP
    z_up = current == z_up_value
    return z_up, "zUp" if z_up else "zDown"


def _install_orientation_helpers(
    scope: dict[str, Any],
    app: Any,
    rfem_module: Any,
) -> dict[str, str]:
    state = {"orientation": "zDown"}

    def apply(*, refreshed: bool) -> None:
        z_up, orientation = _read_orientation(app, rfem_module)
        state["orientation"] = orientation
        scope["z_up"] = z_up
        scope["gravity_sign"] = -1 if z_up else 1
        scope["z"] = (lambda height: height) if z_up else (lambda height: -height)
        if refreshed:
            print("[Orientation refreshed: Z-" + ("UP" if z_up else "DOWN") + "]")
        else:
            print(
                "[Z-axis: "
                + ("UP" if z_up else "DOWN")
                + ", gravity_sign="
                + str(scope["gravity_sign"])
                + "]"
            )

    def refresh_orientation() -> None:
        apply(refreshed=True)

    scope["refresh_orientation"] = refresh_orientation
    apply(refreshed=False)
    return state
```

如果第一次 `_read_orientation()` 抛错，必须在用户 `exec` 前返回 `OrientationUnavailable`；`refresh_orientation()` 的异常发生在用户代码阶段，按 `UserScriptError` 处理，不默认为 Z-down。

- [ ] **Step 6: 实现 worker request execution 和安全错误压缩**

`execute_request()` 的控制流：

```python
def execute_request(
    request: WorkerRequest,
    *,
    session: Any,
    rfem_module: Any,
    common_module: Any,
    sensitive_values: tuple[str, ...] = (),
):
    rejection = validate_code_ast(
        request.code,
        available_objects="app, rfem, common, math, z_up, gravity_sign, z, refresh_orientation",
    )
    if rejection is not None:
        return WorkerErrorPayload(
            status="error",
            code="UserScriptError",
            message=rejection[:2048],
        )

    capture = BoundedTextBuffer(SCRIPT_STDOUT_LIMIT)
    cleanup_warnings: list[str] = []
    try:
        with session.connection(cleanup_warnings=cleanup_warnings) as app:
            scope = {
                "__builtins__": SAFE_BUILTINS.copy(),
                "app": app,
                "rfem": rfem_module,
                "common": common_module,
                "math": math,
            }
            with redirect_stdout(capture):
                try:
                    orientation_state = _install_orientation_helpers(
                        scope,
                        app,
                        rfem_module,
                    )
                except Exception:
                    return WorkerErrorPayload(
                        status="error",
                        code="OrientationUnavailable",
                        message="Unable to determine RFEM global axes.",
                    )
                try:
                    exec(compile(request.code, "<rfem-script>", "exec"), scope, scope)
                except Exception as exc:
                    safe_message = sanitize_user_error(exc, sensitive_values)
                    return WorkerErrorPayload(
                        status="error",
                        code="UserScriptError",
                        message=safe_message,
                    )
    except Exception:
        return WorkerErrorPayload(
            status="error",
            code="RfemUnavailable",
            message="RFEM connection is unavailable.",
        )

    return WorkerSuccessPayload(
        status="completed",
        stdout=capture.getvalue(),
        stdoutTruncated=capture.truncated,
        orientation=orientation_state["orientation"],
        warnings=cleanup_warnings,
)
```

redaction 与 production construction 使用完整实现：

```python
def sanitize_user_error(exc: Exception, sensitive_values: tuple[str, ...]) -> str:
    message = f"{type(exc).__name__}: {exc}"
    for value in sensitive_values:
        if value:
            message = message.replace(value, "[REDACTED]")
    return message[:2048]


def run_from_installed_rfem(request: WorkerRequest):
    try:
        settings = Settings.load()
        from dlubal.api import common, rfem

        session = RfemSession(
            settings.api_key_name,
            settings.required_api_key,
            settings.api_url,
            settings.api_port,
        )
    except Exception:
        return WorkerErrorPayload(
            status="error",
            code="RfemUnavailable",
            message="RFEM connection is unavailable.",
        )

    env_file = os.environ.get("OPENDESIGN_ENV_FILE", "")
    return execute_request(
        request,
        session=session,
        rfem_module=rfem,
        common_module=common,
        sensitive_values=(
            settings.required_api_key,
            env_file,
            sys.executable,
            "python -m dlubal_rfem_mcp.worker",
        ),
    )
```

用户异常消息进入 response 前必须移除 API key、`OPENDESIGN_ENV_FILE` 绝对路径和 worker command；测试分别注入这四类值并断言 response 只含 `[REDACTED]`。

- [ ] **Step 7: 实现单 request/response `main()`**

```python
def main() -> int:
    os.environ.pop("OPENDESIGN_MCP_CONTROL_TOKEN", None)
    try:
        request = WorkerRequest.model_validate_json(sys.stdin.read())
        response = run_from_installed_rfem(request)
    except Exception as exc:
        sys.stderr.write(f"worker protocol failure: {type(exc).__name__}\n")
        return 2
    sys.stdout.write(response.model_dump_json(by_alias=True))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

protocol stdout 只能由最后两行写入；user stdout 始终进入 `BoundedTextBuffer`。将 `RfemScriptRunner.__init__` 的 launcher 参数改为可选，并默认构造 `ProductionWorkerLauncher()`。

- [ ] **Step 8: 运行 worker/session/runner 测试**

Run:

```powershell
uv run --extra test python -m pytest tests/test_session.py tests/test_worker.py tests/test_script_runner.py tests/test_sandbox.py -q
```

Expected: PASS；close failure 是 warning，orientation failure 不执行用户代码，UTF-8 stdout 不超过 262,144 bytes。

- [ ] **Step 9: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/worker.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/session.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py apps/mcp-providers/dlubal-rfem/tests/test_worker.py apps/mcp-providers/dlubal-rfem/tests/worker_subprocess_fixture.py apps/mcp-providers/dlubal-rfem/tests/test_session.py apps/mcp-providers/dlubal-rfem/tests/test_script_runner.py apps/mcp-providers/dlubal-rfem/tests/test_package_structure.py
git commit -m "feat: execute rfem code in one-shot worker"
```

---

### Task 5: 建立精确 health 模型与无 secret 的 probe

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/lifecycle.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_session.py`

**Interfaces:**
- Produces: `HealthStatus`
- Produces: `ProviderHealthProbe.snapshot(declared_tools, visible_tools)`
- Consumes: shared `ExecutionGate`
- Preserves: health 在 RFEM 未配置、未安装或未运行时仍返回成功诊断
- Transitional: 保留旧 `health_check()` 到 Task 6 完成 tools wiring，确保每个 task commit 的全套测试可运行

- [ ] **Step 1: 用参数化测试固定 health 状态矩阵**

在 `tests/test_session.py` 用 fake settings/session/checkers 替换旧 `health_check_returns_safe_runtime_metadata`：

```python
def failing_settings_loader():
    raise ValueError("unconfigured")


@pytest.mark.parametrize(
    ("configured", "installed", "running", "connected", "gate_status", "api_status", "execution_status"),
    [
        (False, False, False, False, "idle", "unconfigured", "idle"),
        (True, True, False, False, "idle", "disconnected", "idle"),
        (True, True, True, True, "idle", "connected", "idle"),
        (True, True, True, False, "busy", "busy", "busy"),
        (True, True, True, False, "faulted", "disconnected", "faulted"),
    ],
)
def test_health_status_matrix(
    configured,
    installed,
    running,
    connected,
    gate_status,
    api_status,
    execution_status,
) -> None:
    gate = ExecutionGate()
    if gate_status == "busy":
        assert gate.try_enter() is True
    elif gate_status == "faulted":
        gate.mark_faulted()

    probe = ProviderHealthProbe(
        gate=gate,
        settings_loader=(lambda: object()) if configured else failing_settings_loader,
        installation_checker=lambda: installed,
        process_checker=lambda: running,
        connection_checker=lambda settings: connected,
    )

    result = probe.snapshot(
        declared_tools=("health_check", "run_rfem_script", "inspect_rfem_api"),
        visible_tools=("health_check", "inspect_rfem_api"),
    )

    assert result.api_status == api_status
    assert result.execution_status == execution_status
    assert result.model_dump(by_alias=True)["configured"] is configured
    assert result.model_dump(by_alias=True)["rfemInstalled"] is installed
    assert result.model_dump(by_alias=True)["rfemProcessRunning"] is running
    assert "apiKey" not in result.model_dump_json(by_alias=True)
    assert "executable" not in result.model_dump_json(by_alias=True).lower()
```

另加测试：gate 为 busy 时 `connection_checker` 必须零调用。

- [ ] **Step 2: 运行测试确认旧 health shape 失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_session.py -q
```

Expected: `ProviderHealthProbe`/`HealthStatus` 不存在。

- [ ] **Step 3: 重写 lifecycle 为只读诊断模型**

保留 `is_rfem_running()`，新增：

```python
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import SERVER_VERSION
from .script_runner import ExecutionGate


class HealthStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    server_version: str = Field(default=SERVER_VERSION, alias="serverVersion")
    configured: bool
    rfem_installed: bool = Field(alias="rfemInstalled")
    rfem_process_running: bool = Field(alias="rfemProcessRunning")
    api_status: Literal["connected", "disconnected", "busy", "unconfigured"] = Field(
        alias="apiStatus"
    )
    execution_status: Literal["idle", "busy", "faulted"] = Field(
        alias="executionStatus"
    )
    declared_tools: list[str] = Field(alias="declaredTools")
    visible_tools: list[str] = Field(alias="visibleTools")


class ProviderHealthProbe:
    def __init__(
        self,
        *,
        gate: ExecutionGate,
        settings_loader,
        installation_checker,
        process_checker,
        connection_checker,
    ) -> None:
        self.gate = gate
        self.settings_loader = settings_loader
        self.installation_checker = installation_checker
        self.process_checker = process_checker
        self.connection_checker = connection_checker

    def snapshot(self, *, declared_tools, visible_tools) -> HealthStatus:
        try:
            settings = self.settings_loader()
            configured = True
        except Exception:
            settings = None
            configured = False

        installed = bool(self.installation_checker())
        running = bool(self.process_checker())
        execution_status = self.gate.status
        if execution_status == "busy":
            api_status = "busy"
        elif not configured:
            api_status = "unconfigured"
        elif execution_status == "faulted":
            api_status = "disconnected"
        else:
            try:
                connected = running and bool(self.connection_checker(settings))
            except Exception:
                connected = False
            api_status = "connected" if connected else "disconnected"

        return HealthStatus(
            configured=configured,
            rfemInstalled=installed,
            rfemProcessRunning=running,
            apiStatus=api_status,
            executionStatus=execution_status,
            declaredTools=list(declared_tools),
            visibleTools=list(visible_tools),
        )
```

production `connection_checker` 使用一次 fresh `RfemSession.is_connected()`；`installation_checker` 只返回 bool，不返回或记录具体 executable path。

production adapters 保持在 `lifecycle.py`，不建立 registry：

```python
def rfem_is_installed() -> bool:
    configured = os.environ.get("DLUBAL_RFEM_EXE_PATH")
    if configured and Path(configured).is_file():
        return True
    if DEFAULT_RFEM_EXE_PATH.is_file():
        return True
    return find_dlubal_exe("RFEM 6", "RFEM6.exe", "RFEM6") is not None


def settings_connection_checker(settings: Settings) -> bool:
    session = RfemSession(
        settings.api_key_name,
        settings.required_api_key,
        settings.api_url,
        settings.api_port,
    )
    return session.is_connected()


def build_health_probe(gate: ExecutionGate) -> ProviderHealthProbe:
    return ProviderHealthProbe(
        gate=gate,
        settings_loader=Settings.load,
        installation_checker=rfem_is_installed,
        process_checker=is_rfem_running,
        connection_checker=settings_connection_checker,
    )
```

补齐 `os`、`Path`、`Settings`、`DEFAULT_RFEM_EXE_PATH`、`find_dlubal_exe` 和 `RfemSession` imports。health 不把这些 path/secret 放进 model/log。

本 Task 只新增模型/probe；暂不删除文件底部旧 `health_check()`，因为当前 `tools.py` 到 Task 6 前仍 import 它。Task 6 改完 tool adapter 后删除旧函数和旧 shape 断言。

- [ ] **Step 4: 运行 health tests**

Run:

```powershell
uv run --extra test python -m pytest tests/test_session.py -q
```

Expected: PASS；busy 不创建 probe connection，unconfigured 不抛 tool error。

- [ ] **Step 5: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/lifecycle.py apps/mcp-providers/dlubal-rfem/tests/test_session.py
git commit -m "feat: expose precise rfem health states"
```

---

### Task 6: 把 runner/health 接入 FastMCP `ToolResult`、`ToolError`、schema 与线程安全 lazy runtime

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`

**Interfaces:**
- Consumes: `RuntimeBundle.runner`、`RuntimeBundle.health_probe`
- Produces: explicit `ScriptExecutionResult` output schema
- Produces: success text content + structured content
- Produces: domain failures through MCP `is_error=true`
- Preserves: exactly three short tool names and annotations-driven HITL metadata

- [ ] **Step 1: 用 stub runner 重写旧的 in-process execution tests**

删除 `test_app.py` 中依赖 `session`、`rfem_module`、`common_module` 并验证 provider 主进程 `exec` 的测试，增加：

```python
from fastmcp import Client

from dlubal_rfem_mcp.script_runner import (
    RfemBusy,
    ScriptExecutionResult,
    UserScriptError,
)


class StubRunner:
    def __init__(self, outcome) -> None:
        self.outcome = outcome
        self.calls: list[str] = []
        self.gate = ExecutionGate()

    def execute(self, code: str) -> ScriptExecutionResult:
        self.calls.append(code)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def successful_result(*, truncated: bool = False) -> ScriptExecutionResult:
    return ScriptExecutionResult(
        stdout="[Z-axis: UP, gravity_sign=-1]\n42\n",
        stdoutTruncated=truncated,
        durationMs=12,
        orientation="zUp",
        warnings=[],
    )


@pytest.mark.asyncio
async def test_run_script_returns_text_and_structured_content() -> None:
    runner = StubRunner(successful_result())
    app = create_app(runner=runner, api_inspector=lambda query: query)

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print(42)"},
            raise_on_error=False,
        )

    assert result.is_error is False
    assert result.content[0].text == "Output:\n[Z-axis: UP, gravity_sign=-1]\n42\n"
    assert result.structured_content == successful_result().model_dump(by_alias=True)
    assert runner.calls == ["print(42)"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [
        RfemBusy(RfemBusy.client_message),
        UserScriptError("ValueError: safe message"),
    ],
)
async def test_domain_failure_uses_mcp_error_channel(error) -> None:
    app = create_app(runner=StubRunner(error), api_inspector=lambda query: query)

    async with Client(app) as client:
        result = await client.call_tool(
            "run_rfem_script",
            {"code": "print(42)"},
            raise_on_error=False,
        )

    assert result.is_error is True
    assert "Traceback" not in result.content[0].text


@pytest.mark.asyncio
async def test_run_script_declares_business_output_schema() -> None:
    app = create_app(runner=StubRunner(successful_result()))
    tools = await list_tools_by_name(app)

    assert tools["run_rfem_script"].output_schema == (
        ScriptExecutionResult.model_json_schema(by_alias=True)
    )
    assert tools["run_rfem_script"].parameters["properties"]["code"]["description"]
```

再补 truncated/no-output text、inspector failure `is_error=true`、internal exception masked、完整 annotations 和 health unconfigured success 测试。

- [ ] **Step 2: 写 lazy runtime race 的失败测试**

```python
import threading
import time
from concurrent.futures import ThreadPoolExecutor


def test_lazy_runtime_initializes_exactly_once_under_concurrency() -> None:
    calls = 0
    start = threading.Barrier(3)
    bundle = object()

    def factory():
        nonlocal calls
        time.sleep(0.05)
        calls += 1
        return bundle

    runtime = make_lazy_runtime(factory)

    def invoke():
        start.wait()
        return runtime()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(invoke) for _ in range(2)]
        start.wait()
        results = [future.result() for future in futures]

    assert results == [bundle, bundle]
    assert calls == 1


def test_lazy_runtime_does_not_cache_initialization_failure() -> None:
    calls = 0
    bundle = object()

    def factory():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("temporary")
        return bundle

    runtime = make_lazy_runtime(factory)
    with pytest.raises(RuntimeError, match="temporary"):
        runtime()

    assert runtime() is bundle
    assert calls == 2
```

该 barrier 只同步两条外层调用，不进入 factory，因此不会在 lazy runtime lock 内互等。

- [ ] **Step 3: 运行契约测试确认旧实现失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -q
```

Expected: create_app 不接受 runner、旧工具返回普通字符串/错误字符串、无 output schema。

- [ ] **Step 4: 在 server 建立唯一 lazy `RuntimeBundle`**

```python
from dataclasses import dataclass
from threading import Lock

from .lifecycle import ProviderHealthProbe
from .script_runner import RfemScriptRunner


@dataclass(frozen=True)
class RuntimeBundle:
    runner: RfemScriptRunner
    health_probe: ProviderHealthProbe


def make_lazy_runtime(factory):
    cache: RuntimeBundle | None = None
    lock = Lock()

    def runtime() -> RuntimeBundle:
        nonlocal cache
        if cache is not None:
            return cache
        with lock:
            if cache is None:
                candidate = factory()
                cache = candidate
        return cache

    return runtime
```

`create_app()` 接受仅供测试的 `runner`、`health_probe` 和 `runtime_factory` injection；production factory 创建一个 shared `ExecutionGate`，用它构造 runner 与 health probe。不得为 health 或 tools 再创建第二把 RFEM execution gate，也不得在 module import 时 `Settings.load()`。

具体 factory wiring：

```python
def create_app(
    *,
    runner: RfemScriptRunner | None = None,
    health_probe: ProviderHealthProbe | None = None,
    runtime_factory=None,
    api_inspector=default_api_inspector,
) -> FastMCP:
    def build_runtime() -> RuntimeBundle:
        active_runner = runner or RfemScriptRunner()
        active_health_probe = health_probe or build_health_probe(active_runner.gate)
        return RuntimeBundle(
            runner=active_runner,
            health_probe=active_health_probe,
        )

    runtime = make_lazy_runtime(runtime_factory or build_runtime)
```

如同时传 `runtime_factory` 与 `runner/health_probe`，立即抛 `ValueError`，避免两套 test seams。module-level `mcp = create_app()` 仍不读 settings/secret；首次实际 tool call 才构造 bundle，worker 内才加载执行设置。

- [ ] **Step 5: 将 tools.py 缩成 FastMCP adapter**

删除 `io`、`queue`、`sys`、`threading`、`traceback`、`_ORIENTATION_PREAMBLE` 和父进程 `exec`。使用：

```python
from typing import Annotated

from fastmcp.exceptions import ToolError
from fastmcp.tools.tool import ToolResult
from mcp.types import TextContent, ToolAnnotations
from pydantic import Field

from .script_runner import RfemMcpError, ScriptExecutionResult

CodeInput = Annotated[
    str,
    Field(
        description=(
            "Python executed in a one-shot RFEM worker with app, rfem, common, math, "
            "z_up, gravity_sign, z, and refresh_orientation available."
        )
    ),
]
QueryInput = Annotated[
    str,
    Field(description="Installed RFEM API class, enum, field, helper, or method query."),
]
```

读取工具 annotations 显式设置四个 hint：

```python
def read_annotations(title: str) -> ToolAnnotations:
    return ToolAnnotations(
        title=title,
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=True,
    )
```

script adapter：

```python
@app.tool(
    name=script_tool.name,
    description=script_tool.description,
    annotations=script_tool.annotations,
    tags=script_tool.tags,
    output_schema=ScriptExecutionResult.model_json_schema(by_alias=True),
)
def tool_run_rfem_script(code: CodeInput) -> ToolResult:
    try:
        result = runtime().runner.execute(code)
    except RfemMcpError as exc:
        raise ToolError(str(exc)) from exc

    if result.stdout.strip():
        text = "Output:\n" + result.stdout
    else:
        text = "Command executed. (No textual output)"
    if result.stdout_truncated:
        text += "\n[Output truncated at 262144 bytes]"
    return ToolResult(
        content=[TextContent(type="text", text=text)],
        structured_content=result.model_dump(by_alias=True),
    )
```

inspector 捕获已知异常并抛 `ToolError("RFEM API inspection failed.")`；原始异常只交给后续 audit/lifecycle logger。未知异常不包成 domain string，让 `mask_error_details=True` 生效。

完成三个 tool adapters 后，从 `lifecycle.py` 删除 Task 5 暂留的旧 `health_check()` compatibility function；此时所有 callers 已迁到 `ProviderHealthProbe`。

- [ ] **Step 6: 接入 async health tool 与 visible tools**

```python
@app.tool(
    name=health_tool.name,
    description=health_tool.description,
    annotations=health_tool.annotations,
    tags=health_tool.tags,
)
async def tool_health_check() -> HealthStatus:
    visible = [tool.name for tool in await app.list_tools()]
    return runtime().health_probe.snapshot(
        declared_tools=TOOL_NAMES,
        visible_tools=visible,
    )
```

从 `.lifecycle` import `HealthStatus`，让 FastMCP 从 Pydantic return type 生成 health structured schema。工具说明统一为“identifier/signature 不确定时 inspect，实际操作 run”，删除 “FIRST tool” 冲突。health 仍不是 per-tool audit target。

- [ ] **Step 7: 运行 provider 契约测试**

Run:

```powershell
uv run --extra test python -m pytest tests/test_app.py tests/test_script_runner.py tests/test_worker.py tests/test_session.py -q
```

Expected: PASS；成功同时有 text/structured content，所有 domain failure `is_error=true`，三个工具名不变。

- [ ] **Step 8: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py apps/mcp-providers/dlubal-rfem/tests/test_app.py
git commit -m "feat: expose structured rfem tool results"
```

---

### Task 7: 用 FastMCP middleware 集中 audit 并验证脱敏

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`

**Interfaces:**
- Consumes: FastMCP `Middleware.on_call_tool`
- Produces: one audit record for `run_rfem_script`/`inspect_rfem_api`
- Excludes: `health_check`
- Records only: tool name、request id、argument-key schema hash、status、safe error kind、duration

- [ ] **Step 1: 重写 audit tests，固定允许字段和禁止内容**

在 `tests/test_app.py` 替换手工 `log_tool_call` 测试：

```python
@pytest.mark.asyncio
async def test_audit_middleware_records_shape_without_values_or_output(
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret_code = "print('secret-script-body')"
    control_token = "desktop-control-token"
    api_key = "rfem-api-key"
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", control_token)
    monkeypatch.setenv("DLUBAL_RFEM_API_KEY", api_key)
    app = create_app(runner=StubRunner(successful_result()))

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            await client.call_tool("run_rfem_script", {"code": secret_code})

    records = audit_records(caplog)
    assert len(records) == 1
    record = records[0]
    assert record.tool_name == "run_rfem_script"
    assert record.status == "completed"
    assert isinstance(record.duration_ms, int)
    assert re.fullmatch(r"[0-9a-f]{16}", record.argument_schema_hash)
    rendered = JSONFormatter().format(record)
    for forbidden in [secret_code, "secret-script-body", control_token, api_key, "Output:"]:
        assert forbidden not in rendered


@pytest.mark.asyncio
async def test_health_is_excluded_from_per_tool_audit(caplog) -> None:
    app = create_app(
        runner=StubRunner(successful_result()),
        health_probe=FakeHealthProbe(),
    )

    with caplog.at_level(logging.INFO, logger="dlubal_rfem_mcp.audit"):
        async with Client(app) as client:
            await client.call_tool("health_check", {})

    assert audit_records(caplog) == []
```

同时参数化 success、empty output、ToolError 和 masked internal failure，期望 `completed | empty | error | failed`。

- [ ] **Step 2: 运行 audit tests 确认旧手工日志不满足 contract**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_app.py -k audit -q
```

Expected: 缺少 status/schema hash/request id，或仍走工具分支手工日志。

- [ ] **Step 3: 实现官方 middleware hook**

在 `logging_config.py` 增加：

```python
import hashlib
import time

from fastmcp.server.middleware import Middleware, MiddlewareContext


class ToolAuditMiddleware(Middleware):
    def __init__(self, *, excluded_tools: set[str] | None = None) -> None:
        self.excluded_tools = excluded_tools or set()

    async def on_call_tool(self, context: MiddlewareContext, call_next):
        tool_name = context.message.name
        if tool_name in self.excluded_tools:
            return await call_next(context)

        arguments = context.message.arguments or {}
        keys = "\0".join(sorted(str(key) for key in arguments))
        schema_hash = hashlib.sha256(keys.encode("utf-8")).hexdigest()[:16]
        request_id = None
        if context.fastmcp_context is not None:
            request_id = str(context.fastmcp_context.request_id)
        started = time.monotonic()
        status = "failed"
        error_kind = None
        try:
            result = await call_next(context)
            if result.is_error:
                status = "error"
            elif not result.content and not result.structured_content:
                status = "empty"
            else:
                status = "completed"
            return result
        except Exception as exc:
            error_kind = type(exc).__name__
            raise
        finally:
            audit_logger.info(
                "MCP tool call",
                extra={
                    "tool_name": tool_name,
                    "request_id": request_id,
                    "argument_schema_hash": schema_hash,
                    "status": status,
                    "error_kind": error_kind,
                    "duration_ms": round((time.monotonic() - started) * 1000),
                },
            )
```

FastMCP 当前 `CallToolRequestParams` 的 attributes 以锁定版本实际 API 为准；如对象字段名改变，只调整这一官方 middleware adapter，不在 tools 里恢复手工审计。

- [ ] **Step 4: 限定 JSON formatter 字段并注册 middleware**

JSON formatter 只复制固定 allowlist：

```python
AUDIT_FIELDS = (
    "tool_name",
    "request_id",
    "argument_schema_hash",
    "status",
    "error_kind",
    "duration_ms",
)
```

在 `create_app()` 注册：

```python
app.add_middleware(ToolAuditMiddleware(excluded_tools={"health_check"}))
```

从 `tools.py` 删除全部 `log_tool_call()` import/calls，并删除旧 helper。生命周期日志只能包含 `worker_started`、`worker_timed_out`、`worker_reaped`、`worker_faulted` 等固定事件和 error type，不记录 code/query/stdout/paths/secrets。

- [ ] **Step 5: 运行 audit 与 formatter tests**

Run:

```powershell
uv run --extra test python -m pytest tests/test_app.py -k "audit or formatter or masked" -q
```

Expected: PASS；任何序列化 audit record 都不含原始 arguments、输出、token、API key 或 traceback。

- [ ] **Step 6: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/logging_config.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py apps/mcp-providers/dlubal-rfem/tests/test_app.py
git commit -m "feat: centralize rfem tool audit middleware"
```

---

### Task 8: 加固 provider visibility custom route 的 token 与严格 JSON contract

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/pyproject.toml`
- Modify: `apps/mcp-providers/dlubal-rfem/uv.lock`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py`
- Create: `apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_app.py`

**Interfaces:**
- Consumes: `OPENDESIGN_MCP_CONTROL_TOKEN`
- Consumes: `Authorization: Bearer {control-token}`
- Produces: 401 wrong/missing、503 unconfigured、400 invalid payload、2xx valid snapshot/update
- Preserves: existing visibility snapshot shape and FastMCP server-level enable/disable behavior

- [ ] **Step 1: 增加显式 ASGI test dependency**

在 `[project.optional-dependencies].test` 加：

```toml
"httpx>=0.27,<1",
```

运行 `uv lock`，避免测试依赖仅靠 FastMCP transitively 提供。

- [ ] **Step 2: 写 HTTP/ASGI 鉴权失败测试**

创建 `tests/test_visibility_routes.py`：

```python
from __future__ import annotations

import httpx
import pytest

from dlubal_rfem_mcp.server import create_app


def asgi_client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app.http_app(path="/mcp")),
        base_url="http://test",
    )


@pytest.mark.asyncio
async def test_visibility_route_is_503_when_control_token_unconfigured(monkeypatch) -> None:
    monkeypatch.delenv("OPENDESIGN_MCP_CONTROL_TOKEN", raising=False)
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.get("/opendesign/visibility/tools")

    assert response.status_code == 503
    assert "tools" not in response.json()


@pytest.mark.asyncio
@pytest.mark.parametrize("authorization", [None, "Bearer wrong", "Basic token"])
async def test_visibility_route_rejects_missing_or_wrong_token(
    monkeypatch,
    authorization,
) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()
    headers = {} if authorization is None else {"Authorization": authorization}

    async with asgi_client(app) as client:
        response = await client.get(
            "/opendesign/visibility/tools",
            headers=headers,
        )

    assert response.status_code == 401
    assert "tools" not in response.json()
    assert "correct-token" not in response.text
```

另加测试证明 token 未配置时 MCP client 仍能 `tools/list` 三工具。

- [ ] **Step 3: 写 strict POST payload 参数化测试**

```python
INVALID_PAYLOADS = [
    {"toolName": "run_rfem_script"},
    {"toolName": "run_rfem_script", "enabled": "false"},
    {"toolName": "run_rfem_script", "enabled": 0},
    {"toolName": "run_rfem_script", "enabled": None},
    {"toolName": "run_rfem_script", "key": "tool:run_rfem_script", "enabled": False},
    {"toolName": "run_rfem_script", "enabled": False, "unknown": True},
]


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", INVALID_PAYLOADS)
async def test_visibility_post_rejects_non_strict_payload(monkeypatch, payload) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.post(
            "/opendesign/visibility/tools",
            headers={"Authorization": "Bearer correct-token"},
            json=payload,
        )

    assert response.status_code == 400
    assert "correct-token" not in response.text


@pytest.mark.asyncio
async def test_json_false_disables_tool_and_returns_snapshot(monkeypatch) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.post(
            "/opendesign/visibility/tools",
            headers={"Authorization": "Bearer correct-token"},
            json={"toolName": "run_rfem_script", "enabled": False},
        )

    assert response.status_code == 200
    snapshot = response.json()["snapshot"]
    tools = {tool["name"]: tool for tool in snapshot["tools"]}
    assert tools["run_rfem_script"]["enabled"] is False
```

再以 FastMCP `Client` 断言 disabled tool 从 `tools/list` 消失且不可调用。

- [ ] **Step 4: 运行 visibility tests 确认现状失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv lock
uv run --extra test python -m pytest tests/test_visibility_routes.py -q
```

Expected: 当前 route 无鉴权且 `bool("false") is True`，多个测试失败。

- [ ] **Step 5: 实现严格 Pydantic request model**

在 `server.py` 增加：

```python
import os
import secrets

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator


class VisibilityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    tool_name: str | None = Field(default=None, alias="toolName")
    key: str | None = None
    enabled: StrictBool

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "VisibilityUpdate":
        values = [value for value in (self.tool_name, self.key) if value is not None]
        if len(values) != 1 or not values[0].strip():
            raise ValueError("exactly one non-empty toolName or key is required")
        return self

    @property
    def selected_name(self) -> str:
        return tool_name_from_key(self.tool_name or self.key or "")
```

- [ ] **Step 6: 在 GET/POST 前统一验证 Bearer token**

```python
def authorize_visibility_request(request):
    token = os.environ.get("OPENDESIGN_MCP_CONTROL_TOKEN")
    if not token:
        return JSONResponse({"error": "visibility control unavailable"}, status_code=503)
    supplied = request.headers.get("authorization", "")
    expected = f"Bearer {token}"
    if not secrets.compare_digest(supplied, expected):
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    return None
```

route 最前面调用该 helper。POST 用 `VisibilityUpdate.model_validate(await request.json())`，捕获 `JSONDecodeError`/`ValidationError` 统一返回无 detail 的 400。未知 tool 返回 400，但不附 snapshot；成功才返回既有 full snapshot。

- [ ] **Step 7: 验证 token 不进 response/log 且 MCP endpoint 不受影响**

Run:

```powershell
uv run --extra test python -m pytest tests/test_visibility_routes.py tests/test_app.py -k "visibility or minimal_official_tools or disabled_tool" -q
```

Expected: PASS；401/503 body 无 snapshot/token，合法 JSON boolean `false` 真正禁用。

- [ ] **Step 8: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/pyproject.toml apps/mcp-providers/dlubal-rfem/uv.lock apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/server.py apps/mcp-providers/dlubal-rfem/tests/test_visibility_routes.py apps/mcp-providers/dlubal-rfem/tests/test_app.py
git commit -m "fix: authenticate rfem visibility control"
```

---

### Task 9: 修复 introspection、自然版本排序和 provider-owned RFEM 启动死代码

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection/index.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection/render.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection/resolve.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/settings.py`
- Modify: `apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/lifecycle.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_introspection.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_config.py`
- Modify: `apps/mcp-providers/dlubal-rfem/tests/test_session.py`

**Interfaces:**
- Preserves: installed Dlubal descriptor/reflection introspection
- Produces: version-keyed retryable cache、stable ordering、32,768-char budget
- Produces: numeric natural install sorting
- Removes: provider launch/start RFEM responsibility

- [ ] **Step 1: 先确认 dead-code caller 事实**

Run:

```powershell
cd D:\AI\Opendesign
rg -n "start_rfem\(|launch_rfem\(" apps docs --glob "!docs/superpowers/**"
```

Expected: production code 中只有 `lifecycle.py` 定义；callers 只在 `tests/test_session.py`。若出现 production caller，暂停删除并回到架构 spec。

- [ ] **Step 2: 写 deterministic/cache/budget/deprecation 失败测试**

在 `tests/test_introspection.py` 移除“整个 suite 在空索引时 skip”的 helper。保留真实 Dlubal schema cases，但将 dependency availability 单独测试；新增 pure fake index tests：

```python
def test_field_type_uses_non_deprecated_repeated_api() -> None:
    field = SimpleNamespace(
        enum_type=None,
        message_type=None,
        type=FieldDescriptor.TYPE_INT32,
        is_repeated=True,
    )

    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        assert field_type(field) == "list[int]"


def test_index_failure_is_not_cached(monkeypatch) -> None:
    reset_index_cache_for_tests()
    calls = 0

    def builder():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ImportError("temporary")
        return populated_fake_index()

    first = get_index(version_provider=lambda: "2.14.13", builder=builder)
    second = get_index(version_provider=lambda: "2.14.13", builder=builder)

    assert first.error is not None
    assert second.error is None
    assert calls == 2


def test_index_cache_is_scoped_by_dlubal_api_version() -> None:
    reset_index_cache_for_tests()
    calls: list[str] = []

    get_index(version_provider=lambda: "2.14.13", builder=lambda: fake_index(calls, "a"))
    get_index(version_provider=lambda: "2.15.0", builder=lambda: fake_index(calls, "b"))

    assert calls == ["a", "b"]


def test_introspection_output_has_stable_32768_character_budget() -> None:
    result = apply_output_budget("x" * 40_000)

    assert len(result) <= 32_768
    assert "refine" in result.lower() or "drill" in result.lower()
```

为 `render_search` 加相同输入两次完全相等和 score tie 按 `(display, kind, drilldown)` 排序的测试。

- [ ] **Step 3: 写 RFEM install natural sort 测试**

在 `tests/test_config.py` 注入 glob/exists，固定 `RFEM 6.10` 胜过 `RFEM 6.9`：

```python
def test_rfem_install_fallback_uses_numeric_natural_sort(monkeypatch) -> None:
    candidates = [
        r"C:\Program Files\Dlubal\RFEM 6.9\bin\RFEM6.exe",
        r"C:\Program Files\Dlubal\RFEM 6.10\bin\RFEM6.exe",
    ]
    monkeypatch.setattr("glob.glob", lambda pattern: candidates)
    monkeypatch.setattr(Path, "exists", lambda self: True)

    discovered = find_dlubal_exe("RFEM 6", "RFEM6.exe", "missing-registry")

    assert discovered == Path(candidates[1])
```

将 registry access 注入或 monkeypatch，使该测试不依赖真实注册表。

- [ ] **Step 4: 运行聚焦测试确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest tests/test_introspection.py tests/test_config.py tests/test_session.py -q
```

Expected: deprecated `field.label`、单全局 poisoned cache、无字符预算、字符串排序和旧 start tests 导致失败。

- [ ] **Step 5: 实现 repeated API、version cache 与 retry**

`field_type()` 改为：

```python
if field.is_repeated:
    base = f"list[{base}]"
```

cache 采用：

```python
from importlib.metadata import version
from threading import Lock

_INDEX_BY_VERSION: dict[str, Index] = {}
_INDEX_LOCK = Lock()


def reset_index_cache_for_tests() -> None:
    _INDEX_BY_VERSION.clear()


def get_index(*, version_provider=None, builder=None) -> Index:
    version_provider = version_provider or (lambda: version("dlubal.api"))
    try:
        cache_key = version_provider()
    except Exception as exc:
        idx = Index()
        idx.error = f"Could not determine dlubal.api version: {type(exc).__name__}"
        return idx
    with _INDEX_LOCK:
        cached = _INDEX_BY_VERSION.get(cache_key)
        if cached is not None:
            return cached
        try:
            idx = (builder or build_index)()
        except Exception as exc:
            idx = Index()
            idx.error = f"Could not build RFEM API index: {type(exc).__name__}"
            return idx
        if idx.error is None and idx.objects:
            _INDEX_BY_VERSION[cache_key] = idx
        return idx
```

将现有 index construction 移到 `build_index()`；import/index exception 返回带 `error` 的临时 `Index`，不写 cache。`resolve.inspect_rfem_api()` 看到 `index.error` 时抛内部 `RuntimeError`，由 Task 6 的 FastMCP adapter 转成安全 `ToolError`；不再把 import detail 当成功文本返回。reset helper 只供 Python tests import，不注册 MCP tool。

- [ ] **Step 6: 实现 stable sort 和全局字符预算**

objects/enums 在 render 前按 `access_path(item.full_name).casefold()` 排序；search score 改为：

```python
scored.sort(
    key=lambda item: (
        -item[0],
        -item[1],
        item[2].casefold(),
        item[3],
        item[4].casefold(),
    )
)
```

`resolve.py` 对所有返回分支最后调用：

```python
MAX_OUTPUT_CHARACTERS = 32_768
TRUNCATION_NOTICE = "\n[Output truncated; refine the query to drill down.]"


def apply_output_budget(value: str) -> str:
    if len(value) <= MAX_OUTPUT_CHARACTERS:
        return value
    keep = MAX_OUTPUT_CHARACTERS - len(TRUNCATION_NOTICE)
    return value[:keep] + TRUNCATION_NOTICE
```

不得只限制行数而允许单行超预算。

- [ ] **Step 7: 实现 natural sort 并删除 start/launch**

`settings.py` 增加：

```python
import re


def natural_version_key(value: str) -> tuple[tuple[int, object], ...]:
    return tuple(
        (1, int(part)) if part.isdigit() else (0, part.casefold())
        for part in re.split(r"(\d+)", value)
    )
```

glob candidates 使用 `max(matches, key=natural_version_key)`。从 `lifecycle.py` 删除 `launch_rfem()`、`start_rfem()` 和它们专用 imports，从 `test_session.py` 删除四个 start/launch 实现级测试。Provider 只连接已由用户/Tauri 外部启动的 RFEM。

- [ ] **Step 8: 严格运行 warnings 与官方 schema 回归**

Run:

```powershell
uv run --extra test python -W error::DeprecationWarning -m pytest tests/test_introspection.py -q
uv run --extra test python -m pytest tests/test_config.py tests/test_session.py -q
```

Expected: PASS；relation fields、enum、keyword-only method 和 tree-table helper cases 均执行；依赖缺失由独立 error assertion 覆盖，不再整组 skip。

- [ ] **Step 9: 提交**

```powershell
git add apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/introspection apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/settings.py apps/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/lifecycle.py apps/mcp-providers/dlubal-rfem/tests/test_introspection.py apps/mcp-providers/dlubal-rfem/tests/test_config.py apps/mcp-providers/dlubal-rfem/tests/test_session.py
git commit -m "fix: harden rfem introspection and discovery"
```

---

### Task 10: 让 Tauri 生成/保存 control token 并为 visibility 请求发送 Bearer header

**Files:**
- Modify: `apps/desktop-host/src-tauri/Cargo.toml`
- Modify: `apps/desktop-host/src-tauri/Cargo.lock`
- Modify: `apps/desktop-host/src-tauri/src/services/health_check.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs`
- Modify: `apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs`

**Interfaces:**
- Produces: 32-byte CSPRNG token per actual provider spawn
- Stores: token only in private `TrackedMcpServer`
- Injects: `OPENDESIGN_MCP_CONTROL_TOKEN` into provider process env
- Sends: `Authorization: Bearer {control-token}` only to custom visibility route
- Preserves: `.mcp.json`、UI `McpServerSnapshot`、RFEM launch spec and MCP readiness request shape

- [ ] **Step 1: 写 token generation/state 生命周期失败测试**

在 `process_supervisor.rs` 内部 `#[cfg(test)]` module 增加 pure token test，token 不成为 library public API：

```rust
#[test]
fn control_token_uses_32_bytes_and_is_unique_per_generation() {
    let first = generate_control_token().expect("first token");
    let second = generate_control_token().expect("second token");

    assert_eq!(first.expose().len(), 64);
    assert!(first.expose().bytes().all(|byte| byte.is_ascii_hexdigit()));
    assert_ne!(first.expose(), second.expose());
    assert_eq!(format!("{first:?}"), "ControlToken([REDACTED])");
}
```

提供只返回 bool 的 public diagnostic `mcp_server_has_control_token(server_id)` 给现有 start/stop integration fixture：start 后为 true；stop、spawn failure，以及调用 tracked-status cleanup 后为 false。实际 token getter 只用 `pub(crate)`，测试不把 token 输出到 assertion message、snapshot 或日志。

- [ ] **Step 2: 写 raw HTTP request 的 Bearer header 测试**

扩展 `mcp_tool_visibility_tests.rs` 的 loopback fake server，让它捕获 request headers：

```rust
#[tokio::test]
async fn visibility_client_sends_bearer_control_token() {
    let (endpoint, request_rx, handle) = spawn_visibility_server(
        200,
        r#"{"serverId":"dlubal-rfem-mcp_server","tools":[]}"#,
    );

    let snapshot = list_visible_mcp_tools(&endpoint, "control-token")
        .await
        .expect("visibility snapshot");
    let request = request_rx.recv_timeout(Duration::from_secs(1)).expect("request");

    assert_eq!(snapshot.server_id, "dlubal-rfem-mcp_server");
    assert!(request.contains("Authorization: Bearer control-token\r\n"));
    handle.join().expect("visibility server");
}
```

另加 400/401/503 到清晰 Tauri error 的参数化测试；错误文本只含状态/操作建议，不含 response token/body secrets。

- [ ] **Step 3: 运行聚焦 Rust tests 确认 API 尚不存在**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_tool_visibility_tests
cargo test --test mcp_server_runtime_tests
```

Expected: compile fails because visibility functions 仍无 token 参数，process map 仍只保存裸 `Child`。

- [ ] **Step 4: 增加 OS CSPRNG 依赖与非泄露 token type**

在 `Cargo.toml` 增加：

```toml
getrandom = "0.3"
```

在 `process_supervisor.rs` 增加：

```rust
const CONTROL_TOKEN_ENV: &str = "OPENDESIGN_MCP_CONTROL_TOKEN";

#[derive(Clone)]
pub(crate) struct ControlToken(String);

impl ControlToken {
    fn expose(&self) -> &str {
        &self.0
    }
}

impl std::fmt::Debug for ControlToken {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("ControlToken([REDACTED])")
    }
}

pub(crate) fn generate_control_token() -> Result<ControlToken> {
    let mut bytes = [0_u8; 32];
    getrandom::fill(&mut bytes)
        .map_err(|error| anyhow::anyhow!("failed to generate MCP control token: {error}"))?;
    Ok(ControlToken(
        bytes.iter().map(|byte| format!("{byte:02x}")).collect(),
    ))
}

struct TrackedMcpServer {
    child: Child,
    control_token: ControlToken,
}
```

`generate_control_token()` 和 `ControlToken` 仅 crate 内可见。任何 `Debug`、日志和 error 都不得调用 `expose()`。

- [ ] **Step 5: 在 spawn 内注入 token 并管理生命周期**

把 map 类型改成 `HashMap<String, TrackedMcpServer>`。只有确定要实际 spawn 时才生成 token：

```rust
let control_token = generate_control_token()?;
let mut child = Command::new(&spec.process.program)
    .args(&spec.process.args)
    .current_dir(&spec.process.cwd)
    .envs(&spec.process.env)
    .env(CONTROL_TOKEN_ENV, control_token.expose())
    .stdout(Stdio::piped())
    .stderr(Stdio::piped())
    .spawn()?;
```

insert：

```rust
children.insert(
    server_id.to_string(),
    TrackedMcpServer {
        child,
        control_token,
    },
);
```

提供：

```rust
pub(crate) async fn mcp_server_control_token(server_id: &str) -> Result<String> {
    mcp_server_children()
        .lock()
        .await
        .get(server_id)
        .map(|tracked| tracked.control_token.expose().to_string())
        .ok_or_else(|| anyhow::anyhow!("MCP server is not running"))
}

pub async fn mcp_server_has_control_token(server_id: &str) -> bool {
    mcp_server_children()
        .lock()
        .await
        .contains_key(server_id)
}
```

stop/remove/exit detection 通过 drop `TrackedMcpServer` 自动清 token。`rfem_runtime.rs` 的 launch spec test 必须继续断言它不自行携带 token：token 属于通用 Tauri supervisor spawn，而不是 provider adapter config。

- [ ] **Step 6: 扩展 raw HTTP helper 支持附加 headers**

保留原 `send_http_json()` 供 MCP readiness 使用，新增 wrapper target：

```rust
pub fn send_http_json(
    endpoint: &HttpEndpoint,
    method: &str,
    body: Option<&str>,
    session_id: Option<&str>,
) -> Result<HttpResponse> {
    send_http_json_with_headers(endpoint, method, body, session_id, &[])
}


pub fn send_http_json_with_headers(
    endpoint: &HttpEndpoint,
    method: &str,
    body: Option<&str>,
    session_id: Option<&str>,
    additional_headers: &[(&str, &str)],
) -> Result<HttpResponse> {
    if additional_headers.iter().any(|(name, value)| {
        name.contains('\r')
            || name.contains('\n')
            || value.contains('\r')
            || value.contains('\n')
    }) {
        return Err(anyhow!("invalid local HTTP header"));
    }

    let addr: SocketAddr = format!("{}:{}", endpoint.host, endpoint.port).parse()?;
    let timeout = Duration::from_secs(2);
    let mut stream = TcpStream::connect_timeout(&addr, timeout)?;
    stream.set_read_timeout(Some(timeout))?;
    stream.set_write_timeout(Some(timeout))?;

    let body = body.unwrap_or("");
    let session_header = session_id
        .map(|value| format!("Mcp-Session-Id: {value}\r\n"))
        .unwrap_or_default();
    let extra_headers = additional_headers
        .iter()
        .map(|(name, value)| format!("{name}: {value}\r\n"))
        .collect::<String>();
    let request = format!(
        "{method} {} HTTP/1.1\r\nHost: {}:{}\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-03-26\r\n{session_header}{extra_headers}Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
        endpoint.path,
        endpoint.host,
        endpoint.port,
        body.len(),
    );
    stream.write_all(request.as_bytes())?;

    let mut raw = Vec::new();
    stream.read_to_end(&mut raw)?;
    parse_http_response(&raw)
}
```

旧函数用空 slice 委托，MCP readiness 请求因此不带 control token。header names/values 在写入前拒绝 CR/LF；visibility token 是固定 hex，不能形成 header injection。

- [ ] **Step 7: 修改 visibility client 与 registry**

签名改为：

```rust
pub async fn list_visible_mcp_tools(
    endpoint: &str,
    control_token: &str,
) -> Result<McpVisibleToolsSnapshot>

pub async fn set_mcp_tool_visibility(
    endpoint: &str,
    control_token: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot>
```

构造 `let authorization = format!("Bearer {control_token}")`，GET 调用 `send_http_json_with_headers(&endpoint, "GET", None, None, &[("Authorization", authorization.as_str())])`；POST 调用相同函数并传入 `Some(&body)`。registry 的 list/set 先通过 `mcp_server_control_token(server_id).await?` 获取本次 token；不从 adapter、snapshot、`.mcp.json` 或 frontend 传入。

HTTP error mapping：

```rust
fn visibility_status_error(status: u16) -> anyhow::Error {
    match status {
        400 => anyhow!("RFEM MCP visibility request was rejected"),
        401 => anyhow!("RFEM MCP visibility authorization failed; restart the provider"),
        503 => anyhow!("RFEM MCP visibility control is unavailable; restart the provider"),
        _ => anyhow!("RFEM MCP visibility route returned HTTP {status}"),
    }
}
```

- [ ] **Step 8: 验证 snapshot/log/config 不含 token**

在内部 unit test 断言 `ControlToken` 的 `Debug` 恒为 `[REDACTED]`；integration tests 对现有 `McpServerSnapshot` 做 exact field serialization，并读取 lifecycle logs 断言没有 `OPENDESIGN_MCP_CONTROL_TOKEN` 字段/名称。实际 token getter 保持 crate-private，不为测试扩大公开面。运行：

```powershell
cargo test --test mcp_tool_visibility_tests
cargo test --test mcp_server_runtime_tests
cargo test --test rfem_runtime_tests
```

Expected: PASS；readiness 的 MCP initialize/tools/list 不带 Authorization，visibility custom route 带本次 token。

- [ ] **Step 9: 提交**

```powershell
git add apps/desktop-host/src-tauri/Cargo.toml apps/desktop-host/src-tauri/Cargo.lock apps/desktop-host/src-tauri/src/services/health_check.rs apps/desktop-host/src-tauri/src/services/mcp_tool_visibility.rs apps/desktop-host/src-tauri/src/services/process_supervisor.rs apps/desktop-host/src-tauri/src/services/mcp_server_runtime_registry.rs apps/desktop-host/src-tauri/tests/mcp_tool_visibility_tests.rs apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs apps/desktop-host/src-tauri/tests/rfem_runtime_tests.rs
git commit -m "feat: secure local mcp visibility control"
```

---

### Task 11: 用 Windows Job Object 回收 provider/worker 进程树并监控意外退出

**Files:**
- Modify: `apps/desktop-host/src-tauri/Cargo.toml`
- Modify: `apps/desktop-host/src-tauri/Cargo.lock`
- Create: `apps/desktop-host/src-tauri/src/services/process_tree.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/mod.rs`
- Modify: `apps/desktop-host/src-tauri/src/services/process_supervisor.rs`
- Modify: `apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs`

**Interfaces:**
- Produces: `ProcessTreeGuard::attach(pid)`
- Windows guarantee: `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
- Tracked state owns: `Child + ProcessTreeGuard + ControlToken`
- Explicit stop/unexpected provider exit: drop Job handle and remove token
- Non-Windows: no-op guard plus existing direct child kill/wait

- [ ] **Step 1: 写 Windows descendant cleanup integration fixtures**

在 `mcp_server_runtime_tests.rs` 增加 `#[cfg(windows)]` tests。fixture 启动隐藏 PowerShell parent；parent 用 `Start-Process -WindowStyle Hidden -PassThru` 启动长时间 child，把 child PID 写入 `tempdir`，然后等待。

显式 stop test 骨架：

```rust
#[cfg(windows)]
#[tokio::test]
async fn stopping_provider_kills_its_descendant_process() {
    let temp = tempfile::tempdir().expect("tempdir");
    let pid_file = temp.path().join("descendant.pid");
    let spec = powershell_process_tree_launch_spec(temp.path(), &pid_file, false);

    spawn_mcp_server("tree-stop", &spec, None)
        .await
        .expect("spawn provider tree");
    let descendant_pid = wait_for_pid_file(&pid_file).await;
    assert!(windows_process_is_running(descendant_pid));

    stop_mcp_server_process("tree-stop", None)
        .await
        .expect("stop provider tree");

    assert!(wait_until_process_exits(descendant_pid).await);
}
```

fixture helper 使用现有 launch spec 类型，不改 runtime adapter：

```rust
#[cfg(windows)]
fn powershell_process_tree_launch_spec(
    cwd: &Path,
    pid_file: &Path,
    exit_parent: bool,
) -> McpServerLaunchSpec {
    let parent_tail = if exit_parent {
        "exit 0".to_string()
    } else {
        "Wait-Process -Id $child.Id".to_string()
    };
    let script = format!(
        concat!(
            "$child = Start-Process ping.exe -ArgumentList '-t','127.0.0.1' ",
            "-WindowStyle Hidden -PassThru; ",
            "Set-Content -LiteralPath '{}' -Value $child.Id; {}"
        ),
        pid_file.display(),
        parent_tail,
    );
    McpServerLaunchSpec {
        preflight: None,
        process: McpServerProcessSpec {
            program: PathBuf::from("powershell.exe"),
            args: vec![
                "-NoProfile".to_string(),
                "-NonInteractive".to_string(),
                "-Command".to_string(),
                script,
            ],
            cwd: cwd.to_path_buf(),
            env: BTreeMap::new(),
        },
        endpoint: "http://127.0.0.1:9/mcp".to_string(),
    }
}

#[cfg(windows)]
fn windows_process_is_running(pid: u32) -> bool {
    let filter = format!("PID eq {pid}");
    std::process::Command::new("tasklist.exe")
        .args(["/FI", filter.as_str(), "/NH"])
        .output()
        .map(|output| String::from_utf8_lossy(&output.stdout).contains(&pid.to_string()))
        .unwrap_or(false)
}
```

`wait_for_pid_file`/`wait_until_process_exits` 使用 50ms Tokio polling 和 5s absolute deadline；timeout 后 test teardown 必须执行 `taskkill.exe /PID {pid} /T /F` 并 wait command completion。

意外 exit fixture 让 parent 写 PID 后立即退出；不调用 stop，等待 supervisor monitor 删除 tracked state，并断言 descendant 退出、`mcp_server_has_control_token(server_id)` 为 false。

- [ ] **Step 2: 运行 tests 确认当前只 kill 直接 child**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_server_runtime_tests stopping_provider_kills_its_descendant_process -- --exact
cargo test --test mcp_server_runtime_tests provider_exit_kills_descendants_and_clears_token -- --exact
```

Expected: fail；测试 teardown 必须自行 kill fixture descendant，避免在 RED 阶段留下进程。

- [ ] **Step 3: 增加 Windows API dependency**

在 `Cargo.toml` 增加：

```toml
[target.'cfg(windows)'.dependencies]
windows-sys = { version = "0.61", features = [
  "Win32_Foundation",
  "Win32_Security",
  "Win32_System_JobObjects",
  "Win32_System_Threading",
] }
```

- [ ] **Step 4: 实现 RAII Job Object adapter**

创建 `process_tree.rs`。Windows implementation：

```rust
#[cfg(windows)]
mod platform {
    use std::{
        io,
        mem::{size_of, zeroed},
        os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle, RawHandle},
        ptr::null,
    };

    use anyhow::{Context, Result};
    use windows_sys::Win32::{
        Foundation::HANDLE,
        System::{
            JobObjects::{
                AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation,
                SetInformationJobObject, JOBOBJECT_EXTENDED_LIMIT_INFORMATION,
                JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
            },
            Threading::{
                OpenProcess, PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_SET_QUOTA,
                PROCESS_TERMINATE,
            },
        },
    };

    pub struct ProcessTreeGuard {
        _job: OwnedHandle,
    }

    impl ProcessTreeGuard {
        pub fn attach(pid: u32) -> Result<Self> {
            unsafe {
                let job_handle = CreateJobObjectW(null(), null());
                if job_handle.is_null() {
                    return Err(io::Error::last_os_error()).context("create MCP job object");
                }
                let job = OwnedHandle::from_raw_handle(job_handle as RawHandle);
                let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = zeroed();
                limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
                let configured = SetInformationJobObject(
                    job.as_raw_handle() as HANDLE,
                    JobObjectExtendedLimitInformation,
                    &limits as *const _ as *const _,
                    size_of::<JOBOBJECT_EXTENDED_LIMIT_INFORMATION>() as u32,
                );
                if configured == 0 {
                    return Err(io::Error::last_os_error()).context("configure MCP job object");
                }

                let process_handle = OpenProcess(
                    PROCESS_SET_QUOTA | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION,
                    0,
                    pid,
                );
                if process_handle.is_null() {
                    return Err(io::Error::last_os_error()).context("open MCP provider process");
                }
                let process = OwnedHandle::from_raw_handle(process_handle as RawHandle);
                let assigned = AssignProcessToJobObject(
                    job.as_raw_handle() as HANDLE,
                    process.as_raw_handle() as HANDLE,
                );
                if assigned == 0 {
                    return Err(io::Error::last_os_error()).context("assign MCP provider to job");
                }
                Ok(Self { _job: job })
            }
        }
    }
}

#[cfg(not(windows))]
mod platform {
    use anyhow::Result;

    pub struct ProcessTreeGuard;

    impl ProcessTreeGuard {
        pub fn attach(_pid: u32) -> Result<Self> {
            Ok(Self)
        }
    }
}

pub use platform::ProcessTreeGuard;
```

实现后用 `cargo check` 校准 windows-sys 0.61.2 的 exact pointer casts/imports。`OwnedHandle` drop 是唯一 close path；不要手写第二次 `CloseHandle`。

- [ ] **Step 5: 将 guard 放入 tracked state，并在 readiness 前 attach**

```rust
struct TrackedMcpServer {
    child: Child,
    process_tree: ProcessTreeGuard,
    control_token: ControlToken,
}
```

spawn 后立即取得 `child.id()` 并 `ProcessTreeGuard::attach(pid)`，成功后才能插入 map/返回给 registry readiness。attach 失败时必须 direct kill + wait child，丢 token，返回启动错误；不得继续 readiness。

- [ ] **Step 6: 增加意外退出 monitor**

insert 后 spawn 一个 Tokio monitor，每 100ms 短暂锁 map 并 `try_wait()`：

```rust
fn spawn_mcp_exit_monitor(server_id: String, app_handle: Option<tauri::AppHandle>) {
    task::spawn(async move {
        loop {
            tokio::time::sleep(Duration::from_millis(100)).await;
            let exited = {
                let mut children = mcp_server_children().lock().await;
                let finished = children
                    .get_mut(&server_id)
                    .is_some_and(|tracked| !child_is_still_running(&mut tracked.child));
                if finished {
                    children.remove(&server_id)
                } else {
                    None
                }
            };
            if exited.is_some() {
                append_and_emit_mcp_server_log(
                    app_handle.as_ref(),
                    &server_id,
                    "lifecycle",
                    "MCP server process exited; process tree released",
                );
                return;
            }
            if !mcp_server_children().lock().await.contains_key(&server_id) {
                return;
            }
        }
    });
}
```

实际 Rust 类型上 `HashMap::remove()` 返回 `Option<TrackedMcpServer>`；先把 option 移出 mutex scope，再 drop，使 Job close/descendant kill 不在全局 map lock 内发生。显式 stop 同样先 remove，再 kill/wait direct child，最后 drop guard；若 direct child 已退出也要 drop guard。

- [ ] **Step 7: 运行 Windows process-tree tests 和现有 lifecycle tests**

Run:

```powershell
cargo test --test mcp_server_runtime_tests
cargo test --test mcp_server_logs_tests
cargo test --test rfem_runtime_tests
cargo check
```

Expected: PASS；显式 stop/意外 exit 后 descendants 退出且 token 清除。若 integration binary 被本机策略阻止启动，证据文档必须记录 compile result、exact launch error 和未验证行为，不得用 `cargo check` 替代通过结论。

- [ ] **Step 8: 提交**

```powershell
git add apps/desktop-host/src-tauri/Cargo.toml apps/desktop-host/src-tauri/Cargo.lock apps/desktop-host/src-tauri/src/services/process_tree.rs apps/desktop-host/src-tauri/src/services/mod.rs apps/desktop-host/src-tauri/src/services/process_supervisor.rs apps/desktop-host/src-tauri/tests/mcp_server_runtime_tests.rs
git commit -m "feat: reap local mcp provider process trees"
```

---

### Task 12: 固化 Agent Server 标准 MCP config、ToolError passthrough 与 annotations HITL 回归

**Files:**
- Modify: `apps/agent-server/tests/agent/test_mcp.py`
- Modify: `apps/agent-server/tests/agent/test_runtime_mcp_config.py`
- Modify: `apps/agent-server/tests/agent/test_runtime_mcp_middleware.py`
- Do not modify: `apps/agent-server/app/**` unless a separately approved compatibility gap is proven

**Interfaces:**
- Preserves: `.mcp.json` only `type` + loopback `url`
- Preserves: loader rejects auth/headers/command/env/tool filters
- Preserves: runtime discovery from current `tools/list`
- Preserves: destructive annotations → approve/reject HITL
- Preserves: MCP tool error as normal error `ToolMessage`, without RFEM-specific string parsing

- [ ] **Step 1: 扩展 config rejection matrix**

在 `test_runtime_mcp_config.py` 的 unsupported entries 参数化表明确加入：

```python
(
    "headers",
    {
        "type": "http",
        "url": "http://127.0.0.1:8765/mcp",
        "headers": {"Authorization": "Bearer desktop-only"},
    },
),
(
    "auth",
    {
        "type": "http",
        "url": "http://127.0.0.1:8765/mcp",
        "auth": "desktop-only",
    },
),
(
    "command",
    {
        "command": "python",
        "args": ["-m", "dlubal_rfem_mcp.worker"],
    },
),
```

`test_mcp.py` 继续 exact equality 断言 `.mcp.example.json` 只有：

```json
{
  "mcpServers": {
    "dlubal_rfem": {
      "type": "http",
      "url": "http://127.0.0.1:8765/mcp"
    }
  }
}
```

- [ ] **Step 2: 写 destructive annotation discovery/HITL test**

在 `test_runtime_mcp_middleware.py` 定义 fixture tool：

```python
@tool
def run_rfem_script(code: str) -> str:
    """Dynamic RFEM MCP tool fixture."""
    return code


run_rfem_script.metadata = {
    "annotations": {
        "title": "Run RFEM script",
        "readOnlyHint": False,
        "destructiveHint": True,
        "idempotentHint": False,
        "openWorldHint": True,
    }
}
```

测试 discovery 后：

```python
entry = registry.tools_by_name["run_rfem_script"]
assert entry.policy == McpReviewPolicy(
    should_interrupt=True,
    allowed_decisions=("approve", "reject"),
)
```

并用 capture `interrupt_fn` 调用 `awrap_tool_call`，断言 payload 只允许 approve/reject，reject 仍返回 `ToolMessage(status="error")`。

- [ ] **Step 3: 写 MCP error ToolMessage passthrough test**

```python
@pytest.mark.asyncio
async def test_runtime_mcp_error_tool_message_is_not_rfem_string_parsed() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [run_rfem_script]},
        ),
        interrupt_fn=lambda payload: {"decisions": [{"type": "approve"}]},
    )
    runtime = runtime_with_run_id("run-tool-error")
    await middleware.get_registry_for_runtime(runtime)
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "run_rfem_script",
            "args": {"code": "print(1)"},
            "id": "call-error",
            "type": "tool_call",
        },
    )
    expected = ToolMessage(
        content="RFEM is unavailable; check that RFEM 6 is running.",
        tool_call_id="call-error",
        name="run_rfem_script",
        status="error",
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        assert updated.tool is run_rfem_script
        return expected

    result = await middleware.awrap_tool_call(request, handler)

    assert result is expected
    assert result.status == "error"
```

该测试固定 middleware 不把 MCP error 当成功文本，也不引入 `RuntimeError:`/`CRITICAL:` RFEM parser；真实 MCP→LangChain adapter 转换由其官方依赖负责。

- [ ] **Step 4: 运行 Agent Server 聚焦测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_config.py tests/agent/test_runtime_mcp_middleware.py -q
```

Expected: PASS；没有 Agent Server production diff。

- [ ] **Step 5: 检查 production boundary 未漂移**

Run:

```powershell
cd D:\AI\Opendesign
git diff -- apps/agent-server/app apps/agent-server/.mcp.example.json
```

Expected: empty diff。若非空，停止并说明为何官方 adapter 路径不足；不要在本任务顺手加入 RFEM-specific runtime。

- [ ] **Step 6: 提交**

```powershell
git add apps/agent-server/tests/agent/test_mcp.py apps/agent-server/tests/agent/test_runtime_mcp_config.py apps/agent-server/tests/agent/test_runtime_mcp_middleware.py
git commit -m "test: lock rfem mcp runtime boundaries"
```

---

### Task 13: 同步事实源、记录证据并执行分层验收

**Files:**
- Modify: `apps/mcp-providers/dlubal-rfem/README.md`
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify: `docs/architecture/mcp-providers-architecture.md`
- Modify: `docs/architecture/desktop-host-tauri-architecture.md`
- Modify: `docs/architecture/agent-server-architecture.md`
- Modify: `docs/current-architecture.md`
- Modify: `docs/DEVELOPMENT_TESTING.md`
- Modify: `apps/mcp-providers/CONTEXT.md` or the exact RFEM provider context routed by `CONTEXT-MAP.md`
- Modify: `apps/desktop-host/CONTEXT.md`
- Modify: `apps/agent-server/CONTEXT.md`
- Modify: `docs/superpowers/evidence/dlubal-rfem-mcp-e2e-template.md`
- Create: `docs/superpowers/evidence/rfem-mcp-hardening-implementation-evidence.md`
- Update generated: `graphify-out/**` via `graphify update .` only after code/docs are final

**Interfaces:**
- Documents implemented: worker lifecycle、bounded output、ToolError/ToolResult、health、visibility token、Job Object
- Documents unchanged: official MCP config、runtime discovery、annotations HITL、Tauri/Agent/provider ownership
- Documents blocked: real RFEM E2E until actually executed

- [ ] **Step 1: 先写文档契约检查清单**

在 evidence 文件建立：

```markdown
# RFEM MCP Hardening Implementation Evidence

## Scope

- Provider one-shot worker: pending verification
- Tauri control token: pending verification
- Windows process-tree cleanup: pending verification
- Agent Server boundary regression: pending verification
- Real RFEM 6 E2E: blocked until local RFEM/API credentials are available

## Safety wording

- The AST component is a validator/guardrail, not a complete sandbox.
- Timeout confirms the local worker exited; it does not claim RFEM transaction rollback or calculation cancellation.
- The first release does not impose worker CPU or memory quotas.

## Commands and results

Record command, exit code, passed count, warnings, timestamp, and blocker text after each command is actually run.
```

不要预写 passed 数量；只在命令真实运行后替换 pending。

- [ ] **Step 2: 更新 provider 与架构事实源**

文档必须明确：

- `run_rfem_script` 的用户代码只在一次性 private worker 内运行。
- `RfemScriptRunner` 是 provider 深模块，IPC 不属于 MCP contract。
- stdout 262,144 bytes、stderr 65,536 bytes、120s deadline 和单 worker busy 语义。
- AST validator 不是安全 sandbox；worker 也不是完整 OS sandbox。
- success 是 text + structured content，failure 是 MCP error。
- orientation unknown fail-closed；fresh connection 和 best-effort close 对齐 Dlubal 官方行为。
- Tauri 只管理 provider 外层 process tree/control token；不管理 worker PID/schema。
- Agent Server 不读 token/process metadata，`.mcp.json` 不变，HITL 仍来自 annotations。
- health 与 readiness 是不同概念。

架构文档分别标注“已完成”“未完成/blocked”，不把真实 RFEM E2E 写成完成。

- [ ] **Step 3: 更新 E2E template**

模板至少保留以下人工步骤与证据字段：

1. RFEM 未运行时 provider 可启动，health/inspect 可调用。
2. RFEM 运行并配置后 health=`connected`。
3. inspect 返回当前安装 `dlubal.api` 的真实字段/enum/method。
4. read-only script 经 worker 完成并返回 orientation/structured content。
5. worker 完成后 connection 关闭、无残留 worker。
6. provider stop/意外退出后无 descendants。
7. destructive script 的 HITL approve/reject 仍走官方 interrupt/resume。

每项记录 `Not run | Passed | Failed | Blocked`，附命令/截图或 PID/process observation；无证据时保持 `Not run/Blocked`。

- [ ] **Step 4: 运行 provider 全套测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\mcp-providers\dlubal-rfem
uv run --extra test python -m pytest -q
```

Expected: all PASS；记录 passed count 和 warnings。任何 deprecation warning、flaky timeout 或 unreaped PID 都先修复，不进入下一层。

- [ ] **Step 5: 运行 Tauri 分层和全套验证**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host\src-tauri
cargo test --test mcp_tool_visibility_tests
cargo test --test mcp_server_runtime_tests
cargo test --test rfem_runtime_tests
cargo test
cargo check
```

Expected: all PASS。Windows process-tree integration 必须真实运行才可标记 completed；仅 compile 不足。

- [ ] **Step 6: 运行 Agent Server 与 Desktop Host 回归**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest tests/agent/test_mcp.py tests/agent/test_runtime_mcp_middleware.py -q
uv run python -m pytest -q

cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

Expected: all PASS；native tools、其他 MCP provider 和 frontend snapshots 不受影响。

- [ ] **Step 7: 运行主线 smoke 与 graph update**

Run:

```powershell
cd D:\AI\Opendesign
.\scripts\smoke-mainline-local.ps1
graphify update .
```

Expected: smoke PASS；Graphify 更新成功。检查 `git diff -- graphify-out`，只保留本次代码/文档自然产生的图谱更新，不把旧缓存噪声误归入功能提交。

- [ ] **Step 8: 做安全与边界 grep**

Run:

```powershell
cd D:\AI\Opendesign
rg -n "sys\.stdout\s*=|StringIO\(|threading\.Thread.*daemon=True|bool\(payload\.get\(\"enabled\"\)\)" apps/mcp-providers/dlubal-rfem
rg -n "OPENDESIGN_MCP_CONTROL_TOKEN" apps/agent-server apps/desktop-host/src --glob "!src-tauri/**"
rg -n "worker|controlToken|headers|Authorization" apps/agent-server/.mcp.example.json apps/agent-server/app
```

Expected: first command不命中 provider 主进程执行旧路径；后两条不命中 Agent Server/frontend token/config path。worker 内的 `redirect_stdout` 是允许命中项，但不得出现父进程全局替换。

- [ ] **Step 9: 更新 evidence 为真实结果并 review 文档用词**

逐项记录 exit code、passed count、warnings、平台和 blocker。全文检查不得出现以下无证据声明：

- “安全 sandbox”
- “RFEM 操作已回滚”
- “timeout 取消了 RFEM calculation”
- “真实 RFEM E2E 已完成”（除非本次确实完成）
- “Agent Server 管理 MCP process/token”

- [ ] **Step 10: 提交文档/evidence，并隔离既有 graph dirty baseline**

```powershell
git add -- apps/mcp-providers/dlubal-rfem/README.md docs/architecture/windows-desktop-agent-core-loop.md docs/architecture/mcp-providers-architecture.md docs/architecture/desktop-host-tauri-architecture.md docs/architecture/agent-server-architecture.md docs/current-architecture.md docs/DEVELOPMENT_TESTING.md apps/mcp-providers/CONTEXT.md apps/desktop-host/CONTEXT.md apps/agent-server/CONTEXT.md docs/superpowers/evidence/dlubal-rfem-mcp-e2e-template.md docs/superpowers/evidence/rfem-mcp-hardening-implementation-evidence.md
git commit -m "docs: record rfem mcp hardening architecture"
git status --short graphify-out
```

三个 context paths 当前均存在，不创建重复 `CONTEXT.md`。`graphify update .` 必须执行，但当前工作树在本计划开始前已有 `graphify-out/.vocab.txt` 与 `graphify-out/memory/` 变更，因此本任务不自动 stage `graphify-out`；在独立 review 能区分 baseline 与本次增量后再单独提交，禁止 reset 或误收用户/既有图谱修改。

---

## 最终验收矩阵

| 边界 | 必须成立 | 证据 |
| --- | --- | --- |
| Provider execution | 主进程不执行用户 code；一次调用一个 worker | runner/worker tests + process observation |
| Timeout | 返回前 terminate/kill/wait 已确认 | timeout/reap tests |
| Output | user stdout ≤262,144 bytes，stderr ≤65,536 bytes | bounded collector tests |
| RFEM semantics | fresh connection、pre-code retry、orientation fail-closed、close warning | worker/session tests |
| MCP contract | 三工具、official annotations、text+structured success、MCP error failure | FastMCP Client tests |
| Health | unconfigured/installed/running/API/execution/visibility 可区分 | health matrix tests |
| Visibility | 32-byte token、Bearer、StrictBool、401/503/400 | ASGI + Rust HTTP tests |
| Process lifecycle | stop 和意外 exit 都回收 descendants | Windows Job integration tests |
| Agent Server | config/discovery/HITL 不增加 RFEM 专用路径 | Agent regression tests + empty production diff |
| Introspection | 无 deprecated label、version cache、stable/bounded output | strict warning tests |
| Documentation | 实现/预留/blocked 和真实命令证据分开 | docs/evidence review |

## 明确不做

- 不增加通用 provider runtime framework、connector registry、多产品 Dlubal aggregation 或通用 IPC protocol。
- 不增加 wheel/hatchling/console script；Tauri 继续 `python -m dlubal_rfem_mcp`。
- 不增加自定义 MCP auth scheme；Bearer 只保护 private custom route，不改变 `/mcp` contract。
- 不增加 Agent Server 的 RFEM worker/control-token/domain-error parser。
- 不增加 provider 自启动 RFEM、RFEM transaction rollback、calculation cancellation、worker CPU/memory quota。
- 不把 validator、worker 或 Job Object 描述为完整恶意代码 sandbox。
