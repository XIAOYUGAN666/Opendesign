import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  UserInputCard,
  UserInputToolUI,
  type UserInputPrompt,
} from "@/components/assistant-ui/elements/tool-ui/user-input-tool-ui";
import {
  AssistantRuntimeProvider,
  useExternalStoreRuntime,
  type ThreadMessage,
  type ToolCallMessagePartProps,
} from "@assistant-ui/react";

const question: UserInputPrompt = {
  kind: "user_input",
  schemaVersion: 1,
  mode: "blocking",
  requestId: "f2c81f63-c03c-4d55-9b53-35409ef43dca",
  threadId: "f2c81f63-c03c-4d55-9b53-35409ef43dca",
  logicalRunId: "f2c81f63-c03c-4d55-9b53-35409ef43dca",
  questions: [
    {
      questionId: "q1",
      title: "选择轴网",
      options: [{ optionId: "q1-o1", label: "轴网 A" }],
    },
  ],
};

test("selecting an answer requires an explicit send", async () => {
  const submit = jest.fn();
  const user = userEvent.setup();
  render(
    <UserInputCard
      prompt={question}
      busy={false}
      enabled={true}
      onSubmit={submit}
    />,
  );
  expect(screen.getByRole("button", { name: "发送回答" })).toBeDisabled();
  await user.click(screen.getByRole("radio", { name: "轴网 A" }));
  expect(submit).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "发送回答" }));
  expect(submit).toHaveBeenCalledWith({
    kind: "answered",
    answers: [{ kind: "option", questionId: "q1", optionId: "q1-o1" }],
  });
});

test("keeps the custom draft on close and ignores Enter during composition", async () => {
  const submit = jest.fn();
  const user = userEvent.setup();
  render(
    <UserInputCard
      prompt={question}
      busy={false}
      enabled={true}
      onSubmit={submit}
    />,
  );
  const input = screen.getByRole("textbox", { name: "自由回答：选择轴网" });
  await user.type(input, "现场轴网");
  fireEvent.keyDown(input, { key: "Enter", isComposing: true });
  expect(submit).not.toHaveBeenCalled();
  await user.click(screen.getByRole("button", { name: "收起问题" }));
  expect(
    screen.queryByRole("region", { name: "问题" }),
  ).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "显示问题" }));
  expect(input).toHaveValue("现场轴网");
  await user.click(screen.getByRole("button", { name: "跳过" }));
  expect(submit).toHaveBeenCalledWith({ kind: "skipped" });
});

test("keeps submission progress inside the send button", () => {
  render(<UserInputCard prompt={question} busy enabled onSubmit={jest.fn()} />);
  const send = screen.getByRole("button", { name: "发送回答" });
  expect(send).toBeDisabled();
  expect(send).toHaveAttribute("aria-busy", "true");
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
});

function PublishedQuestionTool() {
  const runtime = useExternalStoreRuntime<ThreadMessage>({
    messages: [],
    isRunning: false,
    onNew: async () => {},
  });
  const args = { questions: [{ title: "选择轴网", options: ["轴网 A"] }] };
  const part = {
    toolName: "request_user_input_async",
    toolCallId: "test-call",
    args,
    argsText: JSON.stringify(args),
    result: { accepted: true },
    status: { type: "complete" },
  };
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <UserInputToolUI {...(part as unknown as ToolCallMessagePartProps)} />
    </AssistantRuntimeProvider>
  );
}

test("published async question expands as a tool and shows its own arguments", async () => {
  const user = userEvent.setup();
  render(<PublishedQuestionTool />);
  expect(screen.getByText("问题已发布")).toBeVisible();
  const row = screen.getByRole("button", { name: "已提问，成功" });
  expect(row).toHaveAttribute("aria-expanded", "false");
  await user.click(row);
  expect(screen.getByRole("region", { name: "提问详情" })).toBeVisible();
  expect(screen.getByText("选择轴网")).toBeVisible();
  expect(screen.getByText("轴网 A")).toBeVisible();
  expect(
    screen.queryByRole("button", { name: "发送回答" }),
  ).not.toBeInTheDocument();
});
