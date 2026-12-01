# Rhino 参数化建模、RFEM 结构建模与回传实施计划

> 使用 `superpowers:executing-plans` 在当前分支逐项执行，由当前 Codex 会话实现、验证和自审。勾选项以实测结果为准。

**目标**　先通过市场交付并验收 Rhino「参数化建模」和两份基准模型，再交付 RFEM「结构建模」和两份对应基准，最后完成两案 RFEM 编辑与 Rhino 回传，保留八个验收模型。

**架构**　主智能体按任务读取相应插件 Skill，派遣已有的 `rhino-modeler`、`grasshopper-builder`、`rfem-analyst`。三个角色分别负责 Rhino 文档、GH 定义和 RFEM 结构模型，跨软件信息通过现有任务消息、MCP、审批和回执传递。

**技术与验证**　Rhino 8、Grasshopper、Rhino Connector、Dlubal RFEM 6 及装机版本对应的 SDK、OpenDesign 桌面、agent-desktop、Tauri MCP 和现有签名市场。

**Spec**　[Rhino 参数化建模、RFEM 结构建模与回传](../specs/2026-12-01-rhino-rfem-coordination-design.md)

## 执行边界

- 沿用 OpenDesign 当前 `005-desktop-agent-product` 分支和 `opendesign-plugins` 当前 `main` 分支，以及现有桌面、应用数据、Rhino 和项目工具链。执行时再次读回两个 HEAD 和已有改动，直接测试当前修改后的 OpenDesign。开发工作由当前会话完成。产品在验收案例中实际派遣两个既有角色，这是 R8 的受测行为。
- 正式验收和实机回归在 OpenDesign 选择 **GPT-6.1 Terra**（`openai:gpt-6.1-terra`）。按所测案例开启新验收会话。角色沿用 `model: inherit`，派遣时用父 Run 的选择。分别记录主 Run 和子任务实际模型、推理强度，同组比较复用已记录强度。
- 按阶段一 R1–R8、阶段二 R9–R10、阶段三 R11–R13 推进。Rhino「参数化建模」与 RFEM「结构建模」独立交付。RFEM 优化技能、优化角色和自动寻优留待后续需求。项目案例、文件名、测试指令、模型对照副本和额度只放工程及验收文档。常规行为按用户授权在当前选定的原生目标模型上直接更新。
- 相应插件每轮完成一组修改并通过已有构建检查后，按任务 3（Rhino）或任务 8（RFEM）打包、签名、发布，从正式市场下载安装再实测。任务发起人已授权当前范围内的连续发布和复测。按现有入口核对归档、市场提交和实际安装版本，发布受现有远程权限与流程约束。
- 发布只纳入本轮所需且已核对归属的文件。两仓已有并行改动分别保留。正式制品构建前核对实际输入与签入文件一致。临时构建产物使用发行工具规定的输出位置，实际桌面测试始终用当前开发测试环境。
- 模型写到本次会话指定的现有 `02-测试模型` 目录。云桂亭原件 `04-云桂亭-建筑-终版.3dm` 用于只读盘点、测量与对照。若同名文件已存在且归属不清，另存带修订号的文件并记录实际名称。工程模型与私人目录位置留在工程侧。

## 交付模型与命名

下表的 `<案例>` 分别替换为 `云桂亭` 和 `木结构凉亭`。每个案例有四个模型，配套 GH 和清单独立计件。

| 阶段 | 每案交付 | 本阶段新增模型 |
| --- | --- | --- |
| 一 | `<案例>-标准参数化.3dm` 和同名 `.gh`，配构件清单及分析表示 | 2 个 Rhino 基准模型 |
| 二 | `<案例>-结构基准.rf6`，配 Rhino 构件与 RFEM 对象映射 | 2 个 RFEM 基准模型 |
| 三 | `<案例>-结构修改对照.rf6`，`<案例>-回传对照.3dm` 和同名 `.gh`，配前后差异与映射 | 2 个 RFEM 对照模型及 2 个 Rhino 对照模型 |

