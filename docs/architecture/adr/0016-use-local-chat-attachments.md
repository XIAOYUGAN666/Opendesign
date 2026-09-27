# ADR 0016：使用本地附件存储和官方扩展点

状态：Accepted。日期：2026-09-27。

## Context

聊天需要持久原件、文档文本提取、模型媒体输入和文件工具访问。用户选择本地优先，要求复用官方 framework，并授权依据官方文档解决实施差异。assistant-ui 自定义适配器是业务接线接口；MarkItDown 转换本身不提供 OS 隔离。

## Decision

API Server 拥有 `modules/attachments`、PostgreSQL 引用/提取任务和私有原件/派生存储。Agent 从真实 Thread metadata 和 runtime binding 确定 scope；Frontend 只提交 Thread ID。三个 principal 保持分离。

Frontend 使用官方 `AttachmentAdapter`、Composer Attachments、File/Image 和单一 `useStreamRuntime`。消息持久化官方 opaque ID file blocks，鉴权 Blob 仅存在于显示生命周期。选择器打开后 Thread 变化会拒绝返回的文件。

Agent 使用官方 middleware 临时 hydrate model request。Composer references 先解析原始用户文本；附件文本不参与技能/插件选择。媒体依据实际模型官方 profile 和 endpoint 保守检查，并限制每次调用预算。`/attachments/` 通过只读 `BackendProtocol` 挂到 `CompositeBackend`。授权 execute 前才向既有 E2B generation 复制原件，位于 `/workspace` 外；API 始终是原件 authority。

MarkItDown 0.1.8 和必要 extras 锁定在 API unit。复用现有 Dockerfile 的 `attachments` target；转换容器使用无网络、read-only root、1 GiB 内存、64 PID、64 MiB `/tmp`、无 Host mount/secret 的配置。父进程控制超时和输入/输出预算并回收容器；容器入口另用镜像内 GNU `timeout --signal=KILL` 设置独立截止时间，API 意外退出也不会让转换无限运行，已用真实容器验证。不提供不受限原生 fallback。转换失败保留原件，没有新 MCP、parser、通用 broker 或 Knowledge ingestion。

## Consequences

文档提取需要 Docker Engine 和预构建 image；缺失时提取明确失败，原件上传和工具路线保留。扫描/混合 PDF 不承诺 OCR，Excel 不重算公式。sealed/referenced 不因未确认发送或 TTL 删除，后续产品删除策略须另定义。

本次不改变 Tauri lifecycle。真实 Windows WebView 的选择器、剪贴板、拖放须单独验收；普通 Chrome 不能代替 native。生成契约检查和各 unit 测试是长期 drift gate。

## Sources

- [assistant-ui custom adapter](https://www.assistant-ui.com/docs/integrations/attachments/custom-adapter)
- [LangChain 模型与标准内容](https://docs.langchain.com/oss/python/langchain/models)
- [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
- [Microsoft MarkItDown，含 Docker 用法](https://github.com/microsoft/markitdown)
- [Docker 资源限制](https://docs.docker.com/engine/containers/resource_constraints/)
