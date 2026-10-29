# Responses API 与 MCP 图片接通设计

状态：用户已于 2026-10-29 确认设计并授权实施。代码、离线契约与合成 UI/Agent 验证已完成；本轮真实 Provider、Windows Tauri WebView 与 Rhino 视图识图未执行。

日期：2026-10-29。

## 1. 目标与已确认决策

用户要求 GPT 与 DeepSeek 经 Responses API 接收 MCP 返回的真实图片，Desktop 使用同一 assistant-ui 工具结果展示图片，工具失败采用官方错误状态和组件。

- 范围覆盖主 Agent、适用的通用子 Agent、已有知识研究子 Agent 路径及共享前端展示。
- 审批复核完全排除：不修改其模型、接口、提示词、危险工具判定及审批流程。
- 采用 Responses 原生工具图片输出，不将工具图片伪装成用户新指令。
- 单个工具或图片交付失败属于可报告、可处理的结果，不因此强制取消任务、生成任务结束答案或将任务标记成功。
- 不新增应用自定媒体大小、数量、像素或费用上限；移除当前 10 MiB 媒体阈值及其关联门禁。
- 只采用当前供应商、模型、endpoint 和输入方式的官方明确限制。未公布的限制表示未知，不推定支持无限输入，也不以经验值补设上限。
- 不默默删除图片、压缩画质或将“图片未送达”当作模型已经看过图。

## 2. 实施前证据与问题（2026-10-29）

- `apps/backend/agent-server/app/agent/params/model/catalog.py` 已给 GPT-6 Luna 设置 `use_responses_api=True`；知识研究子 Agent 也使用该配置。GPT 本次是补齐工具图片，而非首次迁移接口。
- DeepSeek 当前使用 `DeepSeekReasoningChatModel(ChatDeepSeek)`。已安装 ChatDeepSeek 将工具消息内容列表序列化为字符串，不能承载原生工具图片。
- `app/attachments/model_capabilities.py` 对 Luna 与 Flash 只开启用户图片，工具图片仍默认关闭；`middleware/attachments.py` 将其替换成省略文字。
- `backend/attachments.py` 的文件工具读取也使用同一个自定阈值，必须一起处理，避免 read_file 仍被拦截。
- 已有离线构造证明：安装的 ChatOpenAI Responses 转换器可将标准 ToolMessage 的文字和图片转成 `function_call_output.output` 中的 `input_text` 和 `input_image`。这不证明远端模型已识图。
- 当前 OpenAI 流解析器主要处理 reasoning summary 事件，DeepSeek 的明文 reasoning 事件与无状态回传需要独立兼容验证。
- Desktop 官方 LangChain adapter 已将 `ToolMessage.status == "error"` 转成 `isError`；已安装 `ToolFallback.Error` 可展示工具错误。工具结果目前直接 JSON 序列化，图片因此变成 Base64 长文本。

## 3. 责任、数据流与接口

Connector 继续提供标准 MCP 内容。官方 MCP Adapter 转为 LangChain ToolMessage。Agent 模型适配层负责 Responses 编码、供应商差异和错误；Frontend 只消费 LangGraph SDK 与 assistant-ui runtime。

```text
工程软件 → MCP Connector → 官方 MCP Adapter → ToolMessage
    → 能力与官方限制检查 → Responses 模型适配器 → 模型
    → LangChain AIMessage/Chunk → LangGraph → assistant-ui
```

图片进入 `function_call_output.output[].input_image`，call_id 对应原工具调用；文字以同一输出列表中的 input_text 保留。Responses item 不进入 Connector schema、Tauri IPC 或前端协议。不创建通用模型代理、额外 Agent runtime 或第二份消息 store。

LangGraph checkpoint 保持会话权威。完整上下文来自本地状态，不依赖供应商 conversation 或 previous_response_id 续接；模型请求的过滤和编码不得覆盖历史原始结果。模型切换时不得把另一供应商专有推理字段或不可移植 item ID 原样回传。

模型目录保留现有公开 ModelId。Luna 保持 Responses；Flash 与 V4 Pro 的主/子 Agent 调用迁移 Responses。Flash 与 Luna 分别经真实验证后启用工具图片。Pro 只开启官方已明确的能力；采用同一接口不代表自动开启视觉。

