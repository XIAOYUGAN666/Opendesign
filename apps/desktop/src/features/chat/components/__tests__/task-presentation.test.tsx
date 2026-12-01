import { createContext, useContext } from "react";
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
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
  delegatedTranscriptPresentation,
  TaskGroupContent,
  TaskPresentationProvider,
  type PartComponents,
} from "@/features/chat/components/task-presentation";
import { ToolFallback } from "@/components/assistant-ui/elements/tool-fallback.aui";
import { KnowledgeDeliveryView } from "@/features/knowledge/components/knowledge-context";
import { SidePanelProvider } from "@/features/chat/components/sidepanel/sidepanel-context";
import type { AgentServerConnection } from "@/lib/backend/lifecycle/agent-server-contract";

it("keeps each child invocation on its own activity and sends review steps inside the first run", () => {
  const first = "00000000-0000-0000-0000-000000000010";
  const second = "00000000-0000-0000-0000-000000000020";
  const start = "2026-11-25T01:00:00Z";
  const end = "2026-11-25T01:00:04Z";
  const events = [
    {
      action: "started",
      runId: first,
      time: start,
      messageId: "first-question",
      text: null,
    },
    {
      action: "completed",
      time: end,
      messageId: null,
      runId: null,
      text: null,
    },
    {
      action: "reported",
      time: end,
      messageId: "first-answer",
      runId: null,
      text: null,
    },
    {
      action: "updated",
      runId: second,
      time: end,
      messageId: "next-question",
      text: null,
    },
  ] as const;
  const result = delegatedTranscriptPresentation(
    {
      id: "00000000-0000-0000-0000-000000000001",
      runId: second,
      roleId: "knowledge-researcher",
      roleName: "knowledge-researcher",
      sourceName: null,
      taskName: "核验原件",
      toolCallId: "initial",
      model: "openai:gpt-6-luna",
      reasoningEffort: "medium",
      status: "running",
      startedAt: start,
      finishedAt: null,
      events,
    },
    events,
    [
      { type: "human", id: "first-question", content: "核对原始分块" },
      { type: "ai", id: "search", content: "开始查询" },
      {
        type: "human",
        id: "review",
        content: "内部交付复核指令",
        additional_kwargs: { delivery_review: true },
      },
      { type: "ai", id: "first-answer", content: "已完成表格核对" },
      { type: "human", id: "next-question", content: "现在补查表注" },
      { type: "ai", id: "next-answer", content: "补查进行中" },
    ],
  );
  expect(
    result.ui
      .filter(({ props }) => props.recordKind === "run")
      .map(({ props }) => props),
  ).toEqual([
    expect.objectContaining({
      logicalRunId: first,
      userMessageId: "first-question",
      terminal: "complete",
    }),
    expect.objectContaining({
      logicalRunId: second,
      userMessageId: "next-question",
    }),
  ]);
  expect(result.messages[2]).toMatchObject({
    type: "ai",
    content: "正在复核交付缺项",
  });
  expect(result.ui.map(({ props }) => props)).toContainEqual(
    expect.objectContaining({
      logicalRunId: first,
      sourceMessageId: "review",
      classification: "commentary",
    }),
  );
  expect(result.ui.map(({ props }) => props)).toContainEqual(
    expect.objectContaining({
      logicalRunId: first,
      sourceMessageId: "first-answer",
      classification: "answer",
    }),
  );
});

it("renders shared source text once and links each finding to the same table", () => {
  const id = "b".repeat(64);
  render(
    <KnowledgeDeliveryView
      delivery={{
        kind: "knowledge_delivery",
        outcome: "complete",
        stop_reason: "evidence_complete",
        items: ["外观", "耐久性"].map((name) => ({
          item_id: name,
          claim: name,
          source_text_id: id,
          evidence_ids: [],
        })),
        source_texts: [
          { id, text: "| 等级 | 限值 |\n| --- | --- |\n| A | 12 kN |" },
        ],
      }}
    />,
  );
  const links = screen.getAllByRole("link", { name: "查看完整原文 1" });
  expect(links).toHaveLength(2);
  expect(links[0]?.getAttribute("href")).toBe(links[1]?.getAttribute("href"));
  expect(screen.getAllByRole("table")).toHaveLength(1);
  expect(screen.getByRole("cell", { name: "12 kN" })).toBeVisible();
});

