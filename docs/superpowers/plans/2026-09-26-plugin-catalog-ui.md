# 插件目录与详情重塑 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将现有 Dlubal RFEM、Rhino 的左列表／常驻详情改为双列连接器式目录和独立的插件详情 Dialog，保留真实安装、连接、操作、工具偏好语义。

**Architecture:** Tauri Host 补充可信展示资料，Agent Server 公开已有的工具风险分类；Desktop 继续使用根布局中的单例 `PluginRuntimeProvider`，在 `components/plugins/plugins/` 组合独立插件视图。本计划先保持 `/plugins` 现有 Route Group；共享二级导航与技能路由在[技能计划](2026-09-26-skill-catalog-runtime-ui.md)中一次迁移，以免出现空技能页或冲突路由。

**Tech Stack:** Next.js 16 App Router/static export、React 19、shadcn/ui Base UI、Tauri 2/Rust/schemars、Starlette/Pydantic、Jest、Playwright、cargo、pytest。

**Spec:** [插件与技能目录及详情视图设计](../specs/2026-09-26-plugin-skill-catalog-design.md)，重点为 §4.1–4.4、§7–8。

## Global Constraints

- 先读本仓库及各 owner 的 `AGENTS.md`、当前架构、源码与测试；不把 spec 当作现状。保持 RFEM/Rhino Provider、进程监督和 Agent 工具执行边界；不启动或关闭 Rhino。
- 只改本计划列出的 owner 和其受影响的测试／长期文档。不覆盖其他 worktree 改动；不创建 worktree、不调用子代理、不 stage、不 commit。实施时逐项运行所触及作用域的检查，报告实际执行结果。
- `＋／✔` 只表示 Host 安装状态；点击整个目录项或标记只打开详情。`activationPending` 显示 `✔` 并单列待激活；`repairRequired` 显示 `＋` 并单列需修复。Agent 工具的 `enabled` 与 `approval` 仍是两个字段。
- UI 使用现有 shadcn Base UI 和官方 CLI 安装缺少的基础组件。插件 `Item` 与技能 `Card` 不共用产品卡片组件；插件 Dialog 与技能 Dialog 不共用产品详情外壳。浏览器 fixture、真实 Tauri 与工程软件验证分别报告。
- `cargo` 命令在 `apps/desktop/src-tauri`，`uv` 命令在 `apps/backend/agent-server`，`pnpm` 命令在 `apps/desktop` 执行；`graphify` 和文档检查在仓库根目录执行。

## Review Focus

1. 无 `?package` 时不自动选择 RFEM；未知 ID 安全回目录，后退能关闭详情。由任务 4 的路由测试锁定。
2. Rhino `activationPending`、`repairRequired` 不被压成普通安装状态。由任务 1、4 的状态测试锁定。
3. 工具风险来自 Agent discovery，不能按名称在前端猜测。由任务 2、5 的契约与渲染测试锁定。
4. 分组偏好一次更新保持 revision 原子性，冲突与网络失败恢复权威值。由任务 2、5 的测试锁定。
5. Dialog 的 Esc、关闭按钮、焦点返回以及 RFEM 凭据／Rhino 连接面板无回归。由任务 5、6 的测试锁定。

---

## 文件与接口图

