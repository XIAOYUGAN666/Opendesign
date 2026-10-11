import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createContext, useContext } from "react";
import {
  AssistantRuntimeProvider,
  MessagePrimitive,
  ThreadPrimitive,
  bindExternalStoreMessage,
  fromThreadMessageLike,
  useExternalStoreRuntime,
  type ThreadMessage,
} from "@assistant-ui/react";
import { MarkdownText } from "@/components/assistant-ui/elements/markdown-text";
import {
  SourceDataUI,
  SourceTextPart,
} from "@/components/chat/source-presentation";

const uuid = "00000000-0000-0000-0000-000000000001";
const first = {
  sourceId: "a".repeat(64) + ":local-E1",
  snapshotId: "a".repeat(64),
  evidenceKey: "local-E1",
  searchToolCallId: "search-A",
  taskToolCallId: "task-A",
  knowledgeBaseId: uuid,
  knowledgeBaseName: "KB",
  documentId: uuid,
  documentName: "Doc A",
  versionId: uuid,
  pointId: uuid,
  pointKind: "text",
  pageIndex: 0,
  pageRange: [0, 1],
  excerpt: "safe excerpt A",
  mimeType: null,
  hasVisual: false,
  retrievalBranches: ["text_dense"],
};
const second = {
  ...first,
  sourceId: "b".repeat(64) + ":local-E1",
  snapshotId: "b".repeat(64),
  taskToolCallId: "task-B",
  searchToolCallId: "search-B",
  documentName: "Doc B",
  excerpt: "safe excerpt B",
};
const payload = {
  schemaVersion: 1,
  sourceMessageId: "actual-AI",
  sources: [first, second],
};
function message(
  text: string,
  data: unknown[] = [payload],
  id = "actual-AI",
  name = "sources",
) {
  const result = fromThreadMessageLike(
    {
      id,
      role: "assistant",
      content: [
        { type: "text", text },
        ...data.map((item) => ({ type: "data" as const, name, data: item })),
      ],
    },
    id,
    { type: "complete", reason: "stop" },
  );
  return result;
}
const DisplayOptions = createContext({ enabled: true, historyReadOnly: false });
function Text(props: React.ComponentProps<typeof SourceTextPart>) {
  const options = useContext(DisplayOptions);
  return options.enabled ? (
    <SourceTextPart {...props} historyReadOnly={options.historyReadOnly} />
  ) : (
    <MarkdownText {...props} />
  );
}
function Message() {
  return (
    <MessagePrimitive.Root>
      <MessagePrimitive.Parts components={{ Text }} />
    </MessagePrimitive.Root>
  );
}
function Scope({
  messages,
  enabled = true,
  historyReadOnly = false,
}: {
  messages: ThreadMessage[];
  enabled?: boolean;
  historyReadOnly?: boolean;
}) {
  const runtime = useExternalStoreRuntime({
    messages,
    isRunning: false,
    onNew: async () => {},
  });
  return (
    <DisplayOptions.Provider value={{ enabled, historyReadOnly }}>
      <AssistantRuntimeProvider runtime={runtime}>
        {enabled && <SourceDataUI historyReadOnly={historyReadOnly} />}
        <ThreadPrimitive.Messages components={{ Message }} />
      </AssistantRuntimeProvider>
    </DisplayOptions.Provider>
  );
}

