# OpenDesign Desktop Theme Settings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a persistent system/light/dark theme selector and a Claude-style two-column settings dialog opened from a fixed button at the bottom of the OpenDesign Desktop sidebar.

**Architecture:** Keep the feature entirely inside Desktop Host. A small theme core validates storage, resolves Windows color-scheme state, and applies one `dark` class to `<html>`; a React provider owns live state; semantic CSS tokens style main content and desktop chrome; a Base UI Dialog hosts the settings navigation and appearance controls without becoming an `AppNavigation` surface.

**Tech Stack:** React, TypeScript, Tailwind CSS v4 semantic tokens, Base UI Dialog, Lucide React, Vitest, Testing Library, Tauri WebView.

## Global Constraints

- The only theme modes are the exact values `system`, `light`, and `dark`; the default is `system`.
- Persist the selected mode only under `localStorage` key `opendesign.theme`.
- Apply the resolved theme with `<html class="dark" data-theme="dark">` or `<html data-theme="light">` before React renders.
- In light mode, the workspace and conversation remain white while the left and top chrome use a slightly darker near-white cool gray.
- In dark mode, every surface becomes neutral dark gray; the main workspace stays slightly lighter than the side and top chrome.
- The sidebar footer contains one functional `设置` button and no `用户资料` placeholder.
- Settings is a modal overlay, not a third `AppNavigation` surface, route, thread field, or Tauri command.
- The settings navigation contains only `外观`; the appearance page contains only `跟随系统`, `浅色`, and `深色`.
- Reuse the existing Base UI Dialog and Lucide icons; do not build custom focus trapping, portals, key handling, SVGs, or icon assets.
- Preserve unrelated dirty-worktree changes. Stage and commit only the files named by the current task.
- Do not modify assistant-ui runtime state, LangGraph state, Agent Server config, MCP config, model config, or Tauri process state.
- Source of truth: `docs/superpowers/specs/2026-07-18-desktop-theme-settings-design.md`.

---

## File Structure

### New files

- `apps/desktop-host/src/theme/theme.ts` — theme types, storage validation, system resolution, DOM application, and pre-render initialization.
- `apps/desktop-host/src/theme/ThemeProvider.tsx` — React context, media-query listener, persisted selection, and `useTheme`.
- `apps/desktop-host/src/settings/SettingsDialog.tsx` — controlled Base UI Dialog shell, fixed settings navigation, close behavior, and responsive two-column layout.
- `apps/desktop-host/src/test/theme.test.ts` — pure theme and initialization contracts.
- `apps/desktop-host/src/test/ThemeProvider.test.tsx` — provider persistence, system-event, DOM, and cleanup contracts.
- `apps/desktop-host/src/test/themeStyles.test.ts` — semantic token and chrome-consumer source contract.
- `apps/desktop-host/src/test/SettingsView.test.tsx` — accessible radio group and immediate theme switching.
- `apps/desktop-host/src/test/SettingsDialog.test.tsx` — dialog structure, close paths, focus return, and scope.

### Modified files

- `apps/desktop-host/src/main.tsx` — call `initializeTheme()` before `createRoot`.
- `apps/desktop-host/src/App.tsx` — place `ThemeProvider` above the existing runtime/provider tree.
- `apps/desktop-host/src/index.css` — replace unconditional system dark media override with explicit `.dark` variables and add desktop chrome tokens.
- `apps/desktop-host/src/shell/WindowTitleBar.tsx` — consume `bg-chrome`.
- `apps/desktop-host/src/shell/PrimarySidebar.tsx` — consume `bg-chrome`, accept settings-control props, and render the real bottom button.
- `apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx` — consume the chrome surface token.
- `apps/desktop-host/src/components/ui/dialog.tsx` — allow a caller-specific overlay class without changing the default overlay.
- `apps/desktop-host/src/settings/SettingsView.tsx` — replace the placeholder with the appearance radio group.
- `apps/desktop-host/src/assistant/AssistantShell.tsx` — own dialog visibility and connect the sidebar trigger to the settings overlay.
- `apps/desktop-host/src/test/PrimarySidebar.test.tsx` — lock the one-button footer behavior.
- `apps/desktop-host/src/test/AssistantShell.test.tsx` — lock dialog integration without navigation changes.
- `docs/architecture/windows-desktop-agent-core-loop.md` — record the implemented Desktop Host-only boundary.
- `docs/DEVELOPMENT_TESTING.md` — record the commands and visual verification actually performed.

---

### Task 1: Theme Core and Pre-Render Contract

**Files:**
- Create: `apps/desktop-host/src/theme/theme.ts`
- Create: `apps/desktop-host/src/test/theme.test.ts`

**Interfaces:**
- Consumes: browser `Storage`, `matchMedia`, and `document.documentElement` only through injectable narrow interfaces.
- Produces: `ThemeMode`, `ResolvedTheme`, `THEME_STORAGE_KEY`, `THEME_MEDIA_QUERY`, `parseThemeMode`, `readStoredTheme`, `writeStoredTheme`, `resolveTheme`, `applyResolvedTheme`, and `initializeTheme`.

- [ ] **Step 1: Write the failing theme core test**

Create `apps/desktop-host/src/test/theme.test.ts`:

