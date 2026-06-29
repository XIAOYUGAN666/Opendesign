# 运行时模型选择实现计划

> **给 agentic workers：** 必须使用子技能 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans` 按任务逐项执行本计划。所有步骤使用 checkbox（`- [ ]`）跟踪。

**来源 Spec：** `docs/superpowers/specs/2026-06-29-runtime-model-selection-design.md`

**目标：** 使用 Deep Agents 官方 runtime context + LangChain `@wrap_model_call` middleware 实现运行时模型选择。前端只展示 5 个模型，新线程初始预选 `deepseek:deepseek-v4-flash`；服务端不做任何兜底默认模型。

**架构：** 前端继续以 `@assistant-ui/react-langchain` 作为 assistant-ui 和 LangGraph Agent Server 的连接层。模型选择必须被转成 LangGraph / Deep Agents runtime context，而不是让后端读取 `config.configurable`。后端先整改 `params/**/__init__.py` 包边界，让 `__init__.py` 只做 facade；随后使用 `@wrap_model_call` 装饰器定义 middleware，在每次模型调用时读取 `request.runtime.context.model`，用 `init_chat_model(model_name, **config)` 初始化模型，并通过 `request.override(model=model)` 覆盖本次调用。

**技术栈：** Python 3.11+、Deep Agents `create_deep_agent`、LangChain `@wrap_model_call`、`init_chat_model`、`langchain-openai`、`langchain-deepseek`、assistant-ui `@assistant-ui/react`、`@assistant-ui/react-langchain`、React、Vitest、pytest。

---

## 已确认决策

- 使用 `@wrap_model_call` decorator，不使用 class-based `AgentMiddleware` 作为本功能的目标实现形态。
- 用户模型选择通过 runtime context 进入后端；后端读取 `request.runtime.context.model`。
- 本地已有字段名是 `AgentRuntimeContext.model`，且 Deep Agents 官方示例也是 `Context(model=...)`，因此本计划使用 `model` 字段，不新增 `model_id` 字段。
- 保持 `@assistant-ui/react-langchain`，不迁移 `@assistant-ui/react-langgraph`。
- 前端只保留以下 5 个模型：
  - `openai:gpt-5.4-2026-03-05`
  - `openai:gpt-5.4-mini-2026-03-17`
  - `openai:gpt-5.4-nano-2026-03-17`
  - `deepseek:deepseek-v4-flash`
  - `deepseek:deepseek-v4-pro`
- 不增加 Auto / dynamic / 第 6 个选项。
- 前端新线程初始预选 `deepseek:deepseek-v4-flash`。
- 前端初始预选不是服务端 fallback。每次运行都必须显式携带模型选择。
- 服务端遇到缺失、非法或未启用模型时 fail fast。
- 暂不引入 harness profile 和 provider profile。
- `apps/agent-server/app/agent/params/**/__init__.py` 只允许做包初始化和对外接口 re-export，不允许承载函数、schema、factory、prompt、policy 或模型选择逻辑。
- `apps/agent-server/app/agent/params/` 顶层目录继续按 `create_deep_agent(...)` 参数名一一对应，不改成按 provider、技术层或业务域重新分组。
- `params/assembly.py` 只负责收集各参数目录的 factory 输出并组装参数字典，不承载模型选择、中间件排序、工具注册或 prompt 拼接逻辑。
- 每个已启用参数目录优先使用 `factory.py` 作为标准出口，返回最终传给 `create_deep_agent` 的参数值。
- 参数目录内部按“一个可独立理解、独立测试、独立替换的组件一个文件”拆分，不机械执行一个 class 一个文件，也不把所有内容长期塞进单个文件。
- 暂未启用或暂不传给 `create_deep_agent` 的参数目录可以只保留空 facade，不提前创建无意义 factory。
- 在 `D:/AI/Opendesign/apps/agent-server/app/agent/params/README.md` 增加本地维护说明，作为以后扩展参数目录、组件文件和子包时的第一参考。

## 文件结构与职责

### params 目录总体约定

`D:/AI/Opendesign/apps/agent-server/app/agent/params/` 是 Deep Agents `create_deep_agent` 的参数适配层。顶层目录必须保持和官方参数的对应关系：

```text
params/
  model/
  tools/
  system_prompt/
  middleware/
  subagents/
  skills/
  memory/
  permissions/
  backend/
  interrupt_on/
  response_format/
  state_schema/
  context_schema/
  checkpointer/
  store/
  debug/
  name/
  cache/
```

不同参数目录的内部组织按类型处理：

| 参数类型 | 代表目录 | 内部组织 |
| --- | --- | --- |
| 单值配置 | `name`、`debug`、`cache` | 启用时用 `factory.py`；未启用时保持空 facade |
| schema 类型 | `context_schema`、`state_schema`、`response_format` | `schema.py` + `__init__.py` 门面导出 |
| 列表或注册表 | `middleware`、`tools`、`subagents`、`skills`、`memory`、`permissions` | `factory.py` + 组件文件 |
| 状态资源 | `backend`、`checkpointer`、`store`、`cache` | `factory.py` + 官方实现适配 |
| 策略文本 | `system_prompt`、`interrupt_on`、`permissions` | `prompt.py` / `policy.py` + `factory.py` |
| 模型体系 | `model` | `types.py`、`catalog.py`、`selection.py`、`factory.py` |

`middleware/` 的目标形态：

```text
middleware/
  __init__.py          # 只 re-export create_middleware_param
  factory.py           # 决定 middleware 顺序并返回 list
  runtime_model.py     # @wrap_model_call 动态模型选择
  missing_mcp_config.py
