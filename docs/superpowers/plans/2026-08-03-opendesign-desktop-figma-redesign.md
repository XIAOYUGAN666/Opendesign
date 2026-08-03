# OpenDesign Desktop Figma Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 以完整 Obra shadcn/ui kit 副本建立独立 `UI Library`，再让 `Desktop UI UX` 消费该 Library，交付 30 个双主题核心画板、双主题状态板和三条可在 Light/Dark 下完整运行的桌面原型。

**Architecture:** `UI Library` 必须从完整 Obra Community 文件副本开始，以保留全部变量、样式、组件属性和内部 Alias；不得从空白文件手工近似重建。Library 完成并通过结构审计后，由用户手动发布并在 `Desktop UI UX` 启用；产品文件只放产品画板与原型，不建立平行变量体系。

**Tech Stack:** Figma Community file duplication、Figma Variables/Modes、Components/Variants/Slots、Auto Layout、Prototype、Lucide Icons、Figma MCP `use_figma`/readback/screenshot capabilities、Superpowers execution checkpoints。

**Source spec:** `docs/superpowers/specs/2026-08-03-opendesign-desktop-figma-redesign-design.md`

**Supersedes:** `docs/superpowers/plans/2026-08-03-opendesign-windows-desktop-ui-figma.md` for this Figma deliverable. The historical plan remains unchanged for traceability.

## Global Constraints

- Product file: `Desktop UI UX`, file key `VVtksH7vuLAVTlOCavVa8s`.
- Design-system file: a new Figma file named exactly `UI Library`.
- Obra source file: `YuluzWgcf2p86APcaHFsVG`; the URL node `842:49174` is only an Accordion documentation entry, not the copy boundary.
- Obra Community file: `1514746685758799870`.
- Claude structural reference: `3SGacpfROj3tJ7dLwiQ3kv`; use only for desktop information hierarchy and spatial organization.
- Start `UI Library` by duplicating the complete Obra file. The Agent is authorized to complete duplication, publication, and Library enablement. Prefer an MCP capability when it preserves file-level resources; otherwise use the user's authenticated Figma interface in Microsoft Edge. If neither path can preserve variables, styles, components, properties, and aliases, stop with the exact technical blocker; do not substitute a blank-file reconstruction.
- Before any `create_new_file` call, invoke `figma:figma-create-new-file`. Before every `use_figma` call, invoke `figma:figma-use`. Use `figma:figma-generate-library` for Library work and `figma:figma-generate-design` for product-screen composition.
- Figma mutations are serial. Keep each mutation batch small enough to read back and undo independently; target no more than 10 logical mutations per call.
- Do not detach Obra instances to create visually equivalent local duplicates. OpenDesign wrappers must retain nested Obra instances when composition is sufficient.
- Preserve all 12 Obra variable collections and 564 variables, including the zero-variable Separator collection.
- Preserve all 18 text styles and 10 effect styles.
- Preserve variable names, types, scopes, modes, aliases, values, and code syntax.
- Preserve the complete Obra component system. A source-inventory count and target readback must match before product work starts.
- `UI Library` must not depend on external variables, styles, or components after cleanup.
- Use Obra Slate semantics; do not add a custom blue brand system.
- Use Inter for English/numbers, Noto Sans SC for Chinese, a monospace font for code/logs, and Lucide as the only icon language.
- Use variable modes for Light/Dark. Do not make separate Light/Dark component masters.
- Product baseline is 1440×900 with a 40px title bar, 56px App Rail, 240px contextual sidebar, approximately 720px conversation column, and approximately 304px optional R1 progress panel.
- All 15 core product scenes and every component-state board require Light and Dark variants.
- Each of the three prototype flows requires a complete Light path and a complete Dark path.
- Use product terminology: 任务、连接器、工具操作、等待授权、继续任务、运行失败、任务标题、思考过程.
- Mark Current and Proposed behaviors explicitly in Figma annotations.
- Do not change application code, backend state, live tasks, connector processes, or user permissions while executing this plan.
- The Agent publishes `UI Library` and enables it in `Desktop UI UX`; the final handoff teaches the user how to publish, enable, and accept Library updates manually later.

## Artifact Map

### Figma file: `UI Library`

- `Cover / Guide / License`: ownership, Obra attribution, MIT license, usage rules, release checklist.
- `Colors`: 12 collection inventory, mode and alias documentation, Light/Dark contrast samples.
- `Typography`: 18 Obra styles, font mapping, Chinese/English/numeric/code samples.
- `Icons`: Lucide sizing, stroke, accessible naming, approved icon inventory.
- `Shadows`: 10 effect styles and elevation usage.
- `Obra Components`: complete Obra component masters and audit index.
- `OpenDesign / Shell & Navigation`: Windows title bar, App Rail, contextual sidebar, task header, history item.
- `OpenDesign / Conversation`: messages, composer, reasoning/tool groups, attachment/search/model controls.
- `OpenDesign / Task Status`: R1 panel, step/status components, error/empty states.
- `OpenDesign / Approval`: H1 dock, requests, risk and permission variants.
- `OpenDesign / Connectors`: connector cards/details, lifecycle states, policies, tools, logs.
- `OpenDesign / Settings`: settings navigation, appearance, archived tasks.
- `Internal`: source inventory, build manifest, QA boards, temporary comparison frames.

