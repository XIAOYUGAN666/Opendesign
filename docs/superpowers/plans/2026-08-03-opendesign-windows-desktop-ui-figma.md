# OpenDesign Windows Desktop UI Figma Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在现有 OpenDesign Figma 文件中完成一套可交付的 Windows 桌面端 UI，包括 Light/Dark 主题、可替换字体路径、本地组件系统、五个核心场景和可操作原型。

**Architecture:** 先建立本地语义变量和文字样式，再从三套 shadcn/ui Community 资源中按组件族择优复用，最后用 OpenDesign 本地 wrapper 组合 Windows Shell、任务对话、运行面板和审批/结果状态。所有核心屏幕共享同一套结构，通过 Figma variable mode 切换 Light/Dark；Claude UI Kit 只作为交互密度与行为参考。

**Tech Stack:** Figma Variables、Figma Components/Variants、Figma Prototype、Claude Community UI Kit、三个 shadcn/ui Community 文件、Lucide Icons、Figma Plugin API。

## Global Constraints

- 目标 Figma 文件：`https://www.figma.com/design/dCHqM2hehtRut3QYO4n4W7/Opendesign?m=dev`，file key `dCHqM2hehtRut3QYO4n4W7`。
- Claude 参考节点：file key `3SGacpfROj3tJ7dLwiQ3kv`，node `24:1675`。
- 组件候选来源：Community `1342715840824755935`、`1514746685758799870`、`1203061493325953101`；同一组件族只使用一个来源。
- 图标来源：Lucide Icons 插件 `939567362549682242`；不混用其他图标语言。
- 不读取或模仿当前前端源代码；产品语义以已批准规格和 `docs/PRODUCT_POSITIONING.md` 为准。
- 不复刻 Claude 品牌、Anthropic 字体、专有插画或文案。
- Figma 修改必须串行执行；每次 mutation script 不超过 10 个逻辑操作，并返回所有创建或修改的 node/style/variable ID。
- 每个创建节点写入 shared plugin data：namespace `dsb`，keys `run_id`、`phase`、`key`。
- 运行状态台账：`C:\Users\我爱小鱼干\AppData\Local\Temp\dsb-state-opendesign-windows-ui-20260803.json`；记录变量、样式、页面、组件和屏幕 ID，不提交到 Git。
- 每个阶段完成后生成 Figma named version，并以 screenshot、metadata 和结构 readback 验证后再继续。

---

## Task 1: Rehydrate the Figma file and lock component-family sources

**Files:**

