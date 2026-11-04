jest.mock("@/components/chat/run-activity-presentation", () => ({
  ChatTranscript: () => null,
  useRunActivityDisclosure: () => ({}),
}));
import { render, screen } from "@testing-library/react";
import Page from "@/app/(chat)/@sidepanel/page";
import { SidePanelProvider } from "@/components/chat/sidepanel/sidepanel-context";
test("unselected sidebar explains the main header entry", () => {
  render(
    <SidePanelProvider>
      <Page />
    </SidePanelProvider>,
  );
  expect(screen.getByText("尚未选择子智能体")).toBeVisible();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});