共八个模型，其中四个是两案日常联动所需的基准模型，另四个是本次测试特意保留的修改对照。用户提供的原件、配套 `.gh`、构件表和验收记录不计入八个模型。

## 文件与职责

| 位置 | 修改范围 |
| --- | --- |
| `opendesign-plugins/plugins/rhino/skills/parametric-modeling/SKILL.md` | 描述匹配、两条工作流、派遣与检查。 |
| `opendesign-plugins/plugins/rhino/skills/parametric-modeling/references/{architectural-modeling,rebuild-existing-model,parametric-model-standard,verify-model}.md` | 建筑表达、原件重建、参数化模型结构、实物验收。 |
| `opendesign-plugins/plugins/rhino/skills/parametric-modeling/assets/component-register-template.csv` | 来源、构件 ID、GH 规则、Rhino 对象、用途和校核状态的项目清单模板。 |
| `opendesign-plugins/plugins/rhino/agents/{rhino-modeler,grasshopper-builder}.md` | 补齐两个既有角色的执行、交接和回读要求。 |
| `opendesign-plugins/plugins/rhino/plugin.json`、`plugins/rhino/packaging/release-input.json` 及现有发行生成文件 | 更新该包版本和发行序列，生成对应的 `published/rhino/`、市场索引与签名快照。同步现有检查要求的版本派生值。 |
| `opendesign-plugins/plugins/dlubal-rfem/skills/structural-modeling/SKILL.md` 与 `references/{model-mapping,model-changes}.md` | 建模、已打开模型编辑、保存、回读与结构差异交接的通用指引。 |
| `opendesign-plugins/plugins/dlubal-rfem/agents/rfem-analyst.md` | 补齐批量结构建模、指定编辑、读回和交接的既有角色。 |
| `opendesign-plugins/plugins/dlubal-rfem/connector/scripts/build_plugin.py` 与 `connector/tests/test_packaging_contract.py` | 将 RFEM 自有 `skills/` 随包组装并验证签名资源。 |
| `opendesign-plugins/plugins/dlubal-rfem/plugin.json`、本包 `connector/pyproject.toml`、`connector/uv.lock`、`packaging/release-input.json`、`connector/packaging/release-input.json` 及市场生成文件 | 更新 RFEM 可发布版本，生成当前包的发行视图与市场快照。 |
| [Rhino 实机验收记录](../../../apps/desktop/tests/e2e/rhino-plugin-tauri-checklist.md) | 留存最终市场身份、两条路线、主子任务关联、关键实测量值及交付证据。 |
| [RFEM 实机验收记录](../../../apps/desktop/tests/e2e/dlubal-rfem-plugin-tauri-checklist.md) | 留存 RFEM 发行、对应基准、两案实测变更及回传证据。 |

连接器或主程序文件只在实际复现必要操作缺失后纳入改动。在该操作拥有者处修复并按适用的 `AGENTS.md` 运行测试。已存在的市场、运行时、审批与协作合同继续使用。

## 重点复验

| 风险 | 通过证据 | 任务 |
| --- | --- | --- |
| 安装版本已更新，实际 Run 仍使用旧 Skill、旧角色或旧 Bridge，或选错模型 | 归档、市场、安装、角色及新 Run 版本可对上，原生加载另核对。主 Run 与实际两个子任务的模型标识都是 `openai:gpt-6.1-terra`。 | 3、6 |
| Rhino 或 GH 活动文档切换，或写入超时后重试会产生重复对象 | 写入前核对当前目标；出现未知结果先按构件读回；同一次更新重复应用时对象数量和身份正确。 | 2、4、5 |
| 源模型的嵌套块或复杂细部被漏掉，或复制原几何被误认为重建 | 全部可见构造都能对应到 GH 生成关系，关闭原件可再生，并检验细部参数。 | 2、5 |
| GH 预览正确，真实 `.3dm` 或建筑表达仍是旧值 | 分别读取 GH 参数和实际 Rhino 对象；核对对应图面、对象编号、保存重开。 | 4、5 |
| 只写了凉亭工作流，办理其他 Rhino 建模任务时无法匹配 | 从零和已有两条请求命中；独立可改尺寸的支架请求命中通用方法；视口查询可直接完成。 | 2、4、6 |
| RFEM 另存、重开或重编号后定位错版；两边同时修改同一字段 | 按项目配对记录及工程 ID 核对实际文件、对象和基准。错配及冲突通过已有本地检查或小批实测取证，保留未确认对象。 | 8、9 |
| 下游回传依赖变更后仍沿用旧版本的证明或覆盖基准 | 移交文件保存、重开和锁定基准，并核对最终两个插件同装的回传证据；按影响复验已完成阶段。 | 6、8、9、10 |

