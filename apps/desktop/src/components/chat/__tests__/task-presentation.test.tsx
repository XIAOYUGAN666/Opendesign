import { createContext, useContext } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  MessagePrimitive,
  groupPartByType,
  MessagePartPrimitive,
  ThreadPrimitive,
  fromThreadMessageLike,
  makeAssistantToolUI,
  useAuiState,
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
import { TaskTray } from "@/components/assistant-ui/elements/agent-status.aui";
import { TaskCard as RuntimeTaskCard } from "@/components/assistant-ui/elements/task-card.aui";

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
function CapabilityProbe() {
  const canAnswer = useAuiState(
    (state) => state.thread.capabilities.answerToolCall,
  );
  return <output aria-label="child capability">{String(canAnswer)}</output>;
}

describe("generic native task presentation", () => {
  it("uses public composition for content unavailable in the bound card's renderer", async () => {
    const messages = [parent([task("call-a", [child("original child")])])];
    function BoundCardScope() {
      const runtime = useExternalStoreRuntime({
        messages,
        isRunning: false,
        onNew: async () => {},
      });
      const Message = () => (
        <MessagePrimitive.Root>
          <MessagePrimitive.Parts
            components={{
              tools: { Fallback: (part) => <RuntimeTaskCard part={part} /> },
            }}
          />
        </MessagePrimitive.Root>
      );
      return (
        <AssistantRuntimeProvider runtime={runtime}>
          <ThreadPrimitive.Messages components={{ Message }} />
        </AssistantRuntimeProvider>
      );
    }
    const bound = render(<BoundCardScope />);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getByText("original child")).toBeVisible();
    expect(screen.queryByText("public reasoning")).not.toBeInTheDocument();
    bound.unmount();
    render(<Scope messages={messages} />);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getByText("public reasoning")).toBeVisible();
    expect(screen.getByRole("link", { name: "real source" })).toBeVisible();
    expect(screen.getByText("real file")).toBeVisible();
    expect(screen.getByRole("img", { name: "real image" })).toBeVisible();
  });
  it("official_task_tray_opens_its_native_summary_without_an_activity_projection", async () => {
    function TrayScope() {
      const runtime = useExternalStoreRuntime({
        messages: [parent([task("call-a", [])])],
        isRunning: false,
        onNew: async () => {},
      });
      return (
        <AssistantRuntimeProvider runtime={runtime}>
          <TaskTray />
        </AssistantRuntimeProvider>
      );
    }
    render(<TrayScope />);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /1 task done/ }));
    expect(screen.getByRole("list", { name: "Tasks" })).toBeVisible();
  });
  it("dispatches nested calls once, keeping ordinary tools in fallback", async () => {
    render(
      <Scope
        messages={[
          parent([
            task("call-a", [child("child A")]),
            task("ordinary", undefined),
          ]),
        ]}
      />,
    );
    expect(screen.getAllByTestId("original-part-call-a")).toHaveLength(1);
    expect(
      screen.queryByTestId("full-fallback-call-a"),
    ).not.toBeInTheDocument();
    expect(screen.getByTestId("full-fallback-ordinary")).toBeVisible();
    expect(screen.getByText("validated call-a")).toBeVisible();
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getByText("child A")).toBeVisible();
    expect(screen.getByText("public reasoning")).toBeVisible();
    expect(screen.getByRole("link", { name: "real source" })).toBeVisible();
    expect(screen.getByText("real file")).toBeVisible();
    expect(screen.getByRole("img", { name: "real image" })).toBeVisible();
    expect(screen.getByTestId("full-fallback-same-child-tool")).toBeVisible();
  });
  it("renders the assistant after the original child user message", async () => {
    const userMessage = fromThreadMessageLike(
      { id: "child-user", role: "user", content: "delegated input" },
      "child-user",
      complete,
    );
    render(
      <Scope
        messages={[
          parent([task("call-a", [userMessage, child("child after user")])]),
        ]}
        enhanced={false}
      />,
    );
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getByText("delegated input")).toBeVisible();
    expect(screen.getByText("child after user")).toBeVisible();
    expect(screen.getByText("inspect", { exact: false })).toBeVisible();
  });
  it("passes only public approval props to the official approval slot", () => {
    const pending = {
      ...task("call-a", []),
      result: undefined,
      approval: { id: "approval", prompt: "approval prompt" },
    };
    render(
      <Scope
        messages={[
          parent([pending], { type: "requires-action", reason: "tool-calls" }),
        ]}
      />,
    );
    expect(screen.getByText("approval prompt")).toBeVisible();
    expect(
      document.querySelector("[toolcallid], [toolname], [argstext]"),
    ).toBeNull();
  });
  it("treats an attached empty transcript as a task, not an ordinary tool", () => {
    render(<Scope messages={[parent([task("call-a", [])])]} />);
    expect(document.querySelectorAll('[data-slot="task-card"]')).toHaveLength(
      1,
    );
    expect(screen.getByText("validated call-a")).toBeVisible();
    expect(screen.getByRole("button", { name: /call-a/ })).toBeDisabled();
  });
  it("registered UI and MCP app resources take precedence over task presentation", async () => {
    const view = render(
      <Scope
        messages={[parent([task("call-a", [child("not this transcript")])])]}
        registered
      />,
    );
    expect(await screen.findByText("registered tool UI")).toBeVisible();
    expect(document.querySelector('[data-slot="task-card"]')).toBeNull();
    view.unmount();
    render(
      <Scope
        messages={[
          parent([
            {
              ...task("call-a", []),
              mcp: { app: { resourceUri: "ui://resource" } },
            },
          ]),
        ]}
      />,
    );
    expect(document.querySelector('[data-slot="task-card"]')).toBeNull();
  });
  it("same-name tasks with duplicate local IDs and out-of-order results retain their own scope", async () => {
    const user = userEvent.setup();
    const a = task("call-a", [child("A original")], "A checked");
    const b = task("call-b", [child("B original")], "B checked");
    const view = render(
      <Scope messages={[parent([{ ...a, result: undefined }, b])]} />,
    );
    await user.click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getByText("A original")).toBeVisible();
    expect(screen.queryByText("B original")).not.toBeInTheDocument();
    view.rerender(<Scope messages={[parent([a, b])]} />);
    expect(screen.getByText("A original")).toBeVisible();
    expect(screen.getAllByText("A checked")).toHaveLength(1);
    expect(screen.getAllByText("B checked")).toHaveLength(1);
  });
  it("does not guess that identical original text and validated formal results are duplicates", async () => {
    render(
      <Scope
        messages={[parent([task("call-a", [child("same text")], "same text")])]}
      />,
    );
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getAllByText("same text")).toHaveLength(2);
  });
  it("shows official error, cancellation and timing without inferring phases", () => {
    const failed = {
      ...task("call-a", []),
      isError: true,
      timing: { startedAt: 1000, completedAt: 3100 },
    };
    const view = render(<Scope messages={[parent([failed])]} />);
    expect(document.querySelector('[data-slot="task-card"]')).toHaveAttribute(
      "data-state",
      "failed",
    );
    expect(screen.getByText("2.1s")).toBeVisible();
    view.rerender(
      <Scope
        messages={[
          parent([{ ...task("call-a", []), result: undefined }], {
            type: "incomplete",
            reason: "cancelled",
          }),
        ]}
      />,
    );
    expect(document.querySelector('[data-slot="task-card"]')).toHaveAttribute(
      "data-state",
      "cancelled",
    );
    expect(screen.queryByText("2.1s")).not.toBeInTheDocument();
  });
  it("nested delegation uses the same native read-only composition recursively", async () => {
    const nested = fromThreadMessageLike(
      {
        id: "nested",
        role: "assistant",
        content: [task("child-task", [child("deep original")], "deep checked")],
      },
      "nested",
      complete,
    );
    render(<Scope messages={[parent([task("call-a", [nested])])]} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /call-a/ }));
    await user.click(screen.getByRole("button", { name: /child-task/ }));
    expect(screen.getByText("deep original")).toBeVisible();
    expect(screen.getAllByText("deep checked")).toHaveLength(1);
    expect(
      screen.queryByTestId("full-fallback-child-task"),
    ).not.toBeInTheDocument();
  });
  it("without_source_enhancement_still_renders_native_transcript", async () => {
    render(
      <Scope
        messages={[parent([task("call-a", [child("plain original")])])]}
        enhanced={false}
      />,
    );
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(await screen.findByText("plain original")).toBeVisible();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });
  it("nested scope disables approval/compose actions while exposing the real prompt", async () => {
    const waiting = fromThreadMessageLike(
      {
        id: "child-wait",
        role: "assistant",
        content: [
          { type: "text", text: "await permission" },
          { type: "data", name: "capabilities", data: null },
          {
            type: "tool-call",
            toolCallId: "pending",
            toolName: "inspect",
            args: {},
            argsText: "{}",
            approval: { id: "approval", prompt: "Read-only approval prompt" },
          },
        ],
      },
      "child-wait",
      { type: "requires-action", reason: "tool-calls" },
    );
    const data = { by_name: { capabilities: CapabilityProbe } };
    function ReadonlyScope() {
      const runtime = useExternalStoreRuntime({
        messages: [parent([task("call-a", [waiting])])],
        isRunning: false,
        onNew: async () => {},
        onAddToolResult: async () => {},
      });
      return (
        <Components.Provider value={{ ...leafComponents, data }}>
          <AssistantRuntimeProvider runtime={runtime}>
            <ThreadPrimitive.Messages components={{ Message: RootMessage }} />
          </AssistantRuntimeProvider>
        </Components.Provider>
      );
    }
    render(<ReadonlyScope />);
    await userEvent
      .setup()
      .click(screen.getByRole("button", { name: /call-a/ }));
    expect(screen.getByLabelText("child capability")).toHaveTextContent(
      "false",
    );
    const fallback = screen.getByTestId("full-fallback-pending");
    expect(
      within(fallback).getByText("Read-only approval prompt"),
    ).toBeVisible();
    expect(
      within(fallback).queryByRole("button", {
        name: /approve|accept|resume|拒绝|批准/i,
      }),
    ).not.toBeInTheDocument();
  });
});
