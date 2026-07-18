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
