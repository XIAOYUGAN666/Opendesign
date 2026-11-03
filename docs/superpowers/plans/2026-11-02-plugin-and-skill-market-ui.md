# 插件与技能市场 UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 使用现有 shadcn/Base UI、React/Next.js 与 Tauri 技术栈，将已讨论的插件与技能市场设计落实为真实生命周期驱动、反馈统一、可验证的 Desktop UI。

**Architecture:** 沿用一个官方签名市场、现有 PluginRuntimeProvider、Host 安装/凭据 owner 与 Agent 工具权限 owner。先补齐技能包操作和展示元数据契约，再让列表、分类和详情消费同一安全投影；共享卡片、操作呈现、tokens 和 Toast，不引入第二个 runtime、市场或安装 store。工具权限和本机技能导入继续使用当前协议，修改其呈现与组合。

**Tech Stack:** 当前锁定的 React 19、Next.js App Router 静态导出、TypeScript、Tailwind CSS v4、shadcn base-nova、Base UI、Lucide、next-themes、Tauri 2/Rust、现有 typed/runtime-validated IPC；Jest/Testing Library、Playwright、Rust tests。

**Spec:** [插件与技能市场 UI 设计规格](../specs/2026-11-02-plugin-and-skill-market-ui-design.md)。知识库反馈参照该规格 §1.1 与知识库规格 §12.2。

状态：已按用户授权在当前分支、当前会话执行；不用子智能体。各步骤的完成标记代表实施及对应证据记录，条件性原生／live 项的限制见 Task 11 执行记录，不代表生产发布认证。

## Global Constraints

- 首页标题固定为 **插件**，说明固定为 **发现和管理插件与技能，扩展智能体的能力。** 切换类型不改文案。
- 只有当前官方签名市场；插件可包含 connector 和技能，纯技能包进入技能列表，包内技能不重复成为市场条目。
- 类型筛选为“插件／技能”；安装筛选为“发现／已安装”；删除“已运行／运行中”。首个实际分类为“工程设计”，不捏造其他分类。
- Frontend 只呈现状态并提交意图；Host 拥有安装、更新、取消、清理、凭据和连接；Agent 拥有实际工具目录与权限；Connector 拥有软件 API。
- 继续使用 Rust/Pydantic 权威类型生成契约并验证边界；不手改生成文件，不从前端直接执行 process、MCP tool 或工程操作。
- 保持 `output: export`；不引入 Node server、Server Actions、Route Handlers、Vercel 部署或服务端缓存。保留应用字体、next-themes 和 OpenDesign 品牌。
- 优先复用已安装 shadcn/Base UI。新增组件先核对源码、官方文档和 CLI 预览；不重建菜单键盘行为、不搬入原型双 React、计时器、DOM 补丁或状态预览工具栏。
- 主题修改由现有 tokens owner 管理；不能为深灰选中框修改全局 `primary`。同时覆盖浅/深主题和知识库共享反馈。
- 安装不自动启用；技能已安装后的业务状态只有“已启用／已停用”；下载百分比不等于安装完成，凭据存在/MCP ready 不等于软件连接。
- 取消只清理本次操作拥有的临时资源；更新失败/取消保留原安装和启用偏好；不删除共享缓存、用户源码、项目、凭据或其他操作内容。
- API Key 不回读、不进入缓存、URL、日志或持久化 WebView state；已配置时留空保留旧值，不隐式删除。
- 所有无关工作区改动属于用户。执行开始重新检查 `git status --short`；本计划写作时已有知识库测试、`next-env.d.ts`、`tsconfig.json` 改动，不能覆盖或连带提交。
- 知识库和共享 `globals.css`、Button、Select、Dialog、Toast、Design System 也存在并行改动；Task 4 开始必须重读这些当前文件及知识库最新结果，复用已经落地的共同样式，只补差距，不能照旧快照覆盖或建立第二套反馈。
- 下文路径默认相对仓库根；Frontend 命令在 `apps/desktop` 执行，Rust 命令在 `apps/desktop/src-tauri` 执行。各 Task 的提交只包含列明且实际修改的文件，提交前审阅 staged diff。

## Review Focus

1. **取消与提交同时完成、清理失败、更新中断**：以 Host 终态为准；不将成功覆盖为取消，不把未知状态还原为加号；旧版本和其他包保持可用。由 Task 1、2 测试。
2. **切页、重连、刷新及迟到事件交错**：同一操作不重启、不重复订阅；旧 generation/revision/digest 的响应不覆盖新结果，失败不写成成功缓存。由 Task 5 测试。
3. **长列表中的吸顶、下拉菜单与嵌套 Dialog**：菜单不被下一组遮挡，页面标题不穿透 Dialog，Toast 在 Dialog 上方，滚动条不使布局跳动。由 Task 4、9、11 测试。
4. **缺少/撤销/不兼容的包和长短混合内容**：类型/类别不凭空猜测，卡片对齐，技能不出现连接状态，权限不因过期 fingerprint 意外允许。由 Task 3、7、9 测试。
5. **凭据已配置留空、本机候选取消和操作未知结果**：空保存不写/删 secret，取消候选不取消安装，未知提交先 reconcile，关闭 Dialog 不停止后台操作。由 Task 8、10 测试。

## 文件组织与依赖