DeepSeek 以官方 LangChain 实现及 extension point 为基础，先验证当前依赖；需要升级时仅调整 Agent Server 自身依赖和 lock。兼容代码限定在 model/。不得修改 site-packages、复制私有协议转换器或将供应商原始 SSE 交给前端。若官方实现缺少必要 extension point，须将该缺口作为设计阻塞反馈，不自行另造运行时。

兼容验证包括 reasoning effort、明文 reasoning 与摘要差异、完整输出及流式 chunk、工具参数分片、call_id 配对、usage、完成/截断/失败事件，以及 store=false 时工具调用后的推理上下文保留。GPT 的 reasoning 配置不得直接套给 DeepSeek。

## 4. 官方限制与失败语义

删除 encoded_budget=10 MiB 及“超过该值就省略/拒绝”的分支，不改成另一个应用阈值。限制信息按供应商、模型、endpoint、输入方式记录来源与核对日期，不跨供应商取统一最小值。未公布字段使用可选值表示，预检跳过该项，由实际响应给出事实。

只检查官方明确的单图大小、数量、尺寸、总数据或请求体等限制。必须区分原始字节、Base64 长度、完整 JSON 请求体、token；不能混用单位。完整上下文超限不得伪称某一次工具执行失败。本文不顺带调整业务附件上传限制、存储限额或既有 framework 上下文管理。

| 情况 | 后端行为 | 前端与任务行为 |
| --- | --- | --- |
| MCP/工程软件真实执行失败 | 保留标准 error category 和工具对应关系，生成框架工具错误结果 | 复用官方 ToolFallback.Error；Agent 获得错误后继续决定处理方法 |
| 工具成功，但图片格式/官方限制导致本次图片交付失败 | 保留工具原始结果和可查看的图片；反馈“截图成功，图片交付失败”及真实原因，不谎称软件执行失败 | 错误附着于对应工具的图片交付步骤，复用既有错误呈现；其他成功文字和图片仍可用 |
| 图片问题可精确归属并可恢复 | 本次模型输入以对应的交付错误文字替代不可接受的图片；原始图片保留，替代有明确记录 | 允许 Agent 根据错误选择重取合适截图、改用其他工具或继续已有工作，不强制终止 |
| 供应商模型请求失败 | 按模型/传输错误 owner 报告，保留安全类别；不能改写成 Connector 执行错误 | 使用现有 runtime 错误能力；保留会话、工具结果及继续入口，不自动宣告任务完成或取消 |
| 网络或暂时性供应商错误 | 沿用框架适用的模型重试；不重放已成功的工程软件操作 | 重试与错误反馈不引入新的任务终止策略 |

工具执行错误使用标准 ToolMessage.status=error，经官方 adapter 转换。图片交付错误必须保存原始执行结果与交付阶段，不能让前端根据文案猜状态；应用新增的交付元数据应由后端单一 typed source 定义。原始媒体可保存在框架 artifact 中供 UI 查看，不让失败媒体再次进入同一个不可接受的模型请求。已有 artifact 不得被覆盖丢失。

模型请求整体失败若无法归属到具体图片，保留模型错误来源，不捏造某个工具失败、不自动删除全部历史图片。实际模型服务不可用时不能承诺继续生成，但恢复后可在同一会话继续。不得仅为本功能新增 END、任务取消、任务成功或强制最终答案分支。

原始错误对用户和模型提供安全边界表示，保留有意义的原因，不暴露凭据、原始请求体或本机路径。不得给每个失败无差别自动重试，尤其不能重放已产生的工程副作用。

## 5. Desktop 展示

在已安装 tool-fallback.aui.tsx 的 Result/Error seam 中定制。ToolFallback.Error 继续拥有错误呈现；不新增独立失败面板或每个工具专用错误卡片。

Builder check 已确认一处现有接线缺口：官方 adapter 保留 isError，但当前 ToolFallback.Error 只读取 incomplete status.error；已结束的 assistant turn 中，工具 part 的 status 可为 complete。必须在该组件的公开 props seam 接收 isError 及对应错误结果，基于持久错误标志与真实文本显示错误。工具失败展示不得依赖整轮仍运行/失败。根 fallback 和 run-activity、task-card 等已有 Error 组合入口均传入这些 props；不修改官方 runtime status、不建立错误 store。错误文本从明确的错误结果提取，图片及 artifact 仍由 Result 渲染，不能把整个媒体对象当错误字符串输出。

