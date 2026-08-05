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
      <button type="button" onClick={() => theme.setMode("system")}>
        system
      </button>
      <button type="button" onClick={() => theme.setMode("light")}>
        light
      </button>
      <button type="button" onClick={() => theme.setMode("dark")}>
        dark
      </button>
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

    render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );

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

    render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );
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

    const view = render(
      <ThemeProvider>
        <Harness />
      </ThemeProvider>,
    );
    view.unmount();

    expect(media.removeEventListener).toHaveBeenCalledWith(
      "change",
      expect.any(Function),
    );
  });
});
