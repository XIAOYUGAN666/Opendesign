# OpenDesign Figma Design System Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将现有 Obra Figma 文件原地、可回滚地迁移为只有七个顶层 Page 的 OpenDesign 唯一设计系统，并保持有效组件、Variable、Style、Alias 和 Instance 关系。

**Architecture:** 迁移分为不可跳步的十个检查点：建立基线与版本快照、创建目标 Page、归一化 Variables、清理公共 Header/Footer、迁移 Foundations、迁移 Components、清理来源痕迹、重排画布、删除旧 Page、执行全文件验收。所有 Figma 写入通过 `use_figma` 和 Figma Plugin API 完成；每个写入任务先运行只读前置断言，完成后运行独立只读验证并调用 `figma.commitUndo()`。

**Tech Stack:** Figma Design、Figma Plugin API、Codex Figma `use_figma`、PowerShell 文档验证、Git。

**Spec:** `docs/superpowers/specs/2026-08-29-opendesign-figma-design-system-design.md`

## Global Constraints

- 唯一目标文件是 `OCCCTRlop7gBwbAsobYIen`；不创建第二个 Figma 文件。
- 每次调用 `use_figma` 前必须读取并遵循 `figma-use` Skill、Plugin API index 和 `gotchas.md`。
- 每个写入 Page 内容的 `use_figma` 调用最多切换一次 Page，并使用 `await figma.setCurrentPageAsync(page)`；纯文件级资产写入和只读检查不强制切换 Page。
- 禁止调用 `loadAllPagesAsync`、`createImageAsync`、`setPluginData` 或同步设置 `figma.currentPage`。
- 目标 Page 固定为 `01 · Cover`、`02 · Documentation`、`03 · Foundations`、`04 · Components`、`05 · Patterns`、`06 · UX Flows`、`07 · Screens`。
- 不创建 Current、Playground、Archive、Prototype 或来源专属 Page。
- 不改变当前颜色、Spacing、Radius、Shadow 或 Font 视觉基线；Typography 的四个 spacing 修复必须保持 Text Style 当前可见值。
- 不修改 React、Tauri、Agent Server、Provider 或 Desktop runtime 文档。
- 不添加虚假的 Code Syntax 或 Code Connect。
- 不因当前未使用而删除有效组件或 token。
- 所有删除前必须有明确 ID、类型、父节点和只读断言；任何断言失败立即停止当前任务。
- 每个任务的写入与验证放在独立调用中；验证失败时先 Undo 当前任务，不进入下一任务。

## File and State Map

本计划不创建运行时代码文件。实施状态位于以下对象：

| 对象 | 职责 |
| --- | --- |
| Figma file `OCCCTRlop7gBwbAsobYIen` | 唯一被修改的设计资产 |
| `docs/superpowers/specs/2026-08-29-opendesign-figma-design-system-design.md` | 已批准的需求和验收事实源 |
| `docs/superpowers/plans/2026-08-29-opendesign-figma-design-system-migration.md` | 任务顺序、脚本和检查点 |
| Figma Version History | 跨任务恢复点 |
| 每次 `use_figma` 返回的 JSON | 任务前置、结果和验收证据 |

所有下面的 JavaScript 均作为 `mcp__codex_apps__figma_use_figma` 的 `code` 参数执行，并传入：

```json
{
  "fileKey": "OCCCTRlop7gBwbAsobYIen",
  "skillNames": "figma-use"
}
```

---

### Task 1: Lock the Baseline and Create the Recovery Point

**Files:**

- Read: `docs/superpowers/specs/2026-08-29-opendesign-figma-design-system-design.md`
- Modify: Figma Version History only
- Test: read-only Figma inventory

**Interfaces:**

- Consumes: current unmodified Figma file.
- Produces: baseline counts and a named pre-migration Version History snapshot used by every later task.

- [ ] **Step 1: Read the approved Spec and confirm the Figma file key**

Run:

```powershell
Get-Content -Raw docs\superpowers\specs\2026-08-29-opendesign-figma-design-system-design.md
```

Expected: the document status states that the design is confirmed and identifies file key `OCCCTRlop7gBwbAsobYIen`.

- [ ] **Step 2: Run the read-only baseline assertion**

```javascript
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const textStyles = await figma.getLocalTextStylesAsync();
const effectStyles = await figma.getLocalEffectStylesAsync();

let nodes = 0;
let components = 0;
let componentSets = 0;
let instances = 0;
function walk(node) {
  nodes += 1;
  if (node.type === "COMPONENT") components += 1;
  if (node.type === "COMPONENT_SET") componentSets += 1;
  if (node.type === "INSTANCE") instances += 1;
  if ("children" in node) for (const child of node.children) walk(child);
}
walk(figma.root);

const expectedCollections = {
  "---": 2,
  "border radii": 1,
  theme: 1,
  "raw tailwind colors": 1,
  "shadcn colors": 1,
  shadows: 1,
  spacing: 1,
  typography: 1,
  meta: 1,
};
const actualCollections = {};
for (const collection of collections) {
  actualCollections[collection.name] = (actualCollections[collection.name] || 0) + 1;
}
for (const [name, count] of Object.entries(expectedCollections)) {
  if (actualCollections[name] !== count) {
    throw new Error(`Baseline drift: collection ${name} expected ${count}, got ${actualCollections[name] || 0}`);
  }
}
if (figma.root.children.length !== 77) throw new Error(`Baseline drift: expected 77 pages, got ${figma.root.children.length}`);
if (variables.length !== 573) throw new Error(`Baseline drift: expected 573 variables, got ${variables.length}`);
if (textStyles.length !== 22) throw new Error(`Baseline drift: expected 22 text styles, got ${textStyles.length}`);
if (effectStyles.length !== 10) throw new Error(`Baseline drift: expected 10 effect styles, got ${effectStyles.length}`);

return {
  pages: figma.root.children.map((page, index) => ({ index: index + 1, id: page.id, name: page.name })),
  collections: collections.map((collection) => ({ id: collection.id, name: collection.name, variables: collection.variableIds.length })),
  totals: { nodes, components, componentSets, instances, variables: variables.length, textStyles: textStyles.length, effectStyles: effectStyles.length },
};
```

Expected: the call returns 77 Pages, 10 Collections, 573 Variables, 22 Text Styles and 10 Effect Styles without throwing.

- [ ] **Step 3: Create the pre-migration Version History snapshot**

```javascript
const result = await figma.saveVersionHistoryAsync(
  "Before OpenDesign design-system migration",
  "Baseline before consolidating Obra pages, variables, foundations, and components into the OpenDesign single-file architecture."
);
return result;
```

Expected: a Version History result is returned. Record its identifier in the task notes.

- [ ] **Step 4: Confirm that the snapshot did not alter design content**

Rerun Step 2. Expected: all baseline counts remain identical.

---

### Task 2: Create and Order the Seven Target Pages

**Files:**

- Modify: Figma Page tree
- Test: target Page identity, order and initial emptiness

**Interfaces:**

- Consumes: 77-Page baseline and recovery snapshot from Task 1.
- Produces: seven target Pages coexisting with source Pages; later tasks locate them by exact name.

- [ ] **Step 1: Verify that target Pages do not already exist**

```javascript
const targets = [
  "01 · Cover",
  "02 · Documentation",
  "03 · Foundations",
  "04 · Components",
  "05 · Patterns",
  "06 · UX Flows",
  "07 · Screens",
];
const existing = figma.root.children.filter((page) => targets.includes(page.name));
if (existing.length !== 0) throw new Error(`Target pages already exist: ${existing.map((page) => page.name).join(", ")}`);
const thumbnail = figma.root.children.find((page) => page.id === "272:27980" && page.name === "Thumbnail");
if (!thumbnail) throw new Error("Expected Thumbnail page 272:27980 was not found");
return { ready: true, thumbnail: { id: thumbnail.id, children: thumbnail.children.length } };
```

Expected: `{ ready: true }`.

- [ ] **Step 2: Rename Thumbnail, create the other six Pages and place all targets first**

```javascript
const targetNames = [
  "01 · Cover",
  "02 · Documentation",
  "03 · Foundations",
  "04 · Components",
  "05 · Patterns",
  "06 · UX Flows",
  "07 · Screens",
];
const thumbnail = await figma.getNodeByIdAsync("272:27980");
if (!thumbnail || thumbnail.type !== "PAGE" || thumbnail.name !== "Thumbnail") throw new Error("Thumbnail baseline changed");
thumbnail.name = targetNames[0];

const targets = [thumbnail];
for (const name of targetNames.slice(1)) {
  if (figma.root.children.some((page) => page.name === name)) throw new Error(`Refusing duplicate target page: ${name}`);
  const page = figma.createPage();
  page.name = name;
  targets.push(page);
}
for (let index = 0; index < targets.length; index += 1) figma.root.insertChild(index, targets[index]);
figma.commitUndo();
return targets.map((page, index) => ({ index: index + 1, id: page.id, name: page.name, children: page.children.length }));
```

Expected: the first seven Pages use the exact target names. Only Cover initially contains source content.

- [ ] **Step 3: Build the minimal Chinese Documentation frame**

