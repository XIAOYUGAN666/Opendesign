import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeProvider } from "./RuntimeProvider";

const mocks = vi.hoisted(() => ({
  useStreamRuntime: vi.fn((_options: unknown) => ({ runtime: "langchain" })),
}));

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({ children, runtime }: { children: ReactNode; runtime: unknown }) => (
    <div data-runtime={runtime ? "present" : "missing"}>{children}</div>
  ),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: (args: unknown) => mocks.useStreamRuntime(args),
}));

describe("RuntimeProvider", () => {
  it("uses assistant-ui LangChain runtime", () => {
    render(
      <RuntimeProvider>
        <span>child</span>
      </RuntimeProvider>,
    );

    expect(mocks.useStreamRuntime).toHaveBeenCalledWith({
      apiUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
    });
  });
});