| Owner | 文件 | 职责与接口 |
| --- | --- | --- |
| Tauri | `apps/desktop/src-tauri/src/plugins/manager.rs`、拟新增 `src/plugins/presentation.rs`、`src/plugins/mod.rs` | `PluginViewV1.presentation: PluginPresentationV1`，由 Host 对 RFEM/Rhino 提供图标键、简述、能力概览、已核实的可选链接和发布者；不在 React 维护另一份映射。保持已有 `detail.installationState`。 |
| Agent | `apps/backend/agent-server/app/agent/plugin_runtime/types.py`、`app/control_api/plugin_runtime.py` | `PluginToolView.risk: Literal["read_only", "write", "destructive", "unknown"]`；从同次 discovery 的权威 catalog 按 `nativeToolName` 关联，未知映射为 `unknown`。现有 `ToolPreferencesUpdateV1.tools[]` 为唯一分组写入接口。 |
| 契约 | `apps/desktop/scripts/generate-plugin-contracts.mjs`、`src/lib/plugins/generated/*`、`src/lib/plugins/{client,agent-client}.ts`、`src/lib/plugins/browser-fixture.ts` | 从 Rust schemars/Pydantic OpenAPI 再生类型；客户端边界校验展示元数据、风险字段和安全 URL；fixture 只用于 E2E。 |
| 插件 UI | `apps/desktop/src/components/plugins/plugins/` | 将 `plugins-page.tsx`、`plugin-runtime-provider.tsx`、`plugin-status.tsx`、`plugin-operation-progress.tsx`、RFEM/Rhino 专属组件移入此目录；新增 `plugin-item.tsx`、`plugin-detail-dialog.tsx`、`plugin-tools-panel.tsx`。根布局继续仅挂一个 Provider。 |
| 路由 | `apps/desktop/src/app/(plugin)/plugins/page.tsx` | 本计划仍是薄路由；技能计划将它移动至 `src/app/plugins/page.tsx` 并新增共享布局与技能路由，绝不同时保留两份 `/plugins`。 |
| 测试／文档 | `apps/desktop/src/components/plugins/__tests__/*`、`apps/desktop/tests/e2e/plugin-management.spec.ts`、Tauri/Agent 原有插件测试、`docs/status.md`、`apps/desktop/docs/architecture.md`、`apps/backend/agent-server/docs/architecture.md` | 更新真实行为证明；截图验收单独记录为 native 证据。 |

## Task 1：让 Host 提供插件展示资料和准确安装标记

**Files:** `apps/desktop/src-tauri/src/plugins/{manager,presentation,mod}.rs`；`apps/desktop/src-tauri/tests/{plugin_manager,plugin_contracts}.rs`；`apps/desktop/src/lib/plugins/{client,browser-fixture}.ts` 及生成契约。

**Interfaces:** `PluginPresentationV1 { icon_key, summary, overview: Vec<String>, publisher?: String, links: Vec<VerifiedLinkV1> }` 嵌入 `PluginViewV1`；`icon_key` 只能取 Host 支持的 RFEM/Rhino 资源键；链接须由 Host 白名单验证 HTTPS 目标。不要把本地路径或发布密钥带给 WebView。

- [ ] 给 `plugin_manager.rs` 加 `plugin_presentation_is_host_owned`、`installation_marker_preserves_activation_and_repair` 断言：两项有真实简述／能力项，未知或无效链接不输出；四种安装状态按 spec 可区分。运行 `cargo test --test plugin_manager --test plugin_contracts`，先看到新增断言失败。
- [ ] 在 Host 而非 React 写两包展示资料；核实发布者和链接来源，无法核实的字段留空。扩展 schemars 导出并运行 `pnpm run generate:plugin-contracts`、`pnpm run check:plugin-contracts`（cwd `apps/desktop`）。
- [ ] 更新 `client.ts` 的 runtime validation 和 browser fixture；运行 `pnpm test -- --runInBand src/lib/plugins/__tests__/client.test.ts` 及上述 Rust 测试，确认有效资料通过、篡改资料被拒绝。

## Task 2：把 Agent 工具风险和批量偏好变成可用契约

**Files:** `apps/backend/agent-server/app/agent/plugin_runtime/{discovery,types,preferences}.py`、`app/control_api/plugin_runtime.py`、`tests/integration/test_plugin_runtime_control_api.py`；`apps/desktop/src/lib/plugins/{agent-client.ts,__tests__/agent-client.test.ts,generated/agent-contract.ts}`。

