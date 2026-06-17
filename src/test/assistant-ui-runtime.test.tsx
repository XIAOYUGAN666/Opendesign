import type { ReactNode } from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: vi.fn((options: Record<string, unknown>) => ({
    __runtimeBrand: "langchain",
    options,
  })),
}));

vi.mock("@assistant-ui/react", () => ({
  AssistantRuntimeProvider: ({
    children,
    runtime,
  }: {
    children: ReactNode;
    runtime: unknown;
  }) => <section data-runtime={JSON.stringify(runtime)}>{children}</section>,
}));

import { OpenDesignRuntimeProvider } from "../features/chat/runtime/OpenDesignRuntimeProvider";
import { buildSubmitOptions } from "../features/chat/runtime/run-context";
import { useStreamRuntime } from "@assistant-ui/react-langchain";

describe("OpenDesignRuntimeProvider", () => {
  it("creates the assistant-ui LangChain runtime with the local LangGraph server options", () => {
    render(
      <OpenDesignRuntimeProvider threadId="thread-a" onThreadId={() => undefined}>
        <span>runtime child</span>
      </OpenDesignRuntimeProvider>,
    );

    expect(screen.getByText("runtime child")).toBeInTheDocument();
    const runtimeJson = screen
      .getByText("runtime child")
      .closest("section")
        ?.getAttribute("data-runtime");
    expect(runtimeJson).toContain("thread-a");
    expect(runtimeJson).toContain("agent");
    expect(runtimeJson).toContain("messages");
    const options = vi.mocked(useStreamRuntime).mock.calls[0]?.[0] as {
      adapters?: { attachments?: { accept?: string } };
    };
    expect(options.adapters?.attachments?.accept).toContain("image/png");
  });

  it("builds default submit options for queued LangGraph runs", () => {
    expect(buildSubmitOptions({ model: "deepseek:test" })).toEqual({
      multitaskStrategy: "enqueue",
      context: expect.objectContaining({
        model: "deepseek:test",
        user_id: "local-user",
        enabled_mcp_servers: [],
      }),
    });
  });
});