| 文件或目录                                                                                                                                                    | 本次职责                                                                            |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| `apps/desktop/src-tauri/src/plugins/{operation,manager,local_skill_package,commands,presentation}.rs`                                                         | 继续拥有 Host 操作日志、取消清理、技能安装事务及安全展示元数据；不另建 Host runtime |
| `apps/desktop/src-tauri/tools/export_plugin_contract.rs`、`apps/desktop/scripts/generate-plugin-contracts.mjs`、`src/lib/plugins/generated/host-contract.v3*` | 从 Rust 导出，生成 TS/schema；按实际类型依赖更新 exporter                           |
| `apps/desktop/src/lib/plugins/{client,local-packages}.ts`                                                                                                     | 现有 IPC adapter 与 runtime validation；技能操作改用 Host 句柄                      |
| 新建 `apps/desktop/src/lib/plugins/catalog-model.ts`、`catalog-cache.ts`                                                                                      | 纯展示映射与查询缓存；不拥有安装/权限权威状态                                       |
| 新建 `apps/desktop/src/components/plugins/catalog-header.tsx`、`catalog-card.tsx`、`catalog-skeleton.tsx`                                                     | 两类型确实共用的页头、卡片、对应骨架；继续组合官方组件                              |
| `apps/desktop/src/components/plugins/catalog-nav.tsx`、`plugins/*`、`skills/*`、`src/hooks/use-plugin-lifecycle.ts`                                           | 在原 owner 中改导航、运行投影、详情、配置、工具及技能组合                           |
| `apps/desktop/src/components/ui/{button,toast,select,dropdown-menu}.tsx`、`src/app/globals.css`                                                               | 已安装组件的公开 variant/slot 与共享主题；只修改本任务需要的职责                    |
| `apps/desktop/src/app/plugins/{layout,page}.tsx`、`skills/page.tsx`                                                                                           | 静态路由组合，保留既有 `?package=` 详情入口，不承载业务状态                         |
| 就近 `__tests__`、`apps/desktop/src-tauri/tests/plugin_*.rs`、`apps/desktop/tests/e2e/plugin-management.spec.ts`                                              | 各 owner 测试，浏览器渲染和独立 native 验收                                         |

依赖顺序：Task 1 → 2；Task 3 独立核验已有元数据；Task 4 提供基础样式；Task 5 消费 1–3；Task 6 消费 3–5；Task 7 消费 4–6；Task 8、10 消费 5、7；Task 9 消费 4；Task 11 汇总验收。它们是同一功能的交付切片，不拆成互不关联的市场/安装项目。

执行前读取根、Desktop、Frontend/Tauri 适用 AGENTS，Desktop 架构、Frontend/Tauri 工程规范、Design System、plugin-delivery 和测试文档；核对目标架构的 owner 方向。按执行 skill 选择隔离方式，不挪走用户改动。每个 Task 开始确认前置接口已生成并通过该 Task 所列测试。

## Task 1：核实并补齐 Host 取消、清理及更新事务

**Files:** Modify `apps/desktop/src-tauri/src/plugins/operation.rs`、`manager.rs`；必要时修改既有下载/installer owner。Test `apps/desktop/src-tauri/tests/plugin_maintenance.rs`、`plugin_installer.rs`、`plugin_download.rs`。

**Interfaces:** Consumes 现有 `PluginOperationV3`、`PluginOperationKindV2`、`PluginOperationStateV2` 和安装 journal。Produces 保持现有 `cancel_operation(&self, operation_id: uuid::Uuid) -> Result<PluginOperationV3, PluginError>` 外部语义；查询/订阅仍返回同一 operation ID 的递增 revision。取消请求只记录意图，`Cancelled` 必须发生在受控清理确认后。

- [x] **先写回归测试**：在上述 fixtures 中增加 `cancel_before_publish_preserves_installed_release`、`publish_wins_cancel_race`、`cleanup_failure_does_not_report_cancelled`、`cancel_one_package_keeps_other_operation`、`restart_reconciles_pending_operation`。断言具体结果：`assert_eq!(after.version, before.version)`；取消前后旧 digest/启用偏好不变；提交胜出为 `Succeeded`；清理失败不是 `Cancelled`；别的 operation ID、文件和 revision 不变。
- [x] **运行定位失败**：`cargo test --test plugin_maintenance --test plugin_installer --test plugin_download`。缺失路径应在上述新断言失败；已满足的断言保留为回归，不人为改坏代码制造失败。记录现有行为与缺口。
- [x] **最小补齐 owner**：发布前检查取消，发布后按 journal 的实际结果结算；`can_cancel=false` 的阶段不能接受可兑现的取消。删除前校验资源属于该 operation，保留共享已验证资源与旧安装；恢复/清理失败沿现有安全 error/recovery 路径呈现，不新造前端终态。网络总长度未知则保留 `bytes_total=None`，不生成百分比。
- [x] **重跑验证**：上述 Rust target 全通过；新增验证不同阶段取消与进程恢复的记录中没有 secret/raw path 暴露。若须新增安全结果字段，只在 Rust owner 定义并由生成流程输出，不在 TS 先补枚举。
- [x] **提交此切片**：审阅 `git diff --check` 和精确 staged diff，按实际修改文件提交 `fix: settle plugin cancellation at transaction boundaries`。

## Task 2：让官方技能安装/更新获得真实 Host operation

