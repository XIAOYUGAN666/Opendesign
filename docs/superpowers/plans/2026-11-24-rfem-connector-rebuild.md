# RFEM Connector 重构实施计划

> 状态为已完成。Dlubal RFEM 0.2.1 已正式发布，本轮验收范围按末尾结论收尾。

> 执行阶段使用 Superpowers `executing-plans`、`test-driven-development` 和 `verification-before-completion`。在当前 Codex 会话内逐任务执行，使用当前本地分支。进度用下方复选框记录。

**目标**：在现有 `dlubal-rfem` 插件中重构自有 Connector，将 Dlubal MCP 1.0.28 的 8 个 RFEM 工具及关联源码一次性导入自有 Connector，用签名候选包和真实 RFEM 验收。

**架构**：插件仓库维护 RFEM 探测、SDK 准备和发布制品。Connector 统一为 `dlubal_mcp/` 一个 Python 包，保留官方目录并在同目录加入 OpenDesign 的安装和 stdio 启动模块。Agent Server 启动签名 stdio 进程，提供 MCP 客户端、调用审批和管理接口。Desktop 复用统一插件页，Tauri 复用 Windows 凭据入口和现有原生验收链。

**技术栈**：Windows x64、CPython 3.12、本次基线使用的 FastMCP 2.x、MCP SDK、Dlubal gRPC SDK、SQLite、OpenDesign Agent Server、Tauri MCP、Desktop Agent。

**Spec**：[Dlubal 官方 MCP 接入 OpenDesign 插件包](../specs/2026-11-23-dlubal-official-mcp-integration-design.md)

## 执行约束

- 主仓库使用 `D:/AI/Opendesign` 的 `005-desktop-agent-product`，跟踪 `origin/005-desktop-agent-product`。插件仓库使用 `D:/AI/opendesign-plugins` 的 `main`，跟踪 `origin/main`。每次开始前重读分支、工作区状态、暂存区和远端差异。执行、复核和测试均在同一会话由当前代理完成。
- 每项任务独立通过验证后，只暂存该任务的预期文件，检查暂存 diff，提交并普通推送到该仓库的当前跟踪分支。用 `git ls-remote --heads origin refs/heads/<当前分支>` 核对远端提交。远端领先时先检查并协调实际差异，避免把其他人的提交或工作区改动带入本任务。
- 保留用户已有改动。计划写作时主仓库有无关未提交改动，插件仓库有 Rhino 的未提交改动。清单由开始时的 `git status --porcelain=v1 --untracked-files=all` 和任务资源记录确定。结尾清除本次确知拥有的临时内容，保留最终源代码、测试、计划、Spec、必要验收文档和 Git 历史。
- 仅支持同一台 Windows 机器上的 RFEM。一个 MCP Connector 环境和一组本机回环地址、端口。用户在统一设置弹窗直接看到地址、端口和 Dlubal API Key。脚本工具沿用「连接器 → 写入工具」的启停与审批。
- 本次 RFEM 插件包暂不提供随包 Skill 或技能流程。签名归档、市场描述与插件详情按这一范围验收。
- RFEM 未安装时提示先安装。RFEM 已安装但未启动时，按本机版本号最高的已安装 RFEM 准备 SDK。安装时从 PyPI 下载匹配的 `dlubal.api`、校验并缓存。端口或地址修改只影响连接诊断。RFEM 软件升级后由用户卸载并重装。插件发新版由用户选择「更新到最新版本」或「安装其他版本」。
- RFEM 工具调用采用 **120 秒**，握手使用既有独立预算。保留官方工具名、描述、参数与默认值、输入和输出 schema、注解、结构化结果、错误状态及工程语义。按 Spec 模块清单直接导入官方 RFEM 工具链实现，保留原目录和函数逻辑。源码和行为差异仅在本次迁入时对照，后续由本仓库独立维护。需要改变已确认的本次工具行为时，先记录并交用户确认。发布 Git 提交与发布 Stable 制品分别遵循各自流程。

