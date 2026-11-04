import { render, screen } from "@testing-library/react";
import SidePanelLayout from "@/app/(chat)/@sidepanel/layout";
import { SidePanelProvider } from "@/components/chat/sidepanel/sidepanel-context";
test("side panel has one readonly title and no selector or tab", () => {
  render(
    <SidePanelProvider>
      <SidePanelLayout>
        <p>history</p>
      </SidePanelLayout>
    </SidePanelProvider>,
  );
  expect(
    screen.getByRole("complementary", { name: "子智能体会话" }),
  ).toContainElement(screen.getByText("history"));
  expect(screen.getByText("只读")).toBeVisible();
  expect(screen.queryByRole("tab")).not.toBeInTheDocument();
});
