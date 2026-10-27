# ADR 0017：使用连接绑定的原生 Agent HTTP 传输

状态：Accepted。日期：2026-10-25。

## Context

多个后台 Thread 的官方 SDK 持久 SSE 会耗尽 WebView 对单一 HTTP/1 origin 的连接池，短历史读取随之排队。本机诊断观察到六条持久连接，同 origin 健康检查超时，而独立 loopback origin 的对照读取立即完成。修改 UI 文案、切换别名或关闭后台实时更新不能满足并发运行要求。

## Decision

Tauri Core 增加受控网络字节传输职责，复用现有 reqwest，经四个 Agent 专用 IPC 创建请求、发送、读取和取消。Rust 是 DTO/Schema 的唯一来源；Frontend 生成 contract 并做运行时校验。Frontend 的标准 fetch 适配器通过官方 LangGraph SDK 的 fetch 扩展接入，SDK 继续拥有消息、流、审批及错误协议。

Core 从当前 lifecycle readiness 取得 loopback endpoint 和 UI principal；调用方提供的预期连接只用于拒绝过期请求。资源绑定调用窗口和连接 generation，连接替换或窗口销毁主动回收。强制 `no_proxy`、禁重定向，只允许当前 Agent 路径与安全 headers；不成为通用网络代理，不使用 runtime/control/API principal。

响应按需分块读取，每次不超过 64 KiB，空块表示 EOF；客户端 ReadableStream 提供背压。AbortSignal 和显式取消仅关闭本地传输，不发送任务取消。原生传输失败直接暴露安全类别，不回退到浏览器连接池。浏览器开发继续使用浏览器 fetch。

页面加载由现有唯一 Runtime 内的 UI 协调器呈现 `loading / ready / failed`。它只保存加载身份和进度，不复制消息或权威任务状态。历史和结束意图读回并行，审批核对完成后展示；十秒只读期限、重试及切换不重放业务操作。Agent inspection 图缓存只保留惰性只读结构，checkpoint 仍每次从权威持久层读取，执行图仍按运行上下文创建。

## Consequences

增加 fetch 兼容、流式资源清理、窗口/连接隔离及契约测试维护成本。相比通用 HTTP plugin，该窄 IPC 能强制当前连接绑定和直接 loopback 访问。后台运行继续实时更新；复用官方 Remote Thread List 默认保留已访问 Runtime 的行为，不增加自定义常用判定、LRU 或切走即 detach。普通切换复用已加载历史；只有持续超过 150 毫秒的读取才显示加载页，该值是应用展示参数而非官方标准。读取确认前已有目标内容可先以不可交互方式呈现；恢复完成才启用操作。

原生 transport fixture、浏览器产品状态 fixture、真实 Agent/Provider 和生产性能是不同证据层级；不能以传输吞吐数字宣称完整产品 P95 已通过。当前实现入口见 [Desktop 架构](../../../apps/desktop/docs/architecture.md)，验收入口见[测试](../../development/testing.md)。
