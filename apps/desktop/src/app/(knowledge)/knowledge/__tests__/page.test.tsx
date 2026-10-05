import { render, screen } from "@testing-library/react";

import KnowledgeRoute from "@/app/(knowledge)/knowledge/page";

jest.mock("@/components/knowledge/knowledge-page", () => ({
  KnowledgePage: () => <div>知识库页面</div>,
}));

test("renders the static knowledge route through its client boundary", () => {
  render(<KnowledgeRoute />);
  expect(screen.getByText("知识库页面")).toBeInTheDocument();
});
