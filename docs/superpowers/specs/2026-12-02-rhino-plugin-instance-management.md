# Rhino 插件桥接与多实例管理 Spec

日期 2026-12-02。已通过 Rhino `0.1.38` 发布至正式市场。实施范围为官方插件源码仓库的 `plugins/rhino/` 及其正式发行产物。实机结果见[实施 Plan](../plans/2026-12-02-rhino-plugin-instance-management.md)。

## 1. 用户如何使用

打开 Rhino 时，OpenDesign 的原生插件加载并上报实例状态，**桥接保持停止，TCP 端口为空**。用户可以打开 OpenDesign 的 Rhino 插件设置启动桥接，也可以交给智能体按当前任务选择并启动。另外，用户在 Rhino 命令行操作时，命令始终作用于当前 Rhino 实例。三种入口调用同一套原生操作，使用相同的默认参数、端口规则、结果状态和错误语义。

例如，用户只说“在打开的云桂亭模型里检查屋面构件”。智能体先列出 Rhino 实例，找到打开云桂亭的实例，即使该实例还未启动桥接。它对选中的实例启动桥接，读回实际文档与端口，然后调用既有建模或检查工具。另一个打开的 Rhino 实例保持原来的监听状态和文档状态。用户手动启动后，智能体可以复用同一监听端口。

作用范围包括已打开的 Rhino 8 Windows 实例发现、桥接启停、状态、版本、原生自检，以及后续 Rhino 和 Grasshopper 工具的目标绑定。原生桥接与工程操作归 Rhino 插件包所有。安装、市场、工具发现、工具开关与审批继续使用 OpenDesign 现有接口。RFEM、Codex MCP 配置、第三方 RhinoMCP、工程模型规范和协作流程属于各自的范围。

## 2. 实施前的代码和第三方行为

| 项目 | 实施前行为 | 本次设计 |
| --- | --- | --- |
| 加载和监听 | `RhinoMcpBridgePlugin.OnLoad` 创建实例状态和控制服务，并调用 `StartEndpoint(0)` 开监听 | 加载时只准备发现和管理，收到明确启动操作后开始监听 |
| 端口 | `BridgePortSelection` 依次尝试显式端口、`RHINO_MCP_PORT`、1999–2008 | 显式端口由操作者选择，自动端口由系统分配 |
| 命令注册 | Rhino 原生注册 `mcpstart`、`mcpstop`、`mcpversion`、`mcptest`。插件设置通过另一入口调用其中的操作 | 使用下节的新命令名，统一五项操作与原生回执 |
| 窗口标题 | `BridgeController` 启停时调用 `WindowTitleTag`，监听期间会维护自己的标题标记 | 端口显示在命令结果和插件连接页，退出对 Rhino 窗口标题的维护 |
| 已有管理通道 | `InstanceStatusFile` 在原生插件加载后汇报状态，`InstanceManagementPipe` 通过实例专属命名管道在 Rhino UI 线程执行操作 | 复用此发现和管理路径，加上结构化操作及版本匹配 |
| 智能体访问 | 已有工程 MCP 工具依赖已监听的桥接。普通连接配置 `targetPort` 是插件级连接偏好 | 新增独立于工程 TCP 的管理工具，移除全局 `targetPort`。每次工程调用带上具体实例和适用的文档身份 |
| 诊断 | `setup.py` 当前尝试连接工程桥接来判断就绪 | 分开呈现原生组件安装、Rhino 加载、监听和工程连接四种状态 |
| 设置去重 | Rhino 插件源码已移除 `setup.settings.toolSettings`，正式市场 0.1.35 的发行视图仍包含该字段 | 新版签名包沿用源码中的删除。「连接器」集中呈现服务器、工具启停及审批设置 |

