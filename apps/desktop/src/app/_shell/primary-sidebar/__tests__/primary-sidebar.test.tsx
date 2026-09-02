import { render, screen } from "@testing-library/react";

import { PrimarySidebar } from "@/app/_shell/primary-sidebar/primary-sidebar";

describe("PrimarySidebar", () => {
  test("uses the standard shadcn sidebar surface tokens", () => {
    render(
      <PrimarySidebar
        collapsed={false}
        header={<div>Header slot</div>}
        navigation={<div>Navigation slot</div>}
        content={<div>Content slot</div>}
      />,
    );

    expect(screen.getByRole("navigation", { name: "主导航" })).toHaveClass(
      "border-sidebar-border",
      "bg-sidebar",
      "text-sidebar-foreground",
    );
  });

  test("renders its explicit slots in stable product order", () => {
    render(
      <PrimarySidebar
        collapsed={false}
        header={<div>Header slot</div>}
        navigation={<div>Navigation slot</div>}
        content={<div>Content slot</div>}
        footer={<div>Footer slot</div>}
      />,
    );

    const labels = [
      "Header slot",
      "Navigation slot",
      "Content slot",
      "Footer slot",
    ];
    const elements = labels.map((label) => screen.getByText(label));

    expect(
      elements.every((element, index) => {
        const next = elements[index + 1];
        return (
          !next ||
          Boolean(
            element.compareDocumentPosition(next) &
            Node.DOCUMENT_POSITION_FOLLOWING,
          )
        );
      }),
    ).toBe(true);
  });

  test("omits the optional footer without inventing an empty region", () => {
    render(
      <PrimarySidebar
        collapsed
        header={<div>Header slot</div>}
        navigation={<div>Navigation slot</div>}
        content={<div>Content slot</div>}
      />,
    );

    expect(screen.queryByTestId("primary-sidebar-footer")).toBeNull();
  });
});