- 识别标准 LangChain 图片块；兼容官方 adapter 保留的标准 MCP 图片形态，按实际返回来源校验，不递归猜测任意 JSON 中的图片。
- 文本、图片与其他结果按返回顺序展示，多张图片均可查看。图片复用 Image.Preview 与 Image.Zoom。
- 交付失败但原件存在时，错误说明和原件预览可以同时存在；预览不代表模型已看到图片。
- 图片加载/解码失败如实显示；已识别图片不再被完整打印为 Base64。保留其他工具 JSON 结果的检查能力。
- 主会话、子 Agent 只读会话和历史 hydration 使用同一结果组件。普通运行错误保持实际 owner，不能统一伪装成 tool error。
- 不增加前端权威消息状态，不改变 approval submission、Thread ownership 或 Tauri 生命周期。

## 6. 实际修改目录

所有路径相对仓库根目录 `D:\AI\Opendesign`。实际变更与验证以当前源码、锁文件和测试为准；不在清单中的 Tauri、API Server、Connector 与审批复核没有纳入此次实现。

| 路径 | 修改职责 |
| --- | --- |
| `apps/backend/agent-server/app/agent/params/model/catalog.py`、`factory.py`、`deepseek.py` | 主/子 Agent Responses 配置；旧 `deepseek.py` Chat Completions 适配器已删除并改用官方 `ChatOpenAI` Responses adapter |
| `apps/backend/agent-server/app/agent/params/middleware/runtime/model.py` | 供应商推理参数映射与动态模型切换 |
| `apps/backend/agent-server/app/attachments/model_capabilities.py` | 传输相关媒体能力，官方限制及出处；移除应用 encoded_budget |
| `apps/backend/agent-server/app/agent/params/middleware/attachments.py` | 图片输入、准确交付错误及可恢复行为，不以错误结束任务 |
| `apps/backend/agent-server/app/agent/params/backend/attachments.py` | 删除文件工具路径的自定媒体阈值，保留真实读取错误 |
| `apps/backend/agent-server/app/agent/params/assembly.py`、`subagents/` | 模型确定与媒体处理顺序；通用子 Agent 接入及知识研究路径回归；不扩展其工具权限 |
| `apps/backend/agent-server/tests/agent/`、`tests/integration/`、`tests/live/` | 请求、流、错误恢复、MCP、checkpoint 与真实识图验证 |
| `apps/backend/agent-server/pyproject.toml`、`uv.lock` | 仅在官方依赖兼容验证确有需要时更新 |
| `apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx` | 共享图片结果和官方错误组件组合 |
| `apps/desktop/src/components/chat/run-activity-presentation.tsx`、`src/components/assistant-ui/elements/task-card.aui.tsx` | 已有 Error 组合入口传入官方 isError 和对应错误结果；保持主/子会话共用组件 |
| `apps/desktop/src/components/assistant-ui/elements/image.tsx` | 优先只复用；必要时补齐公开组合接口 |
| `apps/desktop/src/components/assistant-ui/elements/__tests__/`、`src/components/chat/__tests__/` | 图片、工具错误与主/子会话展示回归 |
| `apps/desktop/tests/e2e/tool-activity.spec.ts` 及现有 fixture | 实际预览、放大、错误后继续及历史恢复 |
| `apps/backend/agent-server/docs/architecture.md`、`apps/desktop/docs/architecture.md`、`docs/status.md`、`docs/development/testing.md` | 实施后按实际证据同步边界、状态及命令 |

明确排除 `app/agent/params/middleware/approval/`；不迁移审批复核模型。不新增 API Server 路由、Tauri IPC、Connector 私有协议或跨项目 import。未经证据要求不修改 thread.aui.tsx、MyAssistant.tsx 或用户现有 worktree 改动。

## 7. 实施裁定与证据边界