**Files:** Modify `apps/desktop/src-tauri/src/plugins/{manager,operation,local_skill_package,commands}.rs`、`src/lib.rs`、`build.rs`、`capabilities/default.json`、必要的 exporter、`apps/desktop/src/lib/plugins/local-packages.ts`、`src/components/plugins/skills/local-packages-page.tsx`；Generate `apps/desktop/src-tauri/permissions/autogenerated/list_official_skill_operations.toml`、`apps/desktop/src/lib/plugins/generated/host-contract.v3.ts`、`.schema.json`。Create test `apps/desktop/src-tauri/tests/plugin_skill_operations.rs`；Modify `apps/desktop/src/lib/plugins/__tests__/local-packages.test.ts` 及现有技能页面测试。

**Interfaces:** Consumes Task 1 的统一操作 registry 和现有 `stage_official` / `commit_official` 信任链。Produces `LocalPackagesClient.installOfficial(packageId: string): Promise<PluginOperationV3>`、`updateOfficial(packageId: string, expectedRevision: number): Promise<PluginOperationV3>`、`listOperations(): Promise<PluginOperationV3[]>`。后者使用 Rust command `list_official_skill_operations`，从同一 registry 有界投影官方技能操作，沿既有最多 32 条记录策略，不返回内部 target/path。操作读取/取消/订阅共用 `PluginHostClient.getOperation(operationId)`、`cancelOperation(operationId)`、`subscribeOperations(...)`。成功后重新 `list()` 读取 `LocalPackageView`；不再将调用返回视为 `LocalCommitResult`。本机 `confirm(...)` 与 `cancel(token)` 原义不变。

- [x] **先写测试**：`official_skill_install_returns_operation_before_commit` 断言返回的是 Host ID/queued-or-running，终态前 list 没有新安装；`skill_update_cancel_preserves_previous_digest`、`skill_commit_requires_current_market_authority`、`skill_recovery_does_not_duplicate_commit`、`skill_does_not_auto_enable`。丢失命令返回/重启后 `listOperations()` 仍找得到相同 Host ID，不重复创建操作；结果不包含 connector-only 操作和内部 target/path。TS 断言 `expect(result.operationId).toBe(hostId)`，非法 operation/event 被 runtime validator 拒绝，候选 `cancel(token)` 不调用 operation cancel。
- [x] **运行定位失败**：`cargo test --test plugin_skill_operations` 与 `pnpm exec jest --runInBand --runTestsByPath src/lib/plugins/__tests__/local-packages.test.ts src/components/plugins/__tests__/local-packages-page.test.tsx`。预期新接口和异步阶段断言失败，保留现有信任测试。
- [x] **实现窄扩展**：官方技能 commands 仍接现有 package/revision 请求，但返回生成的 operation DTO；后台任务由现有 Host manager 持有。内部持久化 target 使用 connector/official-skill 判别分支，将签名身份、digest、revision 和旧安装恢复信息纳入 journal；不维护第二套日志或前端假 ID。同步 staging/verification 使用受控阻塞任务，真实阶段间处理取消；没有网络字节的阶段显示不确定进度，不伪装下载。提交前重新校验市场授权。查询/取消通过同一 registry 路由，保持每包互斥；相同目标的进行中请求返回原句柄，不重复提交。新增窄 list command 登记 composition root/build permissions，只授予原 main-window local capability；重启和丢失返回用该查询对账。更新不先卸载。
- [x] **生成并验证**：`pnpm run generate:plugin-contracts`、`pnpm run check:plugin-contracts`；重跑本 Task 测试和 `cargo test --test plugin_local_import --test plugin_catalog_trust`。同步迁移所有返回值调用方及 fixture，避免两套新旧接口并存；非终态/未知同步结果经重读/reconcile，不直接报可用。
- [x] **提交此切片**：只提交 owner、adapter、生成产物和相应测试，`feat: expose host operations for official skill installation`。

## Task 3：统一包展示投影与分类元数据

**Files:** Modify `apps/desktop/src-tauri/src/plugins/presentation.rs`、`local_skill_package.rs`、`manager.rs` 及生成 contract；Create `apps/desktop/src/lib/plugins/catalog-model.ts`、`__tests__/catalog-model.test.ts`。Test `apps/desktop/src-tauri/tests/plugin_presentation.rs`、`plugin_catalog_trust.rs`。

**Interfaces:** Consumes `PluginViewV3`、`AvailableSkillPackageView`、`LocalPackageView` 与验证后的市场 category。Produces UI-only `CatalogKind = "plugin" | "skill"`；`CatalogEntry = {kind:"plugin"; plugin:PluginViewV3} | {kind:"skill"; available:AvailableSkillPackageView|null; installed:LocalPackageView|null}`（技能两来源不得同时为 null）；`buildCatalogEntries(plugins: readonly PluginViewV3[], available: readonly AvailableSkillPackageView[], installed: readonly LocalPackageView[]): readonly CatalogEntry[]`；`getCatalogCategory(entry: CatalogEntry): string | null`。技能展示 DTO 增加 Rust-owned optional category，从已验证元数据投影，不从包名推断。

