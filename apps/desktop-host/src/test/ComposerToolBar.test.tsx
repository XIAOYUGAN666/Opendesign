import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { WEB_SEARCH_FEATURE_FLAG, modelRunConfig } from "@/assistant/modelCatalog";
import { ComposerToolBarView } from "@/tools/ComposerToolBar";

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
      {
        custom: {
          model: "openai:gpt-5.4-mini-2026-03-17",
          reasoning_effort: "medium",
          feature_flags: [WEB_SEARCH_FEATURE_FLAG],
        },
      },
    );
    expect(updateCustom).toHaveBeenCalledWith({
      color: "blue",
      web_search_enabled: true,
    });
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