```javascript
const page = figma.root.children.find((node) => node.name === "02 · Documentation");
if (!page) throw new Error("Documentation page missing");
await figma.setCurrentPageAsync(page);
if (page.children.length !== 0) throw new Error("Documentation page is not empty");

const styles = await figma.getLocalTextStylesAsync();
const styleByName = new Map(styles.map((style) => [style.name, style]));
const required = ["heading 1", "heading 2", "paragraph/normal"];
for (const name of required) if (!styleByName.has(name)) throw new Error(`Missing text style: ${name}`);

async function makeText(characters, styleName) {
  const style = styleByName.get(styleName);
  await figma.loadFontAsync(style.fontName);
  const text = figma.createText();
  await text.setTextStyleIdAsync(style.id);
  text.textAutoResize = "HEIGHT";
  text.resize(1152, text.height);
  text.characters = characters;
  return text;
}

const frame = figma.createFrame();
frame.name = "OpenDesign Documentation";
frame.resize(1280, 100);
frame.layoutMode = "VERTICAL";
frame.counterAxisSizingMode = "FIXED";
frame.primaryAxisSizingMode = "AUTO";
frame.paddingTop = 64;
frame.paddingRight = 64;
frame.paddingBottom = 64;
frame.paddingLeft = 64;
frame.itemSpacing = 32;
frame.fills = [{ type: "SOLID", color: { r: 1, g: 1, b: 1 } }];
page.appendChild(frame);

const sections = [
  ["OpenDesign UI/UX Master", "本文件是 OpenDesign 唯一的 UI/UX 设计文件。所有采用的基础、组件、模式、流程和界面都归一化为同一套系统。"],
  ["文件目录", "Cover 用于文件识别；Documentation 维护规则；Foundations 保存基础及其可视化；Components 保存全部主组件与示例；Patterns 保存跨组件模式；UX Flows 保存任务路径；Screens 保存最终界面和原型连接。"],
  ["对象层级", "File 是整个设计仓库；Page 是一级目录；Section 只用于定位和整体移动；Frame 是具体内容容器；Component 是可复用主件；Instance 是主件的使用副本。"],
  ["设计资产关系", "Variables 保存单值 token；Text Styles 和 Effect Styles 组合复合排版与效果；Components 使用这些基础资产；Patterns 组合组件；Screens 使用 Instance，不复制主组件。"],
  ["命名", "Page、Section、Component、Variant、Variable 和 Style 使用英文。说明正文使用中文。来源名称不形成并行子系统。"],
  ["代码同步", "Figma 可以先存在尚未实现的组件。只有真实代码存在时才建立 Code Syntax 或 Code Connect；代码内部 Helper 不要求在 Figma 建立组件。"],
  ["Screens 与 Prototype", "最终窗口、状态和 Prototype 都保存在 Screens。Prototype 直接连接 Screen Frame，不创建独立 Prototype Page。"],
  ["修改与验证", "批量删除或重命名前创建 Version History。修改后检查 Page、Variable、Style、Component、Instance、Alias、Binding、来源文本和画布重叠。"],
];

for (let index = 0; index < sections.length; index += 1) {
  const [title, body] = sections[index];
  frame.appendChild(await makeText(title, index === 0 ? "heading 1" : "heading 2"));
  frame.appendChild(await makeText(body, "paragraph/normal"));
}
figma.commitUndo();
return { page: page.name, frame: frame.id, height: frame.height, sections: sections.length };
```

Expected: one `OpenDesign Documentation` Frame with eight sections.

- [ ] **Step 4: Verify Page state**

```javascript
const targets = ["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"];
const firstSeven = figma.root.children.slice(0, 7).map((page) => page.name);
if (JSON.stringify(firstSeven) !== JSON.stringify(targets)) throw new Error(`Wrong target page order: ${firstSeven.join(" | ")}`);
for (const name of ["03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"]) {
  const page = figma.root.children.find((node) => node.name === name);
  if (!page || page.children.length !== 0) throw new Error(`${name} must still be empty`);
}
const docs = figma.root.children.find((node) => node.name === "02 · Documentation");
if (!docs || docs.children.length !== 1 || docs.children[0].name !== "OpenDesign Documentation") throw new Error("Documentation frame mismatch");
return { pass: true, totalPages: figma.root.children.length };
```

Expected: PASS with 83 total Pages: 77 baseline Pages, minus renamed Thumbnail, plus six new Pages.

---

### Task 3: Normalize Variables and Repair Typography Bindings

**Files:**

- Modify: local Variable Collections, Variables and four Text Style bindings
- Test: collection names, modes, counts, aliases, values and style bindings

**Interfaces:**

- Consumes: the ten baseline Collections.
- Produces: seven target Collections with stable names used by all later Foundations generation.

- [ ] **Step 1: Compute proposed Variable names without writing and reject collisions**

```javascript
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const byId = new Map(variables.map((variable) => [variable.id, variable]));

function kebab(value) {
  return value.trim().toLowerCase().replace(/\s+/g, "-").replace(/-+/g, "-");
}
function targetName(collectionName, current) {
  if (collectionName === "raw tailwind colors") return current.replace(/^tw-raw\//, "");
  if (collectionName === "theme") {
    return current
      .replace(/^theme\/neutrals\//, "neutral/")
      .replace(/^theme\/destructive\//, "destructive/")
      .replace(/^chart colors\/chart /, "chart/");
  }
  if (collectionName === "shadcn colors") {
    return current
      .replace(/^shadcn colors\//, "")
      .split("/")
      .map((segment, index, all) => index === all.length - 1 ? kebab(segment.replace(/^alpha-/, "")) : kebab(segment))
      .join("/");
  }
  if (collectionName === "border radii") {
    if (current.startsWith("out-of-scale/")) return current;
    return current.replace(/^radius-/, "").replace(/\s*\(radius\)$/, "");
  }
  if (collectionName === "spacing") return current.replace(/,/g, "-");
  if (collectionName === "typography") {
    const parts = current.split("/").map((part) => kebab(part));
    if (parts[0] === "font-definitions") parts[0] = "font";
    parts[0] = parts[0].replace(/^heading-(\d)$/, "heading-$1");
    if (/^heading-\d-weight$/.test(parts[1] || "")) parts[1] = "weight";
    if (parts[0] === "paragraph") {
      if (parts[1] === "paragraph-weight") parts[1] = "weight";
      if (parts[1] === "paragraph-bold-weight") parts[1] = "weight-bold";
      if (parts[1] === "paragraph-medium-weight") parts[1] = "weight-medium";
    }
    return parts.join("/");
  }
  if (collectionName === "shadows") {
    const normalized = current.split("/").map(kebab);
    if (normalized.join("/") === "sm/shadow-2/x2") normalized[2] = "x";
    return normalized.join("/");
  }
  return current;
}

const report = [];
for (const collection of collections.filter((item) => !["---", "meta"].includes(item.name))) {
  const proposed = collection.variableIds.map((id) => {
    const variable = byId.get(id);
    return { id, from: variable.name, to: targetName(collection.name, variable.name) };
  });
  const counts = new Map();
  for (const item of proposed) counts.set(item.to, (counts.get(item.to) || 0) + 1);
  const duplicates = [...counts].filter(([, count]) => count > 1);
  if (duplicates.length) throw new Error(`${collection.name} proposed duplicate names: ${JSON.stringify(duplicates)}`);
  report.push({ collection: collection.name, variables: proposed.length, changed: proposed.filter((item) => item.from !== item.to).length });
}
return report;
```

Expected: no collision error.

- [ ] **Step 2: Rename Collections, Modes and Variables, then remove empty/meta Collections**

```javascript
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const byId = new Map(variables.map((variable) => [variable.id, variable]));

function kebab(value) {
  return value.trim().toLowerCase().replace(/\s+/g, "-").replace(/-+/g, "-");
}
function targetName(collectionName, current) {
  if (collectionName === "raw tailwind colors") return current.replace(/^tw-raw\//, "");
  if (collectionName === "theme") {
    return current
      .replace(/^theme\/neutrals\//, "neutral/")
      .replace(/^theme\/destructive\//, "destructive/")
      .replace(/^chart colors\/chart /, "chart/");
  }
  if (collectionName === "shadcn colors") {
    return current
      .replace(/^shadcn colors\//, "")
      .split("/")
      .map((segment, index, all) => index === all.length - 1 ? kebab(segment.replace(/^alpha-/, "")) : kebab(segment))
      .join("/");
  }
  if (collectionName === "border radii") {
    if (current.startsWith("out-of-scale/")) return current;
    return current.replace(/^radius-/, "").replace(/\s*\(radius\)$/, "");
  }
  if (collectionName === "spacing") return current.replace(/,/g, "-");
  if (collectionName === "typography") {
    const parts = current.split("/").map((part) => kebab(part));
    if (parts[0] === "font-definitions") parts[0] = "font";
    parts[0] = parts[0].replace(/^heading-(\d)$/, "heading-$1");
    if (/^heading-\d-weight$/.test(parts[1] || "")) parts[1] = "weight";
    if (parts[0] === "paragraph") {
      if (parts[1] === "paragraph-weight") parts[1] = "weight";
      if (parts[1] === "paragraph-bold-weight") parts[1] = "weight-bold";
      if (parts[1] === "paragraph-medium-weight") parts[1] = "weight-medium";
    }
    return parts.join("/");
  }
  if (collectionName === "shadows") {
    const normalized = current.split("/").map(kebab);
    if (normalized.join("/") === "sm/shadow-2/x2") normalized[2] = "x";
    return normalized.join("/");
  }
  return current;
}

const collectionTargets = {
  "raw tailwind colors": "Color Primitives",
  theme: "Color Theme",
  "shadcn colors": "Color Semantic",
  "border radii": "Radius",
  spacing: "Spacing",
  typography: "Typography",
  shadows: "Shadows",
};

for (const collection of collections) {
  if (collection.name === "---") {
    if (collection.variableIds.length !== 0) throw new Error(`Refusing to delete non-empty separator ${collection.id}`);
    collection.remove();
    continue;
  }
  if (collection.name === "meta") {
    if (collection.variableIds.length !== 1) throw new Error("Meta baseline changed");
    const key = byId.get(collection.variableIds[0]);
    if (!key || key.name !== "key") throw new Error("Meta key baseline changed");
    key.remove();
    collection.remove();
    continue;
  }
  const originalName = collection.name;
  const target = collectionTargets[originalName];
  if (!target) throw new Error(`Unexpected collection ${originalName}`);
  for (const id of [...collection.variableIds]) {
    const variable = byId.get(id);
    variable.name = targetName(originalName, variable.name);
  }
  if (originalName === "shadcn colors") {
    const light = collection.modes.find((mode) => mode.name === "shadcn");
    const dark = collection.modes.find((mode) => mode.name === "shadcn-dark");
    if (!light || !dark || collection.modes.length !== 2) throw new Error("Semantic mode baseline changed");
    collection.renameMode(light.modeId, "Light");
    collection.renameMode(dark.modeId, "Dark");
  } else {
    if (collection.modes.length !== 1) throw new Error(`${originalName} expected one mode`);
    collection.renameMode(collection.modes[0].modeId, "Default");
  }
  collection.name = target;
}
figma.commitUndo();
return (await figma.variables.getLocalVariableCollectionsAsync()).map((collection) => ({ name: collection.name, modes: collection.modes.map((mode) => mode.name), count: collection.variableIds.length }));
```

