import { render, screen } from "@testing-library/react";

import { ConversationHeader } from "@/components/chat/conversation/conversation-header";

describe("ConversationHeader", () => {
  test("renders the Chat heading without artifact controls", () => {
    render(<ConversationHeader />);

    expect(screen.getByRole("banner")).toContainElement(
      screen.getByRole("heading", { name: "Chat" }),
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