```

只有当某个 middleware 自身增长到需要多个 helper、schema、config 或 fixture 时，才升级为子包，例如：

```text
middleware/
  runtime_model/
    __init__.py
    switcher.py
    config.py
```

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/README.md`
  - 说明 `params/` 的定位、分类、职责边界和扩展方式。
  - 作为以后新增 middleware、tool、subagent、schema、backend/store/checkpointer/cache、模型/provider 时的本地维护入口。

- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/modelCatalog.ts`
  - 维护前端五模型目录。
  - 把 UI 初始模型常量从 `DEFAULT_MODEL_ID` 改成 `INITIAL_MODEL_ID`。
  - 输出运行时上下文所需的 `{ model, reasoning_effort? }` 数据。

- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
  - 新线程或无效历史值使用 `INITIAL_MODEL_ID`。
  - 保持 per-thread `last_model` 持久化。
  - 模型或 reasoning effort 变化时继续更新 composer/run config。

- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx`
  - 确保 `ThreadModelSelector` 产生的模型选择最终进入 LangGraph submit 的 runtime context。
  - 如果当前 `@assistant-ui/react-langchain` 版本没有官方 context 透传能力，优先使用官方 adapter/transport 扩展点或升级官方包；不能把后端改成读取 `config.configurable` 作为主路径。

- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/modelCatalog.test.ts`
  - 断言五模型 allowlist。
  - 断言初始模型是 `deepseek:deepseek-v4-flash`。
  - 断言模型选择数据保持 runtime context 形态。

- 修改：`D:/AI/Opendesign/apps/desktop-host/src/test/modelSelection.test.ts`
  - 保持现有重复 canary 与 `modelCatalog.test.ts` 对齐。

- 修改：`D:/AI/Opendesign/apps/desktop-host/src/test/ThreadModelSelector.test.tsx`
  - 断言新线程预选 `deepseek:deepseek-v4-flash`。
  - 断言 DeepSeek 模型不发送 reasoning effort。
  - 断言 OpenAI 模型仍发送支持的 reasoning effort。

- 修改：`D:/AI/Opendesign/apps/agent-server/app/settings.py`
  - 移除运行时默认模型语义。
  - 默认启用模型改成五模型 allowlist。
  - 按启用模型 provider 判断需要哪些 API key。

- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/context_schema/__init__.py`
  - 只 re-export `AgentRuntimeContext`。

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/context_schema/schema.py`
  - 定义 `AgentRuntimeContext`。
  - `model` 继续保持可选，避免其他 middleware 构造部分 context 时被阻塞。
  - 是否必须选择模型由 runtime model middleware 强制。

- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/__init__.py`
  - 只 re-export model 包公共 API。

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/types.py`
  - 定义 `ModelId` 和 `ReasoningEffort`。

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/catalog.py`
  - 集中维护五模型 allowlist、`BOOTSTRAP_MODEL_ID`、OpenAI reasoning effort 能力表。

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/factory.py`
  - 放 `create_model()` 和 `create_model_param()`。
  - 保留 `init_chat_model` 模型构造函数。

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/selection.py`
  - 放 `ModelSelection`、`ModelSelectionError`、`resolve_model_selection()`。
  - 移除 `DEFAULT_MODEL_ID` fallback 语义。

- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/runtime_model.py`
  - 删除 class-based `RuntimeModelMiddleware` 目标实现。
  - 改为导出 `create_runtime_model_middleware(settings, logger)`。
  - factory 内部用 `@wrap_model_call` decorator 定义 `dynamic_model_switcher`。
  - middleware 从 `request.runtime.context.model` 读取模型选择。

- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/__init__.py`
  - 只 re-export `create_middleware_param`。

- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/factory.py`
  - 使用 `create_runtime_model_middleware(settings, logger)` 装配 middleware。

- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/assembly.py`
  - 仍向 `create_deep_agent` 传入一个 constructor bootstrap model。
  - bootstrap model 只满足构造参数，不参与运行时 fallback。

- 修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_models.py`
  - 用 fail-fast 测试替换 fallback 测试。
  - 增加 `@wrap_model_call` middleware 从 runtime context 读取模型选择的 canary。

- 修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_schemas.py`
  - 重命名误导性的 missing-model 测试，避免继续表达“服务端默认模型”。

- 修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_params.py`
  - 测试设置里移除 `default_model_id`。

- 新建或修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_params_package_boundaries.py`
  - 扫描 `params/**/__init__.py`，确保 `__init__.py` 只做 facade。

- 修改：`D:/AI/Opendesign/apps/agent-server/tests/settings/test_settings.py`
  - 更新设置测试，覆盖 provider key 要求和移除 `OPENDESIGN_DEFAULT_MODEL_ID`。

---

### 任务 0：params README 与子包 `__init__.py` 逻辑迁移

