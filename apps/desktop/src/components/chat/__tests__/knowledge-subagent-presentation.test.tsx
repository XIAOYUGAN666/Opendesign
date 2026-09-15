import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { KnowledgeSubagentPresentation } from "@/components/chat/knowledge-subagent-presentation";

describe("KnowledgeSubagentPresentation", () => {
  it("labels the child as a subagent with an accessible disclosure", async () => {
    const user = userEvent.setup();
    render(
      <KnowledgeSubagentPresentation
        status="running"
        phase="正在检索知识库"
        elapsed="2 秒"
        evidenceCount={0}
        childSteps={["search_knowledge 正在运行"]}
      />,
    );
    expect(screen.getByText("知识库研究员 · 子代理")).toBeInTheDocument();
    expect(screen.getByText("正在检索知识库")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /知识库研究员/ }));
    expect(screen.getByText("search_knowledge 正在运行")).toBeInTheDocument();
  });

  it("shows no-evidence and failure states without a raw result dump", () => {
    const { rerender } = render(
      <KnowledgeSubagentPresentation
        status="complete"
        phase="未找到可引用证据"
        evidenceCount={0}
        childSteps={[]}
      />,
    );
    expect(screen.getByText("未找到可引用证据")).toBeInTheDocument();
    rerender(
      <KnowledgeSubagentPresentation
        status="error"
        phase="检索失败"
        evidenceCount={0}
        childSteps={[]}
      />,
    );
    expect(screen.getByText("检索失败")).toBeInTheDocument();
    expect(
      screen.queryByText(/Authorization|dataBase64/),
    ).not.toBeInTheDocument();
  });
});