### Figma file: `Desktop UI UX`

- `Cover & Flow Map`: scope, sources, Current/Proposed legend, screen and prototype map.
- `Light Screens`: 15 Light product frames.
- `Dark Screens`: 15 Dark product frames.
- `Prototype / Task Flow`: Light and Dark task flows.
- `Prototype / Connector Flow`: Light and Dark connector flows.
- `Prototype / Task Management`: Light and Dark task-management flows.
- `Explorations / Archive`: rejected alternatives and superseded frames only.

### Local audit artifacts

- Create: `output/figma/opendesign-desktop-redesign-20260803/run-state.json`
- Create: `output/figma/opendesign-desktop-redesign-20260803/library/`
- Create: `output/figma/opendesign-desktop-redesign-20260803/product/`

`run-state.json` records Figma file keys, page IDs, collection/style/component counts, screen IDs, prototype start IDs, last completed task, and screenshot filenames. It is an execution ledger, not a product source file.

Initialize it with this exact shape before Task 1 completes:

```json
{
  "runId": "opendesign-desktop-redesign-20260803",
  "lastCompletedTask": 0,
  "source": {
    "obraFileKey": "YuluzWgcf2p86APcaHFsVG",
    "claudeFileKey": "3SGacpfROj3tJ7dLwiQ3kv",
    "audit": {}
  },
  "library": {
    "fileKey": "",
    "pages": {},
    "collections": {},
    "styles": {},
    "components": {},
    "acceptance": {}
  },
  "product": {
    "fileKey": "VVtksH7vuLAVTlOCavVa8s",
    "pages": {},
    "screens": [],
    "prototypeStarts": {},
    "acceptance": {}
  },
  "screenshots": []
}
```

---

### Task 1: Rehydrate sources and prove the Obra-duplicate path

**Files:**

- Inspect: Obra file `YuluzWgcf2p86APcaHFsVG`
- Inspect: product file `VVtksH7vuLAVTlOCavVa8s`
- Inspect: Claude file `3SGacpfROj3tJ7dLwiQ3kv`
- Create: `output/figma/opendesign-desktop-redesign-20260803/run-state.json`

**Interfaces:**

- Produces `sourceAudit`: `{ collections, variables, textStyles, effectStyles, components, componentSets, pages, externalDependencies }`
- Produces `productBaseline`: `{ pages, variables, styles, components, children }`
- Produces `duplicationCapability`: `mcp-supported | browser-supported | unavailable`

- [ ] **Step 1: Read the approved spec and execution prerequisites**

  Read the source spec completely, then invoke the required Figma skills before the corresponding tools. Record the active Figma account/team context without changing either source file.

- [ ] **Step 2: Audit the complete Obra source**

  Read file-level metadata rather than node `842:49174` alone. Record 12 collections, 564 variables, 18 text styles, 10 effect styles, every component/component set, every page, and every external reference.

- [ ] **Step 3: Audit the product baseline**

  Read `Desktop UI UX` and confirm the previously observed baseline: one page, zero product children, and no local variable/style/component system. If content now exists, capture metadata and screenshots and stop before overwriting or reorganizing it.

- [ ] **Step 4: Capture structural reference evidence**

  Capture only Claude desktop shell facts needed by the spec: title-bar separation, navigation hierarchy, contextual sidebar behavior, centered conversation rhythm, sticky composer, and secondary panel behavior. Record that no Claude asset will be imported.

- [ ] **Step 5: Test whole-file duplication capability without mutating the product file**

  Determine whether the active Figma connector can duplicate the complete Obra Community file into the user's team/drafts while preserving file-level resources. Set `duplicationCapability` to `agent-supported` only when the capability explicitly preserves variables, styles, component keys/properties, and aliases.

- [ ] **Step 6: Enforce the duplication gate**

  If `duplicationCapability` is `mcp-supported` or `browser-supported`, use that path in Task 2. If it is `unavailable`, report the exact technical limitation and stop. Do not create a blank substitute.

- [ ] **Step 7: Save preflight evidence**

  Write the source counts, product baseline, duplication decision, and screenshot filenames to `run-state.json`. Verify that no Figma mutation occurred during Task 1.

### Task 2: Create `UI Library` from the complete Obra duplicate

**Files:**

- Create/rename: Figma file `UI Library`
- Update: `output/figma/opendesign-desktop-redesign-20260803/run-state.json`

**Interfaces:**

- Consumes `sourceAudit` and `duplicationCapability`
- Produces `libraryFileKey`
- Produces `duplicateAudit` with the same schema as `sourceAudit`

- [ ] **Step 1: Duplicate the complete source file**

  Duplicate the entire Obra file using the confirmed path. Rename the resulting file exactly `UI Library`. Do not delete pages or resources in the same operation.

- [ ] **Step 2: Read back the new file identity**

  Record `libraryFileKey`, file name, owning team/project, and initial page IDs. Verify that the source Obra file remains unchanged.

- [ ] **Step 3: Compare file-level counts**

  Read the duplicate and compare collection, variable, text-style, effect-style, component, component-set, and page counts with `sourceAudit`.

- [ ] **Step 4: Compare variable structure**

  Verify all 12 collections and 564 variables match source names, types, scopes, modes, aliases, values, and code syntax. Verify the Separator collection exists with zero variables.

