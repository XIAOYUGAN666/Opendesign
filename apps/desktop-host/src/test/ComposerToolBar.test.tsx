import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { modelRunConfig } from "@/assistant/modelCatalog";
import { ComposerToolBarView } from "@/tools/ComposerToolBar";

vi.mock("@/assistant/approval/ApprovalModeSelector", () => ({
  ApprovalModeSelector: () => <button aria-label="审批模式：Auto" type="button" />,
}));

function createToolBarApi({
  custom,
  status = "regular",
}: {
  custom?: Record<string, unknown>;
  status?: "new" | "regular";
}) {
  const setRunConfig = vi.fn();
  const updateCustom = vi.fn(async () => undefined);
  const getState = vi.fn(() => ({ custom, status }));
  const api = {
    thread: () => ({
      composer: () => ({ setRunConfig }),
    }),
    threads: () => ({
      item: () => ({ getState, updateCustom }),
    }),
  };

  return { api, getState, setRunConfig, updateCustom };
}

describe("ComposerToolBar", () => {
  it("renders a search toggle that is off by default", () => {
    const { api } = createToolBarApi({});

    render(
      <ComposerToolBarView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash")}
        threadCustom={undefined}
        threadId="thread-1"
        threadStatus="regular"
      />,
    );

    const button = screen.getByRole("button", { name: "搜索" });
    expect(button).toHaveAttribute("aria-pressed", "false");
    expect(
      screen
        .getAllByRole("button")
        .map((item) => item.getAttribute("aria-label")),
    ).toEqual(["审批模式：Auto", "搜索"]);
  });

  it("enables web search while preserving model and reasoning run config", async () => {
    const user = userEvent.setup();
    const { api, setRunConfig, updateCustom } = createToolBarApi({
      custom: { color: "blue" },
    });

    render(
      <ComposerToolBarView
        api={api}
        currentRunConfig={modelRunConfig(
          "openai:gpt-5.4-mini-2026-03-17",
          "medium",
        )}
        threadCustom={{ color: "blue" }}
        threadId="thread-2"
        threadStatus="regular"
      />,
    );

    const button = screen.getByRole("button", { name: "搜索" });
    await user.click(button);

    expect(button).toHaveAttribute("aria-pressed", "true");
    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "medium", true),
    );
    expect(updateCustom).toHaveBeenCalledWith({
      color: "blue",
      web_search_enabled: true,
    });
  });

  it("preserves approval mode when search changes", async () => {
    const user = userEvent.setup();
    const { api, setRunConfig } = createToolBarApi({});

    render(
      <ComposerToolBarView
        api={api}
        currentRunConfig={modelRunConfig(
          "deepseek:deepseek-v4-flash",
          undefined,
          false,
          "auto",
        )}
        threadCustom={undefined}
        threadId="thread-approval-mode"
        threadStatus="regular"
      />,
    );

    await user.click(screen.getByRole("button", { name: "搜索" }));

    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("deepseek:deepseek-v4-flash", undefined, true, "auto"),
    );
  });

  it("locks Search while an approval interrupt is pending", () => {
    const { api } = createToolBarApi({});

    render(
      <ComposerToolBarView
        api={api}
        controlsLocked
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash")}
        threadCustom={undefined}
        threadId="pending-approval-thread"
        threadStatus="regular"
      />,
    );

    expect(screen.getByRole("button", { name: "搜索" })).toBeDisabled();
  });

  it("turns web search off without persisting new threads", async () => {
    const user = userEvent.setup();
    const { api, setRunConfig, updateCustom } = createToolBarApi({
      status: "new",
    });

    render(
      <ComposerToolBarView
        api={api}
        currentRunConfig={modelRunConfig(
          "deepseek:deepseek-v4-flash",
          undefined,
          true,
        )}
        threadCustom={{ web_search_enabled: true }}
        threadId="new-thread"
        threadStatus="new"
      />,
    );

    const button = screen.getByRole("button", { name: "关闭搜索" });
    await user.click(button);

    expect(button).toHaveAttribute("aria-pressed", "false");
    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("deepseek:deepseek-v4-flash"),
    );
    expect(updateCustom).not.toHaveBeenCalled();
  });
});