**文件：**
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/README.md`
- 新建或修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_params_package_boundaries.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/backend/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/backend/factory.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/cache/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/checkpointer/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/context_schema/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/context_schema/schema.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/debug/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/interrupt_on/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/interrupt_on/policy.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/memory/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/factory.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/types.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/catalog.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/factory.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/selection.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/name/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/permissions/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/permissions/factory.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/response_format/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/response_format/schema.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/skills/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/skills/paths.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/skills/factory.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/state_schema/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/store/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/subagents/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/subagents/factory.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/system_prompt/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/system_prompt/prompt.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/system_prompt/factory.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/tools/__init__.py`
- 新建：`D:/AI/Opendesign/apps/agent-server/app/agent/params/tools/factory.py`

- [ ] **步骤 1：创建 `params/README.md` 维护说明**

新建 `D:/AI/Opendesign/apps/agent-server/app/agent/params/README.md`：

````markdown
# params 目录维护说明

`params/` 是 Deep Agents `create_deep_agent(...)` 的参数适配层。这里的顶层目录按官方参数名组织，让 `assembly.py` 可以把每个目录产出的参数一一对应传给 `create_deep_agent`。

这个目录不是 provider 分层、技术层分层或业务域分层。新增能力时，先判断它最终对应 `create_deep_agent` 的哪个参数，再放入对应参数目录。

## 核心原则

- 顶层目录和 `create_deep_agent(...)` 参数名保持对应。
- `assembly.py` 只负责收集各参数目录的 factory 输出并组装参数字典。
- `__init__.py` 只做 package facade 和 public API re-export。
- 已启用参数目录优先用 `factory.py` 作为标准出口。
- 参数目录内部按“一个可独立理解、独立测试、独立替换的组件一个文件”拆分。
- 不机械执行一个 class 一个文件；文件是否拆分取决于职责是否独立。
- 暂未启用或暂不传给 `create_deep_agent` 的参数目录可以只保留空 facade。
- 优先使用 LangChain / LangGraph / Deep Agents 官方扩展点，不自研 agent runtime、tool 协议或模型路由协议。

## 参数目录分类

| 参数类型 | 代表目录 | 内部组织 |
| --- | --- | --- |
| 单值配置 | `name`、`debug`、`cache` | 启用时用 `factory.py`；未启用时保持空 facade |
| schema 类型 | `context_schema`、`state_schema`、`response_format` | `schema.py` + facade re-export |
| 列表或注册表 | `middleware`、`tools`、`subagents`、`skills`、`memory`、`permissions` | `factory.py` + 组件文件 |
| 状态资源 | `backend`、`checkpointer`、`store`、`cache` | `factory.py` + 官方实现适配 |
| 策略文本 | `system_prompt`、`interrupt_on`、`permissions` | `prompt.py` / `policy.py` + `factory.py` |
| 模型体系 | `model` | `types.py`、`catalog.py`、`selection.py`、`factory.py` |

## `__init__.py` 规则

允许：

- 模块 docstring。
- `from __future__ import annotations`。
- 从同包具体模块导入公共 API。
- `__all__ = [...]`。

禁止：

- 函数定义。
- class、dataclass、Pydantic model 定义。
- 业务常量、prompt 文本、policy 列表。
- factory 逻辑。
- provider、model、middleware 选择逻辑。
- 路径计算、环境读取、模型初始化、工具加载等带语义的执行逻辑。

示例：

```python
from __future__ import annotations

from app.agent.params.middleware.factory import create_middleware_param

__all__ = ["create_middleware_param"]
```

## 推荐目录形态

### middleware

`middleware/` 放额外追加到 Deep Agents 默认栈的 middleware。`factory.py` 负责排序和装配，具体 middleware 按独立组件拆文件。

```text
middleware/
  __init__.py
  factory.py
  runtime_model.py
  missing_mcp_config.py
```

当某个 middleware 自身增长到需要多个 helper、schema、config 或 fixture 时，再升级成子包：

```text
middleware/
  runtime_model/
    __init__.py
    switcher.py
    config.py
```

### tools

`tools/` 放传给 `tools=` 的项目工具。按来源或领域拆文件，例如：

```text
tools/
  __init__.py
  factory.py
  native.py
  mcp.py
```

`factory.py` 负责合并工具列表；`native.py` 放本地工具；`mcp.py` 放 MCP 工具加载和适配。

### subagents

`subagents/` 放传给 `subagents=` 的自定义 subagent 定义。默认用 `factory.py` 返回列表；当某个 subagent 有独立 prompt、tools 或 skills 时，为它创建单独文件。

```text
subagents/
  __init__.py
  factory.py
  researcher.py
  designer.py
```

### model

`model/` 是模型体系，不只是一份常量表。推荐拆分：

```text
model/
  __init__.py
  types.py
  catalog.py
  selection.py
  factory.py
```

- `types.py` 放 `ModelId`、`ReasoningEffort` 等类型。
- `catalog.py` 放模型 allowlist、bootstrap model 和模型能力表。
- `selection.py` 放运行时选择校验和错误类型。
- `factory.py` 放 `init_chat_model(...)` 构造逻辑。

## 新功能接入方式

新增 middleware：

1. 在 `middleware/<name>.py` 实现 middleware 或 middleware factory。
2. 在 `middleware/factory.py` 决定顺序并加入返回列表。
3. 在测试中覆盖 middleware 是否进入 `create_deep_agent(..., middleware=[...])`。

新增 tool 来源：

