import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

jest.mock("@assistant-ui/react", () => ({
  makeAssistantDataUI: () => () => null,
  useAuiState: () => "final-1",
}));

import {
  KnowledgeCitationCards,
  KnowledgeCitationTextNodes,
  knowledgeCitationDomId,
} from "@/components/chat/knowledge-citation-text";
import type { KnowledgeCitationsV1 } from "@/lib/agent-server/knowledge-research-contract";

const data: KnowledgeCitationsV1 = {
  schemaVersion: 1,
  taskToolCallId: "task-1",
  snapshotId: "a".repeat(64),
  citations: [
    {
      evidenceId: "E1",
      knowledgeBaseId: "00000000-0000-0000-0000-000000000001",
      knowledgeBaseName: "工程知识库",
      documentId: "00000000-0000-0000-0000-000000000002",
      documentName: "设计规范",
      versionId: "00000000-0000-0000-0000-000000000003",
      pointId: "00000000-0000-0000-0000-000000000004",
      pointKind: "text",
      pageIndex: 0,
      excerpt: "安全摘录",
      retrievalBranches: ["text_dense"],
      hasVisual: false,
    },
  ],
};

describe("knowledge citations", () => {
  it("renders safe evidence cards with stable same-message focus targets", () => {
    render(<KnowledgeCitationCards messageId="final-1" data={data} />);
    const card = screen.getByRole("article", { name: /E1.*设计规范/ });
    expect(card).toHaveAttribute(
      "id",
      knowledgeCitationDomId("final-1", "task-1", "E1"),
    );
    expect(screen.getByText("安全摘录")).toBeInTheDocument();
    expect(screen.getByText(/text_dense/)).toBeInTheDocument();
    expect(
      screen.queryByText(/dataBase64|raw score|assetPath/),
    ).not.toBeInTheDocument();
  });

  it("renders the full page span of merged source evidence", () => {
    const merged: KnowledgeCitationsV1 = {
      ...data,
      citations: [{ ...data.citations[0], pageIndex: 8, pageRange: [8, 9] }],
    };

    render(<KnowledgeCitationCards messageId="final-1" data={merged} />);

    expect(screen.getByText(/第 9 至 10 页/)).toBeInTheDocument();
  });

  it("links only validated citation tokens to same-message cards", async () => {
    const user = userEvent.setup();
    const scrollIntoView = jest.fn();
    render(
      <>
        <KnowledgeCitationTextNodes messageId="final-1" data={data}>
          Conclusion [E1], but [E2] is unverified.
        </KnowledgeCitationTextNodes>
        <KnowledgeCitationCards messageId="final-1" data={data} />
      </>,
    );
    const card = screen.getByRole("article", { name: /E1.*设计规范/ });
    Object.defineProperty(card, "scrollIntoView", {
      configurable: true,
      value: scrollIntoView,
    });
    await user.click(screen.getByRole("button", { name: /E1.*设计规范/ }));
    expect(scrollIntoView).toHaveBeenCalledTimes(1);
    expect(card).toHaveFocus();
    expect(
      screen.queryByRole("button", { name: /E2/ }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(/\[E2\] is unverified/)).toBeInTheDocument();
  });

  it("links repeated occurrences to one validated evidence card", async () => {
    const user = userEvent.setup();
    render(
      <>
        <KnowledgeCitationTextNodes messageId="final-1" data={data}>
          First claim [E1]. Second claim [E1].
        </KnowledgeCitationTextNodes>
        <KnowledgeCitationCards messageId="final-1" data={data} />
      </>,
    );
    const buttons = screen.getAllByRole("button", { name: /E1.*设计规范/ });
    expect(buttons).toHaveLength(2);
    const card = screen.getByRole("article", { name: /E1.*设计规范/ });
    await user.click(buttons[1]);
    expect(card).toHaveFocus();
    expect(
      screen.getAllByRole("article", { name: /E1.*设计规范/ }),
    ).toHaveLength(1);
  });
});