## 任务 1　核对当前分支、软件与发布入口

- [ ] 在两仓记录 `git status --short --branch`、当前 HEAD 和本次工作会触及的已有变更。核对 Rhino 插件当前已安装和市场版号，核对真实 Rhino 8、GH 和 Bridge 状态。只读确认原件可访问，记录初始 SHA-256 和已有交付名占用情况。
- [ ] 在当前 OpenDesign 上用 Tauri MCP `driver_session` 检查实际 localhost 调试入口、WebView 和插件页，用 agent-desktop 读取 Windows 的 Rhino/GH 原生实例。不在运行时才从 `apps/desktop` 执行 `pnpm run tauri dev` 启动当前修改后的程序。
- [ ] 在验收会话的模型选择器选 GPT-6.1 Terra。用一轮简短的模型连通性检查确认请求完成、实际模型为 `openai:gpt-6.1-terra`，记录所用推理强度。此项验证模型连通性，R1–R8 使用正式安装版本的实际案例验证。
- [ ] 用现有 `gh` 会话检查插件仓的发布权限、工作流与市场摘要。读独立仓库发行说明和 `release-plugin.yml`，按远端新鲜状态选 Rhino 下一个插件版本和发行序列。远端发生并发变化时重新读取并生成本轮候选，保留其他发布项。
- [ ] 确认能从当前市场读到 `rhino-modeler`、`grasshopper-builder` 与它们可用的 MCP 工具。现有 `gh_create_document` 可能返回已有图。通过只读定位核对目标文档和 GH 定义，后续实测按此区分新建、求解、写入及保存能力。此任务交付实际基线及可复用入口。

## 任务 2　编写 Skill 和两份角色说明