- [x] **先写测试**：`bundled_skills_do_not_duplicate_connector_package`、`pure_skill_package_appears_once`、`unknown_category_is_not_engineering_by_default`、`revoked_market_item_is_not_discoverable`。断言 `expect(entries.filter(hasTargetId)).toHaveLength(1)`、未知分类为 `null`，未知/无效市场字段不能使包变为可安装。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/lib/plugins/__tests__/catalog-model.test.ts` 和 `cargo test --test plugin_presentation --test plugin_catalog_trust`。预期缺失映射/技能 category 的断言失败。
- [x] **实现投影**：包成员/信任仍由 Host 定义。复用签名市场已有 `Engineering Design` 标识，中文 label “工程设计”和说明“用于工程设计与分析的插件和技能。”作为集中展示文案，不作为安装授权或分类成员表；未知标识保留安全文本，无分类不强归工程。若官方技能来源确无 category，就在已有签名元数据 owner 补齐后再展示分类，不给 UI 写静态 packageId 映射。任何外仓元数据调整先读其 AGENTS，并单列生成/签名变更；本计划不授权发布远端 release，也不阻塞已有插件分类交付。
- [x] **生成并验证**：重跑上述测试与 `pnpm run generate:plugin-contracts` / `pnpm run check:plugin-contracts`；检查插件 fallback 不能盖过真实 metadata。技能未分类时仍在“所有类别”可见，分类结果不捏造。
- [x] **提交此切片**：`feat: project unified catalog entries from verified package metadata`；提交范围仅上述实际变更及生成产物。

## Task 4：共享 tokens、反馈和弹层角色

**Files:** Modify `apps/desktop/src/app/globals.css`、`src/components/ui/button.tsx`、`toast.tsx`，按需要修改 `select.tsx` / `dropdown-menu.tsx` 的公开 positioner 样式；复用当前根 Toaster 安装点，不再嵌套 Provider。Create test `apps/desktop/src/components/ui/__tests__/catalog-feedback.test.tsx`；后续渲染断言放 Task 11。

**Interfaces:** Consumes 当前 `toast` / `Toaster`、Button variant 和 Base UI Portal API。Produces 既有 `toast.add/update/close` 协议不变；新增 Button `soft-selected` variant（供路径与说明按钮）及主题 token `selection-surface/selection-foreground`、`catalog-card-hover-border/catalog-card-hover-shadow`、`layer-sticky/layer-menu/layer-dialog/layer-toast`，在 `:root/.dark/@theme inline` 同源定义。不创建插件专属 Toast manager。

- [x] **先写测试**：`operation_feedback_updates_same_id` 断言同一 loading ID 更新为 success/error 而非新增，两个操作保留两个 ID；`shared_toaster_has_one_provider` 断言知识库/插件切换不增加 provider；loading 不自动消失，成功 3600ms、错误 6000ms。补层级/焦点用例到 E2E，避免 jsdom 假装验证几何。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/components/ui/__tests__/catalog-feedback.test.tsx`。新 variant/反馈边界尚缺时应失败；官方 manager API 按已安装源码核对，不猜测参数。
- [x] **实现主题与公开 slot**：浅色 selected `#525252`，深色有成对对比色；卡片 hover border `#a9b8e8`、shadow `0 3px 12px #1c366409`。Toast top-center 32px、宽 `min(360px, calc(100vw - 32px))`、min-height 50px、padding 13px 14px、gap 10px、radius 9px、icon 17px/close 13px；折叠 3 层、展开最多 5 层，新消息在前。基础层角色顺序 page < sticky < menu < dialog < toast，页面建立局部 isolation；Base UI positioner 自身消费角色。保持 Dialog 内部菜单可在 Dialog 上方，不能只给 popup 加 z-index。
- [x] **验证共享边界**：本 Task Jest 通过；记录 Task 11 必验知识库/插件同位置尺寸、Dialog 上 Toast、减弱动画和键盘焦点。设计系统登记新增语义，不改全局 primary、不批量重生成 registry 文件。
- [x] **提交此切片**：`feat: unify catalog interaction and feedback tokens`；包含必要 Design System 说明及精确 UI 文件。

## Task 5：扩展原运行投影，统一查询缓存与操作反馈

**Files:** Modify `apps/desktop/src/hooks/use-plugin-lifecycle.ts`、`src/components/plugins/plugins/plugin-runtime-provider.tsx`；Create `apps/desktop/src/lib/plugins/catalog-cache.ts`、`__tests__/catalog-cache.test.ts`；Extend hook tests（就近 `src/hooks/__tests__/use-plugin-lifecycle.test.tsx`，不存在则创建）。

**Interfaces:** Consumes Task 2 的真实操作和 Task 3 DTO、现有 `registerOperation`、`cancelOperation`、`runQuickAction`。Produces `CatalogResourceKey = {scope:string;source:string;packageId:string|null;revision:number|null;digest:string|null;resource:"catalog"|"detail"|"skillContent"|"tools";identity:string}`；`createCatalogCache(): {peek<T>(key:CatalogResourceKey):T|undefined; read<T>(key:CatalogResourceKey,load:()=>Promise<T>):Promise<T>; invalidate(predicate:(key:CatalogResourceKey)=>boolean):void; clear():void}`。cache 仅由既有 provider 一次创建；scope 来自当前 Host/Agent 生命周期身份，identity 为真实连接/fingerprint 或相应来源身份。

