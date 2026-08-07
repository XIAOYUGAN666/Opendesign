import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ThemeProvider } from "@/app/providers/theme-provider";
import { useThemeStore } from "@/stores/theme-store";

type MatchMediaController = MediaQueryList & {
  emit: (matches: boolean) => void;
  listenerCount: () => number;
};

function installMatchMedia(initialMatches = false): MatchMediaController {
  let matches = initialMatches;
  const listeners = new Set<(event: MediaQueryListEvent) => void>();

  const controller = {
    media: "(prefers-color-scheme: dark)",
    get matches() {
      return matches;
    },
    onchange: null,
    addEventListener: (_type: string, listener: EventListenerOrEventListenerObject) => {
      listeners.add(listener as (event: MediaQueryListEvent) => void);
    },
    removeEventListener: (_type: string, listener: EventListenerOrEventListenerObject) => {
      listeners.delete(listener as (event: MediaQueryListEvent) => void);
    },
    addListener: vi.fn(),
    removeListener: vi.fn(),
    dispatchEvent: vi.fn(() => true),
    emit(nextMatches: boolean) {
      matches = nextMatches;
      for (const listener of listeners) {
        listener({ matches, media: this.media } as MediaQueryListEvent);
      }
    },
    listenerCount: () => listeners.size,
  } satisfies MatchMediaController;

  vi.stubGlobal("matchMedia", vi.fn(() => controller));
  return controller;
}

describe("ThemeProvider", () => {
  beforeEach(() => {
    useThemeStore.setState({ preference: "system" });
    document.documentElement.className = "";
    document.documentElement.style.colorScheme = "";
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each([
    ["light", "light"],
    ["dark", "dark"],
  ] as const)("applies the explicit %s preference", (preference, resolved) => {
    installMatchMedia(true);
    useThemeStore.setState({ preference });

    render(
      <ThemeProvider>
        <p>Theme content</p>
      </ThemeProvider>,
    );

    expect(screen.getByText("Theme content")).toBeInTheDocument();
    expect(document.documentElement).toHaveClass(resolved);
    expect(document.documentElement).not.toHaveClass(
      resolved === "dark" ? "light" : "dark",
    );
    expect(document.documentElement.style.colorScheme).toBe(resolved);
  });

  it("follows system preference and cleans up its listener", () => {
    const media = installMatchMedia(false);

    const view = render(
      <ThemeProvider>
        <p>System content</p>
      </ThemeProvider>,
    );

    expect(document.documentElement).toHaveClass("light");
    expect(media.listenerCount()).toBe(1);

    act(() => media.emit(true));

    expect(document.documentElement).toHaveClass("dark");
    expect(document.documentElement.style.colorScheme).toBe("dark");

    act(() => useThemeStore.getState().setPreference("light"));

    expect(media.listenerCount()).toBe(0);
    expect(document.documentElement).toHaveClass("light");

    view.unmount();
    expect(media.listenerCount()).toBe(0);
  });
});