1. 在 `tools/<source_or_domain>.py` 放加载和适配逻辑。
2. 在 `tools/factory.py` 合并到最终工具列表。
3. 保持工具名称、schema 和描述清晰，让模型能判断何时使用。

新增 subagent：

1. 在 `subagents/<name>.py` 放该 subagent 的定义。
2. 在 `subagents/factory.py` 返回该 subagent。
3. 如果 custom subagent 需要 skills，要显式配置；不要假设继承主 agent skills。

新增 schema：

1. 在对应目录的 `schema.py` 定义 schema。
2. `__init__.py` 只 re-export。
3. 避免 schema 反向导入 factory 或 runtime 逻辑。

新增 backend、store、checkpointer 或 cache：

1. 优先使用 Deep Agents / LangGraph 官方实现。
2. 在对应目录创建 `factory.py`。
3. 只把最终对象或 factory 传给 `create_deep_agent` 参数。

新增模型或 provider：

1. 先更新 `model/types.py` 和 `model/catalog.py`。
2. 在 `model/factory.py` 增加 provider 参数适配。
3. 在 `model/selection.py` 增加运行时选择校验。
4. 不增加服务端 runtime fallback。缺失、非法或未启用模型应 fail fast。

## 禁止事项

- 不在 `__init__.py` 放业务逻辑。
- 不在 `assembly.py` 写具体 provider、tool、middleware 或 prompt 逻辑。
- 不绕过 `create_deep_agent` 官方参数扩展点。
- 不自研前后端 streaming 协议来替代官方 assistant-ui / LangGraph 连接。
- 不把 runtime fallback/default model 混进运行时模型选择。
- 不让前端透传任意模型参数，例如 `api_key`、`base_url`、`temperature`、`timeout`。

## 执行前自检

新增或修改 `params/` 下代码前，先检查：

- 这个能力最终对应 `create_deep_agent` 的哪个参数？
- 该参数目录是否已经有清晰的 `factory.py` 出口？
- `__init__.py` 是否仍然只是 facade？
- 内部 import 是否避免了 facade 反向依赖和循环 import？
- 是否有测试覆盖参数装配和关键失败路径？
- 是否优先使用 LangChain / LangGraph / Deep Agents 官方架构？
````

- [ ] **步骤 2：写 `__init__.py` 边界失败测试**

新建或修改 `test_params_package_boundaries.py`：

```python
import ast
from pathlib import Path


PARAMS_ROOT = Path(__file__).resolve().parents[2] / "app" / "agent" / "params"


def test_params_init_files_are_facades_only() -> None:
    forbidden_nodes = (
        ast.FunctionDef,
        ast.AsyncFunctionDef,
        ast.ClassDef,
        ast.With,
        ast.AsyncWith,
        ast.For,
        ast.AsyncFor,
        ast.While,
        ast.If,
        ast.Try,
        ast.Raise,
    )
    allowed_assignment_targets = {"__all__"}

    for path in PARAMS_ROOT.rglob("__init__.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, forbidden_nodes):
                raise AssertionError(f"{path} contains executable logic: {type(node).__name__}")
            if isinstance(node, ast.Expr):
                if not isinstance(node.value, ast.Constant) or not isinstance(node.value.value, str):
                    raise AssertionError(f"{path} contains non-docstring expression")
            if isinstance(node, ast.Assign):
                target_names = {
                    target.id
                    for target in node.targets
                    if isinstance(target, ast.Name)
                }
                if not target_names <= allowed_assignment_targets:
                    raise AssertionError(f"{path} contains non-facade assignment: {target_names}")
```

新增 public API canary：

```python
def test_params_facades_keep_public_imports_stable() -> None:
    from app.agent.params import assemble_agent_params
    from app.agent.params.backend import create_backend_param
    from app.agent.params.context_schema import AgentRuntimeContext
    from app.agent.params.interrupt_on import create_interrupt_on
    from app.agent.params.middleware import create_middleware_param
    from app.agent.params.model import MODEL_IDS, create_model
    from app.agent.params.permissions import create_permissions_param
    from app.agent.params.response_format import AgentArtifact
    from app.agent.params.skills import SKILLS_DIR, SKILLS_MOUNT, create_skills_param
    from app.agent.params.subagents import create_subagents_param
    from app.agent.params.system_prompt import create_system_prompt_param
    from app.agent.params.tools import create_tools_param

    assert assemble_agent_params
    assert create_backend_param
    assert AgentRuntimeContext
    assert create_interrupt_on
    assert create_middleware_param
    assert MODEL_IDS
    assert create_model
    assert create_permissions_param
    assert AgentArtifact
    assert SKILLS_DIR
    assert SKILLS_MOUNT == "/skills/"
    assert create_skills_param
    assert create_subagents_param
    assert create_system_prompt_param
    assert create_tools_param
```