const taskGroups = groupPartByType({
  "tool-call:task": ["group-task"],
  "tool-call:start_knowledge_task": ["group-task"],
  "tool-call": ["group-tool"],
});

const complete = { type: "complete", reason: "stop" } as const;

it("links a finding to its verified pages and exact parsed block", () => {
  const page = (physicalPage: number) => ({
    kind: "page" as const,
    physicalPage,
  });
  const evidenceId = "a".repeat(64);
  const canonicalRevisionId = crypto.randomUUID();
  const blockId = crypto.randomUUID();
  render(
    <KnowledgeDeliveryView
      delivery={{
        kind: "knowledge_delivery",
        outcome: "partial",
        stop_reason: "investigation_incomplete",
        items: [
          {
            item_id: "appearance",
            claim: "表 2.1 给出目测分等层板的外观质量要求。",
            evidence_ids: [evidenceId],
          },
        ],
        citations: [
          {
            evidence_id: evidenceId,
            document_name: "胶合木设计手册（2025版）.pdf",
            document_id: crypto.randomUUID(),
            knowledge_base_id: crypto.randomUUID(),
            canonical_revision_id: canonicalRevisionId,
            source_revision_id: crypto.randomUUID(),
            chunk_id: crypto.randomUUID(),
            start: 0,
            end: 20,
            locators: [{ blockId, canonicalRevisionId, location: page(9) }],
            locations: [
              page(1),
              ...Array.from({ length: 25 }, () => page(9)),
              page(10),
            ],
          },
        ],
      }}
    />,
  );
  const citationLink = screen.getByRole("link", { name: "查看证据来源 1" });
  const anchor = citationLink.getAttribute("href")!.slice(1);
  expect(document.getElementById(anchor)).toHaveTextContent("胶合木设计手册");
  for (const physicalPage of [1, 9, 10]) {
    const link = screen.getByRole("link", { name: `第 ${physicalPage} 页` });
    const url = new URL(link.getAttribute("href")!, "http://localhost");
    expect(JSON.parse(url.searchParams.get("locations")!)).toEqual([
      page(physicalPage),
    ]);
  }
  fireEvent.click(screen.getByText("原始分块（1）"));
  const block = screen.getByRole("link", { name: "第 9 页 · 分块 1" });
  const target = new URL(block.getAttribute("href")!, "http://localhost");
  expect(target.searchParams.get("block")).toBe(blockId);
  expect(target.searchParams.get("version")).toBe(canonicalRevisionId);
  expect(JSON.parse(target.searchParams.get("locations")!)).toEqual([page(9)]);
});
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
  connection,
}: {
  messages: ThreadMessage[];
  enhanced?: boolean;
  registered?: boolean;
  connection?: AgentServerConnection;
}) {
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: false,
    onNew: async () => {},
  });
  const thread = (
    <ThreadPrimitive.Messages components={{ Message: RootMessage }} />
  );
  return (
    <Components.Provider value={enhanced ? leafComponents : undefined}>
      <AssistantRuntimeProvider runtime={runtime}>
        {registered && <Registered />}
        {connection ? (
          <SidePanelProvider>
            <TaskPresentationProvider connection={connection}>
              {thread}
            </TaskPresentationProvider>
          </SidePanelProvider>
        ) : (
          thread
        )}
      </AssistantRuntimeProvider>
    </Components.Provider>
  );
}

