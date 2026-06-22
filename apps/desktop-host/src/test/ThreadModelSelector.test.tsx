import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { modelRunConfig } from "../assistant/modelCatalog";
import { ThreadModelSelectorView } from "../assistant/ThreadModelSelector";

vi.mock("@/components/assistant-ui/model-selector", () => ({
  ModelSelector: ({
    models,
    onValueChange,
    className,
    size,
    value,
    variant,
  }: {
    className?: string;
    models: readonly { id: string; name: string }[];
    onValueChange: (value: string) => void;
    size?: string;
    value: string;
    variant?: string;
  }) => (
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
  ),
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
  it("defaults a new thread to Auto and configures the composer", async () => {
    const { api, setRunConfig, updateCustom } = createSelectorApi({
      status: "new",
    });

    render(
      <ThreadModelSelectorView
        api={api}
        threadCustom={undefined}
        threadId="new-thread"
        threadStatus="new"
      />,
    );

    expect(screen.getByLabelText("Model")).toHaveValue("dynamic");
    expect(screen.getByLabelText("Model")).toHaveAttribute("data-variant", "ghost");
    expect(screen.getByLabelText("Model")).toHaveAttribute("data-size", "sm");
    expect(screen.getByLabelText("Model")).toHaveAttribute(
      "data-class-name",
      expect.stringContaining("max-w-"),
    );
    await waitFor(() => {
      expect(setRunConfig).toHaveBeenCalledWith(modelRunConfig("dynamic"));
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
    const { api, setRunConfig, updateCustom } = createSelectorApi({
      custom: { color: "blue", last_model: "dynamic" },
    });

    render(
      <ThreadModelSelectorView
        api={api}
        threadCustom={{ color: "blue", last_model: "dynamic" }}
        threadId="thread-2"
        threadStatus="regular"
      />,
    );

    await user.selectOptions(
      screen.getByLabelText("Model"),
      "openai:gpt-5.4-mini-2026-03-17",
    );

    expect(setRunConfig).toHaveBeenLastCalledWith(
      modelRunConfig("openai:gpt-5.4-mini-2026-03-17"),
    );
    expect(updateCustom).toHaveBeenCalledWith({
      color: "blue",
      last_model: "openai:gpt-5.4-mini-2026-03-17",
    });
  });
});