- [ ] **步骤 3：运行测试确认红灯**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests\agent\test_params_package_boundaries.py -q
```

预期：测试失败，因为当前多个 `params/**/__init__.py` 仍定义函数、class、schema 或业务常量。

- [ ] **步骤 4：迁移各子包逻辑到具体模块**

按以下规则迁移：

```text
backend/__init__.py            -> backend/factory.py
context_schema/__init__.py     -> context_schema/schema.py
interrupt_on/__init__.py       -> interrupt_on/policy.py
middleware/__init__.py         -> middleware/factory.py
model/__init__.py              -> model/types.py, model/catalog.py, model/factory.py, model/selection.py
permissions/__init__.py        -> permissions/factory.py
response_format/__init__.py    -> response_format/schema.py
skills/__init__.py             -> skills/paths.py, skills/factory.py
subagents/__init__.py          -> subagents/factory.py
system_prompt/__init__.py      -> system_prompt/prompt.py, system_prompt/factory.py
tools/__init__.py              -> tools/factory.py
```

以下目录目前不传给 `create_deep_agent` 或没有业务逻辑，先保持空 facade；等真正启用对应参数时，再按类型补 `factory.py` / `schema.py`：

```text
cache/__init__.py
checkpointer/__init__.py
debug/__init__.py
memory/__init__.py
name/__init__.py
state_schema/__init__.py
store/__init__.py
```

每个 `__init__.py` 最终只保留同类形态：

```python
from __future__ import annotations

from app.agent.params.some_package.some_module import PublicName

__all__ = ["PublicName"]
```

- [ ] **步骤 5：更新内部 imports**

内部模块优先从具体模块 import，避免 facade 反向依赖：

```python
from app.agent.params.model.types import ModelId, ReasoningEffort
from app.agent.params.model.catalog import MODEL_IDS
from app.agent.params.model.factory import create_model
from app.agent.params.context_schema.schema import AgentRuntimeContext
```

外部使用方可以继续从 facade import：

```python
from app.agent.params.model import MODEL_IDS, create_model
from app.agent.params.context_schema import AgentRuntimeContext
```

- [ ] **步骤 6：运行边界测试和现有参数测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests\agent\test_params_package_boundaries.py tests\agent\test_params.py -q
```

预期：`__init__.py` 边界测试通过，`create_deep_agent` 参数装配测试仍通过。

### 任务 1：前端 runtime context 透传能力确认

**文件：**
- 读取：`D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx`
- 读取：`D:/AI/Opendesign/apps/desktop-host/node_modules/@assistant-ui/react-langchain/dist/useStreamRuntime.d.ts`
- 读取：`D:/AI/Opendesign/apps/desktop-host/node_modules/@langchain/langgraph-sdk/dist/types.d.ts`

- [ ] **步骤 1：确认当前本地包行为**

运行：

```powershell
cd D:\AI\Opendesign
Select-String -Path 'apps\desktop-host\node_modules\@assistant-ui\react-langchain\dist\useStreamRuntime.js' -Pattern 'runConfigToSubmitOptions|configurable|context' -Context 1,2
Select-String -Path 'apps\desktop-host\node_modules\@langchain\langgraph-sdk\dist\types.d.ts' -Pattern 'context\?:' -Context 1,2
```

预期：能确认当前 `@assistant-ui/react-langchain` 是否只把 `runConfig.custom` 转为 `config.configurable`，以及底层 LangGraph run payload 是否支持 `context`。

- [ ] **步骤 2：记录实现路径**

如果当前官方包已经支持 runtime context 透传，则使用该路径。

如果当前官方包不支持，则先尝试升级官方包版本并复查：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm view @assistant-ui/react-langchain version
npm view @langchain/react version
npm view @langchain/langgraph-sdk version
```

如果升级后的官方包仍不支持 runtime context 透传，则停止实施并回到用户讨论。不能把后端改成读取 `config.configurable` 来绕过这个要求。

---

### 任务 2：后端无 fallback 的红灯测试

**文件：**
- 修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_models.py`

- [ ] **步骤 1：写失败测试**

在 `test_models.py` 中移除 `DEFAULT_MODEL_ID` import，并用下面两个测试替换现有 fallback 测试：

```python
def test_missing_selection_is_rejected_without_fallback() -> None:
    with pytest.raises(ValueError, match="Runtime model selection is required"):
        resolve_model_selection(AgentRuntimeContext(), SETTINGS, logging.getLogger("test"))


def test_disabled_model_is_rejected_without_fallback(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    with pytest.raises(ValueError, match="disabled runtime model"):
        resolve_model_selection(
            AgentRuntimeContext(model="deepseek:deepseek-v4-pro"),
            SETTINGS,
            logging.getLogger("test"),
        )
    assert "model_selection_fallback" not in caplog.text
```

同时把 `test_model_ids_match_spec_order` 改成只断言 `MODEL_IDS`：

```python
def test_model_ids_match_spec_order() -> None:
    assert MODEL_IDS == (
        "openai:gpt-5.4-2026-03-05",
        "openai:gpt-5.4-mini-2026-03-17",
        "openai:gpt-5.4-nano-2026-03-17",
        "deepseek:deepseek-v4-flash",
        "deepseek:deepseek-v4-pro",
    )
```

- [ ] **步骤 2：运行测试确认红灯**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests\agent\test_models.py::test_missing_selection_is_rejected_without_fallback tests\agent\test_models.py::test_disabled_model_is_rejected_without_fallback -q
```

预期：两个测试都失败，因为当前代码仍会 fallback 到 `openai:gpt-5.4-mini-2026-03-17`。

---

### 任务 3：前端初始选择和 runtime context 数据形态的红灯测试

**文件：**
- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/modelCatalog.test.ts`
- 修改：`D:/AI/Opendesign/apps/desktop-host/src/test/modelSelection.test.ts`
- 修改：`D:/AI/Opendesign/apps/desktop-host/src/test/ThreadModelSelector.test.tsx`

