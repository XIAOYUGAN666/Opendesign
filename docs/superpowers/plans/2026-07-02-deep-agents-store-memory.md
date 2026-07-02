# Deep Agents Store Memory 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**目标:** 在 OpenDesign Agent Server 中启用 Deep Agents 官方 `memory=["/memories/AGENTS.md"]`，并通过 `CompositeBackend` 将 `/memories/` 路由到 LangGraph `StoreBackend`。

**架构:** `params/` 继续只作为 `create_deep_agent(...)` 官方参数适配层。默认 backend 保持 `StateBackend()`，`/skills/` 继续路由到版本化磁盘目录，`/memories/` 路由到 runtime-owned LangGraph Store；当前原型阶段只确定 memory 路径和后端，不初始化 `/memories/AGENTS.md`，不新增 bootstrap 脚本，也不实现自动记忆总结。

**技术栈:** Python 3.12、Deep Agents 0.6.10、LangGraph Agent Server、pytest、uv。

---

## 范围与文件结构

**创建文件**

- `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\constants.py`：集中保存 memory 虚拟路径和 Store namespace。
- `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\factory.py`：返回 `create_deep_agent(...)` 的 `memory` 参数值。

**修改文件**

- `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\__init__.py`：保持 facade 规则，只 re-export public API。
- `D:\AI\Opendesign\apps\agent-server\app\agent\params\backend\factory.py`：增加 `/memories/` 到 `StoreBackend` 的 route。
- `D:\AI\Opendesign\apps\agent-server\app\agent\params\assembly.py`：传入 `memory=create_memory_param()`，不传入 `store`。
- `D:\AI\Opendesign\apps\agent-server\app\agent\params\coverage.py`：`memory` 改为 active，`store` 继续 runtime-owned。
- `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params.py`：覆盖 memory 参数、Store route、namespace、未传入 store。
- `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params_package_boundaries.py`：覆盖 memory facade 可导入。
- `D:\AI\Opendesign\docs\architecture\windows-desktop-agent-core-loop.md`：同步当前实现状态。
- `D:\AI\Opendesign\docs\superpowers\specs\2026-07-02-deep-agents-backend-memory-design.md`：同步为“不初始化 memory 内容”的设计。

**关键实现约束**

- Agent 看到的 memory 路径固定为 `/memories/AGENTS.md`。
- Store namespace 固定为 `("opendesign", "personal", "memories")`。
- 当前实现不向 Store 写入初始 item；缺失 `/memories/AGENTS.md` 在原型阶段是可接受状态。
- 主 graph assembly 不传入 `store`；`StoreBackend` 在 Agent Server graph 执行时从 LangGraph runtime 获取 store。
- `/skills/**` 继续 deny write；不要新增 `/memories/**` deny rule。
- 不新增 `scripts/bootstrap_memory.py`、不创建 repo 磁盘文件 `memories\AGENTS.md`、不手动编辑 `.langgraph_api`。

---

### Task 1: 增加 Memory 参数常量和 Factory

**Files:**

- Create: `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\constants.py`
- Create: `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\factory.py`
- Modify: `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\__init__.py`
- Modify: `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params_package_boundaries.py`

- [ ] **Step 1: 写失败测试**

在 `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params_package_boundaries.py` 的 import 区增加：

```python
from app.agent.params.memory import (
    DEFAULT_MEMORY_PATH,
    MEMORY_STORE_NAMESPACE,
    MEMORIES_MOUNT,
    create_memory_param,
)
```

在 `test_params_public_facades_remain_importable()` 中、`create_middleware_param` 断言之后增加：

```python
    assert MEMORIES_MOUNT == "/memories/"
    assert DEFAULT_MEMORY_PATH == "/memories/AGENTS.md"
    assert MEMORY_STORE_NAMESPACE == ("opendesign", "personal", "memories")
    assert create_memory_param() == [DEFAULT_MEMORY_PATH]
```

- [ ] **Step 2: 运行测试并确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params_package_boundaries.py::test_params_public_facades_remain_importable
```

Expected: FAIL，错误包含 `cannot import name 'DEFAULT_MEMORY_PATH'` 或 `cannot import name 'create_memory_param'`。

- [ ] **Step 3: 写最小实现**

创建 `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\constants.py`：

```python
from __future__ import annotations


MEMORIES_MOUNT = "/memories/"
DEFAULT_MEMORY_PATH = f"{MEMORIES_MOUNT}AGENTS.md"
MEMORY_STORE_NAMESPACE = ("opendesign", "personal", "memories")
```

创建 `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\factory.py`：

```python
from __future__ import annotations

from app.agent.params.memory.constants import DEFAULT_MEMORY_PATH


