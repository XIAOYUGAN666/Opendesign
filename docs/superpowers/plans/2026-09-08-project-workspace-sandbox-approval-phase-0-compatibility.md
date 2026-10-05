# Project Workspace Sandbox Approval Phase 0 Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不开始 Project、Workspace、E2B production wiring 或新审批策略实现的前提下，用可重复测试证明 Spec 第 25 节的十个官方兼容性门槛，并形成允许或阻止 Phase 1–6 的明确 go/no-go 结论。

**Architecture:** Phase 0 只建立兼容性证据：Agent Server 精确锁定候选依赖；test-only LangGraph Agent Server fixture 验证 async graph factory、public Thread/Store contract 与 custom `http.app`；mock contract tests 验证官方 `AsyncE2BSandbox` adapter；opt-in live tests 验证真实 E2B lifecycle、文件传输和网络姿态；独立 Next.js test fixture 通过当前 `@assistant-ui/react-langchain` runtime 验证单项与并行 interrupt resume。生产 graph、现有审批 middleware、Desktop Thread composition 和未来 api-server 均保持不变。全部必需门槛通过后才接受四份长期 ADR；任一必需门槛失败或未验证，Phase 0 均不完成，Phase 1–6 均不进入生产实现。不受该失败影响的 Phase 0 诊断可以继续；不得编写私有 API、自研 sandbox 或本机执行兜底。

**Tech Stack:** Python 3.12.10、uv、Deep Agents 0.6.12、LangChain 1.4.0、LangGraph 1.2.11、LangGraph CLI 0.4.31、LangGraph SDK 0.4.4、`langchain-e2b` 0.0.6、E2B SDK 2.46.4、pytest、Starlette test-only ASGI app、Next.js 16、React 19、assistant-ui、Playwright、PowerShell。

**Spec:** [`../specs/2026-09-07-project-workspace-sandbox-approval-design.md`](../specs/2026-09-07-project-workspace-sandbox-approval-design.md)

## Global Constraints

- 本计划只执行 Spec 的 Phase 0。不得创建 `apps/backend/api-server`，不得把 E2B 接入生产 graph，不得重写现有审批代码，不得安装 Approval Card，不得实现 Project/Workspace UI。
- 实施开始时重新读取仓库根、`apps/backend/agent-server`、`apps/desktop` 与 `apps/desktop/src` 的适用 `AGENTS.md`；当前 source、configuration 与新近测试高于本计划。
- 开始每个任务前执行 `git status --short` 与 `git diff --cached --name-only`。现有 tracked/untracked change 均属于用户；不得覆盖、暂存或提交任何无关用户文件；本计划和源 Spec 也不得未经提交授权加入 commit。
- 所有手工文件修改使用 `apply_patch`。`uv.lock` 只由 uv 生成；Prettier 等机械格式化只作用于本任务明确列出的文件，并逐项审查 diff。
- Agent Server 依赖按本计划列出的兼容组精确锁定；不得使用 floating `latest`、pre-release、yanked release、override 或顺手升级无关 model/MCP/Neo4j package。
- Agent Server、Desktop 与未来 api-server 仍是独立 deployable unit。Phase 0 fixture 不得成为跨项目 import 或共享 runtime state 的先例。
- 只使用公开接口：`langgraph_sdk.runtime.ServerRuntime`、`ServerRuntime.store`、`langgraph_sdk` Thread/Store client、`langchain_e2b.AsyncE2BSandbox`、`e2b.AsyncSandbox`、LangGraph interrupt/Command 和 assistant-ui LangChain hooks。禁止 import `langgraph_api` 或读取其数据库。
- Test-only custom route 固定使用 `/application/compatibility/*`；不得覆盖 `/threads`、`/runs`、`/assistants`、`/store`、`/ok` 或其他 Agent Server 默认路由。
- E2B live tests 必须显式 opt-in、使用调用环境已有的 `E2B_API_KEY`、只上传固定无敏感 fixture、在 `finally` 中 kill 自己创建的 sandbox，并明确提示 hosted compute 可能计费。任何 test、日志或错误不得打印 key。
- v1 仍使用创建时 offline/online 与 generation rotation。官方 update_network 已存在；只在独立 opt-in 探针中验证，不接入生产，不把接口存在/可安装当作隔离证据。
- assistant-ui 兼容性测试使用独立 Next.js fixture，不修改 `MyAssistant.tsx`，不创建第二个生产 runtime，不改变现有 Thread/Composer。
- 每项行为优先写失败测试，再补最小 test fixture 或 dependency change，再运行 focused test。兼容性 spike 的目标是证明上游能力，不是提前实现产品逻辑。
- 任一 go/no-go assertion 失败时立即停止依赖它的后续任务，保留失败输出，更新对应 ADR 为 `Proposed — blocked` 或修订 Spec；不得为了变绿而降低安全不变量。
- 下文 commit checkpoint 仅在实施会话已获得提交授权时执行；否则跳过 commit 命令，但不得跳过测试、diff 审查或任务边界。

## Official Contracts Used by This Plan

