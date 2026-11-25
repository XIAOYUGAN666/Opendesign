import { createContext, useContext } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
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
import { KnowledgeDeliveryView } from "@/components/chat/knowledge-context";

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
  "tool-call:start_async_task": ["group-task"],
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
    expect(screen.getByText("same-agent")).toBeVisible();
    expect(screen.getByText("call-a")).toBeVisible();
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
                toolName: "start_async_task",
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
    expect(row).toHaveTextContent("核验胶合木层板要求");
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