- [ ] **Step 5: Compare styles and components**

  Verify all 18 text styles, 10 effect styles, component properties, variants, and nested-instance relationships remain present.

- [ ] **Step 6: Stop on any duplication loss**

  If any count or structural relationship differs, preserve the duplicate for diagnosis and stop. Do not repair hundreds of resources by approximation.

- [ ] **Step 7: Save the creation checkpoint**

  Update `run-state.json` with `libraryFileKey`, initial counts, and the successful equality checks. Capture the initial file overview in `library/02-obra-duplicate-baseline.png`.

### Task 3: Build the source inventory and protect the Obra system

**Files:**

- Modify: `UI Library` page `Internal`
- Update: `run-state.json`

**Interfaces:**

- Consumes `duplicateAudit`
- Produces `sourceComponentManifest[]`: `{ sourcePage, nodeId, key, name, type, properties, variantCount, nestedDependencies, category }`
- Categories: `Action`, `Input`, `Selection`, `Navigation`, `Overlay`, `Data Display`, `Feedback`, `Layout`, `Utility`

- [ ] **Step 1: Create the protected inventory section**

  Create `Internal / Source Inventory` without moving or renaming component masters. Add source file ID, duplicate date, license, and the expected counts.

- [ ] **Step 2: Inventory every component and component set**

  Enumerate every Obra component master and component set. Assign each item to exactly one category and record its properties, variants, nested dependencies, and source page.

- [ ] **Step 3: Inventory variables and styles**

  Add a compact inventory for the 12 collections, 564 variables, 18 text styles, and 10 effects. Link every inventory row to the exact source page or section node ID recorded by the audit.

- [ ] **Step 4: Mark protected nodes**

  Add plugin data under namespace `opendesign-ui` with `artifact_key=obra-source`, `phase=inventory`, and `source_node_id` set to the exact original node ID recorded in that manifest row. Do not change public component property names.

- [ ] **Step 5: Verify manifest completeness**

  Assert that each component/component set discovered in `sourceAudit` has exactly one manifest row and no target master is unaccounted for.

- [ ] **Step 6: Capture inventory evidence**

  Screenshot the inventory overview and export the manifest counts to `run-state.json`.

### Task 4: Restructure documentation without damaging Obra resources

**Files:**

- Modify: all pages in `UI Library`
- Preserve: all protected variables, styles, components, and license content
- Update: `run-state.json`

**Interfaces:**

- Produces page IDs for the 13 approved Library pages
- Preserves `sourceComponentManifest` node/key relationships

- [ ] **Step 1: Identify removable documentation frames**

  From the duplicate, identify Obra's blue explanatory frames separately from component masters, variable samples, style samples, license text, and attribution.

- [ ] **Step 2: Move license and guide content first**

  Create or rename `Cover / Guide / License`, move the MIT license and required attribution into it, and capture a screenshot before deleting any documentation frame.

- [ ] **Step 3: Create the approved page structure**

  Ensure the 13 pages exist in the approved order. Rehome documentation and component sections in small batches while retaining component identities and internal references.

- [ ] **Step 4: Remove only blue documentation frames**

  Delete only frames proven to be documentation decoration. Never delete a frame containing a protected master, variable-bound sample needed for QA, style definition, license, or attribution.

- [ ] **Step 5: Re-run the protected-resource audit**

  Recount variables, styles, components, and component sets. Expected values: 12 collections, 564 variables, 18 text styles, 10 effects, and component/component-set counts equal to `sourceAudit`.

- [ ] **Step 6: Verify no external references were introduced**

  Read back all variables, styles, and nested instances. Record every external reference; expected result is zero after the duplicate cleanup.

- [ ] **Step 7: Save the documentation checkpoint**

  Capture the page list and Cover/Guide/License screenshot. Update `run-state.json` with all 13 page IDs.

### Task 5: Document foundations, themes, typography, icons, and shadows

**Files:**

- Modify: `Colors`, `Typography`, `Icons`, `Shadows`
- Update: `run-state.json`

**Interfaces:**

- Consumes preserved Obra collections/styles
- Produces Light/Dark foundation QA boards
- Produces icon rules: `{ family: Lucide, sizes: [16,18,20,24], stroke: source-consistent }`

- [ ] **Step 1: Build the variable-collection guide**

  On `Colors`, show all 12 collections, mode names, alias direction, intended scopes, and code syntax examples. Include Light/Dark semantic and chart samples without hard-coded duplicate colors.

- [ ] **Step 2: Build typography specimens**

  On `Typography`, show all 18 Obra text styles with Inter English/numbers, Noto Sans SC Chinese, mixed-language text, and monospace code/log samples. Document font fallback and truncation checks.

- [ ] **Step 3: Build the Lucide guide**

  On `Icons`, document allowed sizes, consistent stroke treatment, accessible Chinese names, Tooltip behavior, and Instance Swap usage. Remove or archive any non-Lucide product icon experiment.

- [ ] **Step 4: Build the effects guide**

  On `Shadows`, show all 10 effects in Light/Dark surfaces and document when borders replace shadows.

- [ ] **Step 5: Verify the no-custom-blue rule**

  Inspect new guide frames for literal blue fills or new blue semantic variables. Obra's preserved Brand collection may remain, but OpenDesign product examples use Obra Slate semantics.

