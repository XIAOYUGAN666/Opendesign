import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ModelSelector } from "../features/chat/components/model-selector/ModelSelector";
import type { ModelCatalogResponse } from "../features/chat/components/model-selector/modelSelectorTypes";

const catalog: ModelCatalogResponse = {
  defaultSelection: { mode: "auto" },
  providers: [
    {
      id: "openai",
      displayName: "OpenAI",
      models: [
        {
          id: "openai:gpt-5.5",
          provider: "openai",
          model: "gpt-5.5",
          displayName: "GPT-5.5",
          tags: ["默认", "推理"],
          defaultFor: ["auto-complex"],
        },
      ],
    },
    {
      id: "deepseek",
      displayName: "DeepSeek",
      models: [
        {
          id: "deepseek:deepseek-v4-pro",
          provider: "deepseek",
          model: "deepseek-v4-pro",
          displayName: "DeepSeek V4 Pro",
          tags: ["推理", "编码"],
          defaultFor: ["auto-complex"],
        },
      ],
    },
  ],
};

afterEach(() => {
  cleanup();
});

function renderSelector(overrides = {}) {
  const onSelect = vi.fn();
  render(
    <ModelSelector
      catalog={catalog}
      disabled={false}
      isLoading={false}
      onSelect={onSelect}
      selection={{ mode: "auto" }}
      {...overrides}
    />,
  );
  return onSelect;
}

describe("ModelSelector", () => {
  it("opens a grouped searchable model dialog from the trigger", () => {
    renderSelector();

    fireEvent.click(screen.getByRole("button", { name: /模型选择/ }));

    const dialog = screen.getByRole("dialog", { name: "选择模型" });
    expect(within(dialog).getByRole("searchbox", { name: "搜索模型" })).toBeInTheDocument();
    expect(within(dialog).getByRole("group", { name: "OpenAI" })).toBeInTheDocument();
    expect(within(dialog).getByRole("group", { name: "DeepSeek" })).toBeInTheDocument();
    expect(within(dialog).getByRole("option", { name: /默认模型/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("filters and selects a manual model", () => {
    const onSelect = renderSelector();
    fireEvent.click(screen.getByRole("button", { name: /模型选择/ }));
    const dialog = screen.getByRole("dialog", { name: "选择模型" });

    fireEvent.change(within(dialog).getByRole("searchbox", { name: "搜索模型" }), {
      target: { value: "deepseek" },
    });

    expect(within(dialog).queryByText("GPT-5.5")).not.toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ }));
    expect(onSelect).toHaveBeenCalledWith({
      mode: "manual",
      model_id: "deepseek:deepseek-v4-pro",
    });
    expect(screen.queryByRole("dialog", { name: "选择模型" })).not.toBeInTheDocument();
  });

  it("shows and marks the current manual selection", () => {
    renderSelector({
      selection: { mode: "manual", model_id: "openai:gpt-5.5" },
    });

    const trigger = screen.getByRole("button", { name: /模型选择/ });
    expect(trigger).toHaveTextContent("GPT-5.5");

    fireEvent.click(trigger);

    expect(screen.getByRole("option", { name: /GPT-5.5/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(screen.getByRole("option", { name: /默认模型/ })).toHaveAttribute(
      "aria-selected",
      "false",
    );
  });

  it("shows loading and external disabled trigger states", () => {
    renderSelector({ isLoading: true });

    const loadingTrigger = screen.getByRole("button", { name: /模型选择：模型加载中/ });
    expect(loadingTrigger).toBeDisabled();
    expect(loadingTrigger).toHaveTextContent("模型加载中");

    cleanup();

    renderSelector({ disabled: true });

    expect(screen.getByRole("button", { name: /模型选择：默认模型/ })).toBeDisabled();
  });

  it("supports keyboard selection and escape close", () => {
    const onSelect = renderSelector();
    fireEvent.click(screen.getByRole("button", { name: /模型选择/ }));
    const dialog = screen.getByRole("dialog", { name: "选择模型" });

    fireEvent.keyDown(dialog, { key: "ArrowDown" });
    fireEvent.keyDown(dialog, { key: "ArrowDown" });
    fireEvent.keyDown(dialog, { key: "Enter" });

    expect(onSelect).toHaveBeenCalledWith({
      mode: "manual",
      model_id: "deepseek:deepseek-v4-pro",
    });
  });

  it("closes with Escape", () => {
    renderSelector();
    fireEvent.click(screen.getByRole("button", { name: /模型选择/ }));

    fireEvent.keyDown(screen.getByRole("dialog", { name: "选择模型" }), { key: "Escape" });

    expect(screen.queryByRole("dialog", { name: "选择模型" })).not.toBeInTheDocument();
  });

  it("uses modal dialog focus semantics", async () => {
    renderSelector();
    const trigger = screen.getByRole("button", { name: /模型选择/ });

    fireEvent.click(trigger);

    const dialog = screen.getByRole("dialog", { name: "选择模型" });
    const searchbox = within(dialog).getByRole("searchbox", { name: "搜索模型" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    await waitFor(() => expect(searchbox).toHaveFocus());

    const lastOption = within(dialog).getByRole("option", { name: /DeepSeek V4 Pro/ });
    lastOption.focus();
    fireEvent.keyDown(lastOption, { key: "Tab" });

    expect(searchbox).toHaveFocus();

    fireEvent.keyDown(dialog, { key: "Escape" });

    await waitFor(() => expect(trigger).toHaveFocus());
  });

  it("shows empty states and disables the trigger when no model is configured", () => {
    renderSelector({
      catalog: {
        defaultSelection: null,
        providers: [],
        emptyReason: "missing_provider_credentials",
      },
      statusLabel: "未配置模型",
    });

    const trigger = screen.getByRole("button", { name: /模型选择/ });
    expect(trigger).toBeDisabled();
    expect(trigger).toHaveTextContent("未配置模型");
  });

  it("shows a filtered empty state", () => {
    renderSelector();
    fireEvent.click(screen.getByRole("button", { name: /模型选择/ }));
    const dialog = screen.getByRole("dialog", { name: "选择模型" });

    fireEvent.change(within(dialog).getByRole("searchbox", { name: "搜索模型" }), {
      target: { value: "claude" },
    });

    expect(within(dialog).getByRole("status")).toHaveTextContent("没有匹配的模型");
  });
});