describe("optional source presentation in official message scope", () => {
  it("source_links_use_stable_source_and_message_identity", async () => {
    render(
      <Scope
        messages={[message(`A [${first.sourceId}], B [${second.sourceId}]`)]}
      />,
    );
    expect(await screen.findByText("safe excerpt A")).toBeVisible();
    expect(screen.getByText("safe excerpt B")).toBeVisible();
    expect(screen.getAllByRole("article")).toHaveLength(2);
    expect(screen.getAllByText("第 1 至 2 页")).toHaveLength(2);
    const user = userEvent.setup();
    const target = screen.getByRole("article", { name: /Doc B/ });
    await user.click(screen.getByRole("button", { name: /查看来源.*Doc B/ }));
    expect(target).toHaveFocus();
    expect(target.id).toContain(encodeURIComponent(second.sourceId));
    expect(
      screen.queryByText(/dataBase64|artifactPath/),
    ).not.toBeInTheDocument();
  });
  it("uses the last same-source replacement and clears obsolete cards", async () => {
    const latest = { ...payload, sources: [second] };
    render(
      <Scope
        messages={[message(`B [${second.sourceId}]`, [payload, latest])]}
      />,
    );
    expect(await screen.findByText("safe excerpt B")).toBeVisible();
    expect(screen.queryByText("safe excerpt A")).not.toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(1);
  });
  it("code_pre_and_existing_links_are_not_rewritten", async () => {
    const key = first.sourceId;
    render(
      <Scope
        messages={[
          message(
            `plain [${key}]\n\ninline \`[${key}]\`\n\n\`\`\`text\n[${key}]\n\`\`\`\n\n[existing [${key}]](https://example.org/)`,
          ),
        ]}
      />,
    );
    expect(
      await screen.findByRole("button", { name: /查看来源.*Doc A/ }),
    ).toBeVisible();
    expect(
      screen.getAllByRole("button", { name: /查看来源.*Doc A/ }),
    ).toHaveLength(1);
    const link = screen.getByRole("link", { name: /existing/ });
    expect(within(link).queryByRole("button")).not.toBeInTheDocument();
    expect(link).toHaveAttribute("href", "https://example.org/");
  });
  it("unknown_source_and_unsafe_url_are_not_actionable", async () => {
    const unknown = "c".repeat(64) + ":unknown";
    render(
      <Scope
        messages={[
          message(`unknown [${unknown}], [unsafe](javascript:alert)`, [
            { ...payload, sources: [] },
          ]),
        ]}
      />,
    );
    expect(await screen.findByText(new RegExp(unknown))).toBeVisible();
    expect(
      screen.queryByRole("button", { name: /查看来源/ }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
    expect(document.querySelector('a[href^="javascript:"]')).toBeNull();
  });
  it("reads real external source identity when assistant messages are joined", async () => {
    const joined = message(
      `answer [${first.sourceId}]`,
      [payload],
      "joined-UI",
    );
    bindExternalStoreMessage(joined, [
      { id: "process-AI", type: "ai" },
      { id: "actual-AI", type: "ai" },
    ]);
    bindExternalStoreMessage(joined.content[0], {
      id: "actual-AI",
      role: "assistant",
    });
    render(<Scope messages={[joined]} />);
    expect(
      await screen.findByRole("button", { name: /查看来源.*Doc A/ }),
    ).toBeVisible();
  });
  it("sources from another message are never actionable", async () => {
    render(
      <Scope
        messages={[
          message(`answer [${first.sourceId}]`, [payload], "another-AI"),
        ]}
      />,
    );
    expect(await screen.findByText(new RegExp(first.sourceId))).toBeVisible();
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
  });
  it("old citations are safe display only in explicitly read-only history", async () => {
    const safe = {
      knowledgeBaseId: first.knowledgeBaseId,
      knowledgeBaseName: first.knowledgeBaseName,
      documentId: first.documentId,
      documentName: first.documentName,
      versionId: first.versionId,
      pointId: first.pointId,
      pointKind: first.pointKind,
      pageIndex: first.pageIndex,
      pageRange: first.pageRange,
      excerpt: first.excerpt,
      hasVisual: first.hasVisual,
      retrievalBranches: first.retrievalBranches,
    };
    const legacy = {
      schemaVersion: 1,
      taskToolCallId: "old-task",
      snapshotId: first.snapshotId,
      citations: [{ ...safe, evidenceId: "E1" }],
    };
    const old = message(
      "historic answer [E1]",
      [legacy],
      "old-AI",
      "knowledge_citations",
    );
    const view = render(<Scope messages={[old]} />);
    expect(await screen.findByText("historic answer [E1]")).toBeVisible();
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
    view.rerender(<Scope messages={[old]} historyReadOnly />);
    expect(
      await screen.findByRole("button", { name: /查看来源.*Doc A/ }),
    ).toBeVisible();
    expect(screen.getByRole("article", { name: "Doc A" })).toBeVisible();
    expect(
      screen.queryByText(/无法验证|正在验证|研究已停止/),
    ).not.toBeInTheDocument();
  });
  it("optional enhancement can be removed without hiding original answer or task", async () => {
    const original = message(`original [${first.sourceId}]`);
    render(<Scope messages={[original]} enabled={false} />);
    expect(await screen.findByText(new RegExp(first.sourceId))).toBeVisible();
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
  });
});
