import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ComposerActionRow } from "@/components/assistant-ui/thread";

describe("ComposerActionRow", () => {
  it("keeps attachment and RFEM before model and send while allowing narrow layouts to wrap", () => {
    render(
      <ComposerActionRow
        start={
          <>
            <button>附件</button>
            <button>RFEM</button>
          </>
        }
        end={
          <>
            <button>模型</button>
            <button>发送</button>
          </>
        }
      />,
    );

    const row = document.querySelector('[data-slot="aui_composer-action-row"]');

    expect(row).toBeInTheDocument();
    if (!row) throw new Error("Composer action row was not rendered");
    expect(row).toHaveClass("flex-wrap");
    const labels = within(row)
      .getAllByRole("button")
      .map((button) => button.textContent);

    expect(labels).toEqual(["附件", "RFEM", "模型", "发送"]);
    expect(
      screen
        .getByText("RFEM")
        .closest('[data-slot="aui_composer-action-start"]'),
    ).toBeInTheDocument();
    expect(
      screen
        .getByText("模型")
        .closest('[data-slot="aui_composer-action-end"]'),
    ).toHaveClass("max-w-full");
  });
});