**Interfaces:** `PluginToolView.risk` 与 discovery 的同名 native tool 对齐；`risk` 不从用户可改的标题／说明推断。`update_preferences` 接收同一 connector/generation、expectedRevision 和一组 `ToolPreferenceV1`，成功只增一次 revision，失败不部分提交。

- [ ] 加 `test_tool_risk_comes_from_discovery`、`test_group_preference_update_is_atomic`：真实 discovery 中只读、写入、未知风险均回到 tool DTO；批量更新包含相同组的多工具、stale revision、失败后读回原值。运行 `uv run python -m pytest -q tests/integration/test_plugin_runtime_control_api.py`，看到目标测试失败。
- [ ] 在 Agent 类型和 route 中公开分类，必要时仅补 discovery 中的稳定 native-name 关联；保留现有审批门与 Store 原子更新。运行上述 pytest 通过，并执行 `uv run python scripts/export_plugin_runtime_openapi.py`、`uv run python scripts/export_plugin_runtime_openapi.py --check`。
- [ ] 再生 Desktop Agent 契约，更新 `agent-client.ts` 对 `risk` 的校验；新增恶意或缺失风险字段的边界测试。运行 `pnpm run check:plugin-contracts` 与 `pnpm test -- --runInBand src/lib/plugins/__tests__/agent-client.test.ts`。

## Task 3：迁移插件组件，保持单例运行时和现有操作

**Files:** `apps/desktop/src/components/plugins/{plugins-page,plugin-card,plugin-detail,plugin-tools,plugin-runtime-provider,plugin-status,plugin-operation-progress}.tsx` 及 `dlubal-rfem/`、`rhino/`；目标 `components/plugins/plugins/`；`src/app/layout.tsx`、旧插件路由、相关 Jest import。

**Interfaces:** `usePluginRuntime()` 仍来自根布局中唯一的 `PluginRuntimeProvider`；搬迁期间保持 `PluginDetail` 的 props、operationId rehydrate、RFEM 密钥和 Rhino bridge 操作不变。删除旧位置的重复组件，只留新位置的单一实现。

- [ ] 记录并运行原有 `components/plugins/__tests__`、`hooks/__tests__/use-plugin-lifecycle.test.tsx`，确认迁移前基线。
- [ ] 逐文件移动并修正 import、测试和 Root Layout；本任务只迁移位置，不同时重写生命周期。运行同组 Jest 和 `pnpm run typecheck`，确认旧操作仍通过。
- [ ] 检查 `rg -n 'components/plugins/(plugin-|dlubal-rfem|rhino|plugins-page)' apps/desktop/src`，移除遗留双份 import；用 `git diff --check` 检查本任务的已跟踪文件。

## Task 4：交付插件双列目录和 URL 驱动的 Dialog 选择

**Files:** `apps/desktop/src/components/plugins/plugins/{plugins-page,plugin-item,plugin-detail-dialog}.tsx`、旧 `plugin-card.tsx`（删除）；`src/components/ui/item.tsx`（由 shadcn CLI 添加）；`src/components/plugins/__tests__/plugins-page.test.tsx`、`src/app/(plugin)/plugins/page.tsx`。

**Interfaces:** `?package=dlubal-rfem|rhino` 表示当前 Dialog；无 query 时目录单独显示。`PluginItem` 是单一可聚焦触发器，尾部视觉 `＋／✔` 不嵌套按钮；关闭时移除 query 并保留其他允许参数，浏览器 Back 恢复目录状态。

- [ ] 用 `pnpm exec shadcn --help`、`info`、`view item` 和 `add --dry-run item` 核对当前 base-nova registry；安装官方 `Item`，检查生成文件位置与差异。
- [ ] 先改 Jest：`opensDetailOnlyFromItemOrMarker` 覆盖点击不安装、`invalidPackageReturnsToCatalog` 覆盖未知 query，另覆盖默认不弹详情、两列、四种安装状态、Back 与直接访问。运行 `pnpm test -- --runInBand src/components/plugins/__tests__/plugins-page.test.tsx`，确认新增断言失败。
- [ ] 实现目录、搜索与“全部／已安装／运行中”真实筛选和空状态；用 Next router 的 `push`／`replace` 管理 query，确保 Dialog 可从直接 URL 打开。跑该 Jest 与 `pnpm run typecheck`。

