import { AppShell } from "@/app/_shell/app-shell";
import { render, screen } from "@testing-library/react";

describe("AppShell", () => {
  it("renders Next layout children without router history controls", () => {
    render(
      <AppShell>
        <div>Workbench child</div>
      </AppShell>,
    );

    expect(screen.getByText("Workbench child")).toBeInTheDocument();
    expect(screen.getByText("Chat")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "后退" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "前进" }),
    ).not.toBeInTheDocument();
  });
});
