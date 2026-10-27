# 统一插件与技能包实施计划

> **执行方式：** 按用户要求，由当前执行者独立实施和自审，不使用子智能体。执行前读取 `superpowers:executing-plans`；本文件只授权规划，不授权代码实施、提交或发布。

**目标：** 用同一包模型管理纯连接器、纯技能和连接器＋技能，提供统一详情页面与本机技能包导入，并彻底退役旧独立技能管理体系。

**架构：** `opendesign-plugins` 拥有官方包源码与发行；Tauri 统一拥有官方／本机包的安装、可信快照和用户管理意图；Agent Server 接收可验证、版本化的技能快照并拥有 Run 冻结和执行权限；Frontend 只投影状态和提交意图。原始路径、凭据和未经确认的本机内容不进入 Agent 或普通 WebView 状态。最终只保留一条包管理路径，技能执行所需的 Agent 快照能力继续存在。

**技术栈：** Next.js 静态导出、React、项目现有 shadcn/ui Base Nova、Tauri 2/Rust、LangGraph/Deep Agents、标准 MCP、既有签名发行和版本化生成契约。

**设计：** [2026-10-27-unified-package-detail-design.md](../specs/2026-10-27-unified-package-detail-design.md)。必须同时阅读本计划和该设计；本计划中的实现选择如与设计冲突，以用户确认的设计为准。

## 全局约束

- 不使用子智能体；不自动 stage、commit、reset、clean、发布或覆盖任何用户现有改动。两个工作树先记录状态及归属；修改受污染文件只做经审阅的窄改动。
- 官方包的单一人工身份来源仍是 `opendesign-plugins/plugins/<id>/plugin.json`，不以维护第二份包清单或 Host 硬编码包名分类。正式 `published/` 和签名证据只走既有授权发行流程，开发 fixture 不发布。
- 三种包：含连接器进入插件列表，只有技能进入技能列表；包卡片对应包本身。概览／信息共用，缺失能力对应区域不显示。
- 旧独立技能目录、接口、应用托管记录和重复资源直接退役；不得新增旧状态读取、迁移、兼容或一次性迁移脚本。不删除用户原始导入目录、工程文件、任务状态或无关用户数据。
- 本地单技能目录与多技能目录均可导入；先预览，按整个候选包确认信任；重新导入内容变化后再次确认。用户确认前或操作取消、校验失败时已确认旧版本及开关保持有效。
- 包级开关与单技能开关是独立持久化意图；新技能默认开启。包关闭保留单项开关，重开后恢复；实际启用还依赖信任及同步。消失技能删除其开关；之后再出现为新技能。
- 权威连接状态与包安装／开关分别显示；工具权限及审批沿用原 owner，Provider process 仍由 Host 管理，Agent 不启动 Provider。
- 保护 Run 冻结、维护互斥、未知结果与非重放、签名 inventory、反回滚、发布 ACK 和权限安全边界。状态和错误从权威 owner 投影，不虚构已连接或同步成功。
- 不泄露 source 原始路径、凭据、环境值、内部 command 或 token；原生 picker 在 Host 内完成。拒绝 reparse point/越界、重复文件、无效 frontmatter 和超出已有界限的输入。
- 优先使用已安装 shadcn/ui：`Breadcrumb`、`Card`、`Switch`、`DropdownMenu`、`Dialog`、`AlertDialog`、`Badge`、`Separator`、`Collapsible`、`InputGroup`、`Select`、`ToggleGroup`。新增前检查本地与官方 registry；不覆盖现有组件或重置 preset。
- 先写并运行失败的行为测试，再实现、复跑和执行作用域验证。所有临时数据使用隔离的测试根；不清理真实应用数据或用户进程。

## 当前基线与实施风险