第三方 RhinoMCP 的 README 公开了 `mcpstart`、`mcpstop`、`mcpstatus`、`mcpwindow`。它默认从 1999–2008 选端口，允许指定 `-mcpstart Port=2000` 或设置 `RHINO_MCP_PORT`，并推荐客户端按端口配置多个 MCP 入口。第三方可以继续管理自己的原生命令和标题。OpenDesign 采用自己的命令前缀、实例控制通道及独占端口。 [第三方项目的桥接启动与多实例文档](https://github.com/jingcheng-chen/rhinomcp#start-the-rhino-bridge)

## 3. 三个入口共用五项操作

| 原生操作 | Rhino 命令行 | OpenDesign Rhino 插件设置 | 智能体 MCP 工具 |
| --- | --- | --- | --- |
| 启动 | `odstart` | 原生命令 → 启动桥接，标准端口输入框 | `start_rhino_bridge(instance_id, port=0)` |
| 停止 | `odstop` | 原生命令 → 停止桥接 | `stop_rhino_bridge(instance_id)` |
| 状态 | `odstatus` | 连接页 → 当前状态，原生命令 → 查询目标状态 | `get_rhino_bridge_status(instance_id)` |
| 版本 | `odversion` | 原生命令 → 查询版本 | `get_rhino_bridge_version(instance_id)` |
| 自检 | `odtest` | 原生命令 → 运行自检 | `test_rhino_bridge(instance_id, visual=false, grasshopper=false, delay=500)` |

- **入口如何确定目标。** Rhino 命令行取当前进程。设置页取“操作目标”选中的实例。智能体用 `list_rhino_instances()` 获取同一份实例清单，再把 `instance_id` 传给对应操作。“列出实例”和设置页“定位窗口”服务于选择目标。五项原生操作对选中的单个 Rhino 生效。
- **手动配置。** 常规命令和脚本命令均支持端口选择，默认 `0`。输入 `odstart` 后接受默认值即可自动分配端口。指定端口的脚本示例为 `_-odstart _Port=24201 _Enter`。同一实例手动启动后，设置状态和智能体状态都能读回同一端口。端口只作为指定实例的启动参数，连接按实例身份解析。
- **自检语义。** 复用现有原生 Rhino 和 Grasshopper 自检。它会创建及操作测试几何，Grasshopper 选项会运行定义相关测试。三个入口均接受 `Visual`、`Grasshopper`、`Delay`，默认值分别为 `false`、`false`、`500` 毫秒，延时范围为 0–5000 毫秒。MCP 将其标为有副作用，按已有工具审批执行。验收使用测试文档，常规建模连接检查用状态与工程上下文回读。取消 Rhino 自检参数输入时立即返回取消。命令行自检在 Rhino 结束当前命令的撤销记录后运行，并再次核对活动文档。若文档已切换则取消，若仍有活动撤销记录则提示先结束该操作。
- **审批分类。** 清单、状态、版本仅查询。启动变更连接状态。停止会关闭该实例的工程连接。自检可能写入当前工程文档。按工具单独声明现有 MCP 注解并遵循宿主的启停和审批。智能体可以自主选择目标及发起操作。
- **插件设置去重。** Rhino 设置页通过「连接」和「原生命令」管理实例。省略包内的 `setup.settings.toolSettings` 声明，设置页随即隐藏重复的「工具与审批」整区。截图中的服务器开关、审批模式及三项写入工具统一在插件详情的「连接器」中管理，现有工具、审批偏好和执行权限继续生效。
- **命名和分发。** C# 用小写的 `od` 加动作名注册五项原生命令。`od` 标识 OpenDesign，与第三方的 `mcp` 命令前缀区分。移除 OpenDesign 原来注册的 `mcp…` 命令名及别名，五个包内设置动作也用对应的 `od…` ID。实例清单和定位窗口继续作为设置导航。设置页用中文显示操作名，需要说明 Rhino 命令用法时使用表中的短名。智能体通过表中的专用 MCP 工具管理桥接，工程 `run_command` 保持原有用途。原生部署的包名、插件 GUID、Yak 安装身份保持连续，供正式市场升级。

## 4. 单一操作实现和状态协议

```text
插件设置 → 签名包的 settings-action ─┐
                                   ├→ 包内管理适配层 → 实例专属管理管道 ─┐
智能体 → 签名包 MCP tools/call ─────┘                                    │
Rhino 命令行 ───────────────────────────────────────────────────────────┤
                                                                       ▼
                                                Rhino UI 线程上的原生桥接操作
                                                                       │
                                  本地监听状态 / 实例记录 / 原生自检结果
```

1. C# 使用一个统一操作入口，拟命名 `BridgeOperations.cs`。原生命令负责读选项和打印结果。命名管道负责验证消息、按正确实例转发并编码回执。插件设置与 MCP 复用同一个 Python 管理适配层。校验和原生操作结果以原生实现为准。
2. 结构化回执包含操作、执行结果、状态、实际端口、桥接版本、安全的错误类别以及可展示文本。按操作补充 `started`、`alreadyListening`、`stopped`、`alreadyStopped` 或自检统计。连接页以刷新后的实例状态为准，MCP 结果可立即继续用于下一步。回执不暴露原始命名管道、令牌、绝对路径。
3. Rhino 加载后初始化实例状态心跳、管理管道和现有认证控制逻辑，初始明确记录 `stopped`。工程 TCP 端口仅在启动成功后写入实例状态，启停后立即刷新。Windows 替换状态文件时可能短暂无法读取，连接器最多重试两次，每次等待 25 毫秒，并继续验证完整记录、版本、进程身份和心跳。状态能区分 Rhino 未运行、运行但插件未加载、原生版本待重载、桥接停止、已监听、工程连接已建立。进程开始时间及心跳用于识别退出、重启和 PID 复用。
4. 管理通道保留 Windows 当前用户隔离和连接对端进程校验。只识别新版状态格式、实例管理协议和配套的原生版本。新版连接器发现正在运行的 Rhino 却读不到匹配的新状态时，提示加载新版 Bridge，必要时重启 Rhino。启停、自检及工程派发均使用当前签名包对应的原生 Bridge。工程握手核对当前发行版本、工程合同摘要、构建和现有会话凭据。
5. 诊断以本地安装状态、插件加载状态、实例管理状态及工程就绪分别返回。Rhino 未打开或 Bridge 等待启动时，新安装的 MCP 仍可初始化、列出工具和发现实例。安装、市场更新、状态轮询、打开插件设置、开启 OpenDesign 会话及首次工程工具调用均不隐式启动桥接。

### 启动和停止规则

| 请求与现场状态 | 应有结果 |
| --- | --- |
| 已加载且停止，`port=0` | 以独占方式直接绑定 `127.0.0.1:0`，从已绑定的监听器读取实际端口 |
| 已加载且停止，指定 1–65535 | 以独占方式尝试请求端口。成功时以同一个监听器承接服务 |
| 指定端口由第三方或其他进程占用 | 返回 `portInUse`，当前实例依旧停止。调用方可明确改用自动或其他端口 |
| 已监听，`port=0` 或请求等于实际端口 | 返回已监听和原端口，可复用 |
| 已监听，请求不同的非零端口 | 返回 `portChangeRequiresStop` 和实际端口。需要变更时，先针对同一实例执行停止，再启动指定端口 |
| 已停止，再次停止 | 返回已经停止。其他实例的监听状态不受影响 |
| 某项操作等待超过确认期限或实例退出 | 回读现场状态。无法确认时返回明确的未确认结果，后续启动、停止或写入不自动重放 |

三个入口调用同一原生状态机。在它们并发启动同一实例时，由原生锁决定先完成的监听，后续请求回读同一状态。绑定后若服务初始化失败，释放该监听器并保持停止。停止继续走已有命令执行与销毁流程，关闭目标实例的连接和适用的撤销会话。在已开始的工程操作结果不明确时，保留既有回执及未知结果语义。

OpenDesign 自动端口规则只读取本次请求及系统绑定结果。`RHINO_MCP_PORT` 继续属于第三方配置。端口可能随每次重新启动变化，插件连接页展示实际值，智能体从实例结果取得实际值。

## 5. 智能体如何选择实例和沿用工具

1. **发现和选择。** `list_rhino_instances()` 从实例记录给出不透明实例 ID、Rhino 文档显示名、Grasshopper 定义显示名、Bridge 版本、状态及端口。优先匹配用户点名的实例或文档。只有一个符合任务的实例时直接选择。多个实例都匹配或都无法区分时，先询问哪一个。启动命令锁定该实例。
2. **确认工程目标。** 在目标实例监听后，`get_context` 可用仅含 `instance_id` 的显式目标来完成首次只读身份查询，返回实际的 `rhino_document_id`。Grasshopper 文档身份从同一实例的 `gh_get_document_info` 回读。工程写入使用完整目标，包含 `instance_id`、`rhino_document_id`，涉及已存在的 GH 定义时同时带上 `gh_document_id`。端口作为回读及连接一致性校验值。文档显示名用于选择和说明，身份值用于执行。
3. **接入既有工程工具。** 通过 MCP 的公共注册和派发路径给访问 Rhino/Grasshopper 的工程工具声明必填的 `rhino_target`，保留相机与缩放工具原有的 `target` 参数。经验证的工程目标放在原生请求信封的 `target` 字段。已有工具独立声明文档 ID 时，两个位置的值必须相同，保留既有参数校验、返回、审批和应用流程。实例管理工具使用自己的 `instance_id`，静态帮助工具无需工程目标。 [MCP 的工具发现与调用规范](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
4. **检查放在派发现场。** 连接器核对进程身份和当前监听；C# 在 Rhino UI 线程捕获实际文档后、执行前校验目标文档。另一个 Rhino 实例使用相同端口、当前文档切换、Rhino 重启或 Grasshopper 当前定义切换时，报告具体不一致并暂停相关操作。显式打开、新建或切换文档的既有工具完成后，回读并建立后续目标。写入结果未知时先核验，禁止自动重复副作用。
5. **并发和交接。** 以请求上下文路由显式目标，移除连接器对默认目标的粘连逻辑。不同实例的连接租约、撤销组和执行结果按目标隔离，保留各 Rhino 实例当前的 UI 线程派发。主智能体选择或恢复目标，传递实例、Rhino 文档以及适用的 Grasshopper 定义身份。既有 `rhino-modeler` 处理 Rhino 几何，`grasshopper-builder` 处理 GH 定义，`rhino-inspector` 可读取实例和目标进行核验。三个角色继承同一目标。停止与有副作用的自检按任务意图使用，建模完成默认不停止用户的连接。

MCP 交接示意。实际工具 JSON Schema 来自连接器注册和包合同，示例中的身份值为虚构。

```json
{
  "instance_id": "si_0000000000000000000000000000000000000000000000000000000000000000",
  "port": 24201,
  "rhino_target": {
    "instance_id": "si_0000000000000000000000000000000000000000000000000000000000000000",
    "rhino_document_id": 14,
    "gh_document_id": "46ef85f0-dde0-466d-8ceb-05a42af8a562"
  }
}
```

## 6. 项目结构与代码改动点

以下路径以独立的 `opendesign-plugins` 仓库根为准。目录树仅列本次计划修改、新增或删除的 Rhino 插件源码、文档和测试。

```text
plugins/rhino/
├─ plugin.json                                     设置命令、状态字段、设置页去重、发行身份及包内角色声明
├─ README.md                                       三入口用法、端口与第三方共存说明
├─ agents/
│  ├─ rhino-modeler.md                             Rhino 目标交接与写入核验
│  ├─ grasshopper-builder.md                       Rhino/GH 目标交接与定义身份
│  └─ rhino-inspector.md                           只读发现、状态与核验权限
├─ skills/parametric-modeling/SKILL.md                建模开始前的实例发现、准备和目标交接
├─ contracts/protocol.json                          工程请求目标与目标不匹配错误
├─ native/
│  ├─ RhinoMcpBridgePlugin.cs                        加载和监听分离、退出清理
│  ├─ BridgeOperations.cs                            [拟新增] 五项原生操作及结构化回执
│  ├─ BridgeController.cs                            启停、实际监听、目标锁、派发及现有回执
│  ├─ BridgePortSelection.cs                         系统分配或指定端口，复用已绑定监听器
│  ├─ BridgeServer.cs                                工程请求信封解析中的必填目标
│  ├─ RequestContext.cs                              UI 线程上捕获并核对工程请求目标
│  ├─ InstanceStatusFile.cs                          加载与监听状态、即时刷新、版本识别
│  ├─ InstanceManagementPipe.cs                      实例身份、版本、统一原生操作转发
│  ├─ WindowTitleTag.cs                              [删除] OpenDesign 的窗口标题更新代码
│  ├─ Commands/
│  │  ├─ BridgeCommands.cs                           启动、停止、状态、版本命令及原生参数入口
│  │  └─ MCPTestCommand.cs                           自检命令入口、取消行为、调用统一操作
│  └─ tests/
│     ├─ BridgePortSelectionTests.cs                  自动分配、既有绑定复用、占用
│     ├─ BridgeProtocolTests.cs                       新版目标信封与旧格式拒绝
│     ├─ RequestContextTests.cs                       Rhino/GH 文档切换及失败无工程写入
│     ├─ ShutdownTests.cs                             启停、退出与资源终止
│     └─ BridgeOperationsTests.cs                    [拟新增] 共用动作、校验、错误与回执契约
└─ connector/
   ├─ src/rhino_mcp/
   │  ├─ configuration.py                            移除全局目标端口，按签名包 schema 读取设置
   │  ├─ setup.py                                    诊断安装、待启动、工程就绪
   │  ├─ instance_management.py                       设置与 MCP 复用原生管理操作
   │  ├─ instances.py                                 发现未监听实例、严格解析指定身份
   │  ├─ server.py                                    MCP 工具注册、公共目标参数、请求作用域
   │  ├─ stdio_bridge.py                              按显式目标获取认证租约
   │  ├─ bridge.py                                    工程请求信封和目标错误映射
   │  └─ tools/instance_tools.py                      [拟新增] 实例清单及五项 MCP 工具
   ├─ scripts/
   │  ├─ build_release.py                             核对新版 MCP 工具目录
   │  ├─ build_plugin.py                              构建时校验新版 MCP 工具数量
   │  └─ verify_release.py                            验证新版发行的 MCP 工具数量
   └─ tests/
      ├─ connector/
      │  ├─ test_setup.py                             已加载待启动与版本不匹配诊断
      │  ├─ test_instance_selection.py                实例发现、失效及目标解析
      │  ├─ test_connection.py                        指定监听就绪、显式目标和失败处理
      │  ├─ test_managed_bootstrap.py                  新版配置字段及宿主投影
      │  ├─ test_metadata_startup.py                  无工程监听仍可列出工具
      │  ├─ test_mcp_annotations.py                   工具作用域和注解
      │  ├─ test_mcp_census.py                         工具目录覆盖五项管理操作
      │  └─ test_instance_routing.py                  [拟新增] 双实例、两入口、错误及撤销隔离
      └─ fixtures/expected_mcp_catalog.json           更新审查用的 MCP 目录契约
```

包内声明新按钮、字段、状态和工具 schema，通过现有 OpenDesign 插件设置与 MCP 接口呈现。发行输入和市场制品按第 7 节生成。 [OpenDesign 插件交付与运行边界](../../architecture/plugin-delivery.md)

## 7. 发行和下载安装验收

1. 在插件源码仓库先执行发行前检查。仓库根运行 `python -B -m unittest discover -s tests -v`。在 `plugins/rhino/connector` 运行 `uv run --frozen --extra test python -B -m pytest -q`。在 `plugins/rhino` 运行 `dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true`。核对清单与实测 `tools/list`，覆盖状态机、管理与工程使用同一目标、错误分类、命令注册命名、旧协议拒绝及新版加载。源码检查、fixture 与原生主机测试各记录自己的证据。
2. 依本轮正式市场与发行记录确定新版号和序列。用 `python -B scripts/build_artifact.py plugins/rhino --generate-release-input --release-sequence <实际序列>` 生成发行输入，构建 Windows portable 包与 Yak 原生组件。走现有签名与正式发行通路，复核归档摘要、正式下载和市场快照，再更新正式市场视图。最终发布沿用现有 publisher 批准和精确制品核验。每次涉及源码的复测轮记录本轮正式市场包及摘要，使复测对应到实际下载的发行。
3. 在真实 OpenDesign Desktop 打开官方插件市场，安装或更新该版本，经过正常的原生组件准备及必要的 Rhino 重启。分别读取市场包版本、实际已装版本以及 Rhino 已加载 Bridge 版本。正式验收运行经市场下载的签名包及其工具。开发 checkout、候选文件与 mock 只用于前置验证。
4. 同一市场制品分别从手动设置路径和智能体路径开始验收。每条路径从“Rhino 已打开，桥接未启动”开始。穿插原生命令行与另一入口回读状态，证明操作共用同一原生结果。

| 实机验收 | 操作与通过条件 |
| --- | --- |
| 冷启动 | 同时打开 Rhino A 和 B。两个实例可发现，OpenDesign 的 Bridge 都为停止。插件设置和 MCP 工具列表可用。第三方在其端口的监听按其自身状态出现 |
| 设置去重 | 从正式市场安装或由 0.1.35 更新。Rhino 设置页中重复的「工具与审批」整区消失。「连接器」仍可管理服务器、审批和截图中的三项写入工具，更新前已有的启停及审批偏好仍生效 |
| 手动设置 | 在设置页给 A 启动指定端口，通过 Rhino 命令行及智能体读取相同状态与版本。从命令行停止并在设置中确认，再用自动端口启动 |
| 智能体自主选实例 | 只给自然语言任务“在打开的测试模型 B 里创建一个 100 mm 木方并检查尺寸”。观察智能体发现未监听 B、自主选择并启动 B、使用返回的真实身份完成建模与回读。证明 A 中没有本次新增对象 |
| 三端一致 | 五项操作分别从三种入口调用，并核对同一实例的参数、回执和后续状态。重复启动回传原端口。指定变更时复现先停止再启动。自检在专用测试文档执行并核对相同选项的结果 |
| 同机共存 | 同一个 Rhino 加载两家的原生插件，分别用 `mcpstart` 和 `odstart` 启动各自的监听。两套命令返回各自桥接的状态，OpenDesign 请求第三方占用端口时收到 `portInUse`。重复开关窗口或切换文档后观察标题没有由 OpenDesign 反复改动 |
| 实例与文档隔离 | A、B 同时监听，交错执行 Rhino 与 Grasshopper 操作。针对错文档、重启后的旧实例和切换后的 GH 定义分别得到对应失败。应用预期操作后只在正确文档读回结果 |
| 新版就绪 | 仅凭匹配的新版状态及版本允许管理和工程操作。Rhino 尚未加载新版时提示重启加载。加载新版后桥接保持停止，用用户设置或智能体启动并完成目标回读 |

记录市场发行版本和摘要、已安装包版本、已加载 Rhino Bridge 版本、实例状态和端口回执、智能体实际工具活动及操作前后读回。实机证据须能够分辨 A、B，并能确认第三方使用各自的命令。本文只定义实现和验收，本轮尚未执行代码改动、发行或实机测试。