- [ ] **Step 6: Run visual QA**

  Capture Light/Dark foundation screenshots at original detail. Check text clipping, incorrect font fallback, broken aliases, inaccessible contrast, padding, radii, and effects.

- [ ] **Step 7: Save the foundation checkpoint**

  Update `run-state.json` with guide-frame IDs and screenshots.

### Task 6: Audit the complete Obra component system after reorganization

**Files:**

- Modify: `Obra Components`, `Internal`
- Update: `run-state.json`

**Interfaces:**

- Consumes `sourceComponentManifest`
- Produces `componentAudit[]`: `{ key, targetNodeId, category, propertiesMatch, variantsMatch, dependenciesInternal, lightDarkVerified }`

- [ ] **Step 1: Build the Obra component index**

  On `Obra Components`, create category navigation and instance samples that link back to every protected component/component set without duplicating masters.

- [ ] **Step 2: Verify actions, inputs, selections, and navigation**

  For every manifest row in `Action`, `Input`, `Selection`, and `Navigation`, compare names, property definitions, variant counts, nested dependencies, Auto Layout, and theme-variable behavior with the source audit.

- [ ] **Step 3: Verify overlays, data display, feedback, layout, and utilities**

  Perform the same checks for `Overlay`, `Data Display`, `Feedback`, `Layout`, and `Utility` until every manifest row has an audit result.

- [ ] **Step 4: Verify state coverage visually**

  Capture category boards in Light/Dark and inspect Default, Hover, Focus, Pressed, Disabled, Selected, loading, empty, success, warning, and error where the source component exposes them.

- [ ] **Step 5: Verify complete coverage**

  Assert `componentAudit.length == sourceComponentManifest.length`, every result has `propertiesMatch=true`, `variantsMatch=true`, and `dependenciesInternal=true`.

- [ ] **Step 6: Save the component-system checkpoint**

  Update `run-state.json` with the component audit totals and screenshot filenames.

### Task 7: Build OpenDesign Shell and Navigation components

**Files:**

- Modify: `OpenDesign / Shell & Navigation`
- Update: `run-state.json`

**Interfaces:**

- Produces `Window/Title Bar`
- Produces `Navigation/App Rail`
- Produces `Navigation/Context Sidebar`
- Produces `Navigation/Task Item`
- Produces `Task/Header`
- Produces `Shell/Desktop`

- [ ] **Step 1: Build the Windows title bar**

  Create a 40px `Window/Title Bar` with draggable region, sidebar toggle, back/forward states, and Windows minimize, maximize/restore, and close controls. Reuse the current Tauri title-bar control geometry as the platform-chrome reference; these three Windows controls are platform chrome and are not counted as product-icon exceptions to the Lucide rule.

- [ ] **Step 2: Build the 56px App Rail**

  Create Tasks, Connectors, and Settings destinations with Default, Hover, Focus, Selected, and unread/attention states. Expose destination and icon as properties.

- [ ] **Step 3: Build the 240px contextual sidebar**

  Add header, grouped sections, scroll region, empty/loading/error states, and collapsed behavior. The Rail remains visible when the contextual sidebar collapses.

- [ ] **Step 4: Build task-history items**

  Add useful-title, active, unread, running, waiting-approval, failed, archived, and overflow-menu states. Use “新任务” as fallback; do not use `New Chat`.

- [ ] **Step 5: Build the sticky task header**

  Add task title, authoritative runtime status, R1 toggle, and task menu. Include rename/archive/delete overlays using Obra Menu/Dialog/Alert Dialog instances.

- [ ] **Step 6: Compose the desktop shell**

  Compose `Shell/Desktop` at 1440×900 with 40px title bar, 56px Rail, 240px sidebar, conversation region, sticky composer slot, and optional approximately 304px R1 slot.

- [ ] **Step 7: Verify shell states**

  Validate full sidebar plus R1 at 1440px, full sidebar without R1, collapsed sidebar plus R1, and approximately 900px auto-collapse behavior in Light/Dark.

- [ ] **Step 8: Save the shell checkpoint**

  Capture all shell combinations and record component IDs and responsive annotations in `run-state.json`.

### Task 8: Build Conversation, Composer, and message-state components

**Files:**

- Modify: `OpenDesign / Conversation`
- Update: `run-state.json`

**Interfaces:**

- Produces `Conversation/User Message`
- Produces `Conversation/Assistant Message`
- Produces `Conversation/Reasoning Group`
- Produces `Conversation/Tool Operation Group`
- Produces `Composer/Main`
- Produces `Composer/Attachment`
- Produces `Composer/Model & Effort`

- [ ] **Step 1: Build user and Assistant messages**

  User messages use right-aligned bubbles; Assistant messages use flat content. Include text, mixed Chinese/English, code, table, file, and long-content samples.

- [ ] **Step 2: Build reasoning and tool-operation groups**

  Add collapsed/expanded, running, completed, failed, rejected, and technical-detail states. Primary labels are “思考过程”和“工具操作”.

- [ ] **Step 3: Build the sticky Composer**

  Add multiline input, attachment preview, Add Attachment, Search, approval-mode control, model, effort, Send, Stop, disabled, focused, draft-preserved, and creation-failed states.

