import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import { App } from "@/app/app";

describe("App", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_LANGGRAPH_API_URL", "http://127.0.0.1:2024");
    vi.stubEnv("VITE_LANGGRAPH_ASSISTANT_ID", "agent");
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  test("renders the workbench route inside the application shell", () => {
    render(<App />);

    expect(screen.getByRole("main", { name: "工作台" })).toBeInTheDocument();
  });

  test("renders an accessible remediation when configuration is invalid", () => {
    vi.stubEnv("VITE_LANGGRAPH_API_URL", "");

    render(<App />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "VITE_LANGGRAPH_API_URL",
    );
  });
});