def create_memory_param() -> list[str]:
    return [DEFAULT_MEMORY_PATH]
```

替换 `D:\AI\Opendesign\apps\agent-server\app\agent\params\memory\__init__.py` 为：

```python
from __future__ import annotations

from app.agent.params.memory.constants import (
    DEFAULT_MEMORY_PATH,
    MEMORIES_MOUNT,
    MEMORY_STORE_NAMESPACE,
)
from app.agent.params.memory.factory import create_memory_param

__all__ = [
    "DEFAULT_MEMORY_PATH",
    "MEMORIES_MOUNT",
    "MEMORY_STORE_NAMESPACE",
    "create_memory_param",
]
```

- [ ] **Step 4: 运行测试并确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params_package_boundaries.py::test_params_public_facades_remain_importable tests\agent\test_params_package_boundaries.py::test_params_init_files_are_facades_only
```

Expected: PASS。

- [ ] **Step 5: 提交本任务**

Run:

```powershell
cd D:\AI\Opendesign
git add apps\agent-server\app\agent\params\memory\constants.py apps\agent-server\app\agent\params\memory\factory.py apps\agent-server\app\agent\params\memory\__init__.py apps\agent-server\tests\agent\test_params_package_boundaries.py
git commit -m "feat(agent): add deep agents memory parameter"
```

---

### Task 2: 将 `/memories/` 路由到 StoreBackend

**Files:**

- Modify: `D:\AI\Opendesign\apps\agent-server\app\agent\params\backend\factory.py`
- Modify: `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params.py`

- [ ] **Step 1: 写失败测试**

在 `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params.py` 的 backend import 改为：

```python
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend, StoreBackend
```

在 imports 中增加：

```python
from app.agent.params.memory import MEMORY_STORE_NAMESPACE
```

将 `test_params_mount_disk_skills_through_official_backend()` 中 route 断言由：

```python
    assert set(backend.routes) == {"/skills/"}
```

替换为：

```python
    assert set(backend.routes) == {"/skills/", "/memories/"}
```

在 skills backend 断言之后增加：

```python
    memory_backend = backend.routes["/memories/"]
    assert isinstance(memory_backend, StoreBackend)
    assert memory_backend._store is None
    assert memory_backend._namespace(None) == MEMORY_STORE_NAMESPACE
```

- [ ] **Step 2: 运行测试并确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params.py::test_params_mount_disk_skills_through_official_backend
```

Expected: FAIL，错误显示 route set 只有 `"/skills/"`，没有 `"/memories/"`。

- [ ] **Step 3: 写最小实现**

替换 `D:\AI\Opendesign\apps\agent-server\app\agent\params\backend\factory.py` 为：

```python
from __future__ import annotations

from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend, StoreBackend

from app.agent.params.memory import MEMORIES_MOUNT, MEMORY_STORE_NAMESPACE
from app.agent.params.skills.paths import SKILLS_DIR, SKILLS_MOUNT


def create_backend_param() -> CompositeBackend:
    return CompositeBackend(
        default=StateBackend(),
        routes={
            SKILLS_MOUNT: FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True),
            MEMORIES_MOUNT: StoreBackend(namespace=lambda _runtime: MEMORY_STORE_NAMESPACE),
        },
    )
```

- [ ] **Step 4: 运行测试并确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params.py::test_params_mount_disk_skills_through_official_backend
```

Expected: PASS。

- [ ] **Step 5: 提交本任务**

Run:

```powershell
cd D:\AI\Opendesign
git add apps\agent-server\app\agent\params\backend\factory.py apps\agent-server\tests\agent\test_params.py
git commit -m "feat(agent): route deep agents memories to store backend"
```

---

### Task 3: 在 Assembly 和 Coverage 中启用 Memory

**Files:**

- Modify: `D:\AI\Opendesign\apps\agent-server\app\agent\params\assembly.py`
- Modify: `D:\AI\Opendesign\apps\agent-server\app\agent\params\coverage.py`
- Modify: `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params.py`

- [ ] **Step 1: 写失败测试**

在 `D:\AI\Opendesign\apps\agent-server\tests\agent\test_params.py` imports 中增加：

```python
from app.agent.params.memory import DEFAULT_MEMORY_PATH
```

在 `test_params_include_official_deep_agent_kwargs()` 中、`assert "skills" in params` 之后增加：

```python
    assert params["memory"] == [DEFAULT_MEMORY_PATH]
    assert "store" not in params
```

在同一个文件增加新的覆盖测试：