Expected: seven Collections and 572 Variables.

- [ ] **Step 3: Repair the four Typography spacing Variables and bind the Text Styles**

```javascript
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const typography = collections.find((collection) => collection.name === "Typography");
if (!typography || typography.modes.length !== 1 || typography.modes[0].name !== "Default") throw new Error("Typography collection mismatch");
const modeId = typography.modes[0].modeId;
const variables = await figma.variables.getLocalVariablesAsync();
const byName = new Map(variables.filter((variable) => variable.variableCollectionId === typography.id).map((variable) => [variable.name, variable]));
const styles = new Map((await figma.getLocalTextStylesAsync()).map((style) => [style.name, style]));
const repairs = [
  { variable: "heading-2/spacing", style: "heading 2", value: 28 },
  { variable: "heading-3/spacing", style: "heading 3", value: 24 },
  { variable: "heading-4/spacing", style: "heading 4", value: 20 },
  { variable: "caption/spacing", style: "caption", value: 0 },
];
for (const repair of repairs) {
  const variable = byName.get(repair.variable);
  const style = styles.get(repair.style);
  if (!variable || !style) throw new Error(`Missing repair target ${repair.variable} / ${repair.style}`);
  variable.setValueForMode(modeId, repair.value);
  style.setBoundVariable("paragraphSpacing", variable);
}
figma.commitUndo();
return repairs.map((repair) => ({ variable: repair.variable, style: repair.style, value: byName.get(repair.variable).valuesByMode[modeId] }));
```

Expected: values 28, 24, 20 and 0 with matching `paragraphSpacing` bindings.

- [ ] **Step 4: Run the Variable acceptance test**

```javascript
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const expected = {
  "Color Primitives": { count: 288, modes: ["Default"] },
  "Color Theme": { count: 22, modes: ["Default"] },
  "Color Semantic": { count: 104, modes: ["Light", "Dark"] },
  Radius: { count: 13, modes: ["Default"] },
  Spacing: { count: 28, modes: ["Default"] },
  Typography: { count: 66, modes: ["Default"] },
  Shadows: { count: 51, modes: ["Default"] },
};
if (collections.length !== 7 || variables.length !== 572) throw new Error(`Wrong target totals ${collections.length}/${variables.length}`);
for (const collection of collections) {
  const item = expected[collection.name];
  if (!item) throw new Error(`Unexpected collection ${collection.name}`);
  if (collection.variableIds.length !== item.count) throw new Error(`${collection.name} count mismatch`);
  if (JSON.stringify(collection.modes.map((mode) => mode.name)) !== JSON.stringify(item.modes)) throw new Error(`${collection.name} mode mismatch`);
}
const byId = new Map(variables.map((variable) => [variable.id, variable]));
for (const variable of variables) {
  for (const value of Object.values(variable.valuesByMode)) {
    if (value && typeof value === "object" && value.type === "VARIABLE_ALIAS" && !byId.has(value.id)) throw new Error(`Broken alias in ${variable.name}`);
  }
}
return { pass: true, collections: collections.length, variables: variables.length };
```

Expected: PASS.

---

### Task 4: Normalize the Shared Component Documentation Header and Remove Footers

**Files:**

- Modify: `.Component Page Header` master, `.Component Page Footer` instances and master
- Test: header structure, component property definitions and global footer count

**Interfaces:**

- Consumes: current Internal Components Page and all component documentation instances.
- Produces: a reusable Header with Text only and no Footer dependency; Task 6 moves these cleaned units.

- [ ] **Step 1: Discover and assert the exact shared masters**

```javascript
const internal = await figma.getNodeByIdAsync("1953:9042");
if (!internal || internal.type !== "PAGE" || internal.name !== "Internal Components") throw new Error("Internal Components page mismatch");
const components = internal.findAll((node) => node.type === "COMPONENT");
const headers = components.filter((node) => node.name === ".Component Page Header");
const footers = components.filter((node) => node.name === ".Component Page Footer");
if (headers.length !== 1) throw new Error(`Expected one Header master, got ${headers.length}`);
if (footers.length !== 1) throw new Error(`Expected one Footer master, got ${footers.length}`);
const header = headers[0];
const docsButtons = header.findAll((node) => node.name === "Docs Button");
const textFrames = header.findAll((node) => node.name === "Text");
const propertyKeys = Object.keys(header.componentPropertyDefinitions);
return { header: header.id, footer: footers[0].id, docsButtons: docsButtons.map((node) => ({ id: node.id, type: node.type })), textFrames: textFrames.length, propertyKeys };
```

Expected: one Header, one Footer, at least one Text Frame and one Docs Button/property.

- [ ] **Step 2: Delete Docs Button and its component property from the Header master**

```javascript
const internal = await figma.getNodeByIdAsync("1953:9042");
const header = internal.findOne((node) => node.type === "COMPONENT" && node.name === ".Component Page Header");
if (!header) throw new Error("Header master missing");
const docsButtons = header.findAll((node) => node.name === "Docs Button");
if (docsButtons.length !== 1) throw new Error(`Expected one Docs Button in master, got ${docsButtons.length}`);
docsButtons[0].remove();
for (const key of Object.keys(header.componentPropertyDefinitions)) {
  if (/^Show docs button(?:#|$)/i.test(key)) header.deleteComponentProperty(key);
}
if (header.findAll((node) => node.name === "Text").length === 0) throw new Error("Header Text was lost");
figma.commitUndo();
return { header: header.id, children: header.children.map((node) => node.name), properties: Object.keys(header.componentPropertyDefinitions) };
```

Expected: no Docs Button and no `Show docs button` property; Text remains.

- [ ] **Step 3: Remove every Footer instance, then remove the Footer master**

```javascript
const footerInstances = figma.root.findAll((node) => node.type === "INSTANCE" && node.name === ".Component Page Footer");
if (footerInstances.length === 0) throw new Error("No Footer instances found; baseline changed");
for (const instance of footerInstances) instance.remove();
const internal = await figma.getNodeByIdAsync("1953:9042");
const footerMasters = internal.findAll((node) => node.type === "COMPONENT" && node.name === ".Component Page Footer");
if (footerMasters.length !== 1) throw new Error(`Expected one Footer master, got ${footerMasters.length}`);
footerMasters[0].remove();
figma.commitUndo();
return { removedInstances: footerInstances.length, removedMaster: true };
```

Expected: at least one instance and exactly one master removed.

- [ ] **Step 4: Verify Header/Footer cleanup globally**

```javascript
const docsButtons = figma.root.findAll((node) => node.name === "Docs Button");
const footers = figma.root.findAll((node) => node.name === ".Component Page Footer");
const headers = figma.root.findAll((node) => node.name === ".Component Page Header");
const missingText = headers.filter((header) => !("children" in header) || header.findAll((node) => node.name === "Text").length === 0);
if (docsButtons.length) throw new Error(`Docs Buttons remain: ${docsButtons.map((node) => node.id).join(",")}`);
if (footers.length) throw new Error(`Footers remain: ${footers.map((node) => node.id).join(",")}`);
if (missingText.length) throw new Error(`Headers without Text: ${missingText.map((node) => node.id).join(",")}`);
return { pass: true, headers: headers.length };
```

Expected: PASS.

---

### Task 5: Migrate and Complete Foundations

**Files:**

- Modify: `03 · Foundations`, source Pages `1953:8994` through `1953:8997`, icon masters
- Test: seven Section names, style counts, documentation coverage and icon uniqueness

**Interfaces:**

- Consumes: normalized Collections from Task 3 and cleaned Header instances from Task 4.
- Produces: complete Foundations Page; Task 9 can then delete the four source Pages.

- [ ] **Step 1: Assert source and target nodes before moving**

```javascript
const target = figma.root.children.find((page) => page.name === "03 · Foundations");
if (!target || target.children.length !== 0) throw new Error("Foundations target must be empty");
const sources = [
  ["1953:8994", "Colors", 2],
  ["1953:8995", "Typography", 2],
  ["1953:8996", "Icons", 2],
  ["1953:8997", "Shadows", 1],
];
const report = [];
for (const [id, name, topLevel] of sources) {
  const page = await figma.getNodeByIdAsync(id);
  if (!page || page.type !== "PAGE" || page.name !== name || page.children.length !== topLevel) throw new Error(`Foundation source drift: ${name}`);
  report.push({ id, name, children: page.children.map((node) => ({ id: node.id, name: node.name, type: node.type })) });
}
return report;
```

Expected: exact four source Pages and top-level counts.

- [ ] **Step 2: Create seven Sections and move the reusable source Frames**