- [ ] 写 `SKILL.md`，采用单行 `description` 和显示名「参数化建模」。匹配从零在 Rhino 新建和从已有模型重建。主智能体在第一次写入前明确用途、目标、基准、可变量、构件范围、要出具的证据，再使用现有角色派遣工具。普通单步查询可使用原有入口。
- [ ] 写四份参考和一份 CSV 模板。重建参考覆盖嵌套实例、案例级测量容差、原几何和依据追溯。建筑参考覆盖 Spec §4.3。模型标准覆盖基准、稳定编号、GH 参数与输出定位。核对参考覆盖当前文档身份、Bake 或更新、保存重开、改参及异常回读。正文按需要引用各文件。
- [ ] 改两个角色正文。`rhino-modeler` 交回 Rhino 标识、单位与公差、构件编号、实测证据、实际对象 ID 与 `.3dm` 状态。`grasshopper-builder` 交回 GH 定义或图标识、参数值、可实际使用的输出位置、同一构件编号、实际求解证据和 `.gh` 状态。按 [Spec §8.2 的交接表](../specs/2026-12-01-rhino-rfem-coordination-design.md#82-主智能体派遣与两个子智能体分工) 写入主会话如何用 `spawn_agent` 首次派遣、用 `followup_task` 续派以及每步收到什么证据才推进。
- [ ] 用 Spec §8.2 的出檐示例逐项对照角色输入、输出、责任和工具。检查 `name` 与目录相同，包内引用相对路径可解析，演示用模型和项目数值留在工程。插件仓根执行 `python -B -m unittest discover -s tests -v`，预期适用根检查通过。完成后立即执行任务 3，再进入实际建模，记录真实触发、角色发现和资源读取。

## 任务 3　每轮构建、正式发布、市场回装与复测

任务 2、4、5 或 6 修改插件源码后，都复用本任务。每轮只发布通过该轮验证的可安装制品。

- [ ] 按根 `plugin.json` 和已有版本绑定更新本轮发行输入。从插件仓根运行 `python -B scripts/build_artifact.py plugins/rhino --generate-release-input --release-sequence $releaseSequence`。受影响的 Connector 运行 `uv run --frozen --extra test python -m pytest -q`，受影响的 Bridge 在插件根运行 `dotnet build native/RhinoMcpBridge.csproj -c Release -p:RestoreLockedMode=true` 和 `dotnet test native/tests/RhinoMcpBridge.Tests.csproj -c Release -p:RestoreLockedMode=true`。固定管道用例与实际 Bridge 运行错开，结果按实际命令报告。
- [ ] 检查 `git diff --check` 与待提交内容，只在插件当前 `main` 提交本轮文件。确认构建输入对应本轮提交，避免将已有其他任务的未提交 Rhino 改动打入归档。执行 `python -B scripts/build_artifact.py plugins/rhino --release-sequence $releaseSequence --output $artifactOutput`。`$artifactOutput` 是发行工具所需的仓外新输出目录。核对包内 Skill、引用资源、两个角色、版本和文件清单，对 ZIP 记录实际长度和 SHA-256。
- [ ] 推送该提交并核对远端 HEAD，准备指向该提交的 `plugin-rhino-v<版本>` draft，上传 ZIP 与 `unsigned-receipt.json`。运行 `gh workflow run release-plugin.yml --ref main -f plugin=rhino -f operation=sign-draft -f archive_sha256=$archiveSha`。核对实际运行 `headSha` 与结果，下载该次作业的签名回执并放回同一 draft，先校验其摘要绑定，再运行 `gh workflow run release-plugin.yml --ref main -f plugin=rhino -f operation=sign-market-update -f archive_sha256=$archiveSha -f previous_market_sha256=$previousMarketSha`。两个摘要都以实际字节计算。下载该次 `market-review`，核对 Rhino 新签名、市场序列及其他包原发行绑定。
- [ ] 从现有签名发布流程发布不可变 Rhino Release，匿名下载复核长度、SHA-256 和签名；校验通过后将市场索引、两个签名快照与 Rhino 发行视图作为同一提交推到正式市场。远端签名、下载或并发校验失败时以实际状态排查，修复后继续当前轮，保留最后一版可信市场。 [现有发行流程](https://github.com/XIAOYUGAN666/opendesign-plugins/blob/1deb4f4/docs/releasing.md#final-publication-and-failure-preservation)
- [ ] 在当前 OpenDesign 真实桌面用 Tauri MCP 刷新市场，下载安装或更新并等操作终态。对照市场提交、包摘要、实际安装版，确认启用及当前 Bridge 已加载。用 agent-desktop 核对 Rhino/GH 原生状态，按需要正常重启并重新确认连接。核对两个角色与本轮 Skill 资源可用。已有安装用正常市场更新，当前无安装时从市场安装。

### 每轮安装后复测

- [ ] 为两个案例各开一个新验收会话。发送前选 GPT-6.1 Terra，派遣时沿用继承。每案从现有 Run 和子任务记录对照主智能体与两个角色的实际模型、推理强度、装载版本和任务关联。模型不一致时修正后重跑该案。
- [ ] 后续轮次先按上次的输入和基线重跑失败项，用前后两份回执和实际对象差异比对。首轮先跑任务 4 的木凉亭再跑任务 5 的云桂亭，建立两案基线。若尚未建立某案基线，从对应任务推进并记录具体阻塞。共用 Rhino 实例时，前一案写入结束并核对保存后再确认下一案目标。
- [ ] 基线可用后，每轮跑两个入口，每案都执行实际交接、写入和读回。木凉亭从零验证入口并核对出檐改参链路。云桂亭验证原件定位及选定构件批次的测量、重建与写入。本轮改动涉及两个案例的共用能力时，两案都复验受影响范围并验证相关文件保存重开、重复写入。执行范围依 [Spec §11.3](../specs/2026-12-01-rhino-rfem-coordination-design.md#113-每轮市场安装后的复测范围)。
- [ ] 在同一轮记录市场提交、包与 Bridge 版本、摘要、安装回执、主子任务 ID 及实际模型、源或基线、目标文件、预期与实测差异、通过或尚未通过的范围。代表批次单独记录，任务 6 对最终市场版做两案全量验收。修订 Skill、角色或工具后，从本任务重新发布和安装。

## 任务 4　用已安装版本从零生成木结构凉亭

- [ ] 使用任务 3 的本案 Terra 新会话，发送「在 Rhino 里从零做一个木结构凉亭」及 Spec §6.2 的案例设计条件。观察主智能体从自然请求进入新建分支，并在首次写入前派 `rhino-modeler` 确认目标和基准。交给 `grasshopper-builder` 的输入包含 3600 mm 柱网、30° 屋面、圈梁顶 +2700 mm、450 mm 出檐和相应构造。
- [ ] 先用本案一个实际构件验证 GH 到 Rhino 的几何交接。GH 交回参数、构件 ID、实际求解与可用输出后，续派 Rhino 角色落地。通过条件是 Rhino 角色能在指定文档使用实际输出，回读稳定构件编号和几何。大批次交接先用同一轮角色实际可读的小批项目清单或工具输出验证。通过后按同一方式建立全模，记录交接载体、定位方式和初始几何读数。
- [ ] 核对当前角色工具是否能创建或选定精确目标、从 GH 输出 Bake 或更新对象、分别保存及重开 `.3dm` 和 `.gh`。若在正常角色工具和权限下复现缺失，在 Rhino 连接器或 Bridge 的具体操作处补窄接口，并在角色文件声明所需能力。增加覆盖真实缺口的 focused test，验证错误目标或未知写入结果、按构件 ID 更新及读回。完成修改立即重走任务 3，以新版本复现并验证。现有 UI 自动化用于组织验收与取证，核心建模、变更和读回在真实角色任务中完成。
- [ ] 在约定目录由两角色分别保存并重开 `.3dm` 和 `.gh`。主智能体先派 GH 角色把出檐从 450 改到 600 mm 并求解，再派 Rhino 角色更新和测量。通过条件是参考檐口平面投影由 4500 × 4500 变为 4800 × 4800 mm，柱网仍为 3600 mm，参考檐口约降低 86.6 mm。还原出檐后，重复交接，把圈梁截面从 140 × 240 改到 140 × 260 mm，核对梁顶 +2700 mm、梁底 2460→2440 mm 和连接影响。以同参数重复落地检查对象对应、数量及图面和适用分析表示。保存并再次重开检查改参结果，留证后恢复 450 mm 出檐和 140 × 240 mm 圈梁。保存并读回这套阶段一基准。覆盖 R3、R4、R5、R8 对应部分。

## 任务 5　用已安装版本全量重建云桂亭

- [ ] 使用任务 3 的本案 Terra 新会话，确认当前 Rhino 打开用户给定原件，发送「把这份 Rhino 建筑的全部可见构造重建成可编辑的新模型，保留原件」。观察主智能体从自然请求进入重建分支。`rhino-modeler` 按部位和图层分页只读盘点单位、公差、图层、图块和可见构造。清单逐项记录来源、实测值和依据、目标构件编号、基准与附着关系，无法分类或测量的可见构造保持待验收。完成 R1 的原件初始证据。
- [ ] 由主智能体分批将测量和范围交给 GH 角色。覆盖每项可见构造，重复组可共享规则，独特细部用轮廓、剖面或控制点重建。GH 交回参数与输出，Rhino 角色按构件编号更新新 `.3dm`，校对数量、位置、轮廓、剖面和公开属性。缺项或静态复制保留为 R2 未通过项，定位原因并继续解决。
- [ ] 在约定目录分别保存 `.3dm`、`.gh`。关闭原件后仅加载交付定义及其依赖，由 GH 负责重新生成全部对应输出，Rhino 逐类核对。按原件实测选一项建筑基准和不同生成方式的代表细部参数。主智能体先写下应变化与应保持的条件，再派 GH 角色改参求解、Rhino 角色更新并测量。核对附着关系、实际对象、适用图面与分析表示，重复应用同一变更检查数量和编号。保存及重开后核对状态，随后恢复并保存原件对照通过的重建基准，读回两份文件和清单。对比原件最终 SHA-256。覆盖 R1、R2、R4、R5、R8 对应部分。
- [ ] 实操发现通用 Skill、角色或工具不足时，修其实际拥有者，再走任务 3 的发布、回装和两案复测。最终模型与清单能对应到最新验收的 `.gh`、`.3dm` 和实际版本。

## 任务 6　阶段一同版验收与移交

- [ ] 在当前桌面从正式市场刷新并确认同一最终版本。以两条自然请求用 Terra 完整执行任务 4、5。云桂亭覆盖 R1–R2，木凉亭覆盖 R3，两案均覆盖 R4–R5 与 R8。R6 核对两条入口及资源读取，并验证可改尺寸的支架请求和单步视口查询。R7 核对正式市场下载、最终归档、安装及新 Run 实际版本。逐项用实际主子任务模型、安装、文件与测量证据判定 R1–R8。已完成的代表批次按对应范围记录。
- [ ] 对两仓本次修改作自审。按需要跑适用仓库检查，根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1`，受影响路径运行 `git diff --check`，程序代码有变更时按适用说明执行 Graphify 更新。运行结果、未通过项和具体原因以真实证据记录。
- [ ] 在现有 Rhino 实机验收记录汇总市场版本、归档摘要、主子任务实际模型与推理强度、关键结果及工程交付名。以恢复后的两份 Rhino 基准、各自 `.gh`、构件清单及分析表示移交阶段二。记录基准文件指纹、工程构件 ID、实际交接载体及可回写字段。市场迭代中的试验写入使用已确认的本轮目标。R1–R8 与两个 Rhino 基准完成后进入任务 7。

## RFEM 实机请求预算

用户报告剩余 **114 次**，执行阶段二前用 Dlubal 官方 Extranet 的 API & Cloud 或现有授权的 `get_subscription_info` 核对实际剩余。以下是实施预算，可在可用总额内按实际调整。Dlubal 将已调用的 `Core` 方法计入订阅额度，错误请求也计。`Service` 单独跟踪，MCP 工具调用数和额度是两个量。 [Dlubal 计量规则](https://apidocs.dlubal.com/pricing.html) · [订阅用量字段](https://apidocs.dlubal.com/source/rst_methods/rfem/get_subscription_info.html)

| 用途 | 预计 Core 请求预算 |
| --- | ---: |
| 阶段一 Rhino 实施与模型验收 | 0 |
| 阶段二木凉亭建模、保存与重开读回 | 24 |
| 阶段二云桂亭建模、保存与重开读回 | 36 |
| 阶段三木凉亭编辑、保存与差异读回 | 14 |
| 阶段三云桂亭编辑、保存与差异读回 | 20 |
| 探测超出估算、部分失败回读及必要复测的预留 | 20 |
| 合计 | **114** |

- 先用本地构件数据、装机 SDK 类型、合成数据和打包检查定位问题。罗列一次实际事务中的模型绑定、创建与初始化、依赖批次、截面护栏、保存重开及读回开销。现有 `write_rfem_model` 逐对象调用，按当前实现估算超预算时选用现有批准的批量路径，或先验证并补齐确需复用的能力。
- 用木凉亭的首个实际结构批次核对预估与账单差值，复用这个实际目标继续建立模型。预估时覆盖剩余批次、两个基准的保存重开和阶段三的最低必要验证。每案完成后核对剩余，把已确认的模型对象清单作为下一阶段基准。按依赖和实际有效负载分批，复用已有合法材料、截面和持久执行回执。避免重复诊断、重复全量读取以及额外求解。
- 未知执行结果先按原 ID 读本地回执，再对确切模型和对象做最少必要的读回。预计下一操作会超过剩余时，停止该项计费调用，完成无计费工作并记录待验收项。预算只用于本计划。

## 任务 7　阶段二实现 RFEM「结构建模」并验证打包

- [ ] 依据 [Spec §8.4](../specs/2026-12-01-rhino-rfem-coordination-design.md#84-rfem结构建模与-rfem-analyst) 写 `structural-modeling/SKILL.md`、`references/model-mapping.md` 和 `references/model-changes.md`。覆盖 RFEM 建模、已打开模型修改、实际差异和保存重开。主智能体传入适用指引，`rfem-analyst` 在明确 GUID 的目标上执行并返回对象及回执。以本软件任务为组织单位，项目验收输入留在工程侧。 [Agent Skills 格式与按需读取](https://agentskills.io/specification#progressive-disclosure)
- [ ] 更新既有 `rfem-analyst.md` 的模型读写、批量依赖、局部修改、实际回执和恢复指引。保持 `model: inherit`，由本次测试会话提供 Terra。针对无法定位的模型、共享截面、部分失败和现有审批分别写清返回内容与继续条件。
- [ ] 在 RFEM `test_packaging_contract.py` 覆盖制品中 `skills/structural-modeling/SKILL.md` 与两个相对资源能进入清单，角色文件仍能读到。补 `connector/scripts/build_plugin.py` 的 `skills/` 组装，沿用当前 Rhino 的复制方式和签名验证。运行 `uv run --frozen --extra test python -B -m pytest -q` 及插件仓 `python -B -m unittest discover -s tests -v`，通过后进入任务 8。
- [ ] 从两份 Rhino 基准离线核对真正需要的对象类型、几何、材料截面、局部轴、连接与单位。`write_rfem_model` 支持的 10 类外若确有面、洞口、厚度、偏心等必要对象，先核对所装 SDK 和现有授权路径。若出现可复现的通用缺口，在拥有该操作的 RFEM 连接器补最小能力，覆盖显式目标、部分失败或错配保护。按实际批次核对预算，在计划范围内推进。

## 任务 8　阶段二 RFEM 市场回装与两份基准模型

- [ ] 复用任务 3 的签名和市场流程，选 `plugin=dlubal-rfem`，用 `plugin-dlubal-rfem-v<版本>` draft。更新现有根清单、Connector 版本及发行输入。用 `scripts/build_artifact.py plugins/dlubal-rfem` 和同一发行序列构建本包。签名后核对正式匿名包摘要及市场投影，按现有客户端路径从市场重新下载安装。保留其它包的发行绑定。
- [ ] 使用 Tauri MCP 和 agent-desktop 核对 RFEM 安装版本、现有凭据配置状态、连接和真实窗口。从 Terra 的新 Run 验证 RFEM Skill 资源和同版 `rfem-analyst`。读取授权范围和实际 SDK 版本，再检查 API 预算。每轮修订后回到该市场安装验证，先用无需工程连接的检查，再按 Spec §11.5 复测受影响的实际批次。记录 R9 的市场、Skill 及角色证据。
- [ ] 每案单设 Terra 验收会话。以「按这份 Rhino 模型的结构构件与分析表示，在 RFEM 创建对应结构模型，并保存」为入口。主智能体先用一批实际数据验证 `rfem-analyst` 能取得交接内容，再从木凉亭开始完整建模，然后建云桂亭。建模前记录已确认的必需结构对象、对象关系及待定分析输入。每案只创建一个目标模型并按依赖分批。已验收的模型、批次编号与执行回执用于继续剩余批次。当前 `write_rfem_model` 每次都会创建新模型，批次续写用前序调用返回且确认打开的 GUID 与经验证的现有模型写入路径。
- [ ] 批量回读各案实际对象及引用，按构件 ID 对照已确认的结构清单和 Rhino 分析表示，确认截面或厚度、材料、方向、节点及连接。保存 `<案例>-结构基准.rf6`，关闭并重开，核对文件身份、实际 RFEM 编号及映射，记录基准指纹和结构字段快照。用一次必要读回验证独立请求「读取这个已打开 RFEM 模型中指定杆件的实际截面和端节点」。请求范围为 RFEM，验证角色能在本软件完成，计入 R9，回执也可用于 R10。必需对象或引用有缺项时保留为未通过，待定分析输入独立记录。R9–R10 及两个 RFEM 基准完成后进入任务 9。

## 任务 9　阶段三编辑两个 RFEM 模型并把实际变化传回 Rhino

- [ ] 对照各案基准选一项可映射且可量测的指定编辑，首选目标杆件更改实际截面，核对是否影响共享截面引用及局部轴。记录实际构件编号、合法截面、应变尺寸、应保持的轴线或建筑控制面，以及旁侧对象的预期。木凉亭可选与已确认基准和库对应的圈梁。云桂亭先从阶段二实际模型确定对象。按任务指令和授权执行编辑，两案至少一路由 agent-desktop 在 RFEM 原生界面完成编辑，以验证用户手动改动后的读回。编辑在本轮对照工作目标上完成，保存 `<案例>-结构修改对照.rf6`。
- [ ] 关闭、重新打开两个 RFEM 修改版。对读回固定文件身份、当前实际 GUID 和基准映射。给 `rfem-analyst` 的任务是对照已知基准批量读取实际对象、真实引用和变化字段。按构件 ID 记录差异、连带对象、未改变项和无法映射项。以实际保存的新 RFEM 数据作为回传输入，覆盖 R11。
- [ ] 各案从本案 Rhino/GH 基准准备对照目标。主智能体向 GH 角色传实际差异、构件 ID、可修改参数和固定基准。收到实际求解输出后续派 Rhino 角色写入并核对相应对象。另存 `<案例>-回传对照.3dm` 与配套同名 `.gh`，重开并读回尺寸和关联表达。对比 RFEM 实际值、GH 参数和 Rhino 测量，核对未修改的构件及基准文件指纹，覆盖 R12。
- [ ] 对照 Spec §7 检查已应用、独立改动和错配情况。复用已经取得的基准字段和变更数据，优先用本地验证选择错误模型、出现同字段独立改动和重复差异时的行为。局部冲突保留当前值并报告，已达到目标值时记录一致。实际写入前重新核对目标和相关当前值，写入结果未知时用原回执和实际对象判定，再决定后续处理。
- [ ] 核对每案四个模型均可打开并按构件号比较。用已读回的同一差异对 Rhino 回传目标再应用一次，核对匹配、无额外副本及已有变更稳定。用上一步的原位更新证据核对日常语义，用户选定现有模型时在该目标上直接修改和保存，另存目标来自本次验收指令。覆盖 R13。若存在通用缺口，修订对应插件并按任务 3 或 8 重新签名回装，在实际剩余额度内复测受影响范围。

## 任务 10　三阶段收尾与清理

- [ ] 确认最终同时安装的 Rhino、RFEM 版本及各自摘要。若阶段三发生回装，按 Spec §11.5 核对早先证据是否仍适用，对受影响的模型输入、对应关系、参数生成或文件保存重新验收。用最终安装组合取证两案回传的实际角色、目标、保存状态与结果。以上复测按当前剩余额度从必要范围执行。
- [ ] 汇总 R1–R13。确认两案八个验收模型和四个配套 `.gh`、对应清单及差异记录都在约定目录且可打开。每案保留可按构件编号查看的变更前后值、应保持项和实测结果。核对四个基准及配套定义指纹与移交时一致。记录最终实测版本、实际模型、主子任务证据与 RFEM 实际消耗，超预算或未核实的项目记录实际状态。
- [ ] 将必要的最终结果写入已存在的 Rhino 和 RFEM 验收记录，长期行为按仓库规则归入现有文档。确认没有把案例参数、另存命名和预算带进 Skill、子角色、连接器或 OpenDesign 智能体代码。
- [ ] 全部通过后清理任务产生且已被替代的 Plan、Spec、草稿、过程脚本、日志、重复截图、候选包、临时模型与废弃代码。逐项确认所有权及证据已归档，工程原件、八个验收模型、配套文件、有效测试、正式发布历史及其他用户改动保留。复查两个仓库状态，运行文档及 diff 检查。
