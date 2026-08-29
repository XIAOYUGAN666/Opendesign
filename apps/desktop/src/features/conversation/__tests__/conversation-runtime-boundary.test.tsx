import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { type PropsWithChildren, useState } from "react";
import { beforeEach, describe, expect, test, vi } from "vitest";

type RuntimeOptions = {
  readonly [key: string]: unknown;
  readonly unstable_threadListAdapter?: unknown;
};

const runtimeMocks = vi.hoisted(() => ({
  useStreamRuntime: vi.fn<(options: RuntimeOptions) => { runtimeId: string }>(
    () => ({ runtimeId: "runtime" }),
  ),
}));

vi.mock("@assistant-ui/react-langchain", () => ({
  useStreamRuntime: runtimeMocks.useStreamRuntime,
}));

vi.mock("@assistant-ui/react", async (importOriginal) => {
  const original = await importOriginal<typeof import("@assistant-ui/react")>();

  return {
    ...original,
    AssistantRuntimeProvider: ({ children }: PropsWithChildren) => (
      <section data-testid="assistant-runtime-provider">{children}</section>
    ),
  };
});

import {
  ConversationRuntimeBoundary,
  type ConversationRuntimeConfig,
} from "@/features/conversation/runtime/conversation-runtime-boundary";
import { useConversationAvailability } from "@/features/conversation/runtime/conversation-availability";

const firstConfig: ConversationRuntimeConfig = {
  apiUrl: "http://127.0.0.1:2024",
  assistantId: "agent",
};

function AvailabilityProbe() {
  const availability = useConversationAvailability();
  return <output data-testid="availability">{availability.status}</output>;
}

function StatefulMessages() {
  const [count, setCount] = useState(1);
  return (
    <button type="button" onClick={() => setCount((value) => value + 1)}>
      消息 {count}
    </button>
  );
}

beforeEach(() => {
  runtimeMocks.useStreamRuntime.mockClear();
});

describe("ConversationRuntimeBoundary", () => {
  test("renders an unavailable capability without mounting a runtime", () => {
    render(
      <ConversationRuntimeBoundary availability={{ status: "unavailable" }}>
        <AvailabilityProbe />
        <span>应用外壳</span>
      </ConversationRuntimeBoundary>,
    );

    expect(screen.getByText("应用外壳")).toBeInTheDocument();
    expect(screen.getByTestId("availability")).toHaveTextContent("unavailable");
    expect(
      screen.queryByTestId("assistant-runtime-provider"),
    ).not.toBeInTheDocument();
    expect(runtimeMocks.useStreamRuntime).not.toHaveBeenCalled();
  });

  test("passes only the accepted LangChain React Runtime options", () => {
    render(
      <ConversationRuntimeBoundary
        runtimeConfig={firstConfig}
        availability={{ status: "ready" }}
      >
        <span>对话</span>
      </ConversationRuntimeBoundary>,
    );

    expect(runtimeMocks.useStreamRuntime).toHaveBeenCalledTimes(1);
    const options = runtimeMocks.useStreamRuntime.mock.calls[0]?.[0];
    expect(Object.keys(options ?? {}).sort()).toEqual([
      "apiUrl",
      "assistantId",
      "unstable_allowCancellation",
      "unstable_threadListAdapter",
    ]);
    expect(options).toMatchObject({
      apiUrl: "http://127.0.0.1:2024",
      assistantId: "agent",
      unstable_allowCancellation: true,
      unstable_threadListAdapter: expect.any(Object),
    });
    expect(options).not.toHaveProperty("cloud");
    expect(options).not.toHaveProperty("adapters");
    expect(options).not.toHaveProperty("stream");
    expect(options).not.toHaveProperty("create");
    expect(options).not.toHaveProperty("load");
    expect(options).not.toHaveProperty("messagesKey");
  });

  test("keeps the same runtime and rendered messages while availability degrades", async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <ConversationRuntimeBoundary
        runtimeConfig={firstConfig}
        availability={{ status: "ready" }}
      >
        <AvailabilityProbe />
        <StatefulMessages />
      </ConversationRuntimeBoundary>,
    );
    const initialProvider = screen.getByTestId("assistant-runtime-provider");
    const initialAdapter =
      runtimeMocks.useStreamRuntime.mock.calls[0]?.[0]
        ?.unstable_threadListAdapter;
    await user.click(screen.getByRole("button", { name: "消息 1" }));

    rerender(
      <ConversationRuntimeBoundary
        runtimeConfig={firstConfig}
        availability={{ status: "degraded", retry: vi.fn() }}
      >
        <AvailabilityProbe />
        <StatefulMessages />
      </ConversationRuntimeBoundary>,
    );

    expect(screen.getByTestId("availability")).toHaveTextContent("degraded");
    expect(screen.getByRole("button", { name: "消息 2" })).toBeInTheDocument();
    expect(screen.getByTestId("assistant-runtime-provider")).toBe(
      initialProvider,
    );
    expect(
      runtimeMocks.useStreamRuntime.mock.calls.at(-1)?.[0]
        ?.unstable_threadListAdapter,
    ).toBe(initialAdapter);
  });

  test("places sidebar and workbench under one provider instance", () => {
    render(
      <ConversationRuntimeBoundary
        runtimeConfig={firstConfig}
        availability={{ status: "ready" }}
      >
        <nav>线程侧边栏</nav>
        <main>工作台</main>
      </ConversationRuntimeBoundary>,
    );

    const provider = screen.getByTestId("assistant-runtime-provider");
    expect(provider).toContainElement(screen.getByRole("navigation"));
    expect(provider).toContainElement(screen.getByRole("main"));
    expect(screen.getAllByTestId("assistant-runtime-provider")).toHaveLength(1);
  });

  test("remounts once for a changed connection but not unrelated rerenders", async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <ConversationRuntimeBoundary
        runtimeConfig={firstConfig}
        availability={{ status: "ready" }}
      >
        <StatefulMessages />
      </ConversationRuntimeBoundary>,
    );
    await user.click(screen.getByRole("button", { name: "消息 1" }));
    const firstAdapter =
      runtimeMocks.useStreamRuntime.mock.calls[0]?.[0]
        ?.unstable_threadListAdapter;

    rerender(
      <ConversationRuntimeBoundary
        runtimeConfig={{ ...firstConfig }}
        availability={{ status: "ready" }}
      >
        <StatefulMessages />
      </ConversationRuntimeBoundary>,
    );
    expect(screen.getByRole("button", { name: "消息 2" })).toBeInTheDocument();
    expect(
      runtimeMocks.useStreamRuntime.mock.calls.at(-1)?.[0]
        ?.unstable_threadListAdapter,
    ).toBe(firstAdapter);

    rerender(
      <ConversationRuntimeBoundary
        runtimeConfig={{
          apiUrl: "http://127.0.0.1:3030",
          assistantId: "agent-v2",
        }}
        availability={{ status: "ready" }}
      >
        <StatefulMessages />
      </ConversationRuntimeBoundary>,
    );
    expect(screen.getByRole("button", { name: "消息 1" })).toBeInTheDocument();
    expect(
      runtimeMocks.useStreamRuntime.mock.calls.at(-1)?.[0]
        ?.unstable_threadListAdapter,
    ).not.toBe(firstAdapter);
  });
});
