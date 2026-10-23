import { render, screen } from "@testing-library/react";

import KnowledgeLayout from "@/app/(knowledge)/layout";

test("knowledge route owns a non-chat workspace region", () => {
  render(
    <KnowledgeLayout>
      <div>内容</div>
    </KnowledgeLayout>,
  );
  expect(screen.getByRole("region", { name: "知识库项目" })).toHaveTextContent(
    "内容",
  );
});
