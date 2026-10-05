# create_deep_agent(...) 参数适配层

最后核实：2026-09-12

app/agent/params/ 将 OpenDesign 当前 Agent configuration 映射到官方 Deep Agents create_deep_agent(...) keyword argument。assembly.py 只收集 factory output；coverage.py 是官方 signature 和当前 ownership 的可执行清单。本 package 不是 product workflow router、domain selector、connector framework 或 custom runtime。

## 覆盖分组

| 状态 | 参数 | 含义 |
| --- | --- | --- |
| active | model、tools、system_prompt、middleware、subagents、skills、memory、permissions、backend、context_schema | assembly.py 传入所属 adapter 产生的 value，这些名称组成 ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES。 |
| omitted_default | interrupt_on、response_format、state_schema、debug、name、cache | assembly 故意省略并依赖官方 behavior。dynamic per-batch approval 使 static top-level interrupt_on 不安全；approval middleware 提供自己的 state schema。 |
| runtime_owned | checkpointer、store | LangGraph Agent Server 拥有 production provisioning；application assembly 不传它们。 |

validate_assembled_params(...) 拒绝 unknown、missing-active 和 unexpected kwargs。只有 10 个 active parameter 拥有物理目录；omitted_default 与 runtime_owned 参数只登记在 coverage.py，不创建空目录或返回 None 的 factory。

目录深度最多为 `params/<parameter>/<feature>/<module>.py`。每个 active parameter 目录通过 `factory.py` 暴露唯一 parameter 构造入口；复杂实现只允许增加一层 feature package，例如 `middleware/runtime/`、`middleware/approval/` 和 `subagents/knowledge_researcher/`。不得创建 `common/`、`shared/`、`utils/` 或 `services/` 等横向抽象。

## 维护规则

- 新行为必须放在官方 parameter extension point 内；不得增加平行 configuration model、streaming protocol、state machine、workflow router 或 Provider lifecycle layer。
- assembly.py 保持 synchronous，只做 kwargs collection/validation。
- assembly.py 是唯一 kwargs aggregation point；其他模块不得拼装 create_deep_agent 参数字典。
- parameter __init__.py 仅作 import facade；schema、policy、factory 与 implementation detail 放在具体 module。
- 优先使用官方 LangChain、LangGraph、Deep Agents 与 langchain.mcp.MCPAdapter abstraction。
- runtime MCP discovery 由 graph factory 的 run scope 负责，经显式 immutable PluginToolCatalog 传入 assembly；middleware 只负责现有审批与模型/工具策略。不得 static register Provider tool、import Provider Python package 或读取旧 MCP config。Host 描述在 params 外验证严格 loopback endpoint 与 generation bearer；raw credential 不进入 graph state。
- checkpoint/Store lifecycle 归 Agent Server runtime；middleware 可消费 runtime.store，但 Store 不可用时必须 fail closed。
- /skills/ 与 /memories/ mount 对 Agent 保持只读。

## 强制边界与验证

tests/agent/test_params.py、test_params_package_boundaries.py、test_agent_export.py、tests/test_langgraph_config.py 与 tests/agent/test_schemas.py 分别覆盖当前官方 signature、active kwargs、middleware order、runtime-owned omission、active-only package shape、最大目录深度、graph export 与 strict Runtime Context。

~~~powershell
cd apps/backend/agent-server
uv run python -m pytest -q tests/agent/test_params.py tests/agent/test_params_package_boundaries.py tests/agent/test_agent_export.py tests/test_langgraph_config.py tests/agent/test_schemas.py
~~~
