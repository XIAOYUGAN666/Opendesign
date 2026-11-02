import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { Toaster, createToastManager } from "@/components/ui/toast";

import { KnowledgePage } from "@/components/knowledge/knowledge-page";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn() }),
  useSearchParams: () => new URLSearchParams("base=invalid"),
}));
jest.mock("@/components/api-server-provider", () => ({
  useApiServerRuntime: () => ({ state: { phase: "failed" }, retry: jest.fn() }),
}));
jest.mock("@/hooks/use-knowledge-catalog", () => ({
  useKnowledgeCatalog: () => ({
    phase: "ready",
    bases: [],
    byId: new Map(),
    error: null,
    reload: jest.fn(),
    createBase: jest.fn(),
    patchBase: jest.fn(),
    deleteBase: jest.fn(),
  }),
}));
jest.mock("@/hooks/use-knowledge-detail", () => ({
  useKnowledgeDetail: () => ({
    phase: "idle",
    base: null,
    error: null,
    reload: jest.fn(),
    loadDocument: jest.fn(),
    deleteDocument: jest.fn(),
  }),
}));
jest.mock("@/hooks/use-knowledge-ingestions", () => ({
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