1. `apps/desktop/src-tauri/src/plugins/manager.rs` 已可收集签名插件技能；`skills/manager.rs` 把插件与独立导入合并发布到 Agent。不能把它误写为全无功能，也不能机械删除运行快照。
2. `host/manifest.rs::VerifiedPluginManifest::verify_receipt` 当前要求 native；`opendesign-plugins/scripts/build_artifact.py` 要求 Provider，而 `generate_stable_view.py` 要求 native 和至少一个技能。三种类型都要改签名发行和校验，而不仅是 UI 分类。
3. Agent `params/skills/registry.py` 当前将启用状态按 skill ID/digest 持久化；Host 与 Agent 已有 revision/ACK 机制。新规则不能靠 UI 缓存补丁，也不能在 ACK 未知时盲目重发或声称原子成功。
4. `MyAssistant.tsx` 的 @ 候选仍使用 `useSkillCatalog`，后端 `params/middleware/factory.py` 对歧义技能引用显式拒绝。退役旧目录时必须保持候选过滤与冲突 fail-closed。
5. 用户工作树已有包括插件组件、Tauri 和 Agent 在内的未提交修改；计划中命名的文件必须保留原有修改。正式发布、真实 Provider、原生 WebView 与 fixture 是不同证据层。

## 跨任务契约和审阅重点

以下为实施目标的语义契约，最终 wire DTO 在 owner 处定义并生成；名字为计划内部命名，不允许再手写一套平行 schema。

- **身份：** `packageId` 由官方根 manifest 确定；本机新包由 Host 生成稳定、与官方不冲突的 ID；一次重新导入绑定既有 packageId。`skillId` 使用通过现有技能格式校验的 `SKILL.md` frontmatter `name`，同一包内重复名称直接拒绝。技能的稳定身份为 `(packageId, skillId)`，不得按展示名、目录顺序或 digest 猜测。跨包同名技能不得互相覆盖；@ 引用的歧义保持 fail-closed。
- **包投影：** 每包提供来源、安装状态、package revision、包启用意图、可选连接器描述和每项技能 `skillId`、摘要、启用意图及实际同步／可信状态。Frontend 无权修改原始路径和 Host state。
- **候选：** `capture` 返回不含路径的短期 opaque candidate token、完整候选摘要和可预览技能清单；`confirm` 必须匹配 token、摘要、目标包及预期 revision。仅已确认的 candidate 可提交；重读校验不允许选择后内容被替换。
- **提交与恢复：** 已确认包版本／开关记录是 Host 唯一持久权威；Agent 以单调 revision 验收包含启用意图的完整快照。新候选验证或确认失败不改已提交版本。提交／发布发生中断或 ACK 未知时只查询原 revision、摘要和 operation，进行有界 reconcile，不自动重新提交导入、不重放工程操作。UI 区分已提交待同步和已同步；不能声称旧版本仍是唯一生效版本，除非 Host 与 Agent 已确认。
- **运行可用性：** `effective = installed && packageEnabled && skillEnabled && trusted && agentAcknowledged`，这表达新 Run 准入；已捕获的 Run 不因编辑意图被改写。正式硬撤销及既有安全限制优先于该表达式。
- **审阅重点和对应测试：** 跨包同名与包内重复（任务 1、4、7）；导入后源目录变化及候选替换（任务 4）；ACK 丢失、进程重启与 revision 冲突（任务 5、6）；包停用期间新增／移除技能（任务 5）；用户源目录与 reparse point 路径安全（任务 4、10）。

## 文件与职责地图