```javascript
const target = figma.root.children.find((page) => page.name === "03 · Foundations");
await figma.setCurrentPageAsync(target);
const names = ["Colors", "Typography", "Spacing", "Radius", "Shadows", "Focus Rings", "Icons"];
const sections = new Map();
for (const name of names) {
  const section = figma.createSection();
  section.name = name;
  section.resizeWithoutConstraints(1280, 800);
  target.appendChild(section);
  sections.set(name, section);
}

function moveNode(node, section, x, y) {
  section.appendChild(node);
  node.x = x;
  node.y = y;
}

const colors = await figma.getNodeByIdAsync("1953:8994");
const colorMain = colors.children.find((node) => node.id === "1953:34422");
const alpha = colors.children.find((node) => node.id === "1953:35843");
if (!colorMain || !alpha) throw new Error("Colors frames missing");
moveNode(colorMain, sections.get("Colors"), 64, 64);
moveNode(alpha, sections.get("Colors"), 64, colorMain.height + 192);

const typography = await figma.getNodeByIdAsync("1953:8995");
const typographyMain = typography.children.find((node) => node.id === "1953:33960");
const typographyNote = typography.children.find((node) => node.id === "1953:33989");
if (!typographyMain || !typographyNote) throw new Error("Typography frames missing");
typographyNote.remove();
moveNode(typographyMain, sections.get("Typography"), 64, 64);

const icons = await figma.getNodeByIdAsync("1953:8996");
const iconsMain = icons.children.find((node) => node.id === "1953:33567");
const iconsNote = icons.children.find((node) => node.id === "1953:33829");
if (!iconsMain || !iconsNote) throw new Error("Icons frames missing");
iconsNote.remove();
moveNode(iconsMain, sections.get("Icons"), 64, 64);

const shadows = await figma.getNodeByIdAsync("1953:8997");
const shadowsMain = shadows.children.find((node) => node.id === "1953:33531");
if (!shadowsMain) throw new Error("Shadows frame missing");
moveNode(shadowsMain, sections.get("Shadows"), 64, 64);

figma.commitUndo();
return [...sections].map(([name, section]) => ({ name, id: section.id, children: section.children.length }));
```

Expected: seven Sections; Colors has two Frames, Typography/Icons/Shadows each have one; generated Sections are empty.

- [ ] **Step 3: Generate live Theme and Semantic color documentation**

Use this exact helper to create bound swatches in the Colors Section:

```javascript
const target = figma.root.children.find((page) => page.name === "03 · Foundations");
await figma.setCurrentPageAsync(target);
const section = target.children.find((node) => node.type === "SECTION" && node.name === "Colors");
if (!section) throw new Error("Colors section missing");
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const byId = new Map(variables.map((variable) => [variable.id, variable]));
const styles = new Map((await figma.getLocalTextStylesAsync()).map((style) => [style.name, style]));

async function text(value, styleName, width) {
  const style = styles.get(styleName);
  await figma.loadFontAsync(style.fontName);
  const node = figma.createText();
  await node.setTextStyleIdAsync(style.id);
  node.textAutoResize = "HEIGHT";
  node.resize(width, node.height);
  node.characters = value;
  return node;
}
async function colorTable(collectionName, title, x, y) {
  const collection = collections.find((item) => item.name === collectionName);
  if (!collection) throw new Error(`Missing collection ${collectionName}`);
  const table = figma.createFrame();
  table.name = `${title} Documentation`;
  table.resize(1200, 100);
  table.layoutMode = "VERTICAL";
  table.counterAxisSizingMode = "FIXED";
  table.primaryAxisSizingMode = "AUTO";
  table.paddingTop = table.paddingRight = table.paddingBottom = table.paddingLeft = 32;
  table.itemSpacing = 16;
  table.fills = [];
  section.appendChild(table);
  table.x = x;
  table.y = y;
  table.appendChild(await text(title, "heading 2", 1136));
  for (const mode of collection.modes) {
    const modeFrame = figma.createFrame();
    modeFrame.name = mode.name;
    modeFrame.resize(1136, 80);
    modeFrame.layoutMode = "HORIZONTAL";
    modeFrame.counterAxisSizingMode = "AUTO";
    modeFrame.primaryAxisSizingMode = "FIXED";
    modeFrame.layoutWrap = "WRAP";
    modeFrame.itemSpacing = 16;
    modeFrame.counterAxisSpacing = 16;
    modeFrame.fills = [];
    modeFrame.setExplicitVariableModeForCollection(collection, mode.modeId);
    table.appendChild(modeFrame);
    for (const id of collection.variableIds) {
      const variable = byId.get(id);
      if (variable.resolvedType !== "COLOR") continue;
      const item = figma.createFrame();
      item.name = variable.name;
      item.resize(176, 72);
      item.layoutMode = "VERTICAL";
      item.counterAxisSizingMode = "FIXED";
      item.primaryAxisSizingMode = "FIXED";
      item.itemSpacing = 8;
      item.fills = [];
      const swatch = figma.createRectangle();
      swatch.resize(176, 40);
      const paint = figma.variables.setBoundVariableForPaint({ type: "SOLID", color: { r: 0, g: 0, b: 0 } }, "color", variable);
      swatch.fills = [paint];
      item.appendChild(swatch);
      item.appendChild(await text(variable.name, "paragraph mini/normal", 176));
      modeFrame.appendChild(item);
    }
  }
  return table;
}

if (section.findAll((node) => node.name === "Color Theme Documentation").length) throw new Error("Color Theme docs already exist");
const currentBottom = Math.max(...section.children.map((node) => node.y + node.height));
const theme = await colorTable("Color Theme", "Color Theme", 64, currentBottom + 128);
const semantic = await colorTable("Color Semantic", "Color Semantic", 64, theme.y + theme.height + 128);
figma.commitUndo();
return { theme: { id: theme.id, height: theme.height }, semantic: { id: semantic.id, height: semantic.height } };
```

Expected: Color Theme has one Default table; Color Semantic has Light and Dark tables. Do not regenerate Raw/Alpha content already moved.

- [ ] **Step 4: Generate Spacing and Radius documentation**

```javascript
const target = figma.root.children.find((page) => page.name === "03 · Foundations");
if (!target) throw new Error("Foundations target missing");
await figma.setCurrentPageAsync(target);
const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const byId = new Map(variables.map((variable) => [variable.id, variable]));
const styles = new Map((await figma.getLocalTextStylesAsync()).map((style) => [style.name, style]));

async function text(value, styleName, width) {
  const style = styles.get(styleName);
  if (!style) throw new Error(`Missing text style ${styleName}`);
  await figma.loadFontAsync(style.fontName);
  const node = figma.createText();
  await node.setTextStyleIdAsync(style.id);
  node.textAutoResize = "HEIGHT";
  node.resize(width, node.height);
  node.characters = value;
  return node;
}

async function numericTable(sectionName, collectionName) {
  const section = target.children.find((node) => node.type === "SECTION" && node.name === sectionName);
  const collection = collections.find((item) => item.name === collectionName);
  if (!section || !collection || collection.modes.length !== 1) throw new Error(`Missing ${sectionName}/${collectionName}`);
  const modeId = collection.modes[0].modeId;
  const frame = figma.createFrame();
  frame.name = `${sectionName} Documentation`;
  frame.resize(1280, 100);
  frame.layoutMode = "VERTICAL";
  frame.counterAxisSizingMode = "FIXED";
  frame.primaryAxisSizingMode = "AUTO";
  frame.paddingTop = frame.paddingRight = frame.paddingBottom = frame.paddingLeft = 64;
  frame.itemSpacing = 24;
  frame.fills = [{ type: "SOLID", color: { r: 1, g: 1, b: 1 } }];
  section.appendChild(frame);
  frame.x = 64;
  frame.y = 64;
  frame.appendChild(await text(sectionName, "heading 1", 1152));
  for (const id of collection.variableIds) {
    const variable = byId.get(id);
    const value = variable.valuesByMode[modeId];
    frame.appendChild(await text(`${variable.name} — ${value}px`, "paragraph/normal", 1152));
  }
  return frame;
}
const spacing = await numericTable("Spacing", "Spacing");
const radius = await numericTable("Radius", "Radius");
figma.commitUndo();
return { spacing: spacing.id, radius: radius.id };
```

Expected: 28 Spacing rows and 13 Radius rows, using normalized names and unchanged values.

- [ ] **Step 5: Generate Focus Ring documentation from the three Effect Styles**

```javascript
const target = figma.root.children.find((page) => page.name === "03 · Foundations");
await figma.setCurrentPageAsync(target);
const section = target.children.find((node) => node.type === "SECTION" && node.name === "Focus Rings");
if (!section || section.children.length !== 0) throw new Error("Focus Rings section mismatch");
const styles = await figma.getLocalEffectStylesAsync();
const names = ["focus ring", "focus ring sidebar", "focus ring error"];
const found = names.map((name) => styles.find((style) => style.name === name));
if (found.some((style) => !style)) throw new Error("Focus Ring effect styles missing");
const frame = figma.createFrame();
frame.name = "Focus Rings Documentation";
frame.resize(1280, 480);
frame.layoutMode = "HORIZONTAL";
frame.paddingTop = frame.paddingRight = frame.paddingBottom = frame.paddingLeft = 64;
frame.itemSpacing = 64;
frame.fills = [{ type: "SOLID", color: { r: 1, g: 1, b: 1 } }];
section.appendChild(frame);
frame.x = 64;
frame.y = 64;
for (const style of found) {
  const sample = figma.createRectangle();
  sample.name = style.name;
  sample.resize(320, 160);
  sample.cornerRadius = 12;
  sample.fills = [{ type: "SOLID", color: { r: 1, g: 1, b: 1 } }];
  await sample.setEffectStyleIdAsync(style.id);
  frame.appendChild(sample);
}
figma.commitUndo();
return { styles: found.map((style) => style.name), samples: frame.children.length };
```

Expected: three bound samples.

- [ ] **Step 6: Merge the duplicate Lucide master safely**

