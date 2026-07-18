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
    render(
      <ThemeProvider>
        <SettingsView />
      </ThemeProvider>,
    );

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
    render(
      <ThemeProvider>
        <SettingsView />
      </ThemeProvider>,
    );

    await user.click(screen.getByRole("radio", { name: /深色/ }));

    expect(screen.getByRole("radio", { name: /深色/ })).toBeChecked();
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement).toHaveClass("dark");
    expect(screen.getByRole("heading", { name: "外观" })).toBeInTheDocument();
  });
});