- Agent Server 使用官方 `langchain-openai==1.7.3` 与 `langchain-core==1.7.0`。DeepSeek Flash/V4 Pro 通过官方 `ChatOpenAI` Responses adapter；由于该公开适配器不能解析 DeepSeek 专有 reasoning streaming event，DeepSeek 请求关闭增量流并保留官方完整响应项。没有复制私有转换器、修改 `site-packages` 或保留旧 Chat Completions 回退代码。
- GPT-6 Luna 使用官方 Responses `store=False` 和 `reasoning.encrypted_content` include，从 checkpoint 中的消息重建后续请求；不依赖服务商 conversation 或 `previous_response_id`。
- 标准 MCP `ToolMessage` 中的 image/text block 经官方 adapter 编为 Responses `function_call_output.output` 内容数组。Luna 与 Flash 启用工具图片；V4 Pro 保持没有已核实图像能力的 profile。
- 工具媒体交付错误使用标准工具 error status 和版本化 Pydantic artifact，保留原内容及既有 artifact。前端只消费 assistant-ui `isError` 与显式图片内容，不维护第二份运行状态；不支持预览的文件块不输出 Base64。
- 完整请求失败仍由模型/传输 owner 报错；不创建应用级费用/上下文预算，不因工具或媒体发送失败取消任务、强制最终回答或伪造成功。
- 离线 HTTP contract、FastMCP MCPAdapter synthetic roundtrip、Agent checkpoint/middleware、Jest 和 Playwright 的实际结果记于实施计划、`docs/status.md` 与 `docs/development/testing.md`。默认 live tests 当前为 skip；真实 OpenAI/DeepSeek、Tauri WebView 与 Rhino 视图识图没有本轮通过证据。

## 8. 验证与交付门禁

1. 离线验证 Luna/Flash 的 ToolMessage → 原生 function_call_output 图片；不字符串化，call_id 正确，混合/并行结果保留。依赖兼容验证先于生产模型切换。
2. 使用官方限制边界夹具验证恰好允许/超过限制、未知限制不拒绝，以及原始字节与编码字节的区分。新增一个超过原 10 MiB 但符合供应商官方限制的合成请求，证明自定门禁已删除。
3. 工具 A 失败后 Agent 接到标准错误，并成功执行工具 B；图像交付失败后同一任务可继续，原始图片可查看，不产生强制任务终止或伪造工具副作用。
4. 图片成功送达、图片已生成但交付失败、真实 MCP 错误、模型整体错误分别验收，不混淆 owner；不反复提交同一个已知无效媒体请求。
5. DeepSeek 推理流、非流式、工具后续接、并行调用、模型切换及 usage 验证；主/子 Agent 恢复不重放工具。审批复核既有 focused contract 不变。
6. Desktop 组件及 Playwright 覆盖图片预览/放大、失败提示、键盘、窄窗口、主题、子会话和历史恢复；检查 console。必须覆盖工具失败后 Agent 继续并完成回答，及刷新后该工具错误仍显示，不能只验证运行中的错误。
7. GPT/Flash 真实合成图探针从 MCP 工具获得图片，问题答案不能出现在文字中；分别证明识图。真实 Rhino 截图与 Windows Tauri WebView 另行验收。

Agent 在自身目录运行 `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings` 及 `uv run python -m pytest -q`。Desktop 按本地说明执行 typecheck、test、lint、format:check、build、test:e2e，专项浏览器测试按测试文档执行，夹具端口冲突时顺序运行。

文档改动在根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1` 和受影响路径 `git diff --check`。代码实现后运行 `graphify update .`。只报告实际运行项；离线请求构造不替代真实模型，浏览器 fixture 不替代 Tauri/Rhino。

## 9. 官方依据

- [OpenAI Responses 迁移指南](https://developers.openai.com/api/docs/guides/migrate-to-responses)。
- [DeepSeek Responses API](https://api-docs.deepseek.com/guides/responses_api/)：工具图片、无状态接口、推理参数和事件差异。
- [DeepSeek Vision](https://api-docs.deepseek.com/guides/vision/)：实际输入方式对应的官方限制。
- [assistant-ui 工具结果组件](https://www.assistant-ui.com/elements/tool-fallback)：公开组件入口；具体接入同时以安装版本源码与官方 adapter 为证据。

实现时应核对当日官方资料；此 Spec 不把供应商可变限制数字复制成长期事实源。
