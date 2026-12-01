import { createContext, useContext } from "react";
import { render, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  useExternalStoreRuntime,
  fromThreadMessageLike,
  groupPartByType,
} from "@assistant-ui/react";
import { MessagePartComponent } from "@assistant-ui/core/react";
import {
  ToolActivityGroup,
  ToolGroupDisclosureProvider,
} from "@/components/assistant-ui/elements/tool-ui/tool-group-presentation";
import { ToolFallbackRouter } from "@/components/assistant-ui/elements/tool-ui/tool-fallback-router";
import { ToolUIContextProvider } from "@/components/assistant-ui/elements/tool-ui/tool-ui-context";
import type { SourceActivityRecord } from "@/features/chat/generated/presentation-contract";
const source: SourceActivityRecord = {
  schemaVersion: 1,
  recordKind: "source",
  threadId: "t",
  logicalRunId: "r",
  transportRunId: "transport",
  branchCheckpointId: null,
  taskToolCallId: null,
  sourceMessageId: "m",
  classification: "commentary",
};
const Seal = createContext(false);
const groups = groupPartByType({ "tool-call": ["group-tool"] });
function Message() {
  const sealed = useContext(Seal);
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.GroupedParts groupBy={groups} indicator="never">
        {({ part }) =>
          part.type === "group-tool" ? (
            <ToolActivityGroup
              group={part}
              source={sealed ? source : undefined}
              renderPart={(index) => (
                <MessagePrimitive.PartByIndex
                  index={index}
                  components={{ tools: { Fallback: ToolFallbackRouter } }}
                />
              )}
            />
          ) : (
            <MessagePartComponent
              components={{ tools: { Fallback: ToolFallbackRouter } }}
            />
          )
        }
      </MessagePrimitive.GroupedParts>
    </MessagePrimitive.Root>
  );
}
function Scope({
  complete = false,
  sealed = false,
  live = true,
  pending = false,
  failed = false,
}: {
  complete?: boolean;
  sealed?: boolean;
  live?: boolean;
  pending?: boolean;
  failed?: boolean;
}) {
  const runtime = useExternalStoreRuntime({
    isRunning: live,
    messages: [
      fromThreadMessageLike(
        {
          id: "m",
          role: "assistant",
          content: [
            {
              type: "tool-call",
              toolName: "execute",
              toolCallId: "c",
              args: { command: "safe" },
              argsText: "{}",
              ...(complete ? { result: "done" } : {}),
              ...(failed
                ? { result: "命令退出，退出码 2", isError: true }
                : {}),
            },
            ...(failed
              ? [
                  {
                    type: "tool-call" as const,
                    toolName: "ls",
                    toolCallId: "other",
                    args: {},
                    argsText: "{}",
                    result: "ok",
                  },
                ]
              : []),
          ],
        },
        "m",
        complete ? { type: "complete", reason: "stop" } : { type: "running" },
      ),
    ],
    onNew: async () => {},
  });
  return (
    <Seal.Provider value={sealed}>
      <AssistantRuntimeProvider runtime={runtime}>
        <ToolUIContextProvider
          externallyOwnedApprovalIds={pending ? new Set(["c"]) : undefined}
        >
          <ToolGroupDisclosureProvider>
            <ThreadPrimitive.Messages components={{ Message }} />
          </ToolGroupDisclosureProvider>
        </ToolUIContextProvider>
      </AssistantRuntimeProvider>
    </Seal.Provider>
  );
}
it("reveals the reason inside only the failed call when a group settles", () => {
  const { container, rerender } = render(<Scope />);
  rerender(<Scope complete sealed live={false} failed />);
  const call = container.querySelector<HTMLElement>('[data-tool-call-id="c"]')!;
  const other = container.querySelector<HTMLElement>(
    '[data-tool-call-id="other"]',
  )!;
  expect(within(call).getByText(/命令退出，退出码 2/)).toBeVisible();
  expect(within(other).queryByText(/命令退出，退出码 2/)).toBeNull();
});
it("keeps an unsealed response open, closes a sealed terminal group, and respects a manual choice", async () => {
  const { rerender } = render(<Scope />);
  const group = () =>
    document.querySelector('[data-slot="tool-group-trigger"]')!;
  expect(group()).toHaveAttribute("aria-expanded", "true");
  expect(
    document.querySelector('[data-slot="tool-group-trigger-label"]'),
  ).toHaveClass("shimmer");
  expect(
    document.querySelector('[data-slot="tool-fallback-trigger-label"]'),
  ).toHaveClass("shimmer");
  await userEvent.setup().click(group());
  expect(group()).toHaveAttribute("aria-expanded", "false");
  expect(
    document.querySelector('[data-slot="tool-group-trigger-label"]'),
  ).toHaveClass("shimmer");
  rerender(<Scope complete />);
  // This unsealed group keeps the user's local collapsed choice.
  expect(group()).toHaveAttribute("aria-expanded", "false");
  rerender(<Scope complete sealed />);
  expect(group()).toHaveAttribute("aria-expanded", "false");
  await userEvent.setup().click(group());
  rerender(<Scope complete sealed live={false} />);
  expect(group()).toHaveAttribute("aria-expanded", "true");
  expect(
    document.querySelector('[data-slot="tool-group-trigger-label"]'),
  ).not.toHaveClass("shimmer");
});
it("keeps an externally owned pending approval expanded without pretending it is running", async () => {
  const { rerender } = render(<Scope pending sealed live={false} />);
  const group = () =>
    document.querySelector('[data-slot="tool-group-trigger"]')!;
  expect(group()).toHaveAttribute("aria-expanded", "true");
  expect(group()).toHaveTextContent("1 项待审批");
  expect(
    document.querySelector('[data-slot="tool-fallback-trigger-label"]'),
  ).not.toHaveClass("shimmer");
  await userEvent.setup().click(group());
  rerender(<Scope pending sealed live={false} />);
  expect(group()).toHaveAttribute("aria-expanded", "false");
});
it("waits for the full source response seal before automatically closing", () => {
  const { rerender } = render(<Scope complete />);
  expect(
    document.querySelector('[data-slot="tool-group-trigger"]'),
  ).toHaveAttribute("aria-expanded", "true");
  rerender(<Scope complete sealed />);
  expect(
    document.querySelector('[data-slot="tool-group-trigger"]'),
  ).toHaveAttribute("aria-expanded", "false");
});
it("retains the pre-seal manual expansion when the source record arrives", async () => {
  const { rerender } = render(<Scope complete />);
  const group = () =>
    document.querySelector('[data-slot="tool-group-trigger"]')!;
  await userEvent.setup().click(group());
  await userEvent.setup().click(group());
  rerender(<Scope complete sealed />);
  expect(group()).toHaveAttribute("aria-expanded", "true");
});
