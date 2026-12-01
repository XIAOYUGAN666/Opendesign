jest.mock("@/features/chat/components/run-activity-presentation", () => ({
  ChatTranscript: () => null,
  useRunActivityDisclosure: () => ({}),
}));
import { render, screen } from "@testing-library/react";
import DefaultSidePanel from "@/app/(chat)/@sidepanel/default";
import Page from "@/app/(chat)/@sidepanel/page";
import { SidePanelProvider } from "@/features/chat/components/sidepanel/sidepanel-context";
test("unselected sidebar explains the main header entry", () => {
  render(
    <SidePanelProvider>
      <Page />
    </SidePanelProvider>,
  );
  expect(screen.getByText("尚未选择子智能体")).toBeVisible();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});

test("an unmatched slot renders nothing on a full page load", () => {
  const { container } = render(<DefaultSidePanel />);
  expect(container).toBeEmptyDOMElement();
});