```ts
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  THEME_MEDIA_QUERY,
  THEME_STORAGE_KEY,
  applyResolvedTheme,
  initializeTheme,
  parseThemeMode,
  readStoredTheme,
  resolveTheme,
  writeStoredTheme,
  type MatchMedia,
} from "@/theme/theme";

describe("theme core", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
  });

  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
  });

  it("accepts only the three supported storage values", () => {
    expect(parseThemeMode("system")).toBe("system");
    expect(parseThemeMode("light")).toBe("light");
    expect(parseThemeMode("dark")).toBe("dark");
    expect(parseThemeMode("sepia")).toBe("system");
    expect(parseThemeMode(null)).toBe("system");
  });

  it("reads and writes the fixed local storage key", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    expect(readStoredTheme(localStorage)).toBe("dark");

    expect(writeStoredTheme("light", localStorage)).toBe(true);
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
  });

  it("falls back safely when storage access throws", () => {
    const brokenStorage = {
      getItem: vi.fn(() => {
        throw new Error("blocked");
      }),
      setItem: vi.fn(() => {
        throw new Error("blocked");
      }),
    };

    expect(readStoredTheme(brokenStorage)).toBe("system");
    expect(writeStoredTheme("dark", brokenStorage)).toBe(false);
  });

  it("resolves system, light, and dark deterministically", () => {
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });

  it("applies exactly one resolved theme to the document root", () => {
    applyResolvedTheme("dark", document.documentElement);
    expect(document.documentElement).toHaveClass("dark");
    expect(document.documentElement).toHaveAttribute("data-theme", "dark");

    applyResolvedTheme("light", document.documentElement);
    expect(document.documentElement).not.toHaveClass("dark");
    expect(document.documentElement).toHaveAttribute("data-theme", "light");
  });

  it("initializes a stored system mode before React renders", () => {
    localStorage.setItem(THEME_STORAGE_KEY, "system");
    const matchMedia = vi.fn((query: string) => {
      expect(query).toBe(THEME_MEDIA_QUERY);
      return { matches: true };
    }) as MatchMedia;

    expect(
      initializeTheme({
        storage: localStorage,
        matchMedia,
        root: document.documentElement,
      }),
    ).toEqual({ mode: "system", resolvedTheme: "dark" });
    expect(document.documentElement).toHaveClass("dark");
  });

  it("treats an unavailable media query as a light system", () => {
    expect(
      initializeTheme({
        storage: localStorage,
        matchMedia: undefined,
        root: document.documentElement,
      }),
    ).toEqual({ mode: "system", resolvedTheme: "light" });
  });
});
```

- [ ] **Step 2: Run the test and verify the red state**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test -- theme.test.ts
```

Expected: FAIL because `@/theme/theme` does not exist.

- [ ] **Step 3: Implement the theme core**

Create `apps/desktop-host/src/theme/theme.ts`:

```ts
export const THEME_STORAGE_KEY = "opendesign.theme";
export const THEME_MEDIA_QUERY = "(prefers-color-scheme: dark)";

export type ThemeMode = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";
export type ThemeStorage = Pick<Storage, "getItem" | "setItem">;
export type MatchMedia = (
  query: string,
) => Pick<MediaQueryList, "matches">;

export function parseThemeMode(value: string | null): ThemeMode {
  return value === "light" || value === "dark" || value === "system"
    ? value
    : "system";
}

export function readStoredTheme(
  storage: ThemeStorage | undefined = getBrowserStorage(),
): ThemeMode {
  try {
    return parseThemeMode(storage?.getItem(THEME_STORAGE_KEY) ?? null);
  } catch {
    return "system";
  }
}

export function writeStoredTheme(
  mode: ThemeMode,
  storage: ThemeStorage | undefined = getBrowserStorage(),
): boolean {
  try {
    storage?.setItem(THEME_STORAGE_KEY, mode);
    return storage !== undefined;
  } catch {
    return false;
  }
}

export function resolveTheme(
  mode: ThemeMode,
  systemPrefersDark: boolean,
): ResolvedTheme {
  if (mode === "system") return systemPrefersDark ? "dark" : "light";
  return mode;
}

export function applyResolvedTheme(
  theme: ResolvedTheme,
  root: HTMLElement | undefined = getDocumentRoot(),
) {
  if (!root) return;
  root.classList.toggle("dark", theme === "dark");
  root.dataset.theme = theme;
}

export function initializeTheme({
  storage = getBrowserStorage(),
  matchMedia = getBrowserMatchMedia(),
  root = getDocumentRoot(),
}: {
  storage?: ThemeStorage;
  matchMedia?: MatchMedia;
  root?: HTMLElement;
} = {}) {
  const mode = readStoredTheme(storage);
  const systemPrefersDark = matchMedia?.(THEME_MEDIA_QUERY).matches ?? false;
  const resolvedTheme = resolveTheme(mode, systemPrefersDark);
  applyResolvedTheme(resolvedTheme, root);
  return { mode, resolvedTheme };
}

function getBrowserStorage(): ThemeStorage | undefined {
  try {
    return typeof window === "undefined" ? undefined : window.localStorage;
  } catch {
    return undefined;
  }
}

function getBrowserMatchMedia(): MatchMedia | undefined {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return undefined;
  }
  return window.matchMedia.bind(window);
}

function getDocumentRoot(): HTMLElement | undefined {
  return typeof document === "undefined" ? undefined : document.documentElement;
}
```

- [ ] **Step 4: Run the focused test and verify green**

Run:

```powershell
npm test -- theme.test.ts
```

Expected: 1 test file passes with 7 passing tests.

- [ ] **Step 5: Commit the theme core**

```powershell
git add -- src/theme/theme.ts src/test/theme.test.ts
git commit -m "feat(desktop): add theme resolution core"
```

### Task 2: React Theme Provider and Startup Wiring

**Files:**
- Create: `apps/desktop-host/src/theme/ThemeProvider.tsx`
- Create: `apps/desktop-host/src/test/ThemeProvider.test.tsx`
- Modify: `apps/desktop-host/src/main.tsx`
- Modify: `apps/desktop-host/src/App.tsx`

**Interfaces:**
- Consumes: Task 1 `ThemeMode`, `ResolvedTheme`, `readStoredTheme`, `writeStoredTheme`, `resolveTheme`, `applyResolvedTheme`, `initializeTheme`, and `THEME_MEDIA_QUERY`.
- Produces: `ThemeProvider` and `useTheme(): { mode; resolvedTheme; setMode }`.

- [ ] **Step 1: Write the failing provider test**

Create `apps/desktop-host/src/test/ThemeProvider.test.tsx`:

```tsx
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ThemeProvider, useTheme } from "@/theme/ThemeProvider";
import { THEME_MEDIA_QUERY, THEME_STORAGE_KEY } from "@/theme/theme";

type TestMediaQueryList = MediaQueryList & {
  emit: (matches: boolean) => void;
};