| Owner | 主要位置 | 计划职责 |
| --- | --- | --- |
| 官方包 | `D:/AI/opendesign-plugins/plugins/`, `scripts/build_artifact.py`, `scripts/generate_stable_view.py`, `scripts/import_contracts.py`, `tests/` | 单一 manifest 身份、三类包构建、签名库存、候选市场和完整性验证 |
| Host 包与发行 | `apps/desktop/src-tauri/src/plugins/host/{manifest,types,installer}.rs`, `plugins/{manager,commands,presentation}.rs` | 类型识别、统一包记录、安装与更新、信任和只读投影 |
| Host 技能数据 | `apps/desktop/src-tauri/src/skills/{catalog,import,manager,snapshot,commands}.rs` | 将安全文件检查、私有候选与快照能力迁入统一包 owner；删除旧独立 catalog/commands，而不是删掉必要能力 |
| Agent | `apps/backend/agent-server/app/agent/params/skills/`, `app/control_api/skill_runtime.py`, `app/agent/params/middleware/factory.py` | 单一版本快照、启用投影、已冻结 Run、@ 引用 |
| Desktop | `apps/desktop/src/components/plugins/`, `src/hooks/use-plugin-lifecycle.ts`, `src/components/MyAssistant.tsx`, `src/lib/plugins/`, `src/lib/skills/`, `src/app/plugins/` | 单一包目录／详情、现有组件组合、包与技能操作以及聊天候选 |
| 契约与证明 | 各 owner 的 schema 导出脚本、`apps/desktop/scripts/generate-*-contracts.mjs`、两仓测试、`docs/status.md`、模块架构和 testing 文档 | 从权威 source 生成消费者，覆盖行为，准确记录证据等级 |

## 任务 0：冻结现状和删除边界

**文件／命令：** 两仓 `AGENTS.md` 及更近作用域说明、`git status --short`、相关 `git diff`；主仓 `docs/status.md`、`docs/architecture/plugin-delivery.md`、Desktop/Agent 架构和 `docs/development/testing.md`。

- [ ] 核实两个仓库分支、已跟踪和未跟踪文件，记录将触及的用户修改；不 stash、格式化或重置。
- [ ] 列出旧独立技能产品入口、状态根、内置资源、IPC permissions、builder／contract、测试和调用方；逐项标为“退役”“安全原语迁入统一 owner”或“Agent 运行能力保留”，标出精确路径和数据所有者。
- [ ] 仅以隔离 fixture 模拟旧应用数据及原始导入源目录，给出未来删除断言；未经用户请求不在计划阶段对真实数据执行删除。
- [ ] 对照现有已开启插件的运行中操作、审批恢复、签名／反回滚及聊天引用回归，记下现有 focused 命令和基线结果；环境缺失必须记录，不得假称通过。

## 任务 1：统一包身份、类型和签名契约

**文件：** 主仓 `apps/desktop/src-tauri/src/plugins/host/manifest.rs`, `host/types.rs`, `src/plugins/presentation.rs`, `src/plugins/commands.rs`, `tools/export_plugin_contract.rs`；`apps/desktop/src-tauri/tests/plugin_manifest.rs`, `plugin_contracts.rs`；独立仓 `scripts/import_contracts.py`, `tests/test_contract_import.py`。

**输入／输出：** 已验签根 manifest 与 inventory → Host 导出的单一 package DTO：包身份、来源、revision、可选 connector、稳定 skill ID 列表。签名发行变体明确区分 connector-bearing 和 skill-only；不能给 skill-only 塞假 Provider 或假 MCP。

- [ ] 增加失败测试：纯连接器、纯技能、混合包分别得到正确能力；无能力、缺失声明文件、同包重复 skill ID、跨包同名、未经 inventory 绑定的技能均拒绝或按约定隔离。
- [ ] 在 Host 权威 typed source 中表达可选连接器和技能列表；保持根 manifest 身份、发行版本、签名和 anti-rollback 的绑定。既有 connector receipt 仍应通过原语义校验；skill-only 走经过等强验证的发行变体，不放松校验。
- [ ] 导出 Host schema、生成 TypeScript consumer，再经独立仓 `scripts/import_contracts.py` 导入复制品；不手改 generated 文件或创造并行 reference schema。
- [ ] 从 `apps/desktop/src-tauri` 运行 `cargo test --test plugin_manifest`、`cargo test --test plugin_contracts`；从 `apps/desktop` 运行 `pnpm run check:plugin-contracts`；从独立仓运行 `python -B -m unittest discover -s tests -p test_contract_import.py -v`。不把未运行当通过。

## 任务 2：官方制品和市场支持三类包

