# 官方插件交付边界

RFEM 与 Rhino 的唯一源码 owner 是独立 [opendesign-plugins](https://github.com/XIAOYUGAN666/opendesign-plugins) 仓库。本地开发根为 `D:\AI\opendesign-plugins`；每个插件在自己的 `connector/` 中维护软件适配、依赖、环境与测试。主仓库不复制 connector 实现，安装后的应用不依赖源码 checkout。

## 状态与通信所有权

- Desktop Frontend 展示 Host 投影的统一软件连接状态，并提交唯一的连接动作；启用开关只控制 Agent 是否可使用该 connector。
- Tauri Host 拥有签名市场、安装与凭据、connector 进程和唯一 `SoftwareConnectionController`。控制管道使用固定 typed contract；Host 不代理工程工具。
- Agent Server 通过标准 MCP discovery 使用已启用 connector；Agent 任务、审批和维护状态不决定软件连接状态。
- MCP Connector 实现软件 API 适配、参数校验、工程工具和软件连接确认；它不管理安装、Host 生命周期或 Agent orchestration。

各单元通过 typed Tauri IPC、Agent HTTP 和标准 MCP 通信。Rhino 的原生 Bridge 只提供经认证的软件 peer 身份与传输；RFEM/Rhino 的连接状态和重试时序均归同一 Host 控制器。

## 制品与正式市场

标准根 `plugin.json` 是插件身份事实源。Host 对实际下载制品验证签名、完整文件清单、配置契约、SBOM 与 tool preview；已安装包与市场视图不能替代实际连接证据。

RFEM 与 Rhino 的安装和更新只接受官方远端签名市场所授权的发布资产；实际更新 worker 不接收本机包字节或其他来源的替代制品。

正式市场 `published/<plugin-id>/` 是单独审批的 Stable 投影；开发源码不会自动进入市场。RFEM 与 Rhino 的发行密钥仍按既有信任策略分别校验。发布、匿名下载复验和本机 Host 安装是三个独立证据阶段。

## 插件展示资源

根 `plugin.json` 的 `extensions.com.openai.interface` 提供名称、长短说明、开发者、分类、能力标签、HTTPS 链接、品牌色及 `logo`/`composerIcon` 的可选深色变体。这里只复用展示字段，不实现截图图库、建议提示词或 `defaultPrompt` 行为。图片放在插件根 `assets/`，来源及摘要由同目录 `SOURCES.json` 记录，随自包含制品和已签名 portable inventory 交付；正式市场仍只能从已批准的制品生成。

Host 的展示投影不返回文件路径。`read_plugin_asset` 只接受 package ID、展示摘要及不透明资源 ID，读取已安装签名库存或未安装插件的签名市场库存，并检查版本及摘要；SVG 禁止外部资源并转换为有界 PNG 后经 typed IPC 返回。图片单文件不超过 1 MiB，市场仍保留 8 MiB 总量限制。`open_plugin_link` 仅按声明的链接用途打开已验证、无内嵌凭据的 HTTPS 地址，不接受任意 URL。

已安装插件的文字和图片共同绑定已安装版本；市场刷新不会提前替换其图标。更新成功后的 Host 快照刷新触发新摘要读取，迟到结果不得覆盖新版本。缺少可选字段的旧插件保留默认展示，图片解码失败回退通用图标，信任校验失败保持原错误类别。Frontend 只使用有界内存图片缓存，聊天引用继续沿用稳定 package identity，不将图片或展示元数据写入模型消息、checkpoint 或运行权限。

## 安装、配置与工程连接

安装、连接和 Agent 使用是分开的动作。插件启用决定 Agent 是否可调用工具；连接只确认 connector 能与本机工程软件通信。启用的 connector 会在 OpenDesign 启动时由 Host 恢复并进行首次确认；未启用的 connector 也可由用户显式点击连接。健康运行中的 connector 不会因点击连接而重新安装或重启。

Host 与 connector 使用唯一的 startup v3 bootstrap 和有界双向控制管道。Host 发送 `EnsureSoftwareConnection`，connector 以软件适配器执行检查并返回绑定当前安装、generation、凭据与软件实例的 typed 结果。旧 startup v1/v2 不参与运行连接，也没有 Agent 诊断 fallback。

确认成功后每 120 秒检查一次；临时故障按 5/10/20/30/60 秒退避，抖动 ±20%，最长等待 60 秒。单次检查上限 15 秒；成功证据超过 600 秒且没有新的有效确认时显示“待确认”。软件未启动、凭据缺失或明确无效、插件缺失以及兼容／信任问题会停止自动请求，显示可读原因，等待用户处理后点击连接。连接结果不会清除工程任务的未知执行保护。

RFEM 连接检查只允许 Dlubal API `Service` 调用 `get_application_info` 与 `close_connection`；不会调用模型、计算、结果、脚本或导出方法。Rhino 由已认证 Bridge peer 返回连接确认；Bridge 握手本身不等于成功，连接状态仍由同一个 Host 控制器管理。连接检查不安装、不更新、不扫描全包，也不使用 Agent tool discovery 当作软件连接证明。

## Run 与资源安全

Agent Run 冻结工具、权限、配置版本与安全上下文。连接控制独立于 Run、审批与维护；未知工程执行结果仍保留原保护，不由软件连接成功、断连或重试覆盖。

更新操作先刷新签名市场并展示即时准备进度，再统一使用“更新”入口替换已安装包，不提供单独的“修复安装”操作。详情页只展示本次观察或发起的安装/更新进度，不将持久化的旧安装错误重复展示为插件状态。不启动旧 startup 协议，也不保留旧协议字段或状态 Schema 的兼容探测。若原生组件先于 Host 包记录更新，正常更新流程只按当前远端签名目标认证原生 peer，获取无未结束执行的结算证据；此观察不向 Agent 导出执行凭据、不改写安装版本。随后仍从远端下载完整制品并由安装事务提交包记录。

安装、更新、卸载与凭据更换仍遵循原 Host/Agent 授权、revision/CAS、journal 和原生资源结算。普通连接检查不申请维护授权、不改写配置或凭据、不重放工程调用，也不因活动任务而伪造连接状态。

## 验证与范围

插件仓库独立执行 lock、完整 pytest、Ruff、mypy、原生构建和制品 verifier；主仓库执行各 owner 的 Rust、契约、前端、Agent 和文档检查。fixture、真实 Tauri Host、真实 MCP 与指定工程软件后条件是不同证明层级。

首批工程构建为 RFEM `6.14.0013.249`、Rhino 8 `8.26.25349.19001`。生产部署、多 worker、桌面退出后 Run 恢复、第三方市场和许可证调查不属于本次任务；正常运行期间审批恢复与资源保护仍为必要能力。当前能力、退役进度和检查限制见[当前状态](../status.md)。

## 退役技能与历史市场记录

已下架的示例技能不再拥有 releasePackages 或 marketplacePackages 授权；本机已有安装须先经正常 Host 卸载和 Agent 停用确认移除。正式市场序号 8 不再包含该包。

升级后的 Host 读取既有信任日志时，仅对正式发布过的序号 3–7 的五个精确签名 payload 摘要保留历史证明校验，并继续验证原始签名和记录时间。该分支只用于 checkpoint replay，不用于在线市场刷新、安装、缓存恢复或运行授权；摘要、签名或内容被改写即拒绝。旧缓存失效后可刷新当前市场，防回滚序号和其他插件的历史记录继续保留。不能通过删除整个信任日志完成迁移。

## 官方技能操作与取消边界

官方独立技能安装/更新复用 Host 操作日志和受控 worker，返回 PluginOperationV3；本机上传仍沿候选 capture/preview/显式信任 confirm，不把候选取消当作 operation 取消。新安装的插件与技能包默认停用，更新保留原启用偏好。只在用户显式启用后才进入 Agent 可用投影。

取消在发布边界按同一 registry 锁结算；请求取消不代表清理成功。发布已经胜出时保留成功结果，无法确认清理或恢复时保留安全错误/未知状态。技能候选目录绑定 operation UUID，仅清理本次拥有且未引用的候选版本，不删除旧版或其他操作的数据。操作日志含内部 target kind，以便重启按实际安装 origin/digest 核对；该内部字段不进入公开 DTO。
