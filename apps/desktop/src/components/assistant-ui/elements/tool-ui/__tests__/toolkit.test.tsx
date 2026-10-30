import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AuiConfig,
  Tools,
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  ReadonlyThreadProvider,
  useExternalStoreRuntime,
  fromThreadMessageLike,
} from "@assistant-ui/react";
import { ThreadReadOnlyContext } from "@/components/assistant-ui/elements/thread-readonly";
import { ToolUIContextProvider } from "@/components/assistant-ui/elements/tool-ui/tool-ui-context";
import { createToolUIToolkit } from "@/components/assistant-ui/elements/tool-ui/toolkit";
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
const Owner = () => <div>original owner</div>;
const config = AuiConfig({
  tools: Tools({
    toolkit: createToolUIToolkit({ TaskToolUI: Owner, TodoToolUI: Owner }),
  }),
});
function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts
        components={{ tools: { Fallback: ToolFallbackRouter } }}
      />
    </MessagePrimitive.Root>
  );
}
function Scope({
  child = false,
  pending = false,
}: {
  child?: boolean;
  pending?: boolean;
}) {
  const messages = [
    fromThreadMessageLike(
      {
        id: "m",
        role: "assistant",
        content: [
          {
            type: "tool-call",
            toolName: "execute",
            toolCallId: "c",
            args: { command: "synthetic check" },
            argsText: '{"command":"synthetic check"}',
            result: pending ? undefined : "actual output",
          },
        ],
      },
      "m",
      pending ? { type: "running" } : { type: "complete", reason: "stop" },
    ),
  ];
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: false,
    onNew: async () => {},
  });
  const view = (
    <ToolUIContextProvider
      externallyOwnedApprovalIds={pending ? new Set(["c"]) : undefined}
    >
      <ThreadPrimitive.Messages components={{ Message }} />
    </ToolUIContextProvider>
  );
  return (
    <AssistantRuntimeProvider runtime={runtime} config={config}>
      {child ? (
        <ThreadReadOnlyContext.Provider value={true}>
          <ReadonlyThreadProvider messages={messages}>
            {view}
          </ReadonlyThreadProvider>
        </ThreadReadOnlyContext.Provider>
      ) : (
        view
      )}
    </AssistantRuntimeProvider>
  );
}
it("resolves a backend renderer through the existing official provider without executing a tool", async () => {
  render(<Scope />);
  await userEvent.setup().click(screen.getByRole("button", { name: /已运行/ }));
  expect(screen.getByText("actual output")).toBeVisible();
  expect(screen.getByText("状态未确认")).toBeVisible();
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).toBeInTheDocument();
});
it("shows the original pending approval without simulating command execution", async () => {
  render(<Scope pending />);
  await userEvent
    .setup()
    .click(screen.getByRole("button", { name: /运行.*等待审批/ }));
  expect(screen.getByText("等待批准后执行")).toBeVisible();
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).not.toBeInTheDocument();
});
it("inherits the toolkit inside the existing read-only child scope", async () => {
  render(<Scope child />);
  await userEvent.setup().click(screen.getByRole("button", { name: /已运行/ }));
  expect(
    document.querySelector('[data-slot="terminal-block"]'),
  ).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: /允许|拒绝/ }),
  ).not.toBeInTheDocument();
});