## 文件和验证入口

| 责任 | 文件 |
| --- | --- |
| Agent stdio、配置注入、错误与会话 | `apps/backend/agent-server/app/agent/plugin_runtime/mcp/{transport,discovery,installed,session_pool}.py`、`admission/tools.py`、`install/{setup,operations}.py`、`configuration/package_settings.py` |
| Agent 回归 | `apps/backend/agent-server/tests/integration/test_plugin_runtime_discovery.py`、`test_local_plugin_runtime.py` |
| RFEM 插件声明、运行环境和工具 | 插件仓库 `plugins/dlubal-rfem/{plugin.json,mcp.json}` 与 `connector/dlubal_mcp/{__main__.py,setup.py,plugin_stdio.py,core/,rfem/}` |
| RFEM 包构建和测试 | 插件仓库 `plugins/dlubal-rfem/connector/{pyproject.toml,uv.lock,packaging/,scripts/,tests/}`；公共 `scripts/build_artifact.py` 和 `scripts/verify_artifact.py` |
| 用户流程和验收记录 | 主仓库 `apps/desktop/src/components/plugins/plugins/{plugin-configuration-panel,plugin-server-settings,plugin-operation-progress}.tsx` 用于核对复用点；`apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md` 记录原生结果 |

### 重点反例

- 静态复核发现官方 RFEM/共享源码 30 项中，现有对应位置缺 6 项、20 项 AST 有差异。现有 stdio 少注册一个 `health_check`。核对依赖闭包，真 stdio 验证注册和执行合同。任务 3。
- 同时安装 RFEM 6.14 和 6.16，只有 6.16 是安装目标。无 RFEM 和有 RFEM 未启动须得到不同结果。任务 4。
- PyPI 候选缺失、摘要错误、依赖安装被取消或被替换时，现有安装不会被部分更新。任务 4 和 5。
- 官方工具未声明只读时，仍走现有风险与审批逻辑。官方工具参数、默认值和错误结构从实时 MCP 响应核对。任务 3。
- 验证 120 秒等待、原执行 ID 查询和一次派发。长调用在边界处的实测结果与验收处置见本计划末尾。任务 1 和 3。
- 保存新端口、连接失败、RFEM 软件更新、收到市场新版都不隐式改装 SDK；旧 Key 和现有其他插件配置不被测试覆盖。任务 2、4 和 6。

## 任务 1：Agent RFEM 等待预算与执行回执

**仓库**：OpenDesign。**限界**：MCP 客户端和原有调用错误映射。

- [x] 在 `tests/integration/test_plugin_runtime_discovery.py` 增加已验证 RFEM stdio 连接的回归。断言 RFEM 调用得到 120 秒预算，普通 stdio 与远程 HTTPS 保持现有默认，初始化仍使用原 15 秒预算。复用已有真实 stdio fixture，另加有界延迟和 `running`、`unknown`、`busy` 的结构化结果，用可控计时跑快速回归。断言 RFEM 原有 `execution_id` 和 `active_execution_id` 可用于状态查询，超时后的工具派发计数仍为 1。
- [x] 运行 `uv run --frozen python -m pytest -q tests/integration/test_plugin_runtime_discovery.py`，确认基线在 RFEM 预算或回执断言上失败。
- [x] 检查锁定版本的官方 MCP SDK `ClientSession` 和 `call_tool` 超时入口。在已安装签名包的绑定解析中选择 RFEM 预算，经当前 transport/discovery 路径传入 SDK。保持用户确认的 Agent 120 秒等待值、官方执行器 120 秒默认和官方其他 RPC deadline。以真 stdio 测试边界回执。若实测客户端在官方回执前先超时，记录实际时序与影响，避免调整官方常量或擅自加入不同的客户端等待值。在现有 Agent 结果投影保留原生 `isError`、状态及可核验的 UUID，覆盖 `get_rfem_execution` 返回未终结状态以及 `busy` 的 `active_execution_id`。未取得执行 ID 时保持现有未知结果处理。保留原生 `execution_id` 可选输入及审批参数绑定。
- [x] 重跑 focused 测试、适用 Agent 作用域门禁及完整套件 `uv run --frozen python -m pytest -q`。更新 Agent 现有架构文档的超时与状态说明，运行主仓库文档检查与 `git diff --check`。
- [x] 检查暂存 diff，提交并推送到 `origin/005-desktop-agent-product`，核对远端 SHA。