- [ ] **步骤 1：写 catalog 失败测试**

在 `modelCatalog.test.ts` 和 `modelSelection.test.ts` 中，把 `DEFAULT_MODEL_ID` import 改成 `INITIAL_MODEL_ID`。

`modelCatalog.test.ts` 使用：

```ts
import { INITIAL_MODEL_ID, MODEL_OPTIONS, isModelId, modelRunConfig } from "./modelCatalog";
```

`src/test/modelSelection.test.ts` 使用：

```ts
import { INITIAL_MODEL_ID, MODEL_OPTIONS, modelRunConfig } from "../assistant/modelCatalog";
```

断言初始模型和 runtime context 数据：

```ts
expect(INITIAL_MODEL_ID).toBe("deepseek:deepseek-v4-flash");

expect(modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium")).toEqual({
  context: {
    model: "openai:gpt-5.4-mini-2026-03-17",
    reasoning_effort: "medium",
  },
});
```

- [ ] **步骤 2：写 selector 失败测试**

在 `ThreadModelSelector.test.tsx` 中修改第一个测试：

```tsx
it("preselects the initial model for a new thread and configures the composer", async () => {
  const { api, setRunConfig, updateCustom } = createSelectorApi({
    status: "new",
  });

  render(
    <ThreadModelSelectorView
      api={api}
      threadCustom={undefined}
      threadId="new-thread"
      threadStatus="new"
    />,
  );

  expect(screen.getByLabelText("Model")).toHaveValue("deepseek:deepseek-v4-flash");
  expect(screen.getByLabelText("Reasoning effort")).toHaveValue("medium");
  await waitFor(() => {
    expect(setRunConfig).toHaveBeenCalledWith(
      modelRunConfig("deepseek:deepseek-v4-flash"),
    );
  });
  expect(updateCustom).not.toHaveBeenCalled();
});
```

- [ ] **步骤 3：运行测试确认红灯**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/assistant/modelCatalog.test.ts src/test/modelSelection.test.ts src/test/ThreadModelSelector.test.tsx
```

预期：测试失败，因为当前代码仍导出 `DEFAULT_MODEL_ID`，初始模型还是 OpenAI mini。

---

### 任务 4：后端 settings 移除运行时默认模型

**文件：**
- 修改：`D:/AI/Opendesign/apps/agent-server/app/settings.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/tests/settings/test_settings.py`

- [ ] **步骤 1：写 settings 失败测试**

用下面测试替换 `test_load_settings_requires_deepseek_key_only_when_enabled`：

```python
def test_load_settings_requires_keys_for_enabled_model_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("OPENDESIGN_ENABLED_MODEL_IDS", raising=False)

    with pytest.raises(MissingSettingsError) as exc_info:
        load_settings()

    assert exc_info.value.missing == ("DEEPSEEK_API_KEY",)
```

新增 OpenAI-only 本地开发测试：

```python
def test_load_settings_requires_only_openai_when_only_openai_models_are_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-openai")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.setenv("OPENDESIGN_ENABLED_MODEL_IDS", "openai:gpt-5.4-mini-2026-03-17")

    settings = load_settings()

    assert settings.enabled_model_ids == ("openai:gpt-5.4-mini-2026-03-17",)
    assert settings.deepseek_api_key == ""
```

在 `test_agent_settings_defaults_and_model_env` 中移除：

```python
monkeypatch.setenv("OPENDESIGN_DEFAULT_MODEL_ID", "openai:gpt-5.4-nano-2026-03-17")
assert settings.default_model_id == "openai:gpt-5.4-nano-2026-03-17"
```

- [ ] **步骤 2：运行 settings 测试确认红灯**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests\settings\test_settings.py -q
```

预期：测试失败，因为 settings 当前仍使用 `OPENDESIGN_ENABLE_DEEPSEEK`，并且仍暴露 `default_model_id`。

- [ ] **步骤 3：实现 settings 修改**

在 `settings.py` 中替换模型常量和 dataclass 模型字段：

```python
DEFAULT_ENABLED_MODEL_IDS = (
    "openai:gpt-5.4-2026-03-05",
    "openai:gpt-5.4-mini-2026-03-17",
    "openai:gpt-5.4-nano-2026-03-17",
    "deepseek:deepseek-v4-flash",
    "deepseek:deepseek-v4-pro",
)


@dataclass(frozen=True)
class Settings:
    deepseek_api_key: str
    openai_api_key: str
    tavily_api_key: str | None = None
    langsmith_api_key: str | None = None
    langsmith_project: str = "opendesign-agent-local"
    langsmith_endpoint: str | None = None
    langsmith_workspace_id: str | None = None
    enabled_model_ids: tuple[str, ...] = DEFAULT_ENABLED_MODEL_IDS
    model_timeout_seconds: float = 60.0
    model_max_retries: int = 2
```

把 `load_settings()` 改成根据启用模型 provider 判断必需 key：