```javascript
const used = await figma.getNodeByIdAsync("1957:28606");
const duplicate = await figma.getNodeByIdAsync("2017:7903");
if (!used || used.type !== "COMPONENT" || used.name !== "Lucide / square-dashed-mouse-pointer") throw new Error("Canonical icon mismatch");
if (!duplicate || duplicate.type !== "COMPONENT" || duplicate.name !== used.name) throw new Error("Duplicate icon mismatch");
const instances = figma.root.findAll((node) => node.type === "INSTANCE" && node.mainComponent && node.mainComponent.id === duplicate.id);
for (const instance of instances) instance.swapComponent(used);
duplicate.remove();
figma.commitUndo();
return { canonical: used.id, swappedInstances: instances.length, duplicateRemoved: true };
```

Expected: the duplicate is removed and all of its instances use `1957:28606`.

- [ ] **Step 7: Verify Foundations content before deleting source Pages**

```javascript
const page = figma.root.children.find((node) => node.name === "03 · Foundations");
const expectedSections = ["Colors", "Typography", "Spacing", "Radius", "Shadows", "Focus Rings", "Icons"];
const actual = page.children.filter((node) => node.type === "SECTION").map((node) => node.name);
if (JSON.stringify(actual) !== JSON.stringify(expectedSections)) throw new Error(`Wrong Foundations sections: ${actual.join(",")}`);
const textStyles = await figma.getLocalTextStylesAsync();
const effectStyles = await figma.getLocalEffectStylesAsync();
if (textStyles.length !== 22 || effectStyles.length !== 10) throw new Error("Style totals changed");
const icons = page.findAll((node) => node.type === "COMPONENT" && node.name.startsWith("Lucide / "));
const names = new Set(icons.map((node) => node.name));
if (icons.length !== 1696 || names.size !== 1696) throw new Error(`Icon uniqueness mismatch ${icons.length}/${names.size}`);
for (const sourceId of ["1953:8994", "1953:8995", "1953:8996", "1953:8997"]) {
  const source = await figma.getNodeByIdAsync(sourceId);
  if (!source || source.type !== "PAGE" || source.children.length !== 0) throw new Error(`Foundation source not empty: ${sourceId}`);
}
return { pass: true, sections: actual, icons: icons.length, textStyles: textStyles.length, effectStyles: effectStyles.length };
```

Expected: PASS.

---

### Task 6: Migrate Every Component Documentation Unit

**Files:**

- Modify: `04 · Components` and 62 explicit source Pages
- Test: source Page emptiness, Section ownership, Header/content preservation and master/instance integrity

**Interfaces:**

- Consumes: cleaned documentation Header/Footer from Task 4.
- Produces: one Section per independent component documentation unit; Task 8 arranges these Sections.

- [ ] **Step 1: Assert all 62 source Page IDs and the empty target**

```javascript
const sourceIds = [
  "1953:8999","1953:9000","1953:9037","1953:31292","1953:9001","2229:14123","1953:9002","1953:9003","1953:9004","1953:9009",
  "2228:14119","1953:9005","1953:9006","1953:9007","1953:9008","1999:12481","1953:9010","1953:9011","1999:14964","1953:9012",
  "1999:6573","1999:6574","1953:9013","1953:9014","1953:9015","1999:15542","1953:9016","1953:9017","1953:9018","1953:9019",
  "1999:15927","1999:10097","1953:9020","1953:9021","2228:14120","2047:14156","2228:14121","2228:14122","2047:14828","1953:9022",
  "1953:9024","1953:9023","2229:17201","1953:9025","1953:9026","1953:9027","1953:9034","1953:9028","1953:9029","2047:13020",
  "1953:9031","1953:9032","2047:14487","1953:9033","1953:9035","1953:9036","1953:9038","1999:10681","1953:9040","2027:9304",
  "2086:15596","1953:9042"
];
const target = figma.root.children.find((page) => page.name === "04 · Components");
if (!target || target.children.length !== 0) throw new Error("Components target must be empty");
const pages = [];
for (const id of sourceIds) {
  const page = await figma.getNodeByIdAsync(id);
  if (!page || page.type !== "PAGE" || page.children.length === 0) throw new Error(`Missing or empty component source ${id}`);
  pages.push({ id, name: page.name, topLevel: page.children.length });
}
if (pages.length !== 62) throw new Error(`Expected 62 component source pages, got ${pages.length}`);
return pages;
```

Expected: 62 sources and an empty target.

- [ ] **Step 2: Move source units into Sections while preserving relative geometry**

```javascript
const sourceIds = [
  "1953:8999","1953:9000","1953:9037","1953:31292","1953:9001","2229:14123","1953:9002","1953:9003","1953:9004","1953:9009",
  "2228:14119","1953:9005","1953:9006","1953:9007","1953:9008","1999:12481","1953:9010","1953:9011","1999:14964","1953:9012",
  "1999:6573","1999:6574","1953:9013","1953:9014","1953:9015","1999:15542","1953:9016","1953:9017","1953:9018","1953:9019",
  "1999:15927","1999:10097","1953:9020","1953:9021","2228:14120","2047:14156","2228:14121","2228:14122","2047:14828","1953:9022",
  "1953:9024","1953:9023","2229:17201","1953:9025","1953:9026","1953:9027","1953:9034","1953:9028","1953:9029","2047:13020",
  "1953:9031","1953:9032","2047:14487","1953:9033","1953:9035","1953:9036","1953:9038","1999:10681","1953:9040","2027:9304",
  "2086:15596","1953:9042"
];
const target = figma.root.children.find((page) => page.name === "04 · Components");
await figma.setCurrentPageAsync(target);

function cleanName(value) {
  return value
    .replace(/\s*•\s*$/g, "")
    .replace(/\s*-\s*NEW\s*$/gi, "")
    .replace(/\s*\(OC\)\s*$/gi, "")
    .replace(/\s*-\s*Nova\s*$/gi, "")
    .replace(/\s*—\s*Obra Autodocs\s*$/gi, "")
    .trim();
}
function containsHeader(node) {
  if (node.name === ".Component Page Header") return true;
  return "children" in node && node.findAll((child) => child.name === ".Component Page Header").length > 0;
}
function headerTitle(root, fallback) {
  if (!("children" in root)) return cleanName(fallback);
  const header = root.findOne((node) => node.name === ".Component Page Header");
  if (!header || !("children" in header)) return cleanName(fallback);
  const title = header.findOne((node) => node.type === "TEXT" && node.name === "Header");
  return cleanName(title && title.characters ? title.characters : fallback);
}
function distance(a, b) {
  const ax = a.x + a.width / 2;
  const ay = a.y + a.height / 2;
  const bx = b.x + b.width / 2;
  const by = b.y + b.height / 2;
  return Math.hypot(ax - bx, ay - by);
}
function createUnitSection(name, nodes) {
  if (!name) throw new Error("Empty component section name");
  if (target.children.some((node) => node.type === "SECTION" && node.name === name)) throw new Error(`Duplicate section ${name}`);
  const minX = Math.min(...nodes.map((node) => node.x));
  const minY = Math.min(...nodes.map((node) => node.y));
  const maxX = Math.max(...nodes.map((node) => node.x + node.width));
  const maxY = Math.max(...nodes.map((node) => node.y + node.height));
  const positions = nodes.map((node) => ({ node, x: node.x, y: node.y }));
  const section = figma.createSection();
  section.name = name;
  section.resizeWithoutConstraints(maxX - minX + 128, maxY - minY + 128);
  target.appendChild(section);
  for (const item of positions) {
    section.appendChild(item.node);
    item.node.x = item.x - minX + 64;
    item.node.y = item.y - minY + 64;
  }
  return section;
}

const created = [];
for (const sourceId of sourceIds) {
  const page = await figma.getNodeByIdAsync(sourceId);
  const top = [...page.children];
  const anchors = top.filter(containsHeader);
  let units;
  if (anchors.length === 0) {
    units = [{ anchor: null, nodes: top }];
  } else if (anchors.length === 1) {
    units = [{ anchor: anchors[0], nodes: top }];
  } else {
    units = anchors.map((anchor) => ({ anchor, nodes: [anchor] }));
    for (const node of top.filter((item) => !anchors.includes(item))) {
      units.sort((a, b) => distance(node, a.anchor) - distance(node, b.anchor));
      units[0].nodes.push(node);
    }
  }
  for (const unit of units) {
    const name = headerTitle(unit.anchor || unit.nodes[0], page.name);
    const section = createUnitSection(name, unit.nodes);
    created.push({ page: page.name, section: section.name, id: section.id, roots: unit.nodes.length });
  }
}
figma.commitUndo();
return { created: created.length, units: created };
```

Expected: every source Page becomes empty. `Button & Icon Button` may produce two Sections because it has two independent Headers; other multi-root Pages remain one unit when they have one Header.

- [ ] **Step 3: Verify component preservation before layout**

```javascript
const sourceIds = [
  "1953:8999","1953:9000","1953:9037","1953:31292","1953:9001","2229:14123","1953:9002","1953:9003","1953:9004","1953:9009",
  "2228:14119","1953:9005","1953:9006","1953:9007","1953:9008","1999:12481","1953:9010","1953:9011","1999:14964","1953:9012",
  "1999:6573","1999:6574","1953:9013","1953:9014","1953:9015","1999:15542","1953:9016","1953:9017","1953:9018","1953:9019",
  "1999:15927","1999:10097","1953:9020","1953:9021","2228:14120","2047:14156","2228:14121","2228:14122","2047:14828","1953:9022",
  "1953:9024","1953:9023","2229:17201","1953:9025","1953:9026","1953:9027","1953:9034","1953:9028","1953:9029","2047:13020",
  "1953:9031","1953:9032","2047:14487","1953:9033","1953:9035","1953:9036","1953:9038","1999:10681","1953:9040","2027:9304",
  "2086:15596","1953:9042"
];
for (const id of sourceIds) {
  const page = await figma.getNodeByIdAsync(id);
  if (!page || page.children.length !== 0) throw new Error(`Source page not empty: ${id}`);
}
const target = figma.root.children.find((page) => page.name === "04 · Components");
if (!target || target.children.length < 62 || target.children.some((node) => node.type !== "SECTION")) throw new Error("Components Section count/type mismatch");
const headers = target.findAll((node) => node.name === ".Component Page Header");
if (!headers.length) throw new Error("No component Headers preserved");
const brokenInstances = target.findAll((node) => node.type === "INSTANCE" && !node.mainComponent);
if (brokenInstances.length) throw new Error(`Broken instances: ${brokenInstances.map((node) => node.id).join(",")}`);
return { pass: true, sections: target.children.length, headers: headers.length, components: target.findAll((node) => node.type === "COMPONENT").length, instances: target.findAll((node) => node.type === "INSTANCE").length };
```

