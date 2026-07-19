# 桌面端字体偏好实施计划

> **面向 agentic worker：** 必须使用 `superpowers:subagent-driven-development`（推荐）或 `superpowers:executing-plans` 按任务逐项实施。本计划用复选框追踪步骤。

**目标：** 在 Desktop Host 外观页提供可持久化的 UI 与代码字体下拉框，立即且相互独立地应用到整个渲染器。

**架构：** 新建无 React 依赖的字体偏好核心，负责固定选项、`localStorage`、HTML 属性和首屏初始化；`FontProvider` 只向 React 暴露状态。全局 CSS 用 `--font-ui` 与 `--font-code` 驱动普通文本和 Tailwind `font-mono`；两个 Fontsource 可变字体包由 Vite 随 Tauri 应用打包。

**技术栈：** React 19、TypeScript、Tailwind CSS 4、Vitest、Testing Library、Vite、Tauri、`@fontsource-variable/noto-sans-sc`、`@fontsource-variable/jetbrains-mono`。

## 全局约束

- 所有改动仅限 `apps/desktop-host` 及对应文档；不修改 Tauri、Agent Server、LangGraph、MCP 或模型运行时。
- 字体偏好仅保存于 renderer `localStorage`，不进入 assistant-ui runtime、thread metadata、runtime context、Tauri process state 或 MCP config。
- UI 字体只能是 `system | noto-sans-sc | microsoft-yahei-ui | dengxian`；代码字体只能是 `system | cascadia-mono | consolas | jetbrains-mono`。
- 使用有可见中文标签的原生 HTML `select`；不新增自定义 Select runtime。
- Noto Sans SC 与 JetBrains Mono 使用 Fontsource 可变字体包本地打包，运行时不得从 CDN 请求字体。
- 无效存储值、存储访问失败或系统字体缺失时安全回退；UI 与代码字体必须相互独立。
- 不覆盖、暂存或提交工作区中无关的既有改动；每个提交只包含本任务相关文件。
- 代码完成后运行 `graphify update .`，并用实际命令输出更新验证文档。

---

## 文件结构与职责

| 路径 | 角色 |
|---|---|
| `apps/desktop-host/src/fonts/fontPreferences.ts` | 固定值类型、选项、解析、存储、文档属性与首屏初始化；不依赖 React。 |
| `apps/desktop-host/src/fonts/FontProvider.tsx` | React Context、恢复、即时 DOM 应用和持久化。 |
| `apps/desktop-host/src/settings/FontSelectRow.tsx` | 单条紧凑、可访问的原生下拉设置行。 |
| `apps/desktop-host/src/settings/SettingsView.tsx` | 在外观页组装两个字体下拉框。 |
| `apps/desktop-host/src/main.tsx`、`src/App.tsx` | 渲染前初始化与 Provider 挂载。 |
| `apps/desktop-host/src/index.css` | 字体资源、CSS 栈、Tailwind `font-mono` 与语义代码元素接线。 |
| `apps/desktop-host/src/test/fontPreferences.test.ts`、`FontProvider.test.tsx` | 核心与 Context 测试。 |
| `apps/desktop-host/src/test/SettingsView.test.tsx`、`themeStyles.test.ts` | 外观交互与 CSS 契约测试。 |
| `apps/desktop-host/package.json`、`package-lock.json` | 两个 Fontsource 生产依赖。 |
| `docs/architecture/windows-desktop-agent-core-loop.md`、`docs/DEVELOPMENT_TESTING.md` | 当前架构事实与实际验证记录。 |

## Task 1：实现和验证字体偏好核心

**文件：**

- 创建：`apps/desktop-host/src/fonts/fontPreferences.ts`
- 创建：`apps/desktop-host/src/test/fontPreferences.test.ts`

**接口：**

- 产出：`UiFontPreference`、`CodeFontPreference`、`FontPreferences`、`UI_FONT_OPTIONS`、`CODE_FONT_OPTIONS`。
- 产出：`parseUiFontPreference()`、`parseCodeFontPreference()`、`readStoredFontPreferences()`、`writeStoredUiFont()`、`writeStoredCodeFont()`、`applyFontPreferences()`、`initializeFonts()`。