- [x] **先写测试**：同 key 并发 `expect(load).toHaveBeenCalledTimes(1)`；generation 变化/卸载/更新后旧 Promise resolve 不可写回；失败后 `peek` 无成功值且下次可重试；cached revisit 首帧有数据并可背景校验。`operation_survives_route_change` 断言只安装一次/只订阅一次、晚到低 revision 无效；`two_targets_keep_separate_feedback` 断言 Toast ID 与 operation ID 对应且互不覆盖。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/lib/plugins/__tests__/catalog-cache.test.ts src/hooks/__tests__/use-plugin-lifecycle.test.tsx`。预期缓存/技能投影缺失断言失败，不替换现有 race 断言。
- [x] **实现内存投影**：延伸当前 provider/hook 的单订阅和 read-token 防迟到机制；并行读取独立目录和技能 `listOperations()`，按 owner identity 去重。技能和 connector 操作共用原操作 map；技能终态重读技能 list，不调用 connector-only `get(packageId)`。缓存销毁/invalidate 递增内部 epoch，迟到结果不落盘；包变更按 source/package/revision/digest 失效，工具缓存另受 Agent 连接/fingerprint 约束。禁止缓存 configuration 输入、secret、路径和错误作为成功值。实际同步成功后才反馈，未知结果保留安全状态与恢复动作。
- [x] **重跑验证**：上述测试及 `src/components/plugins/__tests__/plugin-action-concurrency.test.tsx`、`plugin-preference-conflict.test.tsx`；严格模式 mount/unmount 无泄漏。确认不因卡片/详情切换创建第二个 runtime 或重复后台操作。
- [x] **提交此切片**：`feat: share catalog queries and host operation projections`。

## Task 6：统一首页工具栏、分类页和首访骨架

**Files:** Create `apps/desktop/src/components/plugins/catalog-header.tsx`、`catalog-skeleton.tsx`；Modify `catalog-nav.tsx`、`plugins/plugins-page.tsx`、`skills/local-packages-page.tsx` 及 `src/app/plugins/layout.tsx` / 对应 page 的组合。Extend `src/components/plugins/__tests__/plugins-page.test.tsx`、`local-packages-page.test.tsx`；Create `catalog-navigation.test.tsx`。

**Interfaces:** Consumes Task 3 entries 和 Task 5 cache。Produces `CatalogHeader(props: {kind:CatalogKind;view:"discover"|"installed";search:string;category:string|null;onSearch:(value:string)=>void;onViewChange:(value:"discover"|"installed")=>void;onKindChange:(value:CatalogKind)=>void;onCategoryChange:(value:string|null)=>void;onRefresh:()=>void;onUpload:()=>void;refreshing:boolean}): React.JSX.Element`；`CatalogSkeleton({variant}:{variant:"list"|"category"|"detail"}): React.JSX.Element`。分类/详情使用现有静态 route + 校验后的 `?category=` / `?package=`，安装维度用 `?view=installed`；不创建动态服务器路由。

- [x] **先写测试**：固定标题/说明；类型切换保留 installed、清空搜索/类别；搜索 trim+casefold 只匹配当前类型 name/description；分类、搜索、installed 取交集。断言 `expect(screen.queryByText("已运行")).not.toBeInTheDocument()`；添加只有“上传技能”。类别名称/箭头均能进入；未知 query 不打开任意对象；分类返回保留 view；冷缓存有对应 skeleton，命中缓存无 skeleton。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/components/plugins/__tests__/plugins-page.test.tsx src/components/plugins/__tests__/local-packages-page.test.tsx src/components/plugins/__tests__/catalog-navigation.test.tsx`。
- [x] **实现页面组合**：首页第一排左标题说明，右搜索/刷新/添加；第二排两个独立 ToggleGroup，中间 Separator，右侧 Select。所有类别单独组并留白/浅分隔，选中打勾、内部滚动。分类只显示固定 breadcrumb、分类名/说明及搜索/刷新，不显示首页添加和筛选排。主内容居中且有最大宽度，正文滚动容器 `scrollbar-gutter: stable`，固定路径壳层预留同宽 gutter；Dialog 内滚动也保留 gutter，不用出现滚动条后再移动整页的脚本。沿 spec 冻结基准确认间距。skeleton 使用官方 Skeleton+共享 shimmer，对应列表/分类/详情结构，`aria-busy` 和 reduced-motion；等待真实请求，不用固定延迟控制首访。
- [x] **重跑验证**：上述测试通过，TypeScript 检查 route composition；键盘可操作两个选择维度且不意外取消选择，empty/error 有重试。移除旧顶部二级导航，保持现有详情链接能恢复，不增加历史 runtime 兼容分支。
- [x] **提交此切片**：`feat: unify plugin and skill catalog navigation`。

## Task 7：统一卡片、安装进度及可取消动作

**Files:** Create `apps/desktop/src/components/plugins/catalog-card.tsx`；Modify `plugins/plugin-item.tsx`、`plugins/plugin-operation-progress.tsx`、`plugins/plugin-actions.tsx` 与技能列表组合。Create `__tests__/catalog-card.test.tsx`；Extend `__tests__/plugin-operation-progress.test.tsx`、`plugin-action-concurrency.test.tsx`。

**Interfaces:** Consumes `CatalogEntry`、`PluginOperationV3` 和原运行投影。Produces `CatalogCard(props:{entry:CatalogEntry;operation:PluginOperationV3|null;busy:boolean;onOpen:()=>void;onInstall:()=>void;onCancel:()=>void;onUninstall:()=>void}): React.JSX.Element`。管理调用 `onOpen`；状态映射集中在 `catalog-model.ts`，技能 enabled/disabled 与操作阶段分开。