Expected: PASS.

---

### Task 7: Remove Source Identity and Normalize Names

**Files:**

- Modify: target Page node names, Header title text, source-specific text, Cover content
- Test: banned names/text and required component names

**Interfaces:**

- Consumes: all migrated target content from Tasks 5 and 6.
- Produces: one source-neutral OpenDesign system ready for spatial layout and legacy Page deletion.

- [ ] **Step 1: Run the read-only source identity scan**

```javascript
const targetNames = new Set(["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"]);
const targets = figma.root.children.filter((page) => targetNames.has(page.name));
const names = [];
const texts = [];
const namePattern = /•|\s-\sNEW|\(OC\)|-\sNova|Obra Autodocs/i;
const textPattern = /Obra|Community Edition|Pro Blocks|View documentation|Component documentation created using Obra Autodocs/i;
for (const page of targets) {
  function walk(node) {
    if (namePattern.test(node.name)) names.push({ id: node.id, type: node.type, name: node.name });
    if (node.type === "TEXT" && textPattern.test(node.characters)) texts.push({ id: node.id, name: node.name, text: node.characters });
    if ("children" in node) for (const child of node.children) walk(child);
  }
  walk(page);
}
return { names, texts };
```

Expected: the scan returns all remaining cleanup targets; retain the JSON as evidence for the next step.

- [ ] **Step 2: Normalize all target node names and Header titles**

```javascript
const targetNames = new Set(["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"]);
function clean(value) {
  return value
    .replace(/\s*•\s*$/g, "")
    .replace(/\s*-\s*NEW\s*$/gi, "")
    .replace(/\s*\(OC\)\s*$/gi, "")
    .replace(/\s*-\s*Nova\s*$/gi, "")
    .replace(/\s*—\s*Obra Autodocs\s*$/gi, "")
    .replace(/\s{2,}/g, " ")
    .trim();
}
async function setCharacters(node, value) {
  const fonts = node.getStyledTextSegments(["fontName"]).map((segment) => segment.fontName);
  const unique = new Map(fonts.map((font) => [`${font.family}/${font.style}`, font]));
  for (const font of unique.values()) await figma.loadFontAsync(font);
  node.characters = value;
}
const changed = [];
for (const page of figma.root.children.filter((node) => targetNames.has(node.name))) {
  function rename(node) {
    const next = clean(node.name);
    if (next !== node.name) {
      changed.push({ id: node.id, from: node.name, to: next });
      node.name = next;
    }
    if ("children" in node) for (const child of node.children) rename(child);
  }
  rename(page);
}
const headerTitles = figma.root.findAll((node) => node.type === "TEXT" && node.name === "Header" && node.parent && node.parent.parent && node.parent.parent.name === ".Component Page Header");
for (const title of headerTitles) {
  const next = clean(title.characters);
  if (next !== title.characters) await setCharacters(title, next);
}
figma.commitUndo();
return { renamedNodes: changed.length, headerTitles: headerTitles.length };
```

Expected: all defined suffixes are removed from names and Header titles.

- [ ] **Step 3: Remove source-specific sentences and clean the Cover**

```javascript
const cover = figma.root.children.find((page) => page.name === "01 · Cover");
await figma.setCurrentPageAsync(cover);
const scored = cover.children.map((node) => {
  const texts = node.type === "TEXT" ? [node] : ("children" in node ? node.findAll((child) => child.type === "TEXT") : []);
  const score = texts.filter((text) => /OpenDesign/i.test(text.characters)).length;
  return { node, score, area: node.width * node.height };
}).sort((a, b) => b.score - a.score || b.area - a.area);
if (!scored.length || scored[0].score === 0) throw new Error("No OpenDesign cover candidate found");
const chosen = scored[0].node;
for (const item of scored.slice(1)) item.node.remove();
chosen.name = "OpenDesign Cover";
chosen.x = 0;
chosen.y = 0;

const sourcePattern = /Obra|Community Edition|Pro Blocks|View documentation|Component documentation created using Obra Autodocs/i;
async function loadTextFonts(node) {
  const segments = node.getStyledTextSegments(["fontName"]);
  const fonts = new Map(segments.map((segment) => [`${segment.fontName.family}/${segment.fontName.style}`, segment.fontName]));
  for (const font of fonts.values()) await figma.loadFontAsync(font);
}
const targetPages = figma.root.children.filter((page) => ["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"].includes(page.name));
const changed = [];
for (const page of targetPages) {
  const textNodes = page.findAll((node) => node.type === "TEXT" && sourcePattern.test(node.characters));
  for (const node of textNodes) {
    const parts = node.characters.split(/(?<=[.!?。！？])\s+|\n+/).filter((part) => part.trim() && !sourcePattern.test(part));
    const next = parts.join("\n").trim();
    if (!next) {
      changed.push({ id: node.id, action: "remove" });
      node.remove();
    } else {
      await loadTextFonts(node);
      node.characters = next;
      changed.push({ id: node.id, action: "rewrite" });
    }
  }
}
figma.commitUndo();
return { cover: chosen.id, sourceTextChanges: changed };
```

Expected: Cover contains only the selected OpenDesign design; source-specific sentences are removed without deleting unrelated component explanations.

- [ ] **Step 4: Verify source-neutral target content**

```javascript
const targets = figma.root.children.filter((page) => ["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"].includes(page.name));
const bad = [];
const pattern = /Obra|Community Edition|Pro Blocks|View documentation|Component documentation created using Obra Autodocs|\(OC\)|-\s*Nova|-\s*NEW|Obra Autodocs|•/i;
for (const page of targets) {
  function walk(node) {
    if (pattern.test(node.name)) bad.push({ id: node.id, field: "name", value: node.name });
    if (node.type === "TEXT" && pattern.test(node.characters)) bad.push({ id: node.id, field: "characters", value: node.characters });
    if ("children" in node) for (const child of node.children) walk(child);
  }
  walk(page);
}
if (bad.length) throw new Error(`Source identity remains: ${JSON.stringify(bad.slice(0, 20))}`);
return { pass: true };
```

Expected: PASS.

---

### Task 8: Fit and Arrange Foundations and Component Sections

**Files:**

- Modify: Section bounds and positions on `03 · Foundations` and `04 · Components`
- Test: containment, order, overlap and finite geometry

**Interfaces:**

- Consumes: all target Sections and their final content.
- Produces: deterministic, non-overlapping canvases required before source Page deletion.

- [ ] **Step 1: Fit every Component Section around its children with 64 px padding**

```javascript
const page = figma.root.children.find((node) => node.name === "04 · Components");
if (!page) throw new Error("Missing Components target Page");
await figma.setCurrentPageAsync(page);
for (const section of page.children) {
  if (section.type !== "SECTION" || section.children.length === 0) throw new Error(`Invalid or empty section ${section.name}`);
  const minX = Math.min(...section.children.map((node) => node.x));
  const minY = Math.min(...section.children.map((node) => node.y));
  const maxX = Math.max(...section.children.map((node) => node.x + node.width));
  const maxY = Math.max(...section.children.map((node) => node.y + node.height));
  for (const node of section.children) {
    node.x = node.x - minX + 64;
    node.y = node.y - minY + 64;
  }
  section.resizeWithoutConstraints(maxX - minX + 128, maxY - minY + 128);
}
figma.commitUndo();
return page.children.map((section) => ({ name: section.name, width: section.width, height: section.height, children: section.children.length }));
```

Expected: every Component Section is non-empty and contains all children with 64 px padding.

- [ ] **Step 2: Fit every Foundation Section around its children with 64 px padding**

```javascript
const page = figma.root.children.find((node) => node.name === "03 · Foundations");
if (!page) throw new Error("Missing Foundations target Page");
await figma.setCurrentPageAsync(page);
for (const section of page.children) {
  if (section.type !== "SECTION" || section.children.length === 0) throw new Error(`Invalid or empty section ${section.name}`);
  const minX = Math.min(...section.children.map((node) => node.x));
  const minY = Math.min(...section.children.map((node) => node.y));
  const maxX = Math.max(...section.children.map((node) => node.x + node.width));
  const maxY = Math.max(...section.children.map((node) => node.y + node.height));
  for (const node of section.children) {
    node.x = node.x - minX + 64;
    node.y = node.y - minY + 64;
  }
  section.resizeWithoutConstraints(maxX - minX + 128, maxY - minY + 128);
}
figma.commitUndo();
return page.children.map((section) => ({ name: section.name, width: section.width, height: section.height, children: section.children.length }));
```

Expected: every Foundation Section is non-empty and contains all children with 64 px padding.

- [ ] **Step 3: Arrange Components in stable A–Z rows**

```javascript
const page = figma.root.children.find((node) => node.name === "04 · Components");
await figma.setCurrentPageAsync(page);
const sections = [...page.children];
sections.sort((a, b) => a.name.localeCompare(b.name, "en", { sensitivity: "base" }) || a.id.localeCompare(b.id));
for (let index = 0; index < sections.length; index += 1) page.insertChild(index, sections[index]);
const maxRowWidth = 12000;
const gap = 256;
let x = 0;
let y = 0;
let rowHeight = 0;
for (const section of sections) {
  if (x > 0 && x + section.width > maxRowWidth) {
    x = 0;
    y += rowHeight + gap;
    rowHeight = 0;
  }
  section.x = x;
  section.y = y;
  x += section.width + gap;
  rowHeight = Math.max(rowHeight, section.height);
}
figma.commitUndo();
return sections.map((section, index) => ({ index, name: section.name, x: section.x, y: section.y, width: section.width, height: section.height }));
```