**文件：** `D:/AI/opendesign-plugins/scripts/build_artifact.py`, `scripts/generate_stable_view.py`, `scripts/generate_marketplace.py`, 其签名／receipt 校验相关脚本，以及 `tests/test_artifact_binding.py`, `tests/test_marketplace_generation.py`、对应 fixtures；主仓 `plugins/host/installer.rs`, `tests/plugin_installer.rs`, `tests/plugin_catalog_trust.rs`。

**输入／输出：** 任务 1 的权威契约 → 三种可签名、可验证的候选制品与 inventory；现有正式 marketplace 不因开发任务自动更改。

- [ ] 添加失败 fixture：纯连接器无 `skills/` 可生成；纯技能无 Provider、native、配置 schema 或 tool preview 可生成；混合包两种内容均受同一个根及 inventory 绑定。空包、篡改 `SKILL.md`／资源、遗漏文件、目录越界、无效签名与相同版本不同摘要被拒绝。
- [ ] 按包能力调整 builder、portable stable view、receipt 和 Host installer：只对存在的组件施加对应约束；所有类型保留签名、来源、文件上限、反回滚与不可变版本要求。
- [ ] 用明确标记的合成 publisher 与独立测试目录运行 `python -B -m unittest discover -s tests -v`；运行 `cargo test --test plugin_installer`、`cargo test --test plugin_catalog_trust`。不改真实 `published/`，不签发／上传正式资产。

## 任务 3：包和技能偏好的权威模型

**文件：** 主仓 `apps/desktop/src-tauri/src/plugins/manager.rs`, `host/types.rs`, `commands.rs`，合适的现有事务记录模块；`tests/plugin_manager.rs`, `tests/plugin_lifecycle.rs` 及 manager 内部 focused tests。

**输入／输出：** 任务 1 包身份与已校验清单 → 单一可恢复包状态：package enabled、按 `(packageId, skillId)` 存储的独立启用意图、revision、可信与同步状态。

- [ ] 测试全开→关闭包→重启→开启包时技能偏好仍为原值；新增技能默认开启；停用包时新增技能不实际生效；技能移除后记录消失、随后同 ID 再出现默认开启。
- [ ] 测试冲突 revision、并发启停、重复操作 ID 和程序中断；旧 Run 持有资源时遵守现有维护门禁；一条写入不覆盖另一条较新的用户意图。
- [ ] 将包与技能意图置于单一版本化 package record；总开关只修改包意图，单技能只修改其意图。更新以稳定身份合并，不能根据相同 digest／显示名猜测身份。
- [ ] 运行 `cargo test --test plugin_manager`、`cargo test --test plugin_lifecycle` 及新测试对应的 `cargo test` 目标。

## 任务 4：本机单／多技能包候选与信任

**文件：** `apps/desktop/src-tauri/src/skills/import.rs`, `catalog.rs` 中现有安全检查，迁入 `src/plugins/` 的本机导入 owner；`src/plugins/commands.rs`, `src/lib.rs`, capabilities；`tests/skill_import.rs` 或替代为 `tests/plugin_local_import.rs`，相关 UI IPC 生成契约。

**接口：** `capture(targetPackageId?: PackageId) -> {candidateToken, digest, skills}`；`readCandidate(token, skillId) -> bounded Markdown`；`confirm(token, digest, expectedRevision) -> operation`；签名与错误类型由 Host owner 导出。这里是语义签名，具体 Rust DTO 从唯一 owner 生成。

