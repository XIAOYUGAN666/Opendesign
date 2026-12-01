# Rhino 参数化建模实施计划

> 使用 `superpowers:executing-plans` 在当前分支逐项执行，由当前 Codex 会话实现、验证和自审。勾选项以实测结果为准。

**目标**　在 Rhino 插件中交付可复用的「参数化建模」，通过正式市场安装同一最终版本，验收云桂亭全量重建与木凉亭从零新建。

**架构**　主智能体读取 Rhino Skill 并派遣产品内已有的 `rhino-modeler` 与 `grasshopper-builder`。角色分别负责 `.3dm` 和 `.gh`，用既有任务消息、MCP、审批和回执交接。插件源码、签名发行及模型交付分别由现有项目拥有。

**技术与验证**　Rhino 8、Grasshopper、Rhino Connector、OpenDesign 桌面、agent-desktop、Tauri MCP、现有 GitHub 签名与正式插件市场。

**Spec**　[Rhino 参数化建模与建筑模型验收](../specs/2026-12-01-rhino-rfem-coordination-design.md)

## 执行边界

- 沿用 OpenDesign 当前 `005-desktop-agent-product` 分支和 `opendesign-plugins` 当前 `main` 分支，以及现有桌面、应用数据、Rhino 和项目工具链。执行时再次读回两个 HEAD 和已有改动，直接测试当前修改后的 OpenDesign。开发工作由当前会话完成。产品在验收案例中实际派遣两个既有角色，这是 R8 的受测行为。
- 「参数化建模」是 Rhino 插件的一个通用能力。两条建模入口共享规范，建筑任务按需应用建筑参考。木凉亭、云桂亭及其项目参数只进入实例和验收。其他插件按各自职责独立工作。RFEM 侧 Skill 的完善在本次 R1–R8 之后开展。
- Rhino 插件每轮完成一组修改并通过对应构建检查后，立即按任务 3 打包、签名、发布、从正式市场下载安装，再实测。任务发起人已授权当前范围内的连续发布和复测。已签名归档、市场提交和实际安装版本按现有流程核对，签名作业沿用受保护的现有入口。发布受现有远程权限和流程约束。
- 发布只纳入本轮所需且已核对归属的 Rhino 文件。两仓已有并行改动分别保留。正式制品构建前核对读取的源码与签入文件是否一致，以免打包工作区内未提交的其他任务改动。临时构建产物使用发行工具规定的输出位置，实际桌面测试始终用当前开发测试环境。
- 模型写到本次会话指定的现有 `02-测试模型` 目录。云桂亭原件 `04-云桂亭-建筑-终版.3dm` 只读用于盘点、测量与对照。交付名为 `云桂亭-标准参数化.3dm`、`云桂亭-标准参数化.gh`、`木结构凉亭-标准参数化.3dm`、`木结构凉亭-标准参数化.gh`，各配构件清单与校核记录。若同名文件已存在且归属不清，用带修订号的新文件，并在交付记录写明实际文件名。工程模型与私人目录位置留在工程侧。

## 文件与职责

| 位置 | 修改范围 |
| --- | --- |
| `opendesign-plugins/plugins/rhino/skills/parametric-modeling/SKILL.md` | 描述匹配、两条工作流、派遣与检查。 |
| `opendesign-plugins/plugins/rhino/skills/parametric-modeling/references/{architectural-modeling,rebuild-existing-model,parametric-model-standard,verify-model}.md` | 建筑表达、原件重建、参数化模型结构、实物验收。 |
| `opendesign-plugins/plugins/rhino/skills/parametric-modeling/assets/component-register-template.csv` | 来源、构件 ID、GH 规则、Rhino 对象、用途和校核状态的项目清单模板。 |
| `opendesign-plugins/plugins/rhino/agents/{rhino-modeler,grasshopper-builder}.md` | 补齐两个既有角色的执行、交接和回读要求。 |
| `opendesign-plugins/plugins/rhino/plugin.json`、`plugins/rhino/packaging/release-input.json` 及现有发行生成文件 | 更新该包版本和发行序列，生成对应的 `published/rhino/`、市场索引与签名快照。同步现有检查要求的版本派生值。 |
| [Rhino 实机验收记录](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md) | 留存最终市场身份、两条路线、主子任务关联、关键实测量值及交付证据。 |