Expected: stable alphabetical order; sections wider than 12,000 px occupy their own row without scaling.

- [ ] **Step 4: Arrange Foundations vertically in the approved order**

```javascript
const page = figma.root.children.find((node) => node.name === "03 · Foundations");
await figma.setCurrentPageAsync(page);
const order = ["Colors", "Typography", "Spacing", "Radius", "Shadows", "Focus Rings", "Icons"];
const byName = new Map(page.children.map((section) => [section.name, section]));
if (byName.size !== order.length || order.some((name) => !byName.has(name))) throw new Error("Foundations section set mismatch");
let y = 0;
for (let index = 0; index < order.length; index += 1) {
  const section = byName.get(order[index]);
  page.insertChild(index, section);
  section.x = 0;
  section.y = y;
  y += section.height + 256;
}
figma.commitUndo();
return order.map((name, index) => ({ index, name, x: byName.get(name).x, y: byName.get(name).y, width: byName.get(name).width, height: byName.get(name).height }));
```

Expected: exact approved order and 256 px vertical gaps.

- [ ] **Step 5: Run geometry and overlap tests on both Pages**

```javascript
function intersects(a, b) {
  return a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;
}
const report = [];
for (const pageName of ["03 · Foundations", "04 · Components"]) {
  const page = figma.root.children.find((node) => node.name === pageName);
  const sections = [...page.children];
  for (const section of sections) {
    for (const value of [section.x, section.y, section.width, section.height]) if (!Number.isFinite(value) || value < 0) throw new Error(`Invalid geometry ${section.name}`);
    for (const child of section.children) {
      if (child.x < 0 || child.y < 0 || child.x + child.width > section.width || child.y + child.height > section.height) throw new Error(`Child outside section: ${section.name}/${child.name}`);
    }
  }
  for (let i = 0; i < sections.length; i += 1) {
    for (let j = i + 1; j < sections.length; j += 1) if (intersects(sections[i], sections[j])) throw new Error(`Overlap: ${sections[i].name} / ${sections[j].name}`);
  }
  report.push({ page: pageName, sections: sections.length });
}
return { pass: true, report };
```

Expected: PASS.

---

### Task 9: Delete Legacy Pages and Make the Seven-Page Tree Final

**Files:**

- Modify: Figma Page tree only
- Test: source emptiness, intentional discard classification, final names/order and blank future Pages

**Interfaces:**

- Consumes: complete and verified target Pages.
- Produces: final seven-Page file consumed by Task 10 acceptance tests.

- [ ] **Step 1: Verify all migratable source Pages are empty**

```javascript
const migratableIds = [
  "1953:8994","1953:8995","1953:8996","1953:8997",
  "1953:8999","1953:9000","1953:9037","1953:31292","1953:9001","2229:14123","1953:9002","1953:9003","1953:9004","1953:9009",
  "2228:14119","1953:9005","1953:9006","1953:9007","1953:9008","1999:12481","1953:9010","1953:9011","1999:14964","1953:9012",
  "1999:6573","1999:6574","1953:9013","1953:9014","1953:9015","1999:15542","1953:9016","1953:9017","1953:9018","1953:9019",
  "1999:15927","1999:10097","1953:9020","1953:9021","2228:14120","2047:14156","2228:14121","2228:14122","2047:14828","1953:9022",
  "1953:9024","1953:9023","2229:17201","1953:9025","1953:9026","1953:9027","1953:9034","1953:9028","1953:9029","2047:13020",
  "1953:9031","1953:9032","2047:14487","1953:9033","1953:9035","1953:9036","1953:9038","1999:10681","1953:9040","2027:9304",
  "2086:15596","1953:9042"
];
const notEmpty = [];
for (const id of migratableIds) {
  const page = await figma.getNodeByIdAsync(id);
  if (!page || page.type !== "PAGE") throw new Error(`Missing migratable source ${id}`);
  if (page.children.length) notEmpty.push({ id, name: page.name, children: page.children.length });
}
if (notEmpty.length) throw new Error(`Refusing legacy deletion; sources not empty: ${JSON.stringify(notEmpty)}`);
return { pass: true, migratablePages: migratableIds.length };
```

Expected: PASS.

- [ ] **Step 2: Verify intentional-discard Pages by exact ID and name**

```javascript
const discard = [
  ["1953:8991", "📖 About & documentation"],
  ["1953:8992", "📖 Changelog"],
  ["1953:8993", "---"],
  ["2166:3", "About Obra Shadcn/ui Pro"],
  ["2283:66", "🔒 Pro Blocks Previews"],
  ["2166:2", "---"],
  ["1955:225", "---"],
  ["1953:9041", "---"],
  ["2086:15857", "📖  OC components"],
  ["2027:9305", "---"],
];
const report = [];
for (const [id, name] of discard) {
  const page = await figma.getNodeByIdAsync(id);
  if (!page || page.type !== "PAGE" || page.name !== name) throw new Error(`Discard page mismatch: ${id}/${name}`);
  report.push({ id, name, children: page.children.length });
}
return report;
```

Expected: exact ten discard Pages; no fuzzy matching.

- [ ] **Step 3: Remove every non-target Page and reorder the seven targets**

```javascript
const targetNames = ["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"];
const targets = targetNames.map((name) => figma.root.children.find((page) => page.name === name));
if (targets.some((page) => !page)) throw new Error("One or more target pages missing");
const targetIds = new Set(targets.map((page) => page.id));
for (const page of [...figma.root.children]) if (!targetIds.has(page.id)) page.remove();
for (let index = 0; index < targets.length; index += 1) figma.root.insertChild(index, targets[index]);
figma.commitUndo();
return figma.root.children.map((page, index) => ({ index: index + 1, id: page.id, name: page.name, children: page.children.length }));
```

Expected: exactly seven Pages in the required order.

- [ ] **Step 4: Verify future Pages remain blank**

```javascript
for (const name of ["05 · Patterns", "06 · UX Flows", "07 · Screens"]) {
  const page = figma.root.children.find((node) => node.name === name);
  if (!page || page.children.length !== 0) throw new Error(`${name} must remain blank`);
}
return { pass: true };
```

Expected: PASS.

---

### Task 10: Run Full Acceptance, Save the Final Version and Report

**Files:**

- Modify: Figma Version History only after acceptance passes
- Test: all Spec acceptance conditions
- Verify: repository documentation checks remain green

**Interfaces:**

- Consumes: final seven-Page Figma file.
- Produces: final acceptance JSON, final Version History snapshot and user-facing migration report.

- [ ] **Step 1: Run the full read-only Figma acceptance suite**

