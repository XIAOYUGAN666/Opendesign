# 聊天附件完整流程设计

日期：2026-09-27。状态：**用户已授权实施；代码进入集成验证，完整验收尚未全部通过**。

本文保存官方资料检索与设计要求；当前实现证据见 [当前状态](../../status.md)。用户已确认本地优先、模型直接阅读、原件工具处理以及 Microsoft MarkItDown“通用文档文本提取能力”，并授权在当前会话和分支完成实施。Knowledge/MinerU/Qdrant 的现有解析边界保留。

实施裁决：受限提取改用 Microsoft 文档支持的 Docker 容器，仍调用同一官方 Python library，复用 API 的 Dockerfile 和独立 lock。容器由 API 拥有，无网络、无 Host 文件挂载、不继承密钥，并限制资源和输入/输出。它不是新业务服务或 MCP。真实 Tauri 验收不能由浏览器 fixture 代替，见 [ADR 0016](../../architecture/adr/0016-use-local-chat-attachments.md)。

## 1. 目标与范围

在现有 Project-bound Thread 内完成选择／拖放／粘贴文件、暂存、上传、移除、发送、模型阅读、文件工具处理、历史展示、下载和失败恢复。保留当前 assistant-ui 单 runtime、LangGraph Thread、Deep Agents harness、API Server 业务存储和 Thread-scoped E2B 边界。

“按照官方做法”具体指：

- UI 使用 assistant-ui 官方 Elements、Primitives 和官方 CLI；附件列表、草稿、提交状态由 assistant-ui 管理。
- 使用官方 `AttachmentAdapter`、`useStreamRuntime`、LangGraph SDK/HTTP、LangChain content blocks 与 middleware。
- 文件工具使用 Deep Agents 原有 `read_file/ls/glob/grep/execute`、`CompositeBackend`、`BackendProtocol` 和现有官方 E2B integration。
- 通用文档文本提取使用 Microsoft MarkItDown 官方 Python library，由 API Server 调用并保存 Markdown 派生文件；不自研格式解析器，不另建 MarkItDown MCP 服务。
- API Server 的文件记录、鉴权、原件存储及上述 extension point 的适配实现属于应用必须提供的业务接线。官方没有替 OpenDesign 提供本地存储、Project 权限和跨服务文件事务的现成实现。
- 不另造消息协议、上传状态管理框架、文件工具全集、Agent runtime、通用预览器、解析引擎或第二套会话数据库。
- 文件规划遵循“先用现有官方组件与公开扩展点，再补必要业务接线”：不为附件另建一套消息 UI，不把每个辅助函数预先拆成一个模块。§11 逐项说明官方复用项、不可省略的应用职责及撤销的文件建议。

本次包含输入附件的下载和重新读取；Agent 新生成产物的完整 Artifact 工作台、自动加入 Knowledge、自动 OCR／MinerU／Qdrant 摄取、任意文件在线编辑不属于本 spec。工程文件可被保存和交给现有授权工具处理，不因此宣称所有工程格式都已可解析。

## 2. 调研依据

### 2.1 官方文档清单

已从 assistant-ui documentation MCP 的全站页面目录及搜索继续展开，而非仅阅读用户给出的三个附件。下列结论同时与当前已安装包源码交叉核对。

