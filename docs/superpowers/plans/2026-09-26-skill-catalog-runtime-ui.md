# 技能目录、安装与运行 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付 `/plugins/skills` 的真实技能目录、文件预览、内置离线安装、本机导入、启停和卸载；首包为现有 `rfem-timber-engineering`。升级用户与新用户均须手动安装、手动启用。

**Architecture:** Agent Server 的 `skills/<id>/` 是内置包唯一可编辑源码；构建产出独立签名的 Tauri `resources/skills/`。Tauri Host 校验来源、持有安装副本与本机目录选择；Agent Server 持有 activation 和 run 快照，以官方 Deep Agents 技能挂载与 reload 语义只对后续 run 生效。Desktop 用分开的技能 `Card`/Dialog 展示两层状态。本计划可在[插件 UI 计划](2026-09-26-plugin-catalog-ui.md)后执行；其运行时测试可独立验证，最终路由迁移把两页接上二级导航。

**Tech Stack:** Tauri 2/Rust/schemars/Ed25519/SHA-256、Agent Server Python/Starlette/Pydantic/Deep Agents、Next.js 16/static export、React 19、shadcn/ui Base UI、Jest、Playwright、cargo、pytest。

**Spec:** [插件与技能目录及详情视图设计](../specs/2026-09-26-plugin-skill-catalog-design.md)，重点为 §3–8、§10。Deep Agents reload 依据[官方源码](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/deepagents/middleware/skills.py)和[官方变更日志](https://github.com/langchain-ai/deepagents/blob/main/libs/deepagents/CHANGELOG.md)；候选精确版本 `0.7.18`，当前仓库固定为 `0.6.12`。

## Global Constraints

- 先读根目录和 Desktop/Frontend/Tauri/Agent 的 `AGENTS.md`、目标架构、当前代码与测试。前端只发用户意图，不读本机技能源路径；Tauri 不写 Agent checkpoint；Agent 不读 Tauri 私有安装目录，也不把导入包中的 Python 当作插件或工具加载；导入、预览和启用均不执行脚本。双方只通过认证固定 HTTP contract 和 typed IPC 通信。
- 旧版 `rfem-timber-engineering` 默认挂载必须在本计划中消失；升级与新装均显示 `＋`、未启用，明确告知用户需安装再启用。不可通过迁移推断同意。安装 `✔` 与 Agent 启用开关分离。
- 本机导入可无发行签名，只能来自用户原生选择；Host 有界验证、内容预览、按同一 digest 显式信任后才允许启用。内置项必须用独立技能 publisher 身份与逐文件 digest，不能复用 RFEM/Rhino Provider 密钥；生产签名私钥不入仓库。缺生产签名或验证不过时阻止发布，不降级为开发密钥。
- 保留受影响 worktree 内容，不建 worktree、不用子代理、不 stage、不 commit。每项计划步骤先做能证明边界的失败测试，再实现、复测。真实 native、真实 Agent 和工程软件结果分别报告。
- `cargo` 命令在 `apps/desktop/src-tauri`，`uv` 命令在 `apps/backend/agent-server`，`pnpm` 命令在 `apps/desktop` 执行；`graphify` 和文档检查在仓库根目录执行。

## Review Focus

1. `SKILL.md` 只在源码、不在打包资源，或者资源 digest/签名不匹配时，目录不能假称可安装。由任务 2–3 的构建／Host 测试锁定。
2. 本机目录含 symlink/reparse、穿越、冲突、超限、无效 frontmatter 时不得进入安装副本，也不得泄露路径。由任务 3–4 的 Host 测试锁定。
3. Agent 重启、Host 不可用或卸载待协调时旧启用状态不得恢复为可运行技能。由任务 5–7 的 admission/reconcile 测试锁定。
4. 同一 checkpointed Thread 的下一次 run 要反映启用／停用／卸载，已经开始的 run 继续读其原快照。由任务 1、6 的真实 graph 集成测试锁定。
5. `✔` 不等于已启用；`＋`、卡片、未安装详情预览均不安装或启用，本机启用必须有显式信任。由任务 8–10 的 UI/IPC 测试锁定。

---

## 文件与契约图

| Owner | 文件 | 契约／责任 |
| --- | --- | --- |
| 技能源码／构建 | `apps/backend/agent-server/skills/rfem-timber-engineering/{SKILL.md,references/*.md}`；`apps/desktop/src-tauri/tools/build_skill_catalog.rs`、`resources/skills/{catalog.v1.json,rfem-timber-engineering/**}` | 构建工具须显式启用 `build-tools` feature，不能随 installer 打包；产生签名目录、文件 digest 和保留相对树的资源。后续技能在同一源码根目录新增 `<id>/`，不逐个新增前端 TSX。 |
| Tauri | 拟新增 `apps/desktop/src-tauri/src/skills/{mod,catalog,import,installer,snapshot,commands}.rs`；`src/lib.rs`、`src/agent_server/{lifecycle,client}.rs`、`tauri.conf.json` | `SkillCatalogEntryV1 { id,name,description,source,digest,files,installState,trustState,revision }`；`SkillFileRefV1 { id,relativeDisplayName,kind,size }`。命令：`list_skills`、`get_skill`、`read_skill_file`、`pick_skill_folder`、`install_skill`、`confirm_local_skill_trust`、`uninstall_skill`。选择器只返回短时 opaque token，不返回原始路径。 |
| Agent | 拟新增 `apps/backend/agent-server/app/control_api/skill_runtime.py`、`app/agent/params/skills/{registry,projection,run_snapshot}.py`；现有 `params/{backend/factory,skills/factory,skills/paths,assembly}.py`、`app/agent/agent.py`、`app/security/auth.py` | `SkillHostSnapshotV1 {hostGeneration,revision,skills:[{id,digest,source,trusted,files:[{relativePath,digest,contentBase64}]}]}`，上限需和 Host 校验一致。`GET /skill-runtime/status`、`PUT /skill-runtime/skills/{id}/activation` 使用 UI principal；`PUT /skill-runtime/host-snapshot` 使用 runtime principal。Agent 持有 activation revision、内容寻址投影和 run 快照。 |
| 前端契约 | 拟新增 `apps/desktop/src/lib/skills/{host-client,agent-client,generated/*}.ts`、`src/hooks/use-skill-catalog.ts`、`scripts/generate-skill-contracts.mjs`；Agent `scripts/export_skill_runtime_openapi.py`、Tauri `tools/export_skill_contract.rs` | Rust schemars/Pydantic 是唯一类型源；客户端 runtime 校验大小、ID、digest、revision 与安全错误类别。hook 只做 Host 安装状态与 Agent 激活状态的展示投影，未知／未同步不猜为启用。 |
| 技能 UI／路由 | `apps/desktop/src/components/plugins/{catalog-nav.tsx,skills/{skills-page,skill-card,skill-detail-dialog,skill-file-tree,skill-file-preview}.tsx}`；`src/app/plugins/{layout,page,skills/page}.tsx`、`src/components/app-sidebar.tsx` | 二级导航为 `Link`，不是 Tabs。技能 Card 与插件 Item 分开；技能 Dialog 与插件 Dialog 分开。静态导出 `/plugins`、`/plugins/skills`，query 仅选择 Dialog。 |

`SkillCatalogEntryV1.source` 固定为 `bundled | local`；`installState` 固定为 `available | installed | pendingUninstall | repairRequired`；`trustState` 固定为 `notRequired | unconfirmed | confirmed`。未安装内置项可预览但不可启用；本机项的 `confirmed` 必须绑定当前 digest。文件 ID 是 Host 生成并验证的不透明值，不能让前端用相对路径代替。

## Task 1：先证明 Deep Agents 升级和同 Thread reload 可行

**Files:** `apps/backend/agent-server/{pyproject.toml,uv.lock}`、`tests/agent/test_skill_run_reload.py`、`tests/agent/test_params.py`、`app/agent/params/{skills,backend,assembly}.py`（本任务只限兼容适配）。

**Gate:** 当前 `deepagents==0.6.12` 不具备已验证的技能 reload；候选 `0.7.18` 有官方 `skills_metadata=None` 支持，但如何在本 Agent 的 run 边界触发须以真实 graph test 确定。若官方 public input/middleware 无法同时满足同 Thread 下一 run 更新和当前 run 固定快照，暂停后续激活实现并修订设计，不能用私有 state patch 或伪造 UI 状态。

- [ ] 写 `test_same_thread_reloads_skills_on_next_run`、`test_active_run_keeps_immutable_skill_snapshot`：同 Thread 第一次无技能、下一 run 加入技能、再下一 run 停用；每次读到对应 metadata 和文件内容；并发中一轮保持原快照。先运行 `uv run python -m pytest -q tests/agent/test_skill_run_reload.py`，记录旧版本的失败边界。
- [ ] 对照官方源码／文档，在隔离 `uv.lock` 变更中试 `deepagents==0.7.18`；用官方 state input 或 middleware extension point 在 Agent owner 内于下一 run 输入 `skills_metadata=None`，验证被 checkpointed middleware 重新扫描；保留 `skills=["/skills/"]`。不得让 Desktop 直接写 checkpoint。
- [ ] 运行上述集成测试、`uv run python -m pytest -q tests/agent/test_params.py tests/agent/test_params_package_boundaries.py`、Agent 全量 `uv run python -m pytest -q`、`uv lock --check`；记录不兼容的签名／行为并修复本 owner 适配。通过才进入任务 2。

## Task 2：从真实技能包建立可验证的离线资源

**Files:** `apps/desktop/src-tauri/tools/build_skill_catalog.rs`、`src/skills/catalog.rs`、`resources/skills/**`、`tauri.conf.json`、`tests/skill_catalog_trust.rs`；现有 `apps/backend/agent-server/skills/rfem-timber-engineering/**` 只读作为构建输入。

**Interfaces:** 目录签名覆盖 canonical manifest（schema、publisher key ID、技能 ID、全部相对文件路径、逐文件 SHA-256、大小与总 digest）。独立技能信任根只含 public key；开发测试签名和生产签名分开。构建产物中 `rfem-timber-engineering/SKILL.md` 与四份 `references/*.md` 必须齐全。

- [ ] 写 `rfem_source_files_match_signed_resource`、`tampered_catalog_is_rejected`：源码五个实际文件都进入资源；两次构建产物字节相同；少文件、内容变化、错误 key、签名错误、路径越界、超限均拒绝。运行 `cargo test --test skill_catalog_trust`，确认缺实现而失败。
- [ ] 实现确定性构建和校验；`build_skill_catalog --check` 无需私钥即可对比源码与已签名资源并验证签名，资源加入 `bundle.resources`。生产签名只接受仓库外提供的签名材料，仓库只存公钥与已签名产物，不存私钥。明确开发签名仅可在 debug/test 接受，生产不可接受。
- [ ] 运行目标 Rust 测试、`cargo check`、`cargo run --features build-tools --bin build_skill_catalog -- --check` 与发布资源检查；若尚无真实技能发布签名，保留该项为**阻断发布的外部交付门禁**，不得将测试 key 伪装为生产信任。

## Task 3：实现 Host 目录、原生导入预览和拒绝边界

**Files:** `apps/desktop/src-tauri/src/skills/{catalog,import,commands,mod}.rs`、`src/lib.rs`、`tests/{skill_catalog,skill_import}.rs`。

**Interfaces:** `list_skills()` 同时列出未安装的内置资源和已安装本机项；`pick_skill_folder()` 返回 `PendingSkillImportV1 { token,entry }` 或取消，不返回原始路径；`read_skill_file({id,fileId,pendingToken?})` 只按后端不透明文件 ID 返回有界 UTF-8 文本或二进制元数据，安装前内置和待导入均可预览。

- [ ] 写 `uninstalled_bundled_skill_is_visible_and_previewable`、`invalid_local_import_has_no_side_effects` 等 Rust 测试：RFEM 未安装时仍列出真实说明和五个文件；取消选择没有副作用；导入拒绝 symlink/reparse、绝对／设备／穿越路径、无效 UTF-8、无效 `name`/`description`、同名、重复路径、超过 256 文件／8 MiB／8 层／512 KiB `SKILL.md`；错误只给安全类别。运行 `cargo test --test skill_catalog --test skill_import` 见失败。
- [ ] 用 Tauri 原生 folder picker 建立短时 token 绑定安全快照；解析标准 `SKILL.md` frontmatter，预览从已验证快照而非可变源目录读取。Host 文件系统操作使用私有根下规范化路径，不按 WebView 字符串拼路径。
- [ ] 运行同组测试和 `cargo clippy --all-targets -- -D warnings`；检查 IPC schema 不含原始路径、密钥或原始命令。

## Task 4：安装、显式信任、卸载和崩溃恢复

**Files:** `apps/desktop/src-tauri/src/skills/{installer,commands,snapshot}.rs`、`tests/{skill_installer,skill_import}.rs`、`src-tauri/tools/export_skill_contract.rs`。

**Interfaces:** `install_skill({id,expectedDigest,pendingToken?})` 原子复制到 `app_data_dir()/skills/installed/<id>/<digest>/` 并返回 revision；本机项初始 `trustState=unconfirmed`。`confirm_local_skill_trust({id,digest,expectedRevision})` 只确认当前已预览 digest；`uninstall_skill({id,expectedRevision})` 先标记 pending、等 Agent 新快照确认再清理受管理副本；源目录和 bundle 不删除。

- [ ] 写 `install_is_idempotent_and_digest_bound`、`upgrade_does_not_infer_rfem_consent`、`uninstall_waits_for_agent_ack`：安装重复请求幂等、digest 变更必须重确认、名称冲突不可覆盖、断电／staging 残留恢复、无 Agent 时卸载待协调、本机源目录永不删除、升级旧安装不会生成 RFEM 安装／启用记录。运行 `cargo test --test skill_installer` 见失败。
- [ ] 实现有界 staging、fsync/原子发布、持久 revision/journal 和恢复；本机信任确认与具体 digest 绑定，源目录变化不影响已安装内容；Host 快照只包含 verified、受管理字节。
- [ ] 运行同组 Rust 测试与 contract exporter，确认 `SkillCatalogEntryV1` 的 `installState`、`trustState` 是分开的；确保此时旧默认 Agent 挂载仍不会被 UI 误认为已安装。

## Task 5：Agent 接收受认证快照，持有激活与只读投影

**Files:** `apps/backend/agent-server/app/control_api/{app,skill_runtime}.py`、`app/security/auth.py`、`app/agent/params/skills/{registry,projection}.py`、`scripts/export_skill_runtime_openapi.py`、`tests/integration/test_skill_runtime_control_api.py`。

**Interfaces:** Host `PUT /skill-runtime/host-snapshot` 以 runtime token、hostGeneration 和单调 revision 发布受限内容；Agent 验证 ID、路径、file digest、总大小、来源与 trust bit，写到 Agent 自己的内容寻址投影。UI `GET /skill-runtime/status` 读 `SkillActivationStatusV1 {revision,hostGeneration,skills:[{id,digest,synced,enabled}...]}`；UI `PUT /skill-runtime/skills/{id}/activation` 用 `expectedRevision` + `enabled`。只有同步且可信的安装可启用。

- [ ] 写 `test_host_snapshot_rejects_invalid_generation_or_digest`、`test_local_activation_requires_digest_trust` 等 control API 集成测试：host/UI token 越权、URL host 约束、过期 generation/revision、重复 snapshot 幂等、损坏 digest、过大 body、未知 ID、未信任本机项启用、activation 冲突和重启恢复；运行 `uv run python -m pytest -q tests/integration/test_skill_runtime_control_api.py` 见失败。
- [ ] 实现 Pydantic authority、固定 route、大小限制、Agent-owned 投影及激活记录；把 UI/runtime 的细粒度权限接入 `app/security/auth.py`，不扩展现有插件或 Project 权限。缺 Host 当前代 snapshot 时 `synced=false` 且 fail closed。
- [ ] 运行集成测试及 `uv run python scripts/export_skill_runtime_openapi.py --check`；若 exporter 初次创建，先生成再执行 `--check`。错误保留 `unavailable`、`revisionConflict`、`digestMismatch`、`trustRequired` 等安全类别。

## Task 6：替换默认挂载，以 run 快照验证启停和旧 Thread

**Files:** `apps/backend/agent-server/app/agent/params/{skills/paths,skills/factory,skills/run_snapshot,backend/factory,assembly}.py`、`app/agent/agent.py`、`tests/agent/{test_params,test_skill_run_reload,test_rfem_timber_skill}.py`、`tests/integration/test_skill_runtime_restart.py`。

**Interfaces:** `SkillRunSnapshot { activationRevision, root }` 在 Agent 接纳新 run 时冻结有效技能集合，`create_backend_param(..., skills_root=snapshot.root)` 只用该不可变投影构造 `/skills/` 的 `FilesystemBackend(virtual_mode=True)`。`create_skills_param()` 仍返回 `["/skills/"]`；写权限仍拒绝 `/skills/**`。旧 checkpoint 的 `skills_metadata` 在下一 run 用任务 1 验证过的官方机制刷新。

- [ ] 将原先断言仓库 `skills/` 直接挂载的测试改为 `test_skills_mount_uses_managed_snapshot_only` 等：首次升级和全新启动均没有 RFEM 技能；安装但未启用仍不可见；启用后同 Thread 新 run 可见；停用／卸载后的新 run 不可见；并发旧 run 仍读原内容；读写权限不扩大。运行 focused pytest 见旧实现失败。
- [ ] 实现 run admission：Agent 每次只从已确认的 Host generation/activation revision 捕获不可变内容根；未协调或损坏时拒绝新 run 的技能接纳。移除 `SKILLS_DIR=AGENT_SERVER_ROOT / "skills"` 的发布运行时回退；源码保留给构建与静态测试。
- [ ] 运行 `uv run python -m pytest -q tests/agent/test_params.py tests/agent/test_skill_run_reload.py tests/integration/test_skill_runtime_restart.py`，并验证现有 RFEM Provider 工具权限／approval 没被技能启用改变。

## Task 7：Tauri 与 Agent 生命周期协调

**Files:** `apps/desktop/src-tauri/src/skills/snapshot.rs`、`src/agent_server/{client,lifecycle}.rs`、`src/lib.rs`、`tests/{skill_agent_connection,agent_server_lifecycle}.rs`。

**Interfaces:** Host 经新固定 `AgentSkillClient` 发布只含相对路径、digest、内容和 generation 的快照；Agent ready 后、允许新 run 前完成 reconcile。安装成功先是 Host `installed`；Agent ack 同 digest 后才可启用。卸载先发布排除该技能的新 snapshot 并等待 ack，再删副本；Agent 不可用保留 `pendingUninstall` 并于重启完成协调。

- [ ] 写 `skill_reconcile_precedes_run_admission`、`pending_uninstall_survives_agent_restart` 等进程／HTTP 夹具测试：首次启动、Agent 重启、Host 重启、网络中断、旧 generation ack、安装后未同步、卸载中断与恢复；断言不把 `installed` 当 `enabled`，无新 run 看到旧技能。运行 `cargo test --test skill_agent_connection --test agent_server_lifecycle` 见失败。
- [ ] 在 Tauri setup/retry/exit 生命周期增加技能 manager 与 reconcile，使用现有私有 runtime token 与固定 loopback 地址，不把 token 和原始目录路径发给 WebView。与插件 manager 的启动顺序显式协调。
- [ ] 运行目标 Rust 测试、`cargo test`、`cargo check`；记录真实 Agent 进程未参与的部分为 deterministic 测试。

## Task 8：生成前端契约与状态投影

**Files:** `apps/desktop/scripts/generate-skill-contracts.mjs`、`src/lib/skills/{host-client,agent-client,generated/*}.ts`、`src/hooks/use-skill-catalog.ts`、相关 `__tests__`、`package.json` scripts。

**Interfaces:** `useSkillCatalog()` 返回 `entries, phase, agentPhase, refresh, pendingImport, actions`；每项把 `installed`（Host）和 `enabled`（Agent，同 digest/revision 已同步才 true）分开。`readSkillFile(id,fileId,pendingToken?)` 不接受相对路径字符串；导入 token 只在内存，页面刷新即失效。

- [ ] 写 `rejectsRawPathAndInvalidFileId`、`installedDoesNotImplyEnabled` 等客户端／hook 边界测试：过大／未知 schema、伪造本机路径、无效 file ID、host/agent digest 不同、Agent 断开、stale revision；跑新 Jest 见失败。
- [ ] 从 Rust schemars 和 Agent OpenAPI 生成 TS，写窄 IPC/HTTP adapter 与展示投影；用现有 Agent connection，不新增独立 token storage 或前端权威技能状态。浏览器 fixture 明确标注 fixture。
- [ ] 跑 `pnpm run generate:skill-contracts`、`pnpm run check:skill-contracts`、相关 Jest 和 `pnpm run typecheck`。

## Task 9：技能专属 Card、Dialog、文件树和安全预览

**Files:** `apps/desktop/src/components/plugins/skills/{skills-page,skill-card,skill-detail-dialog,skill-file-tree,skill-file-preview}.tsx`、`src/components/ui/{card,switch,scroll-area}.tsx`（官方 CLI 添加缺项）、`apps/desktop/{package.json,pnpm-lock.yaml}`（直接依赖 `react-markdown`）、技能组件 Jest。

**Interfaces:** 目录两列、窄屏一列；`＋／✔` 在单一 Card 触发器内只是状态图形。详情左侧“关于／文件”各自 `Collapsible`，默认展开；右侧默认选 `SKILL.md`，文件用 opaque ID 读取。Markdown 正文以 `react-markdown` + `remark-gfm` 的受限配置渲染，不启用 raw HTML、外部图片、脚本或任意 URI；JSON/文本转义显示，二进制不内联。外链须由受限 Tauri opener 处理，未接通时不做可点击链接。

- [ ] 用当前 shadcn CLI 的 `info`／`view`／`add --dry-run` 确认 Base UI registry，安装官方 `Card`、`Switch`、`Scroll Area`、需要的筛选组件；只写技能组合层。先写 Jest：目录真实 RFEM 条目、卡片／尾部同为打开详情、未安装可预览、安装需详情确认、安装后 `✔` 且开关未启用、Agent ack 后才显示启用、本机信任确认、卸载二次确认、文件切换／无效 ID、Esc/焦点返回。运行新 Jest 见失败。
- [ ] 实现两列技能页、搜索与真实筛选、独立标题／操作／左栏／文件正文；本机 picker 结果先进入待导入详情，展示来源／文件清单／digest，再由用户确认安装和显式信任。未实现“在聊天中试用”。
- [ ] 加安全预览测试：raw HTML、javascript URL、外部图片、超长／二进制文件均不能执行或自动加载；运行目标 Jest 与 `pnpm run typecheck`。

## Task 10：一次迁移 Next 路由，接通二级导航与历史

**Files:** 将 `apps/desktop/src/app/(plugin)/plugins/page.tsx` 移到 `src/app/plugins/page.tsx`；新增 `src/app/plugins/{layout.tsx,skills/page.tsx}`、`src/components/plugins/catalog-nav.tsx`；更新 `src/components/app-sidebar.tsx`、路由 Jest、`apps/desktop/tests/e2e/{plugin-management,skill-catalog}.spec.ts`。

**Interfaces:** `Link` 指向静态 `/plugins`、`/plugins/skills`；两地址的侧边栏“插件”均选中。`?package`／`?skill` 只打开该页 Dialog；无效 ID 安全回目录；关闭 query 与浏览器 Back 一致。路由文件保持薄层，绝不同时存在两个解析为 `/plugins` 的 `page.tsx`。

- [ ] 先写路由／E2E 断言：两 URL 静态可访问，导航切换、侧边栏 active、刷新直达技能 query、关闭／后退、两目录不同视觉构成、两列／窄屏、浅深主题。跑对应 Jest/Playwright 见失败。
- [ ] 移动插件路由并新增共享 `layout.tsx`；在 `components/plugins/` 根部只放 `catalog-nav.tsx`，插件与技能页各管自己的数据和 Dialog。更新现有插件管理 E2E，不把旧常驻详情断言留作错误门禁。
- [ ] 运行 `pnpm run typecheck`、`pnpm test`、`pnpm run build`、`pnpm run test:e2e` 和 `pnpm run test:e2e:browser`；核对导出产物同时含 `/plugins`、`/plugins/skills`。

## Task 11：系统验收、发布门禁与长期文档

**Files:** 新增 `apps/desktop/tests/e2e/skill-catalog-tauri-checklist.md`；更新 `docs/status.md`、`apps/desktop/docs/{architecture,frontend-engineering,tauri-engineering}.md`、`apps/backend/agent-server/docs/architecture.md`、必要的 release/build 文档。

- [ ] 在真实 Tauri WebView 做内置 RFEM 技能离线安装、Agent 确认后启用、同 Thread 下一 run 识别、停用、卸载、重启恢复；另用一个受控本机技能目录做 picker、预览、显式信任与启用，核对源目录未修改。RFEM/Rhino 插件原功能回归。记录截图对照参考图 2、4，含浅深主题、1280×900、1896×1142、窄窗口。
- [ ] 独立验证生产资源中技能签名、逐文件 digest、publisher key、`bundle.resources`、release 配置实际打包生效和新安装 `＋` 状态；缺 release key 或真实 native/Agent 检查时写 `未验证／阻断发布`，不可用浏览器 fixture 替代。
- [ ] 运行 Agent focused/full pytest、Ruff/mypy/lock 检查；Tauri fmt、clippy、test、check；Desktop typecheck、Jest、lint、format:check、build、两类 Playwright。按各 scope `AGENTS.md` 和 `docs/development/testing.md` 补足命令，仅报告实跑结果。
- [ ] 更新长期状态、架构和构建说明，明确源码、bundle、安装副本、Agent 投影四层位置与责任；仓库根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1`、受影响路径 `git diff --check`，代码改动后运行 `graphify update .`。

**完成条件：** 升级和新装用户都先见真实 RFEM 技能 `＋`；Host 安装后才 `✔`，Agent 同 digest 确认且用户启用后才可用；本机导入的信任确认可审查；新 run 与旧 run 的技能快照边界由真实 Agent 测试证明；两页路由和参考图结构在真实 Tauri 中验收。