```javascript
const targetNames = ["01 · Cover", "02 · Documentation", "03 · Foundations", "04 · Components", "05 · Patterns", "06 · UX Flows", "07 · Screens"];
const pageNames = figma.root.children.map((page) => page.name);
if (JSON.stringify(pageNames) !== JSON.stringify(targetNames)) throw new Error(`Page tree mismatch: ${pageNames.join(" | ")}`);

const collections = await figma.variables.getLocalVariableCollectionsAsync();
const variables = await figma.variables.getLocalVariablesAsync();
const textStyles = await figma.getLocalTextStylesAsync();
const effectStyles = await figma.getLocalEffectStylesAsync();
if (collections.length !== 7 || variables.length !== 572 || textStyles.length !== 22 || effectStyles.length !== 10) {
  throw new Error(`Asset totals mismatch c=${collections.length} v=${variables.length} t=${textStyles.length} e=${effectStyles.length}`);
}
if (collections.some((collection) => collection.modes.some((mode) => ["Mode 1", "shadcn", "shadcn-dark"].includes(mode.name)))) throw new Error("Legacy mode name remains");
const expectedCollections = {
  "Color Primitives": { count: 288, modes: ["Default"] },
  "Color Theme": { count: 22, modes: ["Default"] },
  "Color Semantic": { count: 104, modes: ["Light", "Dark"] },
  Radius: { count: 13, modes: ["Default"] },
  Spacing: { count: 28, modes: ["Default"] },
  Typography: { count: 66, modes: ["Default"] },
  Shadows: { count: 51, modes: ["Default"] },
};
for (const collection of collections) {
  const expected = expectedCollections[collection.name];
  if (!expected) throw new Error(`Unexpected Collection ${collection.name}`);
  const modes = collection.modes.map((mode) => mode.name);
  if (collection.variableIds.length !== expected.count || JSON.stringify(modes) !== JSON.stringify(expected.modes)) {
    throw new Error(`Collection mismatch ${collection.name}: ${collection.variableIds.length}/${modes.join(",")}`);
  }
}

const byId = new Map(variables.map((variable) => [variable.id, variable]));
for (const variable of variables) {
  for (const value of Object.values(variable.valuesByMode)) {
    if (value === undefined) throw new Error(`Missing value in ${variable.name}`);
    if (value && typeof value === "object" && value.type === "VARIABLE_ALIAS" && !byId.has(value.id)) throw new Error(`Broken alias in ${variable.name}`);
  }
  if (Object.values(variable.codeSyntax || {}).some(Boolean)) throw new Error(`Unexpected Code Syntax in ${variable.name}`);
}

const componentsPage = figma.root.children.find((page) => page.name === "04 · Components");
const foundationsPage = figma.root.children.find((page) => page.name === "03 · Foundations");
if (componentsPage.children.some((node) => node.type !== "SECTION")) throw new Error("Non-Section top-level node on Components");
if (foundationsPage.children.some((node) => node.type !== "SECTION")) throw new Error("Non-Section top-level node on Foundations");

const foundationOrder = ["Colors", "Typography", "Spacing", "Radius", "Shadows", "Focus Rings", "Icons"];
const actualFoundationOrder = foundationsPage.children.map((section) => section.name);
if (JSON.stringify(actualFoundationOrder) !== JSON.stringify(foundationOrder)) throw new Error(`Foundation order mismatch: ${actualFoundationOrder.join(" | ")}`);
for (const name of ["Color Theme Documentation", "Color Semantic Documentation", "Spacing Documentation", "Radius Documentation", "Focus Rings Documentation"]) {
  if (foundationsPage.findAll((node) => node.name === name).length !== 1) throw new Error(`Missing or duplicate generated Foundation documentation: ${name}`);
}

const typography = collections.find((collection) => collection.name === "Typography");
if (!typography || typography.modes.length !== 1 || typography.modes[0].name !== "Default") throw new Error("Typography collection mismatch");
const typographyModeId = typography.modes[0].modeId;
const typographyVariables = new Map(variables.filter((variable) => variable.variableCollectionId === typography.id).map((variable) => [variable.name, variable]));
const typographyStyles = new Map(textStyles.map((style) => [style.name, style]));
for (const repair of [
  { variable: "heading-2/spacing", style: "heading 2", value: 28 },
  { variable: "heading-3/spacing", style: "heading 3", value: 24 },
  { variable: "heading-4/spacing", style: "heading 4", value: 20 },
  { variable: "caption/spacing", style: "caption", value: 0 },
]) {
  const variable = typographyVariables.get(repair.variable);
  const style = typographyStyles.get(repair.style);
  if (!variable || !style) throw new Error(`Missing Typography repair target ${repair.variable}/${repair.style}`);
  if (variable.valuesByMode[typographyModeId] !== repair.value) throw new Error(`Typography value mismatch ${repair.variable}`);
  if (!style.boundVariables || !style.boundVariables.paragraphSpacing || style.boundVariables.paragraphSpacing.id !== variable.id) throw new Error(`Typography binding mismatch ${repair.style}`);
}

const componentNames = componentsPage.children.map((section) => section.name);
const sortedNames = [...componentNames].sort((a, b) => a.localeCompare(b, "en", { sensitivity: "base" }) || a.localeCompare(b));
if (JSON.stringify(componentNames) !== JSON.stringify(sortedNames)) throw new Error("Component Sections are not A-Z");

const brokenInstances = figma.root.findAll((node) => node.type === "INSTANCE" && !node.mainComponent);
if (brokenInstances.length) throw new Error(`Broken instances remain: ${brokenInstances.map((node) => node.id).join(",")}`);
if (figma.root.findAll((node) => node.name === "Docs Button").length) throw new Error("Docs Button remains");
if (figma.root.findAll((node) => node.name === ".Component Page Footer").length) throw new Error("Component Page Footer remains");
const headers = figma.root.findAll((node) => node.name === ".Component Page Header");
if (!headers.length) throw new Error("No Component Page Header remains");
const headersWithoutText = headers.filter((header) => !("children" in header) || header.findAll((node) => node.name === "Text").length === 0);
if (headersWithoutText.length) throw new Error(`Headers without preserved Text: ${headersWithoutText.map((node) => node.id).join(",")}`);

const banned = /Obra|Community Edition|Pro Blocks|View documentation|Component documentation created using Obra Autodocs|\(OC\)|-\s*Nova|-\s*NEW|Obra Autodocs|•/i;
const bannedMatches = [];
function scan(node) {
  if (banned.test(node.name)) bannedMatches.push({ id: node.id, field: "name", value: node.name });
  if (node.type === "TEXT" && banned.test(node.characters)) bannedMatches.push({ id: node.id, field: "characters", value: node.characters });
  if ("children" in node) for (const child of node.children) scan(child);
}
scan(figma.root);
if (bannedMatches.length) throw new Error(`Source identity remains: ${JSON.stringify(bannedMatches.slice(0, 20))}`);

const icons = foundationsPage.findAll((node) => node.type === "COMPONENT" && node.name.startsWith("Lucide / "));
const iconNames = new Set(icons.map((node) => node.name));
if (icons.length !== 1696 || iconNames.size !== 1696) throw new Error(`Icon total/uniqueness mismatch ${icons.length}/${iconNames.size}`);

function intersects(a, b) {
  return a.x < b.x + b.width && a.x + a.width > b.x && a.y < b.y + b.height && a.y + a.height > b.y;
}
for (const page of [foundationsPage, componentsPage]) {
  const sections = [...page.children];
  for (const section of sections) {
    for (const child of section.children) {
      if (child.x < 0 || child.y < 0 || child.x + child.width > section.width || child.y + child.height > section.height) throw new Error(`Out-of-bounds child ${section.name}/${child.name}`);
    }
  }
  for (let i = 0; i < sections.length; i += 1) {
    for (let j = i + 1; j < sections.length; j += 1) if (intersects(sections[i], sections[j])) throw new Error(`Section overlap ${sections[i].name}/${sections[j].name}`);
  }
}

for (const name of ["05 · Patterns", "06 · UX Flows", "07 · Screens"]) {
  const page = figma.root.children.find((node) => node.name === name);
  if (page.children.length !== 0) throw new Error(`${name} is not blank`);
}

return {
  pass: true,
  pages: figma.root.children.length,
  collections: collections.length,
  variables: variables.length,
  textStyles: textStyles.length,
  effectStyles: effectStyles.length,
  foundationSections: foundationsPage.children.length,
  componentSections: componentsPage.children.length,
  icons: icons.length,
  instances: figma.root.findAll((node) => node.type === "INSTANCE").length,
  components: figma.root.findAll((node) => node.type === "COMPONENT").length,
  componentSets: figma.root.findAll((node) => node.type === "COMPONENT_SET").length,
};
```

Expected: `pass: true` and all exact totals above.

- [ ] **Step 2: Capture visual screenshots for human QA**

Resolve the complete screenshot target list with one read-only `use_figma` call:

```javascript
const page = (name) => {
  const match = figma.root.children.find((node) => node.name === name);
  if (!match) throw new Error(`Missing Page ${name}`);
  return match;
};
const child = (parent, name) => {
  const match = parent.children.find((node) => node.name === name);
  if (!match) throw new Error(`Missing target ${parent.name}/${name}`);
  return match;
};

const coverPage = page("01 · Cover");
const docsPage = page("02 · Documentation");
const foundationsPage = page("03 · Foundations");
const componentsPage = page("04 · Components");
const foundationNames = ["Colors", "Typography", "Spacing", "Radius", "Shadows", "Focus Rings", "Icons"];
const componentRequests = [
  { label: "Button", names: ["Button", "Button & Icon Button"] },
  { label: "Data Table", names: ["Data Table"] },
  { label: "Sidebar", names: ["Sidebar"] },
  { label: "Message", names: ["Message"] },
  { label: "Popover", names: ["Popover"] },
];

const targets = [
  { label: "Cover", node: child(coverPage, "OpenDesign Cover"), maxDimension: 2400 },
  { label: "Documentation", node: child(docsPage, "OpenDesign Documentation"), maxDimension: 2400 },
  { label: "Components overview", node: componentsPage, maxDimension: 2400 },
  ...foundationNames.map((name) => ({ label: `Foundation / ${name}`, node: child(foundationsPage, name), maxDimension: 2400 })),
  ...componentRequests.map((request) => {
    const node = request.names.map((name) => componentsPage.children.find((candidate) => candidate.name === name)).find(Boolean);
    if (!node) throw new Error(`Missing component screenshot target ${request.label}`);
    return { label: `Component / ${request.label}`, node, maxDimension: 2400 };
  }),
];
return targets.map((target) => ({ label: target.label, nodeId: target.node.id, maxDimension: target.maxDimension }));
```

Expected: 15 target records: Cover, Documentation, Components overview, seven Foundations Sections and five representative Component Sections.

For every returned record, call `get_screenshot` with `fileKey: "OCCCTRlop7gBwbAsobYIen"`, its literal `nodeId`, and its `maxDimension`. Do not skip a record. This captures:

- Cover Frame;
- `OpenDesign Documentation` Frame;
- each of the seven Foundations Sections;
- the full Components Page at a thumbnail scale plus at least Button, Data Table, Sidebar, Message and Popover Sections at readable scale.

Human QA checks:

- titles and descriptions are readable;
- Docs Button and Footer space are gone;
- preserved examples match their source layout;
- generated Foundation tables are not clipped;
- Light/Dark semantic swatches differ where expected;
- Section labels and A–Z placement are understandable at canvas level.

Expected: no visual defect. If any defect is found, return to the owning task, fix it, and rerun Task 10 Step 1.

- [ ] **Step 3: Save the accepted final Version History snapshot**

```javascript
const result = await figma.saveVersionHistoryAsync(
  "OpenDesign single-file design system migration complete",
  "Seven-page OpenDesign architecture with normalized variables, consolidated foundations and components, source identity removed, and acceptance checks passed."
);
return result;
```

Expected: record the final Version History identifier.

- [ ] **Step 4: Verify repository documentation state**

Run:

```powershell
pwsh -NoProfile -File scripts/check-docs.ps1
git diff --check
git status --short
```

Expected: documentation checks pass; no runtime source files changed; only explicitly approved active Spec/Plan records or later report changes appear.

- [ ] **Step 5: Deliver the migration report**

The report must state:

- pre-migration and final Version History identifiers;
- before/after Page, Collection, Variable, Text Style, Effect Style, Component, Component Set and Instance totals;
- number of Component Sections produced;
- the deleted Page list;
- the Collection/Mode rename table;
- the Typography spacing repairs;
- the canonical/removed duplicate icon IDs and swapped Instance count;
- automated acceptance result;
- visual QA screenshots checked;
- any explicit limitation left for later visual design or code synchronization.

Expected: the report distinguishes Figma design completion from Desktop code implementation and makes no runtime capability claim.