const mockTaskList = jest.fn();
let mockTaskStream: object | undefined;
jest.mock("@/features/plugins/agent-client", () => ({
  ...jest.requireActual("@/features/plugins/agent-client"),
  createSubagentClient: () => ({ list: mockTaskList }),
}));
jest.mock("@assistant-ui/react-langchain", () => ({
  ...jest.requireActual("@assistant-ui/react-langchain"),
  useLangChainSubagents: () => new Map(),
  useLangChainStream: () => mockTaskStream,
}));
describe("native task delegation summary", () => {
  it.each(["knowledge-researcher", "model-builder", "custom-reviewer"])(
    "shows generic exchanges for %s using the shared tool trigger",
    async (roleName) => {
      const threadId = crypto.randomUUID();
      const call = {
        ...task("async", undefined, undefined),
        toolName: "start_knowledge_task",
      };
      const messages = [parent([call])];
      const record = {
        id: crypto.randomUUID(),
        toolCallId: "async",
        roleName,
        taskName: "核验表格",
        startedAt: "2026-11-25T12:00:00Z",
        status: "running",
        events: [
          {
            action: "started",
            time: "2026-11-25T12:00:00Z",
            text: "核对原文。",
          },
        ],
      };
      mockTaskList.mockResolvedValue({ tasks: [record] });
      const initial = {
        id: "parent",
        tool_calls: [{ name: call.toolName, id: call.toolCallId }],
      };
      mockTaskStream = { threadId, messages: [initial] };
      const connection = {
        agentServerUrl: "http://localhost:2024",
        assistantId: "agent",
        uiAccessToken: "fixture",
      } as const;
      try {
        const view = render(
          <Scope connection={connection} messages={messages} />,
        );
        const row = await screen.findByRole("button", {
          name: new RegExp(roleName + "，运行中"),
        });
        expect(row).toHaveAttribute("aria-expanded", "false");
        expect(row).toHaveAttribute("data-slot", "tool-fallback-trigger");
        expect(row).not.toHaveTextContent("运行中");
        expect(
          row.querySelector('[data-slot="tool-fallback-activity-spinner"]'),
        ).toBeInTheDocument();
        expect(
          row.querySelector('[data-slot="tool-fallback-duration"]'),
        ).not.toBeInTheDocument();
        expect(screen.queryByText("核验表格")).not.toBeInTheDocument();
        mockTaskList.mockResolvedValue({
          tasks: [
            {
              ...record,
              events: [
                ...record.events,
                {
                  action: "updated",
                  time: "2026-11-25T12:00:01Z",
                  text: "请核对表注。",
                  sourceAgentPath: "/root",
                  targetAgentPath: "/root/reviewer",
                },
                {
                  action: "reviewing",
                  time: "2026-11-25T12:00:02Z",
                  text: "正在核查单位。",
                },
                {
                  action: "reported",
                  time: "2026-11-25T12:00:03Z",
                  sourceAgentPath: "/root/reviewer",
                  targetAgentPath: "/root",
                },
                {
                  action: "completed",
                  time: "2026-11-25T12:00:04Z",
                  sourceAgentPath: "/root/reviewer",
                  targetAgentPath: "/root",
                },
                {
                  action: "queued",
                  time: "2026-11-25T12:00:05Z",
                  sourceAgentPath: "/root/reviewer",
                  targetAgentPath: "/root",
                },
              ],
            },
          ],
        });
        mockTaskStream = { threadId, messages: [initial, { id: "another" }] };
        view.rerender(<Scope connection={connection} messages={messages} />);
        await waitFor(() =>
          expect(row).toHaveAttribute("aria-expanded", "true"),
        );
        const exchanges = screen.getByRole("list", {
          name: "子智能体任务往来",
        });
        expect(exchanges).not.toHaveTextContent("请核对表注。");
        expect(exchanges).not.toHaveTextContent("正在核查单位。");
        expect(exchanges.querySelector("time")).not.toBeInTheDocument();
        expect(exchanges.innerHTML).not.toContain("/root");
        const sent = within(exchanges).getByRole("listitem", {
          name: `主智能体向${roleName}发送任务`,
        });
        expect(within(sent).getByText("发送任务")).toBeVisible();
        const updated = within(exchanges).getByRole("listitem", {
          name: `主智能体向${roleName}补充消息`,
        });
        const reported = within(exchanges).getByRole("listitem", {
          name: `${roleName}向主智能体返回结果`,
        });
        const childMessage = within(exchanges).getByRole("listitem", {
          name: `${roleName}向主智能体补充消息`,
        });
        for (const exchange of [sent, updated, reported, childMessage]) {
          expect(
            Array.from(
              exchange.querySelectorAll('[data-slot="handoff-agent"]'),
              (agent) => agent.textContent,
            ),
          ).toEqual(["主智能体", roleName]);
        }
        expect(
          updated.querySelector(".lucide-arrow-right"),
        ).toBeInTheDocument();
        expect(
          reported.querySelector(".lucide-arrow-left"),
        ).toBeInTheDocument();
        expect(
          childMessage.querySelector(".lucide-arrow-left"),
        ).toBeInTheDocument();
        expect(
          within(exchanges)
            .getByRole("listitem", {
              name: `${roleName}准备结果`,
            })
            .querySelector('[data-slot="handoff-direction"]'),
        ).not.toBeInTheDocument();
        expect(within(exchanges).getByText("检查结果")).toBeVisible();
        const eye = screen.getByRole("button", {
          name: "查看 " + roleName + " 的子会话",
        });
        expect(row).not.toContainElement(eye);
        expect(eye.closest('[data-slot="delegation-call"]')).toBe(
          row.closest('[data-slot="delegation-call"]'),
        );
        expect(
          view.container.querySelectorAll('[data-slot="delegation-call"]'),
        ).toHaveLength(1);
      } finally {
        mockTaskStream = undefined;
      }
    },
  );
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
    expect(screen.getByText("same-agent")).toBeVisible();
    expect(screen.queryByText("call-a")).not.toBeInTheDocument();
    expect(screen.queryByText(/调用子智能体 ·/)).not.toBeInTheDocument();
    expect(screen.queryByText("private child history")).not.toBeInTheDocument();
    expect(screen.queryByText(/long-hash/)).not.toBeInTheDocument();
  });
  it("uses the latest delegation row while the async task record is still loading", () => {
    const view = render(
      <Scope
        messages={[
          parent(
            [
              {
                ...task("initial", undefined, undefined),
                toolName: "start_knowledge_task",
                args: {
                  role_id: "knowledge-researcher",
                  task_name: "核验胶合木层板要求",
                },
                result: undefined,
              },
            ],
            { type: "running" },
          ),
        ]}
      />,
    );
    const row = view.container.querySelector('[data-slot="delegation-call"]');
    expect(row).toHaveTextContent("knowledge-researcher");
    expect(row).not.toHaveTextContent("核验胶合木层板要求");
    expect(row).toHaveAttribute("data-task-state", "running");
    expect(row).not.toHaveTextContent(/调用子智能体 ·/);
  });
  it("updates one native row in place and keeps partial delivery successful", () => {
    const current = { ...task("call-a", []), result: undefined };
    const other = { ...task("call-b", []), result: undefined };
    const running = { type: "running" } as const;
    const view = render(
      <Scope messages={[parent([current, other], running)]} />,
    );
    const row = view.container.querySelector('[data-tool-call-id="call-a"]');
    expect(row).toHaveAttribute("data-task-state", "running");
    const delivered = JSON.stringify({
      kind: "knowledge_delivery",
      outcome: "partial",
      stop_reason: "delivery_budget",
    });
    view.rerender(
      <Scope
        messages={[parent([{ ...current, result: delivered }, other], running)]}
      />,
    );
    expect(view.container.querySelector('[data-tool-call-id="call-a"]')).toBe(
      row,
    );
    expect(row).toHaveAttribute("data-task-state", "complete");
    expect(row).not.toHaveTextContent("已完成");
    expect(
      view.container.querySelector('[data-tool-call-id="call-b"]'),
    ).toHaveAttribute("data-task-state", "running");
    expect(screen.queryByText(/delivery_budget/)).not.toBeInTheDocument();
  });

  it("preserves registered tool UIs", () => {
    render(<Scope registered messages={[parent([task("call-a", [])])]} />);
    expect(screen.getByText("registered tool UI")).toBeVisible();
    expect(screen.queryByText(/调用子智能体/)).not.toBeInTheDocument();
  });
  it("shows completed task tool errors after the turn finishes", () => {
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
    render(<Scope messages={[message]} />);
    const trigger = screen.getByRole("button", {
      name: /工具失败：\s*capture_viewport/,
    });
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("失败原因：")).toBeVisible();
    expect(
      screen.getByText(
        "The screenshot was captured but could not be delivered.",
      ),
    ).toBeVisible();
  });
});
