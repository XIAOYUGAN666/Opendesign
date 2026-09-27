# 聊天附件 Windows Tauri 验收

日期：2026-09-27。当前分支执行，无子代理、commit 或日常数据库迁移。

## 隔离与证据

真实 `pnpm tauri dev --no-watch`、WebView2、Tauri MCP Bridge 0.13.0、生产 API/Agent graph。使用现有 `TAURI_TEST_MODE` seam、唯一 `api_server_test_<uuid>` PostgreSQL、临时 API data directory 和 `opendesign-phase6-agent-<uuid>` Agent state/config；配置沿用官方 graph/auth/control app。没有使用日常 `.langgraph_api`。

Windows 原生文件对话框通过 UIAutomation 定位后，向精确 Edit/Button HWND 提交本轮合成 TXT；不是浏览器 `setInputFiles` 或模拟 HTTP。其余交互使用 Tauri MCP。所有 bearer 在 WebView 内经现有 IPC 使用，没有输出到证据。

## 已验证

- [x] 最终 XHR 实现在新一轮隔离 Tauri 中使用真实 Windows 选择器同时上传两份 41-byte TXT；API 两条记录均为 `ready`。原生选择器取消后没有新增附件，两个 Composer 附件可移除；Host 正常退出并回收本轮临时数据库。
- [x] Windows 文件选择器上传 TXT，纯附件提交，经真实 API seal/Agent claim/官方 middleware 到 GPT-5.4 Nano。模型从原件读出 `927`；API 状态 `referenced`，41 bytes，SHA-256 `9664e90ac19fb061043396b6ca40f69b5073f8d533d9c02b7d3625463bcda5ca`。
- [x] checkpoint HumanMessage 只有官方 `file/source_type:id/id/filename/mime_type/metadata.filename`，没有 Blob URL；原件没有被嵌入 HumanMessage。
- [x] 官方 File.Download 在点击前没有下载原件；点击后通过当前连接鉴权生成 Blob，真实 WebView 下载文件与原件 hash 相同。仅本轮生成的下载文件经创建时间和 hash 核对后移到自有临时验收目录。
- [x] 真实 WebView 中派发混合 `ClipboardEvent`，文本一次、文件一次；编辑消息粘贴进入 `aui.message().composer()`，已有文件保留，主草稿不被修改。这是 WebView DOM 事件证据，不是 Windows 系统剪贴板或截图粘贴证据。
- [x] 新上传 DOCX 经 API-owned offline Docker/MarkItDown 提取；官方 `read_file` 读取 `/attachments/<id>/derived/<extraction-id>/content.md`，真实模型输出 `482619`。原件继续可下载。
- [x] 首轮 DOCX 暴露提取尚未就绪时误读旧附件数值的问题；middleware 增加每次模型请求共用的 10 秒等待上限和明确未读提示。新 Agent 进程重新上传 DOCX 后，实际调用原件和派生文本路径，最终正确读取数值；等待与超时回归测试也通过。
- [x] 向本轮 Agent process group 发送与 Host 相同的 `CTRL_BREAK`，日志确认 `dev persistence flush loop exiting`。使用既有 `retry_agent_server` 重启后，同一 Thread 恢复 6 条消息及 Word 数值 `482619`。

## 限制与未通过项

- [ ] 强制终止 Agent 的故障注入中，开发态 checkpoint 未恢复（消息数为 0），尽管 API 原件和引用仍在。正常关闭成功不能证明任意硬杀或生产持久性。
- [ ] OS 拖放、截图剪贴板、系统混合剪贴板、文件选择器跨 Thread、图片放大及整个 Tauri application lifetime 的端口/token 轮换尚未逐项完成。会话切换/取消/连接轮换另有确定性测试，不能替代这些 native 条目。
- [ ] 首次启动的临时配置使用 Windows 反斜杠导致 LangGraph graph 路径识别失败，改用 POSIX 路径后重启通过；首次 Next 生成文件读取也出现 `UNKNOWN`，第二次启动通过。没有修改生产配置来绕过。
- [ ] 浏览器附件 E2E 的 attachment HTTP 仍使用 boundary double；本清单上述 native TXT/DOCX 路径才是 UI→真实 API→真实 Agent→模型的联合证据。

全仓历史门禁和安装包状态见根目录当前状态；此清单不声明全部 Spec 验收通过。
