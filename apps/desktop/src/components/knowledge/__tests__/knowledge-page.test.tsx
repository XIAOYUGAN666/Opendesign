import { render, screen } from "@testing-library/react";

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
    confirm: jest.fn(),
    retry: jest.fn(),
  }),
}));

test("treats an invalid base query as no selection and never exposes drag intake", () => {
  render(<KnowledgePage />);
  expect(screen.getByRole("heading", { name: "知识库" })).toBeInTheDocument();
  expect(screen.getByText("还没有知识库")).toBeInTheDocument();
  expect(screen.queryByText(/拖放/u)).not.toBeInTheDocument();
});
