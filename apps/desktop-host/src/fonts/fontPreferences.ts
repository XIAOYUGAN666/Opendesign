export const UI_FONT_STORAGE_KEY = "opendesign.uiFont";
export const CODE_FONT_STORAGE_KEY = "opendesign.codeFont";

export type UiFontPreference =
  | "system"
  | "noto-sans-sc"
  | "microsoft-yahei-ui"
  | "dengxian";
export type CodeFontPreference =
  | "system"
  | "cascadia-mono"
  | "consolas"
  | "jetbrains-mono";
export type FontPreferences = {
  uiFont: UiFontPreference;
  codeFont: CodeFontPreference;
};
export type FontStorage = Pick<Storage, "getItem" | "setItem">;

export const UI_FONT_OPTIONS: ReadonlyArray<{
  value: UiFontPreference;
  label: string;
}> = [
  { value: "system", label: "跟随系统" },
  { value: "noto-sans-sc", label: "Noto Sans SC" },
  { value: "microsoft-yahei-ui", label: "微软雅黑 UI" },
  { value: "dengxian", label: "等线" },
];

export const CODE_FONT_OPTIONS: ReadonlyArray<{
  value: CodeFontPreference;
  label: string;
}> = [
  { value: "system", label: "跟随系统" },
  { value: "cascadia-mono", label: "Cascadia Mono" },
  { value: "consolas", label: "Consolas" },
  { value: "jetbrains-mono", label: "JetBrains Mono" },
];

export function parseUiFontPreference(value: string | null): UiFontPreference {
  return UI_FONT_OPTIONS.some((option) => option.value === value)
    ? (value as UiFontPreference)
    : "system";
}

export function parseCodeFontPreference(
  value: string | null,
): CodeFontPreference {
  return CODE_FONT_OPTIONS.some((option) => option.value === value)
    ? (value as CodeFontPreference)
    : "system";
}

export function readStoredFontPreferences(
  storage: FontStorage | undefined = getBrowserStorage(),
): FontPreferences {
  try {
    return {
      uiFont: parseUiFontPreference(storage?.getItem(UI_FONT_STORAGE_KEY) ?? null),
      codeFont: parseCodeFontPreference(
        storage?.getItem(CODE_FONT_STORAGE_KEY) ?? null,
      ),
    };
  } catch {
    return { uiFont: "system", codeFont: "system" };
  }
}

export function writeStoredUiFont(
  value: UiFontPreference,
  storage: FontStorage | undefined = getBrowserStorage(),
): boolean {
  try {
    storage?.setItem(UI_FONT_STORAGE_KEY, value);
    return storage !== undefined;
  } catch {
    return false;
  }
}

export function writeStoredCodeFont(
  value: CodeFontPreference,
  storage: FontStorage | undefined = getBrowserStorage(),
): boolean {
  try {
    storage?.setItem(CODE_FONT_STORAGE_KEY, value);
    return storage !== undefined;
  } catch {
    return false;
  }
}

export function applyFontPreferences(
  preferences: FontPreferences,
  root: HTMLElement | undefined = getDocumentRoot(),
) {
  if (!root) return;
  root.dataset.uiFont = preferences.uiFont;
  root.dataset.codeFont = preferences.codeFont;
}

export function initializeFonts({
  storage = getBrowserStorage(),
  root = getDocumentRoot(),
}: {
  storage?: FontStorage;
  root?: HTMLElement;
} = {}): FontPreferences {
  const preferences = readStoredFontPreferences(storage);
  applyFontPreferences(preferences, root);
  return preferences;
}

function getBrowserStorage(): FontStorage | undefined {
  try {
    return typeof window === "undefined" ? undefined : window.localStorage;
  } catch {
    return undefined;
  }
}

function getDocumentRoot(): HTMLElement | undefined {
  return typeof document === "undefined" ? undefined : document.documentElement;
}
