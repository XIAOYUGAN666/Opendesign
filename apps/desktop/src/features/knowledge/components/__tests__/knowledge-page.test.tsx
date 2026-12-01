import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { Toaster, createToastManager, toast } from "@/components/ui/toast";

import { KnowledgePage } from "@/features/knowledge/components/knowledge-page";
import type { KnowledgeBaseSummary } from "@/features/knowledge/knowledge-contract";

const mockCreateBase = jest.fn();
const mockBases: KnowledgeBaseSummary[] = [];
let mockCatalogPhase = "ready";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn() }),
  useSearchParams: () => new URLSearchParams("base=invalid"),
}));
jest.mock("@/lib/backend/lifecycle/api-server-provider", () => ({
  useApiServerRuntime: () => ({ state: { phase: "failed" }, retry: jest.fn() }),
}));
jest.mock("@/lib/backend/lifecycle/agent-runtime", () => ({
  useOptionalAgentServerRuntime: () => undefined,
}));
jest.mock("@/features/knowledge/hooks/use-knowledge-catalog", () => ({
  useKnowledgeCatalog: () => ({
    phase: mockCatalogPhase,
    bases: mockBases,
    byId: new Map(),
    error: null,
    reload: jest.fn(),
    createBase: mockCreateBase,
    patchBase: jest.fn(),
    deleteBase: jest.fn(),
  }),
}));

afterEach(() => {
  jest.restoreAllMocks();
  sessionStorage.clear();
  mockBases.length = 0;
  mockCatalogPhase = "ready";
});

test("catalog read failure never masquerades as an empty library", () => {
  mockCatalogPhase = "unavailable";
  render(<KnowledgePage />);
  expect(
    screen.getByRole("button", { name: "读取失败，重试" }),
  ).toBeInTheDocument();
  expect(screen.queryByText("还没有知识库")).not.toBeInTheDocument();
});

test("an unmatched catalog search explains its actual empty result", () => {
  mockBases.push({
    id: "11111111-1111-4111-8111-111111111111",
    name: "结构资料",
    description: null,
    sortOrder: 0,
    state: "active",
    documentCount: 1,
    processingCount: 0,
    failedCount: 0,
    createdAt: "2026-11-02T00:00:00Z",
    updatedAt: "2026-11-02T00:00:00Z",
  });
  render(<KnowledgePage />);
  fireEvent.change(screen.getByRole("textbox", { name: "搜索知识库" }), {
    target: { value: "unmatched" },
  });
  expect(screen.getByText("没有匹配的知识库")).toBeInTheDocument();
  expect(screen.queryByText("还没有知识库")).not.toBeInTheDocument();
});
jest.mock("@/features/knowledge/hooks/use-knowledge-detail", () => ({
  useKnowledgeDetail: () => ({
    phase: "idle",
    base: null,
    error: null,
    reload: jest.fn(),
    loadDocument: jest.fn(),
    deleteDocument: jest.fn(),
  }),
}));
jest.mock("@/features/knowledge/hooks/use-knowledge-ingestions", () => ({
  useKnowledgeIngestions: () => ({
    jobs: [],
    byId: new Map(),
    upsert: jest.fn(),
    cancel: jest.fn(),
    pendingById: new Set(),
    retry: jest.fn(),
  }),
}));

test("treats an invalid base query as no selection and never exposes drag intake", () => {
  render(<KnowledgePage />);
  expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
  expect(screen.getByText("全部知识库")).toBeInTheDocument();
  expect(screen.queryByText(/拖放/u)).not.toBeInTheDocument();
  expect(screen.getByText("还没有知识库")).toBeInTheDocument();
});

test("a library command updates its loading notification only after confirmed completion", async () => {
  let finish!: () => void;
  mockCreateBase.mockImplementationOnce(
    () =>
      new Promise<void>((resolve) => {
        finish = resolve;
      }),
  );
  const add = jest.spyOn(toast, "add").mockReturnValue("notification");
  const update = jest.spyOn(toast, "update").mockImplementation(() => {});
  render(<KnowledgePage />);
  fireEvent.click(screen.getByRole("button", { name: "新建知识库" }));
  fireEvent.change(screen.getByRole("textbox", { name: "名称" }), {
    target: { value: "结构资料" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  expect(add).toHaveBeenCalledWith(
    expect.objectContaining({ type: "loading", timeout: 0 }),
  );
  expect(update).not.toHaveBeenCalled();
  const id = add.mock.calls[0][0].id;
  finish();
  await waitFor(() =>
    expect(update).toHaveBeenCalledWith(
      id,
      expect.objectContaining({
        type: "success",
        timeout: undefined,
      }),
    ),
  );
});

test("failed library command keeps feedback persistent and retains the editable draft", async () => {
  mockCreateBase.mockRejectedValueOnce(new Error("unavailable"));
  const add = jest.spyOn(toast, "add").mockReturnValue("notification");
  const update = jest.spyOn(toast, "update").mockImplementation(() => {});
  render(<KnowledgePage />);
  fireEvent.click(screen.getByRole("button", { name: "新建知识库" }));
  fireEvent.change(screen.getByRole("textbox", { name: "名称" }), {
    target: { value: "结构资料草稿" },
  });
  fireEvent.click(screen.getByRole("button", { name: "保存" }));
  expect(await screen.findByText("保存失败，请重试")).toBeInTheDocument();
  expect(update).toHaveBeenCalledWith(
    add.mock.calls[0][0].id,
    expect.objectContaining({ type: "error", timeout: 0 }),
  );
  expect(screen.getByRole("textbox", { name: "名称" })).toHaveValue(
    "结构资料草稿",
  );
  expect(update.mock.calls.some(([, value]) => value.type === "success")).toBe(
    false,
  );
});

test("updates only matching feedback id", async () => {
  const manager = createToastManager();
  const { container } = render(
    <Toaster toastManager={manager}>
      <button
        onClick={() => {
          for (const id of ["A", "B", "C"])
            manager.add({
              id,
              title: `Pending ${id}`,
              type: "loading",
              timeout: 0,
            });
        }}
      >
        Start
      </button>
      <button
        onClick={() =>
          manager.update("A", { title: "Saved A", type: "success" })
        }
      >
        Finish A
      </button>
    </Toaster>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Start" }));
  await waitFor(() =>
    expect(document.querySelectorAll("[data-operation-id]")).toHaveLength(3),
  );
  expect(
    [...document.querySelectorAll("[data-operation-id]")].map((node) =>
      node.getAttribute("data-operation-id"),
    ),
  ).toEqual(["C", "B", "A"]);
  fireEvent.click(screen.getByRole("button", { name: "Finish A" }));
  await waitFor(() => expect(screen.getByText("Saved A")).toBeInTheDocument());
  expect(screen.getByText("Pending B")).toBeInTheDocument();
  expect(screen.getByText("Pending C")).toBeInTheDocument();
  expect(container).toBeInTheDocument();
});
