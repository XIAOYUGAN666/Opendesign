import { render, screen } from "@testing-library/react";

import ChatLayout from "@/app/(chat)/layout";

describe("Chat route layout", () => {
  test("renders conversation and artifact slots side by side", () => {
    render(
      <ChatLayout artifact={<aside>Artifact slot</aside>}>
        <section>Conversation slot</section>
      </ChatLayout>,
    );

    expect(screen.getByText("Conversation slot")).toBeInTheDocument();
    expect(screen.getByText("Artifact slot")).toBeInTheDocument();
    expect(
      screen.getByRole("separator", { name: "调整对话与产物区域宽度" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(document.querySelector("[data-remembered-width]")).toBeNull();
    expect(document.querySelector('[data-layout="overlay"]')).toBeNull();
  });
});