- [x] **先写测试**：加号点击 `expect(onInstall).toHaveBeenCalledTimes(1)` 且 `expect(onOpen).not.toHaveBeenCalled()`；卡片正文进入详情。已安装 hover/focus 显示更多，管理在上、Separator、红色卸载在下；菜单开着卡片继续高亮；触屏有可发现入口。`canCancel=false` 不提供有效取消；cancelRequested 显示取消中直到 Host 确认；未知失败有恢复入口。技能已安装状态断言只含“已启用/已停用”，撤销/不可用说明独立。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/components/plugins/__tests__/catalog-card.test.tsx src/components/plugins/__tests__/plugin-operation-progress.test.tsx src/components/plugins/__tests__/plugin-action-concurrency.test.tsx`。
- [x] **实现相同框架**：104px 基准高度、18px padding、12px gap/radius、36px 图标；说明固定两行 40px 区域，最多两行省略。插件使用原静态资源；技能统一 Boxes。右槽对齐卡片垂直中点，所有动作图标 22px/1.8 stroke、36px 命中区、主题 foreground，不只改加号。installed 名称右有点+≤3字说明。正文与动作平级命中区，不嵌套按钮；hover/focus/pressed/menu-open 使用 Task 4 tokens，不产生持久选择或布局偏移。
- [x] **验证状态分支**：有真实总量才用 Progress 显示百分比，下方进度条在安装/更新中展示；总量未知则阶段/不确定动画，下载 100% 仍可校验/发布。悬停或聚焦操作按钮变取消，触屏可达；成功后才显示勾，失败 Toast+重试，不重置 Host 未确认状态。上述测试通过；几何/图标尺寸由 Task 11 实测。
- [x] **提交此切片**：`feat: share catalog cards and cancellable operation presentation`。

## Task 8：重组插件详情、连接菜单和安全设置

**Files:** Modify `apps/desktop/src/components/plugins/plugins/{plugin-detail-page,plugin-detail,plugin-actions,plugin-configuration-panel,plugin-presentation}.tsx` 及 `plugin-detail-types.ts`（如 props 需要）。Extend `__tests__/plugin-detail.test.tsx`、`plugin-configuration.test.tsx`、`plugin-connection-status.test.tsx`、`rhino-detail.test.tsx`。

**Interfaces:** Consumes Task 5 运行投影、Task 7 进度呈现；保留 `PluginDetailPage` 的 `ComponentProps<typeof PluginDetail> & {readonly onClose:()=>void}` 接口。连接仍调用现有 `PluginHostClient.connect(request): Promise<PluginViewV3>`，设置沿现有 `getConfiguration/setConfiguration/setSecret`，不增加读旧凭据接口。

- [x] **先写测试**：未安装只有“+ 安装”，无 switch/更多；安装后 unlabeled switch 有可访问名；软件状态与真实 lastVerifiedAt 在名称后。菜单顺序更新/重新连接/设置/分隔/卸载；重新连接关闭菜单、更多槽 loading、同包互斥，disabled 包不会被 connect 自动启用。已配置留空保存 `expect(client.setSecret).not.toHaveBeenCalled()`、`expect(client.deleteSecret).not.toHaveBeenCalled()`；未配置空值禁用；提交/关闭后输入清空，错误无 secret。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/components/plugins/__tests__/plugin-detail.test.tsx src/components/plugins/__tests__/plugin-configuration.test.tsx src/components/plugins/__tests__/plugin-connection-status.test.tsx src/components/plugins/__tests__/rhino-detail.test.tsx`。
- [x] **实现详情组合**：删除“软件连接”区及宽 API Key 按钮；固定 breadcrumb 在滚动容器外，只有返回文字使用 soft-selected variant。名称后点/短文案/连接时间只读 Host connection fields；错误进 Toast，不把 presence 当 connected。设置仅在该包 schema 支持时可见；Dialog 宽约 560px，已配置 placeholder“留空以继续使用已保存的 API Key”，未配置“输入 API Key”；已配置空保存合法并提示“设置已保存”，不写/删 secret，新值写入后重读 Host。
- [x] **验证更新/卸载语义**：更新复用安装进度/取消模板，latest 显示无可用更新，不假跑进度；安装/更新结束后沿 Host 重读，未安装不启用。switch 没有“启用插件”可见文字，由 Toast 提示插件启用/停用；不声称启动外部 RFEM。卸载提交现有意图，不额外加确认，不调用 purge/删凭据，busy/未知/active-run 错误保留恢复状态。上述测试通过，旧软件设置和安全链接行为保留。
- [x] **提交此切片**：`feat: align plugin detail actions and credential settings`。

## Task 9：调整工具分组呈现，保留完整权限语义

**Files:** Modify `apps/desktop/src/components/plugins/plugins/plugin-tools-panel.tsx`；仅在公开 slot 确有缺口时修改现有 `ui/select.tsx`。Extend `apps/desktop/src/components/plugins/__tests__/plugin-tools.test.tsx`、`plugin-preference-conflict.test.tsx`；Extend E2E `plugin-management.spec.ts` 的 tools 场景。

**Interfaces:** Consumes 原面板 props、`components["schemas"]["PluginToolsV2"]`、`PreferenceResponseV2`、`ToolPreferenceV2`；现有单项/整组提交签名不变。Produces 同一 `PluginToolsPanel`，不新增工具/偏好 DTO；只用 `readOnlyHint === true` 分组，mixed 为计算摘要不是 permission 选项。