## 任务 2：复用通用设置，将普通配置交给 Connector

**仓库**：OpenDesign。**接口**：现有普通配置 schema、配置 PATCH、签名 setup、stdio 子进程。

- [x] 在 `tests/integration/test_local_plugin_runtime.py` 增加配置贯通回归。构造已签名的普通地址与端口字段和一个凭据槽位，保存端口 `9100`，核对 `diagnose` 与后续 stdio 连接取得同一普通配置。断言未声明字段和凭据排除在普通配置投影之外；保存普通配置沿用现有会话失效逻辑，旧连接停止接受新的写入。
- [x] 运行 `uv run --frozen python -m pytest -q tests/integration/test_local_plugin_runtime.py`，确认缺少普通设置传递时失败。
- [x] 用 `PackageSettings.schema()/ordinary_schema()/read()` 读取 Agent 拥有的配置。复用现有经过校验的签名子进程入口，把同一份普通配置快照交给 `diagnose` 和 stdio。采用受控的内部 `PLUGIN_CONFIGURATION` JSON 投影时，将其列为宿主保留变量，与 `PLUGIN_DATA` 采用同样的归属校验。密钥保留现有签名槽位和 setup 凭据管道。避免由 Connector 读取 Agent 私有配置文件。桌面继续使用现有字段渲染和连接器工具控件。
- [x] 重跑 focused 和 Agent 完整套件。若确需变更导出的 owner contract，从权威类型重新生成并核对漂移，并在相关插件侧重新导入字节。更新现有插件交付文档并运行主仓库文档检查。
- [x] 检查暂存 diff，提交并推送到 `origin/005-desktop-agent-product`，核对远端 SHA。

## 任务 3：一次性导入官方 RFEM 工具及完整调用链

**仓库**：独立插件仓库。**边界**：使用 `connector/dlubal_mcp/` 一个 Python 包。在官方目录布局下融合 RFEM 工具与共享依赖，OpenDesign 安装和启动逻辑作为同目录新增的 `setup.py`、`plugin_stdio.py`。文件级范围以 Spec 第 7 节为准。