function createMediaQueryList(initialMatches: boolean): TestMediaQueryList {
  let matches = initialMatches;
  const listeners = new Set<(event: MediaQueryListEvent) => void>();

  return {
    get matches() {
      return matches;
    },
    media: THEME_MEDIA_QUERY,
    onchange: null,
    addEventListener: vi.fn((_type, listener) => {
      listeners.add(listener as (event: MediaQueryListEvent) => void);
    }),
    removeEventListener: vi.fn((_type, listener) => {
      listeners.delete(listener as (event: MediaQueryListEvent) => void);
    }),
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(() => true),
    emit(nextMatches: boolean) {
      matches = nextMatches;
      const event = { matches, media: THEME_MEDIA_QUERY } as MediaQueryListEvent;
      listeners.forEach((listener) => listener(event));
    },
  } as TestMediaQueryList;
}

function Harness() {
  const theme = useTheme();
  return (
    <div>
      <output aria-label="mode">{theme.mode}</output>
      <output aria-label="resolved theme">{theme.resolvedTheme}</output>
      <button type="button" onClick={() => theme.setMode("system")}>system</button>
      <button type="button" onClick={() => theme.setMode("light")}>light</button>
      <button type="button" onClick={() => theme.setMode("dark")}>dark</button>
    </div>
  );
}

describe("ThemeProvider", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
  });

  it("restores, applies, and persists an explicit theme", async () => {
    const media = createMediaQueryList(false);
    vi.stubGlobal("matchMedia", vi.fn(() => media));
    localStorage.setItem(THEME_STORAGE_KEY, "dark");
    const user = userEvent.setup();

    render(<ThemeProvider><Harness /></ThemeProvider>);

    expect(screen.getByLabelText("mode")).toHaveTextContent("dark");
    expect(screen.getByLabelText("resolved theme")).toHaveTextContent("dark");
    expect(document.documentElement).toHaveClass("dark");

    await user.click(screen.getByRole("button", { name: "light" }));

    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(screen.getByLabelText("resolved theme")).toHaveTextContent("light");
    expect(document.documentElement).not.toHaveClass("dark");
  });

  it("follows media changes only while mode is system", async () => {
    const media = createMediaQueryList(false);
    vi.stubGlobal("matchMedia", vi.fn(() => media));
    const user = userEvent.setup();

    render(<ThemeProvider><Harness /></ThemeProvider>);
    expect(screen.getByLabelText("resolved theme")).toHaveTextContent("light");

    act(() => media.emit(true));
    expect(screen.getByLabelText("resolved theme")).toHaveTextContent("dark");
    expect(document.documentElement).toHaveClass("dark");

    await user.click(screen.getByRole("button", { name: "light" }));
    act(() => {
      media.emit(false);
      media.emit(true);
    });
    expect(screen.getByLabelText("resolved theme")).toHaveTextContent("light");
    expect(document.documentElement).not.toHaveClass("dark");
  });

  it("removes the media listener on unmount", () => {
    const media = createMediaQueryList(false);
    vi.stubGlobal("matchMedia", vi.fn(() => media));

    const view = render(<ThemeProvider><Harness /></ThemeProvider>);
    view.unmount();

    expect(media.removeEventListener).toHaveBeenCalledWith(
      "change",
      expect.any(Function),
    );
  });
});
```

- [ ] **Step 2: Run the provider test and verify the red state**

Run:

```powershell
npm test -- ThemeProvider.test.tsx
```

Expected: FAIL because `@/theme/ThemeProvider` does not exist.

- [ ] **Step 3: Implement the provider**

Create `apps/desktop-host/src/theme/ThemeProvider.tsx`:

```tsx
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import {
  THEME_MEDIA_QUERY,
  applyResolvedTheme,
  readStoredTheme,
  resolveTheme,
  writeStoredTheme,
  type ResolvedTheme,
  type ThemeMode,
} from "./theme";

type ThemeContextValue = {
  mode: ThemeMode;
  resolvedTheme: ResolvedTheme;
  setMode: (mode: ThemeMode) => void;
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: PropsWithChildren) {
  const [mediaQuery] = useState(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return null;
    }
    return window.matchMedia(THEME_MEDIA_QUERY);
  });
  const [mode, setModeState] = useState<ThemeMode>(() => readStoredTheme());
  const [systemPrefersDark, setSystemPrefersDark] = useState(
    () => mediaQuery?.matches ?? false,
  );
  const resolvedTheme = resolveTheme(mode, systemPrefersDark);

  useEffect(() => {
    if (!mediaQuery) return;
    const onChange = (event: MediaQueryListEvent) => {
      setSystemPrefersDark(event.matches);
    };
    mediaQuery.addEventListener("change", onChange);
    return () => mediaQuery.removeEventListener("change", onChange);
  }, [mediaQuery]);

  useLayoutEffect(() => {
    applyResolvedTheme(resolvedTheme);
  }, [resolvedTheme]);

  const setMode = useCallback((nextMode: ThemeMode) => {
    setModeState(nextMode);
    writeStoredTheme(nextMode);
  }, []);

  const value = useMemo(
    () => ({ mode, resolvedTheme, setMode }),
    [mode, resolvedTheme, setMode],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used inside ThemeProvider");
  }
  return context;
}
```

- [ ] **Step 4: Wire pre-render initialization and provider ownership**

In `apps/desktop-host/src/main.tsx`, import and call the initializer before `createRoot`:

```tsx
import React from "react";
import ReactDOM from "react-dom/client";
import { App } from "./App";
import { initializeTheme } from "./theme/theme";
import "./index.css";

initializeTheme();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
```

In `apps/desktop-host/src/App.tsx`, make `ThemeProvider` the outer UI provider while preserving the existing provider order inside it:

```tsx
import { ThemeProvider } from "./theme/ThemeProvider";