- [x] **先写测试**：折叠组有数量/右箭头，展开无数量/下箭头；真实列表改变时标题总数变化，RFEM 8 项夹具为 2/6，不硬编码生产数量。搜索只查 name/description、trim/casefold，命中自动展开，搜索期间组修改禁用但单项可改，清空恢复之前展开状态。选择已选 permission 不清空；整组一次 batch；过期 source/fingerprint/revision 保守 ask 并提示。`expect(onBatchChange).toHaveBeenCalledTimes(1)`，过期 identity 的 mutation 不被接受。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/components/plugins/__tests__/plugin-tools.test.tsx src/components/plugins/__tests__/plugin-preference-conflict.test.tsx`；E2E 增加层级反例但先记录失败，不能用 jsdom 代替 sticky/portal 几何验证。
- [x] **实现现有面板**：移除安全提示小字但不改审批语义。说明两行截断，确实溢出才显示展开；无下划线，hover/focus/展开使用 soft-selected 深灰框；恢复收起按钮状态。Collapsible state 直接驱动一个 Chevron，避免旋转叠加。组头在自身工具组边界内 sticky、背景不透明，下一组替换，不同时悬浮两条覆盖正文；浅分隔线。SelectContent 使用官方 Portal/Positioner，下方右对齐、gap、collision、`alignItemWithTrigger=false`，正确的 layer 作用到 positioner 而非只 popup。
- [x] **重跑验证**：上述 Jest 通过；补搜索期间“搜索期间仅可修改单个工具”提示、只有显式 readOnly 的分组反例；真实未连接时显示发现状态，不用发布 preview 填成可操作目录。Task 11 验证菜单跨下组与 Dialog 不穿透。
- [x] **提交此切片**：`feat: refine tool groups without changing permission ownership`。

## Task 10：统一技能详情、内容预览与上传入口

**Files:** Modify `apps/desktop/src/components/plugins/skills/{local-packages-page,skills-page,skill-preview-dialog}.tsx`、`plugins/plugin-skills-panel.tsx`；Extend `__tests__/local-packages-page.test.tsx`、`plugin-skills-panel.test.tsx`；Create `__tests__/skill-preview-dialog.test.tsx`（若已有则扩展）。

**Interfaces:** Consumes Task 2 `LocalPackagesClient`、Task 5 cache、Task 7 card。保留 `pick(targetPackageId|null)`、`preview(token,skillId)`、`confirm(token,digest,expectedRevision)`、`reconcileConfirmation(token,digest)`、`setEnabled(...)`、`setSkillEnabled(...)`、`readSkill(...)` 和 `SkillMarkdown` 当前安全 contract。Produces 同框架技能详情，更新/卸载菜单和无文字 switch，不新增技能连接协议。

- [x] **先写测试**：已安装技能只出现“已启用/已停用”，更多只有更新/分隔/卸载，无 reconnect/settings；父包停用/恢复保留子技能偏好。pick 取消不报安装失败；候选确认必须显式信任；确认超时先 reconcile，不重复提交；本机更新走替换候选，官方更新用 Host operation。Markdown frontmatter/raw HTML/图片/外链不可变成执行/导航入口；关闭 preview 归还焦点且不取消当前安装。
- [x] **运行定位失败**：`pnpm exec jest --runInBand --runTestsByPath src/components/plugins/__tests__/local-packages-page.test.tsx src/components/plugins/__tests__/plugin-skills-panel.test.tsx src/components/plugins/__tests__/skill-preview-dialog.test.tsx`。
- [x] **实现技能组合**：沿 Task 8 相同 fixed breadcrumb、头部布局、安装进度、无文字 switch 和菜单样式；移除“启用技能包”可见文字，保留可访问名和 Toast。技能内容 Dialog 约 674px、可滚动，与 560px 设置 Dialog 分职责；使用同一 overlay roles。上传只接原生 policy 支持格式，候选取消与 operation cancel 严格区分，不因为原型 ZIP 加新 intake。包内技能保持原包身份与偏好 owner，不展开成重复市场包。
- [x] **重跑验证**：上述测试及 `src/lib/plugins/__tests__/local-packages.test.ts` 通过；缓存 key 绑定 source/package/digest/skillId，更新后旧 Markdown 不回流。未知同步结果显示恢复入口，不以 Toast 自动消失代表已生效。
- [x] **提交此切片**：`feat: align skill detail and trusted import interactions`。

## Task 11：渲染、原生证据与长期文档收敛

**Files:** Extend `apps/desktop/tests/e2e/plugin-management.spec.ts` 及现有 plugin fixture adapter（定位后按该 adapter 最近说明修改）；Update `dlubal-rfem-plugin-tauri-checklist.md`、`rhino-plugin-tauri-checklist.md`；Modify `apps/desktop/docs/{architecture,frontend-engineering,design-system}.md`、`docs/architecture/plugin-delivery.md`、`docs/status.md`、`docs/development/testing.md`、`CHANGELOG.md` 的相关稳定结论。

**Interfaces:** Consumes Tasks 1–10 的生成 contract、同一 provider/Toast 和实际 UI；E2E 只通过现有 test-only adapter 注入严格验证的 fixtures，不创建生产 fake-success 路径。Produces 可重复 focused E2E、隔离 native checklist 和证据分层记录。

- [x] **先补浏览器断言并运行旧行为反例**：在 `plugin-management.spec.ts` 覆盖列表→分类→详情→返回、菜单/键盘、冷骨架/热缓存、进度/取消/更新失败、已配置空保存。读 `boundingBox()` 断言两卡 icon/title/action 相同对齐、短描述保留两行空间、hover/菜单打开边框和阴影、所有 action 图标等大；比较滚动条出现前后内容 x 坐标不变。以 `document.elementFromPoint()`/点击验证只读权限菜单盖住写入组；打开技能/设置 Dialog 后 sticky 不可交互、背景 inert、焦点锁定及关闭归还；Dialog 上 Toast 可见。对知识库与插件共享 Toast 比较位置/尺寸，不只两张各自截图。
- [x] **执行 focused 渲染验证**：`pnpm exec playwright test tests/e2e/plugin-management.spec.ts`，先按当前配置确认 fixture/server 入口和已有端口 owner，使用自有可配置端口/输出目录，不接管用户进程。1440×900、1024×768、1920×1080，浅/深主题；390×844 作浏览器回归；长中英文、缩放、reduced-motion。期望无 console/pageerror、无跳动、无菜单遮挡，所有键盘路径可达。截图稳定时禁用动画，但另保留 shimmer/进度动画实际运行检查。
- [x] **执行受影响 owner 的工程门禁**：Frontend `pnpm run check:plugin-contracts`、`pnpm run typecheck`、`pnpm test`、`pnpm run lint`、`pnpm run format:check`、`pnpm run build`、`pnpm run test:e2e`；Rust `cargo fmt --check`、`cargo clippy --all-targets -- -D warnings`、`cargo test`、`cargo check`。每个 Task 已有 focused tests，最终全量按 AGENTS 要求运行；无关失败记录文件/原因，不擅改知识库工作。如果修改 Agent contract/实现，先读 Agent AGENTS 并补 owner 的生成/测试；本计划默认不改 Agent 执行逻辑。检查构建没有 mock/secret/原型脚本泄漏。
- [x] **执行隔离 Windows native 验收并同步事实文档**：用测试专属 app data/操作目录和官方签名下载路径验证安装、进度、允许阶段取消与清理、更新保留旧版、重启恢复、原生 picker/trust、Credential Manager presence/空值保留、连接/重连，以及 100%/125%/150% 缩放。用自有下载/temp 证据证明清理，只读检查无关包未变；不卸载用户已有包、不写工程模型、不计算。live RFEM/Rhino 软件连接另列，有条件才执行；缺环境标为未验证。更新长期文档的当前能力、owner、恢复边界和验证命令，删除实现后的临时重复说明；不得把本计划或 fixture 当作原生成功证据。
- [x] **提交最终验证和文档切片**：代码修改后 `graphify update .`，遵循仓库规则处置生成图变化，不覆盖其他任务图修改。根目录 `pwsh -NoProfile -File scripts/check-docs.ps1`、对受影响路径 `git diff --check`；再次检查 `git status --short` 和 staged diff，仅提交本任务文件，`test: verify catalog UI and document lifecycle guarantees`。汇报自动、browser、native、live 软件四层实际结果与限制；未验证的必要门禁仍是未完成项，不因 UI 可点击而宣告全部完成。

执行记录：Tasks 1–11 的实现及验证记录已完成。首次原生预检遗漏了 API Server 本地 `.env`；后续在用户授权的测试范围内，读取本机配置并仅以 maintenance 连接创建独立 UUID 测试数据库，未迁移或使用业务库。隔离 app identifier/data、真实 API/Agent 和生产静态前端完成官方 RFEM 0.1.3 安装、字节进度、取消清理、默认停用、正常重启不重放、Windows picker 取消／预览／信任、技能启停及卸载检查；原生导入／卸载未刷新共享目录的问题补了 RED→GREEN 回归。100%／125%／150% 为官方 WebView zoom，不能代替 Windows 全局 DPI。当前 Key 未配置，且 Credential Manager slot 不按 app identifier 隔离，未写入测试 Key；已配置空保存仅由 focused/browser 证明。当前无可用更新版本，原生旧版更新取消未执行，owner tests 保留旧包／偏好的证据另列；真实 RFEM/Rhino 连接、工程调用及 installer 不在本次通过范围。完整结果见 RFEM／技能 checklist 和测试文档；保留这些条件项，不将它们勾为原生通过。

## 自审与执行交接

规格覆盖：§1–3/12–13 → Tasks 3–6；§4–6 → Tasks 5、7、8、10；§7 → Tasks 1、2、5、7、8；§8 → Task 9；§9 → Task 10；§10–11 → Tasks 4–6、11；§14–15 → Task 11。卡片增强反馈在 Tasks 4、7、11；API 留空在 Task 8；技能只有两种业务状态在 Tasks 7、10；工具箭头、数量和吸顶在 Task 9。

接口核对：所有操作来自生成 `PluginOperationV3`；技能 adapter 的返回值迁移在 Task 2 完成，Task 5 不用 connector-only get 读取技能。`CatalogEntry`/`CatalogKind` 仅展示类型，不替代生成 DTO。缓存只在原 provider 持有，动作仍调用原 client。权限签名不改；共享组件优先改原公开 slot。五项 Review Focus 均有归属测试，没有用“使用官方组件”替代验收。

本计划不提前写实现函数体，不固定未经测量的虚拟化阈值，不要求增加新状态库或新框架。实施时若权威接口与本文假设不同，先回到源码/生成契约修订本计划中的具体接口；不在消费者增加未经 owner 支持的兼容或假成功分支。

实际执行方式：用户选择当前会话逐项执行，留在当前分支，明确不使用子智能体。整体复核由实施者自审完成；这弱于独立审查，不将自动化通过视为已有第二位审阅者。代码保留在当前分支，未推送或合并。