```python
def test_memory_param_is_active_and_store_is_runtime_owned() -> None:
    assert PARAMETER_COVERAGE["memory"].status == "active"
    assert PARAMETER_COVERAGE["memory"].passed is True
    assert PARAMETER_COVERAGE["store"].status == "runtime_owned"
    assert PARAMETER_COVERAGE["store"].passed is False
```

- [ ] **Step 2: 运行测试并确认失败**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params.py::test_params_include_official_deep_agent_kwargs tests\agent\test_params.py::test_memory_param_is_active_and_store_is_runtime_owned
```

Expected: FAIL，`params` 中没有 `memory`，并且 `PARAMETER_COVERAGE["memory"].status` 仍是 `omitted_default`。

- [ ] **Step 3: 写最小实现**

在 `D:\AI\Opendesign\apps\agent-server\app\agent\params\assembly.py` imports 中增加：

```python
from app.agent.params.memory import create_memory_param
```

在 `params` 字典中、`"skills": create_skills_param(),` 后增加：

```python
        "memory": create_memory_param(),
```

在 `D:\AI\Opendesign\apps\agent-server\app\agent\params\coverage.py` 中把 `memory` entry 替换为：

```python
    "memory": _entry(
        "memory",
        "active",
        "app.agent.params.memory",
        True,
        "Store-backed Deep Agents memory source path. Missing memory content is acceptable in the prototype.",
    ),
```

把 `store` entry 的 reason 替换为：

```python
        "LangGraph Agent Server runtime owns BaseStore provisioning; no app-defined store is passed.",
```

- [ ] **Step 4: 运行测试并确认通过**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params.py::test_params_include_official_deep_agent_kwargs tests\agent\test_params.py::test_memory_param_is_active_and_store_is_runtime_owned
```

Expected: PASS。

- [ ] **Step 5: 提交本任务**

Run:

```powershell
cd D:\AI\Opendesign
git add apps\agent-server\app\agent\params\assembly.py apps\agent-server\app\agent\params\coverage.py apps\agent-server\tests\agent\test_params.py
git commit -m "feat(agent): pass deep agents memory parameter"
```

---

### Task 4: 同步文档事实源

**Files:**

- Modify: `D:\AI\Opendesign\docs\architecture\windows-desktop-agent-core-loop.md`
- Modify: `D:\AI\Opendesign\docs\superpowers\specs\2026-07-02-deep-agents-backend-memory-design.md`

- [ ] **Step 1: 更新架构文档当前实现状态**

在 `D:\AI\Opendesign\docs\architecture\windows-desktop-agent-core-loop.md` 的“当前实现状态”段落中，把已落地 bullet 调整为包含 Store-backed memory 通道：

```markdown
- 已落地：`make_agent`、model allowlist/runtime context、native read-only context tools、runtime RFEM MCP discovery/execution middleware、FastMCP annotations-driven RFEM MCP HITL policy、Desktop/Tauri 可见工具展示和 FastMCP server-level visibility 控制、structured artifact schema、`CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(...), "/memories/": StoreBackend(...)})`、磁盘 `/skills/` 入口、Store-backed `/memories/AGENTS.md` memory 参数入口、一个 `context-researcher` subagent、mainline eval canary。
```

把预留或未完成 bullet 调整为：

```markdown
- 预留或未完成：更多产品/领域 Deep Agents skills 尚未创建；Knowledge/RAG 只有占位 tool；自动长期记忆总结和写入策略、初始 memory 内容 seed、生产 auth/authorization、多用户 memory isolation、用户自管理任意 skills、用户自管理任意 MCP server、remote MCP endpoints、per-session FastMCP visibility 和真实 RFEM E2E 仍需后续补齐。
```

在 `## Persistence` 段落后增加：

```markdown
长期 memory 在原型期通过 Deep Agents `memory=["/memories/AGENTS.md"]` 启用，并由 `CompositeBackend` 将 `/memories/` 路由到 LangGraph runtime-owned `StoreBackend`。当前只确定 memory 虚拟路径和 Store namespace，不初始化 `/memories/AGENTS.md` 内容，也不实现自动总结或静默写入。缺失 memory 文件在当前原型阶段是可接受状态；后续如果 Agent 通过文件工具写入 `/memories/AGENTS.md`，仍会遵守现有 `interrupt_on` 审批。
```

- [ ] **Step 2: 更新 spec 中的初始化决策**

在 `D:\AI\Opendesign\docs\superpowers\specs\2026-07-02-deep-agents-backend-memory-design.md` 中更新“初始 Memory 文件”和“实现范围”相关内容，替换为以下事实：