- [ ] 测试直接包含 `SKILL.md` 的单目录和包含多个技能子目录的父目录；空目录、缺文件、重复 frontmatter name、超限文件、symlink/junction、相对路径逃逸均拒绝。
- [ ] 测试选择后改写源目录不改变冻结候选；候选摘要篡改、token 过期、错误 packageId 或过期 revision 无法确认。预览限制内容和字节数，普通 IPC 不含绝对路径。
- [ ] 测试整包确认一次；未确认不进入 Agent 快照。重新导入内容变化要求重新确认，不变沿用信任；确认前、取消、校验失败原版本及开关不变，用户原目录不被修改。
- [ ] 在统一包 owner 中复用已有原生 picker、内容快照与安全校验；候选只落隔离暂存，确认绑定完整内容摘要，成功后原子提交版本。重新导入目标由既有 packageId 确定，匹配规则使用任务 1/3。
- [ ] 运行 `cargo test --test plugin_local_import`（实现时创建该目标）、`cargo test --test skill_import`（退役前用于回归并改为统一测试）；运行 Host contract 导出检查与前端类型生成。

## 任务 5：Host 到 Agent 的快照与开关发布

**文件：** 主仓 `apps/desktop/src-tauri/src/skills/{snapshot,agent_connection,manager}.rs` 的现有发布能力及其迁入后的 `src/plugins/` owner；`plugins/manager.rs`；Agent `app/agent/params/skills/{registry,paths}.py`, `app/control_api/skill_runtime.py` 与相关 Pydantic schema 导出脚本。

**输入／输出：** 任务 3 已提交 package records → 经过认证的版本化完整技能快照；Agent 返回与 revision、内容绑定的 ACK。Agent 仅接收包内有效技能和相对路径／内容，不接收本机原路径。

- [ ] 添加 Agent/Host 联合测试：插件和本机包可共存；同名技能不覆盖；总开关与单项开关的组合、新增默认开启和删除清理均在 Agent 实际快照体现。
- [ ] 测试 ACK 丢失、Agent 不可用、重启、stale revision、相同 revision 不同摘要、关闭后再开启；只能只读核对和 reconcile 同一已提交状态，不重放用户写入、Provider 或工程操作。
- [ ] 消除 Agent 和 Host 两份互相独立的开关权威：Host record 提供 desired 配置，Agent 校验并持有当前已确认快照与运行时冻结结果。不得从旧独立技能记录读取或回退。
- [ ] 保留串行 writer、信任／签名重新校验和明确 ACK；Agent 未确认前 UI 表示待同步而非成功。按任务 3 实现包设置与实际有效状态分离。
- [ ] 从 Agent 目录运行 `uv run python -m pytest -q tests/integration/test_skill_runtime_control_api.py tests/integration/test_skill_runtime_restart.py`；从 Tauri 目录运行 `cargo test --test skill_agent_connection` 或替换后的对应测试；重新生成并检查 Agent OpenAPI 和 Rust consumer。

## 任务 6：冻结、维护和安全状态恢复

**文件：** `apps/backend/agent-server/app/agent/plugin_runtime/`, `app/agent/params/skills/registry.py`, `apps/desktop/src-tauri/src/plugins/manager.rs`，现有 plugin/skill integration tests。

- [ ] 测试 Run A 捕获旧技能后，用户关闭／更新包：A 仍使用冻结快照；新 Run B 按新状态准入。若真实硬撤销或现有安全限制发生，不得以冻结快照掩盖。
- [ ] 测试连接器维护被使用中资源阻挡、卸载被占用、更新与恢复竞争；未知结果保留 operation identity 和证据，不自动重试副作用。
- [ ] 测试候选已确认但提交或 ACK 期间断电：重启按任务 1/5 的 revision 和持久状态确认唯一结果，明确标识待同步／失败；不将确认前候选发布，也不猜测已经切换。
- [ ] 使用现有 ExecutionGate、journal、快照和认证通道接线，不为技能另建独立进程管理器；运行现有 plugin 与 skill restart/integration focused tests，并在 Agent 目录运行 `uv run python -m pytest -q tests/agent tests/test_langgraph_config.py tests/settings`。

## 任务 7：统一客户端、聊天引用和旧入口退役

**文件：** `apps/desktop/src/lib/plugins/{client,agent-client,e2e-client}.ts`, `src/lib/plugins/generated/`, `src/hooks/use-plugin-lifecycle.ts`, `src/hooks/use-skill-catalog.ts`, `src/components/MyAssistant.tsx`, `src/lib/skills/`, Agent `app/agent/params/middleware/factory.py` 及对应测试。

