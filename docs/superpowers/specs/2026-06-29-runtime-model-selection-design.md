# 运行时模型选择设计文档

日期：2026-06-29  
状态：待用户审阅  
范围：`apps/agent-server`、`apps/desktop-host`  
后续计划：`docs/superpowers/plans/2026-06-29-runtime-model-selection.md`

## 1. 背景

当前项目已经开始使用 LangChain 开源栈和 assistant-ui 搭建智能体运行主线，但模型选择还没有按目标形态完全跑通。现有代码已经包含五个目标模型 ID、`init_chat_model`、`RuntimeModelMiddleware` 和前端 `ThreadModelSelector`，但仍存在两个关键偏差：

- 后端仍有默认模型和 fallback 语义，缺失或禁用模型会回退到 OpenAI mini。
- 前端 `modelRunConfig()` 当前返回 `{ context: ... }`，但需要确认该值是否真的被 `@assistant-ui/react-langchain` 转发为 LangGraph runtime context。目标不是让后端读取 `config.configurable`，而是按 Deep Agents 官方文档把用户模型选择传入 runtime context。

本设计要把模型选择改成完全手动选择：前端可以预选初始值，但每次运行都必须显式携带模型；服务端只验证和执行选择，不替用户兜底。

## 2. 目标

本次设计要实现：

- 前端只展示 5 个模型：
  - `openai:gpt-5.4-2026-03-05`
  - `openai:gpt-5.4-mini-2026-03-17`
  - `openai:gpt-5.4-nano-2026-03-17`
  - `deepseek:deepseek-v4-flash`
  - `deepseek:deepseek-v4-pro`
- 不保留 Auto、dynamic 或第 6 个选项。
- 前端新线程初始预选 `deepseek:deepseek-v4-flash`。
- 初始预选只属于 UI 状态，不是服务端 fallback。
- 前端继续使用 `@assistant-ui/react-langchain` 连接本地 LangGraph Agent Server。
- 后端使用 LangChain / Deep Agents 官方架构：`create_deep_agent`、`context_schema`、`@wrap_model_call`、`ModelRequest`、`init_chat_model`。
- 后端运行时根据前端传入模型动态选择模型对象。
- 缺失、非法或未启用模型时服务端 fail fast，不改用其他模型。
- 在实现模型选择前，先整改 `apps/agent-server/app/agent/params/**/__init__.py` 的职责边界：`__init__.py` 只做包初始化和对外接口 re-export，不承载业务逻辑。
- 在 `apps/agent-server/app/agent/params/README.md` 增加长期维护说明，记录 `params` 目录的分类、职责、扩展方式和禁止事项。

## 3. 非目标

本次不做：

- 不迁移到 `@assistant-ui/react-langgraph`。
- 不新增自研前后端 streaming 协议。
- 不引入 harness profile。
- 不引入 provider profile。
- 不做模型自动路由、智能选择、成本优化器或动态推荐。
- 不实现模型能力探测、健康检查或 provider 自动降级。
- 不改造 Deep Agents 的主 harness、工具循环、filesystem、subagent 或 HITL 机制。

## 4. params 包边界与 __init__.py 规则

`apps/agent-server/app/agent/params/` 是 `create_deep_agent` 参数适配包。顶层子目录继续按 `create_deep_agent(...)` 的关键字参数命名，让组装层可以把每个目录产出的参数一一对应传给官方 harness。这个方向保留，不改成按技术层、provider 或功能域重新分组。

`params/assembly.py` 是唯一把各参数合并为 `create_deep_agent` 参数字典的地方。各参数目录内部负责生成自己的参数值，组装层不承载模型选择、工具注册、中间件排序、prompt 拼接等业务逻辑。

为了让包结构清晰、避免导入副作用和循环依赖，所有 `params/**/__init__.py` 必须只承担 facade 职责。

### 4.1 参数目录内部组织原则

每个参数目录遵循以下规则：

- `factory.py` 是该参数目录的标准出口，负责返回最终传给 `create_deep_agent` 的参数值，例如 `create_middleware_param()`、`create_tools_param()`、`create_backend_param()`。
- 不机械地要求“一个 class 一个文件”，也不允许把所有内容长期塞进一个大文件。
- 拆分标准是“一个可独立理解、独立测试、独立替换的组件一个文件”。
- 当某个组件本身增长到需要多个 helper、schema、config 或 fixture 时，才把它升级成子包。
- 未启用或暂未传给 `create_deep_agent` 的参数目录可以只保留空 facade，不提前创建无意义 factory。

