import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  AssistantRuntimeProvider,
  MessagePartPrimitive,
  MessagePrimitive,
  ThreadPrimitive,
  fromThreadMessageLike,
  groupPartByType,
  useAuiState,
  useExternalStoreRuntime,
  type TextMessagePartComponent,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import { RunActivity } from "@/components/assistant-ui/elements/run-activity";
import {
  formatUnknownValue,
  offersInterruptAction,
} from "@/components/assistant-ui/elements/tool-fallback.aui";

const Text: TextMessagePartComponent = ({ text }) => <p>{text}</p>;
const child = fromThreadMessageLike(
  {
    id: "child-message",
    role: "assistant",
    content: [{ type: "text", text: "Original child observation" }],
  },
  "child-message",
  { type: "complete", reason: "stop" },
);
const parent = fromThreadMessageLike(
  {
    id: "parent-message",
    role: "assistant",
    content: [
      { type: "text", text: "Root commentary" },
      {
        type: "tool-call",
        toolCallId: "task-call",
        toolName: "task",
        args: {
          description: "Inspect one component",
          subagent_type: "inspector",
        },
        argsText: "{}",
        result: "Validated parent result",
        messages: [child],
      },
    ],
  },
  "parent-message",
  { type: "complete", reason: "stop" },
);

function ChildMessage() {
  const canAnswer = useAuiState((s) => s.thread.capabilities.answerToolCall);
  const messageId = useAuiState((s) => s.message.id);
  return (
    <MessagePrimitive.Root>
      <output aria-label="child scope">{`${messageId}:${canAnswer}`}</output>
      <MessagePrimitive.Parts components={{ Text }} />
    </MessagePrimitive.Root>
  );
}

const NestedTask: ToolCallMessagePartComponent = ({ toolCallId, result }) => (
  <section aria-label={toolCallId}>
    <MessagePartPrimitive.Messages components={{ Message: ChildMessage }} />
    <p>{String(result)}</p>
  </section>
);

function RootMessage() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.GroupedParts
        groupBy={groupPartByType({ "tool-call": ["group-task"] })}
        indicator="never"
      >
        {({ part }) =>
          part.type === "group-task" ? (
            <>
              {part.indices.map((index) => (
                <MessagePrimitive.PartByIndex
                  key={index}
                  index={index}
                  components={{ Text, tools: { Fallback: NestedTask } }}
                />
              ))}
            </>
          ) : part.type === "text" ? (
            <Text {...part} />
          ) : (
            <></>
          )
        }
      </MessagePrimitive.GroupedParts>
    </MessagePrimitive.Root>
  );
}

function NativeScope() {
  const runtime = useExternalStoreRuntime({
    messages: [parent],
    isRunning: false,
    onNew: async () => {},
  });
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ThreadPrimitive.Messages components={{ Message: RootMessage }} />
    </AssistantRuntimeProvider>
  );
}

function Activity() {
  const [open, setOpen] = useState(false);
  return (
    <RunActivity
      status="complete"
      statusLabel="Completed"
      entries={[
        {
          id: "process",
          kind: "commentary",
          label: "Inspection",
          content: <p>Inspection details</p>,
        },
      ]}
      open={open}
      onOpenChange={setOpen}
      attention={<p>Pending user decision</p>}
    >
      <p>Final answer</p>
    </RunActivity>
  );
}

describe("official assistant-ui composition compatibility", () => {
  it("nested_messages_keep_parent_tool_scope_and_are_readonly", () => {
    render(<NativeScope />);
    expect(screen.getByLabelText("child scope")).toHaveTextContent(
      "child-message:false",
    );
    expect(screen.getByText("Original child observation")).toBeVisible();
    expect(screen.getByText("Validated parent result")).toBeVisible();
    expect(screen.getAllByRole("region", { name: "task-call" })).toHaveLength(
      1,
    );
  });

  it("public_task_slot_renders_original_indices_once", () => {
    render(<NativeScope />);
    expect(screen.getAllByText("Root commentary")).toHaveLength(1);
    expect(screen.getAllByText("Original child observation")).toHaveLength(1);
    expect(screen.getAllByText("Validated parent result")).toHaveLength(1);
  });

  it("fallback_exports_support_runtime_task_card", () => {
    expect(formatUnknownValue({ result: 7 }, 2)).toBe('{\n  "result": 7\n}');
    expect(
      offersInterruptAction(
        { type: "requires-action", reason: "interrupt" },
        undefined,
        undefined,
      ),
    ).toBe(false);
  });

  it("official_activity_keeps_final_and_attention_outside_the_disclosure", async () => {
    const user = userEvent.setup();
    render(<Activity />);
    expect(screen.getByText("Final answer")).toBeVisible();
    expect(screen.getByText("Pending user decision")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Completed" }));
    expect(screen.getByText("Inspection details")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Completed" }));
    expect(screen.getByText("Final answer")).toBeVisible();
  });
});