- [ ] **Step 1：编写失败测试**

创建 `apps/desktop-host/src/test/fontPreferences.test.ts`：

```ts
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  CODE_FONT_STORAGE_KEY,
  UI_FONT_STORAGE_KEY,
  applyFontPreferences,
  initializeFonts,
  parseCodeFontPreference,
  parseUiFontPreference,
  readStoredFontPreferences,
  writeStoredCodeFont,
  writeStoredUiFont,
} from "@/fonts/fontPreferences";

describe("font preferences core", () => {
  beforeEach(() => {
    localStorage.clear();
    delete document.documentElement.dataset.uiFont;
    delete document.documentElement.dataset.codeFont;
  });

  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    delete document.documentElement.dataset.uiFont;
    delete document.documentElement.dataset.codeFont;
  });

  it("accepts only approved values", () => {
    expect(parseUiFontPreference("system")).toBe("system");
    expect(parseUiFontPreference("noto-sans-sc")).toBe("noto-sans-sc");
    expect(parseUiFontPreference("microsoft-yahei-ui")).toBe("microsoft-yahei-ui");
    expect(parseUiFontPreference("dengxian")).toBe("dengxian");
    expect(parseUiFontPreference("serif")).toBe("system");
    expect(parseCodeFontPreference("system")).toBe("system");
    expect(parseCodeFontPreference("cascadia-mono")).toBe("cascadia-mono");
    expect(parseCodeFontPreference("consolas")).toBe("consolas");
    expect(parseCodeFontPreference("jetbrains-mono")).toBe("jetbrains-mono");
    expect(parseCodeFontPreference("fira-code")).toBe("system");
  });

  it("persists and restores both keys", () => {
    expect(writeStoredUiFont("noto-sans-sc", localStorage)).toBe(true);
    expect(writeStoredCodeFont("jetbrains-mono", localStorage)).toBe(true);
    expect(localStorage.getItem(UI_FONT_STORAGE_KEY)).toBe("noto-sans-sc");
    expect(localStorage.getItem(CODE_FONT_STORAGE_KEY)).toBe("jetbrains-mono");
    expect(readStoredFontPreferences(localStorage)).toEqual({
      uiFont: "noto-sans-sc",
      codeFont: "jetbrains-mono",
    });
  });

  it("falls back when storage throws", () => {
    const brokenStorage = {
      getItem: vi.fn(() => { throw new Error("blocked"); }),
      setItem: vi.fn(() => { throw new Error("blocked"); }),
    };
    expect(readStoredFontPreferences(brokenStorage)).toEqual({
      uiFont: "system",
      codeFont: "system",
    });
    expect(writeStoredUiFont("dengxian", brokenStorage)).toBe(false);
    expect(writeStoredCodeFont("consolas", brokenStorage)).toBe(false);
  });

  it("sets root attributes and initializes saved values", () => {
    applyFontPreferences(
      { uiFont: "microsoft-yahei-ui", codeFont: "cascadia-mono" },
      document.documentElement,
    );
    expect(document.documentElement).toHaveAttribute("data-ui-font", "microsoft-yahei-ui");
    expect(document.documentElement).toHaveAttribute("data-code-font", "cascadia-mono");
    localStorage.setItem(UI_FONT_STORAGE_KEY, "noto-sans-sc");
    localStorage.setItem(CODE_FONT_STORAGE_KEY, "jetbrains-mono");
    expect(initializeFonts({ storage: localStorage, root: document.documentElement })).toEqual({
      uiFont: "noto-sans-sc",
      codeFont: "jetbrains-mono",
    });
  });
});
```

- [ ] **Step 2：确认测试红灯**

运行：

```powershell
cd apps\desktop-host
npm test -- src/test/fontPreferences.test.ts
```

预期：失败，提示无法解析 `@/fonts/fontPreferences`。

- [ ] **Step 3：实现最小核心**

创建 `apps/desktop-host/src/fonts/fontPreferences.ts`：