示例：`middleware/` 中不同 middleware 通常应该拆成不同文件，`factory.py` 只负责排序和装配：

```text
middleware/
  __init__.py
  factory.py
  runtime_model.py
  missing_mcp_config.py
```

如果未来 `runtime_model` 自身变复杂，再升级为：

```text
middleware/
  runtime_model/
    __init__.py
    switcher.py
    config.py
```

### 4.2 参数目录类型分类

不同 `create_deep_agent` 参数的内部组织方式不同：

| 参数类型 | 代表目录 | 内部组织 |
| --- | --- | --- |
| 单值配置 | `name`、`debug`、`cache` | 启用时用 `factory.py` 即可；未启用时保持空 facade |
| schema 类型 | `context_schema`、`state_schema`、`response_format` | `schema.py` + `__init__.py` 门面导出 |
| 列表或注册表 | `middleware`、`tools`、`subagents`、`skills`、`memory`、`permissions` | `factory.py` + 组件文件 |
| 状态资源 | `backend`、`checkpointer`、`store`、`cache` | `factory.py` + 官方实现适配 |
| 策略文本 | `system_prompt`、`interrupt_on`、`permissions` | `prompt.py` / `policy.py` + `factory.py` |
| 模型体系 | `model` | `types.py`、`catalog.py`、`selection.py`、`factory.py` |

允许在 `__init__.py` 中出现：

- 模块 docstring。
- `from __future__ import annotations`。
- 从同包具体模块导入公共 API。
- `__all__ = [...]`。

禁止在 `__init__.py` 中出现：

- 函数定义。
- class / dataclass / Pydantic model 定义。
- 业务常量、prompt 文本、policy 列表。
- factory 逻辑。
- provider / model / middleware 选择逻辑。
- 路径计算、环境读取、模型初始化、工具加载等带语义的执行逻辑。

目标结构是：

```text
params/
  __init__.py                  # 只 re-export assemble_agent_params
  assembly.py
  coverage.py

  model/
    __init__.py                # re-export public model API
    types.py                   # ModelId, ReasoningEffort
    catalog.py                 # MODEL_IDS, BOOTSTRAP_MODEL_ID, OPENAI_EFFORTS
    factory.py                 # create_model, create_model_param
    selection.py               # ModelSelection, ModelSelectionError, resolve_model_selection

  context_schema/
    __init__.py                # re-export AgentRuntimeContext
    schema.py                  # AgentRuntimeContext

  middleware/
    __init__.py                # re-export create_middleware_param
    factory.py                 # create_middleware_param
    runtime_model.py           # @wrap_model_call dynamic_model_switcher factory
    missing_mcp_config.py

  backend/
    __init__.py                # re-export create_backend_param
    factory.py

  cache/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export create_cache_param

  checkpointer/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export create_checkpointer_param

  interrupt_on/
    __init__.py                # re-export create_interrupt_on
    policy.py                  # prefixes + create_interrupt_on

  debug/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export create_debug_param

  memory/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export create_memory_param

  name/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export create_name_param

  permissions/
    __init__.py                # re-export create_permissions_param
    factory.py

  skills/
    __init__.py                # re-export SKILLS_DIR, SKILLS_MOUNT, create_skills_param
    paths.py                   # SKILLS_DIR, SKILLS_MOUNT
    factory.py                 # create_skills_param

  state_schema/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export state schema

  store/
    __init__.py                # 暂未启用时保持空 facade；启用后 re-export create_store_param

  response_format/
    __init__.py                # re-export AgentArtifact 等 schema
    schema.py

  subagents/
    __init__.py                # re-export create_subagents_param
    factory.py

  system_prompt/
    __init__.py                # re-export create_system_prompt_param
    prompt.py                  # SYSTEM_PROMPT
    factory.py

  tools/
    __init__.py                # re-export create_tools_param
    factory.py
    mcp.py
    native.py
```

模型和 runtime context 的类型位置要避免循环依赖：

- `model/types.py` 定义 `ModelId` 和 `ReasoningEffort`。
- `context_schema/schema.py` 从 `model.types` 引入类型。
- `model/selection.py` 不从 `context_schema` 反向导入 Pydantic schema；它接收 `model` / `reasoning_effort` 值或小型结构，避免 `model -> context_schema -> model` 循环。
- 内部模块优先从具体模块导入，例如 `app.agent.params.model.types`，不要从 facade `app.agent.params.model` 反向导入。

