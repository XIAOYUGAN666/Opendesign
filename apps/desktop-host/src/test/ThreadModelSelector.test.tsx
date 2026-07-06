import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { modelRunConfig } from "../assistant/modelCatalog";
import { ThreadModelSelectorView } from "../assistant/ThreadModelSelector";

vi.mock("@/components/assistant-ui/model-selector", () => ({
  ModelSelector: ({
    effort,
    models,
    onEffortChange,
    onValueChange,
    className,
    size,
    value,
    variant,
  }: {
    className?: string;
    effort?: string;
    models: readonly { id: string; name: string }[];
    onEffortChange?: (effort: string) => void;
    onValueChange: (value: string) => void;
    size?: string;
    value: string;
    variant?: string;
  }) => (
    <>
      <select
        aria-label="Model"
        data-class-name={className}
        data-size={size ?? "default"}
        data-variant={variant ?? "outline"}
        onChange={(event) => onValueChange(event.currentTarget.value)}
        value={value}
      >
        {models.map((model) => (
          <option key={model.id} value={model.id}>
            {model.name}
          </option>
        ))}
      </select>
      <select
        aria-label="Reasoning effort"
        onChange={(event) => onEffortChange?.(event.currentTarget.value)}
        value={effort}
      >
        <option value="none">None</option>
        <option value="low">Low</option>
        <option value="medium">Medium</option>
        <option value="high">High</option>
        <option value="xhigh">XHigh</option>
        <option value="max">Max</option>
      </select>
    </>
  ),
  resolveModelEffort: (
    models: readonly { id: string; efforts?: readonly { id: string }[] }[],
    modelId: string,
    effort: string,
  ) => {
    const model = models.find((item) => item.id === modelId);
    return model?.efforts?.some((option) => option.id === effort) ? effort : undefined;
  },
}));

function createSelectorApi({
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

describe("ThreadModelSelector", () => {
  it("preselects the initial model for a new thread and configures the composer", async () => {
    const { api, setRunConfig, updateCustom } = createSelectorApi({
      status: "new",
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash")}
        threadCustom={undefined}
        threadId="new-thread"
        threadStatus="new"
      />,
    );

    expect(screen.getByLabelText("Model")).toHaveValue("deepseek:deepseek-v4-flash");
    expect(screen.getByLabelText("Reasoning effort")).toHaveValue("medium");
    expect(screen.getByLabelText("Model")).toHaveAttribute("data-variant", "ghost");
    expect(screen.getByLabelText("Model")).toHaveAttribute("data-size", "sm");
    expect(screen.getByLabelText("Model")).toHaveAttribute(
      "data-class-name",
      expect.stringContaining("max-w-"),
    );
    await waitFor(() => {
      expect(setRunConfig).toHaveBeenCalledWith(
        modelRunConfig("deepseek:deepseek-v4-flash"),
      );
    });
    expect(updateCustom).not.toHaveBeenCalled();
  });

  it("restores a persisted model for history threads", async () => {
    const { api, setRunConfig, updateCustom } = createSelectorApi({
      custom: { last_model: "deepseek:deepseek-v4-pro" },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-pro")}
        threadCustom={{ last_model: "deepseek:deepseek-v4-pro" }}
        threadId="thread-1"
        threadStatus="regular"
      />,
    );

    expect(screen.getByLabelText("Model")).toHaveValue("deepseek:deepseek-v4-pro");
    await waitFor(() => {
      expect(setRunConfig).toHaveBeenCalledWith(
        modelRunConfig("deepseek:deepseek-v4-pro"),
      );
    });
    expect(updateCustom).not.toHaveBeenCalled();
  });

  it("saves model changes without replacing other thread metadata", async () => {
    const user = userEvent.setup();
    const oldModelId = ["dyna", "mic"].join("");
    const { api, setRunConfig, updateCustom } = createSelectorApi({
      custom: { color: "blue", last_model: oldModelId },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash")}
        threadCustom={{ color: "blue", last_model: oldModelId }}
        threadId="thread-2"
        threadStatus="regular"
      />,
    );

    await user.selectOptions(
      screen.getByLabelText("Model"),
      "openai:gpt-5.4-2026-03-05",
    );

    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("openai:gpt-5.4-2026-03-05", "medium"),
    );
    expect(updateCustom).toHaveBeenCalledWith({
      color: "blue",
      last_model: "openai:gpt-5.4-2026-03-05",
    });
  });

  it("keeps a local model selection when run config updates before thread custom catches up", async () => {
    const user = userEvent.setup();
    const { api } = createSelectorApi({
      status: "new",
    });

    const { rerender } = render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-flash")}
        threadCustom={undefined}
        threadId="new-thread"
        threadStatus="new"
      />,
    );

    await user.selectOptions(
      screen.getByLabelText("Model"),
      "openai:gpt-5.4-2026-03-05",
    );

    rerender(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("openai:gpt-5.4-2026-03-05", "medium")}
        threadCustom={undefined}
        threadId="new-thread"
        threadStatus="new"
      />,
    );

    await waitFor(() => {
      expect(screen.getByLabelText("Model")).toHaveValue(
        "openai:gpt-5.4-2026-03-05",
      );
    });
  });

  it("updates run config when reasoning effort changes", async () => {
    const user = userEvent.setup();
    const { api, setRunConfig } = createSelectorApi({
      custom: { last_model: "openai:gpt-5.4-mini-2026-03-17" },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("openai:gpt-5.4-mini-2026-03-17")}
        threadCustom={{ last_model: "openai:gpt-5.4-mini-2026-03-17" }}
        threadId="thread-3"
        threadStatus="regular"
      />,
    );

    await user.selectOptions(screen.getByLabelText("Reasoning effort"), "high");

    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("openai:gpt-5.4-mini-2026-03-17", "high"),
    );
  });

  it("passes supported DeepSeek reasoning effort changes", async () => {
    const user = userEvent.setup();
    const { api, setRunConfig } = createSelectorApi({
      custom: { last_model: "deepseek:deepseek-v4-pro" },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig("deepseek:deepseek-v4-pro")}
        threadCustom={{ last_model: "deepseek:deepseek-v4-pro" }}
        threadId="thread-4"
        threadStatus="regular"
      />,
    );

    await user.selectOptions(screen.getByLabelText("Reasoning effort"), "max");

    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("deepseek:deepseek-v4-pro", "max"),
    );
  });

  it("preserves enabled web search when model changes", async () => {
    const user = userEvent.setup();
    const oldModelId = ["dyna", "mic"].join("");
    const { api, setRunConfig } = createSelectorApi({
      custom: { color: "blue", last_model: oldModelId, web_search_enabled: true },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        currentRunConfig={modelRunConfig(
          "deepseek:deepseek-v4-flash",
          undefined,
          true,
        )}
        threadCustom={{
          color: "blue",
          last_model: oldModelId,
          web_search_enabled: true,
        }}
        threadId="thread-5"
        threadStatus="regular"
      />,
    );

    await user.selectOptions(
      screen.getByLabelText("Model"),
      "openai:gpt-5.4-2026-03-05",
    );

    expect(setRunConfig).toHaveBeenLastCalledWith(
      {
        custom: {
          model: "openai:gpt-5.4-2026-03-05",
          reasoning_effort: "medium",
          feature_flags: ["web_search"],
        },
      },
    );
  });
});