- [ ] 先写测试：聊天 @ 候选只出现已安装、包启用、技能启用、可信且 Agent 已确认的技能；包内技能可分别列出；跨包同名时不会选择错误技能或绕过歧义拒绝。
- [ ] 测试连接切换、旧响应晚到、同步失败和卸载后，旧候选不会继续使用；连接器候选仍要求工具权限和当前连接条件。
- [ ] 由统一包 client/hook 提供列表与技能投影，替换独立技能 catalog hook 和相关 consumers；保持一个 runtime provider，不复制 Agent state。按需调整 Agent 引用编码与校验，使用包限定身份，不改变用户文本协议而无对应契约与测试。
- [ ] 删除旧单技能 IPC、commands、capabilities、generated contracts、host-client 和测试中的生产调用；保留从权威 Agent source 生成的新协议。运行 `pnpm test -- --runInBand src/hooks src/components/__tests__/MyAssistant.test.tsx` 和对应 Agent middleware tests。

## 任务 8：目录和统一详情页面

**文件：** `apps/desktop/src/components/plugins/plugins/{plugins-page,plugin-detail,plugin-detail-dialog,plugin-item,plugin-actions,plugin-tools-panel,plugin-configuration-panel}.tsx`、`skills/{skills-page,skill-card,skill-detail-dialog,skill-file-preview}.tsx`、`src/app/plugins/`、对应 `__tests__/`。

- [ ] 测试三类包只出现在正确列表；卡片点开为页面非 Dialog；返回与面包屑分别回插件／技能列表；无效包及失败状态可返回。
- [ ] 测试左对齐顺序、图标／标题／简介、总开关、包菜单、连接器首行状态与菜单、按需设置、原权限区、技能数量与行、信息；未声明的区域不渲染。纯技能保留导入入口。
- [ ] 测试技能行打开 Markdown 弹窗，单项开关不触发行点击；包关闭时仍可看到保留的单项意图和不可用原因；无需自行实现开关、菜单、弹窗或面包屑。
- [ ] 基于 `components/ui/` 现有 Base Nova 组件组合页面；复用真实配置、工具权限、operation 进度及错误处理；官方／本机菜单依来源显示。可访问名称、键盘和窄窗口可用。
- [ ] 运行 `pnpm test -- --runInBand src/components/plugins`、`pnpm run typecheck`；对应修改文件运行 lint/format 检查，不格式化其他用户文件。

## 任务 9：本机导入 UI 和可信确认

**文件：** `apps/desktop/src/components/plugins/skills/` 或统一包详情旁的产品组件、`src/lib/plugins/client.ts`、`apps/desktop/tests/e2e/skill-catalog.spec.ts`、相关 Jest tests。

- [ ] 测试选择单／多技能候选时列出全部技能，确认前能逐项预览；未确认、取消、校验失败都没有产生有效安装；只需要对整个包确认一次。
- [ ] 测试重新导入时展示候选和旧版本保持可用；内容改变时重新确认，不变内容沿用信任；候选取消和失败不改已有包及技能开关。
- [ ] 用现有 `Dialog` / `AlertDialog`、`Button`、`Switch`、安全的 Markdown 呈现组合 UI；敏感路径不出现在页面／日志。异步期间取消、组件卸载和版本竞争必须丢弃过期响应。
- [ ] 运行本组件 focused Jest；运行 `pnpm exec playwright test tests/e2e/plugin-management.spec.ts tests/e2e/skill-catalog.spec.ts`，明确其为浏览器 fixture，不将其表述为原生 picker 已验证。

## 任务 10：移除旧实现与受控数据清理

