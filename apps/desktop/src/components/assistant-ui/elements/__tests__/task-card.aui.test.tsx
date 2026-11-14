import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  fromThreadMessageLike,
  useExternalStoreRuntime,
  type ThreadMessage,
  type ThreadMessageLike,
} from "@assistant-ui/react";
import { TaskCard, type TaskPart } from "../task-card.aui";

const complete = { type: "complete", reason: "stop" } as const;

const artifact = {
  kind: "media-delivery",
  version: 1,
  phase: "tool_media_delivery",
  original_content: [
    { type: "text", text: "Viewport capture succeeded." },
    { type: "image", data: "AQIDBA==", mime_type: "image/png" },
  ],
  original_artifact: null,
  failures: [
    {
      code: "unsupported_media",
      media_index: 1,
      safe_message: "This model cannot receive tool images.",
    },
  ],
};

function Scope() {
  const runtime = useExternalStoreRuntime({
    messages: [] as ThreadMessage[],
    isRunning: false,
    onNew: async () => {},
  });
  const child = fromThreadMessageLike(
    {
      id: "subagent-message",
      role: "assistant",
      content: [
        {
          type: "tool-call",
          toolCallId: "capture-call",
          toolName: "capture_viewport",
          args: {},
          argsText: "{}",
          result: [
            { type: "text", text: "Viewport capture succeeded." },
            { type: "text", text: "This model cannot receive tool images." },
          ],
          isError: true,
          artifact,
        },
      ],
    } satisfies ThreadMessageLike,
    "subagent-message",
    complete,
  );
  const part = {
    type: "tool-call" as const,
    toolCallId: "task-call",
    toolName: "task",
    args: { description: "Inspect the current view", subagent_type: "general" },
    argsText: "{}",
    status: complete,
    messages: [child],
    result: "Subagent completed with an image delivery error.",
  } satisfies TaskPart;

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <TaskCard part={part} />
    </AssistantRuntimeProvider>
  );
}

it("shows tool image errors and their original images in subagent transcripts", async () => {
  const user = userEvent.setup();
  render(<Scope />);

  await user.click(
    screen.getByRole("button", { name: /Inspect the current view/ }),
  );
  const failedTool = screen.getByRole("button", {
    name: /Failed tool: capture_viewport/,
  });
  expect(failedTool).toHaveAttribute("aria-expanded", "true");

  expect(screen.getByText("失败原因：")).toBeVisible();
  expect(screen.getByText("This model cannot receive tool images.")).toBeVisible();
  expect(screen.getByText("Viewport capture succeeded.")).toBeVisible();
  expect(screen.getByAltText("MCP tool result image")).toHaveAttribute(
    "src",
    "data:image/png;base64,AQIDBA==",
  );
  expect(document.body).not.toHaveTextContent("AQIDBA==");
});