连接器或主程序文件只在实际复现必要操作缺失后纳入改动。在该操作拥有者处修复并按适用的 `AGENTS.md` 运行测试。已存在的市场、运行时、审批与协作合同继续使用。

## 重点复验

| 风险 | 通过证据 | 任务 |
| --- | --- | --- |
| 安装版本已更新，实际 Run 仍使用旧 Skill、旧角色或旧 Bridge | 归档、市场、安装、角色及新 Run 版本可对上，原生加载另核对。 | 3、6 |
| Rhino 或 GH 活动文档切换，或写入超时后重试会产生重复对象 | 写入前核对当前目标；出现未知结果先按构件读回；同一次更新重复应用时对象数量和身份正确。 | 2、4、5 |
| 源模型的嵌套块或复杂细部被漏掉，或复制原几何被误认为重建 | 全部可见构造都能对应到 GH 生成关系，关闭原件可再生，并检验细部参数。 | 2、5 |
| GH 预览正确，真实 `.3dm` 或建筑表达仍是旧值 | 分别读取 GH 参数和实际 Rhino 对象；核对对应图面、对象编号、保存重开。 | 4、5 |
| 只写了凉亭工作流，办理其他 Rhino 建模任务时无法匹配 | 从零和已有两条请求命中；独立可改尺寸的支架请求命中通用方法；视口查询可直接完成。 | 2、4、6 |

## 任务 1　核对当前分支、软件与发布入口

- [ ] 在两仓记录 `git status --short --branch`、当前 HEAD 和本次工作会触及的已有变更。核对 Rhino 插件当前已安装和市场版号，核对真实 Rhino 8、GH 和 Bridge 状态。只读确认原件可访问，记录初始 SHA-256 和已有交付名占用情况。
- [ ] 在当前 OpenDesign 上用 Tauri MCP `driver_session` 检查实际 localhost 调试入口、WebView 和插件页，用 agent-desktop 读取 Windows 的 Rhino/GH 原生实例。不在运行时才从 `apps/desktop` 执行 `pnpm run tauri dev` 启动当前修改后的程序。
- [ ] 用现有 `gh` 会话检查插件仓的发布权限、工作流与市场摘要。读独立仓库发行说明和 `release-plugin.yml`，按远端新鲜状态选 Rhino 下一个插件版本和发行序列。远端发生并发变化时重新读取并生成本轮候选，保留其他发布项。
- [ ] 确认能从当前市场读到 `rhino-modeler`、`grasshopper-builder` 与它们可用的 MCP 工具。现有 `gh_create_document` 可能返回已有图。通过只读定位核对目标文档和 GH 定义，后续实测按此区分新建、求解、写入及保存能力。此任务交付实际基线及可复用入口。

## 任务 2　编写 Skill 和两份角色说明

- [ ] 写 `SKILL.md`，采用单行 `description` 和显示名「参数化建模」。匹配从零在 Rhino 新建和从已有模型重建。主智能体在第一次写入前明确用途、目标、基准、可变量、构件范围、要出具的证据，再使用现有角色派遣工具。普通单步查询可使用原有入口。
- [ ] 写四份参考和一份 CSV 模板。重建参考覆盖嵌套实例、案例级测量容差、原几何和依据追溯。建筑参考覆盖 Spec §4.3。模型标准覆盖基准、稳定编号、GH 参数与输出定位。核对参考覆盖当前文档身份、Bake 或更新、保存重开、改参及异常回读。正文按需要引用各文件。
- [ ] 改两个角色正文。`rhino-modeler` 交回 Rhino 标识、单位与公差、构件编号、实测证据、实际对象 ID 与 `.3dm` 状态。`grasshopper-builder` 交回 GH 定义或图标识、参数值、输出位置、同一构件编号、实际求解证据和 `.gh` 状态。主会话将适用 Skill 规则随已有任务消息交给子角色。
- [ ] 用 Spec §8.2 的出檐示例逐项对照角色输入、输出、责任和工具。检查 `name` 与目录相同，包内引用相对路径可解析，演示用模型和项目数值留在工程。插件仓根执行 `python -B -m unittest discover -s tests -v`，预期适用根检查通过。完成后立即执行任务 3，再进入实际建模，记录真实触发、角色发现和资源读取。