export function App() {
  return (
    <ThemeProvider>
      <RuntimeProvider>
        <AgentServerAutostart />
        <McpServerManagerProvider>
          <AppNavigationProvider>
            <DesktopApp />
          </AppNavigationProvider>
        </McpServerManagerProvider>
      </RuntimeProvider>
    </ThemeProvider>
  );
}
```

Do not move `RuntimeProvider`, `McpServerManagerProvider`, or `AppNavigationProvider` relative to one another.

- [ ] **Step 5: Run focused and build verification**

Run:

```powershell
npm test -- theme.test.ts ThemeProvider.test.tsx
npm run build
```

Expected: both test files pass; TypeScript and Vite build exit with code 0. The existing Vite large-chunk warning is non-blocking.

- [ ] **Step 6: Commit provider and bootstrap wiring**

```powershell
git add -- src/theme/ThemeProvider.tsx src/test/ThemeProvider.test.tsx src/main.tsx src/App.tsx
git commit -m "feat(desktop): persist theme preference"
```

### Task 3: Semantic Color Tokens and Desktop Chrome

**Files:**
- Create: `apps/desktop-host/src/test/themeStyles.test.ts`
- Modify: `apps/desktop-host/src/index.css`
- Modify: `apps/desktop-host/src/shell/WindowTitleBar.tsx`
- Modify: `apps/desktop-host/src/shell/PrimarySidebar.tsx`
- Modify: `apps/desktop-host/src/plugins/PluginCatalogSidebar.tsx`

**Interfaces:**
- Consumes: Task 2 `<html>.dark` contract.
- Produces: Tailwind colors `chrome`, `chrome-foreground`, and `chrome-muted`, plus explicit light and `.dark` variable sets.

- [ ] **Step 1: Write the failing semantic-style contract test**

Create `apps/desktop-host/src/test/themeStyles.test.ts`:

```ts
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync(new URL("../index.css", import.meta.url), "utf8");
const titleBar = readFileSync(
  new URL("../shell/WindowTitleBar.tsx", import.meta.url),
  "utf8",
);
const primarySidebar = readFileSync(
  new URL("../shell/PrimarySidebar.tsx", import.meta.url),
  "utf8",
);
const pluginSidebar = readFileSync(
  new URL("../plugins/PluginCatalogSidebar.tsx", import.meta.url),
  "utf8",
);