```markdown
当前阶段不初始化 `/memories/AGENTS.md` 内容。实现只启用 `memory=["/memories/AGENTS.md"]` 和 `/memories/` 到 `StoreBackend` 的路由；如果 Store 中没有对应文件，Agent 启动时等价于没有长期 memory 内容。

后续如果需要写入 memory，可以由 Agent 通过 Deep Agents 文件工具写 `/memories/AGENTS.md`，或由管理员通过 LangGraph SDK / Store API 写入。当前不新增 bootstrap script，不把 `.langgraph_api` 作为人工编辑接口，也不实现自动 memory 总结策略。
```

同时从 spec 的实现范围中移除这些要求：

```markdown
- 新增明确的 memory seed helper 或 bootstrap command，通过官方 Store API 为本地开发和测试写入初始 `/memories/AGENTS.md` 内容。
- 测试中应使用 `deepagents.backends.utils.create_file_data` seed store。
```

- [ ] **Step 3: 文档检查**

Run:

```powershell
Select-String -Path D:\AI\Opendesign\docs\architecture\windows-desktop-agent-core-loop.md,D:\AI\Opendesign\docs\superpowers\specs\2026-07-02-deep-agents-backend-memory-design.md -Pattern 'bootstrap_memory|scripts\\\\bootstrap|INITIAL_MEMORY_CONTENT|必须.*初始化|seed helper'
```

Expected: 不出现匹配项。

- [ ] **Step 4: 提交本任务**

Run:

```powershell
cd D:\AI\Opendesign
git add docs\architecture\windows-desktop-agent-core-loop.md docs\superpowers\specs\2026-07-02-deep-agents-backend-memory-design.md
git commit -m "docs(agent): document unseeded store memory prototype"
```

---

### Task 5: 聚焦验证、完整验证和 Graphify 更新

**Files:**

- No source edits beyond verification output review.

- [ ] **Step 1: 运行参数层聚焦测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q tests\agent\test_params.py tests\agent\test_params_package_boundaries.py
```

Expected: PASS。

- [ ] **Step 2: 运行 Agent Server 完整测试**

Run:

```powershell
cd D:\AI\Opendesign\apps\agent-server
uv run python -m pytest -q
```

Expected: PASS。

- [ ] **Step 3: 更新 graphify 索引**

Run:

```powershell
cd D:\AI\Opendesign
graphify update .
```

Expected: graphify update completes without reporting an empty graph or corrupt graph.

- [ ] **Step 4: 检查 Git 变更**

Run:

```powershell
cd D:\AI\Opendesign
git status --short
```

Expected: 只看到本计划涉及的代码、测试、文档和 graphify 输出变更；如果存在用户已有的无关变更，不要回滚。

- [ ] **Step 5: 最终提交**

如果 Task 1 到 Task 4 已经分别提交，跳过本步骤。若执行者选择单次提交，运行：

```powershell
cd D:\AI\Opendesign
git add apps\agent-server\app\agent\params\memory\constants.py apps\agent-server\app\agent\params\memory\factory.py apps\agent-server\app\agent\params\memory\__init__.py apps\agent-server\app\agent\params\backend\factory.py apps\agent-server\app\agent\params\assembly.py apps\agent-server\app\agent\params\coverage.py apps\agent-server\tests\agent\test_params.py apps\agent-server\tests\agent\test_params_package_boundaries.py docs\architecture\windows-desktop-agent-core-loop.md docs\superpowers\specs\2026-07-02-deep-agents-backend-memory-design.md
git commit -m "feat(agent): enable unseeded store-backed memory"
```

---

## 执行注意事项

- 不要修改 `D:\AI\Opendesign\apps\agent-server\langgraph.json` 添加 custom store；当前设计使用 Agent Server runtime-owned BaseStore。
- 不要新增 `scripts\bootstrap_memory.py`、`scripts\__init__.py` 或 `tests\agent\test_memory_bootstrap.py`。
- 不要创建 repo 磁盘文件 `memories\AGENTS.md`；`/memories/AGENTS.md` 是 Agent 可见的虚拟路径。
- 不要手动编辑 `D:\AI\Opendesign\apps\agent-server\.langgraph_api\store.pckl`。
- 不要把 `/memories/**` 加入 write deny；该 memory 路径后续应允许 Agent 在审批后写入。
- 不要移动 `D:\AI\Opendesign\apps\agent-server\skills`；它是版本化内置 skills 目录。

## 自检结果

- Spec 覆盖：backend route、memory 参数、StoreBackend namespace、runtime-owned store、skills 位置、不初始化 memory 内容、docs 更新和验证命令都有对应任务。
- 类型一致性：Agent 可见路径为 `DEFAULT_MEMORY_PATH="/memories/AGENTS.md"`；namespace 为 `tuple[str, str, str]`。
- 占位符扫描：计划中没有待填内容，所有新增文件、测试片段和命令都给出具体内容。