```ts
export const UI_FONT_STORAGE_KEY = "opendesign.uiFont";
export const CODE_FONT_STORAGE_KEY = "opendesign.codeFont";

export type UiFontPreference = "system" | "noto-sans-sc" | "microsoft-yahei-ui" | "dengxian";
export type CodeFontPreference = "system" | "cascadia-mono" | "consolas" | "jetbrains-mono";
export type FontPreferences = { uiFont: UiFontPreference; codeFont: CodeFontPreference };
export type FontStorage = Pick<Storage, "getItem" | "setItem">;

export const UI_FONT_OPTIONS: ReadonlyArray<{ value: UiFontPreference; label: string }> = [
  { value: "system", label: "跟随系统" },
  { value: "noto-sans-sc", label: "Noto Sans SC" },
  { value: "microsoft-yahei-ui", label: "微软雅黑 UI" },
  { value: "dengxian", label: "等线" },
];
export const CODE_FONT_OPTIONS: ReadonlyArray<{ value: CodeFontPreference; label: string }> = [
  { value: "system", label: "跟随系统" },
  { value: "cascadia-mono", label: "Cascadia Mono" },
  { value: "consolas", label: "Consolas" },
  { value: "jetbrains-mono", label: "JetBrains Mono" },
];

export function parseUiFontPreference(value: string | null): UiFontPreference {
  return UI_FONT_OPTIONS.some((option) => option.value === value) ? value as UiFontPreference : "system";
}
export function parseCodeFontPreference(value: string | null): CodeFontPreference {
  return CODE_FONT_OPTIONS.some((option) => option.value === value) ? value as CodeFontPreference : "system";
}
export function readStoredFontPreferences(storage: FontStorage | undefined = getBrowserStorage()): FontPreferences {
  try {
    return {
      uiFont: parseUiFontPreference(storage?.getItem(UI_FONT_STORAGE_KEY) ?? null),
      codeFont: parseCodeFontPreference(storage?.getItem(CODE_FONT_STORAGE_KEY) ?? null),
    };
  } catch {
    return { uiFont: "system", codeFont: "system" };
  }
}
export function writeStoredUiFont(value: UiFontPreference, storage: FontStorage | undefined = getBrowserStorage()): boolean {
  try { storage?.setItem(UI_FONT_STORAGE_KEY, value); return storage !== undefined; } catch { return false; }
}
export function writeStoredCodeFont(value: CodeFontPreference, storage: FontStorage | undefined = getBrowserStorage()): boolean {
  try { storage?.setItem(CODE_FONT_STORAGE_KEY, value); return storage !== undefined; } catch { return false; }
}
export function applyFontPreferences(preferences: FontPreferences, root: HTMLElement | undefined = getDocumentRoot()) {
  if (!root) return;
  root.dataset.uiFont = preferences.uiFont;
  root.dataset.codeFont = preferences.codeFont;
}
export function initializeFonts({ storage = getBrowserStorage(), root = getDocumentRoot() }: { storage?: FontStorage; root?: HTMLElement } = {}): FontPreferences {
  const preferences = readStoredFontPreferences(storage);
  applyFontPreferences(preferences, root);
  return preferences;
}
function getBrowserStorage(): FontStorage | undefined {
  try { return typeof window === "undefined" ? undefined : window.localStorage; } catch { return undefined; }
}
function getDocumentRoot(): HTMLElement | undefined {
  return typeof document === "undefined" ? undefined : document.documentElement;
}
```

- [ ] **Step 4：确认绿灯并提交**

运行：

```powershell
cd apps\desktop-host
npm test -- src/test/fontPreferences.test.ts
git add src/fonts/fontPreferences.ts src/test/fontPreferences.test.ts
git commit -m "feat: add persisted font preference core"
```

预期：测试通过；提交只包含本任务的两个新文件。

## Task 2：Provider、首屏恢复和字体 CSS

**文件：**

- 创建：`apps/desktop-host/src/fonts/FontProvider.tsx`
- 创建：`apps/desktop-host/src/test/FontProvider.test.tsx`
- 修改：`apps/desktop-host/src/main.tsx`、`apps/desktop-host/src/App.tsx`
- 修改：`apps/desktop-host/package.json`、`apps/desktop-host/package-lock.json`、`apps/desktop-host/src/index.css`
- 修改：`apps/desktop-host/src/test/themeStyles.test.ts`

