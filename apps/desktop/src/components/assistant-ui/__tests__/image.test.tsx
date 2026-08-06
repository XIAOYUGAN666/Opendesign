import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Image, ImageFilename, ImageRoot } from "../image";

describe("Image Component", () => {
  it("renders null when no src or image prop is provided", () => {
    const { container } = render(<Image />);
    expect(container.firstChild).toBeNull();
  });

  it("renders ImagePreview and ImageFilename correctly", () => {
    render(
      <Image
        src="https://example.com/test.png"
        alt="Test Image"
        filename="test.png"
      />
    );

    const img = screen.getByRole("img");
    expect(img).toHaveAttribute("src", "https://example.com/test.png");
    expect(img).toHaveAttribute("alt", "Test Image");
    expect(screen.getByText("test.png")).toBeInTheDocument();
  });

  it("applies variant and size classes", () => {
    const { container } = render(
      <ImageRoot variant="muted" size="lg" data-testid="image-root">
        Content
      </ImageRoot>
    );

    const root = container.firstChild as HTMLElement;
    expect(root).toHaveClass("bg-muted/50");
    expect(root).toHaveClass("max-w-[512px]");
  });

  it("does not render ImageFilename when filename is empty", () => {
    const { container } = render(<ImageFilename />);
    expect(container.firstChild).toBeNull();
  });
});
