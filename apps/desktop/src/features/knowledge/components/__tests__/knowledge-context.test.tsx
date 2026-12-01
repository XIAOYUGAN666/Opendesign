import { render, screen } from "@testing-library/react";
import {
  findKnowledgeSourceStatus,
  KnowledgeContextView,
  parseKnowledgeContext,
} from "@/features/knowledge/components/knowledge-context";
import type { KnowledgeContext } from "@/features/chat/generated/presentation-contract";

const locator = {
  blockId: "6fc66cfb-a228-4567-a18d-653fe197b52f",
  canonicalRevisionId: "7ee98712-4629-4a88-ab40-f556097c327f",
  location: { kind: "page", physicalPage: 24, printedLabel: "18" },
} as const;

const context: KnowledgeContext = {
  kind: "knowledge_context",
  status: "partial",
  answer: "可确认手册中的公式。",
  requirements: ["适用于指定荷载条件"],
  citations: [locator],
  quotes: [{ locator, text: "E = F / A" }],
  gaps: ["visual_budget_exhausted"],
};

test("renders sources, conditions, gaps and revoked state", () => {
  const { rerender } = render(<KnowledgeContextView context={context} />);
  expect(screen.getByText("部分证据已核验")).toBeInTheDocument();
  expect(screen.getByText("原文第 18 页（文件第 24 页）")).toBeInTheDocument();
  expect(screen.getByText("适用于指定荷载条件")).toBeInTheDocument();
  expect(screen.getByText("E = F / A")).toBeInTheDocument();
  expect(screen.getByText("仍有图像需要继续核对")).toBeInTheDocument();

  rerender(<KnowledgeContextView context={context} sourceStatus="revoked" />);
  expect(screen.getByText("证据已撤销")).toBeInTheDocument();
  expect(screen.queryByText("E = F / A")).not.toBeInTheDocument();
});

test("does not expose internal JSON, opaque identifiers or local paths", () => {
  expect(parseKnowledgeContext(JSON.stringify(context))).toEqual(context);
  expect(
    parseKnowledgeContext({ ...context, localPath: "D:\\private.pdf" }),
  ).toBeNull();
  render(
    <KnowledgeContextView
      context={{
        ...context,
        answer: `D:\\secret\\report.pdf\n引用 ${locator.blockId}`,
      }}
    />,
  );
  expect(
    screen.queryByText(/secret|canonicalRevisionId|6fc66cfb/),
  ).not.toBeInTheDocument();
});

test("uses the latest valid review for this native task call", () => {
  const messages = [
    {
      response_metadata: {
        knowledge_source_review: [
          { taskToolCallId: "task-1", status: "verified" },
        ],
      },
    },
    {
      response_metadata: {
        knowledge_source_review: [
          { taskToolCallId: "task-1", status: "revoked" },
        ],
      },
    },
    {
      response_metadata: {
        knowledge_source_review: [
          { taskToolCallId: "task-2", status: "verified" },
        ],
      },
    },
  ];
  expect(findKnowledgeSourceStatus(messages, "task-1")).toBe("revoked");
  expect(findKnowledgeSourceStatus(messages, "task-2")).toBe("verified");
});