```python
def load_settings() -> Settings:
    enabled_model_ids = _parse_csv_env("OPENDESIGN_ENABLED_MODEL_IDS", DEFAULT_ENABLED_MODEL_IDS)
    required: list[str] = []
    if any(model_id.startswith("openai:") for model_id in enabled_model_ids):
        required.append("OPENAI_API_KEY")
    if any(model_id.startswith("deepseek:") for model_id in enabled_model_ids):
        required.append("DEEPSEEK_API_KEY")

    missing = tuple(key for key in required if not os.getenv(key, "").strip())
    if missing:
        raise MissingSettingsError(missing)

    return Settings(
        deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        tavily_api_key=os.getenv("TAVILY_API_KEY") or None,
        langsmith_api_key=os.getenv("LANGSMITH_API_KEY") or None,
        langsmith_project=os.getenv("LANGSMITH_PROJECT") or "opendesign-agent-local",
        langsmith_endpoint=os.getenv("LANGSMITH_ENDPOINT") or None,
        langsmith_workspace_id=os.getenv("LANGSMITH_WORKSPACE_ID") or None,
        enabled_model_ids=enabled_model_ids,
    )
```

---

### 任务 5：后端模型解析和 `@wrap_model_call` middleware

**文件：**
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/model/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/runtime_model.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/middleware/__init__.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/app/agent/params/assembly.py`
- 修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_models.py`

- [ ] **步骤 1：写 `@wrap_model_call` 失败测试**

在 `test_models.py` 中新增：

```python
def test_runtime_model_middleware_reads_runtime_context_selection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = {"metadata": {}}

    class FakeModel:
        def __init__(self) -> None:
            self.bound_kwargs: dict[str, str] | None = None

        def bind(self, **kwargs):
            self.bound_kwargs = kwargs
            return ("bound-model", kwargs)

    fake_model = FakeModel()
    middleware = create_runtime_model_middleware(
        SETTINGS_WITH_OPENAI_GPT54,
        logging.getLogger("test"),
    )
    monkeypatch.setattr(runtime_model, "create_model", lambda model_id, settings: fake_model)
    monkeypatch.setattr(runtime_model, "get_config", lambda: config)

    class FakeRequest:
        runtime = Runtime(
            context=AgentRuntimeContext(
                model="openai:gpt-5.4-2026-03-05",
                reasoning_effort="low",
            )
        )

        def override(self, **kwargs):
            return kwargs

    def handler(request):
        return request

    result = middleware(FakeRequest(), handler)

    assert result == {"model": ("bound-model", {"reasoning_effort": "low"})}
    assert fake_model.bound_kwargs == {"reasoning_effort": "low"}
    assert config["metadata"]["context.model"] == "openai:gpt-5.4-2026-03-05"
    assert config["metadata"]["context.reasoning_effort"] == "low"
```

同时导入：

```python
from app.agent.params.middleware.runtime_model import create_runtime_model_middleware
```

- [ ] **步骤 2：实现模型解析**

在 `model/__init__.py` 中移除 `DEFAULT_MODEL_ID`，新增：

```python
BOOTSTRAP_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash"


class ModelSelectionError(ValueError):
    pass


def enabled_model_ids(settings: Settings) -> tuple[ModelId, ...]:
    return tuple(model for model in MODEL_IDS if model in settings.enabled_model_ids)


def create_model_param(*, settings: Settings) -> Any:
    return create_model(BOOTSTRAP_MODEL_ID, settings)
```

保留 `create_model()`，并增加 provider 固定参数：

```python
def create_model(model_id: ModelId, settings: Settings) -> Any:
    provider, model_name = model_id.split(":", maxsplit=1)
    kwargs: dict[str, Any] = {
        "timeout": settings.model_timeout_seconds,
        "max_retries": settings.model_max_retries,
    }
    if provider == "openai":
        kwargs["api_key"] = settings.openai_api_key
        kwargs["temperature"] = 0.2
    if provider == "deepseek":
        kwargs["api_key"] = settings.deepseek_api_key
        kwargs["temperature"] = 0.5
    return init_chat_model(f"{provider}:{model_name}", **kwargs)
```

把 `resolve_model_selection()` 替换为：

```python
def resolve_model_selection(
    context: AgentRuntimeContext,
    settings: Settings,
    logger: logging.Logger,
) -> ModelSelection:
    requested = context.model
    if requested is None:
        raise ModelSelectionError("Runtime model selection is required")

    enabled = enabled_model_ids(settings)
    if requested not in enabled:
        raise ModelSelectionError(f"Requested disabled runtime model: {requested}")

    effort = context.reasoning_effort
    allowed_efforts = OPENAI_EFFORTS.get(requested, set())
    if effort not in allowed_efforts:
        effort = None

    logger.info(
        "model_selection_resolved",
        extra={"requested_model": requested, "resolved_model": requested},
    )
    return ModelSelection(model=requested, reasoning_effort=effort)
```

- [ ] **步骤 3：实现 `@wrap_model_call` middleware factory**

把 `runtime_model.py` 改为：

```python
from __future__ import annotations

import logging
from typing import Callable

from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call
from langgraph.config import get_config

from app.agent.params.model import create_model, resolve_model_selection
from app.settings import Settings


def create_runtime_model_middleware(settings: Settings, logger: logging.Logger):
    @wrap_model_call
    def dynamic_model_switcher(
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        selection = resolve_model_selection(
            request.runtime.context,
            settings,
            logger,
        )
        model = create_model(selection.model, settings)
        metadata = get_config().setdefault("metadata", {})
        metadata["context.model"] = selection.model
        if selection.reasoning_effort is not None:
            metadata["context.reasoning_effort"] = selection.reasoning_effort
            if selection.reasoning_effort != "none":
                model = model.bind(reasoning_effort=selection.reasoning_effort)
        return handler(request.override(model=model))

    return dynamic_model_switcher
```

