import { fireEvent, render, screen, within } from "@testing-library/react";
import { DocumentTable } from "@/components/knowledge/detail/document-table";
import type { KnowledgeDocumentSummary } from "@/lib/api-server/knowledge-contract";
beforeAll(() =>
  Object.defineProperty(window, "PointerEvent", {
    value: MouseEvent,
    configurable: true,
  }),
);
const document: KnowledgeDocumentSummary = {
  id: "11111111-1111-4111-8111-111111111111",
  knowledgeBaseId: "22222222-2222-4222-8222-222222222222",
  displayName: "guide.pdf",
  sourceKind: "local_file",
  state: "active",
  enabled: true,
  revision: 1,
  chunkCount: 8,
  sourceMimeType: "application/pdf",
  currentVersionId: "33333333-3333-4333-8333-333333333333",
  createdAt: "2026-11-02T00:00:00Z",
  updatedAt: "2026-11-02T00:00:00Z",
};
function props() {
  return {
    title: "Library",
    documents: [document],
    onBack: jest.fn(),
    headerMenu: null,
    sourceAction: null,
    onOpen: jest.fn(),
    onPatch: jest.fn(async () => undefined),
    onDelete: jest.fn(async () => undefined),
    onDownload: jest.fn(async () => undefined),
    onBatch: jest.fn(async () => undefined),
    onInfo: jest.fn(),
    onCancel: jest.fn(async () => undefined),
    onRetry: jest.fn(async () => undefined),
  };
}
test("selects document targets and exposes only requested batch actions", async () => {
  const actions = props();
  render(<DocumentTable {...actions} />);
  expect(
    screen.getByRole("columnheader", { name: /上传时间/ }),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox", { name: "选择 guide.pdf" }));
  const bar = screen.getByRole("toolbar", { name: "文档批量操作" });
  fireEvent.click(within(bar).getByRole("button", { name: "禁用" }));
  expect(actions.onBatch).toHaveBeenCalledWith({
    action: "disable",
    targets: [{ documentId: document.id, expectedRevision: 1 }],
  });
});
test("keeps MIME icon after rename and opens document information separately", () => {
  const actions = props();
  render(
    <DocumentTable
      {...actions}
      documents={[{ ...document, displayName: "Renamed.xlsx" }]}
    />,
  );
  expect(
    screen.getByRole("button", { name: "Renamed.xlsx" }).querySelector("img"),
  ).toHaveAttribute("src", "/file-icons/file_type_pdf.svg");
  fireEvent.click(screen.getByRole("button", { name: "Renamed.xlsx" }));
  expect(actions.onOpen).toHaveBeenCalledWith(document.id);
});