- [ ] **Step 4: Localize visible and accessible labels**

  Replace `Add Attachment`, `Auto`, `Reasoning`, `tool call`, and English-only status labels. Annotate accessible names and keyboard order.

- [ ] **Step 5: Verify click targets**

  Ensure full-card click regions work, nested icons do not intercept intended controls, and disabled Copy/Export either explains why or is omitted.

- [ ] **Step 6: Run content QA**

  Capture Light/Dark boards with long Chinese titles, mixed-language model names, multiline attachments, code, tables, errors, and sticky placement. Check clipping and 24px minimum targets.

- [ ] **Step 7: Save the conversation checkpoint**

  Record component IDs, property matrices, and screenshots in `run-state.json`.

### Task 9: Build R1 Task Status and H1 Approval components

**Files:**

- Modify: `OpenDesign / Task Status`, `OpenDesign / Approval`
- Update: `run-state.json`

**Interfaces:**

- Produces `Task Status/R1 Panel`
- Produces `Task Status/Step`
- Produces `Approval/H1 Dock`
- Produces `Approval/Request`
- Permission choices: `deny | once | task | all-tasks`

- [ ] **Step 1: Build R1 panel structure**

  Add header, completed/total count, ordered steps, scroll behavior, collapse control, and meaningful empty state. Do not add Activity or Results tabs.

- [ ] **Step 2: Build authoritative step states**

  Add pending, running, completed, waiting-approval, failed, stopped, and not-authorized states. Annotate that run-level failure/stopped state overrides stale running visuals.

- [ ] **Step 3: Build the H1 dock**

  Place the dock immediately above Composer. Support one or multiple simultaneous request cards without blocking conversation scrolling.

- [ ] **Step 4: Build approval-request content**

  Include tool name, user-language action, target connector, affected objects, source step, risk, reversible/irreversible status, and collapsible parameters/technical details.

- [ ] **Step 5: Build permission choices**

  Provide 拒绝、仅允许这一次、允许此任务、允许所有任务. For high-risk/reserved operations expose only 拒绝 and 仅允许这一次.

- [ ] **Step 6: Build rejection recovery**

  Present “操作未获授权” with actions to request again, modify the task, or continue other steps. Do not use generic `Execution failed` as the primary label.

- [ ] **Step 7: Verify cross-component states**

  Compose running, waiting approval, approved, rejected, failed, and stopped examples using Shell, Conversation, R1, H1, and Composer instances in Light/Dark.

- [ ] **Step 8: Save the status/approval checkpoint**

  Record component IDs, state rules, and screenshots in `run-state.json`.

### Task 10: Build Connector and Settings components

**Files:**

- Modify: `OpenDesign / Connectors`, `OpenDesign / Settings`
- Update: `run-state.json`

**Interfaces:**

- Produces `Connector/List Item`, `Connector/Header`, `Connector/Overview`, `Connector/Tools`, `Connector/Logs`, `Connector/Policy`
- Produces `Settings/Navigation`, `Settings/Appearance`, `Settings/Archived Task`

- [ ] **Step 1: Build connector navigation and header**

  Add catalog/installed sections, current selection, connector name, user-language description, lifecycle status, tool count, and primary lifecycle action.

- [ ] **Step 2: Build Overview, Tools, and Logs tabs**

  Overview contains purpose and lifecycle; Tools contains policies 始终允许/每次询问/阻止; Logs contains pause/refresh/clear plus explicit empty/loading/error/paused states.

- [ ] **Step 3: Build lifecycle states**

  Add not installed, installing, installed-stopped, starting, healthy, stopped, install failed, start failed, and health-check failed.

- [ ] **Step 4: Build Advanced and destructive actions**

  Put Server ID, Endpoint, version, port, and low-level metadata under Advanced. Put Uninstall in a secondary menu and confirm it with Obra Alert Dialog.

- [ ] **Step 5: Build the Settings workspace**

  Add first-class Settings shell with Appearance and Archived Tasks navigation, not a modal.

- [ ] **Step 6: Build Appearance and Archive states**

  Appearance supports Light, Dark, and System. Archived Tasks supports actionable empty, list, restore, and permanent-delete confirmation.

- [ ] **Step 7: Run component QA**

  Capture Light/Dark connector and settings boards. Check technical-information hierarchy, state labels, log empty surfaces, destructive emphasis, keyboard focus, and theme selection.

- [ ] **Step 8: Save the connector/settings checkpoint**

  Record component IDs, property matrices, and screenshots in `run-state.json`.

### Task 11: Complete Library structural, visual, and dependency QA

**Files:**

- Inspect: all pages in `UI Library`
- Modify: `Internal` QA section only for audit results
- Update: `run-state.json`

**Interfaces:**

- Produces `libraryAcceptance`: `{ variables, styles, obraComponents, openDesignComponents, externalDependencies, themeParity, licensePreserved }`

- [ ] **Step 1: Re-run exact foundation counts**

  Assert 12 collections, 564 variables, 18 text styles, and 10 effects. Compare every variable field with `sourceAudit`.

- [ ] **Step 2: Re-run complete Obra component coverage**

  Assert every `sourceComponentManifest` row still resolves to its target master with matching properties, variants, and internal dependencies.

- [ ] **Step 3: Audit OpenDesign component boundaries**

  Confirm Shell/Nav, Conversation, Task Status, Approval, Connectors, and Settings components use nested Obra instances and variable bindings rather than detached duplicates.