测试层面需要增加一个架构边界测试，扫描 `apps/agent-server/app/agent/params/**/__init__.py` 的 AST，禁止 `FunctionDef`、`AsyncFunctionDef`、`ClassDef`、业务赋值和调用表达式副作用；同时保留 public API canary，确保外部仍可通过 facade import 到稳定接口。

### 4.3 params README 维护文档

需要在 `apps/agent-server/app/agent/params/README.md` 创建目录维护说明。这个 README 是代码目录内的常驻规则，不是一次性的方案文档。它面向后续维护者，说明如何在 `params/` 下分类、拆分、装配和扩展新功能。

README 必须覆盖：

- `params/` 的定位：Deep Agents `create_deep_agent(...)` 参数适配层。
- 顶层目录规则：目录名和官方参数名一一对应，不按 provider、技术层或业务域重组。
- `assembly.py` 职责：只收集各参数目录的 factory 输出并组装参数字典。
- `__init__.py` 职责：只做 package facade 和 public API re-export。
- `factory.py` 职责：作为已启用参数目录的标准出口，返回最终传给 `create_deep_agent` 的参数值。
- 参数目录分类表：单值配置、schema、列表/注册表、状态资源、策略文本、模型体系。
- 推荐文件形态：尤其是 `middleware/`、`tools/`、`subagents/`、`model/` 的拆分方式。
- 组件升级规则：默认一个独立组件一个文件；组件自身复杂后才升级为子包。
- 新功能接入方式：新增 middleware、tool、subagent、schema、backend/store/checkpointer/cache、模型/provider 时分别怎么落位。
- 禁止事项：不在 `__init__.py` 放逻辑，不在 `assembly.py` 放业务，不绕过官方 Deep Agents 参数和 middleware 扩展点，不引入运行时模型 fallback。
- 执行前自检 checklist：是否对应官方参数、是否有清晰 factory 出口、是否避免循环 import、是否有测试、是否符合官方架构。

README 的语气应是工程维护规范，避免写成产品说明或长篇教程；内容要足够具体，让新增参数或组件时能直接按规则落文件。

## 5. 官方架构依据

### 5.1 前端

项目继续使用 assistant-ui 官方运行时结构：

- `@assistant-ui/react` 负责 UI primitives、runtime、composer 状态。
- `@assistant-ui/react-langchain` 负责把 assistant-ui 连接到 LangChain / LangGraph 的 `@langchain/react` `useStream`。
- 前端必须让模型选择进入 LangGraph/Deep Agents runtime context。Deep Agents 官方示例是在调用 agent 时传入 `context=Context(model="...")`，随后在 `@wrap_model_call` middleware 中读取 `request.runtime.context.model`。

因此，前端不能把 `config.configurable` 当作模型选择的主路径。如果当前 `@assistant-ui/react-langchain` 版本没有直接暴露 runtime context 转发能力，实施时必须优先寻找官方支持的 adapter/升级路径；没有官方路径时需要停下来讨论，而不是在后端把 `configurable` 伪装成 runtime context。

目标运行时上下文形态是：

```ts
{
  context: {
    model: "deepseek:deepseek-v4-flash",
    reasoning_effort: undefined
  }
}
```

### 5.2 后端

后端继续走 LangChain / Deep Agents 官方路径：

- `create_deep_agent` 负责创建 agent harness。
- `context_schema` 描述运行时上下文结构。
- `@wrap_model_call` 装饰器 middleware 在模型调用前介入。
- middleware 从 `request.runtime.context` 读取模型选择。
- `init_chat_model("provider:model", **kwargs)` 构造 provider 模型。
- `request.override(model=model)` 覆盖本次模型调用。

这种设计不重写 agent loop，也不绕过 Deep Agents，只在官方 middleware 扩展点上做运行时模型选择。

## 6. 前端设计

### 6.1 模型目录

`apps/desktop-host/src/assistant/modelCatalog.ts` 继续作为前端模型目录的唯一来源。它只暴露五个模型，不包含 Auto / dynamic。

将当前 `DEFAULT_MODEL_ID` 改为 `INITIAL_MODEL_ID`，值为：

```ts
export const INITIAL_MODEL_ID: ModelId = "deepseek:deepseek-v4-flash";
```