describe("desktop theme style contract", () => {
  it("defines explicit chrome tokens and a class-controlled dark palette", () => {
    expect(css).toContain("--color-chrome: var(--chrome)");
    expect(css).toContain("--chrome: oklch(");
    expect(css).toMatch(/\.dark\s*\{/);
    expect(css).toContain("color-scheme: dark");
    expect(css).not.toContain("@media (prefers-color-scheme: dark)");
  });

  it("uses the chrome surface on the title and left navigation areas", () => {
    expect(titleBar).toContain("bg-chrome");
    expect(primarySidebar).toContain("bg-chrome");
    expect(pluginSidebar).toContain("bg-chrome");
  });
});
```

- [ ] **Step 2: Run the style test and verify the red state**

Run:

```powershell
npm test -- themeStyles.test.ts
```

Expected: FAIL because chrome tokens and `.dark` palette do not exist.

- [ ] **Step 3: Replace the palette blocks with explicit semantic tokens**

Extend `@theme inline` in `apps/desktop-host/src/index.css` with:

```css
  --color-chrome: var(--chrome);
  --color-chrome-foreground: var(--chrome-foreground);
  --color-chrome-muted: var(--chrome-muted);
```

Add these variables to `:root`, keeping the existing radius and width variables:

```css
  --chrome: oklch(0.982 0.005 248);
  --chrome-foreground: oklch(0.205 0.012 255);
  --chrome-muted: oklch(0.945 0.006 248);
```

Replace the entire `@media (prefers-color-scheme: dark) { :root { ... } }` block with this top-level class block:

```css
.dark {
  --background: oklch(0.205 0.008 260);
  --foreground: oklch(0.965 0.004 255);
  --card: oklch(0.22 0.008 260);
  --card-foreground: oklch(0.965 0.004 255);
  --popover: oklch(0.235 0.008 260);
  --popover-foreground: oklch(0.965 0.004 255);
  --primary: oklch(0.922 0.004 255);
  --primary-foreground: oklch(0.205 0.008 260);
  --secondary: oklch(0.28 0.008 260);
  --secondary-foreground: oklch(0.965 0.004 255);
  --muted: oklch(0.275 0.008 260);
  --muted-foreground: oklch(0.72 0.008 255);
  --accent: oklch(0.29 0.01 255);
  --accent-foreground: oklch(0.965 0.004 255);
  --destructive: oklch(0.704 0.191 22.216);
  --border: oklch(1 0 0 / 12%);
  --input: oklch(1 0 0 / 15%);
  --ring: oklch(0.65 0.012 255);
  --chrome: oklch(0.165 0.008 260);
  --chrome-foreground: oklch(0.96 0.004 255);
  --chrome-muted: oklch(0.235 0.01 258);
}
```

Add native control scheme declarations before `@layer base`:

```css
html {
  color-scheme: light;
}

html.dark {
  color-scheme: dark;
}
```

- [ ] **Step 4: Apply chrome tokens to the shell surfaces**

Make these exact class replacements:

```tsx
// WindowTitleBar.tsx header
className="app-titlebar flex h-10 shrink-0 items-center justify-between bg-chrome text-chrome-foreground"

// PrimarySidebar.tsx nav
className="primary-sidebar flex w-[var(--primary-sidebar-width)] shrink-0 flex-col border-r bg-chrome text-chrome-foreground"

// PluginCatalogSidebar.tsx nav
className="plugin-catalog-sidebar flex w-[var(--plugin-sidebar-width)] shrink-0 flex-col border-r bg-chrome text-chrome-foreground"
```

Keep `section` workspace surfaces on `bg-background`; do not add chrome color to `ThreadView`, messages, composer, or plugin details.

In `index.css`, extend existing component transitions without adding a full-page fade:

```css
  .app-titlebar,
  .plugin-catalog-sidebar {
    transition:
      background-color 160ms ease,
      color 160ms ease,
      border-color 160ms ease;
  }
```

Extend the existing reduced-motion rule so `.app-titlebar` and `.plugin-catalog-sidebar` use `transition: none`.

- [ ] **Step 5: Run style and shell regression tests**

Run:

```powershell
npm test -- themeStyles.test.ts PrimarySidebar.test.tsx WindowTitleBar.test.tsx AssistantShell.test.tsx
npm run build
```

Expected: all selected tests pass and the build exits with code 0.

- [ ] **Step 6: Commit semantic theme styling**

```powershell
git add -- src/index.css src/shell/WindowTitleBar.tsx src/shell/PrimarySidebar.tsx src/plugins/PluginCatalogSidebar.tsx src/test/themeStyles.test.ts
git commit -m "style(desktop): layer light and dark surfaces"
```

### Task 4: Accessible Appearance Settings

**Files:**
- Modify: `apps/desktop-host/src/settings/SettingsView.tsx`
- Create: `apps/desktop-host/src/test/SettingsView.test.tsx`

**Interfaces:**
- Consumes: Task 2 `useTheme()`.
- Produces: `SettingsView`, containing one native `radiogroup` named `主题` with values `system`, `light`, and `dark`.

- [ ] **Step 1: Write the failing appearance settings test**

Create `apps/desktop-host/src/test/SettingsView.test.tsx`:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { SettingsView } from "@/settings/SettingsView";
import { ThemeProvider } from "@/theme/ThemeProvider";
import { THEME_STORAGE_KEY } from "@/theme/theme";

describe("SettingsView", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  afterEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
  });

  it("offers exactly the three approved theme choices", () => {
    render(<ThemeProvider><SettingsView /></ThemeProvider>);

    expect(screen.getByRole("heading", { name: "外观" })).toBeInTheDocument();
    expect(screen.getByRole("radiogroup", { name: "主题" })).toBeInTheDocument();
    expect(screen.getAllByRole("radio")).toHaveLength(3);
    expect(screen.getByRole("radio", { name: /跟随系统/ })).toBeChecked();
    expect(screen.getByRole("radio", { name: /浅色/ })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: /深色/ })).not.toBeChecked();
    expect(screen.queryByText("账号")).not.toBeInTheDocument();
    expect(screen.queryByText("隐私")).not.toBeInTheDocument();
  });

  it("applies and persists a selection without closing its page", async () => {
    const user = userEvent.setup();
    render(<ThemeProvider><SettingsView /></ThemeProvider>);

    await user.click(screen.getByRole("radio", { name: /深色/ }));

    expect(screen.getByRole("radio", { name: /深色/ })).toBeChecked();
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement).toHaveClass("dark");
    expect(screen.getByRole("heading", { name: "外观" })).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run the settings view test and verify the red state**

Run:

```powershell
npm test -- SettingsView.test.tsx
```

Expected: FAIL because the current placeholder has no heading or radio group.

- [ ] **Step 3: Replace the placeholder with the approved appearance controls**

Replace `apps/desktop-host/src/settings/SettingsView.tsx` with:

```tsx
import { CheckIcon, MonitorIcon, MoonIcon, SunIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { useTheme } from "@/theme/ThemeProvider";
import type { ThemeMode } from "@/theme/theme";

const themeOptions: Array<{
  mode: ThemeMode;
  label: string;
  description: string;
  icon: typeof MonitorIcon;
}> = [
  {
    mode: "system",
    label: "跟随系统",
    description: "随 Windows 外观自动切换",
    icon: MonitorIcon,
  },
  {
    mode: "light",
    label: "浅色",
    description: "始终使用浅色界面",
    icon: SunIcon,
  },
  {
    mode: "dark",
    label: "深色",
    description: "始终使用深色界面",
    icon: MoonIcon,
  },
];

export function SettingsView() {
  const { mode, setMode } = useTheme();

  return (
    <section
      aria-labelledby="appearance-heading"
      className="mx-auto w-full max-w-[680px] p-6 sm:p-8"
    >
      <header className="pr-10">
        <h2 id="appearance-heading" className="text-lg font-semibold tracking-tight">
          外观
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          选择 OpenDesign 在这台设备上的显示方式。
        </p>
      </header>

      <div className="mt-8 rounded-xl border bg-card p-5 text-card-foreground">
        <div>
          <h3 className="text-sm font-medium">主题</h3>
          <p className="mt-1 text-xs text-muted-foreground">
            更改会立即应用，并在下次启动时保留。
          </p>
        </div>

        <fieldset
          role="radiogroup"
          aria-label="主题"
          className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-3"
        >
          <legend className="sr-only">主题</legend>
          {themeOptions.map((option) => {
            const selected = mode === option.mode;
            const Icon = option.icon;
            return (
              <label
                key={option.mode}
                className={cn(
                  "relative flex min-h-24 cursor-pointer flex-col rounded-lg border p-3 transition-colors",
                  "focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/40",
                  selected
                    ? "border-foreground/20 bg-accent text-accent-foreground"
                    : "border-border bg-background hover:bg-accent/60",
                )}
              >
                <input
                  className="sr-only"
                  type="radio"
                  name="theme"
                  value={option.mode}
                  checked={selected}
                  onChange={() => setMode(option.mode)}
                />
                <Icon className="size-4" aria-hidden="true" />
                <span className="mt-3 text-sm font-medium">{option.label}</span>
                <span className="mt-1 text-xs leading-4 text-muted-foreground">
                  {option.description}
                </span>
                {selected ? (
                  <CheckIcon className="absolute right-3 top-3 size-4" aria-hidden="true" />
                ) : null}
              </label>
            );
          })}
        </fieldset>
      </div>
    </section>
  );
}
```

- [ ] **Step 4: Run the appearance tests and build**

Run:

```powershell
npm test -- SettingsView.test.tsx ThemeProvider.test.tsx
npm run build
```

Expected: selected tests pass and build exits with code 0.

- [ ] **Step 5: Commit the appearance page**

```powershell
git add -- src/settings/SettingsView.tsx src/test/SettingsView.test.tsx
git commit -m "feat(desktop): add appearance settings"
```

### Task 5: Claude-Style Settings Dialog

**Files:**
- Create: `apps/desktop-host/src/settings/SettingsDialog.tsx`
- Create: `apps/desktop-host/src/test/SettingsDialog.test.tsx`
- Modify: `apps/desktop-host/src/components/ui/dialog.tsx`

**Interfaces:**
- Consumes: Task 4 `SettingsView` and the existing Base UI Dialog wrappers.
- Produces: `SettingsDialog({ open, onOpenChange, returnFocusRef })`.

- [ ] **Step 1: Write the failing dialog behavior test**

Create `apps/desktop-host/src/test/SettingsDialog.test.tsx`:

```tsx
import { useRef, useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { SettingsDialog } from "@/settings/SettingsDialog";
import { ThemeProvider } from "@/theme/ThemeProvider";

function Harness() {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  return (
    <ThemeProvider>
      <button ref={triggerRef} type="button" onClick={() => setOpen(true)}>
        设置
      </button>
      <SettingsDialog
        open={open}
        onOpenChange={setOpen}
        returnFocusRef={triggerRef}
      />
    </ThemeProvider>
  );
}

describe("SettingsDialog", () => {
  it("renders the approved two-column settings scope", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));

    expect(screen.getByRole("dialog", { name: "设置" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "设置导航" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "外观" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getByRole("radiogroup", { name: "主题" })).toBeInTheDocument();
    expect(screen.queryByRole("searchbox")).not.toBeInTheDocument();
  });

  it("closes with the close button and returns focus", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const trigger = screen.getByRole("button", { name: "设置" });

    await user.click(trigger);
    await user.click(screen.getByRole("button", { name: "关闭设置" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it("closes with Escape", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));
    await user.keyboard("{Escape}");

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("closes when the backdrop is clicked", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    await user.click(screen.getByRole("button", { name: "设置" }));
    const backdrop = document.querySelector<HTMLElement>(
      '[data-slot="dialog-overlay"]',
    );
    expect(backdrop).not.toBeNull();
    await user.click(backdrop!);

    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });
});
```

- [ ] **Step 2: Run the dialog test and verify the red state**

Run:

```powershell
npm test -- SettingsDialog.test.tsx
```

Expected: FAIL because `@/settings/SettingsDialog` does not exist.

- [ ] **Step 3: Add caller-specific overlay styling to the shared dialog wrapper**

Change the `DialogContent` signature in `apps/desktop-host/src/components/ui/dialog.tsx` to accept `overlayClassName`, and pass it only to the existing overlay:

```tsx
function DialogContent({
  className,
  overlayClassName,
  children,
  showCloseButton = true,
  ...props
}: DialogPrimitive.Popup.Props & {
  overlayClassName?: string
  showCloseButton?: boolean
}) {
  return (
    <DialogPortal>
      <DialogOverlay className={overlayClassName} />
      <DialogPrimitive.Popup
        data-slot="dialog-content"
        className={cn(
          "fixed top-1/2 left-1/2 z-50 grid w-full max-w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 gap-4 rounded-xl bg-popover p-4 text-sm text-popover-foreground ring-1 ring-foreground/10 duration-100 outline-none sm:max-w-sm data-open:animate-in data-open:fade-in-0 data-open:zoom-in-95 data-closed:animate-out data-closed:fade-out-0 data-closed:zoom-out-95",
          className
        )}
        {...props}
      >
        {children}
        {showCloseButton && (
          <DialogPrimitive.Close
            data-slot="dialog-close"
            render={
              <Button
                variant="ghost"
                className="absolute top-2 right-2"
                size="icon-sm"
              />
            }
          >
            <XIcon />
            <span className="sr-only">Close</span>
          </DialogPrimitive.Close>
        )}
      </DialogPrimitive.Popup>
    </DialogPortal>
  )
}
```

Keep every default class and export unchanged so attachment and command dialogs retain current behavior.

- [ ] **Step 4: Implement the responsive settings dialog**

Create `apps/desktop-host/src/settings/SettingsDialog.tsx`:

```tsx
import type { RefObject } from "react";
import { PaletteIcon, SettingsIcon, XIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { SettingsView } from "./SettingsView";

type SettingsDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
};

export function SettingsDialog({
  open,
  onOpenChange,
  returnFocusRef,
}: SettingsDialogProps) {
  const handleOpenChange = (nextOpen: boolean) => {
    onOpenChange(nextOpen);
    if (!nextOpen) {
      queueMicrotask(() => returnFocusRef.current?.focus());
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent
        showCloseButton={false}
        overlayClassName="bg-black/35 backdrop-blur-[2px] dark:bg-black/55"
        className="h-[min(700px,calc(100vh-48px))] w-[min(960px,calc(100vw-48px))] max-w-none grid-cols-1 grid-rows-[auto_minmax(0,1fr)] gap-0 overflow-hidden rounded-2xl border bg-background p-0 shadow-2xl ring-0 sm:grid-cols-[220px_minmax(0,1fr)] sm:grid-rows-1 sm:max-w-none max-sm:h-[calc(100vh-24px)] max-sm:w-[calc(100vw-24px)]"
      >
        <DialogDescription className="sr-only">
          调整 OpenDesign 桌面应用设置。
        </DialogDescription>

        <aside className="border-b bg-chrome p-3 text-chrome-foreground sm:border-b-0 sm:border-r sm:p-4">
          <div className="flex items-center gap-2 px-2 py-2">
            <SettingsIcon className="size-4" aria-hidden="true" />
            <DialogTitle className="text-base font-semibold">设置</DialogTitle>
          </div>
          <nav aria-label="设置导航" className="mt-2">
            <Button
              type="button"
              variant="ghost"
              aria-current="page"
              className="h-9 w-full justify-start gap-2 bg-chrome-muted px-3 font-normal"
            >
              <PaletteIcon className="size-4" aria-hidden="true" />
              外观
            </Button>
          </nav>
        </aside>

        <div className="relative min-h-0 overflow-y-auto bg-background">
          <DialogClose
            render={
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label="关闭设置"
                className="absolute right-3 top-3 z-10"
              />
            }
          >
            <XIcon className="size-4" aria-hidden="true" />
          </DialogClose>
          <SettingsView />
        </div>
      </DialogContent>
    </Dialog>
  );
}
```

- [ ] **Step 5: Run dialog and existing dialog-consumer verification**

Run:

```powershell
npm test -- SettingsDialog.test.tsx SettingsView.test.tsx registryBaseline.test.ts
npm run build
```

Expected: selected tests pass and build exits with code 0.

- [ ] **Step 6: Commit the settings dialog**

```powershell
git add -- src/settings/SettingsDialog.tsx src/test/SettingsDialog.test.tsx src/components/ui/dialog.tsx
git commit -m "feat(desktop): add settings dialog"
```

### Task 6: Fixed Sidebar Trigger and Shell Integration

**Files:**
- Modify: `apps/desktop-host/src/shell/PrimarySidebar.tsx`
- Modify: `apps/desktop-host/src/assistant/AssistantShell.tsx`
- Modify: `apps/desktop-host/src/test/PrimarySidebar.test.tsx`
- Modify: `apps/desktop-host/src/test/AssistantShell.test.tsx`

**Interfaces:**
- Consumes: Task 5 `SettingsDialog`.
- Produces: `PrimarySidebar({ settingsOpen, onOpenSettings, settingsButtonRef })`; `AssistantShell` owns only dialog visibility and the trigger ref.

- [ ] **Step 1: Change the sidebar test to require one real settings button**

Add `beforeEach` to the existing Vitest import in
`apps/desktop-host/src/test/PrimarySidebar.test.tsx`, then add:

```ts
const openSettings = vi.fn();
```

Reset both mocks before each test:

```ts
beforeEach(() => {
  switchToNewThread.mockReset();
  openSettings.mockReset();
});
```

Render the component with its new contract:

```tsx
<PrimarySidebar
  settingsOpen={false}
  onOpenSettings={openSettings}
  settingsButtonRef={{ current: null }}
/>
```

Replace the old absence assertion with:

```tsx
expect(screen.queryByRole("button", { name: "用户资料" })).not.toBeInTheDocument();
const settingsButton = screen.getByRole("button", { name: "设置" });
expect(settingsButton).toHaveAttribute("aria-expanded", "false");
await user.click(settingsButton);
expect(openSettings).toHaveBeenCalledOnce();
```

- [ ] **Step 2: Extend the shell integration test with settings behavior**

Add `waitFor` to the Testing Library import and import `ThemeProvider` in
`apps/desktop-host/src/test/AssistantShell.test.tsx`:

```tsx
import { render, screen, waitFor } from "@testing-library/react";
import { ThemeProvider } from "../theme/ThemeProvider";
```

Wrap the existing render without changing `AppNavigationProvider` placement:

```tsx
render(
  <ThemeProvider>
    <AppNavigationProvider>
      <AssistantShell composerToolbar={<div>MCP 工具</div>} />
    </AppNavigationProvider>
  </ThemeProvider>,
);
```

Before navigating to plugins, add this exact interaction:

```tsx
await user.click(screen.getByRole("button", { name: "设置" }));
expect(screen.getByRole("dialog", { name: "设置" })).toBeInTheDocument();
expect(screen.getByLabelText("智能体线程")).toBeInTheDocument();

await user.click(screen.getByRole("button", { name: "关闭设置" }));
await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
await waitFor(() => expect(screen.getByRole("button", { name: "设置" })).toHaveFocus());
```

The existing plugin navigation and sidebar-collapse assertions remain in the same test, proving dialog use did not change navigation history or selected workspace.

- [ ] **Step 3: Run both tests and verify the red state**

Run:

```powershell
npm test -- PrimarySidebar.test.tsx AssistantShell.test.tsx
```

Expected: FAIL because `PrimarySidebar` does not accept the settings props and no functional trigger is wired.

- [ ] **Step 4: Add the fixed sidebar footer contract**

In `apps/desktop-host/src/shell/PrimarySidebar.tsx`, import `type RefObject` and `SettingsIcon`, then define:

```tsx
type PrimarySidebarProps = {
  settingsOpen: boolean;
  onOpenSettings: () => void;
  settingsButtonRef: RefObject<HTMLButtonElement | null>;
};

export function PrimarySidebar({
  settingsOpen,
  onOpenSettings,
  settingsButtonRef,
}: PrimarySidebarProps) {
```

Append this footer after the existing flexing navigation-content `<div>` and before `</nav>`:

```tsx
<div className="shrink-0 border-t p-2">
  <Button
    ref={settingsButtonRef}
    type="button"
    variant="ghost"
    aria-expanded={settingsOpen}
    className="h-8 w-full justify-start gap-2 rounded-md px-2.5 text-sm font-normal"
    onClick={onOpenSettings}
  >
    <SettingsIcon className="size-4" aria-hidden="true" />
    设置
  </Button>
</div>
```

Do not add `用户资料` or any other footer control.

- [ ] **Step 5: Wire dialog state at the shell boundary**

In `apps/desktop-host/src/assistant/AssistantShell.tsx`:

```tsx
import { useEffect, useRef, useState, type ReactNode } from "react";
import { SettingsDialog } from "@/settings/SettingsDialog";
```

Inside `AssistantShell`, after the existing hooks:

```tsx
const [settingsOpen, setSettingsOpen] = useState(false);
const settingsButtonRef = useRef<HTMLButtonElement>(null);
```

Replace the current sidebar render with:

```tsx
{navigation.sidebarOpen ? (
  <PrimarySidebar
    settingsOpen={settingsOpen}
    onOpenSettings={() => setSettingsOpen(true)}
    settingsButtonRef={settingsButtonRef}
  />
) : null}
```

Render the dialog as the final child of the outer `.app-shell` container, after `.app-body`:

```tsx
<SettingsDialog
  open={settingsOpen}
  onOpenChange={setSettingsOpen}
  returnFocusRef={settingsButtonRef}
/>
```

Do not add settings to `AppLocation`, the navigation reducer, browser history, thread metadata, or runtime config.

- [ ] **Step 6: Run shell, navigation, and settings verification**

Run:

```powershell
npm test -- PrimarySidebar.test.tsx AssistantShell.test.tsx AppNavigation.test.tsx SettingsDialog.test.tsx
npm run build
```

Expected: selected tests pass; build exits with code 0.

- [ ] **Step 7: Commit the shell integration**

```powershell
git add -- src/shell/PrimarySidebar.tsx src/assistant/AssistantShell.tsx src/test/PrimarySidebar.test.tsx src/test/AssistantShell.test.tsx
git commit -m "feat(desktop): open settings from sidebar"
```

### Task 7: Full Verification, Visual QA, Documentation, and Graph Refresh

**Files:**
- Modify: `docs/architecture/windows-desktop-agent-core-loop.md`
- Modify: `docs/DEVELOPMENT_TESTING.md`
- Refresh: `graphify-out/**` through the project command, without staging unrelated pre-existing graph changes.
- Reference: `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-d4b2d68f-1f2e-439b-b327-e2627d1de3de.png`
- Reference: `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-093582e4-cef4-490b-93d8-478912418af3.png`
- Reference: `C:/Users/我爱小~1/AppData/Local/Temp/codex-clipboard-02ed20be-45c6-4310-b7c0-fe209344ef0a.png`

**Interfaces:**
- Consumes: all previous tasks and the three user-provided reference screenshots.
- Produces: verified theme/settings behavior and truthful current-architecture/testing records.

- [ ] **Step 1: Run the complete Desktop Host automated suite**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
```

Expected: every Vitest file passes and the build exits with code 0. Existing Vite chunk-size warnings remain non-blocking; any test failure blocks completion.

- [ ] **Step 2: Start the frontend for visual capture**

Run in a persistent terminal:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm run dev
```

Expected: Vite serves `http://127.0.0.1:1420` with no compile errors.

Use the Codex in-app Browser when available. If it is unavailable, pause and ask the user before invoking the Playwright CLI, as required by the Product Design browser rule.

- [ ] **Step 3: Capture the exact visual states**

At 1440×900 capture:

1. light chat workspace;
2. light settings dialog;
3. dark chat workspace;
4. dark settings dialog.

At 620×800 capture the settings dialog and confirm the single-column layout. Keep each screenshot path in the task notes so the final response can link to evidence.

- [ ] **Step 4: Run source-to-implementation visual comparison**

Invoke `product-design:image-to-code` for its source-to-implementation comparison loop. If any listed reference path no longer exists, stop and ask the user to reattach that image; do not recreate it from memory. Compare the user-provided Claude settings screenshot against the settings-dialog capture, and the Codex screenshot against the light workspace capture, in matched side-by-side inputs. Check dialog placement, 220px navigation proportion, white/near-white chrome hierarchy, dark surface ordering, padding, radii, border weight, close-button position, overlay strength, label alignment, and absence of horizontal overflow.

Expected: the implementation matches the explicit dimensions, token relationships, spacing, and responsive behavior in Tasks 3–5 with no material mismatch. If the comparison fails, record the exact mismatched element and measured/visible delta, stop this plan, and write a focused corrective plan before mutating production code. Do not improvise a redesign of chat, plugins, composer, or messages.

- [ ] **Step 5: Verify theme behavior manually**

In the running UI, ask the user to make the Windows appearance changes; do not modify operating-system theme settings through the shell:

1. choose `跟随系统`, change Windows between light and dark, and verify the app follows;
2. choose `浅色`, change Windows to dark, and verify the app remains light;
3. choose `深色`, change Windows to light, and verify the app remains dark;
4. reload after each explicit choice and verify persistence;
5. open settings, switch themes without closing it, close by button and Escape, and verify focus returns to `设置`;
6. collapse and restore the sidebar and verify the only settings trigger disappears and returns with it;
7. navigate between chat and plugins and verify settings never changes the active surface.

Any behavior that cannot be exercised in the available Windows session must be recorded as blocked rather than passed.

- [ ] **Step 6: Update current architecture documentation**

Add this paragraph to the Desktop renderer boundary section of `docs/architecture/windows-desktop-agent-core-loop.md`, adjusting only tense if every stated behavior passed:

```markdown
- Desktop Host 提供 `system | light | dark` 三态本地主题和模态设置浮层。主题偏好只保存在 renderer
  的 `localStorage`，通过 `<html>` 的 resolved theme class 驱动语义颜色 token；`system` 监听 Windows
  color-scheme。设置浮层不属于 `AppNavigation` surface，主题不进入 assistant-ui runtime、LangGraph
  thread/custom metadata、runtime context、Tauri process state、Agent Server config 或 MCP config。
```

- [ ] **Step 7: Record executed verification truthfully**

Append this section to `docs/DEVELOPMENT_TESTING.md` only after the commands and listed checks have passed:

````markdown
### Desktop 三态主题与设置浮层

已执行：

```powershell
cd apps\desktop-host
npm test
npm run build
```

- `system`、`light`、`dark` 的恢复、持久化、DOM class 与系统媒体查询监听由自动化测试覆盖；
- 浅色/深色聊天页和设置浮层已按 1440×900 检查，窄屏设置布局已按 620×800 检查；
- 设置按钮、关闭按钮、Escape、焦点返回、侧栏折叠与聊天/插件 surface 保持行为已验证；
- 视觉对比使用用户提供的 Claude Desktop 设置参考和 Codex Desktop 浅色参考。
````

If a visual or Windows system-switch check was blocked, replace only the corresponding bullet with a precise blocked statement and reason; do not retain a false “已验证” claim.

- [ ] **Step 8: Refresh the project knowledge graph**

Run from the repository root:

```powershell
cd D:\AI\Opendesign
graphify update .
```

Expected: command exits with code 0 and the graph includes the new theme/settings files and relationships. Because `graphify-out` was already dirty before this feature, inspect its diff and do not stage unrelated pre-existing graph artifacts in the feature commit.

- [ ] **Step 9: Re-run final verification after documentation and QA fixes**

Run:

```powershell
cd D:\AI\Opendesign\apps\desktop-host
npm test
npm run build
git diff --check
```

Expected: all tests pass, build exits with code 0, and `git diff --check` prints no whitespace errors.

- [ ] **Step 10: Commit verified documentation and any final scoped fixes**

Stage only feature-owned files shown by `git status --short`, explicitly excluding unrelated user changes and pre-existing graph artifacts:

```powershell
git add -- docs/architecture/windows-desktop-agent-core-loop.md docs/DEVELOPMENT_TESTING.md
git commit -m "docs: record desktop theme settings"
```

---

## Final Acceptance Checklist

- [ ] The sidebar has one fixed `设置` footer button and no `用户资料` placeholder.
- [ ] The dialog is centered, modal, responsive, and contains only `外观` navigation.
- [ ] `跟随系统`, `浅色`, and `深色` are visible native radio choices with checked semantics.
- [ ] Theme changes apply immediately, persist under `opendesign.theme`, and restore before React paints.
- [ ] System mode tracks Windows changes; explicit modes ignore them.
- [ ] Light workspace/conversation surfaces are white and chrome surfaces are a restrained near-white cool gray.
- [ ] Dark mode applies to every surface while keeping main content slightly lighter than chrome.
- [ ] Button, Escape, backdrop, focus trap, and focus return behaviors work.
- [ ] Settings does not alter navigation history, selected thread/plugin, runtime config, or backend state.
- [ ] Full tests and build pass.
- [ ] Source-to-implementation visual comparison is complete, or the precise external blocker is recorded.
- [ ] Architecture/testing docs describe only behavior actually verified.
- [ ] `graphify update .` completes and unrelated dirty graph artifacts remain unstaged.
