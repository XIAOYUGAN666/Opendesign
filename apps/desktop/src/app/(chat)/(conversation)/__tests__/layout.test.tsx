import { render, screen } from "@testing-library/react";

import ConversationLayout from "@/app/(chat)/(conversation)/layout";

describe("Conversation route layout", () => {
  test("provides a full-height conversation region and header", () => {
    render(
      <ConversationLayout>
        <div>Conversation child</div>
      </ConversationLayout>,
    );

    expect(screen.getByRole("region", { name: "对话区域" })).toContainElement(
      screen.getByRole("heading", { name: "Chat" }),
    );
    expect(screen.getByText("Conversation child")).toBeInTheDocument();
  });
});