- Inspect: Figma file `dCHqM2hehtRut3QYO4n4W7`, existing page `0:1`
- Inspect: Claude UI Kit node `3SGacpfROj3tJ7dLwiQ3kv:24:1675`
- Create: `C:\Users\我爱小鱼干\AppData\Local\Temp\dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Page manifest: `pageKey -> nodeId`
- Source manifest: `componentFamily -> {libraryName, libraryKey, componentKey, componentName, reason}`
- Stable run id: `opendesign-windows-ui-20260803`

- [ ] Use `get_metadata` and read-only `use_figma` calls to confirm the target file still contains only the original page and no conflicting local variables, components, text styles, paint styles, or effect styles.
- [ ] Inspect Claude reference screenshots and metadata for the expanded/collapsed sidebar, title bar, message widths, composer states, thinking state, message actions, and embedded app container. Record only measurable behavior and layout facts.
- [ ] Search the three shadcn libraries for Button, Icon Button, Input/Textarea, Select, Dropdown Menu, Popover, Dialog, Alert Dialog, Tooltip, Separator, Tabs, Badge, Skeleton, and Scroll Area.
- [ ] Temporarily import one candidate per library for the ambiguous families, inspect exposed component properties and supported states, then remove only the temporary comparison board.
- [ ] Choose exactly one source per component family using this order: state completeness, Light/Dark support, property clarity, visual restraint, editability.
- [ ] Write the resulting source manifest and every discovered remote component key to the state ledger.
- [ ] Verify that every required family has either a selected remote component or an explicit local-wrapper decision; expected result: no unresolved family remains.

## Task 2: Create semantic variable collections

**Files:**

- Modify: Figma file `dCHqM2hehtRut3QYO4n4W7`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Collections: `Primitives`, `Color`, `Dimension`, `Typography`
- Color modes: `Light`, `Dark`
- Font variables: `typography/font-family/ui`, `typography/font-family/content`, `typography/font-family/mono`

- [ ] Create `Primitives` with a single `Value` mode and the approved raw neutral, blue accent, success, warning, danger, and info colors.
- [ ] Create `Color` with `Light` and `Dark` modes; bind all semantic values to `Primitives` aliases rather than literal color values.
- [ ] Add the complete semantic surface: window, sidebar, surface, elevated, primary/secondary/muted text, subtle/default/focus borders, primary/hover/soft accent, and background/text/border triplets for four statuses.
- [ ] Create `Dimension` variables for spacing `0/4/8/12/16/20/24/32`, radius `6/8/12/16`, control heights `32/36/40`, icon sizes `16/18/20/24`, strokes, sidebar widths, title-bar height, task-header height, inspector width, and content max/min widths.
- [ ] Create `Typography` variables for the three replaceable font-family paths plus approved font sizes, line heights, and semantic weights.
- [ ] Assign explicit Figma scopes and Web code syntax to every variable; do not use `ALL_SCOPES`.
- [ ] Read back all four collections and assert that `Color` has exactly two modes named `Light` and `Dark`, all semantic colors are aliases, and no duplicate variable names exist.
- [ ] Save named version `Phase 1 — Semantic foundations` after the readback passes.

## Task 3: Create file structure and foundation documentation

**Files:**

- Modify: Figma file `dCHqM2hehtRut3QYO4n4W7`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Pages: `00 — Cover`, `01 — Foundations`, `02 — Components`, `03 — Windows Shell`, `04 — Core Screens`, `05 — States & Overlays`, `06 — Prototype Flow`
- Foundation sections: Color, Typography, Spacing, Radius, Elevation, Iconography, Windows layout

- [ ] Rename the existing page `0:1` to `00 — Cover` and create the remaining six pages in the approved order.
- [ ] Build the cover with project purpose, approved status, version date, reference boundary, component sources, and a note that the final brand font remains replaceable.
- [ ] Create eight semantic text styles: `Display/Task`, `Title/Window`, `Title/Section`, `Body/Default`, `Body/Medium`, `Label/Default`, `Caption/Default`, and `Code/Default`.
- [ ] Use one stable temporary font family for rendered UI, while documenting its UI/Content/Mono mapping through the Typography variables; do not name frames or components after the temporary font.
- [ ] Build paired Light/Dark foundation boards showing semantic swatches, status triplets, type specimens, spacing, radii, elevation, icon sizes, focus rings, and 1440×900 Windows layout dimensions.
- [ ] Annotate the font replacement workflow: update three variables, recalibrate eight semantic styles, then recheck Chinese/English/numeric/mono truncation and line height.
- [ ] Screenshot both foundation boards and inspect at original detail for clipping, broken aliases, inconsistent labels, and insufficient contrast.
- [ ] Save named version `Phase 2 — File structure and foundations` after screenshots pass.

## Task 4: Build and document the component system

**Files:**

- Modify: Figma pages `02 — Components`, `05 — States & Overlays`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Remote families: Button, Icon Button, Input/Textarea, Select, Dropdown Menu, Popover, Dialog, Alert Dialog, Tooltip, Separator, Tabs, Badge, Skeleton, Scroll Area
- Local components: `Window/Title Bar`, `Navigation/Sidebar`, `Navigation/Task Item`, `Task/Status Badge`, `Task/Header`, `Chat/User Message`, `Chat/Agent Message`, `Chat/Composer`, `Run/Plan Step`, `Run/Activity Item`, `Approval/Card`, `Result/Software Group`, `Connector/Status Item`, `Inspector/Panel`

- [ ] Place selected remote instances on `02 — Components`, retain their library links, and annotate source file, component name, chosen states, and the reason for selection.
- [ ] Bind imported instances or local wrappers to OpenDesign semantic variables without detaching remote components unless property or structure incompatibility is proven.
- [ ] Build `Window/Title Bar`, expanded/collapsed `Navigation/Sidebar`, and task-item variants for default, hover, selected, running, waiting approval, success, and error.
- [ ] Build task header, status badge, user/agent messages, thinking row, message actions, and composer variants for empty, focused, multiline, running/stop, disabled, and attachment-present.
- [ ] Build plan step, activity item, approval card, grouped software result, connector status, and inspector panel variants; expose icons using `INSTANCE_SWAP` instead of icon-per-variant duplication.
- [ ] Create the States & Overlays gallery for menus, tooltip, popover, dialog, alert dialog, focus ring, loading, empty, offline, permission denied, and partial failure.
- [ ] Verify every repeated structure on subsequent screens can be instantiated from a remote or local component; expected result: no duplicated ad-hoc message, task row, plan step, or connector row.
- [ ] Screenshot the component gallery in Light and Dark, then inspect names, padding, state coverage, theme switching, icon consistency, and focus visibility.
- [ ] Save named version `Phase 3 — Component system` after the component audit passes.

## Task 5: Compose the reusable Windows application shell

**Files:**

- Modify: Figma page `03 — Windows Shell`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Shell size: 1440×900
- Regions: 48px title bar, 264/72px sidebar, central conversation, optional 360px inspector
- Shell variants: `Sidebar=Expanded|Collapsed`, `Inspector=Hidden|Visible`, `Theme=Light|Dark`

- [ ] Compose the 1440×900 root frame using only component instances and semantic variable bindings.
- [ ] Add a Windows-native title bar with a clear draggable region and right-aligned minimize, maximize/restore, and close controls.
- [ ] Assemble expanded and collapsed sidebar states; collapsed mode keeps icon, activity indication, and tooltip while removing truncated labels.
- [ ] Assemble the central task header, scrollable message region, and bottom composer with maximum 840px and minimum 640px readable width behavior.
- [ ] Add the contextual 360px inspector with Plan, Activity, and Result tabs, including visible selected and focus states.
- [ ] Verify the four shell combinations: expanded/no inspector, expanded/inspector, collapsed/no inspector, collapsed/inspector, in both theme modes.
- [ ] Screenshot the widest and narrowest central-content cases and confirm no overlap, clipping, zero-width text, or loss of the 640px reading minimum.
- [ ] Save named version `Phase 4 — Windows shell` after layout verification passes.

## Task 6: Build five Light/Dark core scenarios

**Files:**

- Modify: Figma page `04 — Core Screens`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Screen naming: `Screen/<Scenario>/<Theme>`
- Scenarios: `New Task`, `Running Task`, `Waiting Approval`, `Partial Success`, `Connector Center`

- [ ] Build `New Task/Light` and `New Task/Dark` with an engineering-goal empty state, read-only enabled connector status, example goals, and the primary composer.
- [ ] Build `Running Task/Light` and `Running Task/Dark` around the approved Rhino → RFEM → Revit scenario, with a concise central conversation and the Plan/Activity inspector open.
- [ ] Build `Waiting Approval/Light` and `Waiting Approval/Dark` with operation type, target software, affected objects, reversibility, Agent recommendation, source step, approve/reject actions, and modification-request input.
- [ ] Build `Partial Success/Light` and `Partial Success/Dark` with explicit success/failure/not-executed groups by software, external-change warning, and safe continue/requery/stop actions.
- [ ] Build `Connector Center/Light` and `Connector Center/Dark` as a dialog or dedicated view showing software name, runtime status, version, health, and start/stop actions using product language instead of MCP/schema terminology.
- [ ] Apply theme modes to paired screens; do not duplicate hard-coded color values between Light and Dark.
- [ ] Screenshot all ten frames and inspect each at original detail for content hierarchy, visual calm, engineering semantics, state clarity, text clipping, icon alignment, and accessible contrast.
- [ ] Save named version `Phase 5 — Core screens` after every screenshot passes.

## Task 7: Wire the primary prototype flows

**Files:**

- Modify: Figma page `06 — Prototype Flow`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Flow start: `New Task/Light`
- Required paths: send goal, toggle inspector, approve/reject, inspect partial result, collapse sidebar, switch theme, open/close connector center, open model/more menus and tooltips

- [ ] Place scenario instances in a left-to-right flow map and label each transition with trigger and resulting state.
- [ ] Connect New Task send action to Running Task and set it as the primary flow starting point.
- [ ] Wire inspector open/close and Plan/Activity/Result tab changes without breaking the conversation position.
- [ ] Wire Running Task to Waiting Approval; connect approve to continued running/result and reject to a visible rejected visual state.
- [ ] Wire Running Task to Partial Success and connect grouped result inspection plus safe next-step actions.
- [ ] Wire expanded/collapsed sidebar and Light/Dark theme transitions.
- [ ] Wire Connector Center open/close plus model menu, more menu, and icon-button tooltip overlays.
- [ ] Run the prototype from the start frame and confirm every required path is reachable, reversible where specified, and free of dead ends.
- [ ] Save named version `Phase 6 — Prototype flows` after the interaction walkthrough passes.

## Task 8: Complete structural, visual, and handoff QA

**Files:**

- Inspect: all seven Figma pages in `dCHqM2hehtRut3QYO4n4W7`
- Update: state ledger `dsb-state-opendesign-windows-ui-20260803.json`

**Interfaces:**

- Acceptance: approved specification sections 6–13
- Handoff inventory: pages, collections, styles, component source manifest, local components, core screens, prototype starts

- [ ] Read back all local variables and assert explicit scopes, valid aliases, unique names, Light/Dark parity, and Web code syntax.
- [ ] Read back text nodes and styles; assert that UI text uses semantic text styles, no component/frame name contains a concrete font family, and the three font-family variables remain documented replacement paths.
- [ ] Read back the components page; assert one source per remote component family, annotations exist, local wrappers retain remote instances where applicable, and Lucide is the only icon language.
- [ ] Read back all core frames; assert all ten theme/scenario combinations exist, root frames are 1440×900, and no placeholder text or duplicate critical node names remain.
- [ ] Capture final screenshots for Cover, Light/Dark Foundations, Light/Dark Components, four shell combinations, ten core screens, States & Overlays, and Prototype Flow.
- [ ] Compare the final screenshots against the Claude reference only for calm density, progressive disclosure, sidebar behavior, composer hierarchy, and message rhythm; remove any Claude branding residue.
- [ ] Walk every prototype branch and verify approve and reject paths, theme switching, sidebar state, inspector tabs, dialog/menu overlays, and connector center closure.
- [ ] Create final Figma named version `OpenDesign Windows Desktop UI — Handoff 1.0` with a summary of pages, themes, font replacement path, component-library decisions, and remaining non-goals.
- [ ] Mark every checklist item complete in the state ledger and report the final Figma URL plus named version; do not claim implementation code was changed.

## Verification Checklist

- [ ] The plan covers all approved specification sections 1–15.
- [ ] Every Figma mutation has an explicit target, expected result, and readback or screenshot verification.
- [ ] All three shadcn Community sources are candidates, and each component family resolves to exactly one source.
- [ ] Light/Dark and replaceable typography paths are first-class architecture, not duplicated screen-level styling.
- [ ] No implementation step reads the existing frontend source code.
- [ ] No placeholder IDs, unresolved component families, or unspecified core scenes remain.