命名改动是必要的：`DEFAULT_MODEL_ID` 容易表达“系统兜底默认模型”，而本需求只允许“UI 初始预选模型”。

### 6.2 run config 形态

前端模型选择的目标输出是运行时上下文：

```ts
{
  context: {
    model,
    reasoning_effort
  }
}
```

reasoning effort 只在模型支持时写入。DeepSeek 模型没有 effort 列表，因此 DeepSeek 初始预选不会发送 `reasoning_effort`。

### 6.3 ThreadModelSelector 行为

`ThreadModelSelector` 继续负责：

- 从 thread custom state 读取 `last_model`。
- 如果历史值无效或缺失，则使用 `INITIAL_MODEL_ID`。
- 模型变化时更新 composer run config。
- 模型变化时持久化 `last_model`，但不持久化新线程临时状态。
- reasoning effort 变化时只对支持该 effort 的模型写入 run config。

## 7. 后端设计

### 7.1 设置项

`Settings` 不再表达运行时默认模型。需要移除：

- `DEFAULT_MODEL_ID`
- `default_model_id`
- `OPENDESIGN_DEFAULT_MODEL_ID`

`enabled_model_ids` 仍然保留，用于服务端 allowlist。默认值可以是五模型全集；如果本地开发只配置了部分 provider，可以通过 `OPENDESIGN_ENABLED_MODEL_IDS` 缩小启用集合。

API key 要求按启用模型 provider 决定：

- 启用任何 `openai:` 模型时要求 `OPENAI_API_KEY`。
- 启用任何 `deepseek:` 模型时要求 `DEEPSEEK_API_KEY`。

这样可以同时满足两个场景：

- 默认五模型开发环境需要两个 provider key。
- OpenAI-only 本地开发可以只启用 OpenAI 模型，不要求 DeepSeek key。

### 7.2 模型构造

后端模型构造仍通过：

```python
from langchain.chat_models import init_chat_model
```

模型 ID 使用 `provider:model` 格式。例如：

```python
init_chat_model("deepseek:deepseek-v4-flash", api_key=settings.deepseek_api_key)
```

Provider 固定参数在服务端控制，不从前端透传：

- OpenAI：`temperature=0.2`
- DeepSeek：`temperature=0.5`
- 通用：`timeout=settings.model_timeout_seconds`、`max_retries=settings.model_max_retries`

前端只允许传模型 ID 和 reasoning effort，不允许传 `api_key`、`base_url`、`temperature`、`timeout` 等任意模型参数。

### 7.3 bootstrap model

`create_deep_agent` 仍需要一个 `model` 参数。由于服务端不允许 runtime fallback，这个模型只能是 constructor bootstrap model，不得被描述为默认运行模型。

建议命名为：

```python
BOOTSTRAP_MODEL_ID = "deepseek:deepseek-v4-flash"
```

该模型只用于满足 agent 构造参数。实际模型调用必须经过 `@wrap_model_call` middleware 读取运行时选择后覆盖。

### 7.4 runtime model middleware

使用 `@wrap_model_call` 装饰器定义的 runtime model middleware 是运行时模型选择的唯一后端入口。它负责：

1. 读取 `request.runtime.context`。
2. 用 `AgentRuntimeContext` 校验字段。
3. 校验模型是否存在于五模型 allowlist 且已启用。
4. 根据模型 ID 用 `init_chat_model(model_name, **config)` 构造模型。
5. 对支持 reasoning effort 的 OpenAI 模型绑定 effort。
6. 写入 metadata：`context.model` 和可选 `context.reasoning_effort`。
7. 调用 `request.override(model=model)`。

推荐实现形态是一个 middleware factory，既保持官方 `@wrap_model_call` 装饰器，又能捕获项目 settings/logger：

```python
from langchain.chat_models import init_chat_model
from langchain.agents.middleware import wrap_model_call, ModelRequest, ModelResponse
from typing import Callable


def create_runtime_model_middleware(settings: Settings, logger: logging.Logger):
    @wrap_model_call
    def dynamic_model_switcher(
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        model_name = request.runtime.context.model
        config = {}
        if model_name.startswith("openai:"):
            config = {"temperature": 0.2}
        elif model_name.startswith("deepseek:"):
            config = {"temperature": 0.5}
        model = init_chat_model(model_name, **config)
        return handler(request.override(model=model))

    return dynamic_model_switcher
```

