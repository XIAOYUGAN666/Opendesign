import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, test } from "vitest";

import { ModelSelector } from "@/components/assistant-ui/model-selector";
import { renderWithRuntime } from "@/testing/render-with-runtime";

describe("ModelSelector", () => {
  test("renders default selected model DeepSeek Flash in trigger", () => {
    renderWithRuntime(<ModelSelector />);

    const combobox = screen.getByRole("combobox");
    expect(combobox).toBeInTheDocument();
    expect(combobox).toHaveTextContent("DeepSeek Flash");
  });

  test("opens menu on click and displays 4 models", async () => {
    const user = userEvent.setup();

    renderWithRuntime(<ModelSelector />);

    await user.click(screen.getByRole("combobox"));

    expect(screen.getByText("DeepSeek Pro")).toBeInTheDocument();
    expect(screen.getByText("GPT-5.6 Luna")).toBeInTheDocument();
    expect(screen.getByText("GPT-5.4 Nano")).toBeInTheDocument();
  });

  test("displays思考强度 toggles including Max for DeepSeek and High selected by default", async () => {
    const user = userEvent.setup();

    renderWithRuntime(<ModelSelector />);

    await user.click(screen.getByRole("combobox"));

    expect(screen.getByText("思考强度")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Max" })).toBeInTheDocument();
    const highRadio = screen.getByRole("radio", { name: "High" });
    expect(highRadio).toBeInTheDocument();
    expect(highRadio).toHaveAttribute("aria-checked", "true");
  });

  test("allows switching model and thinking effort across DeepSeek and OpenAI specs", async () => {
    const user = userEvent.setup();

    renderWithRuntime(<ModelSelector />);

    await user.click(screen.getByRole("combobox"));

    const maxRadio = screen.getByRole("radio", { name: "Max" });
    await user.click(maxRadio);

    expect(screen.getByRole("radio", { name: "Max" })).toHaveAttribute("aria-checked", "true");

    await user.click(screen.getByText("GPT-5.6 Luna"));
    expect(screen.getByRole("combobox")).toHaveTextContent("GPT-5.6 Luna");
  });
});
