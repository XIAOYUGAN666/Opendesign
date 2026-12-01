# Dlubal RFEM native plugin acceptance

## 2026-11-26 RFEM 0.2.4 审批分类复验

- 三项真实查询补齐 MCP 只读标记。定向 stdio 断言在 0.2.3 失败，修复后通过。归档 `tools/list` 保持原八项工具，五项只读，三项写入权限下询问。`run_rfem_script` 保留原审批。角色说明要求主线程等待已委派任务完成，交付以子线程实际回执为准。RFEM Connector 224 项通过、1 项跳过，Ruff 通过。 [修复源码](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/c58b7e5e1a88a88a00b2860a72bcbed1c21450d7)
- 发行序号 12，市场序号 18。归档 170,124,738 字节，SHA-256 为 `fbe8402c7a272244e97c117a5bc1776383437818aba80681f0ed345e3704f2b5`。生产验包与签名审阅通过。GitHub 大文件连接有重试，公开 Range 分段重新下载后完整拼接并校验同一长度和摘要。OpenDesign 生产市场读取验证了提交中的 Agent 快照、签名视图和 RFEM 版本，其他包保持原字节。 [正式 Release](https://github.com/XIAOYUGAN666/opendesign-plugins/releases/tag/plugin-dlubal-rfem-v0.2.4) · [市场提交](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/1deb4f419e9de24334cc5ce81199080c5a14ac14) · [候选签名](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/45818147062) · [市场审阅](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/45818540285)
- 本机通过「刷新市场」和「更新最新版本」从 0.2.3 更新到 0.2.4。下载中断后使用原操作的「继续」，完成校验和准备。插件保持启用，UI 显示五项只读、三项写入工具和 `rfem-analyst`。最终复核地址 `127.0.0.1:9000`、Key 已配置且输入框为空，设置区无内嵌连接验证提示。 [正式市场 CI](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/45820746865)
- 原生 Tauri 使用 `gpt-6-luna · medium` 点名及委派，核对八项实际子线程调用。`health_check`、`get_rfem_application_info`、`inspect_rfem_api`、`get_rfem_execution` 和 `read_rfem_results` 在「写入询问」下无需审批。新模型写入获批后 `succeeded`，随后的子线程运行显示通用失败，原执行日志确认写入完成。以同一模型 GUID `a0e071be-3aba-484b-8244-4d25d0660510` 续验脚本和计算，无重放写入；两项各获批一次。支座 1 指向节点 1、工况 LC1 已求解，`read_rfem_results` 返回节点 2 的 `u_z = -1.9811999663943425e-05 m`。
- 写入、脚本和计算的执行 ID 分别为 `d4eb8a09-9d13-419b-ad05-5f13591d0368`、`0ab67243-be7e-406c-bf6f-e729dc588b87`、`6ae8471c-e41a-4af3-bd2c-2cb4017f8abc`。拒绝的写入 `68463624-268d-4d66-82f2-2e747b479fb7` 在审批前后均没有进入执行记录，RFEM 无该测试模型。无保存关闭获批测试梁，独立复核 RFEM 模型列表为空。删除本轮测试对话并恢复原「自动」审批。保留实际安装、凭据和工程执行审计。

## 2026-11-26 RFEM 0.2.3 源码验收

- Dlubal MCP 1.0.28 对新模型输入逐项调用 `create_object`，并将执行查询中的 `failed` 作为 MCP 工具错误。RFEM 6.16.0005 新模型实测预置节点支座 1–5、荷载工况 1 和静力分析设置 1–3。连接器现用 SDK 更新新建模型中同类型、同编号的预置对象，子智能体沿用原八项工具及现有审批。 [Dlubal MCP 1.0.28 源码](https://pypi.org/project/dlubal-mcp/1.0.28/#files)
- 使用现有 Windows 凭据、官方 SDK 2.16.5 和连接器源码复验。原执行 `897a9afa-08be-465a-b0d5-658c16166891` 查询成功并返回 `failed` 和模型 GUID。SDK 对 `GL24h_Truss_7200` 的实机只读检查确认有 4 个节点、5 根杆件、5 项未分配节点的支座定义，尚无计算结果。
- `python -B scripts/build_artifact.py plugins/dlubal-rfem --release-sequence 11` 生成并独立验证候选。使用归档内运行时与实际 RFEM 逐项运行八个工具。`write_rfem_model` 写入一次性悬臂梁，`run_rfem_script` 回读支座 1 指向节点 1，`calculate_rfem_model` 确认求解，`read_rfem_results` 返回 LC1 节点 2 的 `u_z = -1.9811999663943425e-05 m`。测试模型无保存关闭，RFEM 模型清单与测试前一致。这是连接器实机证据。
- 插件仓库根测试 120 项通过。RFEM Connector 224 项通过、1 项跳过，Ruff 通过。额外执行全包 mypy 在当前提交与 0.2.2 基线均报同样 16 项问题。Agent Server 插件运行时及子智能体定向 45 项通过，Desktop 配置和目录定向 11 项通过。 [RFEM 修改源码](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/88ab8e6085548f25ab5a25f8b12df1c0be503bd9)
- `release-plugin.yml` 的 `sign-draft` 和 `sign-market-update` 成功。正式 ZIP SHA-256 为 `ef386b7e19693ffaf2795efc6e54928eb25e66af39f7a7d933405e6a6b5ed230`，归档 170,124,638 字节。生产公钥验包、匿名重新下载和签名回执逐字节核对通过。正式市场序号 17 的 Agent 快照、签名视图和公开归档同一提交复核，Rhino 和 Dlubal Rhino 回执与视图保持一致。 [正式 Release](https://github.com/XIAOYUGAN666/opendesign-plugins/releases/tag/plugin-dlubal-rfem-v0.2.3) · [市场提交](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/5c8fb04b123c27bf60d0bc029b7b98e17c90892b) · [候选签名](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/45812278401) · [市场审阅](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/45812504222)
- 原生 Windows Tauri 从市场更新到 0.2.3，保留 `127.0.0.1:9000`、已配置凭据和启用状态。真实 `gpt-6-luna · medium` 点名和委派均建立 `rfem-analyst` 子线程，八个工具都有成功回执。原失败状态读取成功，受控脚本确认支座 1 实际分配给节点 1。测试梁写入 `a3c4afbe-5678-4401-a4c5-36d5b6cf6c7f`、脚本 `1ef44eb4-9613-4f67-9bcf-7199668db33a`、计算 `751ffeb5-457b-4727-baea-6a80d617b76d` 均在连接器执行记录显示 `succeeded` 并绑定同一模型。结果是 LC1 节点 2 的 `u_z = -1.9811999663943425e-05 m`。随后独立用 SDK 无保存关闭测试梁并读取空模型列表。
- 「写入询问」首次验收暴露 `health_check`、`inspect_rfem_api` 和 `read_rfem_results` 缺少只读标记，产生额外审批。主线程在等待期间一度重复查询，另一次在子线程完成前报告等待中。后续候选保持现有八工具，补齐三项声明并在角色说明中明确委派的调用与等待责任。

## 2026-11-26 RFEM 0.2.2 与 rfem-analyst 正式市场验收

- 候选源码提交为 `7556a14b4575d9ab62df24d550d06a6c3367552d`，RFEM 发行序号为 10。独立发行验包启动归档内的本机 stdio Server 并确认八项工具。OpenDesign 按候选 ZIP 的文件清单读取 `rfem-analyst`，核对 `model: inherit`、八项 `rfem` 工具和文件摘要。 [候选源码](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/7556a14b4575d9ab62df24d550d06a6c3367552d)
- RFEM Connector 全量 221 项通过、1 项跳过，Ruff 和 mypy 通过。Agent Server 子智能体合同与异步任务定向 17 项通过。本机插件仓库根测试运行 120 项，Windows 测试进程恢复环境时丢失空的 Git 配置值，导致 4 项错误、2 项失败。独立重跑受影响的合同与签名模块共 15 项通过。远端根测试和 RFEM Connector 检查通过。Rhino 首轮 CI 有一项子进程正常退出断言失败，本机定向复测及远端重跑均通过。 [远端检查](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/45666949436)
- 用户批准后，正式发布 `0.2.2`，匿名下载复核 ZIP 和签名回执。归档 SHA-256 为 `47dd41d7e99cda71de95be4ef3aafcbea5e00c8803fb7b2d56f0c82a9df56f66`。OpenDesign 生产信任配置验证了市场序号 16 的两个签名快照和视图文件，其余包的发布回执及视图字节保持一致。 [正式 Release](https://github.com/XIAOYUGAN666/opendesign-plugins/releases/tag/plugin-dlubal-rfem-v0.2.2) · [市场提交](https://github.com/XIAOYUGAN666/opendesign-plugins/commit/3c1976d29f0840d7b8a1fde9eef0617fdea6074f)
- 本机 Tauri 从正式市场更新 `0.2.1` 至 `0.2.2`，保留 `127.0.0.1:9000` 和已配置凭据。插件详情及 `@` 列表显示 `rfem-analyst`。点名和普通委派均启动了真实 `gpt-6-luna · medium` 子线程，但子线程报告工具不可见。主会话的健康检查和 Node 声明读取成功。RFEM `6.16.0005` 已监听端口 9000，应用信息调用返回 `UNAUTHENTICATED`。本次未创建或修改任何模型。
- 本机 Agent Server 已有进程以 `--no-reload` 启动。子线程冷启动修复已在源码加入对所属连接器的有界等待，保留冻结工具清单，相关定向测试 33 项通过，Agent Server 全量 1312 项通过、67 项跳过。原生复测需要加载修复后的 Agent Server，工程验收还需 RFEM 接受现有许可对应的 API Key。测试对话已通过原生界面删除，发布临时文件已从工作目录移入回收站。
- 使用 Windows 中已保存的最新凭据和已安装的官方 SDK 做独立只读对照。RFEM 可达时，服务返回 `UNAUTHENTICATED`，原始原因是当前公司的 Free 计划在 11 月已使用 588 次请求，超过 500 次额度。`0.2.2` 将 SDK 包装后的拒绝显示为通用连接失败。连接器源码已区分额度耗尽、访问受限和一般认证拒绝，修复尚未进入签名版本。桌面设置诊断改为当前弹窗的短时通知，关闭后不会保留在插件详情页。

## 2026-11-24 RFEM 0.2.1 正式市场与实机验收

使用用户授权的临时 RFEM API Key，通过 0.2.0 源码的标准本机 stdio 入口连接真正的 RFEM 6.16.0005.287 与 SDK 2.16.5。八项工具全部完成调用。类型化写入生成一次性模型，RFEM 确认计算成功，脚本按显式模型 GUID 回读截面、材料、构件、支座、荷载与工况。原执行 ID 查询返回成功，`read_rfem_results` 返回 LC901 的节点 2 位移 `u_z = -0.199835404753685 m`。一次性模型已无保存关闭并核对不在模型清单中。

正式市场 0.2.0 的原生安装完成了签名校验和下载，SDK 解包在 Windows 传统路径长度边界失败。通过界面退出后恢复到未安装状态。0.2.1 在自有 SDK 准备层使用 Windows 扩展路径，已用实际安装用嵌入 Python 在超过 260 字符的路径完成 SDK 安装并重新导入。

已正式发布 RFEM 0.2.1。生产签名覆盖与候选完全一致的匿名下载制品。市场序号 15，发布源提交 `d09cbf7`，正式市场提交 `d4ba7aa`，签名运行 `45330832227`，市场签名审阅 `45331194501`。同一远端提交的 Agent 生产市场读取返回 0.2.1，其他插件保留原签名版本。

- 从正式市场在隔离的原生 Tauri 安装并启用 0.2.1。统一设置显示本机地址、端口和写入式 Key。通过掩码字段保存临时凭据后，诊断显示 RFEM 6.16.0005、SDK 2.16.5 已连接。插件仓库同一远端提交的 CI `45331980517` 通过。
- DeepSeek 普通聊天的首次请求返回账户余额不足，切换现有 GPT-6 Luna 后完成普通聊天与八项工具验收。拒绝一次写入后，该请求的 UUID 未进入官方执行库。对另一个十对象悬臂梁模型，在审批卡允许一次后成功写入、计算和运行只读回读脚本。健康检查、应用信息、SDK 自省、原写入 ID 查询和类型化结果读取均成功。节点 2 的 LC901 位移为 `u_z = -0.199835404753685 m`，与独立 stdio 实测一致。
- Desktop Agent 核对 RFEM 原生窗口显示该一次性模型。无保存关闭通过，官方执行库的四条已派发记录均显示成功，独立认证查询确认 RFEM 模型列表为空。
- 在 0.2.1 已启用时，用「安装其他版本」手动选 0.2.0。下载到 1% 后暂停并退出，确认 0.2.1 仍启用。旧版安装失败后退出、以及已安装版本在取消替换后的保留均有原生证据。未实际切换到旧版运行。
- 测试结束后清除了这次写入的 Windows 临时凭据，正常退出本次启动的应用，移除了隔离数据库、测试数据和临时制品。
- 120 秒边界和原 ID 查询由真实 stdio 与受控服务证明。SDK 跨版本保留、安装失败和 Agent 维护竞争由受控测试覆盖。未在真实 RFEM 计算期间制造断线，也未实际升级 RFEM 或触发系统级中断。

2026-11-24 确认本轮验收收尾。120 秒边界回执、长任务中断与恢复、版本变更全流程和工具细分场景免于追加验证。上文与下方历史记录保留各次测试的原始覆盖范围。 [Spec 验收结论](https://github.com/XIAOYUGAN666/Opendesign/blob/0e52981b257d09407c97ff9e038227abf64cf095/docs/superpowers/specs/2026-11-23-dlubal-official-mcp-integration-design.md#8-复核结论与实现验收)

## 2026-11-24 RFEM 0.2.0 候选

- 官方 PyPI MCP 版本为 1.0.28。纳入的 30 个 Python 源文件与发布源逐字节一致。使用独立 stdio 子进程比较官方入口与 Connector，八项完整 `tools/list` 声明一致。
- Windows 候选的嵌入 Python 安装探测选择 RFEM 6.16.0005.287，实际从 PyPI 准备 SDK 2.16.5。本机也安装了 6.14.0013.249。Desktop Agent 观察到 RFEM 6.16.0005 原生窗口，系统报告本机 API 端口 9000 已监听。
- Agent 使用 120 秒客户端预算。用真 stdio 和可控服务端同时设为 120 秒，实测客户端在 120.0 秒收到超时。保留调用方已提供的有效 UUID，使用同一 ID 查询，派发计数为 1。该用例不执行 RFEM 工程操作。
- RFEM 退出后，在新的测试数据目录用同一份候选的嵌入解释器再次准备 SDK，实际下载并缓存 2.16.5。候选 ZIP SHA-256 为 `229e1ccbd9007ef25dc4f920a3469b8766d58783a652a5446b358282ed05e046`，归档内无随包 Skill。
- 用隔离测试签名验证同一候选，使用 Agent 安装暂存、文件校验和签名 setup 入口准备组件，再将结果载入隔离 Tauri 会话。Tauri MCP 观察到插件 0.2.0、默认地址和 9000、空白掩码 Key、手动版本动作，以及脚本仅在连接器写入工具区。已验证脚本单独关闭和重新启用。
- 隔离项目的真实会话通过管理接口 `/mcp` 返回 rfem 已就绪和全部八项工具。该项目的普通聊天运行失败，未取得模型派发证据。通过同一归档的实际 Agent stdio 会话验证健康检查、SDK 字段自省、执行状态 `not_found` 与应用信息的缺凭据错误。
- Windows Credential Manager 的 RFEM 插件 Key 槽位为空，正式发布签名候选没有出现在市场。实际 Service 认证、普通聊天逐项调用、审批拒绝和批准、真实模型写入与计算仍待验证。

## Agent Server 插件运行时原生验收（2026-11-14）

在真实 Windows Tauri WebView 打开「插件」，从官方市场安装 Dlubal RFEM 0.1.4。安装结果显示本机构建 6.14.0013.249 与 `dlubal.api` 2.14.13，组件完成准备。通过现有配置接口确认 Windows 中已有凭据，未更新该槽位。

在绑定了项目的聊天中，`/mcp` 显示 RFEM 就绪，Agent 发现 7 项工具。通过 `@Dlubal RFEM` 实际调用一次 `get_rfem_application_info`，工具返回 `softwareUnavailable`，未重试。这次通过了签名安装、读取凭据配置及 MCP 发现，Service 查询未通过。未调用其他 RFEM 工具、读取模型、写入或计算。

### 同日复验

本机 RFEM 6.14 监听 9000。固定正式包、端口和 Windows 已保存的凭据进行对照，去掉 Windows 用户目录环境会复现 `softwareUnavailable`，只恢复 `USERPROFILE` 即可读取应用版本。Dlubal SDK 在发出 Service 查询前会定位用户配置目录，MCP 初始化和工具发现不执行这一步。Tauri 为 Agent 保留该标准 Windows 环境字段后，用真实 Tauri 聊天的 GPT-6 Luna 调用 `get_rfem_application_info`，结构化结果为 `status: ok, version: 6.14.0013`。未更换凭据。

使用 GPT-6 Luna 另行复验工具审批。完全访问权限下，设置为每次询问的 Service 工具出现审批卡；WebView 重载后重新打开原聊天，审批恢复。点击「允许一次」仅派发一次 Service 查询，结果仍为 `status: ok, version: 6.14.0013`。测试完成后恢复工具审批偏好，Windows 中原有 Key 保持使用。

以下原生记录属于旧 Host。

## 普通开关耗时（2026-11-11）

在同一台 Windows 机器上，使用真实 debug Tauri WebView2、已安装的 RFEM 插件、实际 Agent 和 Host IPC。计时从 WebView 发出写请求到 IPC 返回；初始状态读、独立读回和冷启动不计入。每个方向记录一笔暖态样本：

| 开关                 |   修改前 |   修改后 |
| -------------------- | -------: | -------: |
| RFEM 插件关闭        | 27.46 秒 |  4.01 秒 |
| RFEM 插件开启        | 33.86 秒 | 11.30 秒 |
| `rfem-workflow` 关闭 | 33.12 秒 |  3.15 秒 |
| `rfem-workflow` 开启 | 31.19 秒 |  2.75 秒 |

修改后两笔插件请求都复用了 Agent 已确认的安装元数据。关闭的 Agent 快照请求约 41 毫秒，开启约 1.20 秒；开启的单次就绪检查约 0.89 秒，在后台执行，开关不返回完整插件详情。独立读取 Agent 技能状态，关闭时目标技能退出清单，恢复时返回 `enabled=true, synced=true`；宿主设置与该轮起点一致。工具预览在关闭后仍可读，不作为工具准入依据。未安装、更新或卸载包，未调用任何工程工具。本次不覆盖纯技能包开关的原生耗时或生产安装包。

## 统一目录 UI 原生复验（2026-11-03）

使用独立 app identifier/private data、UUID 临时 PostgreSQL 数据库、真实 API/Agent child 和当前生产静态导出；未接管用户的 Desktop。数据库连接仅从 API Server 本机 `.env` 在 helper 内存中派生，不打印凭据、不迁移业务库。下列结果不继承历史工程验收。

- [x] 官方签名 RFEM 0.1.3 完整安装：实际下载总量 171,802,422 bytes，观察 downloading → extracting → verifying → publishing → completed；Host 最终 succeeded，enabled=false。下载到 100% 后仍展示校验／发布，未提前报完成。制品含 11,506 个文件，本机解压、复制与复验耗时较长。
- [x] 下载取消：operation `8f85f940-7af3-4deb-bb26-84370ac920ee` 在下载 7,314 bytes 后确认 cancelled／operationCancelled；下载目录零文件，包仍未安装。完整安装后 downloads/staging 均零文件；发布阶段 canCancel=false。
- [x] 正常退出／重启：成功安装 operation `d4a2b511-29dd-461b-ab2a-5b8c9691dc86` 和取消记录被重读，0.1.3 仍安装且停用，没有重放取消操作。此项不证明任意硬杀、断电或清理失败。
- [x] Windows picker 取消及静态测试技能预览／显式信任、默认停用、启停和卸载；见[技能原生验收](skill-catalog-tauri-checklist.md)。来源文件保留，未选择用户文件。
- [x] WebView 官方 setZoom 的 100%／125%／150% 下 viewport 分别为 1280×840、1024×672、853×560，均无横向溢出；设置 Dialog 实测宽 560px、z=50。菜单更新／重新连接／设置／分割线／卸载次序正确。完整 sticky／焦点／Toast 最终几何由浏览器 25 项回归覆盖；不将 WebView zoom 称为 Windows 全局 DPI。
- [ ] 本轮未写入或删除 Credential Manager Key：读取 presence 为 configured=false、revision=0；未配置时空保存不可提交。slot 由 source/package/field 定位，不按测试 app identifier 隔离，因此没有为了覆盖配置分支写入假 Key。已配置留空保留由 Jest／browser 证明，不计为本轮原生通过。
- [ ] 当前市场目标与安装版本相同，未执行原生旧版→新版更新取消；旧包摘要、启用偏好保留及发布竞争由 Rust owner tests 覆盖。
- [ ] 本轮未进行 RFEM/Rhino 工程连接或工具执行。重新连接入口已触发加载提示；缺少 Key，不把该反馈计为连接成功，也没有新的 lastVerifiedAt 或模型／计算结果。

完整回归及无关失败见[统一目录测试](../../../../docs/development/testing.md#插件与技能统一目录)。production 安装包、全局系统 DPI 和任意硬杀持久性仍需独立验收。

Current unified-plugin acceptance: pending (2026-10-18).

## Unified connector source check — 2026-10-29

- Tauri MCP started the current OpenDesign source build. The local RFEM process was present, but the installed RFEM 0.1.1 artifact does not support startup protocol v3. Clicking “重新连接” reached the Host and returned “当前插件不支持此操作”; this is a confirmed protocol-version rejection, not a connection success.
- No RFEM Service RPC was sent during this check. The account quota and RFEM model were not inspected or changed.
- The unified source adapter uses only `Service.get_application_info` and `Service.close_connection`, but the signed Stable artifact has not been rebuilt and installed from this source. Live RFEM connection acceptance remains pending.

## Unified-plugin candidate — T32

Native31 increment (2026-10-18): after a normal OpenDesign shutdown and restart, the original 132 messages and checkpoint `1f1cb051-a173-6d45-8279-5953fefbb71e` were preserved. One explicit verification of the retained slot completed as Connected. A later single Save and Verify intent replaced the Key through the existing password form: slot revision 2 → 3, Provider generation 4 → 5, ordinary/resource revisions both unchanged at 1. The Host completed its own transport preparation before returning the secret-save revision; strict frontend readback accepted it and one bounded SDK authentication returned Connected. The original maintenance settlement completed before the dialog showed success and re-enabled its actions. Final Host revision 39 was stable across two reads, MCP/engineering readiness true, password empty, no active plugin Thread or in-flight call. Pending save-and-verify and verify labels were independently observed without stale success. No Key plaintext was read back, no engineering write or authentication replay occurred, and TUN remained enabled. Evidence: native31 baseline655, pending658 and replacement660; the earlier Native30 CAS failure remains recorded. Host regression: 240 passed / 21 ignored, fmt and Clippy passed; the real-artifact save/replace/no-software fixture separately passed. These results close the observed Key-save self-CAS defect, not the remaining joint acceptance/publication gates.

Native30 increment (2026-10-18; T32 remains open): the original Thread checkpoint and 80 messages were read back unchanged. The retained Credential Manager slot was explicitly verified through the normal UI before engineering calls. While a new write was awaiting approval, a single Key-delete intent was refused as busy; configuration/resource/slot revisions remained 1 and the Key stayed configured. Normal Deny produced an explicit not-executed receipt; a read-only audit found no Provider execution row. A separate exact ten-object write and calculation were each approved once and succeeded for model `7f00de40-7c66-4bf4-8852-7cb8090f86ad` (write `5bc57344-ac11-4633-ae7a-d2147135cfd6`, calculation `044bc31b-0786-4050-bd94-fdbeb0512b2b`). A separately approved script asserted the exact build and model inputs; typed result retrieval returned Node 2 / LC901 `u_z=-0.199835404753685 m`. Exact-model no-save closure succeeded and a subsequent model-list assertion confirmed its absence. A fresh pending write was ended through the normal UI, producing an explicit not-executed receipt, zero Provider execution rows for that ID and an empty active-Thread dependency set. These engineering operations must not be replayed. The earlier `71b3466b…ee61` unknown audit is preserved alongside a new successful status-only lookup returning `not_found`. A later Key replacement saved slot revision 2 but its verification was refused before SDK authentication because background transport preparation advanced the Host CAS; that defect remains under repair, and the saved Key remains unverified. Agent regression: 1283 passed, 54 skipped, 4 warnings. Evidence: native30 records 592–609 in the plan ledger workspace; no formal Stable publication.

Native29 increment (2026-10-18, T32 remains open): the same 0.1.1/release-2 candidate installed successfully without a Key, default enabled. The interactive detail automatically opened one configuration dialog with the required title/explanation, an empty password input and the official Key guide. Choosing Later retained the installation and missing-credential state; eight signed tool declarations were available while no RFEM Provider process or engineering callable was ready. Saving the empty ordinary configuration succeeded (configuration revision 1); the complete schema still requires the write-only Key. A metadata-read race during installation was reproduced and repaired using existing Host readbacks; it adds no timer or duplicate state owner.

The current artifact then passed the separate real eight-tool driver (run 574, exit 0), bound to archive `6bc365e8…32eaf` and Provider build `281dcd95…56e76b`, exact software `6.14.0013.249`. Disposable model `a8911a1a-97be-4b0f-97ef-59d508e68083` had independently asserted cantilever inputs and Node 2/LC901 `u_z=-0.199835404753685 m`; original write, calculation, script-read and no-save cleanup IDs all reached succeeded. Cleanup also checked the actual SDK model list for that GUID. The first attempt (567) refused before any engineering dispatch; its empty journal and failure remain separate. The driver now waits for a new owned idle heartbeat before first write, preserving its five-second limit, unknown refusal and no-replay checks (41 focused cases, complete Provider 216 passed/2 skipped, Ruff/mypy passed). This is Provider evidence; the native UI compound cases remain separate.

One explicit Save and Verify securely stored the authorized temporary Key, then performed the bounded read-only SDK connection check. The native dialog and Host ultimately reported Connected, both readiness flags true, configuration/effective-resource revision 1 and secret slot revision 1; the password input was empty. Both Providers were attached and idle, the original Thread remained terminal, and Clash TUN stayed enabled. No engineering write, calculation or script was performed in this slice. Safe evidence: `native29-rfem-initial558` and `native29-rfem-connected566` JSON/PNG under the ignored preflight directory. This does not substitute for the separate engineering/lifecycle cases below.

Native19 increment (2026-10-18, T32 remains open): the same installed 0.1.1/release-2 candidate and saved credential were retained, with Clash TUN unchanged. Thread `d6e997fd-6045-4b3e-bb9b-d09895220118` independently read back the exact build and all cantilever input fields for model `1e0c49a2-67c0-4b4d-b0a7-b0df4b4ab739`. A new, explicitly approved calculation `bd2282cd-4543-474e-aed5-116327d0e2f3` succeeded; the old abandoned calculation was not replayed. Actual `read_rfem_results` returned Node 2 / LC901 `u_z=-0.199835404753685 m`, the same model/build, and result hash `7fd3de87d2e288b3f6346048a68330ae91579f35b126e1e97e5139dec64842aa`. Its terminal checkpoint had empty next/tasks. This proves result retrieval and the asserted model inputs, not a structural-code compliance conclusion.

No-save close execution `a841ef83-7910-4046-b2f1-1232378172d3` closed the model but its subsequent verification failed because the script sandbox does not provide `all()`. The initial mutation error was conservatively surfaced as `EXECUTION_RESULT_UNKNOWN`; the original execution lookup reported terminal `failed`. The close was not replayed. An independently approved, read-only model-list execution `f23987fd-2a50-4383-bc59-26655b11912c` then succeeded with `[]`; RFEM remained running. The live driver's cleanup assertion now uses an explicit loop under the actual restricted builtins: two regression failures before the fix, 38 lifecycle checks passing afterward. Safe checkpoint/tool evidence is retained as `native19-engineering-terminal356.json` and `native19-cleanup359.json` in this plan's ignored preflight directory. Full lifecycle/permission acceptance remains separate.

Native16 increment (2026-10-17, T32 remains open): normal UI update operation `72d7a82c-4769-417c-ae79-bd66d5ab3754` succeeded to version 0.1.1/release sequence 2, retaining Credential Manager slot revision 2. One explicit read-only connection check settled as Connected, engineering-ready true, actions enabled and password input empty. Same Key and Clash TUN retained. Marketplace sequence 3 advances existing authenticated history; a changed ZIP at release sequence 1 was correctly rejected, with no trust reset. The common issuer now requires an explicit uint64 counter and synchronizes the existing RFEM generated inputs. Root regression ran 75 cases with one signing-subprocess timeout under concurrent native installation; the exact failed test passed separately with unchanged timeout/assertions. Provider checks: 213 passed, two skipped.

The real new-package native Thread `8a5e0776-ddf7-4c58-9927-a0c942035d46` approved write `9ef58721-c657-4d22-8d26-aa440b601a7e` once and created disposable model `1e0c49a2-67c0-4b4d-b0a7-b0df4b4ab739`. Its original status query succeeded without replay or `EXECUTION_RESULT_UNKNOWN`. A separately approved SDK script read back exact build `6.14.0013.249`, nodes `[0,0,0]`/`[6,0,0]` and Z-up orientation. Application info, health and installed SDK MemberLoad declaration calls succeeded; health identifies Provider 0.1.1. The Native19 increment above records subsequent calculation/results and no-save closure; do not count the old ZIP's eight-tool result as new-package acceptance. Safe owner evidence is retained in `native16-update322.json`, `native16-connected325.json` and `native16-write-readback326.json` under this plan's ignored preflight directory.

Subsequent native UI slice: one explicit Verify using the retained Credential Manager slot revision 2 completed as Connected; Host revision 45 had MCP/engineering readiness true, and the native dialog showed the current Connected result with Verify enabled. Independent read-only SDK model-list verification confirmed the completed disposable GUID absent and zero open models despite a retained window caption. The normal chat then rejected an exact two-node write intent; its ToolMessage explicitly recorded not executed. A subsequent journal-status lookup produced `EXECUTION_RESULT_UNKNOWN`. The installed Provider marks every non-succeeded operation state as MCP isError, including a successful `not_found` lookup; real MCP wire tests reproduced this semantic defect. Source now separates successful status observation from mutation results, preserving all unknown/write protections; 211 Provider tests passed with two live checks skipped. The replacement source also removes its unused second script dispatcher and duplicate result wrapper after moving the lifecycle test onto the real RFEM registration. A new immutable candidate is being built and has not yet replaced the native installed artifact. Preserve the old lookup's unknown evidence, do not retrospectively resolve it, and keep native write/approval acceptance open.

Actual frozen-Provider engineering slice passed (Native15, 2026-10-17): `run-live-contract.ps1` exited 0 using the unchanged candidate ZIP `4c6bb2e56974fa0ac4260e37724132e9e8ee465fa4f7d4bca05f5222d6bbd53b` and exact RFEM `6.14.0013.249`. All eight MCP tools were actually invoked. A disposable 6 m S235/IPE 240 cantilever with LC901 and −10 kN/m load was created, calculated and independently read back; node 2 `u_z` was −0.199835404753685 m. The script asserted exact software build, model GUID, nodes, line/member/section/material, fixed support, analysis settings and load fields. Write/calculate/readback/cleanup execution IDs all settled as succeeded for model `3a4408ba-67e0-4473-80e8-14af5330629a`. The test model was closed without saving, authenticated local lifecycle settlement completed, and the successful disposable driver directory was removed. No original operation was replayed, and TUN stayed enabled. The driver prints conservative recovery instructions even on its success cleanup path; exit 0 and terminal evidence, rather than that notice, establish settlement. This is real candidate-Provider engineering evidence, not native UI/HITL or full T32 acceptance; those compound cases remain unchecked.

Latest network diagnosis (Native15, 2026-10-17): retain the same temporary credential and the existing Clash TUN settings. A bounded official-SDK constructor probe with inherited terminal proxy environment returned gRPC `UNAVAILABLE`; a credential-free channel readiness comparison failed with inherited proxy settings and succeeded with the documented per-channel HTTP proxy bypass. This does not explain the Host path: both Host and the live artifact driver already launch Providers with a whitelist excluding proxy environment variables. Under that same whitelist, one bounded read-only SDK probe returned `UNAUTHENTICATED` without the recognized generic company/plan restriction or invalid-Key wording, and the next explicit diagnostic succeeded and closed its connection normally. Thus the Key was accepted at least once while TUN stayed enabled; intermittent authentication/network failure remains unclassified. No VPN, routing or proxy rules changed. Do not conclude that the Key is invalid, the quota is exhausted, or TUN is the proven cause. These diagnostic calls performed no engineering write; the full candidate contract gate remains separate.

This section concerns the new independent-repository candidate. The completed items below the historical heading apply only to the September release, not to this candidate. No current native WebView, Dlubal authentication or engineering result is claimed from component fixtures.

- Current candidate archive SHA-256: `6bc365e804ebb09f58d8c2803bdcb52c2522f98cce216b556f1f13dc11932eaf`; Provider build ID: `sha256:281dcd95c59b3eaf140ae8c295280caba0e3ad41cb8a69ca8e246e572a56e76b` (0.1.1/release 2). The 0.1.0 ZIP above is historical evidence retained separately.
- Required software build: `6.14.0013.249`; locked SDK: `dlubal.api 2.14.13`.
- [x] Bind the exact verified archive and extracted inventory to the live-test report; obtain the credential only through the existing secure interactive input or Host Credential Manager. Current-candidate evidence: driver574, archive `6bc365e8…32eaf`.
- [x] Validate the full software build, all eight actual MCP declarations, model-bound object readback and finite node displacement for the explicitly loaded, no-self-weight disposable model. Driver574 passed under RFEM `6.14.0013.249`; this is the separate Provider engineering slice.
- [x] Confirm the original write, calculate and script execution IDs reached known terminal states for the same model GUID; confirm no-save closure separately. Driver574 retains all four original successful operation IDs and the target model's absence after no-save closure; it does not complete the native UI cases below.
- [x] Validate representative write/script rejection with explicit no-execution receipts and zero Provider rows; approve the separate write/calculate/readback/cleanup exactly once, and end a fresh pending write without execution. Native30/31 provide these actual UI cases and preserve the old unknown without replay. Concurrent Stop/Respond combinations remain the separate P02/T34 gate.
- [x] Validate missing-Key installation/default enablement, one-time configuration guidance, later configuration, ordinary empty configuration, safe Key replacement, and saved-versus-verified connection states through the actual native UI. Native29 installation and Native31 completed replacement are separately bound to the same candidate.
- [x] Establish the explicitly authorized debug-only native candidate installation using scoped test signatures and the existing Host archive/receipt/trust checks. Normal uninstall/reinstall retained the Credential Manager slot. The formal Stable marketplace remains empty; production publisher trust and public-release assets are separate T35 evidence, not proved by these test signatures.

Partial native evidence (2026-10-17): the debug-only candidate installed successfully and was enabled by default. With the detail still interactive, the first configuration dialog opened automatically. Its password field cleared on submission; a subsequent Host read confirmed a configured credential at revision 1 in `storedUnverified`, and later settings did not read back its plaintext. Eight signed preview tools were visible before engineering readiness. The old local fixture state was archived rather than upgraded, so this does not prove retained-Key normal reinstallation or cold recovery. Read-only authentication, all engineering postconditions and the compound acceptance items above remain pending.

Before any live write, the test driver must retain its process owner and execution journal whenever a dispatched operation or authenticated lifecycle cannot be safely settled. Failure cleanup must not submit a new engineering operation or terminate an uncertain worker. Manual inspection/resolution uses the original execution ID; a successful tool response alone does not establish the engineering postcondition.

Open defect (2026-10-17): after the saved credential settled, one standalone verification was rejected by revision CAS; a later explicit read-only verification returned `resultUnknown`. No model write, calculation or script was dispatched and the diagnostic was not replayed. Source review confirms that the Host drops its local acknowledged verification-maintenance owner on this error path while the Agent retains the grant. Existing public queries cannot recover the original request identity or prove settlement; neither authentication nor safe settlement is claimed. The operator explicitly approved ending and restarting this test process to repair the defect, retaining unknown evidence and leaving RFEM/Rhino applications open. This is not an automatic retry, recovered grant or fabricated completion.

The repair candidate now retains the original maintenance request and live owner, freezes the exact completion before transport, and uses the existing publication cadence for observation-only settlement. Deterministic tests cover no diagnostic replay, running/unknown protection, idle settlement, lost completion ACK, an unrelated cold observer and an active mutation guard; related Agent registry/maintenance tests passed 149 cases. Static safety re-review accepted the correction. Native authentication and engineering acceptance remain open until the repaired candidate is tested; the former process's unknown result is not retroactively resolved.

The next native session retained the configured Key without reading it back. One explicit verification ended with `attachmentRejected`; a bounded control timeout followed by a maintenance-completion refusal was observed, but the failing phase and SDK dispatch were not established. No engineering readiness, authentication or model operation is claimed. The original request was not replayed. The operator-approved test-process restart retained both engineering applications and the evidence.

An independent deterministic regression reproduced the fixed diagnostic route's 10-second Host timeout cutting off a response within the Agent's 15-second budget. Only that fixed read-only request now waits up to 20 seconds, without retry; its immediate and delayed response tests passed. This correction alone does not explain or resolve the native failure above. The full Host regression subsequently passed 492 tests with 28 ignored, before the later diagnostic-result/publication-ACK corrections. The first Agent full run had 7 owner-lock failures, 1213 passed and 53 skipped. The original seven tests passed with an independent test state directory; the isolated full rerun then passed 1220 tests with 53 skipped and four upstream warnings. The original failed run remains recorded.

A delayed diagnostic regression reproduced maintenance refusal after the five-second observation window. The Host now republishes actual lifecycle evidence through its existing single writer before settling the exact known completion; all five verification cases passed, with one diagnostic per intent. Result/typed-error retention and readiness based on an accepted connected snapshot also passed focused tests and static safety review. These are control-plane results: no new successful native authentication or engineering postcondition is claimed. The old test process was ended within the operator authorization; RFEM and Rhino remained running.

The repaired native09 session performed one fresh read-only diagnostic after a separately observed pre-dispatch revision conflict. The official SDK returned `apiAccessRestricted`; the original maintenance completion settled successfully and the UI retained this typed cause (revision 25, MCP ready, engineering not ready). This establishes neither invalid credentials nor successful authorization; the reported category cannot further distinguish subscription permission from quota. No model write, calculation or script ran, and no authentication polling or automatic retry was added. The operator has been asked to check the external API access before another explicit diagnostic. The older unknown evidence remains unresolved. The operator subsequently supplied a replacement temporary credential. In the separate fixed retest profile, the existing Host save and bounded read-only validation reached `Connected`; the authoritative read and native dialog agreed on revision 12, MCP ready and engineering ready, with the action unlocked. No model write, calculation or script occurred. This supersedes the external-access blocker for that new diagnostic only; it does not retroactively settle the old unknown or complete engineering acceptance.

### Native14 follow-up — 2026-10-17, gate remains open

Both installed connectors attached at generation 5 with an active Host lease. Two explicit connection checks were rejected by revision CAS before authentication during startup; a later explicit check reached the original maintenance/diagnostic path and returned `ApiAccessRestricted`. The safe Host projection at 10:00:52 UTC was revision 33, MCP ready, engineering not ready, and the credential remained configured but unverified. No modeling, calculation or script ran, and the diagnostic was not replayed. This response cannot distinguish authorization from quota; the operator was notified to check the external account. Native12's earlier Connected result does not establish present API access. Exact maintenance settlement and the remaining engineering checks are not yet claimed.

After the operator replaced the temporary credential and restored network access, the ordinary password form saved secret-slot revision 2. Its save-and-verify sequence stopped on a revision conflict before authentication; the credential remained saved. Once that action had settled and settings were reopened, one explicit Verify intent returned `Connected`. The safe Host projection at 10:49:09 UTC was revision 40, MCP ready, engineering ready, connection state `connected`; the native dialog displayed both “已连接” and “本次连接验证结果：已连接”, with actions enabled. No model write, calculation or script occurred in this check. This establishes the new diagnostic and visible UI completion, not an independently read private maintenance receipt, settlement of earlier unknown operations, or full engineering acceptance.

## Historical acceptance — 2026-09-14

This checklist separates completed self-contained Provider and Agent MCP evidence from native WebView evidence. It contains no credential, bearer, canonical installation path, model content, or user RFEM data.

## Candidate identity

- Artifact SHA-256: `574da922bf1cde35fd719db492d375dbc6e3d141c0c6b29b4aef691b9d4691f2`
- Provider build ID: `sha256:d0e33d8004242a10e8348fa3250ebaf5631470ed08a666be9e5b470aa882adae`
- Tool catalog digest: `sha256:083c48e74100c7508a34f64eb730953e4650a2f410bb8c13be6475468ef63a94`
- RFEM: `6.14.0013.249`
- Runtime: CPython `3.12.10` x86-64, FastMCP `4.0.3`, MCP `2.2.0`, `dlubal.api 2.14.13`
- Two independent frozen builds produced the same artifact digest.
- The `publisher-v1` production catalog signature and fixed HTTPS release asset were published after explicit authorization.

## Completed real RFEM evidence

- [x] Production detector identified the installed x86-64 RFEM build and valid Dlubal Authenticode publisher.
- [x] The exact self-contained artifact passed archive inventory, isolated import, runtime version, SBOM and tool-catalog verification.
- [x] `health_check`, `get_rfem_application_info`, `inspect_rfem_api`, `write_rfem_model`, `calculate_rfem_model`, `run_rfem_script`, `get_rfem_execution` and `read_rfem_results` passed in that order.
- [x] The write target was a uniquely named disposable model. Calculation returned success, script output contained its unique marker, journal lookup returned the same model identity, and result reading returned calculated status plus state/result hashes.
- [x] Every disposable model created during successful and diagnostic runs was closed without saving. Test-owned Provider processes and ports were stopped.
- [x] The real Agent `langchain.mcp.MCPAdapter` validated the complete signed catalog, exposed eight tools and executed a read plus a disposable mutation through `ExecutionGate`.
- [x] Provider `isError` became an error ToolMessage; closed transport became `connectorCallFailed`; drain blocked new calls; generation 2 rejected the generation 1 tool object and reattached successfully.
- [x] The live runs did not place the Dlubal key in files, environment variables, command arguments or process output.

## Native WebView and publication gate

- [x] The production catalog downloaded and installed the signed release through the real `/plugins` WebView. The manually entered key was saved through Windows Credential Manager; the Provider started, attached to Agent Server and exposed all eight tools.
- [x] A current approval card was shown for a real `health_check`, and `Once` dispatched exactly one tool call. After Windows was unlocked and RFEM was restarted as a single instance, the fixed native Provider diagnostic returned `Provider 连接验证通过`; the production package remained running, attached and discoverable with eight tools.
- [x] Rejecting representative write and calculate cards returned `PERMISSION_ACTION_DENIED`; the connector execution journal remained empty after the rejected write. The script rejection must be repeated because its run stopped at workspace-lease recovery before an approval card appeared.
- [x] An occupied preferred port failed with `portInUse`; native reassignment then started the Provider on another loopback port. Killing the owned Provider detached it, and killing/restarting Agent Server reattached the same live Provider generation.
- [x] Gracefully stopping the Provider and closing the app left no owned Provider, Agent Server, API Server, Next development server or MCP bridge listener. No clean-user or clean-VM reinstall/start is required for this acceptance run by explicit user direction; it is recorded as skipped rather than passed.
- [x] The authorized fixed HTTPS GitHub Release and bundled production catalog are published with the candidate digests above.
- [x] The installed package had exactly one private-Python Provider worker and one loopback listener after restart.
- [x] An elevated Procmon capture covered the unlocked Provider diagnostic. A separate sentinel scan read 19,142 files and 3,120,364,330 bytes across the trace and app-private state and found zero copies of the 51-byte Credential Manager value; 31 concurrently locked files were unreadable.
- [ ] Repeat script rejection; approve disposable write/calculate/script calls and verify their RFEM postconditions and no-save cleanup. The fresh unlocked attempt reached the current approval card, but resume failed before tool execution with `SANDBOX_SESSION_LOST` after the E2B connect endpoint closed the connection. This is an Agent Workspace-execution blocker, not RFEM success evidence.
- [ ] Verify disabled-tool/current-run behavior, busy graceful stop, explicit force-stop uncertainty and native durable journal restart/unknown/no-replay behavior. The single-worker/listener portion is complete above.
- [ ] Repeat the Windows trace with a process-scoped capture filter so the observed system-wide `config.ini` strings can be attributed. The completed unfiltered trace and zero-secret sentinel scan do not prove that ownership boundary by themselves.
- [ ] Repeat the final production-catalog start/attach/eight-tool discovery, one read and one approved disposable mutation after the unlocked RFEM checks.

The production release is published, but P1 remains partially verified until the approval resume blocker and remaining native items pass. The clean-user/VM reinstall/start remains explicitly skipped. P2 and P3 remain outside this task.
