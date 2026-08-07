import type { PropsWithChildren } from "react";
import { useEffect } from "react";

import { useThemeStore } from "@/stores/theme-store";
import type { ResolvedTheme } from "@/types/theme";

const SYSTEM_THEME_QUERY = "(prefers-color-scheme: dark)";

function applyTheme(theme: ResolvedTheme) {
  const root = document.documentElement;

  root.classList.toggle("light", theme === "light");
  root.classList.toggle("dark", theme === "dark");
  root.style.colorScheme = theme;
}

export function ThemeProvider({ children }: PropsWithChildren) {
  const preference = useThemeStore((state) => state.preference);

  useEffect(() => {
    const mediaQuery =
      typeof window.matchMedia === "function"
        ? window.matchMedia(SYSTEM_THEME_QUERY)
        : undefined;
    const resolveTheme = (systemIsDark: boolean): ResolvedTheme =>
      preference === "system"
        ? systemIsDark
          ? "dark"
          : "light"
        : preference;

    const applyResolvedTheme = (systemIsDark: boolean) => {
      applyTheme(resolveTheme(systemIsDark));
    };

    applyResolvedTheme(mediaQuery?.matches ?? false);

    if (preference !== "system" || !mediaQuery) {
      return;
    }

    const handleSystemThemeChange = (event: MediaQueryListEvent) => {
      applyResolvedTheme(event.matches);
    };

    mediaQuery.addEventListener("change", handleSystemThemeChange);

    return () => {
      mediaQuery.removeEventListener("change", handleSystemThemeChange);
    };
  }, [preference]);

  return children;
}