- [LangGraph runtime graph factory and `ServerRuntime`](https://docs.langchain.com/langsmith/graph-rebuild)
- [LangGraph Agent Server custom routes](https://docs.langchain.com/langsmith/custom-routes)
- [LangGraph global custom middleware](https://docs.langchain.com/langsmith/custom-middleware)
- [E2B network updates and filtering limitations](https://docs.e2b.dev/network/internet-access)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangChain middleware execution order](https://docs.langchain.com/oss/python/langchain/middleware/custom)
- [LangChain human-in-the-loop middleware](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
- [Deep Agents sandboxes and the two file planes](https://docs.langchain.com/oss/python/deepagents/sandboxes)
- [E2B Deep Agents integration](https://docs.e2b.dev/agents/deep-agents)
- [E2B Python SDK](https://docs.e2b.dev/sdk-reference/python-sdk/v2.5.0/sandbox_async)
- [assistant-ui LangChain runtime interrupts](https://www.assistant-ui.com/docs/runtimes/langchain#interrupts)
- [assistant-ui Approval Card](https://www.assistant-ui.com/elements/approval-card)

`ServerRuntime` graph factory 会在 `threads.create_run` 之外的 read、update 和 schema/introspection context 被调用；只有 `runtime.execution_runtime` 非空时才允许准备昂贵或有副作用的资源。assistant-ui 单项中断使用 `useLangChainRespond`，同一 checkpoint 的并行中断必须一次使用 `useLangChainRespondAll`。Approval Card 不参与本计划，因为它是无状态 presentation，不是 interrupt、grant 或 approval 的事实源。

## Phase 0 Output Map

```text
apps/backend/agent-server/
├── pyproject.toml                                      # 修改：精确依赖组与 live marker
├── uv.lock                                             # 修改：唯一 resolver 结果
└── tests/
    ├── agent/
    │   ├── test_dependency_baseline.py                 # 修改：候选版本合同
    │   ├── test_admission_transition_contract.py      # 新增：并发准入最小模型
    │   ├── test_official_api_compatibility.py          # 新增：公开 import/signature
    │   ├── test_e2b_backend_contract.py               # 新增：async adapter contract
    │   └── test_official_approval_compatibility.py     # 新增：middleware/HITL/checkpoint
    ├── fixtures/
    │   ├── phase0.langgraph.json                       # 新增：独立 Agent Server fixture
    │   ├── phase0_contract_agent.py                    # 新增：双参数 async graph factory
    │   ├── phase0_http_app.py                          # 新增：public Store client route
    │   ├── phase0_interrupt_agent.py                   # 新增：单项/并行 interrupt graph
    │   ├── phase0_security.py                         # 新增：官方 ASGI middleware seam
    │   └── phase0_grant_agent.py                      # 新增：checkpoint barrier fixture
    ├── integration/
    │   ├── conftest.py                                # 修改/新增：仅声明 opt-in 使用的隔离 fixture
    │   ├── test_agent_server_persistence.py            # 修改：复用安全 process harness
    │   ├── test_phase0_security.py                    # 新增：default/custom API negative tests
    │   ├── test_phase0_grant_restart.py               # 新增：真实 server grant restart
    │   └── test_phase0_server_contracts.py             # 新增：factory/metadata/store/http.app
    ├── live/
    │   └── test_e2b_sandbox.py                         # 新增：显式 opt-in
    └── support/
        ├── __init__.py                                 # 新增
        ├── agent_server_process.py                     # 新增：test-owned process tree
        └── run_compatibility_browser.py                # 新增：临时 server + Playwright owner

apps/desktop/
├── package.json                                        # 修改：兼容性测试命令
├── playwright.compatibility.config.ts                  # 新增：独立 ports/fixtures
└── tests/
    ├── e2e/compatibility/
    │   └── langchain-interrupts.spec.ts                # 新增：真实 runtime resume
    └── fixtures/phase0-interrupt-ui/
        ├── app/layout.tsx                              # 新增：fixture-only root
        ├── app/page.tsx                                # 新增：官方 interrupt hooks
        ├── next-env.d.ts                               # 新增：Next fixture types
        ├── next.config.ts                              # 新增：独立 Next fixture
        └── tsconfig.json                               # 新增：fixture compiler config

docs/
├── architecture/
│   ├── adr/
│   │   ├── README.md                                   # 修改：登记 0003–0006
│   │   ├── 0003-project-workspace-api-ownership.md     # 新增
│   │   ├── 0004-use-project-scoped-e2b-sandboxes.md    # 新增
│   │   ├── 0005-use-workspace-snapshots-and-changesets.md # 新增
│   │   └── 0006-use-an-application-global-permission-profile.md # 新增
│   ├── target-architecture.md                          # 修改：E2B-only 目标边界
│   └── target-api-server.md                            # 修改：Project/Workspace owner
├── development/testing.md                              # 修改：兼容与 live 命令
└── status.md                                           # 修改：只记录 Phase 0 证据，能力仍未实现
```

本计划不新增 `apps/backend/api-server/**`、`apps/desktop/src/components/chat/**`、`apps/desktop/src-tauri/**` 或 `app/project_runtime/**`。这些路径分别属于后续 Phase 1–6 的实施计划。

## Gate-to-Task Matrix

| Spec §25 gate | Evidence owner | Task |
| --- | --- | --- |
| 1. lock/import/signature/regression | Agent Server dependency tests + full pytest | 1 |
| 2. graph factory access context/thread id | isolated Agent Server integration | 3 |
| 3. http.app / protected Store / admission single writer | authenticated real-server tests + race model | 3, 3A, 3B |
| 4. public Thread metadata | isolated Agent Server integration | 3 |
| 5. async E2B transfer/error/cancel/timeout | mock contract + live smoke | 4, 5 |
| 6. E2B lifecycle/id recovery/pause | live E2B | 5 |
| 7. offline/online/generation/kill | live E2B | 5 |
| 8. account timeout/pause/concurrency limits | operator preflight + live output | 5 |
| 9. middleware/HITL/checkpoint grant | deterministic Agent Server tests | 6 |
| 10. assistant-ui single/parallel resume | isolated Next + Agent Server E2E | 7 |

Tasks 1 → 2 → 3 form the Agent Server contract spine. Tasks 3A/3B are mandatory extensions of Task 3. Task 4 depends on Task 1. Task 5 depends on Task 4 and external E2B access. Task 6 depends on Task 1. Task 7 depends on Tasks 3 and 6. Task 8 requires all ten gates green; Task 9 is the final audit.

---

### Task 1: Lock the Official Agent Stack and Public API Surface

**Files:**

- Modify: `apps/backend/agent-server/tests/agent/test_dependency_baseline.py`
- Create: `apps/backend/agent-server/tests/agent/test_official_api_compatibility.py`
- Modify: `apps/backend/agent-server/pyproject.toml`
- Modify: `apps/backend/agent-server/uv.lock`

**Interfaces:**

- Produces the exact direct dependency group from Spec §2.7.
- Proves public imports and signatures for `create_deep_agent`, `CompositeBackend`, `AsyncE2BSandbox`, `AsyncSandbox`, `HumanInTheLoopMiddleware`, `ServerRuntime` and LangGraph SDK clients.
- Does not change `app/agent/**`, `langgraph.json` or runtime behavior.
- The full existing Agent Server suite is a mandatory regression gate, not optional cleanup.

- [ ] **Step 1: Change the dependency baseline test first and observe the expected failure.**

Replace the security-critical assertions with an exact mapping while retaining the current provider-boundary exclusions:

```python
EXPECTED_AGENT_STACK = {
    "deepagents": "deepagents==0.6.12",
    "langchain": "langchain==1.4.0",
    "langchain-core": "langchain-core==1.6.2",
    "langgraph": "langgraph==1.2.11",
    "langgraph-cli": "langgraph-cli[inmem]==0.4.31",
    "langgraph-sdk": "langgraph-sdk==0.4.4",
    "langchain-e2b": "langchain-e2b==0.0.6",
    "e2b": "e2b==2.46.4",
    "langchain-mcp-adapters": "langchain-mcp-adapters==0.3.2",
    "langsmith": "langsmith==0.12.2",
}


def test_agent_server_security_critical_stack_is_exactly_pinned() -> None:
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    dependencies = set(data["project"]["dependencies"])
    assert set(EXPECTED_AGENT_STACK.values()) <= dependencies
```

Run from `apps/backend/agent-server`:

```powershell
uv run pytest tests/agent/test_dependency_baseline.py -q
```

Expected: FAIL showing the old 0.6.10/0.4.30/0.4.2 range-based baseline and missing E2B packages.

- [ ] **Step 2: Add failing public API/signature tests.**

Create `test_official_api_compatibility.py` with structural assertions rather than private source inspection:

```python
from __future__ import annotations

import inspect

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from e2b import AsyncSandbox
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_e2b import AsyncE2BSandbox
from langgraph_sdk import get_client, get_sync_client
from langgraph_sdk.runtime import ServerRuntime


def test_deep_agent_accepts_official_backend_and_middleware_extensions() -> None:
    parameters = inspect.signature(create_deep_agent).parameters
    assert "backend" in parameters
    assert "middleware" in parameters
    assert "skills" in parameters
    assert "memory" in parameters
    assert "subagents" in parameters
    assert CompositeBackend and StateBackend and StoreBackend


def test_async_e2b_surface_is_available_without_private_imports() -> None:
    assert inspect.iscoroutinefunction(AsyncE2BSandbox.aexecute)
    assert inspect.iscoroutinefunction(AsyncE2BSandbox.aupload_files)
    assert inspect.iscoroutinefunction(AsyncE2BSandbox.adownload_files)
    create_parameters = inspect.signature(AsyncSandbox.create).parameters
    assert "allow_internet_access" in create_parameters
    assert all(callable(getattr(AsyncSandbox, name)) for name in
               ("create", "connect", "is_running", "kill", "update_network"))
    # Public class/instance wrappers need not pass iscoroutinefunction.
    # Construct, inspect, then close without awaiting: no network request.
    pending = AsyncSandbox.connect(
        "phase0-no-network", api_key="fixture-not-a-real-key"
    )
    try:
        assert inspect.isawaitable(pending)
    finally:
        pending.close()


def test_server_runtime_and_public_sdk_are_importable() -> None:
    assert ServerRuntime is not None
    assert callable(get_client)
    assert callable(get_sync_client)
    assert "interrupt_on" in inspect.signature(HumanInTheLoopMiddleware).parameters
```

Run:

```powershell
uv run pytest tests/agent/test_official_api_compatibility.py -q
```

Expected: collection FAIL because `langchain_e2b` and `e2b` are not yet direct dependencies.

- [ ] **Step 3: Apply the exact candidate dependency group and regenerate one lock.**

In `pyproject.toml`, replace only the listed agent-stack entries and add direct `langgraph`, `langchain-e2b`, and `e2b` dependencies. Keep model providers, Neo4j and unrelated packages unchanged. Add `starlette` to the development dependency group because the compatibility `http.app` fixture imports it directly:

```toml
dependencies = [
  "deepagents==0.6.12",
  "langchain==1.4.0",
  "langchain-core==1.6.2",
  "langgraph==1.2.11",
  "langgraph-cli[inmem]==0.4.31",
  "langgraph-sdk==0.4.4",
  "langchain-e2b==0.0.6",
  "e2b==2.46.4",
  "langchain-mcp-adapters==0.3.2",
  "langsmith==0.12.2",
]

[dependency-groups]
dev = [
  "fastmcp>=3.4.3,<4",
  "starlette==1.3.1",
]
```

The snippet shows only entries owned by this task; preserve every unrelated current dependency in its existing group. Then run:

```powershell
uv lock
uv lock --check
```

Expected: resolver succeeds once, `uv.lock` contains the exact direct versions, and the resolved `langgraph-api` is 0.13.4 without any application import of it.

- [ ] **Step 4: Run focused dependency and import contracts.**

```powershell
uv sync --locked
uv run pytest tests/agent/test_dependency_baseline.py tests/agent/test_official_api_compatibility.py -q
```

Expected: PASS with no import skip and no version range replacing an exact pin.

- [ ] **Step 5: Run the complete existing Agent Server regression suite before adding fixtures.**

```powershell
uv run pytest -q
```

先在升级前记录同一完整 suite 的 baseline，升级后要求无新增失败；不得将既有失败改写为通过。Expected: all non-live current tests PASS; tests already marked for unavailable external systems may SKIP for their documented reason. If any existing Deep Agents, skills, memories, todos, subagent, MCP, model, checkpoint or approval test fails, stop here. Do not edit production behavior until the failure is classified and this plan is revised with exact compatibility work.

- [ ] **Step 6: Audit dependency scope and optional commit checkpoint.**

```powershell
git diff -- apps/backend/agent-server/pyproject.toml apps/backend/agent-server/uv.lock apps/backend/agent-server/tests/agent/test_dependency_baseline.py apps/backend/agent-server/tests/agent/test_official_api_compatibility.py
git diff --check -- apps/backend/agent-server
```

Expected: no unplanned direct dependency and no private `langgraph_api` import.

If commit authorization exists:

```powershell
git add -- apps/backend/agent-server/pyproject.toml apps/backend/agent-server/uv.lock apps/backend/agent-server/tests/agent/test_dependency_baseline.py apps/backend/agent-server/tests/agent/test_official_api_compatibility.py
git commit -m "chore(agent-server): lock phase zero compatibility stack"
```

---

### Task 2: Extract a Reusable Test-Owned Agent Server Process Harness

**Files:**

- Create: `apps/backend/agent-server/tests/support/__init__.py`
- Create: `apps/backend/agent-server/tests/support/agent_server_process.py`
- Modify: `apps/backend/agent-server/tests/integration/test_agent_server_persistence.py`
- Modify: `apps/backend/agent-server/tests/integration/conftest.py` if present, otherwise Create; Task 3 supplies non-autouse fixture definitions.

**Interfaces:**

- Produces `stage_fixture_application(destination, fixture_names, config_name)`.
- Produces context manager `running_agent_server(application_dir, project_root, config_name="langgraph.json", extra_env=None)`.
- Returns `TestAgentServer { process, port, url, output_path, internal_token, ui_token, control_token }` and preserves the existing Windows PID/command-line ownership checks, graceful stop, bounded diagnostic output and port-close assertion.
- Consumed by current persistence integration tests and Task 3; production Tauri lifecycle does not import this module.

- [ ] **Step 1: Establish the pre-refactor characterization result.**

Run:

```powershell
uv run pytest tests/integration/test_agent_server_persistence.py -q
```

Expected: both current persistence/process ownership tests PASS before moving code.

- [ ] **Step 2: Add a failing harness contract test through the existing integration module.**

First change `test_agent_server_persistence.py` to import the new public test helper:

```python
from tests.support.agent_server_process import (
    running_agent_server,
    stage_fixture_application,
)
```

Run the same focused command. Expected: collection FAIL with missing `tests.support.agent_server_process`.

- [ ] **Step 3: Move, do not duplicate, the process-tree implementation.**

Move `_OwnedProcess`, `_TestServer`, port reservation, readiness, bounded output, Windows process-tree capture/extension/termination and non-Windows process-group cleanup into `tests/support/agent_server_process.py`. Expose only:

Expose these exact typed signatures: `TestAgentServer.stop(self) -> None`, `stage_fixture_application(destination: Path, *, fixture_root: Path, fixture_names: tuple[str, ...], config_name: str) -> Path`, and `running_agent_server(application_dir: Path, *, project_root: Path, config_name: str = "langgraph.json", extra_env: Mapping[str, str] | None = None) -> Iterator[TestAgentServer]`.

Task 7 additionally consumes `run_owned_test_command(args: list[str], *, cwd: Path, env: Mapping[str, str], timeout: float) -> int` from this same test-only module. Implement it using the extracted process-tree owner: capture the launched root and descendants with their creation identity, wait within the deadline, and on timeout/KeyboardInterrupt/normal exit terminate any remaining owned descendants in finally and verify they are gone. It does not select or kill by port. Add success, timeout and interruption characterization tests with a harmless child process before using it for Playwright. Do not substitute bare subprocess.run(timeout=...) because it does not guarantee descendant cleanup.

The context manager must select an ephemeral loopback port, generate independent test-only internal/ui/control tokens with secrets.token_urlsafe(32), expose them on TestAgentServer, inject PHASE0_INTERNAL_TOKEN / PHASE0_UI_TOKEN / PHASE0_CONTROL_TOKEN and `PHASE0_AGENT_SERVER_URL` into the child environment, launch the existing locked `langgraph dev --no-browser --no-reload`, wait on `/ok`, and clean only its captured process tree in `finally`.

- [ ] **Step 4: Re-express the existing persistence tests through the helper.**

Stage `deterministic_chat_agent.py` and a generated `langgraph.json` into `tmp_path`; keep the restart test's same directory so `.langgraph_api` persists between its two owned server contexts. Do not change existing behavior assertions.

Run:

```powershell
uv run pytest tests/integration/test_agent_server_persistence.py -q
```

Expected: the same two tests PASS; after completion, every captured PID is gone and the selected ports reject connections.

- [ ] **Step 5: Review the extraction and optional commit checkpoint.**

```powershell
git diff -- apps/backend/agent-server/tests/support apps/backend/agent-server/tests/integration/test_agent_server_persistence.py
git diff --check -- apps/backend/agent-server/tests
```

Expected: one shared harness implementation, no test importing another test module, and no broad process kill.

If authorized:

```powershell
git add -- apps/backend/agent-server/tests/support apps/backend/agent-server/tests/integration/test_agent_server_persistence.py
git commit -m "test(agent-server): extract owned server harness"
```

---

### Task 3: Prove Graph Factory, Thread Metadata, Store, and Custom Route Contracts

**Files:**

- Create: `apps/backend/agent-server/tests/fixtures/phase0.langgraph.json`
- Create: `apps/backend/agent-server/tests/fixtures/phase0_contract_agent.py`
- Create: `apps/backend/agent-server/tests/fixtures/phase0_http_app.py`
- Create: `apps/backend/agent-server/tests/integration/test_phase0_server_contracts.py`

**Interfaces:**

- Produces fixture graph factory `make_graph(config: RunnableConfig, runtime: ServerRuntime)` with identical topology in every access context.
- Reads Thread metadata only through `get_client(...).threads.get(thread_id)` and application profile only through `runtime.store.aget`.
- Produces test-only CAS routes `GET/PUT /application/compatibility/permission-profile`, implemented through public `langgraph_sdk` Store HTTP client.
- Proves the custom app and graph see the same namespace `("application", "permission-profile")`, key `"current"`.
- Does not modify production `langgraph.json`, `app/agent/agent.py` or create a production control route.

- [ ] **Step 1: Write failing server contract tests before the fixture exists.**

Create `test_phase0_server_contracts.py`. Stage phase0.langgraph.json, phase0_contract_agent.py, phase0_http_app.py and phase0_security.py through Task 2's helper, start the isolated server, and require these exact behaviors:

```python
import asyncio

from langgraph_sdk import get_sync_client
from tests.support.agent_server_process import TestAgentServer


PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"
EXPECTED_CONTEXTS = {
    "assistants.read",
    "threads.read",
    "threads.update",
    "threads.create_run",
}


def test_factory_exposes_required_contexts_without_execution_side_effects(
    phase0_server: TestAgentServer,
) -> None:
    client = get_sync_client(url=phase0_server.url,
                             headers={"authorization": f"Bearer {phase0_server.internal_token}"})
    thread = client.threads.create(
        metadata={"project_id": "project-fixture"},
        graph_id="phase0_contract",
    )
    thread_id = thread["thread_id"]

    client.assistants.get_schemas("phase0_contract")
    client.threads.get_state(thread_id)
    client.threads.update_state(thread_id, {"probe": "updated"})
    client.runs.wait(thread_id, "phase0_contract", input={"probe": "run"})

    events = client.store.search_items(("phase0", "factory-events"), limit=100)
    by_context = {item["value"]["access_context"]: item["value"] for item in events["items"]}
    assert EXPECTED_CONTEXTS <= set(by_context)
    assert by_context["threads.create_run"]["has_execution_runtime"] is True
    assert all(
        event["has_execution_runtime"] is False
        for context, event in by_context.items()
        if context != "threads.create_run"
    )
    assert all(
        by_context[context]["thread_id"] == thread_id
        for context in ("threads.read", "threads.update", "threads.create_run")
    )
```

Add separate tests for immutable `project_id` retrieval, Store round-trip/CAS, and default route preservation. Run:

```powershell
uv run pytest tests/integration/test_phase0_server_contracts.py -q
```

Expected: collection/setup FAIL because the fixture files do not exist.

- [ ] **Step 2: Add the typed async graph factory fixture.**

`phase0_contract_agent.py` must use the official two-argument annotation and store only test observations:

```python
from __future__ import annotations

import contextlib
import os
from typing import TypedDict
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph_sdk import get_client
from langgraph_sdk.runtime import ServerRuntime


@contextlib.asynccontextmanager
async def make_graph(config: RunnableConfig, runtime: ServerRuntime):
    configurable = config.get("configurable", {})
    thread_id = configurable.get("thread_id")
    project_id = None
    if thread_id:
        async with get_client(url=os.environ["PHASE0_AGENT_SERVER_URL"],
                              headers={"authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]}) as client:
            thread = await client.threads.get(str(thread_id))
        project_id = thread.get("metadata", {}).get("project_id")

    profile_item = await runtime.store.aget(
        ("application", "permission-profile"), "current"
    )
    observation = {
        "access_context": runtime.access_context,
        "has_execution_runtime": runtime.execution_runtime is not None,
        "thread_id": thread_id,
        "project_id": project_id,
        "profile": profile_item.value if profile_item else None,
    }
    await runtime.store.aput(
        ("phase0", "factory-events"), str(uuid4()), observation
    )
    yield build_contract_graph(observation)
```

`build_contract_graph` always compiles the same node/edge/state schema; only the captured observation value varies:

```python
class ContractState(TypedDict, total=False):
    probe: str
    observation: dict[str, object]


def build_contract_graph(observation: dict[str, object]):
    async def report(_: ContractState) -> ContractState:
        return {"observation": observation}

    builder = StateGraph(ContractState)
    builder.add_node("report", report)
    builder.add_edge(START, "report")
    builder.add_edge("report", END)
    return builder.compile()
```

The integration test can therefore assert `project_id` and profile revision without allowing read/introspection contexts to create a lease, sandbox or network connection.

- [ ] **Step 3: Add the public-SDK custom `http.app` fixture.**

Use Starlette only as the ASGI shell. The route must construct get_client from launcher-injected PHASE0_AGENT_SERVER_URL and PHASE0_INTERNAL_TOKEN, never from request.base_url/Host or caller credentials, and use `client.store.get_item/put_item`; it must not call `langgraph.config.get_store`, import `langgraph_api`, or access `.langgraph_api` files.

The fixture keeps one `asyncio.Lock` around the read/check/write section because the local application profile has one route-owned writer. Its core is:

```python
import asyncio
import os
from langgraph_sdk import get_client
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from phase0_security import BoundaryMiddleware

PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"
PROFILES = {"ask_user", "auto_review", "full_access"}
write_lock = asyncio.Lock()


def sdk_headers(request: Request) -> dict[str, str]:
    return {"authorization": "Bearer " + os.environ["PHASE0_INTERNAL_TOKEN"]}


async def put_profile(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"error": "invalid_request"}, status_code=400)
    profile = payload.get("profile")
    expected_revision = payload.get("expected_revision")
    if (not isinstance(profile, str) or profile not in PROFILES
            or type(expected_revision) is not int or expected_revision < 0
            or set(payload) != {"profile", "expected_revision"}):
        return JSONResponse({"error": "invalid_request"}, status_code=400)

    async with write_lock:
        async with get_client(
            url=os.environ["PHASE0_AGENT_SERVER_URL"], headers=sdk_headers(request)
        ) as client:
            current = await client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)
            revision = current["value"]["revision"] if current else 0
            if revision != expected_revision:
                return JSONResponse({"error": "revision_conflict"}, status_code=409)
            record = {"profile": profile, "revision": revision + 1}
            await client.store.put_item(PROFILE_NAMESPACE, PROFILE_KEY, record)
    return JSONResponse(record)


async def get_profile(request: Request) -> JSONResponse:
    async with get_client(
        url=os.environ["PHASE0_AGENT_SERVER_URL"], headers=sdk_headers(request)
    ) as client:
        current = await client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)
    record = current["value"] if current else {"profile": "ask_user", "revision": 0}
    return JSONResponse(record)


app = Starlette(
    routes=[
        Route(
            "/application/compatibility/permission-profile",
            put_profile,
            methods=["PUT"],
        ),
        Route(
            "/application/compatibility/permission-profile",
            get_profile,
            methods=["GET"],
        ),
    ]
)
```

Register `app.add_middleware(BoundaryMiddleware)` after constructing the app; Task 3A defines the complete fixture seam. The GET path never writes its default.

For Task 7, add the outer fixture CORS middleware after BoundaryMiddleware:

~~~python
from starlette.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3001"],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
~~~

The PUT body contract is:

```json
{
  "profile": "auto_review",
  "expected_revision": 0
}
```

The stored/returned record is:

```json
{
  "profile": "auto_review",
  "revision": 1
}
```

Validate `profile ∈ {ask_user, auto_review, full_access}` and integer non-negative `expected_revision`. Return 409 on stale revision. Only this fixture route writes the profile; graph factory code is read-only.

- [ ] **Step 4: Register only the isolated fixture app and graphs.**

Create `phase0.langgraph.json`:

```json
{
  "dependencies": ["."],
  "graphs": {
    "phase0_contract": "./phase0_contract_agent.py:make_graph"
  },
  "env": {},
  "http": {
    "app": "./phase0_http_app.py:app"
  }
}
```

Task 7 later adds the independent `approval_compatibility` fixture graph entry. Do not add `http.app` or either fixture graph to production `langgraph.json`.

Add the following non-autouse fixtures to tests/integration/conftest.py, preserving any existing fixtures. Their consumers must request them explicitly. Keep phase0_application alive across two running_agent_server contexts for restart tests; phase0_server is only for one-process cases. As Tasks 6/7 register graphs, create their listed files before executing tests against the updated config.

~~~python
from pathlib import Path
import pytest
from tests.support.agent_server_process import running_agent_server, stage_fixture_application

AGENT_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ROOT = AGENT_ROOT / "tests" / "fixtures"

@pytest.fixture
def phase0_application(tmp_path):
    names = (
        "phase0_contract_agent.py", "phase0_http_app.py", "phase0_security.py",
        "phase0_grant_agent.py", "phase0_interrupt_agent.py",
    )
    return stage_fixture_application(
        tmp_path / "application", fixture_root=FIXTURE_ROOT,
        fixture_names=tuple(name for name in names if (FIXTURE_ROOT / name).is_file()),
        config_name="phase0.langgraph.json",
    )

@pytest.fixture
def phase0_server(phase0_application):
    with running_agent_server(phase0_application, project_root=AGENT_ROOT) as server:
        yield server
~~~

- [ ] **Step 5: Complete Store, metadata, and route assertions.**

The integration test must:

1. PUT revision 1 through `/application/compatibility/permission-profile`.
2. GET the same record through the custom route.
3. Read the same value through `client.store.get_item(PROFILE_NAMESPACE, PROFILE_KEY)`.
4. Run `phase0_contract` and assert its `ServerRuntime.store` observation contains revision 1.
5. Create a Thread with `metadata.project_id`, call `threads.get`, and assert exact recovery without a local path.
6. Attempt a stale PUT with `expected_revision=0` and assert HTTP 409 and unchanged revision 1.
7. Race two PUT requests with the same expected revision and assert exactly one succeeds and one returns 409.
8. Call /ok and a normal authenticated Thread endpoint after custom-route calls to prove defaults were not shadowed.
9. Stop and restart the test-owned server with the same staged directory, then GET the profile and run observation again; record/revision must survive. Do not read private persistence files.
10. Add factory enter/exit event types in a try/finally around yield. Test successful run, intentional node error and client cancel separately; after the bounded teardown deadline enter/exit counts match. Instrument test-only resource acquire/release and assert zero acquires in non-execution contexts.
11. Use a resumed interrupted graph with a logical-run keyed fake resource registry; repeat state/schema reads and resume the same checkpoint, asserting identical topology and exactly one logical acquire. A context flag alone is not resource-idempotency evidence.

Run:

```powershell
uv run pytest tests/integration/test_phase0_server_contracts.py -q
```

Expected: all tests PASS for all four access contexts; assistants.read may have no thread_id, and the actual execution path must fail closed when its required identity is absent. If `thread_id`, public metadata, or the same Store namespace cannot be proven, this is a no-go and production graph factory/control API work must not start.

- [ ] **Step 6: Run existing server persistence regression and inspect boundaries.**

```powershell
uv run pytest tests/integration/test_agent_server_persistence.py tests/integration/test_phase0_server_contracts.py -q
rg -n "langgraph_api|\.langgraph_api" tests/fixtures/phase0_contract_agent.py tests/fixtures/phase0_http_app.py tests/integration/test_phase0_server_contracts.py
git diff --check -- apps/backend/agent-server/tests
```

Expected: integration tests PASS; ripgrep returns no source import/database access (a test assertion string documenting the prohibition is acceptable only outside executable imports).

- [ ] **Step 7: Optional commit checkpoint.**

If authorized:

```powershell
git add -- apps/backend/agent-server/tests/fixtures/phase0.langgraph.json apps/backend/agent-server/tests/fixtures/phase0_contract_agent.py apps/backend/agent-server/tests/fixtures/phase0_http_app.py apps/backend/agent-server/tests/integration/test_phase0_server_contracts.py
git commit -m "test(agent-server): prove public runtime contracts"
```

---


### Task 3A: Prove Default and Custom API Boundary Enforcement

**Files:** Create tests/fixtures/phase0_security.py and tests/integration/test_phase0_security.py in apps/backend/agent-server. Task 3 stages both the HTTP app and this middleware.

**Interfaces:** consumes three launcher-generated fixture credentials; produces BoundaryMiddleware on the official global custom-middleware seam. These tokens are test-only identities, never a production credential implementation. The middleware must affect default endpoints too, not just the mounted custom routes.

- [ ] **Step 1: Implement this bounded fixture middleware after adding the rejection tests below.**

~~~python
import os
import re
import secrets
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

class BoundaryMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        host = request.url.hostname
        if host not in {"127.0.0.1", "localhost"}:
            return JSONResponse({"error": "invalid_host"}, status_code=400)
        if request.url.path == "/ok" and request.method == "GET":
            return await call_next(request)
        origin = request.headers.get("origin")
        if origin is not None and origin != "http://127.0.0.1:3001":
            return JSONResponse({"error": "forbidden_origin"}, status_code=403)
        if request.method == "OPTIONS":
            wanted_method = request.headers.get("access-control-request-method", "")
            wanted_headers = {
                item.strip().lower()
                for item in request.headers.get("access-control-request-headers", "").split(",")
                if item.strip()
            }
            if (origin != "http://127.0.0.1:3001"
                or wanted_method not in {"GET", "POST"}
                or wanted_headers - {"authorization", "content-type"}):
                return JSONResponse({"error": "forbidden_preflight"}, status_code=403)
            return Response(status_code=204, headers={
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Methods": "GET, POST",
                "Access-Control-Allow-Headers": "Authorization, Content-Type",
                "Vary": "Origin",
            })
        supplied = request.headers.get("authorization", "")
        role = next((
            name for name in ("internal", "ui", "control")
            if secrets.compare_digest(
                supplied, "Bearer " + os.environ[f"PHASE0_{name.upper()}_TOKEN"]
            )
        ), None)
        if role is None:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        if role == "internal":
            return await call_next(request)
        path, method = request.url.path, request.method
        if path == "/application/compatibility/permission-profile":
            if role != "control" or method not in {"GET", "PUT"}:
                return JSONResponse({"error": "forbidden"}, status_code=403)
            return await call_next(request)
        if role != "ui":
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if method == "GET" and re.fullmatch(
            r"/threads/[^/]+(?:/state)?", path
        ):
            return await call_next(request)
        is_create = path == "/threads" and method == "POST"
        is_run = method == "POST" and re.fullmatch(
            r"/threads/[^/]+/runs(?:/wait|/stream)?", path
        )
        if not (is_create or is_run):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        try:
            content_length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse({"error": "invalid_length"}, status_code=400)
        if content_length < 0:
            return JSONResponse({"error": "invalid_length"}, status_code=400)
        if content_length > 65536:
            return JSONResponse({"error": "too_large"}, status_code=413)
        raw = await request.body()
        if len(raw) > 65536:
            return JSONResponse({"error": "too_large"}, status_code=413)
        try:
            body = await request.json()
        except ValueError:
            return JSONResponse({"error": "invalid_request"}, status_code=400)
        if not isinstance(body, dict):
            return JSONResponse({"error": "invalid_request"}, status_code=400)
        if is_create:
            allowed = {"thread_id", "metadata", "graph_id", "if_exists"}
            if set(body) - allowed:
                return JSONResponse({"error": "forbidden"}, status_code=403)
            return await call_next(request)
        if any(body.get(k) is not None for k in (
            "checkpoint", "checkpoint_id", "interrupt_before", "interrupt_after"
        )):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if body.get("context") or body.get("config"):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        values = body.get("input")
        command = body.get("command")
        values = {} if values is None else values
        command = {} if command is None else command
        if (not isinstance(values, dict) or not isinstance(command, dict)
            or set(values) - {"messages", "mode", "probe"}
            or set(command) - {"resume"}):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        return await call_next(request)
~~~

Wrap the composed fixture app with official Starlette CORSMiddleware for the exact origin http://127.0.0.1:3001, GET/POST and authorization/content-type; it must add CORS headers to allowed success/error responses without bypassing BoundaryMiddleware. The explicit OPTIONS branch above never executes a graph. Verify the Agent Server middleware composition with a real preflight and SSE response. Do not use wildcard origins.

Use this intentionally narrow allowlist only in the fixture; reject unexpected SDK transport variations and verify their official contract before adding individual harmless fields/routes. Production metadata binding, resume identity and typed input validation remain Spec §8.5 requirements, not guarantees of this small fixture. Add a body-size limit at the ASGI receive boundary in production so chunked oversized input cannot be fully buffered.

- [ ] **Step 2: Add these parameterized real-server rejection tests.**

~~~python
import httpx
import pytest

@pytest.mark.parametrize("method,path,body", [
    ("PUT", "/store/items", {"namespace": ["application", "permission-profile"],
                            "key": "current", "value": {"profile": "full_access"}}),
    ("DELETE", "/store/items", {"namespace": ["application", "permission-profile"],
                               "key": "current"}),
    ("POST", "/threads/fixture/state", {"values": {"thread_approval_grants": [{}]}}),
    ("PATCH", "/threads/fixture", {"metadata": {"project_id": "changed"}}),
    ("POST", "/threads/fixture/runs/wait",
     {"assistant_id": "phase0_contract", "command": {"update": {"thread_approval_grants": [{}]}}}),
    ("POST", "/threads/fixture/runs/wait",
     {"assistant_id": "phase0_contract", "input": {"permission_profile": "full_access"}}),
    ("PUT", "/application/compatibility/permission-profile",
     {"profile": "full_access", "expected_revision": 0}),
])
def test_ui_cannot_bypass_boundary(phase0_server, method, path, body):
    with httpx.Client(base_url=phase0_server.url) as client:
        response = client.request(method, path, json=body, headers={
            "authorization": f"Bearer {phase0_server.ui_token}"
        })
    assert response.status_code == 403
~~~

Test missing credential -> 401; forged Host -> 400 with zero downstream calls; control credential can PUT profile but cannot write /store; internal credential can access Store, and graph sees the same record. Test malformed/non-object JSON, negative/bool revision and extra properties -> 400. Confirm profile remains unchanged after every rejected write using the internal SDK, including DELETE and malformed inputs. For methods/paths, verify the locked Agent Server OpenAPI via public /openapi.json rather than hand-maintaining a second vendor schema.

- [ ] **Step 3: Run the server tests and capture exact evidence.**

Run from apps/backend/agent-server:
~~~powershell
uv run pytest tests/integration/test_phase0_server_contracts.py tests/integration/test_phase0_security.py -q
~~~

Expected: custom middleware covers default routes, internal SDK origin is launcher-owned, unauthorized mutations fail before graph/tool execution. Missing hook coverage is NO-GO, not a reason to proxy a second server or import private internals.

### Task 3B: Prove Admission Closure Against Concurrent Starts

**Files:** Create apps/backend/agent-server/tests/agent/test_admission_transition_contract.py.
**Interfaces:** test-only admission reference model with admit/release/close/finish, plus fake prepare/kill/store barriers; no production coordinator yet. The same model must be injected into the Task 3 graph-factory fixture and profile PUT fixture to test cross-entrypoint coordination.

- [ ] **Step 1: Write a deterministic race test and the minimal reference model.**

~~~python
import asyncio
import pytest

class AdmissionProbe:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.open = True
        self.revision = 1
        self.tickets = set()

    async def admit(self, ticket):
        async with self.lock:
            if not self.open:
                raise RuntimeError("PERMISSION_PROFILE_BUSY")
            self.tickets.add(ticket)  # Includes preparing, before provider create.
            return self.revision

    async def release(self, ticket):
        async with self.lock:
            self.tickets.discard(ticket)

    async def close(self):
        async with self.lock:
            self.open = False
            return frozenset(self.tickets)

    async def finish(self, *, cleanup_confirmed, store_committed):
        async with self.lock:
            if self.tickets or not cleanup_confirmed or not store_committed:
                raise RuntimeError("RECOVERY_REQUIRED")
            self.revision += 1
            self.open = True

@pytest.mark.asyncio
async def test_preparing_run_counts_and_new_run_cannot_cross_closure():
    admission = AdmissionProbe()
    assert await admission.admit("preparing") == 1
    assert await admission.close() == frozenset({"preparing"})
    with pytest.raises(RuntimeError, match="BUSY"):
        await admission.admit("late")
    with pytest.raises(RuntimeError, match="RECOVERY"):
        await admission.finish(cleanup_confirmed=True, store_committed=True)
    await admission.release("preparing")
    with pytest.raises(RuntimeError, match="RECOVERY"):
        await admission.finish(cleanup_confirmed=False, store_committed=True)
    with pytest.raises(RuntimeError, match="BUSY"):
        await admission.admit("still-late")
    await admission.finish(cleanup_confirmed=True, store_committed=True)
    assert await admission.admit("new") == 2
~~~

- [ ] **Step 2: Exercise both HTTP and graph entrypoints with controlled barriers.**

In the Task 3 fixtures, share the injected test-only AdmissionProbe instance in phase0_http_app.py. The factory must register before fake resource acquisition; the transition route closes before awaiting release/cleanup. Use asyncio.Event for create_started, allow_create_finish and allow_cleanup_finish; tests explicitly set/wait these, with asyncio.wait_for(..., 5), never sleep-based race guessing.

Required outcomes: preparing ticket is included; late new run -> BUSY and provider-create count zero; cleanup failure or Store failure keeps admissions closed; last committed revision remains visible; releasing an old ticket cannot reopen admission; successful cleanup/store commit allows a new ticket with the new revision. On server restart, begin closed until reconciliation finishes. Add these as separate named tests under test_phase0_server_contracts.py; a unit reference model alone cannot mark Gate 3 green.

- [ ] **Step 3: Run focused unit and cross-entrypoint tests.**

~~~powershell
uv run pytest tests/agent/test_admission_transition_contract.py tests/integration/test_phase0_server_contracts.py -q
~~~

This proves the local single-process composition assumption only. Any multi-worker production configuration remains out of scope and NO-GO without a separately approved transactional owner.

---

### Task 4: Prove the Async E2B Adapter Contract Without Hosted Compute

**Files:**

- Create: `apps/backend/agent-server/tests/agent/test_e2b_backend_contract.py`

**Interfaces:**

- Consumes official `e2b.AsyncSandbox` behavior through a protocol-shaped fake; does not subclass or reproduce `SandboxBackendProtocol`.
- Produces evidence for `AsyncE2BSandbox.aexecute`, `aupload_files`, `adownload_files`, response ordering, binary bytes, per-file errors, cancellation propagation and timeout mapping.
- Proves `CompositeBackend(default=async_e2b, routes=...)` accepts the official adapter as the default execution backend.
- Never connects to E2B and never reads `E2B_API_KEY`.

- [ ] **Step 1: Add failing async transfer tests.**

Use small fake `commands` and `files` collaborators matching only the public E2B methods invoked by the adapter. Require exact byte preservation and response order:

```python
@pytest.mark.asyncio
async def test_async_transfer_preserves_binary_bytes_and_input_order() -> None:
    remote = FakeAsyncSandbox()
    backend = AsyncE2BSandbox(sandbox=cast(AsyncSandbox, remote), workdir="/workspace")
    payload = b"\x00\xffOpenDesign\r\n"

    uploaded = await backend.aupload_files(
        [("/workspace/data.bin", payload), ("relative.bin", b"rejected")]
    )
    downloaded = await backend.adownload_files(
        ["/workspace/data.bin", "relative.bin"]
    )

    assert [(item.path, item.error) for item in uploaded] == [
        ("/workspace/data.bin", None),
        ("relative.bin", "invalid_path"),
    ]
    assert downloaded[0].content == payload
    assert downloaded[1].error == "invalid_path"
```

Before the fake is implemented, run:

```powershell
uv run pytest tests/agent/test_e2b_backend_contract.py -q
```

Expected: FAIL on the missing fake behavior, not skip.

- [ ] **Step 2: Implement only the public fake surface and complete error tests.**

The fake exposes `sandbox_id`, async `commands.run`, and async `files.get_info/read/write`. Add tests for:

- `commands.run` receives `cwd="/workspace"` and the explicit/default timeout.
- `e2b.TimeoutException` becomes a non-zero response with a bounded timeout message.
- `FileNotFoundException`, `InvalidArgumentException`, directory and `PermissionError` map to the adapter's documented per-file errors.
- Cancelling an in-flight `aupload_files` task raises `asyncio.CancelledError` and does not start the remaining file write.
- Async paths never call `execute`, `upload_files` or `download_files`.

Do not assert internal constant names or import `langchain_e2b.sandbox`; public response fields are the contract.

- [ ] **Step 3: Prove the official adapter is the CompositeBackend default.**

Add:

```python
def test_async_e2b_is_accepted_as_composite_default() -> None:
    remote = FakeAsyncSandbox()
    workspace = AsyncE2BSandbox(sandbox=cast(AsyncSandbox, remote))
    composite = CompositeBackend(default=workspace, routes={})
    assert composite.default is workspace
```

This verifies composition only. Skills/memories routes remain production behavior and are covered by the full current suite.

- [ ] **Step 4: Run focused and full non-live tests.**

```powershell
uv run pytest tests/agent/test_official_api_compatibility.py tests/agent/test_e2b_backend_contract.py -q
uv run pytest -q
```

Expected: adapter contracts and all current non-live tests PASS. If cancellation is swallowed, binary data changes, async code falls back to sync methods, or timeout cannot be bounded, stop before Task 5 and revise the Spec.

- [ ] **Step 5: Review and optional commit checkpoint.**

```powershell
git diff -- apps/backend/agent-server/tests/agent/test_e2b_backend_contract.py
git diff --check -- apps/backend/agent-server/tests/agent
```

If authorized:

```powershell
git add -- apps/backend/agent-server/tests/agent/test_e2b_backend_contract.py
git commit -m "test(agent-server): verify async e2b adapter contract"
```

---

### Task 5: Verify Real E2B Lifecycle, Network Posture, and Account Limits

**Files:**

- Create: `apps/backend/agent-server/tests/live/test_e2b_sandbox.py`
- Modify: `apps/backend/agent-server/pyproject.toml`
- Modify: `docs/development/testing.md`

**Interfaces:**

- Adds pytest marker `live_e2b` and an optional `live_e2b_beta_pause` marker.
- Requires both `RUN_E2B_LIVE_TESTS=1` and non-empty `E2B_API_KEY`; default `uv run pytest` does not create hosted resources.
- Produces runtime evidence for create/connect/is_running/kill, sandbox ID recovery, binary upload/download, offline/online creation and generation replacement.
- Treats `beta_pause` as optional evidence only; production eligibility cannot depend on it.

- [ ] **Step 1: Register markers and write opt-in guards before live behavior.**

Add to `pyproject.toml`:

```toml
markers = [
  "live_knowledge_graph: requires local Neo4j plus real DeepSeek and OpenAI credentials",
  "live_e2b: requires RUN_E2B_LIVE_TESTS=1 and E2B_API_KEY; creates billable hosted sandboxes",
  "live_e2b_beta_pause: additionally probes the optional E2B beta pause capability",
  "live_e2b_network_update: additionally requires RUN_E2B_NETWORK_UPDATE_TESTS=1; diagnostic only",
]
```

At module scope:

```python
RUN_LIVE = os.getenv("RUN_E2B_LIVE_TESTS") == "1"
HAS_KEY = bool(os.getenv("E2B_API_KEY"))
if RUN_LIVE and not HAS_KEY:
    raise pytest.UsageError("E2B live explicitly requested but credential is missing")
pytestmark = [
    pytest.mark.live_e2b,
    pytest.mark.skipif(
        not (RUN_LIVE and HAS_KEY),
        reason="set RUN_E2B_LIVE_TESTS=1 and E2B_API_KEY to create hosted E2B resources",
    ),
]
```

Run without opt-in:

```powershell
uv run pytest tests/live/test_e2b_sandbox.py -q
```

Expected: all live cases SKIP and zero sandbox is created.

- [ ] **Step 2: Add a cleanup-safe sandbox context helper.**

The helper must create with explicit `secure=True`, explicit `allow_internet_access`, a 300-second timeout, and metadata identifying only a Phase 0 test run. It must never pass host environment variables into `envs`:

```python
@asynccontextmanager
async def owned_sandbox(*, allow_internet_access: bool):
    run_id = str(uuid4())
    sandbox = await AsyncSandbox.create(
        timeout=300,
        secure=True,
        allow_internet_access=allow_internet_access,
        metadata={
            "owner": "phase0-compatibility",
            "run_id": run_id,
        },
        envs={},
    )
    try:
        await sandbox.commands.run("mkdir -p /workspace")
        yield sandbox
    finally:
        async with asyncio.timeout(30):
            await asyncio.shield(sandbox.kill())
        assert not await sandbox.is_running(), "test-owned sandbox still running"
```

Every test also asserts `await sandbox.is_running()` before use and records only the opaque sandbox ID in assertion context.

- [ ] **Step 3: Add lifecycle and file-plane live tests.**

One offline sandbox test must:

1. Wrap the created sandbox with `AsyncE2BSandbox(sandbox=sandbox, workdir="/workspace")`.
2. Upload two fixed binary fixtures with absolute POSIX paths.
3. Download them and compare exact bytes and order.
4. Execute a fixed Python command in `/workspace` and assert success.
5. Save `sandbox_id`, call `AsyncSandbox.connect(sandbox_id)`, and assert the connected handle is running and sees the same file.
6. Run a fixed membership-check command that returns only booleans for E2B/model-key names and a host-only sentinel. Never dump sandbox environment values into output/assertion diagnostics.
7. Kill in `finally`, then assert the owned sandbox is no longer running.

- [ ] **Step 4: Add offline/online generation tests without user data.**

Create two different sandboxes sequentially:

- generation 1: `allow_internet_access=False`; a fixed `urllib.request` call to `https://example.com/` must fail inside the sandbox.
- generation 2: kill-confirm generation 1 first, then create with `allow_internet_access=True`; the same request must succeed and return a bounded status line.
- assert IDs differ and a fixed sentinel file/process created only in generation 1 is absent in generation 2; do not assert that every template file/process disappears.
- if online creation fails, the test must not reconnect or revive generation 1; both handles are cleaned independently.

This test uploads no Workspace content and sends no secret to the network.

- [ ] **Step 4b: Verify official dynamic network API separately.**

This probe uses a dedicated disposable sandbox and fixed public test targets only. Start online; obtain an application-level HTTPS response; call the official awaited update_network with a complete offline policy, then require new HTTPS requests to fail. Never use successful TCP connect as proof of allowed traffic. Retain the sandbox ID and verify no generation change.

~~~python
await sandbox.update_network({"allow_internet_access": False})
blocked = await sandbox.commands.run(
    "python -c \"import urllib.request; urllib.request.urlopen('https://example.com', timeout=5)\""
)
~~~

E2B may raise CommandExitException for a non-zero exit; catch it and assert the expected application failure. First test online target reachability to distinguish a network outage from isolation. Probe an already-open connection separately, and record its observed lifetime rather than assuming immediate revocation. SDK success must not be described as proof of existing-connection termination. Never send {} to tighten rules. A timeout/unknown update response requires killing the exact owned sandbox, not reconnecting and presuming offline posture.

This diagnostic has marker live_e2b_network_update and its own explicit RUN_E2B_NETWORK_UPDATE_TESTS=1 guard. Record PASS/FAIL/未验证 independently; it does not block v1 generation rotation or authorize production adoption. Always clean up and account for billing.

- [ ] **Step 5: Add optional beta pause evidence.**

Guard the test with both `RUN_E2B_BETA_PAUSE_TESTS=1` and the live guard. Call `await sandbox.beta_pause()`, reconnect by the same ID if the locked SDK/account supports it, and assert a fixed file survives. Any provider response that declares the feature unavailable becomes a documented SKIP for this optional case; it must not make the stable create/connect/kill suite pass falsely.

- [ ] **Step 6: Perform the account/plan preflight without hard-coding commercial limits.**

Before the paid run, the operator must open the current E2B account/dashboard and record in the execution report:

- account tier and available credit;
- maximum sandbox duration accepted; record the configured human-wait budget and cleanup margin; their sum must fit within the remaining provider lifetime; a 15-minute probe is test input, not an approved product constant;
- current concurrent sandbox allowance;
- whether beta pause is enabled for this account;
- whether `allow_internet_access` is accepted at creation.

Do not write the volatile numeric plan values into product constants or ADRs. If the account cannot keep a sandbox alive for the planned human-interrupt window, mark Gate 8 no-go and revise the product timeout/recovery requirement before proceeding.

- [ ] **Step 7: Run the paid live suite explicitly and verify cleanup.**

In a PowerShell session where `E2B_API_KEY` is already set:

```powershell
$env:RUN_E2B_LIVE_TESTS = "1"
uv run pytest tests/live/test_e2b_sandbox.py -m live_e2b -q
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

Expected: stable lifecycle/file/network cases PASS; beta pause SKIPS unless separately opted in. After the run, confirm the E2B dashboard has no sandbox with the recorded Phase 0 `run_id` still running. If cleanup failed, kill those exact test-owned IDs in the dashboard and treat cleanup as a failed gate.

- [ ] **Step 8: Document live-test operation and optional commit checkpoint.**

In `docs/development/testing.md`, add the exact opt-in command, billing warning, key redaction rule, expected default skip, and dashboard cleanup check. Then run:

```powershell
uv run pytest tests/live/test_e2b_sandbox.py -q
git diff --check -- apps/backend/agent-server docs/development/testing.md
```

If authorized:

```powershell
git add -- apps/backend/agent-server/pyproject.toml apps/backend/agent-server/tests/live/test_e2b_sandbox.py docs/development/testing.md
git commit -m "test(agent-server): add opt-in e2b compatibility smoke"
```

---

### Task 6: Prove Conditional HITL and a Durable Server-Owned Grant Barrier

**Files:**

- Create: apps/backend/agent-server/tests/agent/test_official_approval_compatibility.py
- Create: apps/backend/agent-server/tests/fixtures/phase0_grant_agent.py
- Create: apps/backend/agent-server/tests/integration/test_phase0_grant_restart.py
- Modify: tests/fixtures/phase0.langgraph.json to register phase0_grant
- Existing test_approval_hitl_integration.py remains unchanged; run it as regression evidence, not as the new policy implementation.

**Interfaces:** only server nodes create grant state. UI sends resume option payload, never a grant update. A successful checkpoint must precede the side-effect step. Tests have three distinct evidence levels: conditional official middleware, fault-injected checkpoint ordering, actual Agent Server restart. All three are required for Gate 9.

- [ ] **Step 1: Prove the official conditional HITL contract.**

Use a deterministic fake model and an actual Deep Agent; no model credentials or external tools:

~~~python
import pytest
from deepagents import create_deep_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

class BoundFakeModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self

@pytest.mark.parametrize("review", [False, True])
@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_conditional_hitl(review, decision):
    calls = []

    @tool
    def effect(review: bool) -> str:
        """Record a harmless fixture effect."""
        calls.append(review)
        return "recorded"

    model = BoundFakeModel(responses=[
        AIMessage(content="", tool_calls=[{
            "name": "effect", "args": {"review": review},
            "id": "effect-1", "type": "tool_call",
        }]),
        AIMessage(content="finished"),
    ])
    graph = create_deep_agent(
        model=model, tools=[effect],
        middleware=[HumanInTheLoopMiddleware(interrupt_on={
            "effect": {
                "allowed_decisions": ["approve", "reject"],
                "when": lambda request: request.tool_call["args"]["review"],
            }
        })],
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": f"{review}-{decision}"}}
    first = graph.invoke({"messages": [{"role": "user", "content": "probe"}]}, config)
    if review:
        assert first["__interrupt__"] and calls == []
        graph.invoke(Command(resume={"decisions": [{"type": decision}]}), config)
        assert len(calls) == (1 if decision == "approve" else 0)
    else:
        assert not first.get("__interrupt__")
        assert calls == [False]
~~~

The upstream decision types are approve/edit/reject/respond; this fixture explicitly restricts its side-effect tool to approve/reject. Do not claim respond is not an official type. Host option IDs deny/once/thread are separate from that upstream enumeration.

Run uv run pytest tests/agent/test_official_approval_compatibility.py -q. Before fixture implementation expect missing definitions; after implementation expect four cases pass.

- [ ] **Step 2: Record the complete two-model-call loop.**

Add two AgentMiddleware instances named outer/inner. Implement before_agent, after_agent, after_model, wrap_model_call and wrap_tool_call with append-only trace. Each wrapper appends enter, awaits/calls the public handler, appends exit and returns the unmodified response. Use the same deterministic effect tool and two-response model as Step 1, without HITL for this ordering test.

The required complete trace is:

~~~python
expected = [
    "outer.before_agent", "inner.before_agent",
    "outer.wrap_model.enter", "inner.wrap_model.enter",
    "inner.wrap_model.exit", "outer.wrap_model.exit",
    "inner.after_model", "outer.after_model",
    "outer.wrap_tool.enter", "inner.wrap_tool.enter",
    "inner.wrap_tool.exit", "outer.wrap_tool.exit",
    "outer.wrap_model.enter", "inner.wrap_model.enter",
    "inner.wrap_model.exit", "outer.wrap_model.exit",
    "inner.after_model", "outer.after_model",
    "inner.after_agent", "outer.after_agent",
]
assert trace == expected
~~~

An explicit return_direct tool would have a different loop and must be a separate test, not a way to make the ordinary loop expectation pass.

- [ ] **Step 3: Add a server-generated grant graph with separate checkpoint steps.**

Create phase0_grant_agent.py:

~~~python
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

class GrantState(TypedDict, total=False):
    probe: str
    grants: list[dict[str, str]]
    allowed: bool
    completed: bool

def request_grant(state):
    response = interrupt({
        "kind": "approval_required",
        "allowed_options": ["deny", "once", "thread"],
        "action_hash": "fixed-fixture-action",
    })
    if (not isinstance(response, dict)
        or set(response) != {"interrupt_id", "option_id"}
        or not isinstance(response["interrupt_id"], str)
        or response["option_id"] not in {"deny", "once", "thread"}):
        raise ValueError("invalid approval response")
    grants = list(state.get("grants", []))
    if response["option_id"] == "thread":
        record = {
            "source_interrupt_id": response["interrupt_id"],
            "descriptor_hash": "fixed-server-descriptor",
        }
        if record not in grants:
            grants.append(record)
    return {"grants": grants, "allowed": response["option_id"] != "deny"}

def builder(side_effect=None):
    def execute(state):
        if state.get("allowed") and side_effect is not None:
            side_effect()
        return {"completed": True}

    result = StateGraph(GrantState)
    result.add_node("authorize", request_grant)
    result.add_node("execute", execute)
    result.add_edge(START, "authorize")
    result.add_edge("authorize", "execute")
    result.add_edge("execute", END)
    return result

# Server injects its real checkpointer. No custom persistence in the export.
graph = builder().compile()
~~~

Register phase0_grant in the isolated config only. The HTTP boundary must compare response interrupt_id with the actual public Thread state task interrupt IDs before resume. For parallel maps validate every key and payload against the same pending state; fail on extra/missing IDs or a completed interrupt. The node above additionally validates shape/options, but cannot alone prove interrupt identity.

The public get_state -> validate -> resume sequence is not an atomic transaction: serialize approval submissions per Thread in the fixture and use the official reject multitask strategy; recheck identity inside the server authorization path. Test concurrent duplicate submissions. Production grant identity still includes all fields from Spec §14.3.

- [ ] **Step 4: Inject checkpoint failure and assert zero side effects.**

In test_official_approval_compatibility.py, import the fixture builder using the staged test package or tests.fixtures.phase0_grant_agent. Test synchronous persistence with the official saver extension point:

~~~python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from tests.fixtures.phase0_grant_agent import builder

class FailingGrantSaver(InMemorySaver):
    def put(self, config, checkpoint, metadata, new_versions):
        if checkpoint.get("channel_values", {}).get("grants"):
            raise OSError("fixture checkpoint write failed")
        return super().put(config, checkpoint, metadata, new_versions)

def test_grant_checkpoint_failure_prevents_execution():
    calls = []
    graph = builder(lambda: calls.append("executed")).compile(
        checkpointer=FailingGrantSaver()
    )
    config = {"configurable": {"thread_id": "grant-save-failure"}}
    first = graph.invoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}
    with pytest.raises(OSError, match="checkpoint write failed"):
        graph.invoke(Command(resume=response), config, durability="sync")
    assert calls == []

def test_saved_grant_precedes_execution():
    saver = InMemorySaver()
    config = {"configurable": {"thread_id": "grant-save-success"}}
    observed = []
    def effect():
        checkpoint = saver.get_tuple(config)
        observed.append(checkpoint.checkpoint["channel_values"].get("grants"))
    graph = builder(effect).compile(checkpointer=saver)
    first = graph.invoke({"probe": "start"}, config, durability="sync")
    response = {"interrupt_id": first["__interrupt__"][0].id, "option_id": "thread"}
    graph.invoke(Command(resume=response), config, durability="sync")
    assert observed == [[{
        "source_interrupt_id": response["interrupt_id"],
        "descriptor_hash": "fixed-server-descriptor",
    }]]
~~~

This deliberately uses InMemorySaver only to inject faults and inspect ordering, not as restart evidence. Add deny -> no grant/no effect, once -> no grant/one effect, malformed response -> zero effect. Repeat the same contract with async aput / ainvoke so Agent Server's async path is not inferred from the sync test. Run sync and async test names separately.

Also implement a test-only AgentMiddleware with state_schema for the grant field: after_model pauses and returns server grant state, the next tool wrapper reads it. Run the same failure-injected sync/async savers through create_deep_agent. It must show the official middleware creates a checkpoint boundary before the handler. If the actual extension composition does not preserve that boundary, Gate 9 stays NO-GO; the standalone graph above is not sufficient to approve production middleware design.

- [ ] **Step 5: Prove restart on the actual local Agent Server.**

test_phase0_grant_restart.py uses Task 2's staged directory across two owned processes. Through the public SDK:

~~~python
first = client.runs.wait(
    thread_id, "phase0_grant", input={"probe": "start"}, durability="sync"
)
state = client.threads.get_state(thread_id)
interrupt_id = state["tasks"][0]["interrupts"][0]["id"]
client.runs.wait(
    thread_id, "phase0_grant",
    command={"resume": {"interrupt_id": interrupt_id, "option_id": "thread"}},
    durability="sync",
)
before = client.threads.get_state(thread_id)["values"]
assert before["completed"] and len(before["grants"]) == 1
# Exit the first running_agent_server context, reopen the same staged directory.
# Recreate the SDK client with the new server URL/fixture credential.
after = restarted_client.threads.get_state(thread_id)["values"]
assert after["grants"] == before["grants"]
assert after["completed"] is True
~~~

Create the Thread using the internal SDK before first run. Add a second scenario that restarts while still pending, reads the same interrupt ID, then resumes. Verify duplicate/stale option submission is rejected at the public boundary, not accepted as a new run. Keep the same staged directory but never open the private persistence files. Record graceful-restart evidence separately from abrupt-process-loss evidence; do not infer the latter.

- [ ] **Step 6: Run all evidence levels and the unchanged legacy regression.**

~~~powershell
uv run pytest tests/agent/test_official_approval_compatibility.py tests/integration/test_phase0_grant_restart.py tests/agent/test_approval_hitl_integration.py -q
~~~

Gate 9 requires all evidence levels plus the actual Deep Agent middleware barrier test. Default async durability or a client-supplied grant is not an acceptable shortcut. Side effects already started before a crash remain result-unknown; no exactly-once claim.

Optional commit only with user authorization; stage the four exact files listed in this task after scoped diff review.

---

### Task 7: Prove assistant-ui Single and Parallel Interrupt Transport End to End

**Files:**

- Create: `apps/backend/agent-server/tests/fixtures/phase0_interrupt_agent.py`
- Create: `apps/backend/agent-server/tests/support/run_compatibility_browser.py`
- Modify: `apps/desktop/playwright.config.ts`, `apps/desktop/playwright.browser.config.ts`, `apps/desktop/tsconfig.json` (narrow fixture isolation)
- Modify: `apps/backend/agent-server/tests/fixtures/phase0.langgraph.json`
- Create: `apps/desktop/tests/fixtures/phase0-interrupt-ui/app/layout.tsx`
- Create: `apps/desktop/tests/fixtures/phase0-interrupt-ui/app/page.tsx`
- Create: `apps/desktop/tests/fixtures/phase0-interrupt-ui/next-env.d.ts`
- Create: `apps/desktop/tests/fixtures/phase0-interrupt-ui/next.config.ts`
- Create: `apps/desktop/tests/fixtures/phase0-interrupt-ui/tsconfig.json`
- Create: `apps/desktop/tests/e2e/compatibility/langchain-interrupts.spec.ts`
- Create: `apps/desktop/playwright.compatibility.config.ts`
- Modify: `apps/desktop/package.json`

**Interfaces:**

- Fixture page creates exactly one `useStreamRuntime` and one `AssistantRuntimeProvider` for graph `approval_compatibility`.
- Reads one pending interrupt with `useLangChainInterruptState`, all pending interrupts with `useLangChainInterrupts`, and result state with `useLangChainState`.
- Submits one response with `useLangChainRespond(payload)` and parallel responses once with `useLangChainRespondAll(responsesById)`.
- Host payload is exactly `{ interrupt_id, option_id }`, where `option_id ∈ {deny, once, thread}`; the fixture graph echoes it for verification and performs no tool or file action.
- This is an independent test app. It does not import or modify OpenDesign `MyAssistant`, Thread, Composer or future ApprovalPresentation.

- [ ] **Step 1: Create the failing Playwright expectations first.**

`langchain-interrupts.spec.ts` must include:

```typescript
for (const optionId of ["deny", "once", "thread"] as const) {
  test(`round-trips the ${optionId} host option through one interrupt`, async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "开始单项审批" }).click();
    await expect(page.getByTestId("single-interrupt-id")).not.toHaveText("");
    const interruptId = await page.getByTestId("single-interrupt-id").textContent();
    await page.getByRole("button", { name: optionId }).click();
    await expect(page.getByTestId("received-responses")).toContainText(
      JSON.stringify({ interrupt_id: interruptId, option_id: optionId }),
    );
  });
}

test("resumes every parallel interrupt in one respondAll call", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "开始并行审批" }).click();
  await expect(page.getByTestId("pending-count")).toHaveText("2");
  await page.getByRole("button", { name: "一次提交全部审批" }).click();
  await expect(page.getByTestId("pending-count")).toHaveText("0");
  await expect(page.getByTestId("received-count")).toHaveText("2");
});
```

Run before adding config/fixtures:

```powershell
pnpm exec playwright test --config playwright.compatibility.config.ts
```

Expected: FAIL because the compatibility config and servers do not exist.

- [ ] **Step 2: Implement the side-effect-free interrupt graph fixture.**

`phase0_interrupt_agent.py` uses `langgraph.types.interrupt` and a reducer-backed response list. Route `mode="single"` to one node; route `mode="parallel"` to two nodes in the same superstep:

```python
from __future__ import annotations

import operator
from typing import Annotated, Literal

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import interrupt


class InterruptState(MessagesState):
    mode: Literal["single", "parallel"]
    received_responses: Annotated[list[dict[str, object]], operator.add]


def approval_node(slot: str):
    def request_approval(_: InterruptState) -> dict[str, object]:
        response = interrupt(
            {
                "kind": "approval_required",
                "action_hash": f"phase0-{slot}",
                "allowed_options": ["deny", "once", "thread"],
                "grant_descriptor": {"display": f"fixture {slot}"},
            }
        )
        return {
            "messages": [AIMessage(content=f"received {slot}")],
            "received_responses": [{"slot": slot, "response": response}],
        }

    return request_approval


def route(state: InterruptState) -> str | list[str]:
    return "single" if state["mode"] == "single" else ["parallel_a", "parallel_b"]


builder = StateGraph(InterruptState)
builder.add_node("single", approval_node("single"))
builder.add_node("parallel_a", approval_node("parallel_a"))
builder.add_node("parallel_b", approval_node("parallel_b"))
builder.add_conditional_edges(START, route)
builder.add_edge("single", END)
builder.add_edge("parallel_a", END)
builder.add_edge("parallel_b", END)
graph = builder.compile()
```

The graph never interprets the answer as permission and never executes a tool; it exists solely to prove transport and parallel resume semantics.

Add the graph to the existing fixture-only config without changing the production config:

```json
"graphs": {
  "phase0_contract": "./phase0_contract_agent.py:make_graph",
  "approval_compatibility": "./phase0_interrupt_agent.py:graph"
}
```

- [ ] **Step 3: Create the isolated Next fixture with official hooks.**

In the fixture `page.tsx`:

```tsx
"use client";

import { AssistantRuntimeProvider, useAui } from "@assistant-ui/react";
import { Client } from "@langchain/langgraph-sdk";
import {
  useLangChainInterruptState,
  useLangChainInterrupts,
  useLangChainRespond,
  useLangChainRespondAll,
  useLangChainState,
  useLangChainSubmit,
  useStreamRuntime,
} from "@assistant-ui/react-langchain";
import { useState } from "react";

function CompatibilityProbe() {
  const aui = useAui();
  const interrupt = useLangChainInterruptState();
  const interrupts = useLangChainInterrupts();
  const respond = useLangChainRespond();
  const respondAll = useLangChainRespondAll();
  const submit = useLangChainSubmit();
  const received = useLangChainState<unknown[]>("received_responses", []);
  const [pending, setPending] = useState(false);

  const run = async (action: () => Promise<unknown> | unknown) => {
    setPending(true);
    try {
      await action();
    } finally {
      setPending(false);
    }
  };

  const start = async (mode: "single" | "parallel") => run(async () => {
    const { externalId } = await aui.threadListItem.initialize();
    if (!externalId) throw new Error("Thread initialization failed");
    await submit({
      messages: [{ role: "user", content: "phase0 " + mode }], mode,
    }, { threadId: externalId, durability: "sync" });
  });

  const answerOne = async (optionId: "deny" | "once" | "thread") => {
    if (!interrupt?.id) return;
    await run(() =>
      respond({ interrupt_id: interrupt.id, option_id: optionId }),
    );
  };

  const answerAll = async () =>
    run(() =>
      respondAll(
        Object.fromEntries(
          interrupts.flatMap((item, index) =>
            item.id
              ? [[item.id, { interrupt_id: item.id, option_id: index === 0 ? "once" : "thread" }]]
              : [],
          ),
        ),
      ),
    );

  return (
    <main>
      <button
        disabled={pending || interrupts.length > 0}
        onClick={() => void start("single")}
        type="button"
      >
        开始单项审批
      </button>
      <button
        disabled={pending || interrupts.length > 0}
        onClick={() => void start("parallel")}
        type="button"
      >
        开始并行审批
      </button>
      <output data-testid="pending-count">{interrupts.length}</output>
      <output data-testid="single-interrupt-id">{interrupt?.id ?? ""}</output>
      {(["deny", "once", "thread"] as const).map((optionId) => (
        <button
          disabled={pending || !interrupt?.id}
          key={optionId}
          onClick={() => void answerOne(optionId)}
          type="button"
        >
          {optionId}
        </button>
      ))}
      <button
        disabled={pending || interrupts.length < 2}
        onClick={() => void answerAll()}
        type="button"
      >
        一次提交全部审批
      </button>
      <output data-testid="received-count">{received.length}</output>
      <pre data-testid="received-responses">{JSON.stringify(received)}</pre>
    </main>
  );
}

const apiUrl = process.env.NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL!;
const defaultHeaders = {
  authorization: "Bearer " + process.env.NEXT_PUBLIC_PHASE0_UI_TOKEN!,
};
const client = new Client({ apiUrl, defaultHeaders });

export default function Page() {
  const runtime = useStreamRuntime({
    apiUrl,
    defaultHeaders,
    assistantId: "approval_compatibility",
    create: async () => ({
      externalId: (await client.threads.create({
        metadata: { graph_id: "approval_compatibility" },
      })).thread_id,
    }),
  });
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <CompatibilityProbe />
    </AssistantRuntimeProvider>
  );
}
```

The fixture renders no OpenDesign production component. Add this complete root shell:

```tsx
// app/layout.tsx
import type { ReactNode } from "react";

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
```

```typescript
// next.config.ts
import type { NextConfig } from "next";

const nextConfig: NextConfig = { reactStrictMode: true };
export default nextConfig;
```

Create next-env.d.ts with the standard next and next/image-types/global triple-slash references. Create this standalone tsconfig.json:
~~~json
{
  "compilerOptions": {
    "target": "ES2022", "lib": ["DOM", "ES2022"], "strict": true,
    "noEmit": true, "skipLibCheck": true, "esModuleInterop": true,
    "module": "ESNext", "moduleResolution": "Bundler",
    "jsx": "react-jsx", "resolveJsonModule": true, "isolatedModules": true,
    "types": ["node"], "plugins": [{"name": "next"}]
  },
  "include": ["next-env.d.ts", "app/**/*.ts", "app/**/*.tsx", ".next/types/**/*.ts", ".next/dev/types/**/*.ts"],
  "exclude": ["node_modules"]
}
~~~


- [ ] **Step 4: Let one test runner own the backend and an independent working directory.**

Do not create start_phase0_compatibility.ps1, and never clear tests/fixtures/.langgraph_api. The package script starts this Python runner; it uses Task 2's safe process-tree owner and TemporaryDirectory. Playwright owns only its Next fixture server.

Create tests/support/run_compatibility_browser.py in Agent Server:

~~~python
import os
from pathlib import Path
import shutil
import sys
import tempfile

AGENT_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = AGENT_ROOT.parents[2]
DESKTOP_ROOT = REPO_ROOT / "apps" / "desktop"
sys.path.insert(0, str(AGENT_ROOT))
from tests.support.agent_server_process import (
    running_agent_server, stage_fixture_application, run_owned_test_command,
)

def main():
    with tempfile.TemporaryDirectory(prefix="phase0-approval-") as directory:
        application = stage_fixture_application(
            Path(directory),
            fixture_root=AGENT_ROOT / "tests" / "fixtures",
            fixture_names=(
                "phase0_contract_agent.py", "phase0_http_app.py",
                "phase0_security.py", "phase0_interrupt_agent.py",
                "phase0_grant_agent.py",
            ),
            config_name="phase0.langgraph.json",
        )
        with running_agent_server(application, project_root=AGENT_ROOT) as server:
            env = dict(os.environ)
            for name in ("PHASE0_INTERNAL_TOKEN", "PHASE0_CONTROL_TOKEN"):
                env.pop(name, None)
            env["NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL"] = server.url
            env["NEXT_PUBLIC_PHASE0_UI_TOKEN"] = server.ui_token
            # No internal/control credential is exported to the browser.
            pnpm = shutil.which("pnpm.cmd" if os.name == "nt" else "pnpm")
            if pnpm is None:
                raise RuntimeError("pnpm is required")
            return run_owned_test_command(
                [pnpm, "exec", "playwright", "test",
                 "--config", "playwright.compatibility.config.ts"],
                cwd=DESKTOP_ROOT, env=env, timeout=300,
            )

if __name__ == "__main__":
    raise SystemExit(main())
~~~

The helper copies config_name to destination/langgraph.json and returns destination. A failed readiness/Playwright run must exit through the backend owner's finally cleanup. On KeyboardInterrupt/timeout also terminate and verify the runner-owned Playwright/Next descendant tree with the same PID + creation identity discipline; do not kill by port or name. Extend the Task 2 reusable owner to non-Agent test commands with explicit expected executable/args, not a general production process API.

Create the complete playwright.compatibility.config.ts:

~~~typescript
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e/compatibility",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:3001",
    channel: "chrome",
    serviceWorkers: "block",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "pnpm exec next dev tests/fixtures/phase0-interrupt-ui --hostname 127.0.0.1 --port 3001",
    cwd: ".",
    url: "http://127.0.0.1:3001",
    reuseExistingServer: false,
    env: {
      ...process.env,
      NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL: process.env.NEXT_PUBLIC_PHASE0_AGENT_SERVER_URL!,
      NEXT_PUBLIC_PHASE0_UI_TOKEN: process.env.NEXT_PUBLIC_PHASE0_UI_TOKEN!,
    },
  },
});
~~~

Exclude tests/e2e/compatibility/** from the existing playwright.config.ts / browser config so the ordinary suite does not discover a fixture that needs different servers. Add those exact configuration files to Task 7's Modify list. Use a dedicated test tsconfig with types node only; parent Desktop typecheck must not absorb fixture-generated .next outputs. Document and narrowly exclude tests/fixtures/phase0-interrupt-ui/.next/** from the parent tsconfig, never exclude production src.

Package script:
~~~json
"test:compatibility:approval": "uv run --project ../backend/agent-server python ../backend/agent-server/tests/support/run_compatibility_browser.py"
~~~

The server CORS configuration must allow exactly http://127.0.0.1:3001 and the required Authorization/content-type headers for this fixture. Test OPTIONS preflight without granting it API mutation authority. No wildcard production CORS is implied. Port 3001 conflict is reported; do not terminate its owner.

- [ ] **Step 5: Complete exact single and parallel assertions.**

For every single option, assert:

- the pending interrupt ID is present before answering;
- the exact `{ interrupt_id, option_id }` reaches graph state unchanged;
- only one HTTP run resume starts;
- pending controls disappear only after runtime state clears the interrupt.

For parallel mode, intercept run command requests and assert one `respondAll` resume request, two response-map keys, both exact payloads in graph state, and zero stranded interrupts. Do not emulate parallel behavior with sequential `respond` calls.

- [ ] **Step 6: Run compatibility E2E and production Desktop regressions.**

From `apps/desktop`:

```powershell
pnpm run test:compatibility:approval
pnpm test
pnpm run typecheck
pnpm run lint
```

Expected: compatibility Playwright tests PASS; existing Desktop unit/type/lint suites remain green. Then run the existing chat E2E separately:

```powershell
pnpm run test:e2e -- chat.spec.ts
```

Expected: current OpenDesign Thread/Composer flow is unchanged and PASS. If a user-owned port 3000 server exists, do not kill it; report the port conflict and rerun only after the owner frees it.

- [ ] **Step 7: Verify no product runtime duplication and optional commit checkpoint.**

```powershell
rg -n "useStreamRuntime|AssistantRuntimeProvider" src tests/fixtures/phase0-interrupt-ui
git diff --check -- apps/desktop apps/backend/agent-server/tests/fixtures
```

Expected: production still has its single runtime owner in `src/components/MyAssistant.tsx`; the only additional runtime exists under the isolated compatibility fixture.

If authorized:

```powershell
git add -- apps/backend/agent-server/tests/fixtures/phase0.langgraph.json apps/backend/agent-server/tests/fixtures/phase0_interrupt_agent.py apps/backend/agent-server/tests/support/run_compatibility_browser.py apps/desktop/tests/fixtures/phase0-interrupt-ui apps/desktop/tests/e2e/compatibility/langchain-interrupts.spec.ts apps/desktop/playwright.compatibility.config.ts apps/desktop/package.json
git commit -m "test(desktop): prove langchain interrupt transport"
```

---

### Task 8: Record the Accepted Architecture Only After All Gates Pass

**Files:**

- Create: `docs/architecture/adr/0003-project-workspace-api-ownership.md`
- Create: `docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md`
- Create: `docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md`
- Create: `docs/architecture/adr/0006-use-an-application-global-permission-profile.md`
- Modify: `docs/architecture/adr/README.md`
- Modify: `docs/architecture/target-architecture.md`
- Modify: `docs/architecture/target-api-server.md`
- Modify: `docs/development/testing.md`
- Modify: `docs/status.md`

**Interfaces:**

- ADR 0003 makes the future Business API authoritative for Project, Workspace binding, snapshot, lease and changeset apply; Thread/checkpoint remain Agent Server-owned.
- ADR 0004 selects official E2B as v1's only file/shell sandbox, one current generation per Project, with no LocalShell/custom Windows fallback.
- ADR 0005 defines local Workspace as fact source and `/workspace` as an untrusted run copy transferred through snapshot/changeset.
- ADR 0006 defines one application-global permission profile in Agent Server Store and Thread-scoped grants in checkpoints.
- Long-lived docs continue to say the product capability is not implemented; Phase 0 proves compatibility only.

- [ ] **Step 1: Draft all four ADRs as `Proposed` before final gate review.**

Each ADR uses the repository's `Context / Decision / Consequences / Status / 当前实现范围` format. Its status initially reads:

```text
Proposed — use actual execution date; acceptance requires every applicable Phase 0 gate in the linked Spec to pass.
```

Do not copy the entire Spec. Record stable ownership/security decisions and link to the exact compatibility tests that support them.

- [ ] **Step 2: Update target architecture without claiming current implementation.**

`target-architecture.md` must show:

```text
Desktop Frontend -> narrow Tauri folder intent -> Business API Project/Workspace
Desktop Frontend -> LangGraph SDK/HTTP -> Agent Server
Agent Server -> internal Business API snapshot/changeset -> local Workspace fact source
Agent Server -> official E2B SDK/AsyncE2BSandbox -> remote Linux /workspace
Agent Server -> standard MCP -> engineering software Providers
```

Remove any remaining target suggestion for a custom Windows Execution Host, ACL/Firewall/Job-based sandbox or LocalShell fallback. Preserve the separate future Provider lifecycle direction.

- [ ] **Step 3: Update target Business API ownership.**

In `target-api-server.md`, add the future `modules/projects` vertical slice and exact responsibilities: Project catalog, one primary Workspace binding, canonical path private storage, snapshots, single-writer lease, changeset revalidation and recoverable local apply. Explicitly exclude E2B credentials/lifecycle, LangGraph Thread/checkpoint, approval decision and model/tool execution.

- [ ] **Step 4: Record compatibility evidence without changing capability status.**

In `docs/status.md`, keep Project/Workspace, E2B production execution, global profile and new approval presentation as `未实现`. Add a narrow evidence row or note saying the locked official contracts passed Phase 0 and link to:

- `test_official_api_compatibility.py`;
- `test_phase0_server_contracts.py`;
- `test_e2b_backend_contract.py`;
- `test_official_approval_compatibility.py`;
- `test_e2b_sandbox.py` with explicit live date/account-bound limitation;
- `langchain-interrupts.spec.ts`.

Never turn fixture output into a claim that production E2B or Project behavior exists.

- [ ] **Step 5: Convert ADR status only from observed results.**

After all applicable tests pass:

```text
Accepted — 验收执行当天的日期（实施时填写，不预填）
```

If an applicable gate is red, leave the ADR `Proposed — blocked`, document the exact public contract that failed, and stop. Do not accept three ADRs while silently bypassing a failed dependency shared by the fourth.

- [ ] **Step 6: Register ADRs and validate documentation.**

Add rows 0003–0006 to `docs/architecture/adr/README.md`. Then run from repository root:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check -- docs
```

Expected: documentation gate PASS, all links resolve, dates/statuses are consistent, and no target statement is presented as current code.

- [ ] **Step 7: Optional commit checkpoint.**

If authorized:

```powershell
git add -- docs/architecture/adr/README.md docs/architecture/adr/0003-project-workspace-api-ownership.md docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md docs/architecture/adr/0006-use-an-application-global-permission-profile.md docs/architecture/target-architecture.md docs/architecture/target-api-server.md docs/development/testing.md docs/status.md
git commit -m "docs: accept project workspace sandbox boundaries"
```

---

### Task 9: Execute the Final Go/No-Go Audit and Freeze the Next-Phase Boundary

**Files:**

- Modify only if evidence changed: `docs/status.md`
- Modify only if a gate failed: `docs/architecture/adr/0003-project-workspace-api-ownership.md`
- Modify only if a gate failed: `docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md`
- Modify only if a gate failed: `docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md`
- Modify only if a gate failed: `docs/architecture/adr/0006-use-an-application-global-permission-profile.md`

**Interfaces:**

- Produces one final ten-row gate result in the implementation handoff, with command, observed result, limitation and go/no-go.
- Authorizes only the creation of the next implementation plan; it does not itself start Phase 1 code.
- Ensures no hosted E2B resource, local Agent Server process or compatibility Next server remains running.

- [ ] **Step 1: Run the complete non-live Agent Server verification.**

```powershell
Set-Location D:\AI\Opendesign\apps\backend\agent-server
uv lock --check
uv run pytest -q
```

Expected: all non-live tests PASS; only explicitly documented external/live markers SKIP.

- [ ] **Step 2: Run the paid E2B gate or mark it explicitly unavailable.**

With authorized credential and hosted usage:

```powershell
$env:RUN_E2B_LIVE_TESTS = "1"
uv run pytest tests/live/test_e2b_sandbox.py -m live_e2b -q
Remove-Item Env:RUN_E2B_LIVE_TESTS
```

Expected for a complete Phase 0: stable live cases PASS and exact test-owned resources are no longer running. Without a credential/credit, the live portions of Gates 5–8 remain 未验证, all four ADRs remain Proposed, and Phase 0 cannot be marked complete. Non-dependent Phase 0 local tests may continue, but no Phase 1–6 implementation is authorized.

- [ ] **Step 3: Run Desktop compatibility and existing regressions.**

```powershell
Set-Location D:\AI\Opendesign\apps\desktop
pnpm run test:compatibility:approval
pnpm test
pnpm run typecheck
pnpm run lint
pnpm run test:e2e -- chat.spec.ts
```

Expected: compatibility and existing chat flows PASS. Record any port or external-resource limitation literally; do not convert partial Playwright output into full E2E proof.

- [ ] **Step 4: Run repository documentation and diff gates.**

```powershell
Set-Location D:\AI\Opendesign
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
git status --short
git diff --cached --name-only
```

Expected: docs and whitespace gates PASS; no unrelated file is staged or modified.

- [ ] **Step 5: Verify forbidden implementations are still absent.**

```powershell
rg -n "langgraph_api|LocalShellBackend|FilesystemBackend|ExecutionHost|execution-host|sandbox-setup|update_network" apps/backend/agent-server/app apps/desktop/src apps/desktop/src-tauri
rg -n "useStreamRuntime|AssistantRuntimeProvider" apps/desktop/src
```

Expected: no new private API, local execution fallback, custom Windows sandbox or assumed dynamic-network implementation. Existing intentional historical references must be classified rather than mass-deleted. Production Desktop still has one `useStreamRuntime`/`AssistantRuntimeProvider` owner.

- [ ] **Step 6: Produce the final gate table and stop at the boundary.**

The handoff table has exactly these columns:

| Gate | Evidence command/test | Observed result | Limitation | Decision |
| --- | --- | --- | --- | --- |
| 1–10 | one row per Spec §25 gate | PASS/FAIL/未验证 | exact external or scope limit | GO/NO-GO |

Rules:

- Any mandatory FAIL leaves Phase 0 incomplete and blocks Phase 1–6 production implementation; independent Phase 0 diagnostics may continue.
- Any mandatory gate 未验证 prevents Phase 0 completion and Phase 1–6 production implementation. Optional beta pause/network-update diagnostics do not count as mandatory gates.
- Gate 10 failure keeps Phase 0 incomplete; it never authorizes a second production runtime or AI SDK approval protocol.
- Passing Phase 0 authorizes writing the Phase 1 plan only. It does not authorize implementation of Phase 1–6 in the same change.
- The next plan must be `Project business vertical slice` (Phase 1). Phase 2–6 each receive their own plan after the preceding acceptance gate; do not combine all subsystems into one oversized implementation change.

- [ ] **Step 7: Optional final checkpoint.**

If authorized and Task 9 changed only evidence/status files:

```powershell
git add -- docs/status.md docs/architecture/adr/0003-project-workspace-api-ownership.md docs/architecture/adr/0004-use-project-scoped-e2b-sandboxes.md docs/architecture/adr/0005-use-workspace-snapshots-and-changesets.md docs/architecture/adr/0006-use-an-application-global-permission-profile.md
git commit -m "docs: record phase zero compatibility decision"
```

Do not commit an empty checkpoint and do not stage the source Spec unless the user separately authorizes it.

## Plan Completion Criteria

- All ten Spec §25 gates have reproducible evidence and an explicit decision.
- Candidate dependencies are exact, locked, importable, and pass the complete current Agent Server suite.
- Graph factory context, public Thread metadata and Store namespace are proven on a real local Agent Server without private imports.
- Async E2B unit contracts and opt-in hosted lifecycle/network tests are distinguished; mock success is never labeled real isolation.
- Official middleware/HITL/checkpoint behavior supports the future host adapter without inventing unsupported decision types.
- Current assistant-ui runtime round-trips `deny/once/thread` and resolves parallel interrupts with one `respondAll` call in an isolated real-browser fixture.
- Four ADRs and target documents describe stable ownership, while `docs/status.md` still labels unimplemented product capabilities honestly.
- No production Project, Workspace, E2B, approval UI or custom Windows sandbox code was added.
- No E2B sandbox or test-owned local process remains running.
- The repository is ready for a separate Phase 1 implementation plan, not Phase 1 implementation itself.