**文件：** 任务 0 的逐项清单；`src-tauri/resources/skills/`、`src-tauri/tools/build_skill_catalog.rs` 及其注册、`src-tauri/src/skills/` 的旧独立 catalog/commands、旧 skill generated contracts、`apps/backend/agent-server/skills/` 内重复资源，以及引用它们的构建、文档和测试。具体删除以调用链及实际文件归属核实为准。

- [ ] 编写隔离数据根测试：旧应用管理的独立技能记录和副本被移除；用户导入源目录、插件统一包数据、项目文件和线程状态保持不变。恶意路径、junction 与非目标数据根必须拒绝。
- [ ] 按清单删除旧产品入口、builder、内置 catalog、permissions、默认打包资源和老协议；如果某个文件包含仍需复用的安全检查或 Agent 发布能力，先迁入统一 owner 后删除旧路径。
- [ ] 对真实旧应用托管数据的删除限定到 Host 解析出的受保护应用数据根及已核对的旧独立技能路径；在实施阶段记录确切目标和删除结果，不触及用户原始源目录。不得新增兼容分支或迁移脚本。
- [ ] 搜索 `list_skills`、`install_skill`、`uninstall_skill`、`pick_skill_folder`、`confirm_local_skill_trust`、`useSkillCatalog`、`build_skill_catalog`、`resources/skills` 的活跃引用，逐条解释或删除；新统一命令和 Agent 运行概念不因关键词被误删。
- [ ] 运行对应 Rust、Agent、Frontend tests，检查 installer 资源与 generated capability；无旧目录／入口的负例必须在真实启动及重启路径中验证，不能只做文本搜索。

## 任务 11：端到端、文档和最终门禁

**文件：** `apps/desktop/tests/e2e/plugin-management.spec.ts`, `skill-catalog.spec.ts`, 新的隔离 native 验收清单；`docs/status.md`, `docs/architecture/plugin-delivery.md`, `apps/desktop/docs/{architecture,frontend-engineering,tauri-engineering}.md`, `apps/backend/agent-server/docs/architecture.md`, `docs/development/testing.md`；独立仓相关 README/架构和 tests。

- [ ] 浏览器 fixture 覆盖三类包、面包屑、操作菜单、设置条件、权限、技能预览、总／单开关、更新／失败、本机确认和取消；截图核对左对齐、窄窗口、溢出和实际交互。
- [ ] 在隔离 app data、隔离 Agent 与合成包上运行真实 Tauri WebView：原生 picker 的单／多目录、确认信任、重新导入、取消、重启、开关恢复、旧数据清理和源目录保留；单独列出不可运行项。
- [ ] 两仓各运行其作用域全量命令：插件仓 `python -B -m unittest discover -s tests -v`；Agent `uv run python -m pytest -q`；Tauri `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test`, `cargo check`；Desktop `pnpm run typecheck`, `pnpm test`, `pnpm run lint`, `pnpm run format:check`, `pnpm run build`, `pnpm run test:e2e`, `pnpm run test:e2e:browser`。任何失败记录真实退出码与归属。
- [ ] 更新当前架构、状态、配置、测试及契约生成指南；在根运行 `pwsh -NoProfile -File scripts/check-docs.ps1` 和受影响路径 `git diff --check`；代码修改后运行 `graphify update .`，保护已有 graph 变更。
- [ ] 最终分别列出 deterministic tests、浏览器 fixture、原生 Tauri、真实 Provider/工程软件、正式签名和 installer 证据。真实 Provider、正式市场变更及发布只在其前提与授权满足后执行；未执行不写成已完成。

## 设计覆盖与执行顺序

依赖顺序为 **0 → 1 → 2/3 → 4 → 5 → 6/7 → 8/9 → 10 → 11**；全部由当前执行者顺序完成。任务 2 和 3 虽可独立设计，也不使用子智能体并行。不能只交付 8/9 的展示而宣称统一体系完成；不能在 4/5/7 接通前提前移除仍被依赖的技能执行能力。实施时如果官方包变体的现行发行约束无法安全扩展，先修订本计划的契约及验收，不用临时弱化签名或创建假的 Provider。
