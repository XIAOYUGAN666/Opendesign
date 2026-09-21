# Rhino 8 Tauri live acceptance checklist

状态：部分验证；此清单逐项区分当前机器盘点与尚未运行的真实系统验收。未运行项不能由 deterministic tests、私有 runtime package、Yak archive、HTTP readiness 或打开端口推断通过。

## 机器盘点

- 日期：2026-09-20（Asia/Shanghai）。
- 命令：Windows PowerShell 只读查询 `HKLM\SOFTWARE\McNeel\Rhinoceros\8.0\Install` 的 `InstallPath`/`Path`，在进程内构造 `Rhino.exe` 与 `Yak.exe` 路径并检查文件存在；输出只保留路径关系布尔值、文件版本、Yak 存在性和 Rhino 是否运行，不输出原始路径或 PID。
- 结果：Rhino 8 `8.26.25349.19001`；`Path` 与 `InstallPath\System` 一致；`Rhino.exe` 与同目录 `Yak.exe` 均存在；检查时 Rhino 未运行。
- 安全限制：未启动、关闭或控制 Rhino；未安装 Yak；未创建 Rhino 文档；未采集进程/文件/网络 trace。
- Production release（2026-09-21）：[`plugin-rhino-v0.1.0`](https://github.com/XIAOYUGAN666/rhino-mcp-releases/releases/tag/plugin-rhino-v0.1.0) 已由独立 `rhino-publisher-v1` key 签名并公开发布；archive SHA-256 为 `6a363ffa98aeaa55645a3e1e27a07aeee09c054ae88bd75370b0b8c6ae8de494`，catalog SHA-256 为 `b31d215b029da2cb30b148efdda587abfb88e63742db9352e3dbbb0edc415915`。
- 匿名复验：未附认证凭据请求公开 release 页面与两个固定 asset URL；页面 HTTP 200，匿名下载 archive/catalog 的 SHA-256 与签名发布资产一致。Archive 独立 verifier 与 Tauri production signature verifier 均通过；bundled catalog 已包含 Rhino 条目，RFEM 原签名条目字节保持不变。
- 安全限制：以上是发布资产/目录证据，不代表已由 Tauri UI 安装 Yak、Rhino 已加载 Bridge 或真实软件调用成功。

## Spec 中的 14 项 live cases

截至 2026-09-21，Case 1 是 2026-09-20 只读机器盘点；Case 2–14 均 `OPEN / NOT RUN`。production-signed release 已可供真实 UI 验收，但本清单尚未在 Tauri/Rhino live session 中执行任何安装、Bridge 或工程操作。没有启动 Rhino 或伪造 native evidence。

1. **Rhino/Yak 安装身份** — `PARTIAL`。执行上述只读注册表/文件版本检查，结果见“机器盘点”；没有把本机真实安装路径写入证据文件。
2. **安装最终签名 Yak** — `OPEN / NOT RUN`。production-signed v0.1.0 与 bundled catalog 已就绪；尚未在真实 Tauri WebView 调用安装，也未调用 Yak。
3. **activationPending 且不启动 Rhino** — `OPEN / NOT RUN`。未执行真实 WebView 安装，因此没有声称观察到该状态。
4. **人工启动后 Bridge 注册与 Agent attach** — `OPEN / NOT RUN`。仍需用户人工启动 Rhino 后观察；此任务未代用户启动或控制 Rhino。
5. **70-tool digest、4 Resource、2 Prompt 的真实 MCP discovery** — `OPEN / NOT RUN`。没有真实 Bridge/Provider/Agent 会话；deterministic Agent process test 不能代替本项。
6. **真实 Rhino/Grasshopper 几何操作与状态核对** — `OPEN / NOT RUN`。未创建或修改文档、未运行命令、未操作 Grasshopper。
7. **高风险工具默认关闭及 permission/approval** — `OPEN / NOT RUN`。尚无真实 Agent attachment 与用户 approval session。
8. **跨文档切换期间 RequestContext 固定** — `OPEN / NOT RUN`。未运行暂停中的真实 Rhino/Grasshopper 操作或切换活动文档。
9. **人工关闭 Rhino 后撤销工具并清理 Provider** — `OPEN / NOT RUN`。没有启动真实连接，未执行关闭操作。
10. **人工重启 Rhino 后自动恢复** — `OPEN / NOT RUN`。没有真实连接，未重启 Rhino。
11. **Desktop 关闭时保留 Rhino、回收 Provider/pipe** — `OPEN / NOT RUN`。没有真实连接；未关闭 Desktop/Rhino。
12. **Provider 一次自动重启、第二次等待显式 retry** — `OPEN / NOT RUN`。仅有 deterministic lifecycle/process tests；没有通过真实 Rhino 的崩溃注入与重试观察。
13. **更新/卸载后拒绝旧内存 Bridge 重连** — `OPEN / NOT RUN`。尚未在真实 Tauri/Yak 安装状态中执行更新或卸载，也没有真实旧 Bridge 重连观察。
14. **真实进程/文件/网络 trace 的秘密与路径检查** — `OPEN / NOT RUN`。没有启动 Provider/Rhino；未采集 trace，故不作“未泄露”的 live 声明。

## 关闭条件

每项 OPEN case 需要在具备 production-signed release 的受控机器上重跑，并仅记录安全版本、结果、日期与脱敏证据引用。任何失败、跳过或尚未发生的动作继续保持 OPEN；完成前 `docs/status.md` 必须保持 Rhino real Tauri/Rhino capability 为部分实现/未验收。