- [ ] **Step 4: Audit external dependencies**

  Read every local variable alias, style reference, nested instance, and icon. Expected result: zero external variable/style/component dependencies and Lucide-only product icons.

- [ ] **Step 5: Audit Light/Dark parity**

  Switch representative foundations and every OpenDesign component board between modes. Verify no hard-coded theme color, missing state, clipped label, or broken contrast.

- [ ] **Step 6: Audit license and documentation**

  Confirm MIT license, Obra attribution, usage guide, Library name, page order, and internal source inventory are present.

- [ ] **Step 7: Capture the Library handoff set**

  Save screenshots for Cover, Colors, Typography, Icons, Shadows, Obra index, and every OpenDesign component page in `library/`.

- [ ] **Step 8: Stop on any failed acceptance item**

  Correct the failing Library item and rerun the specific structural readback and screenshot before setting `libraryAcceptance` to passed.

### Task 12: Publish Library and enable product consumption

**Files:**

- Modify: published state of `UI Library`
- Modify: enabled Library list of `Desktop UI UX`
- Update: `run-state.json`

**Interfaces:**

- Consumes passed `libraryAcceptance`
- Produces `libraryAvailableInProduct=true`

- [ ] **Step 1: Prepare the publish record**

  Record the `UI Library` URL, exact counts, external-dependency result, component-page screenshots, release title `OpenDesign UI Library 1.0`, and the current user authorization for publication.

- [ ] **Step 2: Publish `UI Library`**

  Publish the complete Library through a supported Figma MCP capability. If no such capability exists, use the authenticated Figma interface in Microsoft Edge to publish it. Do not change team members, seats, projects, permission levels, or billing settings.

- [ ] **Step 3: Enable `UI Library` in `Desktop UI UX`**

  Add the published `UI Library` to `Desktop UI UX` through a supported MCP capability or the authenticated Figma interface. Confirm the enabled library name and source file key before product composition.

- [ ] **Step 4: Verify consumption read-only**

  In `Desktop UI UX`, search for at least one Obra foundation component and one OpenDesign component from `UI Library`, instantiate each in a temporary `Cover & Flow Map / Library Link Check` section, and verify they remain linked remote instances.

- [ ] **Step 5: Remove the temporary verification frame**

  Delete only the temporary frame after successful readback. Set `libraryAvailableInProduct=true` in `run-state.json`.

### Task 13: Prepare the product-file structure and flow map

**Files:**

- Modify: `Desktop UI UX`
- Update: `run-state.json`

**Interfaces:**

- Consumes `productBaseline` and `libraryAvailableInProduct=true`
- Produces the seven approved product page IDs
- Produces `screenManifest[]`: `{ scenario, theme, frameId, status, currentOrProposed }`

- [ ] **Step 1: Re-audit the target before mutation**

  Confirm the product file still matches the Task 1 baseline or document every user-created change. Preserve any new user work and stop if the approved page structure would overwrite it.

- [ ] **Step 2: Create the seven-page structure**

  Create or rename pages to Cover & Flow Map, Light Screens, Dark Screens, the three Prototype pages, and Explorations / Archive.

- [ ] **Step 3: Build Cover & Flow Map**

  Add product goal, source hierarchy, Library link, Light/Dark legend, Current/Proposed legend, 15-scene inventory, and six prototype-path entries.

- [ ] **Step 4: Add layout guides**

  Create 1440×900 section guides. Use four slash-separated screen-name segments, with exact names such as `Screen/Task/Running/Light`, `Screen/Connector/Healthy/Dark`, and `Screen/Settings/Appearance/Light`. Do not create local color, spacing, radius, text, effect, or component systems.

- [ ] **Step 5: Verify remote-only consumption**

  Inspect the first shell instance and confirm its components/styles/variables resolve to `UI Library`. Expected local foundation counts remain zero.

- [ ] **Step 6: Save the product-structure checkpoint**

  Record page IDs, Cover screenshot, and the empty `screenManifest` in `run-state.json`.

### Task 14: Compose the first four Task/Conversation scenes in both themes

**Files:**

- Modify: `Light Screens`, `Dark Screens`
- Update: `screenManifest`, `run-state.json`

**Interfaces:**

- Produces `Task/New`, `Task/Conversation`, `Task/Streaming`, `Task/Running+Progress` in Light/Dark

- [ ] **Step 1: Compose New Task**

  Use Shell and Composer instances with an actionable engineering-task empty state, example goals, and enabled-connector summary. Create Light and Dark frames by variable mode.

- [ ] **Step 2: Compose Normal Conversation**

  Use realistic RFEM content with useful task title, sticky header, user/Assistant messages, collapsed reasoning/tool groups, code/table samples, and sticky Composer.

- [ ] **Step 3: Compose Streaming / Thinking**

  Show active generation, localized “思考过程”, Stop control, partial Assistant content, accessible live-state annotation, and Reduced Motion note.

- [ ] **Step 4: Compose Running with R1**

  Show 56px Rail, 240px task history, readable central conversation, and open R1 panel simultaneously at 1440×900. Use a four-step plan with an authoritative active step.