- [x] 准备已核对的官方 1.0.28 源码包作本次导入材料。在 `ORIGIN.md` 记录版本、来源和拟导入模块，依 Spec 的模块清单覆盖工具入口、RFEM 及共享依赖。
- [x] 先以原始发布包的 stdio 和同一个匹配 SDK 获取真实目录和调用对照。验明现有 stdio 的 7 个注册与官方 8 个注册差异。覆盖 `health_check`、`get_rfem_application_info`、`inspect_rfem_api`、`write_rfem_model`、`calculate_rfem_model`、`read_rfem_results`、`run_rfem_script`、`get_rfem_execution` 的描述、参数、默认值、输入输出 schema、注解和原生 `isError`/结构化结果。
- [x] 在 `test_official_stdio.py`、`test_model_operations.py`、`test_rfem_results.py`、`test_introspection.py` 和 `test_rfem_execution.py` 回归本次导入的官方工具行为。保留官方执行等待 120 秒、应用信息 RPC 20 秒、结果读取 RPC 120 秒，以及 SDK 重试、端口探测、执行记录恢复和输出限制的原值。具体断言由相应官方模块常量和调用样本校对。覆盖显式模型 GUID、分页、5 类结果、截面回读、同 UUID 同输入一次派发、同 UUID 改输入拒绝、后台状态、部分写入和跨进程竞争。
- [x] 将上游工具、注册和共享模块的实际实现一次性导入本地 `dlubal_mcp/`，复用完整函数体和原调用链。本步骤使用既有官方实现，避免按描述、Schema 或测试另外重写一套 RFEM 逻辑。单次审阅导入后的源码差异，只保留与 OpenDesign 接入直接相关且有记录的改动。
- [x] 在同包新增的 `dlubal_mcp/plugin_stdio.py` 中调用官方 `core.server.build_stdio_mcp` 路径，选择 RFEM 产品，保留官方共用注册、冷启动预热和 stderr 日志入口。用官方发布依赖范围锁住独立运行环境，特别是 `fastmcp>=2.13.0.2,<3`。现有 Agent MCP 客户端通过标准协议对接；源码落在包内，无需额外安装 `dlubal-mcp`。更新签名 `plugin.json`、`mcp.json` 和源码测试的模块引用，分别使用 `dlubal_mcp.setup` 和 `dlubal_mcp.plugin_stdio`。验证候选的打包配置只包含统一包；核对旧入口无调用方后移除新版源码里的旧 `dlubal_rfem_mcp/` 目录。已发布旧版仍使用自身归档。
- [x] 通过自有适配传入官方凭据和执行库设置。RFEMSession 官方路径会把 Key 名和值传给 SDK，验收应证明使用官方值形式路径时不写 `config.ini`，缺 Key 时不绕过 OpenDesign 凭据槽位。保留原生结果与官方工具注册，审批、签名和敏感诊断映射放在 OpenDesign 自有边界。对旧库执行兼容与恢复验收，只在自有安装步骤处理必要迁移。
- [x] 对照 Spec 的模块清单确认 RFEM 调用链完整，重新抓取实际 stdio 工具目录和实测结果，用同一注册生成签名预览。运行 Connector 完整 pytest、Ruff、mypy 和插件仓库根 `python -B -m unittest discover -s tests -v`，核对实际发布候选的合同与一次性参考基线一致。按已验证的上游行为更新来源文档。
- [x] 核对暂存文件和验证输出后，提交并推送到 `origin/main`，核对远端 SHA。

## 任务 4：RFEM 插件准备、单环境与本机连接

**仓库**：独立插件仓库。**入口**：统一包中 `dlubal_mcp/setup.py` 的 `prepare`、`diagnose`，以及 `dlubal_mcp/plugin_stdio.py` 的 stdio 启动；消费任务 2 的普通配置投影。

- [x] 扩展 `test_setup.py`、`test_sdk_credential_boundary.py`、`test_official_stdio.py` 和 `test_packaging_contract.py`。断言未安装 RFEM 提示先安装；只安装但未运行仍可准备 SDK；6.14 和 6.16 并存时按数字版本选最高；本机示例 6.16.0005.287 匹配 SDK 2.16.5。锁定缓存命中、校验不符、PyPI 缺失、联网失败、旧包更新取消／恢复、回环端口改变不重选 SDK、缺 Key 可发现工具、值形式凭据无额外落盘。
- [x] 运行以上定向模块，验证新行为。历史白名单与固定端口通过旧代码审阅确认；0.2.1 Windows 路径缺陷另有修前失败、修后通过的回归结果。
- [x] 用现有安装发现和可执行文件版本读取逻辑替代固定构建表。用官方 PyPI 的兼容证据解析目标构建对应的 wheel，校验版本、文件摘要及运行依赖，缓存轮包并按签名 setup 原有操作边界准备唯一环境。轮包与临时 staging 分开，已有可用环境保留至候选依赖完整验证并提交，操作失败复用现有取消及恢复路径。签名包内的固定启动入口验证准备结果及受控环境后启动 stdio；下载失败显示规范安装错误。更新原构建器中固定 SDK 和构建白名单的假设，来源和安装后的实际版本分别记录。
- [x] 由插件的现有配置 schema 声明三个字段。地址在 Connector 与配置边界均校验为本机回环，端口范围 `1..65535`，默认 `9000`；Key 复用 `dlubal-api-key` 槽位。相同的值用于 `diagnose` 和 stdio，经官方配置键传给一次性导入的 RFEM 模块，改变地址和端口只改变诊断目标。保存设置、RFEM 升级、工具和诊断失败均沿用现有错误流程；需要换当前安装绑定时由用户卸载并重装。
- [x] 重跑 Connector focused、完整 pytest、Ruff、mypy 及 `uv lock --check`。验证独立测试环境保留官方 SDK 测试所需固定版本，发行环境按准备结果获得 SDK。版本化派生清单由真实 owner 生成，并证明签名包内声明、可执行入口、实际 SDK 版本和依赖清单一致。若涉及公开安装契约，按负责端先完成兼容改动和验证，再导入插件副本。
- [x] 运行插件仓库根完整 unittest，检查暂存 diff，提交并推送到 `origin/main`，核对远端 SHA。