- [ ] **步骤 4：更新 middleware 装配**

在 `middleware/__init__.py` 中使用：

```python
from app.agent.params.middleware.runtime_model import create_runtime_model_middleware
```

返回：

```python
return [
    MissingMcpServerConfigMiddleware(configured_mcp_servers),
    create_runtime_model_middleware(settings, logger),
]
```

在 `assembly.py` 中移除 `create_enabled_model_catalog`，用：

```python
"model": create_model_param(settings=settings),
```

middleware 创建调用中移除 `models`。

- [ ] **步骤 5：运行后端聚焦测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests\agent\test_models.py tests\agent\test_params.py tests\settings\test_settings.py -q
```

预期：后端聚焦测试通过。

---

### 任务 6：前端模型目录、选择器和 runtime context 发送

**文件：**
- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/modelCatalog.ts`
- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/ThreadModelSelector.tsx`
- 修改：`D:/AI/Opendesign/apps/desktop-host/src/assistant/RuntimeProvider.tsx`

- [ ] **步骤 1：实现 model catalog 修改**

在 `modelCatalog.ts` 中把：

```ts
export const DEFAULT_MODEL_ID: ModelId = "openai:gpt-5.4-mini-2026-03-17";
```

替换为：

```ts
export const INITIAL_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash";
```

保持 `modelRunConfig()` 的目标形态为 runtime context：

```ts
export function modelRunConfig(model: ModelId, reasoning_effort?: ReasoningEffort) {
  return {
    context: {
      model,
      ...(reasoning_effort ? { reasoning_effort } : {}),
    },
  } as const;
}
```

- [ ] **步骤 2：实现 selector 修改**

在 `ThreadModelSelector.tsx` 中导入 `INITIAL_MODEL_ID`，并把无效历史值回退到 `INITIAL_MODEL_ID`。

- [ ] **步骤 3：实现 runtime context 透传**

在 `RuntimeProvider.tsx` 中确保发送给 LangGraph Agent Server 的 run payload 带有 runtime context。

如果当前 `@assistant-ui/react-langchain` 版本已经支持从 assistant-ui run config 透传 `context`，直接使用官方能力。

如果当前版本不支持，优先升级官方包。升级后仍不支持时停止实施并回到用户讨论，不允许把后端主逻辑改成读取 `config.configurable`。

- [ ] **步骤 4：运行前端聚焦测试**

运行：

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/assistant/modelCatalog.test.ts src/test/modelSelection.test.ts src/test/ThreadModelSelector.test.tsx
```

预期：前端模型选择聚焦测试全部通过。

---

### 任务 7：runtime context schema 测试清理

**文件：**
- 修改：`D:/AI/Opendesign/apps/agent-server/tests/agent/test_schemas.py`

- [ ] **步骤 1：重命名误导性测试**

把：

```python
def test_runtime_context_uses_server_default_model_when_missing() -> None:
```

重命名为：

```python
def test_runtime_context_allows_partial_non_model_context() -> None:
```

保留断言：

```python
context = AgentRuntimeContext()
assert context.model is None
assert context.reasoning_effort is None
assert context.locale == "zh-CN"
```

---

### 任务 8：端到端验证

- [ ] **步骤 1：运行后端聚焦测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest tests\agent\test_models.py tests\agent\test_schemas.py tests\agent\test_params.py tests\settings\test_settings.py -q
```

- [ ] **步骤 2：运行前端聚焦测试**

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- src/assistant/modelCatalog.test.ts src/test/modelSelection.test.ts src/test/ThreadModelSelector.test.tsx
```

- [ ] **步骤 3：运行更大范围测试**

```powershell
cd D:\AI\Opendesign\apps\agent-server
python -m pytest -q
```

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
```

- [ ] **步骤 4：更新 graphify 图谱**

```powershell
cd D:\AI\Opendesign
graphify update .
```

- [ ] **步骤 5：检查最终 diff**

```powershell
cd D:\AI\Opendesign
git diff --stat
git status --short
```

---

## 验收标准

- 前端只展示 5 个模型选项。
- 不存在 Auto 或 dynamic 第 6 个选项。
- 前端新线程预选 `deepseek:deepseek-v4-flash`。
- 前端模型选择最终进入 runtime context。
- 后端 middleware 使用 `@wrap_model_call` decorator。
- 后端从 `request.runtime.context.model` 读取模型选择。
- 后端用 `init_chat_model(model_name, **config)` 动态构造模型。
- 后端在缺失模型选择时 fail fast。
- 后端在所选模型未启用时 fail fast。
- 后端不记录或执行 `model_selection_fallback`。
- Harness profiles 和 provider profiles 不启用。
- `params/**/__init__.py` 只做 facade，边界测试通过。
- 聚焦后端和前端测试通过。

## 执行交接

计划已保存到 `docs/superpowers/plans/2026-06-29-runtime-model-selection.md`。

两个执行选项：

1. **Subagent-Driven**：每个任务派发一个新的 subagent，任务间 review，迭代更快。
2. **Inline Execution**：在当前会话内按上面的 checklist 执行，并在后端、前端聚焦测试后设置检查点。
