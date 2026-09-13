import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { DocumentTable } from "@/components/knowledge/detail/document-table";
import type {
  KnowledgeDocumentDetail,
  KnowledgeDocumentSummary,
} from "@/lib/api-server/knowledge-contract";

const timestamp = "2026-09-12T00:00:00Z";
const document: KnowledgeDocumentSummary = {
  id: "11111111-1111-4111-8111-111111111111",
  knowledgeBaseId: "22222222-2222-4222-8222-222222222222",
  sourceKind: "local_file",
  displayName: "synthetic-document.pdf",
  displayUrl: null,
  currentVersionId: "33333333-3333-4333-8333-333333333333",
  state: "active",
  createdAt: timestamp,
  updatedAt: timestamp,
};

test("loads the selected document and reports normalized block, chunk and vector counts", async () => {
  const user = userEvent.setup();
  const detail: KnowledgeDocumentDetail = {
    ...document,
    versions: [
      {
        id: document.currentVersionId!,
        versionNumber: 1,
        sourceMimeType: "application/pdf",
        sourceSizeBytes: 2048,
        segmented: true,
        segmentCount: 6,
        blockCount: 12,
        chunkCount: 7,
        pointCount: 7,
        publishState: "published",
        createdAt: timestamp,
        publishedAt: timestamp,
      },
    ],
  };
  const loadDocument = jest.fn().mockResolvedValue(detail);

  render(
    <DocumentTable
      documents={[document]}
      loadDocument={loadDocument}
      deleteDocument={jest.fn()}
    />,
  );
  await user.click(screen.getByRole("button", { name: "查看详情" }));

  expect(
    await screen.findByText("12 块 · 7 分块 · 7 向量"),
  ).toBeInTheDocument();
  expect(screen.getByText("版本 1")).toBeInTheDocument();
  expect(loadDocument).toHaveBeenCalledWith(document.id);
});
