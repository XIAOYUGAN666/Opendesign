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
    expect(parseUiFontPreference("microsoft-yahei-ui")).toBe(
      "microsoft-yahei-ui",
    );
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
      getItem: vi.fn(() => {
        throw new Error("blocked");
      }),
      setItem: vi.fn(() => {
        throw new Error("blocked");
      }),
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
    expect(document.documentElement).toHaveAttribute(
      "data-ui-font",
      "microsoft-yahei-ui",
    );
    expect(document.documentElement).toHaveAttribute(
      "data-code-font",
      "cascadia-mono",
    );

    localStorage.setItem(UI_FONT_STORAGE_KEY, "noto-sans-sc");
    localStorage.setItem(CODE_FONT_STORAGE_KEY, "jetbrains-mono");

    expect(
      initializeFonts({ storage: localStorage, root: document.documentElement }),
    ).toEqual({
      uiFont: "noto-sans-sc",
      codeFont: "jetbrains-mono",
    });
  });
});