补验：使用受控 PyPI 响应验证 404、503 和联网失败均未创建 SDK 环境，且检测到新版 RFEM 时已准备的环境未被替换。Connector 全量 219 通过、1 跳过。Agent 安装取消、替换和恢复 focused 测试 4 项通过。这轮补验未涉及原生版本切换。源码仓库测试提交为 `5488c64`。

## 任务 5：候选版本、签名包与统一页面验收前置

**仓库**：独立插件仓库。**范围**：源码版本与签名候选。候选构建目录用本次唯一临时路径。

- [x] 移除 RFEM 插件自身的 `skills/rfem-workflow/`，同步更新 `plugin.json`、README 和 Connector 打包输入，调整只针对 RFEM 随包 Skill 的断言。沿用通用插件构建器与其他插件的 Skill 能力。检查生成的归档清单无 RFEM 随包 Skill。
- [x] 对照当前发行身份，`plugin.json` 以 Spec 候选 `0.2.0` 为版本源，更新并核对 Python distribution 和现有派生清单。发布序号由已有发行工具和当前授权记录决定。用 `python -B scripts/build_artifact.py plugins/dlubal-rfem --generate-release-input --release-sequence <发行序号>` 重建声明。
- [x] 用 `python -B scripts/build_artifact.py plugins/dlubal-rfem --release-sequence <发行序号> --output <临时制品目录> --cache <临时缓存目录>` 构建。用仓库现有 `scripts/verify_artifact.py` 按 README 验证候选及其 receipt/schema bundle。按现有候选签名流程取得可用于测试的隔离签名包，并校验签名、清单和 stdio 入口。确认包内 RFEM 模块和其运行依赖齐全，安装后入口实际加载本包 Connector；包不依赖开发 checkout、临时路径和本机用户文件。
- [x] 使用现有统一插件页，验证三字段 schema 自动呈现、Key 掩码、RFEM 包无随包 Skill、脚本只在工具区出现、用户手动版本选择以及操作区的安装准备状态。检查新包安装取消和旧包恢复路径。针对实际涉及文件运行适用的前端门禁，保留浏览器 fixture 和 Windows 原生证据的区别。
- [x] 运行插件仓库根 unittest 和受影响 Connector 完整测试。检查暂存 diff，只提交最终源码、生成发行输入与必要测试，并推送到 `origin/main`。候选二进制留在任务临时区，Stable 发布按原发行审批执行。

## 任务 6：真实 Tauri 与 RFEM 全链路验收

**仓库**：OpenDesign。**验收记录**：`apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md` 和现有验证文档。