### 7.5 fail-fast 语义

服务端不做 fallback：

- 缺失模型：抛出 `ModelSelectionError("Runtime model selection is required")`。
- 模型不在 schema allowlist：Pydantic 校验失败后转成模型选择错误。
- 模型在全局五模型内但未启用：抛出 `ModelSelectionError("Requested disabled runtime model: ...")`。
- DeepSeek 收到 reasoning effort：静默丢弃 effort，不报错，因为模型选择本身合法，只是该参数不适用。
- OpenAI 收到不支持的 effort：静默丢弃 effort。

日志不再出现 `model_selection_fallback`。

## 8. 数据流

```txt
用户打开新线程
  -> ThreadModelSelector 使用 INITIAL_MODEL_ID = deepseek:deepseek-v4-flash
  -> composer/runtime 准备 runtime context: { model: "deepseek:deepseek-v4-flash" }
  -> @assistant-ui/react-langchain submit
  -> LangGraph / Deep Agents runtime.context.model
  -> @wrap_model_call middleware 读取 request.runtime.context.model
  -> AgentRuntimeContext 校验
  -> init_chat_model("deepseek:deepseek-v4-flash", ...)
  -> request.override(model=selected_model)
  -> Deep Agents 继续执行本次模型调用
```

## 9. 测试策略

### 9.1 后端测试

后端测试要覆盖：

- `MODEL_IDS` 只包含五个模型。
- 缺失模型选择会报错。
- 未启用模型会报错。
- 不再记录 fallback 日志。
- OpenAI reasoning effort 会按模型能力校验。
- DeepSeek reasoning effort 会被丢弃。
- middleware 会从 `request.runtime.context` 读取模型选择。
- middleware 会写入 metadata。
- settings 会按启用 provider 要求 API key。
- agent params 装配仍符合 `create_deep_agent` 参数要求。
- `params/**/__init__.py` 不包含业务逻辑，只做 re-export facade。

### 9.2 前端测试

前端测试要覆盖：

- 模型目录只暴露五个模型。
- `INITIAL_MODEL_ID` 是 `deepseek:deepseek-v4-flash`。
- 模型选择最终会作为 runtime context 发送。
- 新线程预选 DeepSeek Flash。
- 历史线程恢复 `last_model`。
- 无效历史模型回到 `INITIAL_MODEL_ID`。
- DeepSeek 模型不发送 reasoning effort。
- OpenAI 模型发送支持的 reasoning effort。

## 10. 验收标准

- 前端只展示五个模型。
- 前端无 Auto / dynamic / 第六模型选项。
- 新线程 UI 初始预选 `deepseek:deepseek-v4-flash`。
- 每次发送消息时，composer run config 都包含显式模型选择。
- 前端通过 `@assistant-ui/react-langchain` 把模型选择传入 runtime context。
- 后端从 `request.runtime.context` 读取模型选择。
- 后端使用 `init_chat_model` 构造 OpenAI / DeepSeek 模型。
- 后端不再有 runtime fallback 默认模型。
- 缺失模型选择时服务端报错。
- 未启用模型选择时服务端报错。
- Harness profile 和 provider profile 不参与本次实现。
- `params/**/__init__.py` 只保留初始化和对外接口 re-export，不再承载函数、schema、factory 或业务常量。
- `apps/agent-server/app/agent/params/README.md` 记录目录分类、职责边界、扩展方式和禁止事项。
- 聚焦前端和后端测试通过。

## 11. 设计自检

- 无占位项：本文档没有 TBD、TODO 或待填字段。
- 范围清晰：只覆盖运行时模型选择，不扩大到模型推荐、provider 降级或 harness 行为塑形。
- 架构一致：前端固定 `@assistant-ui/react-langchain`，后端固定 LangChain middleware 和 Deep Agents 参数装配。
- 语义一致：`INITIAL_MODEL_ID` 是 UI 初始值，服务端没有 fallback default model。
- 包边界一致：`params/**/__init__.py` 是 facade，业务逻辑进入具体模块。
- 维护文档一致：`params/README.md` 作为本目录的本地维护入口，和本文档中的目录分类规则一致。
- 风险明确：当前本地 `@assistant-ui/react-langchain` 版本需要验证是否支持 runtime context 透传；若不支持，应优先升级或采用官方 adapter 扩展点，不能把 `config.configurable` 作为后端主路径。
