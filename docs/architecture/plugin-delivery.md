# 官方插件交付边界

官方插件的唯一源码 owner 是独立 [opendesign-plugins](https://github.com/XIAOYUGAN666/opendesign-plugins) 仓库，本地开发根为 `D:\AI\opendesign-plugins`。RFEM、Rhino 各自拥有 Provider、Skills、原生组件、依赖锁、环境和测试。主仓库不保留重复 Provider 项目，安装后的应用不依赖任何插件源码 checkout。

## 状态与通信所有权

- Desktop Frontend 拥有通用市场、插件详情、配置／凭据输入、权限与审批提交；通过 typed IPC、官方 LangGraph SDK 和唯一 assistant-ui Runtime 接线。
- Tauri Host 拥有可信市场、签名与下载校验、安全解压、安装 journal、Credential Manager、原生例程、Provider process／port／generation 和 Agent attachment；不拥有工具 Schema、工程工作流或审批决定。
- Agent Server 拥有官方 MCPAdapter 发现、权限、逻辑 Run 配置、LangGraph interrupt／resume、ExecutionGate 与维护准入；不 import Provider、不监督其进程、不读取业务密钥。
- MCP Provider 拥有真实工程 API、typed tools、风险与参数校验、软件会话、工程执行 journal 和错误；不拥有安装、聊天或 Agent orchestration。

跨 owner 使用窄 Tauri IPC、受控 Agent HTTP 和标准 MCP。Business API 不承担插件安装。必要的 Windows 软件检测、Yak、Bridge pipe 与进程树适配属于 Host，不能恢复固定插件身份注册表或通用 shell API。

## 制品与正式市场

标准根 `plugin.json` 是人工身份事实源。OpenDesign 最小 native extension、配置 Schema、真实 MCP 声明生成的预览及 Windows 资产由 typed source 和发行流程一致生成。签名 receipt 绑定精确版本、Manifest、资产摘要、长度与库存。Host 不接受目录自带的新信任根。

唯一正式市场和 `published/<plugin-id>/` Stable 视图由已批准发行输入生成；未发布开发源码不改变正式市场。Host 实际安装使用签名 Release binding。RFEM 与 Rhino 使用独立密钥，身份分别为 `rfem-publisher-v1`、`rhino-publisher-v1`，无旧身份 alias 或宽限路径。

RFEM 0.1.1、Rhino 0.1.15、市场序号 1 已最终批准并公开，匿名下载、生产 Host 验签／安装、正式来源刷新和离线缓存已复验。后续发行仍须最终确认。生成、签名与 CI 的操作说明由插件仓库[发行文档](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/main/docs/releasing.md)维护。

## 插件展示资源

根 `plugin.json` 的 `extensions.com.openai.interface` 提供名称、长短说明、开发者、分类、能力标签、HTTPS 链接、品牌色及 `logo`/`composerIcon` 的可选深色变体。这里只复用展示字段，不实现截图图库、建议提示词或 `defaultPrompt` 行为。图片放在插件根 `assets/`，来源及摘要由同目录 `SOURCES.json` 记录，随自包含制品和已签名 portable inventory 交付；正式市场仍只能从已批准的制品生成。

Host 的展示投影不返回文件路径。`read_plugin_asset` 只接受 package ID、展示摘要及不透明资源 ID，读取已安装签名库存或未安装插件的签名市场库存，并检查版本及摘要；SVG 禁止外部资源并转换为有界 PNG 后经 typed IPC 返回。图片单文件不超过 1 MiB，市场仍保留 8 MiB 总量限制。`open_plugin_link` 仅按声明的链接用途打开已验证、无内嵌凭据的 HTTPS 地址，不接受任意 URL。

已安装插件的文字和图片共同绑定已安装版本；市场刷新不会提前替换其图标。更新成功后的 Host 快照刷新触发新摘要读取，迟到结果不得覆盖新版本。缺少可选字段的旧插件保留默认展示，图片解码失败回退通用图标，信任校验失败保持原错误类别。Frontend 只使用有界内存图片缓存，聊天引用继续沿用稳定 package identity，不将图片或展示元数据写入模型消息、checkpoint 或运行权限。

## 安装、配置与工程连接

可信安装独立于工程软件、原生激活和业务凭据。安装默认开启；缺 RFEM Key 时保留安装与预览，Rhino 不存在或未运行时延迟原生步骤。普通配置保存不要求提交业务 Key。

业务密钥由当前用户 Windows Credential Manager 管理，仅经受控匿名管道进入 Provider，不进入参数、环境、日志、模型或前端持久化。RFEM 显式向未修改的 `dlubal.api` 传递 `api_key_value`。用户已批准官方 SDK 自身的 INI 读取和名称查找；Host／UI 不导入默认 Key，不写入或迁移 INI，不以其替代手动凭据。

保存不代表已认证。工程连接验证为有界只读请求，区分软件不可用、认证失败、授权／额度限制及构建不兼容；不执行工程副作用或高频付费轮询。签名预览不产生 callable；执行仍来自 MCPAdapter 对真实 Provider 的发现，并在派发前检查凭据与连接。

启用的 RFEM 插件由 Host 在启动后及之后每 300 秒执行一次固定只读连接检查；仅已审计且身份匹配的制品允许自动检查。当前审计覆盖 RFEM 0.1.1 和 0.1.2、`dlubal.api` 2.14.13 的 `get_application_info` 和 `close_connection` Service 调用；其他制品不会自动调用。已结算成功的观察保存在进程内并绑定资源身份，600 秒后显示待确认；它不构成工程执行许可。Windows 唤醒后撤销旧展示证据并重新检查，Rhino 使用现有认证 Bridge 和 Provider 信号。列表与详情使用同一连接状态，并提供“重新连接”；安装修复仍是独立操作。

对同一已接通 Provider 的连接检查复用进程及 Agent 已接受的精确资源清单，只刷新连接结果和当前执行观察，不重复扫描制品文件或同步技能。每次仍检查当前签名信任、撤销、凭据存在性及资源身份；软件、配置、密钥或 Provider generation 改变时回到完整准备流程。安装、更新和进程重建继续执行完整库存校验。手动连接检查可等待同一后台检查的结果，不因该检查自身推进版本而重复发起验证。Rhino 的显式重连等待实际就绪，超时返回连接失败，不把已发送通知当作成功。

安装与更新的已完成记录不作为详情页常驻提示；失败更新可关闭当前提示，后台记录仍保留。维护进度和失败位于概览上方，连接器仅呈现当前连接及本次连接结果。

## Run 与资源安全

新逻辑 Run 冻结插件、工具、普通权限、非敏感配置及 revision、Skills 和安全上下文；审批恢复沿用同一配置，下一消息的新 Run 才读取最新值。凭据失效、断连、硬性安全限制和工具失败不被快照掩盖。

当前 Agent 维护授权与 Host 资源 owner 保护活动 Run、审批暂停、后台执行和更新／卸载。操作保留原 request／operation 身份及 CAS；journal 不构成维护或执行授权。原生安装、进程退出和 Agent attachment 分别结算，工具回执不能替代工程后条件。

Provider 自动重试归现有 Host 调和循环所有，内存策略只控制下次准入时间：软件未就绪和短暂准入／transport 争用采用 5/10/20/30 秒退避及 ±20% jitter；崩溃重建采用 1/2/4/8/30 秒及同等 jitter，滚动十分钟最多五次。成功启动不清空窗口预算，超限等待显式重试或新 Host lifetime；正常卸载结算后清除该安装的重试状态。信任错误、缺凭据和未知结果不盲重试；已认证的软件／配置身份变化仍必须重新经过原安全门。显式重试保持原请求 revision 与 mutation guard，未结 preparation 先走原结算路径。健康资源可以复用，计时器不授权销毁活动资源或重放工程动作；后台不进行 Dlubal 业务认证轮询。

工程写入前记录 attempt；未知结果保留证据并阻止重放。拒绝、停止和结束任务复用官方运行／审批机制与 ExecutionGate。Thread、checkpoint、独立导入 Skills、工程模型和未结结果不属于旧源码清理范围。

## 验证与范围

插件仓库独立执行 lock、完整 pytest、Ruff、mypy、原生构建和制品 verifier；主仓库执行各 owner 的 Rust、契约、前端、Agent 和文档检查。fixture、真实 Tauri Host、真实 MCP 与指定工程软件后条件是不同证明层级。

首批工程构建为 RFEM `6.14.0013.249`、Rhino 8 `8.26.25349.19001`。生产部署、多 worker、桌面退出后 Run 恢复、第三方市场和许可证调查不属于本次任务；正常运行期间审批恢复与资源保护仍为必要能力。当前能力、退役进度和检查限制见[当前状态](../status.md)。