## Task 5：交付插件专属详情 Dialog、左右栏和权威工具组

**Files:** `apps/desktop/src/components/plugins/plugins/{plugin-detail-dialog,plugin-tools-panel,plugin-status,plugin-operation-progress}.tsx`、`dlubal-rfem/*`、`rhino/*`；`src/components/ui/{dialog,collapsible,scroll-area}.tsx`；`src/components/plugins/__tests__/{plugin-detail,plugin-tools,rhino-detail}.test.tsx`。

**Interfaces:** 左栏呈现 Host 概览、真实状态和包专属设置；右栏按 Agent `risk` 分组，工具行完整显示名称／说明、`enabled` 与 `approval`。分组操作生成一次 `ToolPreferencesUpdateV1` 请求；若 revision 冲突，重新读取权威值并提示。没有来源的“新增”标记、开发者和链接隐藏。

- [ ] 用官方 CLI 核对并安装缺少的 `Scroll Area`／所需基础组件；先写 `dialogReturnsFocusToItem`、`groupPreferenceConflictRestoresServerState` 等交互测试：RFEM/Rhino 操作仍可触发，安装只由详情按钮明确触发，Dialog 聚焦／Esc／关闭焦点返回，风险分组及搜索，`enabled` 与 `approval` 独立，批量偏好失败回滚。运行新增 Jest 见失败。
- [ ] 组合独立的插件 Dialog 标题／操作、固定标题栏、左概览／右工具、各自滚动；保留已有受控密钥与 Bridge 交互。长描述换行，Agent 未连接时提供明确状态，不展示假工具。
- [ ] 跑 `pnpm test -- --runInBand src/components/plugins/__tests__` 和 `pnpm run typecheck`；手工核对 `DialogClose` 唯一关闭按钮、焦点和窄窗口单列布局。

## Task 6：端到端回归、真实视觉与长期文档

**Files:** `apps/desktop/tests/e2e/plugin-management.spec.ts`、必要的插件 native checklist、`docs/status.md`、`apps/desktop/docs/architecture.md`、`apps/backend/agent-server/docs/architecture.md`。

- [ ] 改 Playwright fixture：断言 RFEM/Rhino 两项、双列／窄窗口、两种安装标记、URL/Back、详情结构、工具分类与偏好；运行 `pnpm run test:e2e` 及适用的 `pnpm run test:e2e:browser`。Fixture 通过只证明浏览器行为。
- [ ] 按参考图 1、3 在浅／深主题、约 1280×900 和 1896×1142 的**真实 Tauri WebView**截图核对信息层级、间距、可读性、滚动；执行 RFEM/Rhino 既有可安全执行的 native checklist 步骤，记录未执行的真实软件步骤。
- [ ] 运行 Agent focused/full pytest、Desktop `typecheck`、Jest、lint、format:check、build、两类 Playwright，Tauri `cargo fmt --check`、clippy、test、check；若全量既有失败，只报实际失败，不顺手改无关文件。
- [ ] 更新当前状态与两侧架构文档，准确写出插件 UI 已实现和技能模块尚未完成的界限；根目录运行 `pwsh -NoProfile -File scripts/check-docs.ps1`、受影响路径 `git diff --check`，代码改动后运行 `graphify update .`。

**完成条件：** `/plugins` 在真实 Host 数据下只有 RFEM/Rhino 两项；目录和 Dialog 的安装、状态、工具与操作均有权威来源；浏览器与 native 验收被清楚区分。技能导航和技能运行能力仍由下一计划交付。
