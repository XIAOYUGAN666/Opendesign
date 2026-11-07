# ADR 0018：使用经过既有门禁的跨模型联网工具

状态：Accepted

日期：2026-11-07

## 背景

技术资料查询需要搜索、网页正文和来源，且不能随聊天模型更换而失去能力。模型厂商托管搜索会绑定厂商协议；外部读取仍有参数外发、计费和结果未知的执行事实。

## 决定

Agent Server 在既有 `app/agent/params/tools/` 中用 LangChain 工具接入 DeepSeek 独立 Search/Fetch，经 Deep Agents `tools=` 注册。配置仍由该参数目录的 environment owner 读取，不新建 MCP 服务、Business API 搜索 route 或供应商框架。

`DEEPSEEK_SEARCH_API_KEY` 可填入 DeepSeek 模型所用的同一份官方 Key，无需另外创建密钥；配置用途可分开，搜索凭据不随当前聊天模型切换。未使用的模型/reviewer 凭据不阻止图组装，真正调用时才按对应 provider 校验；不切换到其他 provider 兜底。

Desktop 的标准 Base UI 加号菜单提交 `web_access_enabled` 意图。服务端在 logical run admission 冻结该值；开关不签发权限，也不修改 pending 动作。`web_read` 显式进入现有三档 policy，关闭时全部拒绝。获准后先持久化 claim，再通过官方请求工具覆盖扩展交付调用局部、单次证明。普通全局工具实例不能借用复制的任务上下文；模型、配置、checkpoint 和公开结果不持有私有工具能力。

HTTP 固定官方 origin，校验输入和响应、限制总截止与大小，不自动重试或重放未知结果。网页内容是外部证据，不是指令。工具不访问 Workspace 或启动 E2B；既有文件、执行和 MCP 门禁顺序保留。知识研究员不因注册获得联网权限。

输出使用标准 ToolMessage 的 content/artifact，公共 schema 从 Python 生成；前端通过官方转换器和同源 validator 展示来源、正文范围及真实错误。删除 Tavily 与旧搜索字段/解析，不保留迁移 alias 或 fallback。

Frontend 显式停止时经 SDK 查询当前绑定 Thread 的唯一活动 Run 并等待标准取消，再清理官方 runtime。它不复制 Run authority 或依赖恢复前的本地 Run ID；失败与目标歧义保持未确认，审计中的 unknown 必须来自真实服务端取消。

## 后果与验证

应用承担配置、来源和有界 HTTP 的错误投影。URL 初始校验不能证明供应商远端 DNS/重定向全过程受控。分页每次重新抓取并审批，不承诺跨请求快照一致。

官方 SDK 恢复接受严格布尔 `raise_error`，取消仅接受空正文或锁定 SDK 的中性 JSON null；其他状态输入仍拒绝。取消标记由单一规范 request 模块持有，避免官方文件式 Auth 加载重复 ContextVar。协议复制的 Thread/检查点字段须与鉴权 Thread/原 config 一致，检查点保持框架归属校验；这些传输字段不进入应用 Runtime Context。

确定性真实 HTTP/SDK、浏览器、真实供应商和 Windows Tauri 分层记录，不能相互替代。当前证据与限制见[状态](../../status.md)和[测试](../../development/testing.md)。
