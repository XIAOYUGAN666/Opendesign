import { fireEvent, render, screen } from "@testing-library/react";
import { DesktopExternalLink } from "@/components/desktop-external-link";
import { isTauriWindow, openDesktopUrl } from "@/lib/desktop/window";

jest.mock("@/lib/desktop/window", () => ({
  isTauriWindow: jest.fn(() => true),
  openDesktopUrl: jest.fn(async () => undefined),
}));

test("sends an external click to the desktop opener and cancels WebView navigation", () => {
  render(
    <DesktopExternalLink href="https://docs.langchain.com/">
      来源
    </DesktopExternalLink>,
  );
  expect(fireEvent.click(screen.getByRole("link"))).toBe(false);
  expect(openDesktopUrl).toHaveBeenCalledWith("https://docs.langchain.com/");
});

test("preserves normal browser link behavior", () => {
  jest.mocked(isTauriWindow).mockReturnValueOnce(false);
  jest.mocked(openDesktopUrl).mockClear();
  render(
    <DesktopExternalLink href="https://docs.langchain.com/">
      来源
    </DesktopExternalLink>,
  );
  expect(fireEvent.click(screen.getByRole("link"))).toBe(true);
  expect(openDesktopUrl).not.toHaveBeenCalled();
});
