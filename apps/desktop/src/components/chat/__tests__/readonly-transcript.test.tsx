import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  ReadonlyThreadProvider,
  useExternalStoreRuntime,
  fromThreadMessageLike,
  type ThreadMessage,
} from "@assistant-ui/react";
import { Thread } from "@/components/assistant-ui/elements/thread.aui";
jest.mock("@lobehub/icons", () => ({ ModelIcon: () => null }));
const messages = [
  fromThreadMessageLike(
    {
      id: "user",
      role: "user",
      content: [{ type: "text", text: "delegated prompt" }],
    },
    "user",
    { type: "complete", reason: "stop" },
  ),
  fromThreadMessageLike(
    {
      id: "ai",
      role: "assistant",
      content: [
        { type: "text", text: "public answer" },
        {
          type: "tool-call",
          toolCallId: "pending",
          toolName: "inspect",
          args: {},
          argsText: "{}",
          approval: {
            id: "approval",
            prompt: "Read-only approval prompt",
            options: [{ id: "yes", label: "Approve", kind: "allow-once" }],
          },
        },
      ],
    },
    "ai",
    { type: "requires-action", reason: "tool-calls" },
  ),
];
function Scope({
  viewportPreferences,
}: {
  viewportPreferences?: React.ComponentProps<
    typeof Thread
  >["viewportPreferences"];
} = {}) {
  const runtime = useExternalStoreRuntime<ThreadMessage>({
    messages: [],
    isRunning: false,
    onNew: async () => {},
    onAddToolResult: async () => {},
  });
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ReadonlyThreadProvider messages={messages}>
        <Thread
          readOnly
          autoFocus={false}
          viewportPreferences={viewportPreferences}
        />
      </ReadonlyThreadProvider>
    </AssistantRuntimeProvider>
  );
}
test("shared Thread readonly surface removes all write controls while keeping tools and messages", async () => {
  render(<Scope />);
  expect(screen.getByText("delegated prompt")).toBeVisible();
  expect(screen.getByText("public answer")).toBeVisible();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(
    screen.queryByRole("button", {
      name: /Send|发送|停止|Regenerate|重新生成|Edit|编辑|Approve|批准/u,
    }),
  ).not.toBeInTheDocument();
  await userEvent
    .setup()
    .click(screen.getByRole("button", { name: "1 tool call" }));
  const tool = screen.getByRole("button", { name: /inspect/ });
  if (tool.getAttribute("aria-expanded") === "false")
    await userEvent.setup().click(tool);
  expect(screen.getByText("Read-only approval prompt")).toBeVisible();
  expect(
    screen.queryByRole("button", { name: "Approve" }),
  ).not.toBeInTheDocument();
});

test("shared viewport restores reading position and reports subsequent scroll", () => {
  const oldHeight = Object.getOwnPropertyDescriptor(
    HTMLElement.prototype,
    "scrollHeight",
  );
  const oldClient = Object.getOwnPropertyDescriptor(
    HTMLElement.prototype,
    "clientHeight",
  );
  Object.defineProperty(HTMLElement.prototype, "scrollHeight", {
    configurable: true,
    get: () => 600,
  });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", {
    configurable: true,
    get: () => 100,
  });
  try {
    const onScrollTop = jest.fn();
    render(<Scope viewportPreferences={{ scrollTop: 120, onScrollTop }} />);
    const viewport = document.querySelector<HTMLDivElement>(
      '[data-slot="aui_thread-viewport"]',
    )!;
    expect(viewport.scrollTop).toBe(120);
    fireEvent.scroll(viewport, { target: { scrollTop: 40 } });
    expect(onScrollTop).toHaveBeenLastCalledWith(40);
  } finally {
    if (oldHeight)
      Object.defineProperty(HTMLElement.prototype, "scrollHeight", oldHeight);
    else
      delete (HTMLElement.prototype as unknown as Record<string, unknown>)
        .scrollHeight;
    if (oldClient)
      Object.defineProperty(HTMLElement.prototype, "clientHeight", oldClient);
    else
      delete (HTMLElement.prototype as unknown as Record<string, unknown>)
        .clientHeight;
  }
});