**接口：**

- 消费：Task 1 的 `FontPreferences`、读写函数和 DOM 应用函数。
- 产出：`FontProvider` 与 `useFonts()`，Context 值为 `{ uiFont, codeFont, setUiFont, setCodeFont }`。
- 产出：`--font-ui`、`--font-code` 与 Tailwind `--font-sans`、`--font-mono` 映射。

- [ ] **Step 1：编写 Provider 与 CSS 契约失败测试**

创建 `apps/desktop-host/src/test/FontProvider.test.tsx`：

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { FontProvider, useFonts } from "@/fonts/FontProvider";
import { CODE_FONT_STORAGE_KEY, UI_FONT_STORAGE_KEY } from "@/fonts/fontPreferences";

function Harness() {
  const { codeFont, setCodeFont, setUiFont, uiFont } = useFonts();
  return <><output aria-label="ui font">{uiFont}</output><output aria-label="code font">{codeFont}</output><button onClick={() => setUiFont("dengxian")}>等线</button><button onClick={() => setCodeFont("jetbrains-mono")}>JetBrains Mono</button></>;
}

describe("FontProvider", () => {
  beforeEach(() => { localStorage.clear(); delete document.documentElement.dataset.uiFont; delete document.documentElement.dataset.codeFont; });
  afterEach(() => { localStorage.clear(); delete document.documentElement.dataset.uiFont; delete document.documentElement.dataset.codeFont; });

  it("restores, applies, and persists independent values", async () => {
    localStorage.setItem(UI_FONT_STORAGE_KEY, "noto-sans-sc");
    localStorage.setItem(CODE_FONT_STORAGE_KEY, "consolas");
    const user = userEvent.setup();
    render(<FontProvider><Harness /></FontProvider>);
    expect(screen.getByLabelText("ui font")).toHaveTextContent("noto-sans-sc");
    expect(screen.getByLabelText("code font")).toHaveTextContent("consolas");
    await user.click(screen.getByRole("button", { name: "等线" }));
    await user.click(screen.getByRole("button", { name: "JetBrains Mono" }));
    expect(document.documentElement).toHaveAttribute("data-ui-font", "dengxian");
    expect(document.documentElement).toHaveAttribute("data-code-font", "jetbrains-mono");
    expect(localStorage.getItem(UI_FONT_STORAGE_KEY)).toBe("dengxian");
    expect(localStorage.getItem(CODE_FONT_STORAGE_KEY)).toBe("jetbrains-mono");
  });
});
```

在 `apps/desktop-host/src/test/themeStyles.test.ts` 的既有 `describe` 中增加：

```ts
it("wires independent UI and code font tokens", () => {
  expect(css).toContain('@import "@fontsource-variable/noto-sans-sc/index.css"');
  expect(css).toContain('@import "@fontsource-variable/jetbrains-mono/index.css"');
  expect(css).toContain("--font-sans: var(--font-ui)");
  expect(css).toContain("--font-mono: var(--font-code)");
  expect(css).toContain('html[data-ui-font="noto-sans-sc"]');
  expect(css).toContain('html[data-code-font="jetbrains-mono"]');
  expect(css).toMatch(/code,\s*kbd,\s*samp,\s*pre\s*\{/);
  expect(css).toContain("font-family: var(--font-code)");
});
```

运行：

```powershell
cd apps\desktop-host
npm test -- src/test/FontProvider.test.tsx src/test/themeStyles.test.ts
```

预期：两个新增用例均失败，因 Provider 与字体 CSS 尚不存在。

- [ ] **Step 2：实现 Provider 与启动接线**

创建 `apps/desktop-host/src/fonts/FontProvider.tsx`：

```tsx
import { createContext, useCallback, useContext, useLayoutEffect, useMemo, useState, type PropsWithChildren } from "react";
import { applyFontPreferences, readStoredFontPreferences, writeStoredCodeFont, writeStoredUiFont, type CodeFontPreference, type UiFontPreference } from "./fontPreferences";

type FontContextValue = { uiFont: UiFontPreference; codeFont: CodeFontPreference; setUiFont: (font: UiFontPreference) => void; setCodeFont: (font: CodeFontPreference) => void };
const FontContext = createContext<FontContextValue | null>(null);

export function FontProvider({ children }: PropsWithChildren) {
  const [preferences, setPreferences] = useState(() => readStoredFontPreferences());
  useLayoutEffect(() => { applyFontPreferences(preferences); }, [preferences]);
  const setUiFont = useCallback((uiFont: UiFontPreference) => { setPreferences((current) => ({ ...current, uiFont })); writeStoredUiFont(uiFont); }, []);
  const setCodeFont = useCallback((codeFont: CodeFontPreference) => { setPreferences((current) => ({ ...current, codeFont })); writeStoredCodeFont(codeFont); }, []);
  const value = useMemo(() => ({ uiFont: preferences.uiFont, codeFont: preferences.codeFont, setUiFont, setCodeFont }), [preferences, setCodeFont, setUiFont]);
  return <FontContext.Provider value={value}>{children}</FontContext.Provider>;
}

export function useFonts() {
  const context = useContext(FontContext);
  if (!context) throw new Error("useFonts must be used inside FontProvider");
  return context;
}
```

在 `src/main.tsx` 中增加导入并在 `initializeTheme();` 后、`createRoot()` 前调用：

```ts
import { initializeFonts } from "./fonts/fontPreferences";

initializeFonts();
```

在 `src/App.tsx` 中导入 `FontProvider`，并将现有树包裹为：

```tsx
<ThemeProvider>
  <FontProvider>
    <RuntimeProvider>
      <AgentServerAutostart />
      <McpServerManagerProvider>
        <AppNavigationProvider>
          <DesktopApp />
        </AppNavigationProvider>
      </McpServerManagerProvider>
    </RuntimeProvider>
  </FontProvider>
</ThemeProvider>
```

- [ ] **Step 3：安装字体包并实现 CSS**

运行：

```powershell
cd apps\desktop-host
npm install @fontsource-variable/noto-sans-sc@5.2.10 @fontsource-variable/jetbrains-mono@5.2.8
```

在 `src/index.css` 的首行加入：

```css
@import "@fontsource-variable/noto-sans-sc/index.css";
@import "@fontsource-variable/jetbrains-mono/index.css";
```

在 `@theme inline` 中加入：

```css
  --font-sans: var(--font-ui);
  --font-mono: var(--font-code);
```

在 `:root` 中加入默认栈，并在 `.dark` 之前加入属性覆盖：

```css
  --font-ui: ui-sans-serif, system-ui, sans-serif, "Apple Color Emoji", "Segoe UI Emoji", "Segoe UI Symbol", "Noto Color Emoji";
  --font-code: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

html[data-ui-font="noto-sans-sc"] { --font-ui: "Noto Sans SC Variable", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif; }
html[data-ui-font="microsoft-yahei-ui"] { --font-ui: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif; }
html[data-ui-font="dengxian"] { --font-ui: DengXian, "Microsoft YaHei UI", "Microsoft YaHei", sans-serif; }
html[data-code-font="cascadia-mono"] { --font-code: "Cascadia Mono", Consolas, "Liberation Mono", monospace; }
html[data-code-font="consolas"] { --font-code: Consolas, "Cascadia Mono", "Liberation Mono", monospace; }
html[data-code-font="jetbrains-mono"] { --font-code: "JetBrains Mono Variable", "Cascadia Mono", Consolas, monospace; }
```

将现有 `html` 规则改为 `color-scheme: light; font-family: var(--font-ui);`，并在 `@layer base` 加入：

```css
  code,
  kbd,
  samp,
  pre {
    font-family: var(--font-code);
  }
```

- [ ] **Step 4：确认绿灯并提交**

运行：

```powershell
cd apps\desktop-host
npm test -- src/test/fontPreferences.test.ts src/test/FontProvider.test.tsx src/test/themeStyles.test.ts
npm run build
git add src/fonts/FontProvider.tsx src/test/FontProvider.test.tsx src/main.tsx src/App.tsx src/index.css src/test/themeStyles.test.ts package.json package-lock.json
git commit -m "feat: bundle and apply desktop font families"
```

预期：聚焦测试与构建均通过；提交仅包含本任务列出的文件。

## Task 3：外观页原生下拉框

**文件：**

- 创建：`apps/desktop-host/src/settings/FontSelectRow.tsx`
- 修改：`apps/desktop-host/src/settings/SettingsView.tsx`
- 修改：`apps/desktop-host/src/test/SettingsView.test.tsx`

**接口：**

- 消费：Task 1 的 `UI_FONT_OPTIONS`、`CODE_FONT_OPTIONS`；Task 2 的 `useFonts()`。
- 产出：两个角色为 `combobox`、可访问名称分别为“UI 字体”和“代码字体”的原生下拉框，每个精确含四个选项。

- [ ] **Step 1：扩展设置页失败测试**

将 `SettingsView.test.tsx` 的渲染包装成：

```tsx
function renderSettingsView() {
  return render(<ThemeProvider><FontProvider><SettingsView /></FontProvider></ThemeProvider>);
}
```

增加导入：

```ts
import { FontProvider } from "@/fonts/FontProvider";
import { CODE_FONT_STORAGE_KEY, UI_FONT_STORAGE_KEY } from "@/fonts/fontPreferences";
```

新增用例：

```tsx
it("offers the approved UI and code font dropdowns", () => {
  renderSettingsView();
  const uiFont = screen.getByRole("combobox", { name: "UI 字体" });
  const codeFont = screen.getByRole("combobox", { name: "代码字体" });
  expect(screen.getAllByRole("combobox")).toHaveLength(2);
  expect(uiFont).toHaveValue("system");
  expect(codeFont).toHaveValue("system");
  expect(uiFont.querySelectorAll("option")).toHaveLength(4);
  expect(codeFont.querySelectorAll("option")).toHaveLength(4);
});

it("persists UI and code choices independently", async () => {
  const user = userEvent.setup();
  renderSettingsView();
  await user.selectOptions(screen.getByRole("combobox", { name: "UI 字体" }), "noto-sans-sc");
  await user.selectOptions(screen.getByRole("combobox", { name: "代码字体" }), "jetbrains-mono");
  expect(localStorage.getItem(UI_FONT_STORAGE_KEY)).toBe("noto-sans-sc");
  expect(localStorage.getItem(CODE_FONT_STORAGE_KEY)).toBe("jetbrains-mono");
  expect(document.documentElement).toHaveAttribute("data-ui-font", "noto-sans-sc");
  expect(document.documentElement).toHaveAttribute("data-code-font", "jetbrains-mono");
});
```

运行：

```powershell
cd apps\desktop-host
npm test -- src/test/SettingsView.test.tsx
```

预期：失败，提示两个 combobox 尚不存在。

- [ ] **Step 2：实现设置行与页面接线**

创建 `apps/desktop-host/src/settings/FontSelectRow.tsx`：

```tsx
import { ChevronDownIcon } from "lucide-react";
import { useId } from "react";

type FontOption<T extends string> = { value: T; label: string };
type FontSelectRowProps<T extends string> = { label: string; value: T; options: ReadonlyArray<FontOption<T>>; onChange: (value: T) => void };

export function FontSelectRow<T extends string>({ label, value, options, onChange }: FontSelectRowProps<T>) {
  const id = useId();
  return <div className="flex items-center justify-between gap-4 border-b py-4 last:border-b-0"><label htmlFor={id} className="text-sm font-medium">{label}</label><div className="relative shrink-0"><select id={id} aria-label={label} value={value} onChange={(event) => onChange(event.target.value as T)} className="appearance-none rounded-lg border bg-background py-1.5 pl-3 pr-8 text-sm text-foreground shadow-xs outline-none transition-colors focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/40">{options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select><ChevronDownIcon className="pointer-events-none absolute right-2 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" aria-hidden="true" /></div></div>;
}
```

在 `SettingsView.tsx` 增加：

```ts
import { FontSelectRow } from "@/settings/FontSelectRow";
import { useFonts } from "@/fonts/FontProvider";
import { CODE_FONT_OPTIONS, UI_FONT_OPTIONS } from "@/fonts/fontPreferences";
```

在组件中读取：

```ts
const { codeFont, setCodeFont, setUiFont, uiFont } = useFonts();
```

在主题卡片后加入字体卡片：

```tsx
<div className="mt-4 rounded-xl border bg-card px-5 text-card-foreground">
  <div className="pt-5"><h3 className="text-sm font-medium">字体</h3><p className="mt-1 text-xs text-muted-foreground">更改会立即应用，并在下次启动时保留。</p></div>
  <div className="mt-3"><FontSelectRow label="UI 字体" value={uiFont} options={UI_FONT_OPTIONS} onChange={setUiFont} /><FontSelectRow label="代码字体" value={codeFont} options={CODE_FONT_OPTIONS} onChange={setCodeFont} /></div>
</div>
```

- [ ] **Step 3：确认绿灯并提交**

运行：

```powershell
cd apps\desktop-host
npm test -- src/test/SettingsView.test.tsx src/test/FontProvider.test.tsx
git add src/settings/FontSelectRow.tsx src/settings/SettingsView.tsx src/test/SettingsView.test.tsx
git commit -m "feat: add appearance font dropdowns"
```

预期：设置页保持三个主题单选项，并新增两个各含四个选项的 combobox；选择可独立存储和应用。

## Task 4：文档、全量验证与图谱更新

**文件：**

- 修改：`docs/architecture/windows-desktop-agent-core-loop.md`
- 修改：`docs/DEVELOPMENT_TESTING.md`
- 修改：`graphify-out/`（由 `graphify update .` 生成）

**接口：**

- 消费：Tasks 1–3 的存储键、HTML 属性、随包字体和实际验证结果。
- 产出：准确的当前架构事实、可复现验证记录和更新后的知识图谱。

- [ ] **Step 1：更新当前架构事实**

扩展 `docs/architecture/windows-desktop-agent-core-loop.md` 的 Desktop 主题说明：除 `system | light | dark` 主题外，记录 UI 和代码字体偏好仅保存于 renderer `localStorage`；字体通过 `<html>` 的 `data-ui-font`、`data-code-font` 与 CSS 变量驱动；Noto Sans SC 和 JetBrains Mono 由 Vite/Tauri 本地打包；这些偏好不进入 assistant-ui runtime、LangGraph thread/custom metadata、runtime context、Tauri process state、Agent Server config 或 MCP config。保留既有主题媒体查询行为，字体不参与该监听。

- [ ] **Step 2：运行全量验证**

运行：

```powershell
cd apps\desktop-host
npm test
npm run build
```

预期：两条命令均以退出码 `0` 结束。将实际命令、实际通过数量、构建警告和任何不阻塞的已知环境条件追加到 `docs/DEVELOPMENT_TESTING.md` 的新日期小节；不得预填或猜测测试数。

- [ ] **Step 3：更新图谱并提交**

从仓库根目录运行：

```powershell
graphify update .
git diff --check
git status --short
git add docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md graphify-out
git commit -m "docs: record desktop font preference verification"
```

预期：图谱含新增字体模块、设置组件、测试和文档关系；只暂存计划内文档和图谱产物，保持无关用户改动未暂存。

## 实施前自检

- 规格中的两个固定下拉框、八个精确选项和即时独立应用由 Tasks 1–3 覆盖。
- 规格中的存储、首屏初始化、DOM 属性、字体栈、随包字体与回退由 Tasks 1–2 覆盖。
- 规格中的无后端边界、验证、文档同步与图谱更新由 Task 4 覆盖。
- 接口名全程一致：`FontProvider`、`useFonts()`、`FontPreferences`、`initializeFonts()`、`setUiFont()`、`setCodeFont()`。
- 本计划不引入任意字体输入、系统字体枚举、排版细节设置、按任务字体偏好或后端改动。
