# 模型选择器设计文档

> Status note (2026-06-14): This file is a historical Superpowers plan/spec and is not the current implementation reference. Current runtime facts live in `docs/architecture/*`, `docs/reference/*`, and `docs/decisions/20260611-022-deep-agents-clean-core.md`.

日期：2026-06-08  
状态：待用户最终审阅  
范围：OpenDesign Chat 的模型选择器、后端模型注册表、LangGraph 模型状态与路由

## 背景

当前前端 Header 中展示的是静态 `OpenDesign Agent` pill，不能准确反映实际使用的模型。后端已经具备 OpenAI 和 DeepSeek 相关密钥与依赖，并且已有 `provider:model` 风格的模型标识、默认模型、复杂模型和 fallback 机制。

本次重构的目标是把模型选择做成模块化、可插拔的能力：前端只展示后端确认可用的 provider/model，用户可以使用自动路由，也可以固定选择某个具体模型。选择结果需要进入 LangGraph thread state，让同一个会话可以恢复自己的模型策略。

参考对象是 AI Elements 的 Model Selector 思路，而不是它的包。可借鉴的交互包括搜索、provider 分组、键盘导航、空状态、选中态、标签区和命令面板结构。参考链接：

- [AI Elements Model Selector](https://elements.ai-sdk.dev/components/model-selector)
- [AI Elements Chatbot example](https://elements.ai-sdk.dev/examples/chatbot)

## 已确认决策

1. 默认入口是 `自动路由`，同时允许手动选择具体模型。
2. 模型列表来自后端静态 registry 加环境覆盖，前端不硬编码真实模型。
3. 模型选择作用域是当前 LangGraph thread/session。
4. Header 中替换当前静态 `OpenDesign Agent` pill。
5. 只展示当前可用的 provider/model，不展示 disabled provider。
6. 手动模型固定执行；失败时仍允许走配置好的 fallback。
7. `model_selection` 写入 LangGraph state。
8. 内置 catalog 只保留当前推荐模型：OpenAI `gpt-5.5`、`gpt-5.4-mini`、`gpt-5.4-nano`；DeepSeek `deepseek-v4-pro`、`deepseek-v4-flash`。
9. run 进行中禁用选择器。
10. 命令面板需要完整交互：搜索、上下键、Enter、Escape、provider 分组、空状态、选中 check。
11. shortcut/tag 区显示能力和策略标签，不显示键盘快捷键。
12. 自动路由时主 pill 显示策略，实际执行模型写入 `selected_model` / `model_trace` 并可在 inspector 或消息 metadata 中展示。
13. 无可用模型时显示空状态并禁用发送。

## 非目标

本轮不做以下能力：

- 实时拉取模型价格或上下文窗口。
- API key 管理 UI。
- 多租户模型权限系统。
- 用户收藏模型、最近使用模型。
- 从 AI Elements、Vercel AI SDK Elements 或其它现成 selector 包中引入组件代码。
- 在第一版中实现复杂的多维模型评分系统。

## 推荐模型目录

后端内置默认 catalog，前端只消费 API 返回值。候选模型如下：

| Provider | Model ID | 展示名 | 建议标签 |
| --- | --- | --- | --- |
| openai | `openai:gpt-5.5` | GPT-5.5 | 默认、推理、编码、长上下文 |
| openai | `openai:gpt-5.4-mini` | GPT-5.4 Mini | 快速、均衡 |
| openai | `openai:gpt-5.4-nano` | GPT-5.4 Nano | 低成本、快速 |
| deepseek | `deepseek:deepseek-v4-pro` | DeepSeek V4 Pro | 推理、编码 |
| deepseek | `deepseek:deepseek-v4-flash` | DeepSeek V4 Flash | 快速、低成本 |

OpenAI 模型参考 OpenAI 官方模型文档：[GPT-5.5](https://developers.openai.com/api/docs/models/gpt-5.5)。  
DeepSeek 模型参考 DeepSeek 官方更新日志：[DeepSeek Change Log](https://api-docs.deepseek.com/updates/)。

DeepSeek 的旧别名 `deepseek-chat` 和 `deepseek-reasoner` 不进入默认 catalog。它们可通过环境覆盖临时开启，但默认 UI 不展示。

## 后端设计

### 模型注册表

新增模型 registry 模块，职责是集中生成模型 catalog，并按当前环境过滤可用性。建议职责边界：

- 维护 OpenAI 和 DeepSeek 的内置 catalog。
- 读取环境覆盖，例如允许增删模型、重命名展示名、调整标签。
- 检查 provider 是否可用，例如 API key 是否存在、相关依赖是否安装。
- 输出前端可消费的数据结构。

建议 API 返回结构：

```json
{
  "defaultSelection": {
    "mode": "auto"
  },
  "providers": [
    {
      "id": "openai",
      "name": "OpenAI",
      "models": [
        {
          "id": "openai:gpt-5.5",
          "provider": "openai",
          "model": "gpt-5.5",
          "displayName": "GPT-5.5",
          "tags": ["默认", "推理", "编码", "长上下文"],
          "defaultFor": ["auto-complex"]
        }
      ]
    }
  ]
}
```

前端不需要看到 unavailable model。若没有任何可用模型，返回：

```json
{
  "defaultSelection": null,
  "providers": [],
  "emptyReason": "missing_provider_credentials"
}
```

### `/api/models`

新增或扩展模型列表接口：

- `GET /api/models`
- 返回当前环境真实可用的 provider/model。
- 不暴露密钥状态细节，只返回面向用户的配置提示。
- 支持后续插件化 provider 扩展，例如 Anthropic、本地模型、私有网关。

### 模型选择持久化接口

新增轻量接口用于在用户切换选择时立即写入当前 thread state：

- `POST /api/threads/{thread_id}/model-selection`
- 请求体是 `ModelSelection`。
- 后端校验手动模型是否仍在可用 registry 中。
- 校验通过后更新 LangGraph thread state 的 `model_selection`。
- 如果手动模型不可用，返回可恢复错误，前端回退到 `auto`。

该接口只负责保存用户意图，不触发模型调用。

### LangGraph 状态

新增或扩展 state 字段：

```ts
type ModelSelection =
  | { mode: "auto" }
  | { mode: "manual"; model_id: string };

type SelectedModel = {
  provider: string;
  model: string;
  model_id: string;
  reason: "auto-default" | "auto-complex" | "manual" | "fallback";
};

type ModelTraceItem = {
  requested: string;
  resolved: string;
  status: "success" | "fallback" | "error";
  error?: string;
};
```

State 中增加：

```ts
{
  model_selection?: ModelSelection;
  selected_model?: SelectedModel;
  model_trace?: ModelTraceItem[];
}
```

`model_selection` 表示用户意图。`selected_model` 表示本次实际执行模型。`model_trace` 表示路由和 fallback 过程。

### 路由规则

自动路由：

- 默认使用快速/低成本模型。
- 复杂输入使用强模型。
- 第一版沿用当前消息长度策略，避免新增复杂评分系统。

手动选择：

- 使用用户指定的 `model_id`。
- 不再按复杂度自动升级。
- 若该模型调用失败，且 fallback 已配置，则允许 fallback。
- fallback 后必须写入 `selected_model.reason = "fallback"` 和 `model_trace`。

不可用选择：

- 如果 thread 中保存的手动模型已经不可用，后端回退到 `auto`。
- 前端收到模型列表后也应把不可用 selection 修正为 `auto`。

## 前端设计

### 组件结构

替换 `src/features/chat/components/ChatShell.tsx` 中的静态 assistant pill。建议新增：

```txt
src/features/chat/components/model-selector/
  ModelSelector.tsx
  ModelSelectorTrigger.tsx
  ModelSelectorDialog.tsx
  modelSelectorTypes.ts
```

组件职责：

- `ModelSelector`：容器，连接数据、当前选择、事件。
- `ModelSelectorTrigger`：Header pill，展示当前策略或模型。
- `ModelSelectorDialog`：命令面板，负责搜索、分组、键盘导航、空状态。
- `modelSelectorTypes`：前端类型，和后端 API 契约保持一致。

### Header 显示规则

| 状态 | 主文案 | 辅助信息 |
| --- | --- | --- |
| 自动路由 | 自动路由 | 可显示最近实际模型，例如 GPT-5.5 |
| 手动模型 | 具体模型名 | Provider 或标签 |
| 无可用模型 | 未配置模型 | 不允许发送 |
| 加载失败 | 模型加载失败 | 可重试 |
| run 进行中 | 保持当前文案 | selector disabled |

### 命令面板交互

命令面板包含：

- 搜索输入。
- `自动路由` 选项。
- Provider 分组，例如 OpenAI、DeepSeek。
- 模型条目。
- 选中 check。
- tags 区，例如 `默认`、`推理`、`快速`、`低成本`、`长上下文`。
- 空状态。

键盘支持：

- `ArrowDown` / `ArrowUp` 移动高亮。
- `Enter` 选择当前高亮项。
- `Escape` 关闭面板。
- 输入框搜索时实时过滤。

实现上应遵守 combobox/listbox 的基础可访问性模式。参考：

- [WAI-ARIA Combobox Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)
- [WAI-ARIA Listbox Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/listbox/)

### 无模型状态

当 `/api/models` 没有返回可用模型时：

- Header pill 显示 `未配置模型`。
- 打开面板显示空状态：“未检测到可用模型，请配置 `OPENAI_API_KEY` 或 `DEEPSEEK_API_KEY`。”
- Composer 发送按钮 disabled。
- 不允许用户提交新的 run。

### 运行中状态

当 `useStream` 正在 streaming/running：

- selector trigger disabled。
- 面板不可打开或只读。
- 已开始的 run 使用开始时的 `model_selection`，中途不允许切换。

## 数据流

1. 页面加载时，前端请求 `/api/models`。
2. 前端从 `stream.values.model_selection` 恢复当前 thread 的选择。
3. 如果没有保存选择，使用 `{ mode: "auto" }`。
4. 如果保存的手动模型已不可用，前端显示为 `自动路由`。
5. 用户切换模型后，前端先更新本地选择，再调用模型选择持久化接口。
6. `stream.submit` 仍把当前 `model_selection` 一起提交给后端，作为运行时输入的冗余保护。
7. 后端在运行前解析实际模型。
8. 后端写入 `selected_model` 和 `model_trace`。
9. 前端通过 `stream.values` 展示本次实际执行模型。

LangGraph 前端文档说明 `useStream` 可通过 stream state 值驱动自定义 UI，参考：[LangGraph frontend overview](https://docs.langchain.com/oss/javascript/langgraph/frontend/overview)。

## 错误处理

模型列表加载失败：

- Header 显示 `模型加载失败`。
- 面板提供重试。
- Composer 禁止发送，避免不确定模型状态。

手动模型失效：

- 前端修正为 `自动路由`。
- 后端也做同样保护，避免绕过前端导致错误。

模型调用失败：

- 如果 fallback 成功，消息正常返回，metadata 显示 fallback 信息。
- 如果 fallback 失败，沿用现有错误展示，并把 trace 写入 state 或日志。

provider 未配置：

- provider 不出现在列表中。
- 如果所有 provider 都未配置，进入无模型状态。

## 可插拔扩展边界

模型选择器的扩展点放在后端 registry 和路由函数上，而不是前端硬编码：

- 新 provider 只需要注册 provider id、展示名、模型列表、可用性检测和 model builder 参数。
- 前端按 provider/model 通用结构渲染，不关心 provider 细节。
- `model_selection` 使用 `provider:model` 标识，避免未来扩展破坏 state 格式。

## 测试计划

后端测试：

- OpenAI key 存在时返回 OpenAI 模型。
- DeepSeek key 存在时返回 DeepSeek 模型。
- 两个 key 都存在时按 provider 分组返回。
- 没有 key 时返回空列表和 empty reason。
- `auto` 选择能解析为默认/复杂模型。
- `manual` 选择固定执行指定模型。
- 手动模型失败时 fallback trace 正确。
- 保存的不可用模型会回退到 `auto`。

前端测试：

- Header 不再显示静态 `OpenDesign Agent`。
- 只渲染 `/api/models` 返回的可用模型。
- 搜索能过滤模型。
- provider 分组显示正确。
- 选中项有 check。
- 空状态显示配置提示。
- 无可用模型时发送按钮 disabled。
- running 时 selector disabled。
- 能从 `stream.values.model_selection` 恢复选择。

集成验收：

- 只有 `OPENAI_API_KEY` 时，只显示 OpenAI。
- 只有 `DEEPSEEK_API_KEY` 时，只显示 DeepSeek。
- 两者都有时显示两个 provider 分组。
- 两者都没有时显示 `未配置模型`，不能发送。
- 选择手动模型后，同一 thread 恢复该选择。
- 自动路由消息完成后能看到实际执行模型。

## 实施顺序建议

1. 后端 registry 与 `/api/models`。
2. LangGraph state schema 与路由解析。
3. fallback trace 写入。
4. 前端数据 hook 与 selector 组件。
5. Composer 禁发和 running disabled。
6. 单元测试和集成测试。

## 已定实现约束

- 模型切换需要立即持久化到当前 thread state，不能只等到下一次发送。
- 实际执行模型第一版优先在消息 metadata 或现有状态区域展示，不新增大型 inspector 页面。
