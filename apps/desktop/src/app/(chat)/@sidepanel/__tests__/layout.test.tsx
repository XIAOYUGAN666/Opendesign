import { render, screen } from "@testing-library/react";
import SidePanelLayout from "@/app/(chat)/@sidepanel/layout";
import { SidePanelProvider } from "@/features/chat/components/sidepanel/sidepanel-context";
test("side panel uses the shared tab bar with no task tab until selected", () => {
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
  expect(screen.getByRole("tablist", { name: "右侧栏" })).toBeVisible();
  expect(screen.queryByRole("tab")).not.toBeInTheDocument();
});