- [ ] **Step 5: Verify both themes**

  Capture eight screenshots and compare layout, contrast, typography, status, sticky regions, and remote-instance linkage. Dark frames must not contain duplicated local component masters.

- [ ] **Step 6: Save the task-foundation checkpoint**

  Add eight entries to `screenManifest` and record screenshot names.

### Task 15: Compose the remaining four Task/Conversation scenes in both themes

**Files:**

- Modify: `Light Screens`, `Dark Screens`
- Update: `screenManifest`, `run-state.json`

**Interfaces:**

- Produces `Task/Waiting Approval`, `Task/Completed`, `Task/Run Failure`, `Task/Agent Server Error` in Light/Dark

- [ ] **Step 1: Compose Waiting Approval**

  Show H1 above Composer, one primary and one secondary request, all four permission options on normal risk, restricted options on high risk, and R1 waiting state.

- [ ] **Step 2: Compose Completed**

  Show completed task status, coherent R1 completion, final Assistant result, useful follow-up actions, and no stale running state.

- [ ] **Step 3: Compose Run Failure / Retry**

  Show a localized failure summary, impact, Retry/Modify/New Task actions, preserved draft, failed R1 step, and collapsed technical details containing a realistic protocol exception.

- [ ] **Step 4: Compose Agent Server / Initialization Error**

  Show a fast persistent Banner rather than indefinite Skeleton, preserved Composer draft, retry connection action, and explanatory product language.

- [ ] **Step 5: Verify rejection and error semantics**

  Confirm no blank Assistant message, raw exception as primary copy, contradictory running state, unexplained disabled action, or misuse of authorization rejection as a system crash.

- [ ] **Step 6: Verify both themes and save checkpoint**

  Capture eight screenshots, add eight `screenManifest` entries, and record state annotations.

### Task 16: Compose five Connector scenes in both themes

**Files:**

- Modify: `Light Screens`, `Dark Screens`
- Update: `screenManifest`, `run-state.json`

**Interfaces:**

- Produces `Connector/Catalog`, `Connector/Not Installed`, `Connector/Installing`, `Connector/Healthy`, `Connector/Stopped or Error` in Light/Dark

- [ ] **Step 1: Compose Connector Catalog**

  Show catalog and installed grouping, useful descriptions, lifecycle badges, search/empty behavior, and user-language naming.

- [ ] **Step 2: Compose Not Installed**

  Show purpose, capabilities, required permissions, Install action, Advanced disclosure, and no premature tool list.

- [ ] **Step 3: Compose Installing**

  Show deterministic installation progress. Include Cancel only when the inspected Current code exposes a cancellation action; otherwise show Close plus a note that installation continues, and mark that note Proposed if it is not implemented.

- [ ] **Step 4: Compose Healthy / Running**

  Show Overview/Tools/Logs tabs, healthy runtime, available tools, policy controls, lifecycle action, and Advanced metadata.

- [ ] **Step 5: Compose Stopped or Error with Logs**

  Show stopped/failed status, Start/Recheck, actionable log state, pause/refresh/clear, technical detail disclosure, and secondary Uninstall confirmation.

- [ ] **Step 6: Verify both themes**

  Capture ten screenshots and inspect lifecycle consistency, tab state, log surfaces, technical hierarchy, destructive emphasis, and remote-instance linkage.

- [ ] **Step 7: Save the connector checkpoint**

  Add ten `screenManifest` entries and record screenshot names.

### Task 17: Compose two Settings scenes and all component-state boards in both themes

**Files:**

- Modify: `Light Screens`, `Dark Screens`
- Update: `screenManifest`, `run-state.json`

**Interfaces:**

- Produces `Settings/Appearance`, `Settings/Archived Tasks` in Light/Dark
- Produces seven paired state-board groups

- [ ] **Step 1: Compose Appearance**

  Show Settings as a first-class workspace with Appearance/Archived navigation and Light/Dark/System theme choices, current selection, preview, and keyboard/focus annotations.

- [ ] **Step 2: Compose Archived Tasks**

  Show actionable empty state plus populated restore/permanent-delete examples using Obra Dialog/Alert Dialog.

- [ ] **Step 3: Build model/effort and history-management boards**

  Include model, effort, menu, mark unread, rename, archive, delete, Dialog, and Alert Dialog states in Light/Dark.

- [ ] **Step 4: Build Composer and approval boards**

  Include attachment, search, authorization mode, H1 requests, multiple requests, risk restrictions, rejection, and recovery in Light/Dark.

- [ ] **Step 5: Build task and notification boards**

  Include loading, empty, unread, Banner, Toast, inline error, server error, run failure, and draft-preservation states in Light/Dark.

- [ ] **Step 6: Build connector-policy and log boards**

  Include allow/ask/block, lifecycle, health, log empty/loading/paused/error, and Advanced states in Light/Dark.

- [ ] **Step 7: Verify complete theme parity**

  Confirm both Settings frames and every state-board group exist in both modes, use Library instances, and contain Current/Proposed and accessibility annotations.

- [ ] **Step 8: Save the settings/state checkpoint**

  Add four Settings `screenManifest` entries and record paired state-board IDs and screenshots.

### Task 18: Wire all three prototype flows in Light and Dark

**Files:**

- Modify: `Prototype / Task Flow`, `Prototype / Connector Flow`, `Prototype / Task Management`
- Update: `run-state.json`

