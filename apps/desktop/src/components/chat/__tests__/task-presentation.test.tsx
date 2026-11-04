import { createContext, useContext } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  MessagePrimitive,
  groupPartByType,
  MessagePartPrimitive,
  ThreadPrimitive,
  fromThreadMessageLike,
  makeAssistantToolUI,
  useExternalStoreRuntime,
  type ThreadMessage,
  type ThreadMessageLike,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import {
  TaskGroupContent,
  type PartComponents,
} from "@/components/chat/task-presentation";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";

const taskGroups = groupPartByType({
  "tool-call:task": ["group-task"],
  "tool-call": ["group-tool"],
});

const complete = { type: "complete", reason: "stop" } as const;
const child = (label: string) =>
  fromThreadMessageLike(
    {
      id: "same-child-id",
      role: "assistant",
      content: [
        { type: "text", text: label },
        { type: "reasoning", text: "public reasoning" },
        {
          type: "source",
          sourceType: "url",
          id: "source",
          url: "https://example.org",
          title: "real source",
        },
        {
          type: "file",
          data: "Zm9v",
          mimeType: "text/plain",
          filename: "real file",
        },
        { type: "image", image: "data:image/png;base64,AA==" },
        {
          type: "tool-call",
          toolCallId: "same-child-tool",
          toolName: "inspect",
          args: {},
          argsText: "{}",
          result: "observation",
        },
      ],
    },
    "same-child-id",
    complete,
  );
function parent(
  content: ThreadMessageLike["content"],
  status: NonNullable<ThreadMessage["status"]> = complete,
) {
  return fromThreadMessageLike(
    { id: "parent", role: "assistant", content },
    "parent",
    status,
  );
}
const task = (
  id: string,
  messages: readonly ThreadMessage[] | undefined,
  result = `validated ${id}`,
) => ({
  type: "tool-call" as const,
  toolCallId: id,
  toolName: "task",
  args: { description: id, subagent_type: "same-agent" },
  argsText: "{}",
  messages,
  result,
});
const Fallback: ToolCallMessagePartComponent = (props) => (
  <div data-testid={`full-fallback-${props.toolCallId}`}>
    <ToolFallback {...props} />
  </div>
);
const leafComponents: PartComponents = {
  Text: ({ text }) => <p>{text}</p>,
  Reasoning: ({ text }) => <p>{text}</p>,
  Source: ({ title, url }) => <a href={url}>{title}</a>,
  File: ({ filename }) => <p>{filename}</p>,
  Image: () => <MessagePartPrimitive.Image alt="real image" />,
  tools: { Fallback },
};
const Components = createContext<PartComponents | undefined>(leafComponents);
function RootMessage() {
  const components = useContext(Components);
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.GroupedParts groupBy={taskGroups} indicator="never">
        {({ part, children }) => {
          if (part.type === "group-task")
            return (
              <div data-testid="original-part-call-a">
                <TaskGroupContent group={part} contentComponents={components} />
              </div>
            );
          if (part.type === "group-tool") return children;
          if (part.type === "tool-call")
            return part.toolUI ? null : <Fallback {...part} />;
          if (part.type === "text") return <p>{part.text}</p>;
          return <></>;
        }}
      </MessagePrimitive.GroupedParts>
    </MessagePrimitive.Root>
  );
}
const Registered = makeAssistantToolUI({
  toolName: "task",
  render: () => <p>registered tool UI</p>,
});
function Scope({
  messages,
  enhanced = true,
  registered = false,
}: {
  messages: ThreadMessage[];
  enhanced?: boolean;
  registered?: boolean;
}) {
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: false,
    onNew: async () => {},
  });
  return (
    <Components.Provider value={enhanced ? leafComponents : undefined}>
      <AssistantRuntimeProvider runtime={runtime}>
        {registered && <Registered />}
        <ThreadPrimitive.Messages components={{ Message: RootMessage }} />
      </AssistantRuntimeProvider>
    </Components.Provider>
  );
}

jest.mock("@assistant-ui/react-langchain", () => ({
  ...jest.requireActual("@assistant-ui/react-langchain"),
  useLangChainSubagents: () => new Map(),
}));
describe("native task delegation summary", () => {
  it("keeps each delegation compact without leaking child history or JSON", () => {
    render(
      <Scope
        messages={[
          parent([
            task(
              "call-a",
              [child("private child history")],
              '{"sources":["long-hash"]}',
            ),
          ]),
        ]}
      />,
    );
    expect(screen.getByText(/调用子智能体/)).toBeVisible();
    expect(screen.queryByText("private child history")).not.toBeInTheDocument();
    expect(screen.queryByText(/long-hash/)).not.toBeInTheDocument();
  });
  it("preserves registered tool UIs", () => {
    render(<Scope registered messages={[parent([task("call-a", [])])]} />);
    expect(screen.getByText("registered tool UI")).toBeVisible();
    expect(screen.queryByText(/调用子智能体/)).not.toBeInTheDocument();
  });
  it("shows completed task tool errors after the turn finishes", async () => {
    const message = parent([
      {
        type: "tool-call",
        toolCallId: "call-failed",
        toolName: "capture_viewport",
        args: {},
        argsText: "{}",
        result: "The screenshot was captured but could not be delivered.",
        isError: true,
      },
    ]);
    const user = userEvent.setup();
    render(<Scope messages={[message]} />);
    const trigger = screen.getByRole("button", {
      name: /Failed tool: capture_viewport/,
    });
    await user.click(trigger);
    expect(screen.getByText("Error:")).toBeVisible();
    expect(
      screen.getByText(
        "The screenshot was captured but could not be delivered.",
      ),
    ).toBeVisible();
  });
});
