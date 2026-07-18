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
