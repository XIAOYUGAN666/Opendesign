# Rhino 8 Tauri live acceptance checklist

## 参数化建模实机验收

在 Rhino 8 `8.26.25349.19001` 和当前 OpenDesign 开发构建中测试。主智能体、`rhino-modeler` 和 `grasshopper-builder` 的实测任务使用 GPT-6.1 Terra、medium。验收通过正式市场签名包进行。最终在 Tauri MCP 下载并安装 Rhino `0.1.35`，核对 Rhino 当前实际加载的 Bridge 和插件均为该版本。ZIP 为 38,394,977 字节，SHA-256 `aae1417fd07d226f276017ae74ac0e4d0cd6222c1ff99d53111cc674b6d71093`。 [正式版本](https://github.com/XIAOYUGAN666/opendesign-plugins/releases/tag/plugin-rhino-v0.1.35) · [市场验证](https://github.com/XIAOYUGAN666/opendesign-plugins/actions/runs/46736176101)

| 验收项 | 实际结果 |
| --- | --- |
| 云桂亭原件盘点及重建 | 10 个有对象的模型层共 5,383 件。Grasshopper 从随附实测数据重建全部几何与构件编号，生成时原件已关闭。保存后的 Rhino 模型包含 5,243 个 Brep、134 条折线和 6 个网格。独立逐项检查通过，无漏项，构件位置及尺寸按 0.002 mm 阈值比对。原件 SHA-256 保持 `819916a495f288c98891f90841ba6951f61c79b4d78ed4f35c57022fff714d9c`。 |
| 云桂亭改参 | 平面比例 1.001 更新了全部 5,383 件。相对于同一平面比例试验底稿，台基厚 150 → 180 mm，只改变台基。钢板长度 579.538 → 608.515 mm，8 个附着件随之移动，同批其余对象保持。保存文件的独立复核确认三个试验均保持 5,383 个 Rhino 对象和稳定编号。`0.1.35` 对全量 Grasshopper 图执行一次参数设置获得成功回执，两个输出各 5,383 项、10 支，生成器无警告或错误。 |
| 木结构凉亭新建及改参 | 从空白毫米文档生成 62 个有效闭合实体。正式 `0.1.35` 实测出檐 450 → 600 mm，檐口投影 4,500 × 4,500 → 4,800 × 4,800 mm，檐口降低 86.603 mm，柱网及屋脊保持。另一次圈梁试验按 140 × 240 → 140 × 260 mm 更新，梁顶保持 +2,700 mm，梁底、柱顶及斜撑随之调整。按构件编号重复应用后对象数和身份保持。 |
| 保存、重开与角色交接 | 项目中的两套 `标准参数化.3dm`、配套 `.gh`、构件清单和分析表示可配对。基准文件重开后，云桂亭恢复比例 1 和全组输出，木凉亭恢复出檐 450 mm 和圈梁 140 × 240 mm。实际 Run 记录了 Grasshopper 输出与 Rhino 实体之间的角色交接。 |
| 触发范围 | 已有建筑重建、从零建亭和尺寸可改支架均实际触发了参数化建模工作流。独立视口查询读取了支架的两个对象及 100 × 40 × 60 mm 总包围盒。 |

早期大模型设置参数时曾出现超时。最终版本让滑块与 Panel 等待当前命令安排求解，通过同一全量输入复验。测试时为大模型使用 120 秒响应超时。多开测试进程时出现一次 Rhino 内存不足。关闭本轮闲置实例并重启后，使用同一输入完成复测。局部视口读取出现过占用错误，尺寸证据取自工具结构化回执和独立文件量测。

## 统一目录 UI 原生复验（2026-11-03）

本节只记录当前目录改造的证明范围；历史原生记录不能作为本次改造自动通过的证据。共享目录的真实签名下载、取消清理、重启和 WebView zoom 已使用隔离 RFEM 包验证，见[本轮 RFEM 记录](dlubal-rfem-plugin-tauri-checklist.md#统一目录-ui-原生复验2026-11-03)。本轮没有安装或启动 Rhino 包，下面 Rhino 专属项目保持未验证，不操作用户已有包或工程模型补结果。

- [ ] 独立 app data 下从官方签名市场安装，确认默认停用；进度来自实际字节和阶段。
- [ ] 可取消阶段取消后，原操作拥有的候选被清理；不可取消阶段不提供可兑现取消；更新取消保留旧摘要与偏好。
- [ ] 中断/重启重读原 operation，unknown/清理失败不假报取消或成功；其他包未改变。
- [ ] 原生 picker 取消、候选显式信任和原包替换；未确认候选不进入 Agent。
- [ ] 独立测试 Credential Manager slot 已配置时留空保存不写/删；新值不进入日志或前端缓存。
- [ ] WebView 100%/125%/150% 缩放、sticky/菜单/Dialog/Toast 层级、键盘焦点与滚动 gutter。
- [ ] 真实软件运行时仅执行有界只读连接/重连，记录 Host lastVerifiedAt；不写模型、不计算。

状态：T33 已按明确的工具及证明范围验收、提交并推送；T34 已按下述分层实证及明确限制验收。T35 正式签名／Stable 与 T36 最终退役另行验收。下列结论不等于 70 项工具在同一候选全部重新执行，也不等于正式发布通过。

## Unified connector source check — 2026-10-29

- Tauri MCP was used against the current OpenDesign source build. At the time of the check, no Rhino process was running, so a live Rhino connection or reconnection could not be confirmed.
- The Tauri MCP debug app's installed record showed Rhino `0.1.15` while the current source manifest is `0.1.17`. Clicking “重新连接” reached the Host and returned “当前插件不支持此操作”; no authenticated Bridge connection was established.
- The unified source now routes Rhino connection through the shared Host connector controller and authenticated Bridge. No new signed artifact was installed; the installed plugin cannot be treated as proof of the new protocol.
- Rhino live acceptance remains pending until the unified signed candidate is installed and a running Rhino instance returns an authenticated connection result.

## 当前基线与证明边界（2026-10-20）

- 真实软件文件构建为 `8.26.25349.19001`。正常 Host 更新到 `0.1.15`／发行序列14，操作 `c026c618-4c11-4f7a-9d0b-bfc8cdf05091` succeeded/completed589；官方 Yak 列表及进程实际加载的 RHP `0.1.15.0` 一致。Native50 更新后等待激活的原日志保留；后续正常 Host 启动在 Native52 完成 Bridge6 认证及真实 MCP／工程连接，不把前次等待追认为成功。
- 不可变 ZIP 为38,068,811字节，SHA-256 `537d396010739e466fc314ba5499fe42c53d69cccc6d1dcea2c2d8d6d5f3c8cc`；filesDigest 为 `e868416d2be54d476b29afb28250553881a57608aac1599c6368b43cab545984`，Provider build 为 `29876c4c356b3376b8c7eeba5706299e852152a2cf8574db0c5515ed84c1e861`。015仅修正配置 Schema 展示元数据及派生发行身份，70项工具预览与014完全一致，工程实现未变。仅测试构建入口和临时签名，不替代 production trust、匿名 Release 下载或正式 Stable Marketplace。
- 取证仅使用已授权的专用小模型／GH文档，经唯一 assistant-ui Runtime、官方 LangGraph Run／审批、Host 管理的实际 Provider 和 Bridge 完成。TUN保持开启，未操作用户其他大模型；原日常测试文件摘要保持不变。
- 本计划忽略工作目录的 `task-32-preflight/native44-tool-evidence1155.json` 列出70项各自的实际回执、调用ID、独立后条件或限制。67项有真实成功回执；三项泛命令／脚本保持禁用、未执行。该索引不是运行协议，也不能单凭 success 证明工程正确。
- 证据累计跨开发候选；变更过的关键路径另在最新候选复验。源码测试、静态 MCP、真实 Host、实际工程后条件分别报告。旧失败、unknown、安装 journal、会话和原工程文件未清零、重建或追认成功。

## T34 联合实证与限制

Native44 的 A 在普通配置 revision2、权限 revision4及插件关闭后，仍按原 logical scope 审批恢复；跨 Thread B 与同 Thread 下一消息 C 无 Rhino 调用。Rhino 的真实普通配置 Schema 为空，非空嵌套配置深冻结由官方 Server 确定性 fixture 验证，不冒称该软件的实机配置项。Native46 待审批 G 阻止卸载并导航原会话；现有“结束任务”给原调用明确未执行回执，独立 BOX／8图层保持、待创建图层不存在，随后卸载成功。Native48 同一 Host／Agent 中原安装继续、卸载与同版本重装均成功。

Native48 的重复 ResourceRef/generation 发布曾被 Agent 正确拒绝。Host 修正投影、保留全部本地终止证明及当前 unknown；生产控制回归覆盖多次物理重连、后续配置换代和卸载。Native49 同进程重连及真实只读 H 通过。Native52 最新015正常聊天 I 仅执行 summary/analyze 两次成功调用，1 BREP、8图层、原 BOX `656defe1-bb62-4d14-8c9a-366822f5e51b`，体积约24000、面积5200、有效闭合实体6面。官方 state/history 保留同一终态 checkpoint `1f1cc0d4-dab4-6424-801c-cd4b324eec2e`、6消息、next/tasks 空、活动插件引用空；原 D 的 unknown 保持原样，未重放。

随后保持 Host／Agent 运行，仅正常重启已保存的小型 Rhino 文档：Host158已连接→159撤回→161重新已连接，新 Bridge7 为 Quiescent，配置／资源均保持2，未见422或 generationChanged。文件摘要仍为 `63c2951782fd7dd5b4b58d578015b7a1119ea8b91255b8b566085c8a98d4fa22`。当前配置弹窗真实标题为“配置 Rhino”，无密码输入；100/125/150%原生缩放、light/dark、Dialog焦点和中文IME Enter不发送的证据分属 Native46/49/52，不宣称全部在同一会话重测。

最终联合定向1368为161通过／2项真实API owner opt-in跳过／1项既有beta警告，221.19秒；对应真实owner已在1273完整运行中启用并通过。Agent1273完整1295通过／52跳过；Desktop1293为94套600通过，plugin浏览器1296为12通过；Rust1322共515通过／27忽略，Clippy1330通过。P015 Provider1343为482通过／20跳过，native1355独占管道122通过，根工具1347为81通过；Actions39332444999对应提交79b2225四项成功。Ruff／mypy通过；完整前端格式检查仍有223个无关旧文件失败，未格式化用户文件。临时诊断日志代码已精确移除，未新增运行模块。

本机有两款软件，真正“未安装软件的另一台机器”、最新候选全部故障／凭据／后台未知组合没有实机结论；相应安全门由确定性真实接口 fixture 覆盖，历史实机凭据及工程验收分别见 RFEM 清单。T35生产签名、正式资产／市场、匿名下载及 T36退役仍未完成。没有用 fixture 替代上述真实工程后条件。

## 真实工具与独立后条件

下列工具名称省略统一 `rhino__` 前缀。详细调用ID、具体制品及原始结果保留在上述本地取证目录；表中编号只定位证据，不代表新增运行接口。

| 功能范围         | 实际工具                                                                                                                                                                                                                                                                                              | 独立后条件与限度                                                                                                                                                                                                 |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 基础建模／属性   | create_layer、create_object、create_objects、update_object_attributes                                                                                                                                                                                                                                 | 最新014的1150–1154：1个有效BOX、原6模板层加1测试层；真实移层、颜色和user string改变，名称／可见／锁定／几何保持。混合审批拒绝的另一图层有明确未执行回执且独立读回不存在。批量创建另有历史实际对象与几何读回。    |
| Boolean          | boolean_union、boolean_intersection、boolean_difference                                                                                                                                                                                                                                               | 真实写入ID与866独立分析关联，实体体积分别12000／4000／4000，源对象保留；1133固定审计通过。                                                                                                                       |
| 曲线／曲面       | extrude_curve、pipe、loft、offset_curve、split_curve、intersect_curves、project_curve、sweep1                                                                                                                                                                                                         | 真实ID及873／884／886／913／999独立几何：挤出500π、管10π、Loft面积20√1000、偏移2且长30、拆分5+20+5、封闭Sweep体积120／面积248；曲线交点／投影返回与真实曲线读回关联。旧挤出空指标不计通过，使用后续913明确读回。 |
| 平面区域         | create_planar_region                                                                                                                                                                                                                                                                                  | 最新014的1143–1147：有效单面两边界环域，面积96π、包围盒正确，原30对象保持。显式外部内孔负例仍为unknown；后续独立快照确认没有新对象或误Undo，不把unknown改成“确定未执行”。                                        |
| 删除／当前层     | delete_object、delete_layer、get_or_set_current_layer                                                                                                                                                                                                                                                 | 新建自有点删除后消失且原30对象不变；空测试层删除后原两层、30对象及GH图保持；当前层设置后真实读回。旧删除unknown未重试。                                                                                          |
| 修改／选择／撤销 | modify_object、modify_objects、select_objects、undo、redo                                                                                                                                                                                                                                             | 单／批修改均按实际对象读取。976／980确认新点位置和属性，原28对象精确保持；983独立选择读回。969–974真实单步Undo仅移除新点，Redo恢复同GUID及位置，原对象不变。                                                     |
| Rhino只读／文档  | analyze_objects、describe_capabilities、get_commands、get_document_summary、get_object_attributes、get_object_info、get_objects、get_selected_objects_info、measure_objects、section_profile                                                                                                          | 真实文档／对象／几何／选中项读回；最新1153确认双方014、有效solid、6面12边、体积约24000、面积5200及不变包围盒。能力声明65项native命令不等于70项MCP工程功能全部通过。                                              |
| 静态工具参考     | get_modeling_guidance、get_module_functions、get_rhinoscript_docs、list_rhinoscript_modules、search_rhinoscript_functions                                                                                                                                                                             | 实际 MCP 文档查询响应；不据参考文档宣称任意脚本已执行。                                                                                                                                                          |
| GH查询／类型     | gh_batch_get_component_type_info、gh_batch_search_components、gh_get_available_components、gh_get_canvas_state、gh_get_component_info、gh_get_component_type_info、gh_get_document_info、gh_get_graph、gh_get_parameter_value、gh_list_component_categories、gh_list_components、gh_search_components | 实际组件声明与画布／文档读取；命名Addition有真实歧义时失败，使用明确已发现GUID的新读取。最新014六组件三线、端口索引及Sphere真实值已独立读回。                                                                    |
| GH文档／图       | gh_create_document、gh_build_graph、gh_add_component、gh_layout_components、gh_update_component、gh_connect_components、gh_disconnect_components、gh_mutate_graph                                                                                                                                     | 1046零对象基线；1048独立2+3=5／Panel5／四组件三线；断线、重接和原子图修改分别独立读回，1061得到11，1065恢复2+3=5及独立C。Rhino模型不变。Panel不支持preview更新的旧unknown与成功兄弟操作保留，回滚后条件已读回。  |
| GH值／求解       | gh_set_parameter_value、gh_expire_solution、gh_run_solution                                                                                                                                                                                                                                           | 最新014的1138–1141：仅按名称R设置11，正常单独求解后Radius仅[11]、单一有效球面包围盒±11、is_modified=true，其他五组件／三线／数学和5及Rhino30对象保持。                                                           |
| GH清理           | gh_delete_component、gh_clear_graph、gh_clear_canvas                                                                                                                                                                                                                                                  | 1090／1093逐步审批及独立读取：自有C消失→只留Sphere→零对象／零线／零别名，Rhino30对象保持。recompute=false时需正常画布重绘，不宣称强制刷新已实现。                                                                |
| 图像             | capture_viewport、gh_capture_preview                                                                                                                                                                                                                                                                  | 实际PNG已由Codex查看；GH预览480×360。当前产品模型不支持图像输入，不能称产品模型已理解图片；GH targets仅限定取景边界，不是其他几何可见性隔离。                                                                    |
| 明确禁用／未执行 | execute_rhinocommon_csharp_code、execute_rhinoscript_python_code、run_command                                                                                                                                                                                                                         | 实际工具偏好revision3保持三项disabled；不为了覆盖率放开高风险泛入口，不宣称正向工程验收通过。                                                                                                                    |

## 安装、审批和资源生命周期

| 场景                   | 本轮实际证据与当前限制                                                                                                                                                                      |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 包安装与原生激活分离   | Rhino尚未运行时包已装、默认开启、不出现Key弹窗；等待正常启动／重启加载Bridge。真正“机器完全未装Rhino”的分支有deterministic检测／Installer验证，没有另一台无软件机器的实证。                 |
| 更新与加载分离         | 0.1.10、0.1.11、0.1.13、0.1.14的正常Host更新及Yak记录分别保留；新DLL须正常重启Rhino，不能以安装记录推断已加载。最新1135／1136／1153核对实际014。                                            |
| 卸载与进程内程序集分离 | Native29正常UI卸载成功，精确维护ACK、Yak包不存在；同一候选正常重装默认开启并真实连接。原失败卸载journal保留，未追认；卸包不代表已经卸载Rhino内存中的程序集。                                |
| 审批／结束任务         | Native23及最新1152混合批准／拒绝回执和独立后条件；Native13／15待审批任务经现有EndTask及同请求继续完成、未执行图层不存在。原失败恢复保留，不换callID重试。                                   |
| Run与引用              | Native13／23暂停期间关闭插件、另一Thread新任务零调用、旧任务沿冻结配置批准完成并释放引用；busy更新／卸载被安全门拒绝。完整模型工具请求及普通配置的联合矩阵由T34补齐，不冒称当前已完整取证。 |
| 正常重连／会话保留     | 多次仅正常关闭／重开自有Host与Rhino；旧Thread终态state/history、checkpoint及工具结果保持，未重建。1097对129消息和七项结果逐字核验。此项不是退出桌面后的未完成Run恢复能力。                  |
| 取消／进程故障         | 受控Provider／Host生命周期和工程unknown回归通过；尚未作最新014真实Provider崩溃注入／安装取消全组合，T34按影响范围补验，不凭Mock升级为实机通过。                                             |
| Desktop退出            | launcher exit0，但Agent graceful shutdown曾超时；未将其写为优雅退出通过。不强行关闭用户RFEM／Rhino，也不因此增加本期退出Run恢复。                                                           |
| 市场／发行             | 当前仅测试构建临时签名入口；正式Stable、签名身份、真实Release资产、匿名下载和published视图由T35验收并等待最后确认。                                                                         |

## 应用修复及真实复验

六处关键应用适配修复均留有真实RED→GREEN，未修改官方SDK：删除回执读取、Bridge错误交给官方MCP错误owner、类型端口索引、命名端口不被默认索引覆盖、持久参数替换而非追加、成功修改标记GH文档dirty。平面区域严格边界、Undo归属／逆记录关闭及部分失败回滚也有实际后条件。旧不正确半径[1,5]的GH文件保留；新半径9／11文件分别正常保存，不覆盖原失败证据。

1124原生完整122通过／零跳过（Host和Rhino正常关闭时独占固定管道）；1128 Provider完整498通过／4跳过／2项既有RefResolver警告。四跳过包含实际候选竞争opt-in和三项显式重现构建opt-in；1134再以实际014不可变候选单独运行竞争3项通过，三项重现构建仍未执行。身份1130有14项通过；Ruff／格式／mypy按原始输出记录，不能用这些替代工程验收。

当前Host修复的Rust全库990为237通过／20忽略，正常关闭条件下44集成目标1016共273通过／7忽略；Clippy、check、fmt通过。初次被活跃资源占用或本地旧TFM输出导致的失败分别保留，没有修改断言、超时或安全门来取得通过。

## 保留证据与后续出口

- 本轮BOX已正常另存独立`native44-box-acceptance.3dm`（72,716字节，SHA-256 `631eccf7e2a243e5b4475f7fd6fbe202f7b19fe1cd8679cc2c169182192d48e2`）；31对象Planar模型、此前30对象模型、GH半径11／9／失败文件及所有unknown证据分别保留。原测试文件摘要保持`c01a30a42a08819f8f4e7134e9678e89b1394826d84c16e1098a98d054bd1409`。
- 最新014打包静态MCP验证1149经官方ClientSession／内存传输实际读取1项resource和3项template代表的四类资源、两个Prompt。它不启动工程Provider、不替代Host认证或工程调用；真实callable仍由MCPAdapter发现。
- T34补齐联合Run／普通配置／安全结算／离线／UI矩阵；明确记录fixture、真实Host、真实工程层次和未执行项。T35正式公开Stable及市场收录须最后确认，T36旧源码仅按充分替代证据退役。
- 清理遵循精确路径／引用／活动资源核查。此前27个旧编译目录已删，不重复计空间；当前一次75.83MiB旧展开目录的删除被自动审批拒绝，未执行、未回收，不改用其他手段绕过。当前候选、签名／receipt、会话、工程模型、未知结果和安装journal继续保留。
