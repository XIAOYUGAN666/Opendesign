import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SourcePreview } from "@/features/knowledge/components/reader/source-preview";
import { StructuredSourcePreview } from "@/features/knowledge/components/reader/structured-source-preview";
import type { KnowledgeClient } from "@/features/knowledge/knowledge-client";
import { ChunkList } from "@/features/knowledge/components/reader/chunk-list";
import type { KnowledgeChunkPage } from "@/features/knowledge/knowledge-contract";

const mockGetDocument = jest.fn();
jest.mock("pdfjs-dist", () => ({
  GlobalWorkerOptions: {},
  getDocument: (...args: unknown[]) => mockGetDocument(...args),
}));
const id = "11111111-1111-4111-8111-111111111111";
test("a sheet citation opens the original revision at the server-located source block", async () => {
  const location = {
    kind: "sheet",
    sheetName: "材料",
    cellRange: "B2:D2",
  } as const;
  const getSourcePage = jest.fn(async () => ({
    versionId: id,
    page: 2,
    pages: 3,
    pageSize: 20,
    locatedChunkId: id,
    items: [
      {
        chunkId: id,
        versionId: id,
        revision: 1,
        enabled: true,
        origin: "parsed",
        pointKind: "text_chunk",
        location,
        content: { kind: "text_chunk", text: "原表数据" },
      },
    ],
  }));
  const sourceClient = {
    getKnowledgePreview: jest.fn(async () => ({
      status: "unavailable",
      kind: "none",
    })),
    getSourcePage,
  } as unknown as KnowledgeClient;
  const rendered = render(
    <SourcePreview
      client={sourceClient}
      baseId={id}
      documentId={id}
      versionId={id}
      links={[]}
      locations={[location]}
      onDownload={jest.fn()}
    />,
  );
  expect(await screen.findByText("原表数据")).toBeInTheDocument();
  expect(getSourcePage.mock.calls[0]).toEqual([
    id,
    id,
    id,
    new URLSearchParams({ pageSize: "20", focus: JSON.stringify(location) }),
    expect.any(AbortSignal),
  ]);
  expect(
    rendered.container.querySelector("[data-evidence-anchor]"),
  ).toHaveTextContent("工作表 材料 · B2:D2");
});
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}
function pdf(pages: number) {
  const cancel = jest.fn();
  return {
    numPages: pages,
    cancel,
    getPage: jest.fn(async () => ({
      getViewport: ({ scale }: { scale: number }) => ({
        width: 595 * scale,
        height: 842 * scale,
      }),
      render: jest.fn(() => ({
        promise: new Promise<void>(() => undefined),
        cancel,
      })),
    })),
  };
}
const client = {
  getKnowledgePreview: jest.fn(async () => ({
    status: "ready",
    kind: "pdf",
    assetId: id,
    pageCount: 3,
  })),
  getKnowledgeAssetRequest: jest.fn(() => ({
    url: "http://127.0.0.1:8124/scoped-asset",
    headers: {},
  })),
} as unknown as KnowledgeClient;
beforeAll(() => {
  window.PointerEvent = MouseEvent as typeof PointerEvent;
  Object.defineProperty(globalThis, "ResizeObserver", {
    configurable: true,
    value: class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  });
  window.matchMedia = jest.fn().mockReturnValue({
    matches: false,
    addEventListener: jest.fn(),
    removeEventListener: jest.fn(),
  });
  Object.defineProperty(globalThis, "IntersectionObserver", {
    configurable: true,
    value: class {
      callback: IntersectionObserverCallback;
      constructor(callback: IntersectionObserverCallback) {
        this.callback = callback;
      }
      observe(target: Element) {
        this.callback(
          [{ target, isIntersecting: true } as IntersectionObserverEntry],
          this as unknown as IntersectionObserver,
        );
      }
      disconnect() {}
    },
  });
  Element.prototype.scrollIntoView = jest.fn();
});
beforeEach(() => {
  mockGetDocument.mockReset();
});

test("a cited PDF block selects the matching block ID when another block shares its page", async () => {
  const expected = "22222222-2222-4222-8222-222222222222";
  const location = { kind: "page", physicalPage: 9 } as const;
  const getSourcePage = jest.fn(async () => ({
    versionId: id,
    page: 2,
    pages: 3,
    pageSize: 20,
    locatedChunkId: id,
    items: [id, expected].map((chunkId) => ({
      chunkId,
      versionId: id,
      revision: 1,
      enabled: true,
      origin: "parsed",
      pointKind: "text_chunk",
      location,
      content: {
        kind: "text_chunk",
        text: chunkId === expected ? "表 2.1" : "同页标题",
      },
    })),
  }));
  const rendered = render(
    <StructuredSourcePreview
      client={{ getSourcePage } as unknown as KnowledgeClient}
      baseId={id}
      documentId={id}
      versionId={id}
      focus={location}
      expectedBlockId={expected}
      onDownload={jest.fn()}
    />,
  );
  expect(await screen.findByText("表 2.1")).toBeVisible();
  expect(
    rendered.container.querySelector("[data-evidence-anchor]"),
  ).toHaveTextContent("表 2.1");
});

