import { beforeEach, describe, expect, it } from "vitest";

import { useThemeStore } from "@/stores/theme-store";

describe("useThemeStore", () => {
  beforeEach(() => {
    useThemeStore.setState({ preference: "system" });
  });

  it("starts with the system preference", () => {
    expect(useThemeStore.getState().preference).toBe("system");
  });

  it("updates only the application theme preference", () => {
    useThemeStore.getState().setPreference("dark");

    expect(useThemeStore.getState().preference).toBe("dark");
    expect(Object.keys(useThemeStore.getState())).toEqual([
      "preference",
      "setPreference",
    ]);
  });
});