- [x] 在任务拥有的临时数据目录和一次性工程模型中安装签名候选。复用已授权的测试凭据或现有凭据输入流程。从 Tauri MCP 观察真实 Windows WebView 的签名安装、三字段设置、已保存状态、启用、连接、`/mcp` 与审批。由 Desktop Agent 核对 RFEM 的版本、实际 API 端口、活动模型及工程状态。
- [x] 通过普通聊天逐一调用 `health_check`、`get_rfem_application_info`、`inspect_rfem_api`、`write_rfem_model`、`calculate_rfem_model`、`read_rfem_results`、`run_rfem_script`、`get_rfem_execution`。在一次性模型中验证已审批的写入、计算、脚本回读、按原 ID 查询及节点位移。由 Desktop Agent 确认活动模型，独立查询确认无保存关闭后的模型清单。
- [x] 通过原生审批复验拒绝与允许、安装失败恢复及替换取消。用真实 stdio 配合受控服务复验 120 秒和原 ID 查询，用受控测试验证安装环境保留及维护竞争。真实 RFEM 断线、运行中维护、软件升级及实际回退未做原生故障注入，具体边界见验收清单。
- [x] 将验收结果更新到现有清单、状态与测试文档，执行文档门禁。检查暂存 diff，提交并推送到 `origin/005-desktop-agent-product`，核对远端 SHA。按末尾确认的范围记录原生验收证据和覆盖边界。

## 候选执行记录

- 主仓库提交 `10c2d69d`、`b39c007a`、`cf2ce45d` 已推送。插件仓库提交 `d697b88`、`dd58f15`、`a0449f2` 已推送。
- 30 个官方文件和八项实际目录一致。相同 120 秒预算在真 stdio 测得客户端可能先超时。使用调用方原 ID 查询，计数仍为一次。Windows 已实测本机 6.16.0005.287 的 SDK 2.16.5 下载和准备，包括 RFEM 退出后重试。
- 插件仓库根测试在移除测试进程的注入式 Git 配置计数后 120 项通过。Connector 全量 215 通过、1 跳过。Agent Server 全量 1277 通过、67 跳过。
- 用户授权正式市场发布。0.2.0 的实际市场安装发现 Windows 长路径解包失败，通过界面退出后恢复未安装状态。0.2.1 补丁 `d09cbf7` 仅修改自有 SDK 准备层。市场序号 15 的提交 `d4ba7aa` 已推送，远端 CI 通过。
- Tauri 从正式市场安装、启用并诊断 0.2.1。从普通聊天实际通过八项工具，拒绝的写入未进入执行库，一次性模型计算和结果读回成功。手动选择 0.2.0 后暂停并退出，0.2.1 继续启用。尚未在真实 RFEM 运行中做断线、软件升级或 Active/unknown 时的维护竞争；受控覆盖及实机边界见 [验收清单](../../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md)。

## 验收结论

用户于 2026-11-24 确认结束本轮验收。120 秒边界回执、长任务中断与恢复、版本变更全流程、其余工具细分场景均退出本轮验收范围。正式市场签名安装、八项真实工具调用及审批的结论以实机记录为准。证据范围和具体处置见 [Spec 第 8 节](../specs/2026-11-23-dlubal-official-mcp-integration-design.md#8-复核结论与实现验收)。

## 收尾

- [x] 自审每项任务的通过证据、两仓库已推送的 SHA、公开制品审批状态和原生测试限制。凡改代码的任务按 OpenDesign 仓库规则运行 `graphify update .` 并保留已有忽略策略，独立插件仓库按其实际规则执行。
- [x] 关闭本次启动且能确认归属的预览、测试服务和辅助进程。在 Windows 上先解析绝对路径并确认归属，再清理任务临时包、目录、一次性测试数据、临时脚本与无用构建缓存。主仓库和插件仓库保留最终源码版本及必要证据，保留执行 journal 中仍有生命周期用途的数据。
- [x] 对照开始时的工作区快照核对两仓库 `git status --short --branch`。确认没有本次新增的临时文件或未提交代码，已有其他工作保持原状态。
