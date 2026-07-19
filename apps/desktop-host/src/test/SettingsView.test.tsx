import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { FontProvider } from "@/fonts/FontProvider";
import {
  CODE_FONT_STORAGE_KEY,
  UI_FONT_STORAGE_KEY,
} from "@/fonts/fontPreferences";
import { SettingsView } from "@/settings/SettingsView";
import { ThemeProvider } from "@/theme/ThemeProvider";
import { THEME_STORAGE_KEY } from "@/theme/theme";

function renderSettingsView() {
  return render(
    <ThemeProvider>
      <FontProvider>
        <SettingsView />
      </FontProvider>
    </ThemeProvider>,
  );
}

describe("SettingsView", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.uiFont;
    delete document.documentElement.dataset.codeFont;
  });

  afterEach(() => {
    localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.uiFont;
    delete document.documentElement.dataset.codeFont;
  });

  it("offers exactly the three approved theme choices", () => {
    renderSettingsView();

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
    renderSettingsView();

    await user.click(screen.getByRole("radio", { name: /深色/ }));

    expect(screen.getByRole("radio", { name: /深色/ })).toBeChecked();
    expect(localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(document.documentElement).toHaveClass("dark");
    expect(screen.getByRole("heading", { name: "外观" })).toBeInTheDocument();
  });

  it("offers four UI font and four code font choices", () => {
    renderSettingsView();

    const uiFont = screen.getByRole("combobox", { name: "UI 字体" });
    const codeFont = screen.getByRole("combobox", { name: "代码字体" });

    expect(uiFont).toHaveValue("system");
    expect(codeFont).toHaveValue("system");
    expect(uiFont.querySelectorAll("option")).toHaveLength(4);
    expect(codeFont.querySelectorAll("option")).toHaveLength(4);
    expect(uiFont).toHaveTextContent("跟随系统");
    expect(uiFont).toHaveTextContent("Noto Sans SC");
    expect(uiFont).toHaveTextContent("微软雅黑 UI");
    expect(uiFont).toHaveTextContent("等线");
    expect(codeFont).toHaveTextContent("Cascadia Mono");
    expect(codeFont).toHaveTextContent("Consolas");
    expect(codeFont).toHaveTextContent("JetBrains Mono");
  });

  it("applies and persists UI and code font selections independently", async () => {
    const user = userEvent.setup();
    renderSettingsView();

    await user.selectOptions(
      screen.getByRole("combobox", { name: "UI 字体" }),
      "noto-sans-sc",
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: "代码字体" }),
      "jetbrains-mono",
    );

    expect(localStorage.getItem(UI_FONT_STORAGE_KEY)).toBe("noto-sans-sc");
    expect(localStorage.getItem(CODE_FONT_STORAGE_KEY)).toBe("jetbrains-mono");
    expect(document.documentElement).toHaveAttribute(
      "data-ui-font",
      "noto-sans-sc",
    );
    expect(document.documentElement).toHaveAttribute(
      "data-code-font",
      "jetbrains-mono",
    );
  });
});