**Interfaces:**

- Produces six flow starts: `Task-Light`, `Task-Dark`, `Connector-Light`, `Connector-Dark`, `TaskManagement-Light`, `TaskManagement-Dark`

- [ ] **Step 1: Wire the Light task flow**

  Connect New Task → Running → Waiting Approval → Continue → Completed. Include deny/recovery branch, R1 toggle, model/effort menu, and the Current Composer Stop action leading to an annotated stopped state.

- [ ] **Step 2: Wire the Dark task flow**

  Repeat the complete interaction path using Dark frames and matching overlay states; do not link the Dark entry into Light screens.

- [ ] **Step 3: Wire both Connector flows**

  Connect Catalog → Not Installed → Installing → Healthy → Tools/Logs and the Stopped/Error recovery branch in Light and Dark.

- [ ] **Step 4: Wire both Task Management flows**

  Connect task menu → Rename → Archive → Settings/Archived Tasks → Restore in Light and Dark; include permanent-delete confirmation as a secondary branch.

- [ ] **Step 5: Walk all six starts**

  From each start, verify every required transition, overlay close action, branch, and return path. Record dead ends and correct them before continuing.

- [ ] **Step 6: Verify terminology and theme isolation**

  Inspect prototype labels for Thread/会话/MCP Server/Tool Call/Interrupt/Resume leakage and ensure each Light/Dark flow remains within its theme.

- [ ] **Step 7: Save the prototype checkpoint**

  Record six start IDs, transition counts, walkthrough results, and screenshots in `run-state.json`.

### Task 19: Final product QA and handoff

**Files:**

- Inspect: all seven `Desktop UI UX` pages
- Inspect: `UI Library`
- Update: `run-state.json`

**Interfaces:**

- Produces `productAcceptance`
- Produces final Figma URLs and audit summary

- [ ] **Step 1: Verify screen inventory**

  Assert exactly 15 approved scenarios exist in Light and Dark, yielding 30 core 1440×900 frames, plus paired component-state boards.

- [ ] **Step 2: Verify product-file purity**

  Assert product screens consume remote `UI Library` variables, styles, and components. Expected result: no duplicate local foundation collections or component system.

- [ ] **Step 3: Verify layout and responsive annotations**

  Inspect all screens for 40px title bar, 56px Rail, 240px contextual sidebar where applicable, readable approximately 720px conversation column, and optional approximately 304px R1. Confirm 1440px coexistence and approximately 900px sidebar-collapse annotation.

- [ ] **Step 4: Verify state consistency**

  Check runtime, R1 steps, H1 requests, errors, rejection, completion, connector lifecycle, and theme selection for contradictions. A failed/stopped run cannot display a stale running step.

- [ ] **Step 5: Verify accessibility**

  Check WCAG 2.2 AA contrast targets, Focus Ring, keyboard order annotations, minimum target sizing, non-color status cues, accessible names, Tooltips, and Reduced Motion notes.

- [ ] **Step 6: Verify visual quality**

  Compare screenshots for broken Auto Layout, clipping, overlap, padding, margins, font fallback, border/radius errors, icon inconsistency, excessive shadow, custom blue leakage, and Light/Dark drift.

- [ ] **Step 7: Verify all six prototype starts**

  Walk task, connector, and task-management flows in both themes. Expected result: six complete paths with no dead end on required actions.

- [ ] **Step 8: Capture final evidence**

  Save Cover/Flow Map, 30 core frames, paired state boards, and prototype overview screenshots under `product/`. Update `run-state.json` with final counts and passed checks.

- [ ] **Step 9: Report the handoff without changing code**

  Return the `UI Library` and `Desktop UI UX` URLs, Library audit counts, screen/prototype inventory, Current/Proposed notes, manual update reminder, and any confirmed limitation. State explicitly that application code and running services were not changed.

## Verification Checklist

- [ ] The execution begins from a full Obra duplicate, not a blank approximation.
- [ ] The complete source inventory protects all Obra variables, styles, components, properties, variants, and aliases.
- [ ] `UI Library` contains 12 collections, 564 variables, 18 text styles, and 10 effects.
- [ ] `UI Library` retains the complete Obra component system and has zero external design-system dependencies.
- [ ] `UI Library` contains all approved OpenDesign reusable component domains.
- [ ] The Agent publishes and enables the Library without changing Figma team, seat, project, permission, or billing settings.
- [ ] `Desktop UI UX` contains exactly 30 approved core frames: 15 Light and 15 Dark.
- [ ] Every component-state board has Light and Dark coverage.
- [ ] Task, Connector, and Task Management prototypes each have complete Light and Dark paths.
- [ ] R1 contains authoritative task steps only and no invented Activity/Results tabs.
- [ ] H1 supports four permission choices and restricts high-risk long-term authorization.
- [ ] Connector technical metadata is under Advanced and logs have explicit states.
- [ ] Settings is a first-class workspace with Appearance and Archived Tasks.
- [ ] Errors and authorization rejection use localized summaries with expandable technical details.
- [ ] Product terminology, WCAG 2.2 AA annotations, Lucide-only icons, Slate semantics, and responsive rules are verified.
- [ ] Current and Proposed behaviors are explicitly annotated.
- [ ] No product code, backend state, connector lifecycle, live task, or user permission is changed during Figma execution.