## 任务 3　每轮构建、正式发布和市场回装

任务 2、4、5 或 6 修改插件源码后，都复用本任务。每轮只发布通过该轮验证的可安装制品。

- [ ] 按根 `plugin.json` 和已有版本绑定更新本轮发行输入。从插件仓根运行 `python -B scripts/build_artifact.py plugins/rhino --generate-release-input --release-sequence $releaseSequence`。受影响的 Connector 运行 `uv run --frozen --extra test python -m pytest -q`，受影响的 Bridge 在插件根运行 `dotnet build native/RhinoMcpBridge.csproj -c Release -p:RestoreLockedMode=true` 和 `dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true`。固定管道用例与实际 Bridge 运行错开，结果按实际命令报告。
- [ ] 检查 `git diff --check` 与待提交内容，只在插件当前 `main` 提交本轮文件。确认构建输入对应本轮提交，避免将已有其他任务的未提交 Rhino 改动打入归档。执行 `python -B scripts/build_artifact.py plugins/rhino --release-sequence $releaseSequence --output $artifactOutput`。`$artifactOutput` 是发行工具所需的仓外新输出目录。核对包内 Skill、引用资源、两个角色、版本和文件清单，对 ZIP 记录实际长度和 SHA-256。
- [ ] 推送该提交并核对远端 HEAD，准备指向该提交的 `plugin-rhino-v<版本>` draft，上传 ZIP 与 `unsigned-receipt.json`。运行 `gh workflow run release-plugin.yml --ref main -f plugin=rhino -f operation=sign-draft -f archive_sha256=$archiveSha`。核对实际运行 `headSha` 与结果，下载该次作业的签名回执并放回同一 draft，先校验其摘要绑定，再运行 `gh workflow run release-plugin.yml --ref main -f plugin=rhino -f operation=sign-market-update -f archive_sha256=$archiveSha -f previous_market_sha256=$previousMarketSha`。两个摘要都以实际字节计算。下载该次 `market-review`，核对 Rhino 新签名、市场序列及其他包原发行绑定。
- [ ] 从现有签名发布流程发布不可变 Rhino Release，匿名下载复核长度、SHA-256 和签名；校验通过后将市场索引、两个签名快照与 Rhino 发行视图作为同一提交推到正式市场。远端签名、下载或并发校验失败时以实际状态排查，修复后继续当前轮，保留最后一版可信市场。 [现有发行流程](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/docs/releasing.md#final-publication-and-failure-preservation)
- [ ] 在当前 OpenDesign 真实桌面用 Tauri MCP 刷新市场，下载安装或更新到该版本并启用。用 agent-desktop 核对 Rhino/GH 原生状态与所需重启，开新 Run，读回实际安装版本、连接版本、可用角色和 Skill 资源。已有安装用正常市场更新；当前无安装时从市场安装。当前轮通过的证据是实际市场、安装、启用及 Run 对应，工程结果由后续任务验收。

## 任务 4　用已安装版本从零生成木结构凉亭

- [ ] 在 OpenDesign 输入「在 Rhino 里从零做一个木结构凉亭」。观察主智能体在首次写入前分派 Rhino 目标与基准核对、GH 建图求解及 Rhino 落地。记录主 Run、子任务及各调用回执。按 Spec §6.2 的验收模型核对 3600 mm 柱网、30° 屋面、圈梁顶 +2700 mm 及初始 450 mm 出檐。
- [ ] 核对当前角色工具是否能创建或选定精确目标、从 GH 输出 Bake 或更新对象、分别保存及重开 `.3dm` 和 `.gh`。若在正常角色工具和权限下复现缺失，在 Rhino 连接器或 Bridge 的具体操作处补窄接口，并在角色文件声明所需能力。增加覆盖真实缺口的 focused test，验证错误目标或未知写入结果、按构件 ID 更新及读回。完成修改立即重走任务 3，以新版本复现并验证。现有 UI 自动化用于组织验收与取证，核心建模、变更和读回在真实角色任务中完成。
- [ ] 保存实际文件至约定目录。关闭并重开后执行出檐 450→600 mm，核对投影 4500→4800 mm、柱网未改变，参考檐口约降低 86.6 mm。还原后将圈梁截面由 140×240 改为 140×260 mm，核对梁顶 +2700 mm、梁底 2460→2440 mm 和连接影响。用相同输入再次落地，核查对象 ID 或对应关系、无额外副本，读回相关平立剖和适用分析表示。覆盖 R3、R4、R5、R8 对应部分。

## 任务 5　用已安装版本全量重建云桂亭

- [ ] Rhino 角色在原件只读盘点单位、公差、图层、图块、可见构造及其来源。按部位和图层分页读取。构件清单逐项记录来源及测量依据、目标构件编号、局部基准和保留的工程约束；任何无法归类或测量的可见构造保留为待验收项。完成 R1 的原件初始证据。
- [ ] 由主智能体分批将测量和范围交给 GH 角色。覆盖每项可见构造，重复组可共享规则，独特细部用轮廓、剖面或控制点重建。GH 交回参数与输出，Rhino 角色按构件编号更新新 `.3dm`，校对数量、位置、轮廓、剖面和公开属性。缺项或静态复制保留为 R2 未通过项，定位原因并继续解决。
- [ ] 保存至约定目录。关闭原件后仅加载交付定义及其依赖，重新生成并逐类核对。改一项建筑基准及代表构件自身参数，检查附着关系、实际对象、适用的图面与分析表示。重复应用同一变更，核对对象数量和编号。对比原件最终 SHA-256，同一文件未改写。覆盖 R1、R2、R4、R5、R8 对应部分。
- [ ] 实操发现通用 Skill、角色或工具不足时，修其实际拥有者，再走任务 3。每次用新安装版本复测原问题及受影响的凉亭流程。最终模型与清单能对应到最新验收的 `.gh`、`.3dm` 和实际版本。

## 任务 6　最终同版验收与清理

- [ ] 在当前桌面从正式市场刷新并确认同一最终版本。复验两个模型的 R1–R8，核对两个入口及两角色交接。测试「在 Rhino 里做一个尺寸可改的支架」的通用匹配和单步视口查询入口。以真正的安装操作、模型、子任务及独立测量为证据。
- [ ] 对两仓本次修改作自审。按需要跑适用仓库检查，根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1`，受影响路径运行 `git diff --check`，程序代码有变更时按适用说明执行 Graphify 更新。运行结果、未通过项和具体原因以真实证据记录。
- [ ] 在现有 Rhino 实机验收记录收敛最终市场版本、归档摘要、关键 run/结果与工程交付名。把实际生效的接口或用户可见变化更新到已有长期文档。核对目标目录中两套最终模型、清单和必要分析交接资料都可用。
- [ ] 全部验收通过后，清理本任务产生且已被替代的 Plan、Spec、草稿、脚本、日志、重复截图、临时归档和试验模型，以及排查产生且无运行用途的代码。逐项确认所有权及最终证据已迁移，保留工程原件、最终交付、有效测试、发布历史和现有用户改动。核对两仓最终 diff 与目录清理结果。