| 官方资料 | 本设计采用的结论 |
| --- | --- |
| [Composer Attachments](https://www.assistant-ui.com/elements/composer-attachments) | Runtime 与 standalone 是两条使用方式；产品采用 runtime 状态，不另建附件数组 owner。 |
| [Attachment](https://www.assistant-ui.com/elements/attachment) | 暂存附件与消息附件有不同删除语义；默认图片预览不等于通用文档预览。 |
| [File](https://www.assistant-ui.com/elements/file) | Thread 已注册 File renderer；`sourceType=id` 不会自行解析下载链接，应用须提供可用资源。直接复用 File 及其官方子组件，不重做文件卡片。 |
| [File Attachments guide](https://www.assistant-ui.com/docs/guides/attachments) | adapter 的 add/send/remove、进度、提交等待、取消和失败恢复；AI SDK 的默认能力不能泛化到所有 runtime。 |
| [Attachment adapters API](https://www.assistant-ui.com/docs/api-reference/adapters/attachments) | add 可以返回 AsyncGenerator；send 接收可选 AbortSignal；以实际类型为准。 |
| [Custom attachment uploads](https://www.assistant-ui.com/docs/integrations/attachments/custom-adapter) | 将原件移出消息历史，通过 adapter 连接存储；S3 presign 示例是部署示例，不是必须新增 Next API route。 |
| [Assistant Cloud attachments](https://www.assistant-ui.com/docs/cloud/attachments) | 官方提供云文件服务，但这与本次已确认的本地原件策略不同。 |
| [LangChain runtime](https://www.assistant-ui.com/docs/runtimes/langchain) | 沿用 useStreamRuntime；Graph state 是消息事实源，adapters 是现有接入口。 |
| [Runtime adapter context](https://www.assistant-ui.com/docs/api-reference/adapters/runtime) | 使用官方 adapter context 注入 thread-scoped 能力。 |
| [Message primitives](https://www.assistant-ui.com/docs/primitives/message) | File slot 与 sourceType=id 可承载 opaque storage ID；LangChain-family converter 支持它。 |
| [Attachment primitives](https://www.assistant-ui.com/docs/primitives/attachment) | 使用 iterator/context，已发送附件不提供 Remove。 |
| [Mentions / Lexical](https://www.assistant-ui.com/docs/guides/mentions) | 保留官方 LexicalComposerInput 与 directive；不能假设 textarea 的粘贴实现自动存在于 Lexical。 |
| [Deep Agents multimodal](https://docs.langchain.com/oss/python/deepagents/multimodal) | 直接多模态消息与文件工具阅读均受模型能力约束；长期媒体应保留可重取原件。 |
| [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends) | 官方 CompositeBackend 与 BackendProtocol 是适配外部存储的扩展点。 |
| [LangChain multimodal messages](https://docs.langchain.com/oss/python/langchain/messages#multimodal) | 模型调用使用标准 image/file/text blocks，不自行拼各厂商请求。 |
| [LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/custom) | 在官方 model-call hook 中临时解析附件引用，不重写 run loop。 |
| [OpenAI file inputs](https://developers.openai.com/api/docs/guides/file-inputs) | 文件类型能力与 Responses／Chat Completions 接口有关；PDF、表格与 Office 不可统一宣称等价支持。 |
| [DeepSeek vision](https://api-docs.deepseek.com/guides/vision/) | 当前官方检索结果包含 vision 与模型别名变化；页面全文抓取失败，不能据旧模型名推断能力。 |
| [FastAPI request files](https://fastapi.tiangolo.com/tutorial/request-files/) | 使用官方 UploadFile／multipart 入口，有界消费文件数据。 |
| [FastAPI responses](https://fastapi.tiangolo.com/advanced/custom-response/#fileresponse) | 原件下载使用 FileResponse／必要时 StreamingResponse；鉴权与对象范围属于应用，不手写 HTTP 文件传输协议。 |
| [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/#caveat) | BackgroundTasks 不是持久任务队列；不能据此承诺转换任务的重启恢复或 CPU 任务隔离。 |
| [Python subprocess](https://docs.python.org/3.12/library/subprocess.html#subprocess.run)、[Windows asyncio](https://docs.python.org/3.12/library/asyncio-platforms.html#windows) | 标准库提供子进程执行与超时终止；Windows SelectorEventLoop 不支持 asyncio 子进程接口。有限转换调用应适配现有事件循环，不自研通用执行器。 |
| [Tauri configuration](https://v2.tauri.app/reference/config/#windowconfig) | Windows HTML5 拖放要求关闭 Tauri 原生 drag handler；现状已有 dragDropEnabled=false。 |
| [Microsoft MarkItDown README](https://github.com/microsoft/markitdown) | 使用官方 Python library 将通用文档转为适合文本分析的 Markdown；可选依赖按需安装，plugins、OCR、LLM 图片描述与 Azure 能力不默认开启。 |
| [MarkItDown PDF converter](https://github.com/microsoft/markitdown/blob/main/packages/markitdown/src/markitdown/converters/_pdf_converter.py) | 当前 main 使用 PDF 文本／表格提取，不据此承诺扫描件 OCR、公式或复杂版式完整还原。 |
| [MarkItDown Excel converters](https://github.com/microsoft/markitdown/blob/main/packages/markitdown/src/markitdown/converters/_xlsx_converter.py) | 工作表可转 Markdown 表格；这不是 Excel 计算引擎，不据此承诺公式重算、图表理解或工作簿编辑保真。 |
| [MarkItDown dependency declarations](https://github.com/microsoft/markitdown/blob/main/packages/markitdown/pyproject.toml) | 仅在 API Server 独立环境选择 PDF、Word、PowerPoint、Excel 所需 extras；实际版本及依赖由该 unit 的 pyproject/uv.lock 固定。 |

官方页面中的部分示例采用 AI SDK、云存储或不同时间的 API。迁移时以本项目锁文件、实际导出类型与 contract test 为落地依据。不存在“把所有示例原样复制即可全链路工作”的单一官方模板。

MarkItDown 依据是本次检索的官方 README 与 main 源码，不是已安装版本的运行证据；本轮没有安装或实测该库。实施前需选择兼容 API Server Python 版本的正式发行版并锁定，验证下文使用的官方转换入口、格式与资源约束。

### 2.2 当前代码事实

| Owner／文件 | 本次观察 | 缺失或限制 |
| --- | --- | --- |
| `apps/desktop/src/components/MyAssistant.tsx` | 唯一 useStreamRuntime + AssistantRuntimeProvider；使用既有 remote thread-list adapter | 未注册 attachment adapter。 |
| `apps/desktop/src/components/assistant-ui/elements/thread.aui.tsx` | 已有附件 capability gate、Dropzone、AddAttachment、ComposerAttachments、UserMessageAttachments 与 File/Image Parts；输入使用 Lexical | UI 源存在不代表上传或后端可用。 |
| `apps/desktop/src/components/assistant-ui/elements/attachment.aui.tsx` | 已有官方附件 tile、上传／错误状态、移除与图片对话框 | 文档类型并无完整预览／下载业务。 |
| `apps/desktop/src/hooks/use-attachment-src.ts` | 本地 File 使用 object URL；图片 content 提供远端 src | 不解析应用的 opaque storage ID。 |
| `apps/desktop/src/components/assistant-ui/elements/file.tsx` | 支持 sourceType=id；该类型不直接输出下载链接 | 需要应用以鉴权 API 解析 ID 后提供下载行为。 |
| `thread.aui.tsx` 的 `UserFilePart`／`UserImagePart` | 已有消息 Part 组合位置，分别调用官方 File／Image | 原建议另建 `components/chat/attachments/message-attachment-part.tsx` 并非必要，改在现有位置接入资源解析结果。 |
| `@assistant-ui/react-langchain/src/converter.ts` | getMessageContent 展平 attachment.content；支持 file source_type=id/url/base64、filename；纯附件有上游文本占位处理 | 不应自行补空格或再次手动发送。 |
| 同包 `convertMessages.ts` | HumanMessage 的 content 转为用户消息 Parts，未重建原始 attachments 数组 | 刷新后不能只依赖 UserMessageAttachments；需 File renderer。 |
| 同包 `useStreamRuntime.ts` | onNew 经官方 thread 初始化和 submit 发 content | 不假设任意 attachment metadata 会随消息保存。 |
| `@assistant-ui/core/src/react/runtimes/useExternalStoreRuntime.ts` | 当前 adapter context 只读取 modelContext、feedback、history；附件 capability 取自显式 store.adapters | 不可仅依赖 remote thread-list 的 per-thread adapter context 注入附件。 |
| `apps/backend/agent-server/app/agent/params/backend/factory.py` | CompositeBackend 已用于 skills、memories、上下文卸载与执行 backend | 没有聊天附件挂载。 |
| `apps/backend/agent-server/app/agent/params/backend/lazy_project.py` | 第一次 workspace 工具才启动 Thread 执行环境 | 附件直读不能破坏此约束。 |
| `apps/backend/api-server/src/modules/knowledge/artifacts/store.py` | 原件存储属于 Knowledge 专用 aggregate，要求 knowledge 根目录 | 不是现成通用聊天附件服务，不能跨 module import 后冒称复用完成。 |
| API Server `infrastructure/app_factory.py`／`modules/knowledge/ingestion/worker.py` | 已有 app/lifespan、Windows Selector event-loop 配置与 Knowledge 专用 worker | 专用 worker 不是通用转换 SDK；不复制或跨 module 导入。不能假定 AnyIO/asyncio 子进程调用在当前 Windows loop 下可用。 |
| `apps/desktop/src-tauri/tauri.conf.json` | static export；主窗口 dragDropEnabled=false | 未进行本次真实 WebView 文件入口验证。 |

已安装前端基线：React adapter 0.15.22、react-langchain 0.0.33、Core 0.3.21、react-lexical 0.2.15；Agent 声明 deepagents 0.7.18、langchain 1.4.2、langchain-core 1.6.4、langgraph 1.2.11、langchain-e2b 0.0.6。现有 uv override 明确记录 E2B integration 的版本兼容边界。以上是源码／配置证据，不是本次运行测试结果。

工作树已有 MyAssistant、Thread、Composer references、依赖等用户改动；实施必须基于这些当前内容，不能还原它们或用 CLI 覆盖整份 Thread。

## 3. 方案比较与推荐

| 方案 | 好处 | 不满足之处 | 结论 |
| --- | --- | --- | --- |
| SimpleImage／SimpleText adapters 内嵌 | 官方现成、小文件链路短 | bytes／文本进入历史，不能满足本地原件管理与完整文件工具流程 | 只可用作隔离兼容性对照，不是最终方案。 |
| 所有附件先进入 E2B | 文件工具可直接使用 | 看图也依赖 E2B；实例回收后仍需要原件恢复；不应把沙箱当持久库 | 不采用。 |
| API 原件 + 官方 adapter／content blocks + 官方 backend 接口 | 可持久引用、模型按需直读、工具按需执行，沿用当前 owner | 需实现窄的业务 API、引用解析与存储 adapter | **推荐方案，以下据此设计。** |

Assistant Cloud 已作为官方现成替代方案研究；用户明确选择本地优先，不引入其文件存储、账号或 Thread ownership。

在推荐方案上增加 MarkItDown 文本提取层：附件传输仍走官方自定义 AttachmentAdapter，原件仍由 API Server 拥有。MarkItDown 只产出可供模型／文件工具阅读的派生 Markdown；图片直接阅读、PDF 原生多模态输入及工程原件工具处理仍保留。它不取代现有 Knowledge 解析／摄取链，也不负责 RAG。

## 4. Owner 与数据流

```mermaid
flowchart LR
    UI[官方 Composer / Attachment Elements] --> AA[官方 AttachmentAdapter 的应用实现]
    AA -->|上传授权范围| AC[Agent 附件控制 HTTP]
    AC -->|已校验 Thread 范围| API[现有 API Server / attachments 模块]
    AA -->|File bytes / public HTTP| API
    UI -->|官方 useStreamRuntime / LangGraph HTTP| AG[Agent Server / Deep Agents]
    API --> DB[(PostgreSQL 附件记录)]
    API --> B[(本机私有原件)]
    API -->|按需提取 / 官方 Python library| MD[MarkItDown]
    MD --> D[(本机私有 Markdown 派生文件)]
    API --> D
    AG -->|agent-internal HTTP| API
    AG -->|临时标准多模态 blocks| M[当前模型]
    AG -->|CompositeBackend / BackendProtocol| R[只读附件挂载]
    R --> API
    AG -->|首次文件执行时 aupload_files| E[当前 Thread 的 E2B]
```

- Frontend：用户 File、预览 blob URL、官方 adapter 回调及 server DTO 的展示。不存在另一套上传 store／消息副本。
- Tauri：保持 lifecycle、loopback connection 与 Windows 权限；聊天使用 WebView File API，不增加读取任意 host path 的 IPC。
- API Server：附件原件、摘要、大小、MIME、上传事务、持久引用与保留策略；MarkItDown 转换任务、派生 Markdown、来源记录与缓存生命周期。
- Agent Server：验证实际 Thread／Project binding、run 输入、模型能力、引用解析、BackendProtocol 和 E2B 副本准备。
- MCP Provider：无新增附件存储职责。对工程软件的打开／修改继续走现有 Provider contract 和权限。

Knowledge picker 的原始路径不进入 WebView 规则保持有效；聊天 File API 不读取或转发 host absolute path。Frontend 到 API、Agent 到 API 均为现有架构允许的明确 HTTP boundary。

## 5. 消息引用：使用官方类型而非自定义消息协议

### 5.1 持久形式

所有应用拥有的附件以官方 FileMessagePart 携带 opaque storage ID。图片在暂存 UI 中仍可使用 `type=image` 与 `file` 显示缩略图；持久引用统一使用可携带 storage ID 的 file part，服务端模型调用时再转换为 image block。

示意值，不是另行手写的 schema：

```ts
{
  type: "file",
  data: attachmentId,
  sourceType: "id",
  mimeType: verifiedMimeType,
  filename: displayName,
}
```

官方 converter 转成 LangChain `file` block，保留 `source_type=id`、`id`、`mime_type` 和文件名。LangGraph 保存该消息；API 保存原件。该 ID 是本应用存储引用，**不是**模型厂商 Files API 的 file_id，不允许未经解析直接发送给厂商。

用户上传消息不保存 File／blob URL／临时 localhost URL／bearer query／base64 原件。API 端口或凭据变化时，客户端用当前 connection + ID 重新访问。显示名仅用于显示，不能成为存储路径。

提取结果不新增一份用户消息附件，也不把 Markdown 全文写入上传消息。原始 File part 始终引用原件；派生文件由 API 记录其来源 attachment ID，并通过只读虚拟目录提供。转换状态是服务端 DTO 的展示投影，不成为第二套 Composer 状态。

该约束针对上传输入，不宣称 Deep Agents 的多模态 ToolMessage 永远不含媒体 bytes：官方 read_file 可能产生带 base64 的工具结果，并随官方 checkpoint 保存。首版遵循官方行为，设置读取预算并在验收中测量 checkpoint 体积；不为追求“零 bytes 历史”另写工具协议或改写官方 offloading。

### 5.2 发送与历史展示

- 暂存阶段使用既有 `ComposerAttachments` 和 `AttachmentPrimitive`，读取官方 attachment 状态。
- 发送后官方 LangChain runtime 的权威消息落在 content Parts。沿用 `thread.aui.tsx` 的 `UserFilePart` 和 `MessagePrimitive.Parts` File slot，取得本地 ID 的资源解析结果后传给现有官方 File／Image；确需大小、下载状态时组合 `File.Root/Icon/Name/Size/Download` 与已有官方 Button／Dialog。不新增 `components/chat/attachments/` 或另一套附件卡片，不人为填充平行 attachments 数组。
- 可选的官方 `MessageAttachments` 外观同样只消费权威 Parts 的投影；首版优先复用已安装的 File/Image，避免为同一功能增加一套 UI。
- 未授权、缺失或损坏时仍显示原消息中的文件名及明确错误；不能因为预览失败隐藏整条消息。
- 图片通过鉴权 fetch 获取 Blob 后生成 object URL；离开对应视图、连接变化或切 Thread 时撤销。文档下载同样鉴权，不将 token 拼入链接。
- 这一步采用一个窄的 `use-attachment-resource.ts` 管理请求取消、资源状态和 object URL 释放，使用现有 API lifecycle context 与附件 HTTP client。只向官方展示组件提供临时 props；不能改写 runtime 的原始 File part，不能把 Blob URL 写回消息。大文档按下载操作取 bytes，不因展示历史批量预取原件；图片预览有并发与体积预算。`file.tsx`／`image.tsx` 不导入业务 client、不重新实现视觉组件。
- 首版不嵌入 PDF／Office viewer；PDF／Office 可下载，图片有放大查看。文件内容可被 Agent 读取与能在界面内编辑是两项不同能力。
- 文档卡片可展示“未提取／提取中／文本可用／未提取到文本／提取失败”等安全状态；原件下载在转换失败后仍可用。上传进度与文本提取状态分别展示，不能把上传成功标成“已理解”。
- 编辑历史消息沿用官方 edit／branch；未改变的 File parts 不重传，删除引用只影响新分支，旧分支原件继续保留。不得为修正附件另建消息转换器。

官方 `AttachmentAdapter` 只定义 accept/add/send/remove，没有本应用私有 ID 的鉴权读取回调；官方 `File.Download` 对 ID 不生成链接，`MessageAttachments` 也要求应用提供 `onOpen`。因此资源解析接线仍是必要应用代码，取消独立组件文件不意味着官方已自动解决鉴权。首版继续采用已有 File/Image，不另安装 received-files 外观或建立历史 adapter 来迁就展示。

## 6. 输入与 AttachmentAdapter 生命周期

### 6.1 Thread 身份

在唯一 `useStreamRuntime` 的显式 `adapters.attachments` 中注册稳定 adapter。最终源码复核发现：虽然 RemoteThreadListAdapter 有 per-thread adapter seam，但当前 useExternalStoreRuntime 不把 context 中的 attachments 合并到 store；因此不能仅注册 `unstable_useAdapters` 就声称已接通，也不修改上游包补洞。

应用通过公开 runtime/thread-list API 提供窄的 owner resolver：add 的第一个同步步骤捕获发起操作的主 Thread item 和 Project binding，再对这个已捕获 item 调用官方 initialize。只支持当前显示的主／编辑 Composer 发起文件操作；隐藏 Thread 不通过共享 adapter 自动添加文件。返回的 PendingAttachment 关联固定 owner，send/remove 按 attachment ID 取其原 owner，异步完成时不得重读全局当前 Thread。

文件选择器打开与选中文件之间如果主 Thread 已变更，取消该次选择并提示重新添加，不把旧选择自动归属到新 Thread。选择器、drop、paste 的公开事件边界只负责记录／校验这个短期 owner token，不持有第二份附件状态。该行为必须以当前官方 AddAttachment 的事件时序实测；若公开接口无法可靠确定原 owner，则作为兼容性阻塞项，先采用官方上游支持版本，不引入替代 Composer/runtime。

这意味着新会话首次选择附件会初始化其 Project-bound Thread，但不启动 model run 或 E2B。取消附件可能留下空 Thread，沿用 Thread 的既有管理行为，不隐式删除会话。初始化失败时保留可解释错误，不创建无 owner 原件。

### 6.2 生命周期

1. **add**：检查 UI 可编辑、Project、数量／大小；解析 Thread owner，经 Agent 窄控制 route 获得 API upload record；直接向 API 上传 bytes。AsyncGenerator 产生官方 `running/uploading`，原件校验完成后产生 `requires-action/composer-send`。
2. **进度**：multipart 上传用浏览器 XHR 的真实 upload progress 或明确不定进度；禁止定时器伪造百分比。传输达到 100% 后仍需等待 API 持久化确认。
3. **send**：使用已捕获 owner；将 upload record 封存为待引用对象，返回完整的官方 File part。传递官方 AbortSignal 到可取消请求。不得触发第二次 LangGraph submit。
4. **等待／取消／失败**：保留 assistant-ui 当前版本的 submission/inTransit 机制。未完成文件不能进入模型；上传中发送、取消和文本返还交由官方 runtime，应用仅提供可取消 I/O 与安全错误。
5. **remove**：取消该次上传并请求 API 撤销未引用记录。服务端在同一行锁下与 seal／claim 竞争；已被消息引用的文件不可由 composer remove 删除。
6. **重试**：首版错误附件可移除后重新选择；发送阶段可恢复的错误允许按官方 Composer 再次发送。没有证据时不声称官方 UI 已有独立 Retry 按钮。

adapter 的 pending object 可保留本次请求的内部句柄，不能把它们提交到 LangGraph。切换 Thread 不将上传重绑定；取消、继续或恢复均以原 owner 为准。

### 6.3 三种文件入口与现有交互

- 文件选择：官方 `ComposerPrimitive.AddAttachment`，多选，accept 来源于 server policy；现有左侧加号槽继续承载入口。
- 拖放：官方 `AttachmentDropzone`。Tauri 当前 dragDropEnabled=false 与 Windows HTML5 路线一致；不监听携带 raw path 的 Tauri drop event。
- 粘贴：当前 Lexical 版本没有 textarea 的内置文件粘贴逻辑。使用其公开 DOM paste capture props，仅取 `clipboardData.files` 并调用官方 `aui.composer.addAttachment()`。纯文本继续原 Lexical 路径；文件与文本混合时保留文本一次，文件也只添加一次，不重新实现编辑器 parser／selection／undo。
- 该粘贴接线是明确的应用边界适配，必须先以当前 WebView 验证事件顺序；不安装自研 Lexical 插件或修改包内部代码。如果公开事件不能同时保留混合粘贴与 directives，则该验收项阻塞，回到官方上游支持方案，不能悄悄丢弃文本。
- 主 Composer 与编辑 Composer 都处理附件入口；保留现有 `/`、`@`、IME、Enter／Ctrl+Enter、permission selector 和 approval footer 行为。审批暂停时继续沿用现有 footer gate。

## 7. API Server：原件与业务生命周期

在现有 deployable unit 新增与 projects／knowledge 并列的 `modules/attachments`。不导入 knowledge 私有 ArtifactStore，不创建新服务，不复制 Knowledge ingestion。

### 7.1 元数据与私有存储

SQLAlchemy/Pydantic authority 维护 attachment ID、owner principal、Project、binding version、Thread ID、显示名、验证后 MIME、字节数、摘要、上传状态、时间及消息引用记录。派生记录另关联原件 hash、转换器名称／版本、配置 profile、提取状态、输出 hash／大小与安全错误类别。数据库不保存全文/base64；原件与派生 Markdown 分别存于 `API_SERVER_DATA_DIR/attachments` 下的私有对象区域。存储对象不可变，文件名与客户端 MIME 都是不可信输入。

项目可用性检查由 interfaces/composition 注入窄 service port，不允许 attachments module 直接 import projects module。附件表的 Thread ID 是关联，不是一份 Thread/run/checkpoint 状态副本。

上传采用有界 multipart/UploadFile，限制 parser、累计 bytes、文件数量、临时磁盘和校验阶段资源。完成时核对实际长度、类型与 hash，以原子文件写入配合可恢复数据库状态。崩溃后只能继续使用经过完整校验的对象。

HTTP 输入／下载采用 FastAPI `UploadFile`、`FileResponse`／`StreamingResponse`；验证复用 Pydantic，元数据与并发事务复用 SQLAlchemy/PostgreSQL。`store.py` 只负责本应用私有对象路径、原子落盘和摘要校验，不建立通用对象存储框架、分片上传协议或文件下载引擎。鉴权后才能解析私有路径交给 response，不能公开挂载整个存储目录。

初始产品预算提案：每条消息最多 10 个附件，每文件 50 MiB，总原件 100 MiB；直接模型输入另设更低的聚合预算并取 provider 限制的最小值，计算 base64 膨胀和历史中实际参与本次调用的附件。它们是应用默认值，**不是**框架或厂商统一上限；通过后端 Settings 与安全 capability DTO 提供，前端不复制常量表。

### 7.2 HTTP 职责提案

下面是路由职责，不在 Markdown 维护完整重复 schema；实施时从 Pydantic/OpenAPI 生成 TypeScript contract，并进行 runtime validation。

| 边界 | 行为 |
| --- | --- |
| Agent UI-authenticated `/attachments/uploads` | 读取官方 Thread authority、验证 Project binding，经 API agent-internal route 登记上传范围；仅回安全 upload ID/附件 DTO。 |
| API public `/api/v1/attachments/{id}/content` | PUT 上传原件；GET 鉴权下载。ID 必须对应已登记的 scope，不能任意选 Project/Thread 创建记录。 |
| API public `/api/v1/attachments/{id}` | GET 安全元数据；DELETE 仅撤销可移除的未引用 upload。 |
| API public `/api/v1/attachments/{id}/seal` | 幂等封存，在 assistant-ui send 阶段使用；不代表消息已提交成功。 |
| API agent-internal attachment routes | create-upload、按真实 Thread/message claim、读取原件／目录、查询保留状态；幂等申请提取、查询任务状态、读取已完成派生文件。固定 origin 与身份，不接受任意 URL/path。 |
| Agent UI-authenticated capability route | 返回当前模型直接输入能力与处理方式；不让 UI自行决定模型／工具权限。 |

public metadata/content 访问也需核对本地 public principal、record owner 与 Project 状态；Agent internal credential 不能通过 upload DTO 暴露。沿用现有 CORS 与 principal separation，仅扩大必要的明确 routes/methods。

### 7.3 状态、并发与清理

业务状态为 uploading → ready → sealed → referenced；另有 failed／cancelled。这是服务端原件事务状态，不替代 assistant-ui 的 PendingAttachmentStatus。

- Seal 幂等；重复发送可以对同一个原件增加 message reference。claim 以 `(thread_id, message_id, attachment_id)` 幂等。
- Agent 在官方 before-agent 扩展点中按实际 run Thread 验证并 claim 本轮引用；模型调用前必须完成。跨 Thread／Project／binding、伪造 filename/MIME、原件校验失败一律拒绝。
- API claim 与 LangGraph checkpoint 不作虚假的分布式原子事务承诺：消息已存在而 claim 未成时，下次 run 可幂等恢复；claim 成功而 run 失败时保留文件。
- 未 seal、无引用且超过 24 小时的临时 upload 可由 API 自身生命周期清理；活动传输更新 lease，清理与 finalize/seal 使用同一并发保护。
- sealed 但尚无引用的对象处于“发送结果可能不确定”，不得仅按超时删除。可通过 Agent 读取官方历史后核实；无法核实时保留。
- referenced 原件跨会话切换、应用重启、模型失败、Thread 归档、编辑分支持续保留。首版不做已发送原件的自动物理删除，避免误伤历史 checkpoint／分支；未来永久会话删除需独立设计可证明的 reference reclamation。
- 文件丢失或损坏返回安全错误，保留历史 reference；不能静默新建空文件，也不能回退读取上传者原始路径。

### 7.4 通用文档文本提取：MarkItDown

**定位与接入。** API Server 的 attachments 模块调用官方 `MarkItDown` Python library，首版目标为 DOCX、PPTX、XLSX/XLS、文本型 PDF，以及官方转换器支持并经锁定版本实测的 HTML／EPUB。UTF-8 文本、Markdown、CSV、JSON、代码文本优先保留原始文本读取，不为统一格式强制转换。图片继续走视觉模型，不自动转 Markdown；工程二进制、通用压缩包、音视频仍按原件能力处理。

只向官方 `convert_stream()` 提供本服务已校验的原件二进制流与必要格式提示，不开放可接收任意 URL/path 的通用转换接口。使用官方结果中的 Markdown 内容；不自行解析 Office XML、PDF、工作表或编写备用格式解析器。应用接线仅负责范围校验、转换调度、缓存、资源预算与错误映射。

**触发与状态。** add/send 只等待原件上传／封存，不等待全文提取。在 Agent 已验证并 claim 附件后，对本次文档文本阅读申请幂等提取；Office 等不能直接按文本读取的文档默认采用此入口，PDF 可根据当前模型能力和任务需要选择原生输入或文本提取。仅上传、显示历史或下载原件不触发转换。首版提取重试由下一次明确的处理请求通过同一内部接口触发，不假定官方附件 tile 自带提取 Retry 按钮。

- 提取状态独立于原件的 uploading/ready/sealed/referenced，可表达未请求、排队、处理中、完成、空结果、失败、不支持；准确枚举由 API typed authority 定义并生成消费者 contract。
- 内部申请接口返回任务／派生记录与当前状态，不让长转换占用上传事务或数据库行锁。Agent 可有界等待并查询；等待预算用尽就明确返回处理中，不让工具无限等待或空转。之后的读取／下一轮请求复用同一任务，已有运行不会被转换完成事件擅自重新提交。
- 转换由 API Server 既有 lifespan 管理，`extraction.py` 直接调用官方 MarkItDown，不预设 `conversion.py`、`extraction_worker.py` 和自定义进程池三层。有限后台任务使用 Python 标准库任务／并发原语；转换子进程执行固定的本模块入口，在其中调用 `convert_stream()`。首版采用标准库 `subprocess.run(..., shell=False, timeout=...)`，放入后台线程避免阻塞 API loop，由标准库负责超时后的终止和等待；不是只在外层线程上设超时。调用参数与环境由服务端控制，不接受用户命令，也不把 model/provider credential 传给子进程。
- 该子进程是 API 内部单次转换调用，不新建 deployable unit／MCP，不启动 E2B，不自研 broker、调度协议或通用任务平台。请求取消只停止调用方等待，共享提取任务仍受独立转换时限约束；正常服务关闭需有界等待任务结束或超时终止，崩溃恢复仍按持久状态核对。并发、输入解包规模、内存、时间、输出大小和临时磁盘预算必须配置并验证。
- 任务状态持久化；API 重启后核对未完成任务并按幂等规则恢复／重试。临时输出不作为成功结果发布，只有输出完整写入且元数据提交后才对读取方可见。

上述缓存键、任务 claim 和恢复判断是附件业务规则，不是 MarkItDown 自带能力。FastAPI BackgroundTasks 本身不能满足持久恢复；也不为本 slice 复制 Knowledge worker。目标架构中的 Taskiq 属于未来通用任务能力，当前不存在可直接复用的已运行任务平台，本次不借附件需求自研替代品。API 当前 Windows Selector loop 与 asyncio/AnyIO 子进程接口不兼容，不能照搬相关示例或修改全局 loop 影响 Psycopg。标准库子进程也不自动提供内存／网络沙箱：§7.4 的资源与离线约束需用已有部署机制或成熟平台机制验证，不能把“调用了 subprocess”写成“隔离已完成”。

**派生文件与缓存。** 缓存键由 owner/scope、attachment ID、原件 hash、MarkItDown 版本和转换配置 profile 共同确定；不得通过全局 hash 查询泄露其他 Thread 的文件存在性。并发相同请求合并，失败任务可有界重试；版本／配置变化创建新派生记录，不能冒用旧结果。记录原件来源与输出 hash，原件保持不变。已发布派生文件首版随原件保留，失败临时文件可安全清理；不对历史中可能引用的派生路径另做自动 TTL 删除。

Agent 通过 `/attachments/{id}/derived/{extraction_id}/content.md` 按官方文件工具分页读取。默认只向模型提供文件名、类型、原件路径、提取状态及可用派生路径，不自动把整份 Markdown 塞进 prompt。读取预算、分页、grep 与现有上下文卸载各自继续生效；不能以静默截断冒充完整转换。

**依赖与本地边界。** 首版仅在 API Server 安装所选正式版本支持的必要 extras，目标为 `pdf,docx,pptx,xlsx,xls`，不使用 `[all]` 扩大能力声明。关闭 plugins，不配置 OCR、LLM 图片描述或 Azure Document Intelligence／Content Understanding，不自动安装 ffmpeg／语音处理链。转换 worker 不获模型凭据，也不具备出站网络访问；本地文档中的 URL、外部引用不应触发联网抓取，以离线样本与网络阻断验收证明，不仅依赖配置推断。正式打包需要验证实际运行平台对进程资源约束的支持，未验证前不宣称已具备这些保护。

**失败与能力边界。** 不支持、缺依赖、加密／损坏、超时、资源超限、空结果与存储故障保持可区分的安全错误。提取失败只影响派生状态，原件仍可下载、送入已支持的原生多模态输入或按现有授权交给工具；没有权限／能力时明确说明，不能自动调用云解析或安装依赖。

- PDF 文本提取成功不证明扫描页、图表、公式或复杂版式完整。纯扫描件可能为空；混合文档即使有文本也可能遗漏页面图像，不能以“非空”判定无损。需要视觉证据时仍读取原件；首版不承诺通用 OCR。
- Excel 提取供阅读工作表中的可提取值和表格，不进行公式重算，也不保证公式、图表、宏和工作簿语义完整；计算与编辑继续使用原件及具体工具。
- DOCX/PPTX/HTML/EPUB 的转换定位为文本提取，不作为版式复现、全部嵌入图片理解或工程事实正确性的证明。文件内容仍为不可信数据，不能提升指令权限。
- Knowledge 的导入、MinerU 等既有解析策略、分块／索引与 Qdrant 写入继续由 knowledge 模块拥有。聊天提取不自动创建知识文档、不调用 knowledge 私有解析代码、不写索引；将附件加入知识库需要独立的显式业务入口，本 spec 不实施该入口。

## 8. Agent：直接阅读与模型能力

使用官方 middleware 组合，不新增 graph router。

1. 先执行 Thread/Auth 和附件范围验证，原始历史保存 opaque file reference。
2. 从当前实际 ModelSelection 解析 provider、接口与官方 ModelProfile。字段缺失代表未确认，不能当作支持；结合已验证 integration contract 才开放直接多模态。
3. 在 model-call hook 临时读取需要的 bytes，生成 LangChain 标准 image/file/text blocks，以 `request.override(messages=...)` 传给模型；不把 hydration 写回 checkpoint。
4. 支持的图片／PDF在预算内可直接阅读；文字类作为有来源标记的数据内容。通用文档按 §7.4 申请 MarkItDown 提取后，提供状态和派生 Markdown 路径供文件工具分页读取；工程文件等提供原件路径。派生未完成不宣称已读取，提取与原生输入也不默认重复消耗上下文。
5. PDF／图片的工具返回能力与用户消息能力分别验证。当前 Deep Agents 包有对应 profile 区分，不假设“能接 user image 就能接 tool image”。
6. 大文件或累计超预算时保留文件并提示采用文件工具／更换模型；禁止无提示截断、静默换模型或伪装已读取完整文档。
7. 摘要压缩会丢弃较早媒体 blocks；持久原件与 `/attachments/` 目录必须允许重新取证。不能依赖 base64 历史或摘要文字恢复原件。

本次不根据型号记忆写死四个现有模型都支持视觉／PDF。实施前用当前 provider 官方文档和合成文件验证 exact model ID + integration + API endpoint；遇到型号别名漂移先更新能力依据，不擅自调整用户模型目录。

### 与 Composer 引用的来源隔离

现有 `create_composer_reference_middleware` 读取 HumanMessage 的 text blocks；直接使用 SimpleTextAttachmentAdapter 会把附件文本混入它的扫描范围。

本方案必须在附件 hydration **之前**从原始用户输入提取显式 `/`、`@` 选择。附件持久态是 file block，hydrate 后的文本及 MarkItDown 派生 Markdown 不得再次进入选择器扫描。附件中的 `:skill[...]`、`:plugin[...]`、代码、说明文字均为文件数据，不能因此启用技能／插件或扩大权限。middleware 顺序与这项回归必须有确定性测试；不另造 Markdown directive parser。

## 9. Deep Agents 文件工具与 E2B

### 9.1 只读附件挂载

在现有 CompositeBackend 新增 `/attachments/` route，实现窄的 API-backed BackendProtocol adapter：按当前 Thread 查询目录，以 `/attachments/{attachment_id}/original/{safe_name}` 提供原件，以 `/attachments/{attachment_id}/derived/{extraction_id}/content.md` 提供已发布的文本提取结果，支持 ls/read/glob/grep 和 download。使用分开的 original/derived 子目录避免文件名与派生路径冲突；路径是虚拟路径，绝不是真实 Windows 路径。

read 返回官方 `ReadResult/FileData`，原始文本与派生 Markdown 都遵循官方分页语义，binary encoding 遵循当前 Deep Agents contract；多模态 tool 内容仍由官方 FilesystemMiddleware 构造。目录只公布可读的派生文件，待处理／失败状态由安全附件元数据传达，不能伪装为一个空 Markdown 文件。write/edit/delete/upload 在此 mount 上拒绝。不得添加平行的 `read_attachment`、`parse_pdf` 或 `convert_document` 工具；MarkItDown 调度是 §7.4 的服务接线。

此 adapter 属于官方允许的存储扩展，需要应用实现其 HTTP IO；它不是另一个 Agent runtime。原生 StateBackend／StoreBackend 会把内容存入 Agent state/store，FilesystemBackend 会直接访问运行进程的文件系统，都不能直接替代本次 API-owned 私有存储。只读直接访问不会启动 E2B。优先调用当前官方包可用的分页、内容格式与搜索辅助函数，路径匹配采用框架／标准库既有语义，不复制文件工具、工具 schema、多模态 ToolMessage 构造或上下文卸载实现。

扩展现有 permission normalizer 的只读根与 `is_local_backend_path` 分类以覆盖此 mount；“无需 E2B”不代表绕过审批／权限。写权限仍只针对既有允许的 Workspace。跨 Thread 引用与路径穿越在 API 和 backend 两端拒绝。

### 9.2 文件执行

首次真正需要 sandbox 文件／命令时，沿用 ProjectRunScope 与现有 Session。Agent 从 API 取校验后的原件，通过官方 `aupload_files()` 在当前 Thread generation 中准备 `/attachments/{id}/original/{safe_name}` 副本；模型可用普通文件工具读取，脚本可访问相同路径。需要派生 Markdown 时也可按已发布的虚拟路径准备其副本；不能以 Markdown 替换脚本所需的原始工作簿、PDF 或工程文件。

- 副本目录在 `/workspace` 之外，不进入 Workspace sync／ChangeSet，不自动复制回用户项目目录。
- 新 generation 必须重新校验并准备；不能把上一次 generation 的完成标记用于新实例。
- 已存在副本校验 hash；不同 ID 的同名文件不会冲突。准备失败不能让命令在缺文件时继续执行。
- E2B 内副本是可丢弃工作副本，不能声称单靠 chmod 可实现恶意 shell 的强不可变隔离。API 原件不可变；工具再次需要原件时重新核对或重建副本。
- 使用修改后的文件应另写 `/workspace` 输出，走既有正常 ChangeSet／approval 流程；不覆写本机原件。
- `execute` 的既有 normalizer／permit 若拒绝附件路径，应明确增加“只读输入范围”规则并覆盖 shell 解析测试，不能开放任意 sandbox／host 路径。
- 保持 offline／online profile、Thread generation、审批恢复及 kill/reconcile 规则。E2B 不可用时，直接模型阅读和 `/attachments/` 只读 backend 仍可用。

当前 langchain-e2b 0.0.6 与 deepagents 0.7.18 已存在仓库记录的 compatibility override。本次必须验证 PDF／图片 binary ReadResult、分页、download/upload 与模型 tool-result 转换；不能为通过验收 fork 官方 integration 或手写其替代 runtime。确有缺口时以官方兼容版本升级方案单独评审。

## 10. 文件类型与交互承诺

| 类型 | 上传与历史 | 模型直接输入 | 通用文本提取与文件工具 |
| --- | --- | --- | --- |
| PNG/JPEG/WebP 等已校验图片 | 原件、缩略图、放大、下载 | exact model 支持且预算内才启用 | 官方 read_file 多模态；不默认 MarkItDown OCR／图片描述；脚本处理走 E2B。 |
| PDF | 原件、名称／大小、下载 | exact provider/endpoint 支持才启用 | MarkItDown 文本提取 + Markdown 分页读取；原件仍可交给官方多模态 read_file／授权工具。扫描、公式、版式不作完整性承诺。 |
| TXT/MD/CSV/JSON 与常用代码文本 | 原件、名称／大小、下载 | UTF-8 校验、来源隔离和预算检查后作为数据 | 优先直接官方分页 read/glob/grep，不强制转换；计算走 E2B。 |
| DOCX/PPTX | 原件、名称／大小、下载、提取状态 | 不依赖 provider 原生 Office 输入；只有已验证支持才开放 | MarkItDown 文本提取，工具分页读 Markdown；嵌入图片／版式不承诺完整，原件继续可处理。 |
| XLSX/XLS | 原件、名称／大小、下载、提取状态 | 同上，不把表格提取当模型原生工作簿能力 | MarkItDown 工作表文本／表格；公式重算、统计和编辑按具体工具读取原件，不自动执行宏。 |
| HTML/EPUB | 原件、名称／大小、下载、提取状态 | 优先通过已验证的提取路径读取 | 锁定版本支持并实测后由 MarkItDown 提取；不执行脚本或获取远端资源。 |
| 工程文件／通用归档／其他二进制 | 有界保存、名称／大小、下载 | 不承诺通用直读 | 原件交给现有工具及已安装依赖；不因 MarkItDown 官方列有 ZIP 就默认自动解包任意上传。 |
| Audio/Video | 可作为通用原件保存，在预算内下载 | 首版不承诺听音／视频理解 | 不启用 MarkItDown 语音扩展；具体处理由当前工具能力决定。 |

“上传成功”只表示原件可用；“文本提取成功”“模型读取成功”与“原件工具处理成功”分别验收。提取完成也不等于文档全部信息被完整理解。上述表格是目标能力，需以锁定依赖和实际样本验证后才能写入当前状态；不是通过显示一个文件图标就宣称支持一种格式。

## 11. 涉及的代码项目结构

### 11.1 官方复用与必要接线审计

以下以本次重新阅读的官方文档和当前源码为依据。**新增文件不是目标；仅当框架留给应用的职责确实需要实现时才新增。** 官方组件放在原 registry 路径，业务数据接线放在现有 composition／hook／client；不能把自写组件移进官方目录就称为官方实现。

| 能力／原建议 | 官方或既有实现 | 修订后的代码边界 |
| --- | --- | --- |
| Composer 附件列表、按钮、拖放、进度、移除 | 现有 attachment.aui 与 ComposerPrimitive；assistant-ui 维护状态 | 直接复用，不新增上传列表、上传 store 或文件选择器。 |
| `message-attachment-part.tsx` | 现有 UserFilePart + 官方 File/Image 与 MessagePrimitive.Parts | **撤销新增组件与整个 chat/attachments 目录的建议**。只在既有 Part composition 接入资源结果，不重绘 tile、弹窗或下载图标。 |
| ID 鉴权读取／图片预览 | 官方 File 不解析 opaque ID；useAttachmentSrc 只处理暂存 File/image content | 保留一个窄资源 hook + HTTP client，负责鉴权、Blob 和释放；不 fork useAttachmentSrc，不把读取能力误称为官方内置。 |
| 上传 adapter 与 owner resolver | 官方 AttachmentAdapter accept/add/send/remove + Thread initialize | 合并到 `use-chat-attachment-adapter.ts`；撤销额外 `lib/attachments/attachment-adapter.ts` 层，不做 adapter factory 框架或格式适配器目录。 |
| 文件粘贴 | Lexical 公开事件 + aui.composer.addAttachment | 小型事件接线留在现有 Composer 组合；撤销独立 `composer-file-paste.ts`，不写 clipboard/parser 插件。 |
| 前端 API 访问 | 现有 API lifecycle context、Agent connection；浏览器 fetch/XHR | 两个窄 client 分别访问 API/Agent；复用 connection/auth 来源，不新建 provider、连接管理器或通用 transport 框架。 |
| 服务端上传／下载 | FastAPI UploadFile、FileResponse/StreamingResponse | 薄 routes + 本地附件 service/store。官方处理传输，应用处理鉴权、限额、ID 与持久引用。 |
| 元数据、原件与派生记录 | Pydantic、SQLAlchemy、PostgreSQL、Alembic 与标准库文件 IO | 保留业务 slice；官方没有包含本项目 Project/Thread/seal/claim 规则的现成服务。cleanup 首版为 service 内的有限清理函数，不先拆独立调度器。 |
| `conversion.py` + `extraction_worker.py` | MarkItDown 官方 Python library + Python 标准库子进程／任务原语 | 合并到 `extraction.py`，直接调用库；只保留一次转换、缓存与恢复接线，不增加转换器注册表、通用 worker/queue、备用解析器或 MCP。 |
| Agent `capabilities.py` | 既有 ModelSelection + 官方 ModelProfile／标准 content blocks | 不新增独立模型能力注册表；必要的已验证接口约束在附件 middleware 中形成窄策略函数，供控制 route 复用，不写厂商请求转换器。 |
| Agent `extraction.py` | 对 API 的提取申请和状态读取只是 HTTP IO | 合并到附件 client，由既有附件 middleware 调用；Agent 不再持有转换任务 owner 或第二套重试调度。 |
| Agent 只读附件存储 | 官方 BackendProtocol + CompositeBackend + FilesystemMiddleware | 保留单个 API-backed backend 实现；不新增 read_attachment/parse_pdf 工具，不复制分页／工具结果构造。 |
| 原件进入 E2B | 现有 ProjectRunScope/session/generation + 官方 aupload_files | 只保留副本校验与准备 helper，不新建 sandbox manager、工作区同步或执行工具。 |
| 契约与验收 | owner Pydantic/OpenAPI + 现有各 unit 的 tests | 生成消费端 contract；测试贴近真实 seam，不为每个被撤销的包装文件创建一套镜像测试。 |

不采用“为了零业务代码直接换成 SimpleImage/SimpleText 或 Cloud adapter”的方案：前者改变持久原件策略，后者改变本地优先选择。当前官方指南明确把自有存储接入放在 AttachmentAdapter 和 backend extension point 中；这些实现应保持窄小，但无法诚实地删成零。

### 11.2 收缩后的文件落点

以下是实施落点，`新增` 为必要接线的建议文件名；可在保持 owner 和可测试性前提下按实际代码规模进一步合并，不预建空目录／接口层。官方 registry 文件以当前 CLI 输出为准，已有 File/Image/Attachment 不需要为本功能重新安装或覆盖。不会在本次 spec 任务创建这些实现。

```text
D:/AI/Opendesign/
├── apps/desktop/
│   ├── src/components/MyAssistant.tsx                    # 修改：唯一 runtime 装配
│   ├── src/components/assistant-ui/elements/
│   │   ├── thread.aui.tsx                               # 修改：既有 UserFilePart/Composer 的窄接线
│   │   ├── attachment.aui.tsx                           # 复用：官方暂存 UI
│   │   ├── file.tsx                                     # 复用：官方文件 UI
│   │   └── image.tsx                                    # 复用：官方图片 UI
│   ├── src/hooks/
│   │   ├── use-attachment-src.ts                        # 既有官方 hook，不承担私有 ID API
│   │   ├── use-chat-attachment-adapter.ts               # 新增：官方 AttachmentAdapter 接口的应用实现
│   │   ├── use-attachment-resource.ts                  # 新增：私有 ID 到官方组件 props；鉴权/Blob 生命周期
│   │   └── __tests__/                                  # 新增相邻测试
│   ├── src/lib/api-server/
│   │   ├── attachments-client.ts                       # 新增：上传/下载/metadata/提取状态
│   │   ├── attachments-contract.generated.ts           # 新增：API authority 生成
│   │   └── __tests__/attachments-client.test.ts
│   ├── src/lib/agent-server/
│   │   ├── thread-list-adapter.ts                       # 复用：官方 initialize 与不可变 Project binding
│   │   ├── attachments-client.ts                       # 新增：Thread scope/capabilities
│   │   ├── attachments-contract.generated.ts           # 新增：Agent 控制 authority 生成
│   │   └── __tests__/
│   ├── tests/e2e/attachments.spec.ts                    # 新增
│   └── docs/                                          # 在既有测试说明补充真实 Tauri 验收，不另造 checklist 文件
├── apps/backend/api-server/
│   ├── src/modules/attachments/                        # 新增 vertical slice
│   │   ├── models.py / schemas.py / exceptions.py
│   │   ├── service.py / store.py                       # 业务事务/清理与私有文件 IO
│   │   ├── extraction.py                              # 直接 MarkItDown + 标准库有限执行/缓存/恢复
│   │   ├── routes.py / internal_routes.py
│   │   └── composition.py                             # 有需要时装配依赖；不 import knowledge
│   ├── src/interfaces/api/v1/__init__.py                # 修改：router aggregation
│   ├── src/interfaces/                                 # 修改既有 internal/lifespan composition
│   ├── src/infrastructure/config/settings.py           # 修改：预算/私有存储配置
│   ├── migrations/versions/                            # 新增：附件/reference/提取任务/派生记录
│   ├── pyproject.toml / uv.lock                         # 修改：锁定 MarkItDown 与必要 extras
│   ├── scripts/export_attachments_openapi.py            # 新增：contract export
│   └── tests/{unit,integration}/                       # 新增：上传/鉴权/恢复/真实转换/缓存/限额
└── apps/backend/agent-server/
    ├── app/control_api/attachments.py                  # 新增：薄授权 HTTP route
    ├── app/attachments/
    │   ├── client.py / contracts_generated.py          # 新增：原件/提取 HTTP；API authority 生成 contract
    │   ├── scope.py                                   # 新增：复用 Thread/Project 校验；控制 route 与 run 共用
    │   └── sandbox_inputs.py                           # 新增：仅 hash/generation 校验与 aupload_files
    ├── app/agent/params/backend/
    │   ├── attachments.py                             # 新增：官方 BackendProtocol 实现
    │   ├── factory.py                                 # 修改：只读 route
    │   └── lazy_project.py                            # 修改：执行前输入准备 seam
    ├── app/agent/params/middleware/
    │   ├── attachments.py                             # 新增：官方 hooks；claim/hydration/ModelProfile 检查
    │   ├── factory.py                                 # 修改：明确与 references/model 的顺序
    │   └── approval/normalizer.py                      # 修改：附件只读路径范围
    ├── app/project_runtime/                           # 仅修改必要的 session/generation 接线
    └── tests/{agent,integration,live}/                 # 新增：确定性/跨服务/真实 provider
```

API contract 与 Agent 控制 contract 分别由其 Pydantic authority 生成；消费者可以有生成代码与 runtime validator，不能手写另一套权威枚举／请求模型。新增 Python 依赖仅落在对应 deployable unit。

MarkItDown 依赖只在 API Server：Agent 通过 HTTP 申请提取／获取结果，不 import API Server Python 模块或重复安装转换器；Desktop 只展示生成 DTO。新增文件是窄业务接线，解析逻辑由官方 library 提供，knowledge 模块的 parser、storage 和索引路径不因本次扩展改动。

官方 File 页当前还包含媒体 player 等比本地 registry 更新的能力，本次不以此扩大音视频范围、不顺带升级整套 UI。后续实现若确实需要更新组件，通过官方 CLI 做定向差异审查；保留当前 Thread 与 Composer 的用户改动。

Tauri 预计不增加 Rust command；保持既有配置，实施须确认 upload/download 在真实 WebView 内可用。若发现必要的 CSP／WebView permission 调整，再按 Tauri scope 最小修改和验证，不能先引入通用 filesystem 权限。

## 12. 必须先关闭的兼容性验收

这些是已识别的具体风险，不是可省略的后续工作。实现计划先做小型 contract 验证，再开展完整接线；任何失败都不允许以平行 runtime 或手改依赖源码兜底。

1. 当前官方 File `sourceType=id` 经 add → send → LangGraph checkpoint → reload → edit/branch 仍保留同一 ID、filename、MIME，且没有重复用户消息或重复文件卡片。
2. 显式 adapters.attachments 在当前 useStreamRuntime 下实际启用 capability；A Thread 上传期间切 B，完成／删除／发送仍只操作 A；文件选择器打开期间切 Thread 不错误归属。context-only 注入不能替代这个 gate。
3. 当前 Core 上传中 Send／Cancel／失败的 submission 回滚行为；独立包内测试源码只能作为设计依据，必须在项目 runtime 组合中实测。
4. Lexical 公开 paste 事件保留文本、文件、directive、IME 与键盘发送；不安装私有插件。
5. 直接输入 hydration 顺序兼容 Deep Agents FilesystemMiddleware、模型切换和 Composer reference middleware；opaque ID 不泄露到模型厂商。
6. BackendProtocol 二进制读取与当前 E2B integration 的兼容；`/attachments` 不进入 Workspace sync，不绕过审批。
7. 单个 exact model 的直接多模态与 tool-result 模态独立测试；Unknown 能力保持显式状态，不能靠图片 UI 推断。
8. API Server 锁定的 MarkItDown 正式版在实际 Python／部署平台下能离线转换目标样本；验证官方 stream 入口、必要 extras、进程终止／资源预算、空结果及损坏文档行为，不能仅 mock 转换器。
9. 提取任务幂等与崩溃恢复、派生文件来源与 scope、分页读取和提取失败后原件可用；Markdown 中的 directive 不进入 Composer reference 扫描；转换不启动 E2B、不触发 Knowledge ingestion 或云端解析。
10. 官方复用审查：既有 UserFilePart 继续呈现官方 File/Image；资源解析只改变渲染 props；无第二套附件 store／卡片／tool schema／消息 converter／解析器／通用调度器。标准库转换调用在当前 Windows Selector/Python 环境验证，不把文件合并当作已消除重复职责。

## 13. 验收矩阵

| 层级 | 必须证明的结果 |
| --- | --- |
| 前端确定性 | 三入口；多文件；纯附件只发送一次；上传中 Send/Cancel；失败回滚；编辑；中文/同名；Thread 切换；模型切换；预览 URL 释放；approval gate。 |
| API + 真实临时 PostgreSQL | stream 限额、伪造 MIME、非法 scope、上传中断、磁盘不足、并发 seal/remove/claim、幂等重试、写文件后崩溃、数据库提交后崩溃、清理只命中可回收记录。 |
| MarkItDown + 真实本地转换 | 合成 DOCX/PPTX/XLSX/XLS/文本 PDF/HTML/EPUB 按声明逐项验证；中文与表格文本可读；扫描或混合 PDF 不误报无损；加密/损坏/空结果/缺依赖可区分；超时进程终止、输出与解包限额有效；阻断网络仍可转换且不调用 OCR/LLM/Azure。 |
| 派生生命周期 | 同原件/版本/profile 并发请求合并；版本变化不误用缓存；转换前后原件 hash 不变；崩溃后无半成品发布；有界等待耗尽保留任务状态；失败可重试；跨 scope 不可读取结果；临时清理不删已发布历史文件。 |
| Agent 确定性 | 真实官方 converter/content blocks；Thread 归属；持久引用与临时 hydration 分离；原始文本与派生 Markdown directive 不执行；unsupported 模态；引用缺失；Markdown 分页/grep；摘要后重新读取；未完成提取不宣称已读。 |
| 跨服务确定性 | File bytes → API 原件 → 官方 run → checkpoint → reload/download hash 一致；不允许用每层各自 mock 的成功代替。 |
| 执行环境 | 直读和 MarkItDown 提取均零 E2B；首次执行才准备副本；generation 重建恢复；不同 Thread 隔离；同名文件；脚本取得原件而非误取 Markdown；输入原件 hash 不变；Workspace ChangeSet 不包含自动输入副本。 |
| 真实模型 | 合成图片中的已知内容、合成 PDF 表格、文本、工具返回多模态分别核对；没有真实调用就标未验证。 |
| 真实 Tauri | Windows 多选/取消、文件拖放、截图粘贴、混合粘贴、下载、图片查看、跨 Thread、关闭重启后重取；HTTP 200 不替代这些证据。 |
| 保密与授权 | raw host path、API internal token、model key 不出现在 WebView/消息/OpenAPI/log；跨 scope ID、任意 URL、路径穿越被拒绝；工具权限不由上传扩大。 |
| Knowledge 边界 | 聊天上传/提取/读取不创建知识文档、不调用 MinerU、不写 Qdrant；现有 Knowledge 导入解析行为及其验证保持独立。 |

必要样本包含图片、带中文文件名的文本／扫描／混合 PDF、CSV、带多工作表及公式的 XLSX、XLS、DOCX、PPTX、HTML、EPUB、同名不同内容、零字节、损坏／加密／超预算文件、伪扩展名，以及原始正文或提取结果包含 `:skill[...]`、`:plugin[...]` 的文档。公式样本核对提取值与已知原件，不把输出表格作为已重算证据。工程文件处理是否成功以相应真实工具结果为准，不由本通用传输或提取层担保。

## 14. 实施验证命令与证据层次

本次只写 spec，不运行产品验收。以下为实施阶段应运行的现有命令：

```powershell
# cwd: D:/AI/Opendesign/apps/desktop
pnpm run typecheck
pnpm test
pnpm run lint
pnpm run format:check
pnpm run build
pnpm run test:e2e

# cwd: D:/AI/Opendesign/apps/backend/agent-server
uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings
uv run python -m pytest -q

# cwd: D:/AI/Opendesign/apps/backend/api-server
uv run --frozen pytest tests/unit -q
uv run --frozen pytest tests/integration -q
uv run --frozen pytest -q
uv run --frozen ruff format --check src tests
uv run --frozen ruff check src tests
uv run --frozen mypy src
uv lock --check
```

focused attachment/extraction suites 在实现其文件后补充到计划。MarkItDown 使用合成文档运行真实本地转换，并单独记录支持格式和资源约束结果，不用 mock 成功替代；安装／打包也需验证对应 API Server 平台。PostgreSQL integration 使用唯一临时数据库，不迁移日常数据库；live model／E2B 使用合成数据与现有 opt-in 规则。Tauri 有实际变更时执行其 cargo 门禁，原生交互验收无论是否改 Rust 都要进行。

报告必须分别列出实现、确定性 tests、跨服务 PostgreSQL、live model/E2B、真实 Tauri、全量门禁与生产持久性。`langgraph dev` 受控重启成功不等于断电/hard-kill 后的生产恢复保证。

## 15. 文档与评审边界

实施时同步更新当前状态、总架构、Desktop 架构/Frontend 工程规范、Agent 架构、API 架构与测试指南；把附件存储 owner 和 HTTP boundary 写入长期文档。新增长期 API aggregate、只读 mount 与 reference 保留策略经本 spec 批准后记录对应 ADR，不将本草案当作已接受决策。

本草案的重点评审项：官方 opaque file reference 的使用；历史以官方 File Parts 呈现；本地业务 adapter/API 的必要范围；只读 mount 与 E2B 副本边界；未发送/已发送文件保留策略；MarkItDown 按需提取、版本化缓存、失败恢复和 Knowledge 解析边界；文件预算和“可上传／可提取不等于模型完整理解”的交互。

按头脑风暴流程，先评审此完整 spec，再编写实施计划；本次不修改产品代码、不安装组件、不执行数据库迁移、不创建 worktree、不 stage/commit。
