# Dlubal 官方 MCP 接入 OpenDesign 插件包

设计已确认，候选验收进度见原生清单。最近复核日期为 2026-11-24。已选 Dlubal 面向 Codex 等第三方 MCP 客户端的独立环境和 stdio 运行方式。采用自有 Connector 重构路线，以官方 `dlubal-mcp 1.0.28` 为功能基线，本次从官方发布包一次性导入 RFEM 工具及关联实现，融入 OpenDesign 自有 Connector，为自有工程工具预留扩展点。本次候选为 0.2.0。验收范围为 RFEM。

## 1. 已核对的官方发布

- PyPI 当前最新的公开稳定发布为 **`dlubal-mcp==1.0.28`**，上传于 2026-11-18。下载并核对了源码包和 wheel 的 SHA-256，两个包的 38 个 Python 模块逐字节一致，且均通过 AST 解析。源码包还提供测试和执行生命周期文档。安装说明面向 1.0.17 及以上版本，推荐本地 stdio。 [PyPI 发布](https://pypi.org/project/dlubal-mcp/1.0.28/) · [官方安装说明](https://apidocs.dlubal.com/installation_mcp.html)
- 官方 1.0.28 发布的依赖要求为 FastMCP `>=2.13.0.2,<3` 和 Python `>=3.11`。安装说明与包元数据对 Python 3.14 的支持表述不同，本次候选沿用现有 Windows x64 CPython 3.12。 [官方发布元数据](https://pypi.org/pypi/dlubal-mcp/1.0.28/json)
- `dlubal.api` 是单独安装的工程 SDK，不能随 MCP 升级自动选最新。官方要求 SDK 的次版本与程序匹配，例如 RFEM 6.15 用 API 2.15.x，RFEM 6.16 用 2.16.x。当前 PyPI 最新 SDK `2.16.7` 标明完全匹配 `X.16.0007.709.11a8523d70b`。官方第三方客户端流程为用户准备独立 Python 环境，软件升级后按新的 SDK 次版本系列更新。验收记录仍保留实际测过的 **RFEM 完整构建 + SDK 精确版本 + MCP 版本**，这组数据用于复现和排错。 [官方安装说明](https://apidocs.dlubal.com/installation_mcp.html) · [SDK 2.16.7](https://pypi.org/project/dlubal.api/2.16.7/)
- Dlubal MCP 1.0.28 只作为本次重构与验收的参考基线。官方 RFEM 源码导入后由 OpenDesign 独立维护，`ORIGIN.md` 记录此次来源。后续构建与运行使用本仓库代码，插件源码不与上游文件做持续比对。

## 2. 官方源码怎样工作

| 源码入口 | 1.0.28 的行为 |
| --- | --- |
| `__main__.py`、`core/server.py`、`core/products.py` | 显式 `--transport stdio` 走 FastMCP 的 stdin/stdout，日志送 stderr。stdio 与 HTTP 共用工具注册，HTTP 的 Bearer、限流和控制路由只在 HTTP 入口。CLI 省略 transport 时默认 HTTP。按 API 模块能否导入与 `DLUBAL_MCP_PRODUCTS` 注册工具。安装位置检测供状态使用，`health_check` 的运行状态是 TCP 探测。业务连接需由 `get_rfem_application_info` 验证。 |
| `rfem/config.py`、`rfem/session.py`、`core/rpc_deadline.py` | RFEM 默认连接 `127.0.0.1:9000`。官方配置支持环境变量和保存的 Key，stdio 本身无需 MCP Token，实际 gRPC 调用需要 Dlubal API 凭据。每个进程内 RFEM session 使用锁，每次操作建立和关闭 gRPC 连接。应用信息的 RPC 上限为 20 秒，结果查询的 RPC 上限为 120 秒。RFEM 连接最多尝试 3 次，失败后的重试间隔为 0.5 秒。端口探测超时 0.5 秒，运行状态缓存 2 秒。 |
| `core/introspection/`、`rfem/model_operations.py`、`rfem/results.py` | API 自省从所装 SDK 的 Protobuf 描述符和方法签名生成，支持字段、枚举、关系和分页。类型化写入预校验 Protobuf 对象，在新模型写入并验证 Z 轴方向，再逐项创建对象。计算用显式模型 GUID，保留 RFEM 警告。结果读取限定结果类别、对象与工况，核对返回行，并给出单位、数量边界和结果哈希。 |
| `rfem/execution.py`、`rfem/model_binding.py`、`rfem/stale_release.py`、`rfem/section_guard.py` | 写入、计算和脚本共享 SQLite 执行记录。使用执行 UUID、输入指纹和上下文判断重复请求，沿用同一 ID 查询原操作。模型 GUID 和上下文绑定可避免活动模型切换后误操作。进程内锁之外还有数据库与工作锁，处理 active/unknown、跨进程与遗留记录。部分写入、连接中断及清理失败需要按执行状态处理。截面保护、实际写入回读和结果判断继续由官方代码承担。执行默认等待 120 秒，超时可回 `running`。官方的执行类返回在状态不是 `succeeded` 时标记原生 MCP `isError`，同时携带结构化状态。 |
| `core/sandbox.py`、`rfem/tools.py` | Python 脚本入口校验 AST、限制 builtins 和私有属性，通过绑定的工程 API 执行并记录输出。官方 stdio **默认开放脚本**，显式 `DLUBAL_MCP_ALLOW_SCRIPTS=false` 才移除脚本入口。该 AST 约束是脚本接口自身的限制，OpenDesign 的审批与执行许可仍在调用前独立生效。 |

RFEM 单产品时源码有 8 个工具，脚本关闭时剩 7 个。按用途为诊断 `health_check`、`get_rfem_application_info`，API 与工程结果读取 `inspect_rfem_api`、`read_rfem_results`，类型化创建和计算 `write_rfem_model`、`calculate_rfem_model`，以及 `run_rfem_script`、`get_rfem_execution`。源码只为应用信息与执行状态两个工具显式声明 `readOnlyHint: true`。测试需要核对最终线上目录，签名预览从同一工具目录生成。

本次重构和实机验收均聚焦 RFEM，包括上述 8 项工具及其支撑模块。RSTAB 和 RSECTION 不在插件范围内。本次 RFEM 插件包暂不提供随包 Skill 或技能流程。

## 3. 现有插件和差距

本轮复核 OpenDesign 主仓库 `b4a55737` 和独立插件仓库 `470d5a3`。现有 `dlubal-rfem` 的接入起点是官方 `1.0.14`，随后独立维护。开发源码 `0.1.6` 的标准 MCP 声明已使用 stdio，入口是自有 `dlubal_rfem_mcp --stdio`。该 Connector 使用 FastMCP 4.0.3 / MCP 2.2.0，setup 当前只认 RFEM `6.14.0013.249` / `dlubal.api==2.14.13`。保留现有已验收制品作为回退来源，候选要重新验证。 [Connector 来源](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/7405809a13ae805ec0158ae1f550431ddbfa2d05/plugins/dlubal-rfem/connector/ORIGIN.md) · [插件 stdio 声明](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/7405809a13ae805ec0158ae1f550431ddbfa2d05/plugins/dlubal-rfem/mcp.json)

| 差距 | 建议处理 |
| --- | --- |
| 官方基于 FastMCP 2.x，现有 Connector 基于 4.x | 新 RFEM 插件独立环境遵循官方 `fastmcp>=2.13.0.2,<3` 与发布包的依赖范围。选择并锁定已验证的依赖版本。Agent Server 通过标准 MCP 使用自己锁定的客户端。协议验收覆盖 initialize、tools/list、tools/call、structuredContent 和 isError。 |
| Key、实例与状态目录输入不同 | 复用签名 `dlubal-api-key` 槽位、`PLUGIN_RFEM_API_KEY` 和 diagnose 匿名管道。签名启动层传入已准备的本机实例、凭据及 `PLUGIN_DATA` 内的执行库路径。缺 Key 或实例匹配失败时仍可发现目录，涉及工程连接的调用按当前门禁返回安全错误。验证无官方 INI 或其他环境值的意外回退，也验证不会写入额外凭据文件。 |
| `health_check` 语义与只读分类 | 健康探测、MCP 就绪、Service 凭据验证各自展示其实际含义。官方工具注解原样保留，由同一运行目录生成签名预览。Agent 当前只有签名预览与实时目录的 input schema 一致且两端都声明只读时才授予只读分类。审批及其展示属于客户端行为，保持原生 MCP 描述和结果完整。 |
| Agent MCP 当前读取超时为 30 秒，官方 RFEM 写入最多等待 120 秒 | **已定**。Agent 对 RFEM 插件的工具调用采用官方的 120 秒等待值，MCP 握手保持独立预算。官方 `ExecutionManager.submit` 的默认等待原样保留为 120 秒，结果读取的 RPC deadline 保持 120 秒，应用信息的 RPC deadline 保持 20 秒。端到端在真实边界检验官方 `running` 回执及执行标识，准确保留 `unknown`、`busy` 及随附标识。Agent 等待边界与服务器回执若实测存在竞态，记录结果供确认，保留两端已确认的数值和官方返回语义。断线或超时后按已知执行 ID 查询，禁止自动重放。保留上游 `execution_id` 可选参数；客户端派发关联须兼容现有审批参数绑定。等候预算和返回保真归 Agent。 |
| Thread MCP 寿命与工程操作寿命不同 | 同一安装的所有 Thread MCP 进程共享一个执行库。更新时查明旧库 schema、执行 ID 和模型绑定兼容性，有活动或未知记录时须维持阻塞和查询能力。必要时显式迁移并验证回退。验证关闭聊天、idle 回收、取消、进程退出、升级及回滚后的行为。官方 CALC/CLI 默认库保持各自所有权，RFEM 验收使用隔离模型，避免与外部工具同时写入同一实例。 |
| 现有审批偏好需要兼容实际工具 | 构建时与官方 `tools/list` 和调用样本对账。沿用现有 package ID、RFEM server ID 和官方原生工具名。旧 Run 的审批按现有目录指纹复核。 |

当前证据入口为主仓库的 [插件交付](../../architecture/plugin-delivery.md)、[ADR 0019](../../architecture/adr/0019-use-agent-owned-plugin-runtime.md)、[客户端 transport](../../../apps/backend/agent-server/app/agent/plugin_runtime/mcp/transport.py)、[凭据和数据注入](../../../apps/backend/agent-server/app/agent/plugin_runtime/mcp/installed.py) 和 [审批与错误转换](../../../apps/backend/agent-server/app/agent/plugin_runtime/admission/tools.py)。

## 4. 已选方案与扩展边界

在独立插件仓库现有 `plugins/dlubal-rfem` 下重构自有 Connector。沿用包 ID、RFEM server ID、签名安装链、Credential Manager 槽位和工具偏好。正式插件运行 OpenDesign 自有 Connector 和匹配的 `dlubal.api`。Connector 统一使用一个 `dlubal_mcp/` Python 包，在官方目录布局内融合完整 RFEM 工具链和 OpenDesign 自有模块。整个包随自有插件构建，运行时由签名入口启动。

### 第三方客户端运行契约

1. **独立环境**。在插件自己的 Python 环境中运行自有 Connector 和独立的 `dlubal.api`。工程软件仍单独安装、启动并开通 gRPC API。Dlubal CALC 的 Windows 配对程序、云中继和工程软件内置 Python 属于 CALC 接法，本插件使用官方 Codex 接法的独立环境。
2. **一个 RFEM 环境**。安装时，插件自动检测本机已安装的 RFEM，默认以版本号最高的已安装 RFEM 为目标。签名 setup 根据该 RFEM 的兼容信息选择 `dlubal.api`，从 PyPI 下载官方 wheel、校验摘要并缓存，记录实际 SDK 版本。插件只维护一个供 MCP 使用的 Python 环境。轮包缓存用于重复准备。用户无需选择 Python、SDK 或 RFEM 版本。
3. **由 MCP 客户端启动**。Agent Server 根据签名包里的标准 `mcp.json` 启动自有进程并走 stdio。Connector 用同一套工具注册访问 Dlubal gRPC。stdio 连接无需额外 MCP Token，Dlubal API Key 继续使用现有签名槽位。连接设置只保存一组本机 RFEM API 地址和端口。默认使用 `127.0.0.1:9000`，地址限定为本机回环地址，端口可按本机 RFEM 的实际配置修改。修改地址、端口只改变 gRPC 请求发往哪里，SDK 由安装检测选中的 RFEM 版本决定。配置的端点必须通过当前已配对 SDK 的 Service 连接验证，才允许派发工程调用。连接失败按可确认的错误分类反馈。SDK 与 RFEM 的版本配对以本机安装检测和官方兼容信息为依据。

上游依据为 [面向 Codex 等客户端的独立安装说明](https://apidocs.dlubal.com/installation_mcp.html)。CALC 的另一条运行链路见 [CALC Connector 说明](https://calc.dlubal.com/en/docs/rfem/connector#which-version-is-actually-running)。

### 功能对齐与发版

- **本次一次性导入官方 RFEM 实现**。直接使用官方 1.0.28 中 RFEM 的 8 个工具及关联实现作为初始代码，保留工具函数、业务分支、默认值与调用链。OpenDesign 专用接入放在同包的 `setup.py`、`plugin_stdio.py`。保留名称、描述、参数及默认值、输入与输出 schema、注解（包括缺省注解）、工具可见条件、结果内容、结构化字段、错误状态及工程行为。对照 SDK 自省、类型化建模、结果回读、脚本、执行日志、超时或中断后的状态查询、截面回读及跨进程竞争。由本包的实际注册生成实时 `tools/list`，以该目录生成签名预览，并用实际 `tools/call` 对账。OpenDesign 的签名、凭据、审批和调用呈现在原生 MCP 契约之外接入。
- **目录组织**。沿用官方包名和 `core/`、`rfem/` 的目录布局。同一目录内加入 `setup.py`、`sdk.py` 和 `plugin_stdio.py`，承载 OpenDesign 的安装、配置、凭据注入与启动。入口、工具和共享模块纳入同一个 Python 构建包。按检测到的最新 RFEM 安装准备唯一 Connector 环境，原生工具名保持稳定。
- **脚本与传输**。使用官方 stdio 默认目录注册 8 个 RFEM 工具，`run_rfem_script` 的用户启停与审批只在现有「连接器 → 写入工具」中管理。关闭工具改变 Agent 的工具可用性，保留 MCP 原生目录与工具合同。插件正常入口为 stdio。
- **自有扩展**。保留官方同名工具的行为，自有新能力作为同一 Connector 下的独立工具定义，使用同一风险标注、签名预览和执行边界。公共工具 schema 由对应工具的类型生成。以后升级对比上游工具、行为和执行恢复用例，再按需更新实现。
- **版本交付**。建议下一个候选为 `0.2.0`，版本以 `plugin.json` 为唯一人工维护入口。构建新版 portable 包、生成签名预览和审查清单，用现有签名机制验证候选。正式 Stable 发布另经现有发行审批。市场发布新版后，由用户在插件详情使用「更新到最新版本」或「安装其他版本」主动发起安装。沿用统一版本选择、签名校验和操作进度。

## 5. 后续验收只覆盖 RFEM

本机确认装有 RFEM `6.14.0013.249` 和 `6.16.0005.287`。现有 6.14 配对为 SDK `2.14.13`。本机 6.16 的精确配对是 SDK `2.16.5`，PyPI 说明关联构建 `X.16.0005.287.74ddbf6781f`。当前本机两代并存用于验证默认选择最新的 6.16、地址端口变化不改 SDK，以及将端口改到旧版 RFEM 的 API 端口后，现用 SDK 不会建立可用的工程连接或派发调用。6.14 配对仅记录现用旧版的基线。 [SDK 2.16.5](https://pypi.org/project/dlubal.api/2.16.5/)

| RFEM 工具 | 验收时必须观察到 |
| --- | --- |
| `health_check` | 插件运行时、安装探测和端口状态准确。 |
| `get_rfem_application_info` | 真实 Service 连接成功，返回选定 RFEM 构建，错误凭据可诊断。 |
| `inspect_rfem_api` | 返回当前 SDK 的字段、枚举、方法签名与分页。 |
| `write_rfem_model` | 经审批创建一次性模型，用原生 UI 确认对象、Z 轴和模型身份。 |
| `calculate_rfem_model` | 按显式 GUID 计算，核对真实 RFEM 状态、警告和目标模型。 |
| `read_rfem_results` | 核对模型、工况、对象、单位和已知值。每种官方结果类型使用适用模型，并覆盖无结果。 |
| `run_rfem_script` | 经审批在一次性模型执行受控脚本，核对输出和工程后条件。 |
| `get_rfem_execution` | 用原 ID 查短操作、长操作及故障后的状态，核对重复请求只有一次工程效果。 |

1. **Connector 和签名候选**。运行插件仓库的包级检查及 RFEM focused tests，核对工具合同、无 RFEM 时的安装提示、RFEM 未启动时的 SDK 准备、原版本升级、拒绝与批准、双 Thread 串行、异常断线恢复及回退。若变更 Agent 的调用契约，运行相关 MCP 集成测试。
2. **Tauri MCP**。走真实 OpenDesign Windows WebView 的候选安装、连接、`/mcp` 发现、聊天发起工具、审批和结果展示，为上述八项逐项记录版本、调用和结果。
3. **Desktop Agent**。使用 `agent-desktop` 观察 RFEM 原生程序，核对实际活动模型、建模对象、计算状态和结果页。产品后条件由 RFEM 原生状态取证，工具响应由 Tauri MCP 取证。验收模型与用户工程隔离。 [现有 RFEM 原生验收清单](../../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md)

## 6. 插件内安装和设置

沿用 Rhino 的分工。插件声明和执行自己的 setup 步骤，通用插件详情负责发起操作和渲染进度、设置、结果。Rhino 在 `prepare` 阶段安装和确认 Bridge，在 `diagnose` 阶段确认连接。RFEM 的 `prepare` 准备本地 Python 环境与匹配系列的 SDK，`diagnose` 验证实际实例、凭据和 gRPC Service。签名包准备步骤使用账户当前权限，凭据由既有安全槽位和管道处理。 [Rhino setup 当前源码](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/7405809a13ae805ec0158ae1f550431ddbfa2d05/plugins/rhino/connector/src/rhino_mcp/setup.py) · [现有安装与设置架构](../../architecture/plugin-delivery.md)

| 用户看到的阶段 | 现有页面与后续包内职责 |
| --- | --- |
| **安装 / 更新** | 现有插件详情显示统一操作区。复用签名下载、校验、准备进度和继续／重试。首次安装时，未检测到 RFEM 则提示先安装 RFEM，安装操作停在准备步骤。已安装 RFEM 时，`prepare` 按检测到的最新版本准备并校验插件私有环境，包括 RFEM 未启动的情况。验证 gRPC 连接须等目标 RFEM 启动并开启 API。用户无需运行命令或选择 SDK、Python、安装路径和版本。 |
| **插件设置** | 复用通用配置弹窗。必填用户数据为 Dlubal API Key，已有凭据留空即保留。RFEM API 地址、gRPC 端口和 Dlubal API Key 在同一个设置弹窗直接显示。地址与端口通过包声明的普通字段呈现，默认采用官方值，自定义地址和端口只在实际需要时调整。Python 路径和实际 SDK 版本属于 setup 结果，只作诊断信息。 |
| **保存并诊断** | 执行现有设置保存，再由包声明的 `diagnose` 查询实际 Service，显示连接成功、Key 缺失或被拒、软件未启动、端点不可达或组件缺失。RFEM 升级导致调用失败时，保持正常的连接或工具错误反馈，由用户在插件页卸载并重新安装。 |
| **连接诊断** | 仅有一组 RFEM API 地址与端口，默认 `127.0.0.1:9000`。保存后使用当前已配对的环境验证 gRPC Service。连接失败时展示可确认的原因。用户可在目标 RFEM 的程序选项查看实际 gRPC 端口。 [官方 Codex 配置](https://apidocs.dlubal.com/installation_mcp.html#configuration) · [官方端口说明](https://www.dlubal.com/en/support-and-learning/support/faq/005746) |

### SDK 准备与更新的三种场景

已确认插件可以联网从官方 PyPI 下载并缓存 `dlubal.api`。插件自动匹配 RFEM 与 SDK，具体补丁参考官方兼容声明，用户在现有页面完成操作。已确认只维护一个环境和一组连接，默认匹配本机最新安装的 RFEM。首次安装与 RFEM 升级后的处理已确认。OpenDesign 插件自身发新版时的手动更新入口已确认。更新取消、失败恢复和未结操作处理按现有插件运行时契约核对。

| 场景 | 已核对的官方行为 | OpenDesign 设计状态 |
| --- | --- | --- |
| 首次安装 | 官方 Codex 流程以 RFEM 已安装为前提，先建独立环境并安装匹配的 SDK，再配置并启动 stdio。 | **已定**。没装 RFEM 时提示先安装 RFEM。已装但未启动时正常自动准备匹配的 SDK，RFEM 启动并开启 API 后再验证连接。 |
| 更新 OpenDesign 插件 | OpenDesign 插件版本属于本项目的独立发行。 | **已定**。市场发布不启动更新。用户在插件详情点击「更新到最新版本」或「安装其他版本」，由现有签名安装流程准备所选发行版。环境依赖与恢复属于该安装步骤的实现和验收。 [现有插件交付](../../architecture/plugin-delivery.md) |
| RFEM 软件更新 | 官方由使用者在 RFEM 升级后手动为独立环境安装匹配的 SDK。 | **已定**。RFEM 升级本身、保存连接设置、连接失败和工具失败都不触发环境维护。用户需要使用新版本时，从插件页主动卸载并重新安装。重装执行首次安装规则，重新检测本机最新 RFEM 并准备唯一的匹配环境。沿用现有卸载语义，重装后重新配置 Key 与偏好。 |

官方 `rfem/execution.py` 的聊天上下文绑定带 endpoint。查询绑定时发现 endpoint 已变化会拒绝沿用原模型，并要求明确给出目标。它处理的是模型上下文，MCP 会话端点和 SDK 选择仍来自启动配置。用户主动更新插件时，旧聊天、待审批调用和未结执行 ID 的验证沿用各自的运行时契约。 [官方 Codex 安装与升级](https://apidocs.dlubal.com/installation_mcp.html) · [官方 Python SDK 兼容说明](https://apidocs.dlubal.com/installation_python.html) · [1.0.28 官方源码发布](https://pypi.org/project/dlubal-mcp/1.0.28/#files)

## 7. 项目目录与官方源文件清单

以已核验的 1.0.28 发布物为来源。静态复核显示，排除 RSTAB 与 RSECTION 目录后，官方入口、RFEM 和共享代码共 30 个 Python 文件。旧版本对应位置有 6 个文件缺失、20 个归一化 AST 有差异、4 个 AST 相同；这些差异用于定位本次需要补齐的模块。旧版 stdio 入口只调用 RFEM 专属注册，漏掉官方共用 server 层的 `health_check`。候选通过同一包内新增的 `plugin_stdio.py` 调用官方 stdio 构建路径。 [官方源码发布](https://pypi.org/project/dlubal-mcp/1.0.28/#files)

```text
opendesign-plugins/
├── scripts/verify_artifact.py               归档的真实 stdio 探针
└── plugins/dlubal-rfem/
    ├── plugin.json · mcp.json
    ├── README.md · assets/
    ├── packaging/                           OpenDesign 发行输入
    └── connector/
        ├── pyproject.toml · uv.lock · README.md · ORIGIN.md
        ├── packaging/                       本项目依赖锁和签名输入
        ├── scripts/                         构建、签名和验包
        ├── tests/                           官方行为对照、插件边界和 RFEM 原生测试
        └── dlubal_mcp/                       统一的 Connector Python 包
            ├── __init__.py · __main__.py      沿用上游目录布局的入口
            ├── setup.py · sdk.py            OpenDesign 安装准备、SDK 缓存与连接诊断
            ├── plugin_stdio.py              OpenDesign stdio 启动、配置与凭据注入
            ├── core/
            │   ├── __init__.py · server.py · config.py · products.py
            │   ├── auth.py · rate_limit.py · logging_config.py
            │   ├── client_application.py · off_loop.py · rpc_deadline.py
            │   ├── operation_control.py · product_execution.py · sandbox.py
            │   ├── catalog.py · identity.py · release.py    OpenDesign 构建声明及校验
            │   └── introspection/
            │       └── __init__.py · index.py · resolve.py · render.py
            └── rfem/
                ├── __init__.py · config.py · session.py · tools.py
                ├── execution.py · model_binding.py · model_operations.py
                └── results.py · section_guard.py · stale_release.py · state_fingerprint.py
```

`plugin.json` 的签名 setup 使用 `python -m dlubal_mcp.setup`，`mcp.json` 的 stdio 命令使用 `python -m dlubal_mcp.plugin_stdio`。构建产物包含这一个 Python 包。新版完成入口迁移后，旧 `dlubal_rfem_mcp/` 源码归并进该结构。实施时移除本包的 `skills/rfem-workflow/`，同步更新包说明、打包输入及相关测试，确认签名归档和插件详情无随包 Skill。

`auth.py` 和 `rate_limit.py` 是参考版本 `core/server.py` 的导入依赖，纳入本次依赖闭包核对；正式入口只启用本机 RFEM 的 stdio。官方 `docs/` 和 `tests/` 用于本次对照。首次验收按模块审阅源码差异，确认工具及共享逻辑来自官方实现，接入改动可追溯；再比较实际 MCP 工具目录和调用行为。导入后的源码由本仓库独立维护。本次如遇需要改变已确认工具行为的差异，先向用户说明。

官方 `RFEMSession` 会把 Key 名和值同时传给 SDK。核对了 SDK 2.16.5 官方 wheel 的 `dlubal/api/common/connection.py`，同时提供两者可触发写入 `config.ini`。OpenDesign 在自有启动层通过官方配置入口提供仅值形式的凭据，验证缺 Key 时不会走 INI 回退，并验证实际 SDK 调用不会新增、覆盖或泄露凭据。执行库路径同样经官方设置配置。 [官方认证说明](https://apidocs.dlubal.com/access_control.html) · [SDK 2.16.5](https://pypi.org/project/dlubal.api/2.16.5/)

| OpenDesign 主仓库目录 | 本次对接面 |
| --- | --- |
| `apps/desktop/src/app/plugins/` | 插件目录和详情的现有入口。 |
| `apps/desktop/src/components/plugins/plugins/` | `plugin-detail-page.tsx`、`plugin-operation-progress.tsx`、`plugin-configuration-panel.tsx` 复用统一布局、进度、Schema 字段和诊断提示。 |
| `apps/desktop/src/lib/plugins/` | 现有 typed management client 和 contract。网页预览只在独立副本使用现有 E2E adapter 和演示后台数据。 |
| `apps/backend/agent-server/app/control_api/plugin_management/` | 现有插件安装、配置、凭据槽位和读取入口。 |
| `apps/backend/agent-server/app/agent/plugin_runtime/{install,configuration,mcp,admission}/` | 现有签名 setup、配置、stdio、审批和状态映射。 |
| `apps/desktop/src-tauri/` | 现有 Windows Credential Manager 窄 IPC。 |
| `apps/desktop/tests/e2e/` 和 `apps/backend/agent-server/tests/integration/` | RFEM 原生验收及安装和 MCP 契约。 |

## 8. 复核结论与实现验收

安装、升级、卸载、版本选择、设置弹窗、凭据槽位、审批和单工具启停已由现有应用提供，沿用各自入口和 owner。RFEM 版本检测、SDK 安装、连接诊断是签名插件的专用步骤。首次安装、RFEM 升级后的用户重装，以及用户主动选插件版本均已确定。

**首版连接范围已确认。** 仅连接同一台 Windows 机器上的 RFEM。保留现有 Connector 的本机连接边界，支持 RFEM 自定义本机 gRPC 端口。安装时按本机最新已安装的 RFEM 自动匹配 SDK。远程 RFEM、远端版本发现和 TLS 证书配置均在首版范围之外。 [现版 RFEM 配置](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/5558d30/plugins/dlubal-rfem/connector/dlubal_rfem_mcp/rfem/config.py) · [官方 MCP 配置](https://apidocs.dlubal.com/installation_mcp.html#configuration)

实现验收首先核对三个已知差距。它们服务于已定的官方工具复刻和签名安装目标：

- **下载物与签名环境**。现版构建把固定 SDK 与 runtime 打包。用户已选安装期从 PyPI 获取，实施需验证版本解析依据、下载完整性、依赖清单、缓存重用和签名入口如何加载已准备环境。以官方发布元数据和验收证据确定补丁，按两者核对真实 RFEM。
- **工具合同和长调用**。用官方 `tools/list` 和实际调用结果对照 FastMCP 2.x 上游与本包运行时。验证 RFEM 工具调用采用已确定的 120 秒等待值，并核对连接关闭和 Thread 会话回收与官方后台执行的衔接，确认后台工程仍可按原 ID 查询。验证取消、断线、回收与安装替换时不自动重放工程写入。
- **一次性复刻验收**。按第 7 节核对 RFEM 工具及共享依赖是否纳入自有包，使用运行时目录与调用结果证明本次与 1.0.28 的合同、默认值和行为一致。后续版本由 OpenDesign 独立演进。

本轮仅完善 Spec。当前证据涵盖官方发布、静态源码、现有插件契约和本机 RFEM 安装版本。新版实现、构建和原生验收均待后续执行。
