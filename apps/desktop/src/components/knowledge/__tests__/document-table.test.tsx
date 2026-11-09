import {
  fireEvent,
  render,
  screen,
  within,
  waitFor,
} from "@testing-library/react";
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
  indexCoverage: "complete",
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
afterEach(() => sessionStorage.clear());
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

test("distinguishes an empty library from a search with no matching documents", () => {
  const actions = props();
  const { rerender } = render(<DocumentTable {...actions} documents={[]} />);
  expect(screen.getByText("暂无文档")).toBeInTheDocument();
  rerender(<DocumentTable {...actions} />);
  fireEvent.change(screen.getByRole("textbox", { name: "搜索库内文档" }), {
    target: { value: "unmatched" },
  });
  expect(screen.getByText("没有符合条件的文档")).toBeInTheDocument();
  expect(screen.queryByText("暂无文档")).not.toBeInTheDocument();
});

test.each([
  ["mineru_processing", "处理中", "取消"],
  ["retryable_failed", "处理失败", "重试"],
])(
  "%s retains the server stage and its actual action",
  (stage, label, action) => {
    const actions = props();
    render(
      <DocumentTable
        {...actions}
        documents={[
          {
            ...document,
            currentVersionId: null,
            latestIngestion: {
              id: "44444444-4444-4444-8444-444444444444",
              stage,
              progress: 42,
            } as NonNullable<KnowledgeDocumentSummary["latestIngestion"]>,
          },
        ]}
      />,
    );
    expect(screen.getByText(label)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: action })).toBeEnabled();
    expect(screen.getByRole("button", { name: "guide.pdf" })).toBeDisabled();
    expect(screen.queryByText("可用")).not.toBeInTheDocument();
    if (stage === "mineru_processing") {
      expect(
        screen.getByRole("progressbar", { name: "guide.pdf处理进度" }),
      ).toHaveAttribute("aria-valuenow", "42");
    }
  },
);

test("failed rename keeps its editable name across remount and cancel is never a save", async () => {
  const actions = props();
  actions.onPatch.mockRejectedValue(new Error("conflict"));
  const first = render(<DocumentTable {...actions} />);
  async function openRename() {
    fireEvent.click(screen.getByRole("button", { name: "guide.pdf的操作" }));
    fireEvent.click(await screen.findByRole("menuitem", { name: "重命名" }));
  }
  await openRename();
  fireEvent.change(screen.getByRole("textbox", { name: "文档名称" }), {
    target: { value: "retained.pdf" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  expect(await screen.findByText("保存失败，请重试")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "文档名称" })).toHaveValue(
    "retained.pdf",
  );
  first.unmount();
  render(<DocumentTable {...actions} />);
  await openRename();
  expect(screen.getByRole("textbox", { name: "文档名称" })).toHaveValue(
    "retained.pdf",
  );
  fireEvent.click(screen.getByRole("button", { name: "取消" }));
  await waitFor(() =>
    expect(
      screen.queryByRole("dialog", { name: "重命名文档" }),
    ).not.toBeInTheDocument(),
  );
  expect(actions.onPatch).toHaveBeenCalledTimes(1);
});