test("publishing one target preserves other block controls and selection", async () => {
  const secondId = "22222222-2222-4222-8222-222222222222";
  const page: KnowledgeChunkPage = {
    knowledgeBaseId: id,
    documentId: id,
    versionId: id,
    total: 2,
    filteredTotal: 2,
    page: 1,
    pageSize: 20,
    facets: {},
    items: [id, secondId].map((chunkId) => ({
      chunkId,
      versionId: id,
      revision: 1,
      pointKind: "text_chunk",
      location: { kind: "sheet", sheetName: "设计参数", cellRange: "B2:D6" },
      enabled: true,
      content: { kind: "text_chunk", text: chunkId },
      origin: "parsed",
    })),
  };
  const props = {
    client,
    baseId: id,
    documentId: id,
    page,
    compact: false,
    setCompact: jest.fn(),
    onPage: jest.fn(),
    onPageSize: jest.fn(),
    pendingById: new Map<string, unknown>(),
    onBatch: jest.fn(),
    selectionScope: "all",
    onLocate: jest.fn(),
    onEdit: jest.fn(),
    onDelete: jest.fn(),
    onToggle: jest.fn(),
  };
  const { rerender } = render(<ChunkList {...props} />);
  expect(screen.getAllByText("工作表 设计参数 · B2:D6")).toHaveLength(2);
  expect(screen.getAllByRole("button", { name: "定位原文" })[0]).toBeDisabled();
  const secondButton = screen.getAllByRole("button", { name: "编辑" })[1];
  fireEvent.click(
    screen.getByRole("checkbox", { name: `选择分块 ${secondId}` }),
  );
  rerender(
    <ChunkList
      {...props}
      page={{
        ...page,
        versionId: secondId,
        items: page.items.map((row) => ({
          ...row,
          versionId: secondId,
          revision: row.chunkId === id ? 2 : 1,
        })),
      }}
    />,
  );
  await waitFor(() =>
    expect(screen.getAllByRole("button", { name: "编辑" })[1]).toBe(
      secondButton,
    ),
  );
  expect(
    screen.getByRole("checkbox", { name: `选择分块 ${secondId}` }),
  ).toBeChecked();
});

test("full source remains available when selection has no exact bbox", async () => {
  const document = pdf(3),
    destroy = jest.fn();
  mockGetDocument.mockReturnValue({
    promise: Promise.resolve(document),
    destroy,
  });
  const { container, rerender, unmount } = render(
    <SourcePreview
      client={client}
      baseId={id}
      documentId={id}
      versionId={id}
      links={[]}
      onDownload={jest.fn()}
    />,
  );
  await waitFor(() =>
    expect(container.querySelectorAll("[data-page-index]")).toHaveLength(3),
  );
  rerender(
    <SourcePreview
      client={client}
      baseId={id}
      documentId={id}
      versionId={id}
      links={[{ pageIndex: 2 }]}
      onDownload={jest.fn()}
    />,
  );
  container
    .querySelectorAll<HTMLElement>("[data-page-index]")
    .forEach((node, index) => {
      jest.spyOn(node, "getBoundingClientRect").mockReturnValue({
        top: 0,
        bottom: index === 2 ? 900 : -10,
      } as DOMRect);
    });
  fireEvent.scroll(screen.getByLabelText("完整原文预览"));
  await waitFor(() =>
    expect(
      screen.getByRole("combobox", { name: "原文页码" }),
    ).toHaveTextContent("第 3 页"),
  );
  expect(container.querySelectorAll("[data-page-index]")).toHaveLength(3);
  expect(
    container.querySelectorAll("[data-page-index] > span.pointer-events-none"),
  ).toHaveLength(0);
  await waitFor(() => expect(document.getPage).toHaveBeenCalled());
  unmount();
  expect(destroy).toHaveBeenCalledTimes(1);
  expect(document.cancel).toHaveBeenCalled();
});

test("late prior PDF loading cannot replace a new document and is destroyed", async () => {
  const first = deferred<ReturnType<typeof pdf>>(),
    destroy = jest.fn();
  mockGetDocument
    .mockReturnValueOnce({ promise: first.promise, destroy })
    .mockReturnValueOnce({
      promise: Promise.resolve(pdf(2)),
      destroy: jest.fn(),
    });
  const props = {
    client,
    baseId: id,
    documentId: id,
    versionId: id,
    links: [],
    onDownload: jest.fn(),
  };
  const { container, rerender } = render(<SourcePreview {...props} />);
  await waitFor(() => expect(mockGetDocument).toHaveBeenCalledTimes(1));
  rerender(
    <SourcePreview
      {...props}
      documentId="22222222-2222-4222-8222-222222222222"
    />,
  );
  await waitFor(() =>
    expect(container.querySelectorAll("[data-page-index]")).toHaveLength(2),
  );
  first.resolve(pdf(99));
  await waitFor(() => expect(destroy).toHaveBeenCalledTimes(1));
  expect(container.querySelectorAll("[data-page-index]")).toHaveLength(2);
});
