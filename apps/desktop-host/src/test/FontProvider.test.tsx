import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { FontProvider, useFonts } from "@/fonts/FontProvider";
import {
  CODE_FONT_STORAGE_KEY,
  UI_FONT_STORAGE_KEY,
} from "@/fonts/fontPreferences";

function Harness() {
  const { codeFont, setCodeFont, setUiFont, uiFont } = useFonts();

  return (
    <div>
      <output aria-label="ui font">{uiFont}</output>
      <output aria-label="code font">{codeFont}</output>
      <button type="button" onClick={() => setUiFont("dengxian")}>
        等线
      </button>
      <button type="button" onClick={() => setCodeFont("jetbrains-mono")}>
        JetBrains Mono
      </button>
    </div>
  );
}

describe("FontProvider", () => {
  beforeEach(() => {
    localStorage.clear();
    delete document.documentElement.dataset.uiFont;
    delete document.documentElement.dataset.codeFont;
  });

  afterEach(() => {
    localStorage.clear();
    delete document.documentElement.dataset.uiFont;
    delete document.documentElement.dataset.codeFont;
  });

  it("restores, applies, and persists independent values", async () => {
    localStorage.setItem(UI_FONT_STORAGE_KEY, "noto-sans-sc");
    localStorage.setItem(CODE_FONT_STORAGE_KEY, "consolas");
    const user = userEvent.setup();

    render(
      <FontProvider>
        <Harness />
      </FontProvider>,
    );

    expect(screen.getByLabelText("ui font")).toHaveTextContent("noto-sans-sc");
    expect(screen.getByLabelText("code font")).toHaveTextContent("consolas");
    expect(document.documentElement).toHaveAttribute(
      "data-ui-font",
      "noto-sans-sc",
    );
    expect(document.documentElement).toHaveAttribute(
      "data-code-font",
      "consolas",
    );

    await user.click(screen.getByRole("button", { name: "等线" }));
    await user.click(screen.getByRole("button", { name: "JetBrains Mono" }));

    expect(document.documentElement).toHaveAttribute(
      "data-ui-font",
      "dengxian",
    );
    expect(document.documentElement).toHaveAttribute(
      "data-code-font",
      "jetbrains-mono",
    );
    expect(localStorage.getItem(UI_FONT_STORAGE_KEY)).toBe("dengxian");
    expect(localStorage.getItem(CODE_FONT_STORAGE_KEY)).toBe("jetbrains-mono");
  });
});
