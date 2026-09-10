# OpenDesign：assistant-ui Tool Call 接入 Spec

日期：2026-09-07  
状态：草案，供用户阅读与讨论；尚未批准实施。  
代码基线：`34c6c171`，本次研究开始时工作区无待提交改动。  
职责分类：Desktop Frontend presentation；涉及 Agent Server / MCP Provider contract 的只读核对，以及后续 documentation/testing。

## 1. 推荐结论

保留项目现有的 `@assistant-ui/react-langchain` → `useStreamRuntime` → LangGraph Agent Server → MCP Provider 线路，通过官方 Thread 的 `components.ToolFallback` 扩展入口，把**没有注册专用 UI 的后端工具调用**渲染为用户指定的 [Tool Call Element](https://www.assistant-ui.com/elements/tool-call)。

新组件由官方 shadcn registry 安装；在现有 `MyAssistant.tsx` 中增加一个薄的 `ToolCallMessagePartComponent`，把 runtime 提供的数据转换为 Element 的展示 props。该组件仅保存折叠状态，不定义工具、不执行工具、不复制消息或 Agent state。

推荐的呈现分工如下：

- 正在运行、正常返回结果：使用官方 `ToolCall`。
- 工具错误、取消、等待后端继续、停流后没有结果：组合现有官方 `ToolFallback` 的展示 primitives，保留可审查参数与结果，明确状态。
- 某工具以后需要专用结果卡片：使用官方 `defineToolkit` 的 `type: "backend"`、`render` 注册；它优先于通用展示。
- LangGraph 人工审批：继续由后端 middleware 拥有。本 spec 说明其完整连接合同；本次展示接入不把尚未实现的审批产品流程算作已接通。

这里的 `ToolFallback` 是官方扩展点的名字，意思是“没有专用 renderer 时使用的组件”。沿用这个入口不等于沿用旧外观。`ToolCall` 则是具体的视觉组件。两者处在不同层次。

本轮交付只有这份 spec，没有安装组件、修改运行代码或运行真实工具。详细实施任务应在阅读讨论后再形成，不提前执行。

## 2. 本次需求的范围和默认选择

### 2.1 目标

1. 普通后端工具调用使用指定 Element 的单行摘要、运行中动画、参数 chip、展开的 Request / Result 区域。
2. 已有 native tools、Deep Agents 工具和动态发现的 MCP 工具都能被通用 renderer 覆盖，不需要逐个维护前端工具清单。
3. 运行状态、结果和错误来自现有 runtime；点击展开只改变本地 UI。
4. 同名多次调用、多个工具、流式更新、历史加载、切换会话和页面刷新仍使用原有消息链。
5. 避免把工具执行失败、等待审批、取消或缺少结果渲染成成功。
6. 保留现有 Composer、模型选择、Todo 浮窗、Sidebar、消息分组和 Artifact 区域的职责。

### 2.2 为便于直接审阅而采用的默认选择

这些是本 spec 的产品建议，不是官方强制规定，也不表示用户已经批准：

| 问题                        | 本稿采用的选择                         | 理由                                                              |
| --------------------------- | -------------------------------------- | ----------------------------------------------------------------- |
| 覆盖哪些工具？              | 所有没有专用 renderer 的后端工具       | 适应 runtime MCP discovery，避免静态清单漂移                      |
| 是否保留外层 Tool Group？   | 保留当前分组                           | 本次改变单次调用的显示；官方也支持把日常调用收在 trace group 中   |
| 正常调用是否默认展开？      | 默认折叠，用户点击展开                 | 符合目标 Element 的常规示例，避免长参数挤占聊天                   |
| 状态文案                    | 应用提供的文案用中文，工具名保留真实值 | 不猜测 Provider 的中文名称或操作含义                              |
| 是否展示耗时？              | 正常 Tool Call 不额外增加耗时          | Element 没有耗时 prop，不自行计时制造执行证据                     |
| 是否顺便接完整审批？        | 本次只读呈现等待状态                   | 审批涉及批次、interrupt identity、resume 和结果确认，需要独立验收 |
| 是否新增业务 wrapper 文件？ | 不新增；薄组件放在 `MyAssistant.tsx`   | 复用当前 runtime/Thread composition owner                         |

### 2.3 不属于此次接入的能力

不新增工具执行 API、Next Route Handler、第二个 runtime/provider、Provider lifecycle、MCP 配置 UI、工程结果预览、动态工具名称目录、工具重试按钮或后台状态缓存。也不切换到 Vercel AI SDK、`react-langgraph` 或新的 MCP adapter。

这些范围限制来自本次需求和当前仓库边界；不是说官方不支持其他架构。

## 3. 官方依据与当前版本

### 3.1 前端官方线路

| 官方材料                                                                         | 本次采用的指导                                                                     | 与本项目的关系                                                |
| -------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| [Tool Call](https://www.assistant-ui.com/elements/tool-call)                     | Element 由调用级 renderer 传入 props，官方安装 item 是 `elements-tool-call`        | 使用它的视觉实现，不照搬页面示例中的搜索业务和执行函数        |
| [Thread](https://www.assistant-ui.com/elements/thread)                           | `components.ToolFallback` 可替换未注册工具的呈现；按名称注册的 UI 优先             | 当前 Thread 已具备这个入口，无需修改 Thread 的结构            |
| [Tool UI](https://www.assistant-ui.com/docs/tools/tool-ui)                       | 对已有 backend / MCP / LangGraph 工具，注册 `type: "backend"` 和 `render` 即可     | 专用 renderer 不需要重新声明后端参数 schema 或 `execute`      |
| [LangChain React Runtime](https://www.assistant-ui.com/docs/runtimes/langchain)  | `useStreamRuntime` 包装 `@langchain/react` 的 `useStream`，以 graph state 为事实源 | 与当前项目一致；不必更换 runtime                              |
| [Message Part Grouping](https://www.assistant-ui.com/docs/guides/part-grouping)  | `GroupedParts`、`groupPartByType` 和 `part.toolUI` 提供分组与渲染组合              | 保留当前工具/推理分组及名称 renderer 优先级                   |
| [Toolkits migration](https://www.assistant-ui.com/docs/migrations/toolkit-tools) | 新工具注册采用 toolkit API                                                         | 不新引入已弃用的 `makeAssistantToolUI` / `useAssistantToolUI` |

Tool Call 页面同时包含 Runtime 和 Standalone 示例，并用 Vercel AI SDK 演示首次初始化。这些示例不要求已有 LangGraph 项目重建 `/api/chat`。本项目的正确使用方式是：**runtime 继续接 LangGraph，Element 的受控 props 来自该 runtime 的 tool-call part**。

### 3.2 后端官方线路

| 官方材料                                                                                                                                                                     | 采用的指导                                                                 |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)                                                                                            | 保留 `create_deep_agent` 和官方 middleware/tool extension points           |
| [LangGraph streaming](https://docs.langchain.com/oss/python/langgraph/streaming)                                                                                             | 通过标准 graph streaming 传递 message/state；不增加自定义工具状态协议      |
| [LangChain MCP adapters 仓库](https://github.com/langchain-ai/langchain-mcp-adapters)                                                                                        | 当前锁定版本继续使用 `MultiServerMCPClient` 与官方消息转换                 |
| [LangChain MCP](https://docs.langchain.com/oss/python/langchain/mcp) 及 [迁移文档](https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters)                     | 区分新版 beta API 与项目已安装版本，本次不迁移后端                         |
| [LangChain HITL](https://docs.langchain.com/oss/python/langchain/human-in-the-loop) / [Deep Agents HITL](https://docs.langchain.com/oss/python/deepagents/human-in-the-loop) | 由官方 interrupt 暂停，按后端决策合同在同一 thread 恢复                    |
| [MCP Tools contract](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) / [FastMCP Tools](https://gofastmcp.com/servers/tools)                           | Provider 继续声明工具 schema，返回标准 content、structuredContent、isError |

### 3.3 本次已核对的安装基线

以下是仓库安装/锁定版本快照，不是建议复制维护的长期版本矩阵：

| 组件                                            | 当前版本                                                            | 证据                                                                        |
| ----------------------------------------------- | ------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `@assistant-ui/react`                           | `0.15.17`                                                           | Desktop installed package 与 lock                                           |
| `@assistant-ui/react-langchain`                 | `0.0.28`                                                            | Desktop installed package 与 lock                                           |
| `@assistant-ui/core`                            | `0.3.16`                                                            | Desktop 间接安装依赖                                                        |
| `@langchain/react` / `@langchain/langgraph-sdk` | 以 Desktop lock 与安装结果为准；manifest 下界为 `1.0.26` / `1.9.25` | [package.json](../../../apps/desktop/package.json)                          |
| Deep Agents / LangChain / LangGraph             | `0.6.10` / `1.3.11` / `1.2.6`                                       | [Agent Server uv.lock](../../../apps/backend/agent-server/uv.lock)          |
| `langchain-core` / `langchain-mcp-adapters`     | `1.4.8` / `0.3.0`                                                   | 同上及本地安装源码                                                          |
| `langgraph-api` / Python SDK                    | `0.10.0` / `0.4.2`                                                  | 同上                                                                        |
| RFEM Provider FastMCP                           | `3.4.4`                                                             | [Provider uv.lock](../../../apps/backend/mcp-providers/dlubal-rfem/uv.lock) |

两个必须区分的文档版本差异：

1. 当前 LangChain MCP 页面已介绍 `langchain[mcp]>=1.4.0` 的 beta `MCPAdapter`。本项目运行的是独立 `langchain-mcp-adapters==0.3.0`，不能为了安装一个 UI Element 顺手改变 discovery、config、metadata 或错误处理。
2. 当前 HITL 网页部分示例使用 `arguments`，本项目已安装的官方 `ActionRequest` 及 integration test 使用 `args`。实现应以相匹配的 installed types、实际 wire 和测试为准，不能混用示例。

## 4. 当前项目实际结构与缺口

### 4.1 当前 Frontend

[Root Layout](../../../apps/desktop/src/app/layout.tsx) 提供全局 `MyAssistantProvider`。Provider ready 后在 [MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx) 创建唯一 `useStreamRuntime`，由 Sidebar 和对话区域共享。

当前对话页渲染路径：

```text
src/app/layout.tsx
  └─ MyAssistantProvider
      └─ ReadyAssistantRuntime
          └─ AssistantRuntimeProvider(runtime)
              ├─ AppSidebar → RemoteThreadListAdapter
              └─ (chat)/(conversation)/page.tsx
                  └─ MyAssistant
                      └─ Thread(modelSelection)
                          └─ AssistantMessage
                              └─ MessagePrimitive.GroupedParts
                                  └─ tool-call:
                                      part.toolUI ?? <ToolFallbackComponent {...part} />
```

[thread.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx) 的 `ThreadComponents` 已声明 `ToolFallback`、`ToolGroup`、`ReasoningGroup` 等插槽。当前 `MyAssistant` 只传入 `modelSelection`，因此工具部分默认落到 [tool-fallback.aui.tsx](../../../apps/desktop/src/components/assistant-ui/elements/tool-fallback.aui.tsx)。

工具与 reasoning 当前通过 `GroupedParts` 分组。单个工具的 fallback renderer 与外层 Tool Group 是两个独立层次；只换 renderer 不会自动移除外层分组。

### 4.2 当前 Backend

| Owner         | 当前源文件                                                                                                                                                                                                           | 已有行为                                                               |
| ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Agent graph   | [agent.py](../../../apps/backend/agent-server/app/agent/agent.py)、[assembly.py](../../../apps/backend/agent-server/app/agent/params/assembly.py)                                                                    | 通过 `create_deep_agent(...)` 组装模型、工具和 middleware              |
| Runtime MCP   | [mcp.py](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp.py)、[mcp_config.py](../../../apps/backend/agent-server/app/agent/params/middleware/runtime/mcp_config.py)                       | 每次 run discovery；`tool_name_prefix=True`、`handle_tool_errors=True` |
| Approval      | [approval/middleware.py](../../../apps/backend/agent-server/app/agent/params/middleware/approval/middleware.py)、[approval/hitl.py](../../../apps/backend/agent-server/app/agent/params/middleware/approval/hitl.py) | 策略判断、官方 HITL、批次决策与最终执行 gate                           |
| Retry         | [retry.py](../../../apps/backend/agent-server/app/agent/params/middleware/retry.py)                                                                                                                                  | 现有官方 `ToolRetryMiddleware` 处理规定的网络错误                      |
| RFEM Provider | [tools.py](../../../apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/tools.py)、[script_runner.py](../../../apps/backend/mcp-providers/dlubal-rfem/dlubal_rfem_mcp/script_runner.py)                           | typed tool、真实软件执行边界与标准结果                                 |

当前 MCP adapter 工具名来自 `<connector_instance_id>_<native_tool_name>`。Frontend 不能假定执行名永远是 `run_rfem_script`，也不能通过拆下划线重新推断 connector identity。Provider annotation 中的 title 不会自动成为消息 part 的 `toolName`。

### 4.3 已观察到的缺口

- 目标 `tool-call.tsx` 尚未安装，普通调用使用默认 ToolFallback。
- 已有通用 ToolFallback source 内含审批分支，但 [当前状态](../../status.md) 仍明确标注完整 Tool/approval 产品 UI 和 resume flow 未实现。组件中存在按钮不构成后端审批接通证据。
- 现有 deterministic fixture 主要覆盖文本与 Todo；不能用既有通过记录证明新工具卡片、错误或审批状态。
- 本次读到的 runtime 和 Element 源码有明确的状态映射差异，见第 7 节。
- 本次没有启动 Desktop、模型或 RFEM，因此没有新增真实运行通过的声明。

## 5. 整个运行线路

### 5.1 进程启动和连接

```mermaid
flowchart LR
  T["Tauri Core"] -->|"setup 启动固定开发 Agent Server"| A["LangGraph Agent Server"]
  T -->|"typed IPC: lifecycle connection"| F["Next.js Desktop Frontend"]
  F <-->|"LangGraph SDK / HTTP streaming"| A
  A <-->|"标准 MCP HTTP/SSE"| P["MCP Provider"]
  P <-->|"工程软件官方 API"| E["RFEM 等工程软件"]
  F --> R["唯一 useStreamRuntime"]
  R --> M["Thread / GroupedParts"]
  M --> U["Tool Call / 异常展示"]
```

开发态 Tauri 在 application setup 启动固定 Agent Server，优先 loopback `2024`，冲突时采用受控备用端口，按 `/ok` 校验 readiness。Frontend 通过现有 typed lifecycle client 得到 `agentServerUrl`、`assistantId`，再创建 runtime；不能在 UI 内硬编码 Tauri 最终端口。

浏览器开发走已存在的 `dev:browser`：先单独启动 Agent Server，Frontend 探测 `/ok`，再通过 SDK 搜索 graph/name 为 `agent` 的 assistant。浏览器模式不拥有进程。Tauri 当前也不管理 Provider；Provider 必须按现有独立运行方式可用。

Tool Call Element 加在这条链的最末端，因此不需要新的连接端口、HTTP route、Tauri command 或 Next server。

### 5.2 一次正常工具调用

```mermaid
sequenceDiagram
  participant U as 用户
  participant F as Composer / assistant-ui
  participant G as Agent Server / LangGraph
  participant M as 模型
  participant P as MCP Provider
  participant E as 工程软件
  U->>F: 发送消息
  F->>G: 当前 thread 的标准消息提交 + runConfig
  G->>G: 组装 runtime context / discovery / 工具选择
  G->>M: 模型输入与官方工具 schema
  M-->>G: AIMessage.tool_calls(id, name, args)
  G-->>F: 标准 message/state 更新
  F->>F: 生成 tool-call part，展示运行态
  G->>G: approval policy 与执行 gate
  G->>P: tools/call(name, arguments)
  P->>E: typed adapter 调用工程软件 API
  E-->>P: 软件结果或错误
  P-->>G: MCP content / structuredContent / isError
  G->>G: 官方 adapter 转为 ToolMessage，写入 graph state
  G-->>F: tool_call_id 对应的结果更新
  F->>F: 同一调用更新结果与显示状态
  G->>M: 将工具结果交回模型
  M-->>G: 后续回答或下一批工具调用
  G-->>F: 标准流继续 / 结束
  U->>F: 展开 Request / Result
  F->>F: 仅切换 open，不发起执行请求
```

图中的 Provider 支路用于 MCP 工具。native tools 与 Deep Agents 自带工具在 Agent Server 的官方工具执行路径中完成，不经过 MCP Provider。

“工具已经返回”与“本轮 Agent 已结束”不是一回事。工具结果已经到达时，模型可能仍在生成解释或调用下一个工具。Tool Call 应根据自己的 part 状态显示，而不是根据全局 `thread.isRunning` 统一变换所有卡片。

### 5.3 权威状态归属

| 状态或行为                                           | Owner                                   | Tool Call 的用法           |
| ---------------------------------------------------- | --------------------------------------- | -------------------------- |
| 用户输入、发送、停止、消息呈现                       | assistant-ui runtime                    | 继续通过官方 primitives    |
| thread/run/checkpoint、工具选择、工具执行、interrupt | Agent Server / LangGraph                | 只读 runtime 映射结果      |
| Provider tool schema、session、外部软件 error        | MCP Provider                            | 不在 Frontend 重建 schema  |
| 工程模型真实状态、工程后置条件                       | 工程软件                                | 卡片不能自行推断成功验证   |
| 进程、readiness、受控连接                            | Tauri 或既有 browser development client | 不由 Element 管理          |
| 单条调用的展开/收起                                  | 该 renderer 的 React state              | 允许使用 `useState(false)` |

## 6. 后端数据怎样成为 Tool Call props

### 6.1 官方转换链

本次核对了已安装 `@assistant-ui/react-langchain/src/convertMessages.ts` 和 `langchain_mcp_adapters/tools.py`，确认如下映射：

| 输入                             | 官方转换                         | 前端消费                                            |
| -------------------------------- | -------------------------------- | --------------------------------------------------- |
| `AIMessage.tool_calls[].id`      | `toolCallId`                     | 区分每次调用，不以工具名作为调用 key                |
| `AIMessage.tool_calls[].name`    | `toolName`                       | 真实执行名及默认展示标签                            |
| `AIMessage.tool_calls[].args`    | `args`                           | 已解析参数，流式阶段可能不完整                      |
| 上述 `args`                      | 本版本 `JSON.stringify(tc.args)` | part 的 `argsText`，再传给 Element `request`        |
| `ToolMessage.tool_call_id`       | 与原始调用合并                   | 更新同一个工具 part 的结果                          |
| `ToolMessage.content`            | `result`                         | 字符串或内容块等返回值                              |
| `ToolMessage.status === "error"` | `isError: true`                  | 必须参与错误判断                                    |
| `ToolMessage.artifact`           | `artifact`                       | 独立附加结果，不自动变成 `result`                   |
| runtime 合成的 part status       | `status`                         | 判断 running、complete、incomplete、requires-action |

Tool Call 网页把 `argsText` 描述为流式 JSON 文本；**在本项目安装的 adapter 中，它是当前已解析 args 的序列化**。因此本 spec 承诺“随 upstream 已提供的参数更新”，不承诺逐 token 展示未闭合的原始 JSON。不得为了获得该效果增加手写 SSE parser。

### 6.2 MCP 结果的三个不同概念

```text
MCP CallToolResult.content
  → LangChain ToolMessage.content
  → assistant-ui part.result
  → ToolCall.result（仅显示文本）

MCP CallToolResult.structuredContent
  → ToolMessage.artifact.structured_content
  → assistant-ui part.artifact

MCP CallToolResult.isError
  → ToolMessage.status = "error"
  → assistant-ui part.isError = true
```

这条 artifact 映射是当前 adapters 版本的事实，不建立项目自有的新协议。Frontend 不把 `artifact.structured_content` 解释为另一个 Agent state，也不据此把右侧 Artifact 区域宣称为已接通。

本次通用 Tool Call 默认显示 `result`，保留 `artifact` 由 runtime 持有。它不自动渲染工程表格、图片、资源预览或完整 artifact。若只有 artifact 而可读 result 为空，应显示“工具已返回，未提供文本结果”，不编造摘要。

### 6.3 展示 props 的映射规则

| Element prop            | 建议映射                                                                 |
| ----------------------- | ------------------------------------------------------------------------ |
| `label`                 | `已调用 ${toolName}`，表达调用返回，不宣称工程验证成功                   |
| `activeLabel`           | `正在调用 ${toolName}`                                                   |
| `query`                 | 仅当 `args.query` 是字符串时采用该值，否则为空字符串；不猜通用“主要参数” |
| `request`               | 当前 part 的 `argsText`；不重新严格解析正在更新的参数                    |
| `result`                | 第 6.4 节的只读文本投影                                                  |
| `running`               | 仅在正常分支中取 `status.type === "running"`                             |
| `open` / `onOpenChange` | 当前调用 renderer 的本地折叠状态                                         |
| `className`             | 必要的容器宽度约束，继续使用现有 semantic tokens                         |

`query` 不适合所有工程工具。例如 `code`、`path`、`model_id` 并没有统一业务含义。本稿默认不把代码、长路径或整个参数对象塞进 chip；完整参数仍在 Request 区域。后续专用 renderer 可以在有权威 typed contract 后选择自己的摘要字段。

### 6.4 Result 的只读文本投影

建议在同一 `MyAssistant.tsx` 内定义局部 formatter，规则必须可测且无执行副作用：

1. `undefined`：尚无结果；不以空串代替状态证据。
2. 字符串：原样显示；已完成的空字符串显示“工具已返回，未提供文本结果”。
3. `null`、`false`、`0`：分别显示对应 JSON 文本，不能被 truthy 判断吞掉。
4. 全部为 `{ type: "text", text: string }` 的内容块数组：按顺序以换行连接 text；空数组按空文本结果处理。
5. 其他 JSON 对象/数组：以格式化 JSON 文本显示。媒体块保留其描述；不加载任意远端页面、不执行其中的代码或 HTML。
6. 非 JSON 的异常值或序列化失败：使用“结果无法以文本显示”；不让单个结果使整个 Thread 崩溃，也不因此更改后端执行状态。

formatter 是展示逻辑，不是另一份 Provider output schema。不得读取业务结果内的 `status`、`success` 或自然语言文字来判断通用执行状态。

文本区域应在当前对话宽度内换行或内部滚动；具体以官方组件的实际 CSS 验证。若媒体/base64 或超大文本在真实 fixture 中导致可用性问题，再通过明确的展示长度策略处理，不在本次悄悄截断工程结果。

## 7. 状态规则：不能只传一个 running 布尔值

### 7.1 当前官方 source 的限制

官方 `ToolCall` 只有 `running`，没有 `status`、`isError`、`interrupt`、`approval`、`onRetry` 或 `onApprove` props。其当前 source 在 `running === false` 时直接显示完成勾。

此外，本项目安装的 core 状态归一化在 `result !== undefined` 时可生成 `complete`，同时通过独立的 `isError` 表示工具失败。现有 `ToolFallbackImpl` 没有读取 `isError`，仅把 part status 交给 Trigger。因此以下两种直接替换都不够：

```text
只用 running = status.type === "running"
  → error / pending / cancelled 都可能落到完成勾

isError 时原样 return <ToolFallback {...part} />
  → status=complete 的错误结果仍可能显示 CheckIcon
```

另一个已核实的情况是：停流、没有工具结果时，core 可产生 `requires-action` / `reason: "tool-calls"`。现有通用 fallback 的该分支可能出现 Allow/Deny，再通过 `addResult` 补写 ToolMessage。这不适用于本项目由后端执行的普通工具。

### 7.2 必须遵守的渲染优先级

以下表格定义通用 renderer 的要求；按表中次序评估：

| 信号                                                                     | 呈现                                             | 允许的交互                        |
| ------------------------------------------------------------------------ | ------------------------------------------------ | --------------------------------- |
| `isError === true`                                                       | 错误展示，保留结果，显示“工具执行失败”           | 展开/收起；不自行重试             |
| `status.type === "incomplete"`                                           | 按 runtime 提供的 reason 显示取消/失败/未完成    | 展开/收起；不生成替代结果         |
| `status.type === "requires-action"`                                      | 等待态，显示“等待后端继续”或明确的未返回结果提示 | 本期只读，不挂通用 Approval       |
| 有 unresolved `approval` / `interrupt` 信号                              | 不进入完成态；保持等待说明                       | 仅由另行接通的合法审批 owner 提交 |
| `status.type === "running"`                                              | 官方 Tool Call，运行中动画                       | 展开/收起                         |
| `status.type === "complete"` 且 `result !== undefined`，无错误和待决信号 | 官方 Tool Call，正常返回态                       | 展开/收起                         |
| 其他或 `complete` 但没有结果                                             | 中性“尚未收到工具结果”                           | 只读，不推断成功、取消或审批      |

`null` / `false` / `0` / 空字符串都是“有结果”，与 `undefined` 区分。调用返回的诊断内容可能说明软件尚未配置；通用 renderer 只表示这次诊断调用已返回。

“运行中”也只表达 runtime 认为调用仍在进行，可能包括参数生成或后端等待，不能精确宣称某段 RFEM 代码此刻正在执行。

### 7.3 异常展示复用哪些官方组件

在同一个薄 renderer 中组合现有：

```text
ToolFallback.Root
  ├─ ToolFallback.Trigger
  └─ ToolFallback.Content
      ├─ 中文状态说明
      ├─ ToolFallback.Error（仅安全错误表示）
      ├─ ToolFallback.Args
      └─ ToolFallback.Result（存在结果时）
```

这保留官方折叠、图标和详情显示，不修改 `tool-fallback.aui.tsx`。**本期不挂载 `ToolFallback.Approval`**，不把后端工具改成 human tool，也不调用 `addResult`、part `resume` 或 `respondToApproval`。

对 `complete + isError`，可仅为 Trigger/Error 构造展示用 status：`{ type: "incomplete", reason: "error", error: "工具执行失败，请查看结果。" }`。这份派生值不写回 runtime 或 LangGraph，不替换原始 ToolMessage。无结果且没有可靠原因时采用中性未完成表示，不能伪造“用户取消”。

错误提示必须采用安全的 owner/category/message。不要把未校验的异常对象、stack、credential、进程命令或 environment 打印到 UI。工具参数和工具输出按现有权威边界消费；若发现真实泄露，应由产生该内容的 owner 修复，不能靠卡片折叠来隐藏问题。

## 8. 前端怎样接：最小修改设计

### 8.1 默认 renderer

将新的薄 renderer 与它使用的纯展示 helper 放在现有 [MyAssistant.tsx](../../../apps/desktop/src/components/MyAssistant.tsx)，模块级定义，避免每次 render 创建新的组件类型导致折叠状态丢失。

接入点示意如下；这是待实现的 composition 形状，不是本轮已经写入的代码：

```tsx
// MyAssistant.tsx 中，BackendToolCall 按第 6、7 节实现。
// 它的类型使用官方 ToolCallMessagePartComponent，不复制 interface。
const threadComponents = {
  ToolFallback: BackendToolCall,
};

export function MyAssistant() {
  return (
    <Thread
      modelSelection={useAgentModelSelection()}
      components={threadComponents}
    />
  );
}
```

runtime 初始化、lifecycle、RemoteThreadListAdapter、模型选择和 Todo 状态读取不需要改变。`thread.aui.tsx` 已有需要的入口，也不需要为此增加私有 slot。

组件身份由既有消息与调用 part 拥有。同名多次调用必须保留各自状态；不能改为 `key={toolName}`，不能手写另一个 tools 列表来替代 Thread 已有的 part tree。

### 8.2 为什么不先建一个全量 toolkit

本项目工具由后端运行时 discovery。为了所有工具都使用同一种通用显示，维护每个名称的前端 toolkit entry 会引入重复清单；新的 connector 还可能改变完整执行名。

官方 Thread 已提供全局默认 renderer 插槽，正好满足该需求。工具定义仍留在后端，未知工具也不会因没有前端登记而消失。

### 8.3 什么时候使用官方 backend toolkit

当某个已知工具需要专用参数摘要、工程结果表格或独立交互时，再采用 [Tool UI 的 UI-only 模式](https://www.assistant-ui.com/docs/tools/tool-ui)：

```tsx
const toolkit = defineToolkit({
  [exactBackendToolName]: {
    type: "backend",
    render: SpecificToolUI,
  },
});

const config = AuiConfig({ tools: Tools({ toolkit }) });

<AssistantRuntimeProvider runtime={runtime} config={config}>
  {children}
</AssistantRuntimeProvider>;
```

该示例只说明后续扩展方式：`exactBackendToolName` 必须来自真实名称，`SpecificToolUI` 是对应展示组件。此时仍在原 `ReadyAssistantRuntime` 内配置，不另建 Provider 文件。

纯 `type: "backend"` / `render` 注册无需前端 `execute`、参数 schema、`"use generative"` compiler 或 `withAui`。不调用 `frontendTools` 向本项目 Python 服务重新发送一份工具定义。

默认 renderer 与专用 renderer 的优先级继续是：`part.toolUI` → 通用 `BackendToolCall`。需要独立显示的专用 UI 可以按官方合同声明 `display: "standalone"`，但这不属于本次全局默认替换。

### 8.4 分组、样式与可访问性

本稿保留原有 Tool Group：先展开组，再展开单次调用详情。因此目标 Element 的外观出现在工具组内部；不承诺与官方演示页面的外围布局完全相同。

若讨论后决定“每个工具直接是一行，没有外层分组”，应明确作为另一项布局选择：优先使用现有 `components.ToolGroup` 组合入口；若要求改变真实分组树，则采用官方 `groupPartByType` 中 `"tool-call": []` 和 `"standalone-tool-call": []` 的方式。不要通过 CSS 隐藏标题但保留不可达的折叠内容。

保留官方 `surfaces.tsx`、Base UI Collapsible、Lucide、现有字体和 semantic tokens。应用提供的状态标签采用中文；Element 内部固定的 Request / Result 等官方文字随源组件保留，不为本次建立一套 fork。

验收键盘 Tab、Enter/Space、焦点可见、折叠状态的可访问表达、Light/Dark、长参数、窄对话区、reduced-motion。不能为了注入 `aria-*` 假定 ToolCall 透传任意 DOM props；其 API 只接受已声明 props。若官方 DOM 本身未满足要求，记录实际缺口后做最小可审查修复，不能先宣称自动满足。

## 9. 安装和 Windows 路径处理

### 9.1 本次已完成的只读预检

实际执行了 registry `view` 和 `add --dry-run`，没有实际 `add`：

| 项目                     | 观察结果                                                                |
| ------------------------ | ----------------------------------------------------------------------- |
| registry item            | `@assistant-ui/elements-tool-call`，`registry:component`                |
| 主文件声明               | `components/assistant-ui/elements/tool-call.tsx`，无显式 `target`       |
| 直接 npm dependency      | `lucide-react`                                                          |
| registry dependencies    | 官方 `elements-surfaces`、`collapsible`                                 |
| 主文件 imports           | `@/components/ui/collapsible`、`@/lib/utils`、`./surfaces`              |
| surfaces 依赖            | `tw-shimmer` 和对应 CSS import                                          |
| Windows dry-run 主文件   | 错误展平为 `src/components/tool-call.tsx`                               |
| Windows dry-run surfaces | 错误落到 `src/lib/surfaces.tsx`                                         |
| Collapsible              | 与现有文件相同，CLI 标记 skip                                           |
| 本地 surfaces            | 与 registry 内容在规范换行后相同                                        |
| 现有依赖/CSS             | 已有 `lucide-react`、`tw-shimmer`，`globals.css` 已 import `tw-shimmer` |

这与 [Desktop AGENTS 的 Windows 路径规则](../../../apps/desktop/AGENTS.md) 一致。实际安装后应归位到官方 Elements 目录，不能把本次 dry-run 的错误路径当成新项目结构。

### 9.2 实施阶段命令

在 `D:\AI\Opendesign\apps\desktop` 执行：

```powershell
pnpm exec shadcn info --json
pnpm dlx shadcn@latest view "@assistant-ui/elements-tool-call"
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-call" --dry-run
```

确认输出与待实施 spec 一致后，正式安装命令是：

```powershell
pnpm dlx shadcn@latest add "@assistant-ui/elements-tool-call"
```

执行后检查 `git status --short`、生成路径、imports、依赖与 CSS diff。发生本次已观察到的展平时，只对这次生成的错误路径做机械归位；移动/删除前确认绝对路径位于 `apps/desktop`，不得覆盖用户原有文件。

目标结果：

- 新增 `src/components/assistant-ui/elements/tool-call.tsx`。
- 复用现有同目录 `surfaces.tsx`，不留下 `src/lib/surfaces.tsx` 副本。
- 复用现有 `src/components/ui/collapsible.tsx`。
- 保留当前 [components.json](../../../apps/desktop/components.json) 的 aliases 和 `base-nova`。
- 不用 `--path` 替代多文件 registry 目标解析，不重新运行 `assistant-ui init`。

依赖、lockfile、CSS 是否产生实际改动以实施时 CLI diff 为准。本次预检没有发现为该组件新增运行依赖的必要，不要求整体升级 assistant-ui 或重装 Thread。尤其不能用整份 Thread 覆盖掉现有 Composer、Todo 等局部组合。

## 10. 新增、修改与复用文件清单

### 10.1 当前这轮文档工作

只新增本 spec：`docs/superpowers/specs/2026-09-07-assistant-ui-tool-call-design.md`。不把目标能力提前登记为“已实现并接通”。

### 10.2 讨论通过后的推荐实现文件

| 动作       | 文件                                                                   | 修改内容及原因                                                                                   |
| ---------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| 新增       | `apps/desktop/src/components/assistant-ui/elements/tool-call.tsx`      | 官方 CLI 生成的 Element，保留官方内容与文件名                                                    |
| 修改       | `apps/desktop/src/components/MyAssistant.tsx`                          | 增加薄 renderer、局部文本 formatter、状态展示分支，并传入 Thread 官方 components prop            |
| 修改       | `apps/desktop/src/components/__tests__/MyAssistant.test.tsx`           | 覆盖真实业务映射、异常/缺结果行为与单 runtime 接入；复用现有 owner test，不另建 wrapper 测试目录 |
| 修改       | `apps/backend/agent-server/tests/fixtures/deterministic_chat_agent.py` | 增加隔离的工具调用场景，输出真实 LangChain messages；保留已有文本/Todo 场景                      |
| 新增       | `apps/desktop/tests/e2e/tool-call.spec.ts`                             | 通过真实 fixture server + SDK + runtime + DOM 验证调用呈现与历史恢复                             |
| 修改       | `apps/desktop/docs/architecture.md`                                    | 记录通用 Tool Call 映射、异常展示与审批仍未接通的边界                                            |
| 修改       | `apps/desktop/docs/frontend-engineering.md`                            | 记录 Thread 官方 slot 的本地 composition owner                                                   |
| 修改       | `apps/desktop/docs/design-system.md`                                   | 记录正常 Tool Call 和异常 primitives 的组件组合                                                  |
| 修改       | `docs/status.md`                                                       | 用实际证据分别登记工具呈现与审批流程，不合并宣称全部完成                                         |
| 修改       | `docs/development/testing.md`                                          | 登记工具 fixture、E2E 和真实执行验证边界                                                         |
| 修改       | `docs/CHANGELOG.md`                                                    | 实现后记录用户可见展示变化                                                                       |
| 评估更新   | `docs/architecture/overview.md`                                        | 若其工具 UI 缺口描述与实现后状态不符，准确更新该句                                               |
| 条件性修改 | Desktop `package.json`、`pnpm-lock.yaml`、`src/app/globals.css`        | 仅接受真实安装产生且确有必要的 dependency/CSS 变化                                               |

### 10.3 复用且预期无需修改的 owner

| 文件/区域                                           | 原因                                                      |
| --------------------------------------------------- | --------------------------------------------------------- |
| `thread.aui.tsx`                                    | 已有 `components.ToolFallback`、`part.toolUI` 与 grouping |
| `tool-fallback.aui.tsx` / `tool-group.aui.tsx`      | 原样复用官方 primitives 和分组                            |
| `surfaces.tsx` / `ui/collapsible.tsx`               | 当前与所需 registry dependency 兼容                       |
| Root/chat layouts、Sidebar、Todo、Artifact 组件     | 不改变页面结构或权威状态                                  |
| `lib/agent-server/thread-list-adapter.ts`           | 不改变 thread 列表、标题和 hydration 合同                 |
| Frontend lifecycle client/hook 与 `src-tauri/**`    | 不改变启动、IPC、端口或进程所有权                         |
| Agent Server `app/agent/**` 生产代码                | 已有标准调用/结果/审批合同，UI 不要求后端改 schema        |
| Agent Server `langgraph.json`、dependency/lock      | 保持当前 SDK/HTTP 和官方 middleware 版本                  |
| MCP Provider 生产代码、工具 schema、dependency/lock | 继续按标准 MCP 发现和执行，不增加前端绑定                 |

### 10.4 接入后的目录形状

```text
apps/
├─ desktop/
│  ├─ src/
│  │  ├─ app/                                  # 既有 routing-only 结构
│  │  ├─ components/
│  │  │  ├─ MyAssistant.tsx                     # runtime/Thread owner + 薄工具展示
│  │  │  ├─ __tests__/MyAssistant.test.tsx
│  │  │  ├─ assistant-ui/elements/
│  │  │  │  ├─ thread.aui.tsx                   # 既有官方 slot
│  │  │  │  ├─ tool-call.tsx                    # 新增，官方 registry
│  │  │  │  ├─ tool-fallback.aui.tsx            # 异常/等待展示 primitives
│  │  │  │  ├─ tool-group.aui.tsx               # 原有外层分组
│  │  │  │  ├─ surfaces.tsx                     # 共用视觉 tokens
│  │  │  │  └─ todo-list.tsx                    # 独立消费 graph.todos
│  │  │  └─ ui/collapsible.tsx
│  │  ├─ hooks/use-agent-server-lifecycle.ts
│  │  └─ lib/agent-server/
│  ├─ tests/e2e/tool-call.spec.ts                # 新增
│  └─ src-tauri/                                # 无新增 IPC
└─ backend/
   ├─ agent-server/
   │  ├─ app/agent/                             # 生产 graph/middleware 复用
   │  └─ tests/fixtures/deterministic_chat_agent.py
   └─ mcp-providers/dlubal-rfem/                 # Provider 合同复用
```

不新增 `tool-runtime`、`tool-store`、全量 schema/manifest、tool execution service 或独立 toolkit 文件。

## 11. 审批怎样连接，以及为什么本次不能误接

这一节说明完整线路和后续实施约束，不把审批列为本次普通 Tool Call 展示的交付能力。

### 11.1 当前后端合同

`ApprovalPolicyMiddleware` 根据当前 discovery、annotation、policy 和 run context 评估调用。需要人工时调用官方 HITL middleware，graph 暂停并持有 checkpoint；批准后还要经过最终执行 gate。

本项目当前只允许 `approve`、`reject`。已安装的 request 结构是：

```text
interrupt.value
  ├─ action_requests: [{ name, args, description? }, ...]
  └─ review_configs:  对应工具允许的决策配置
```

同一个 interrupt 批次按 `action_requests` 原顺序产生 `decisions`，例如：

```json
{
  "decisions": [
    { "type": "approve" },
    { "type": "reject", "message": "用户拒绝此次操作" }
  ]
}
```

reject 使用当前官方类型的 `message`。不默认支持 edit、always allow、session grant，也不复制本地 integration test 中测试专用的 `Command.update` 授权数据作为 UI 实现。

### 11.2 将来的 Frontend 官方连接方式

```text
同一个 MyAssistantProvider / useStreamRuntime
  → useLangChainInterrupts() 或单 interrupt hook
  → runtime validation + 显示后端要求的 action_requests
  → 用户决定（仅 allowed_decisions）
  → useLangChainRespond(payload)
       或 useLangChainRespondAll({ [interruptId]: payload })
  → upstream useStream.respond / respondAll
  → 同 thread、同 interrupt namespace 的 LangGraph resume
  → 后端最终 gate
  → ToolMessage + 后续模型输出
  → 原 Tool Call 更新显示
```

多个 pending interrupts 应按官方 `respondAll` 一次性提交 ID → payload 映射，不能依次调用单响应而让第一条 resume 启动新 run 后搁置其余 interrupt。同一个 interrupt 内的多个 action 仍是一份有顺序的 `decisions` 数组，这是两种不同的批次维度。

不能只凭 `toolName` 关联审批和卡片：同名工具可能重复调用，request 也不保证有独立 `tool_call_id`。完整审批 UI 应以 interrupt ID 和请求顺序为依据；无法可靠对应时，采用独立的批次审批呈现，不伪造一对一关系。

`useLangChainRespond` 和 `RespondAll` 是本项目 adapter 的官方恢复接口。Tool UI 文档中的 `respondToApproval` 主要针对实现该 gate 的 runtime；通用 `resume({ approved: true })` 示例也不是本项目 HITL 的 `{ decisions: [...] }` 合同。

### 11.3 本期必须保持的边界

- `requires-action` 不等于本项目已经拿到可审批 payload。
- 点击 Tool Call 折叠按钮不能调用 `respond`、`addResult` 或任何后端工具。
- 停流时没有结果不能显示 Allow/Deny 让用户“补结果”。
- 不用前端 `setState` 把等待调用标成成功；等待官方 ToolMessage。
- 现有 runtime 的 per-run model config 在同一会话中的 resume 有官方继承逻辑，但记录不会自动跨页面刷新保留；完整审批接入必须额外验证刷新后的 resume context，不假定已经解决。
- 多次点击、响应失败、审批过期、历史 hydration 后的 pending 恢复，均属于完整审批交付的必要验收，不能由本次视觉替换推定。

## 12. 验证设计与验收标准

### 12.1 测试分层

| 层                                                  | 验证什么                                                | 不能证明什么                         |
| --------------------------------------------------- | ------------------------------------------------------- | ------------------------------------ |
| Jest / Testing Library                              | 本项目 formatter、状态选择、禁止伪审批、props 接入      | 真实流、浏览器布局、实际工具执行     |
| Desktop Playwright + deterministic LangGraph server | SDK → runtime → part → Element、折叠、会话切换、刷新    | 真实模型选择工具、MCP Provider、RFEM |
| 已有 Agent Server focused/full pytest               | fixture 改动不破坏 Agent contract；已有 middleware 回归 | 新 UI 的浏览器表现                   |
| 可选 isolated MCP adapter contract probe            | 标准 content / artifact / isError 的跨 adapter 映射     | RFEM 工程后置条件                    |
| 真实 Desktop / model / Provider smoke               | 实际环境下的一次完整调用线路                            | 一次通过以外的所有工具和工程正确性   |

不得用“把 ToolCall props 写死”的 screenshot 证明官方 runtime 已连接。现有 fixture 要输出真正的 `AIMessage.tool_calls` 和匹配 `ToolMessage.tool_call_id`，让已安装 adapter 自行完成转换。

### 12.2 必须覆盖的场景

| 场景                               | 验收要求                                                          |
| ---------------------------------- | ----------------------------------------------------------------- |
| 正常调用，参数逐步可用             | 同一卡片更新参数；JSON 尚不完整或字段缺失不崩溃；没有前端执行请求 |
| 正常有文本结果                     | 显示返回态；展开后能看到 Request / Result                         |
| 对象、文本块数组                   | 可读文本/JSON 投影正确，块顺序保留                                |
| `null`、`false`、`0`、空串、空数组 | 都不因 truthy 判断丢失；与 `undefined` 区分                       |
| `complete + isError`               | 明确失败，不能显示正常完成勾                                      |
| runtime 明确取消/错误              | 使用对应显示；不能把取消改成成功                                  |
| 停流但没有 ToolMessage             | 显示未收到结果/等待，不出现 Allow/Deny，不发送替代 ToolMessage    |
| graph interrupt                    | 等待呈现；本期无审批按钮，不宣称审批完成                          |
| 同名两次调用、多个工具             | 按调用 identity 独立更新，展开状态不串位                          |
| 工具完成但模型继续输出             | 已完成工具不因全局 run 尚在进行而继续旋转                         |
| 切换会话、历史 hydration、刷新     | 从后端历史重建结果；不闪现上一会话详情，不重新执行工具            |
| 已注册专用 renderer                | `part.toolUI` 优先，通用 renderer 不覆盖它                        |
| 展开/关闭、多次点击                | 只产生 UI 状态变化；后端 run/tool 数量不增加                      |
| Light/Dark、窄对话区、长文本、键盘 | 不横向撑坏 Thread，可操作且焦点可见                               |
| Todo 与 Tool Call 同时出现         | Todo 仍从 `graph.todos` 来；工具卡片不重建计划                    |

参数更新 fixture 应按可控的 message/state 更新验证；如果要声称支持真实 token 级 tool args streaming，则必须另有真实模型/官方 stream 证据。本版本的 `argsText` 限制不能由 fixture 假装消除。

### 12.3 实施阶段验证命令

在 Desktop 目录：

```powershell
pnpm run typecheck
pnpm test -- src/components/__tests__/MyAssistant.test.tsx
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm exec playwright test tests/e2e/tool-call.spec.ts
pnpm run test:e2e
pnpm run test:e2e:browser
```

扩展 Agent Server fixture 后，在其独立目录：

```powershell
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q
```

在仓库根目录：

```powershell
pwsh -NoProfile -File scripts/tests/check-docs.ps1
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
```

修改代码后按仓库规则运行 `graphify update .`；本轮仅新增 spec，不执行代码图更新。源码没有触及 Tauri/Provider 时，不把与本次无关的全量 Rust/真实 RFEM 测试作为已经执行项。

Playwright 与 ESLint 串行执行，避免 E2E 临时目录清理影响 lint。默认测试服务使用 `3000` / `8123`；遇到用户已有服务应保留进程并记录限制，不能自行占用或终止。已有 [status](../../status.md) 记录过默认 E2E 的资源/断言限制及 lint 问题，它们是历史证据，实施时需重新核实，不能预写为本次通过或失败。

真实 smoke 按 [开发环境](../../development/setup.md) 启动 `pnpm run tauri dev`，使用真实配置并选无副作用调用。需要真实工程修改的测试另按用户授权范围执行。浏览器截图不能替代 Tauri WebView 或 RFEM 证据。

### 12.4 完成判据

实现后的能力说明应至少分开写：

1. “Tool Call 普通工具呈现”是否已实现并接通，以及哪些 deterministic / real checks 已执行。
2. “错误、取消、缺结果展示”是否通过状态矩阵。
3. “人工审批产品 UI / resume flow”仍未实现，或在独立变更中拥有自己的证据。
4. “真实 MCP / RFEM 工程验证”是否做过，具体限制是什么。

只安装 Element、只通过 TypeScript 或只展示一张静态卡片，都不足以完成本 spec。

## 13. 推荐实施顺序和回退方式

这是一份设计级实施顺序，尚不是逐任务执行计划：

1. 重新确认当前 worktree、package 和 registry 输出，安装官方 Element 并检查 Windows 路径。
2. 在已有 `MyAssistant.tsx` 完成默认 renderer 与安全状态投影，走 Thread 官方 slot。
3. 扩展现有 owner 测试和 deterministic fixture，完成真实 runtime/browser 链验证。
4. 同步最近的架构、状态与测试文档，只报告实际通过项与限制。
5. 需要真实环境证明时执行对应 smoke，单独记录 tool return 与工程后置检查。

回退 UI 时移除 `MyAssistant` 的该 slot override 即可回到原 Thread 默认呈现；仅移除本次新增且不再引用的文件或依赖。没有 message/checkpoint migration、MCP config migration 或后端数据回滚。原 fallback 的既有行为也会随 UI 回退而恢复，不能把 UI 回退说成解决了其状态/审批缺口。

## 14. 本次取证和审阅说明

本稿已核对：适用 AGENTS、当前 Desktop/Agent Server/Provider 架构、相关 source/test、官方 Tool Call / Thread / Tool UI / LangChain Runtime 文档、官方后端指导、已安装包的转换和状态源码，以及官方 registry 的只读预览。Graphify 仅用于导航，结论以当前 source 和官方合同为准。

只读预检发现的关键差异已纳入设计：Windows 路径展平、`argsText` 的本地序列化方式、`complete + isError`、无结果 `requires-action`、MCP structured result 位于 artifact，以及 HITL 当前 `args` / `decisions` 合同。

本轮没有执行应用测试、启动服务、调用模型或 RFEM；这些都是上述实施阶段的验收工作。文档校验结果由本轮交付消息报告，不与产品运行验证混写。

该文件是供当前需求讨论的临时 spec。实施完成后，稳定规则进入第 10 节列出的长期文档，再按 [文档治理](../../governance.md) 处理临时记录。
