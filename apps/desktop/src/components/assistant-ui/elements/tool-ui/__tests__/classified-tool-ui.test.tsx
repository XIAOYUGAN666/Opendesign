import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { TerminalBlock } from "@/components/assistant-ui/elements/terminal-block";
import {
  ToolJSON,
  ToolStructuredResult,
} from "@/components/assistant-ui/elements/tool-ui/tool-content";
import userEvent from "@testing-library/user-event";
it("does not invent a successful exit when the exit code is unknown", () => {
  render(
    <TerminalBlock
      command="check"
      lines={["output"]}
      visibleCount={1}
      done
      exitCode={null}
    />,
  );
  expect(screen.getByText("状态未确认")).toBeVisible();
  expect(screen.queryByText("exit 0")).not.toBeInTheDocument();
});
it("keeps MCP media in its viewer instead of printing encoded JSON", () => {
  const { container } = render(
    <ToolStructuredResult
      result={{
        content: [{ type: "image", data: "AQIDBA==", mimeType: "image/png" }],
      }}
    />,
  );
  expect(screen.getByAltText("MCP tool result image")).toHaveAttribute(
    "src",
    "data:image/png;base64,AQIDBA==",
  );
  expect(container).not.toHaveTextContent("AQIDBA==");
});
it("copies formatted JSON through the existing clipboard hook", async () => {
  const user = userEvent.setup();
  const write = jest.spyOn(navigator.clipboard, "writeText");
  render(<ToolJSON value={'{"include_layers":true}'} />);
  await user.click(screen.getByRole("button", { name: "复制 JSON" }));
  expect(write).toHaveBeenCalledWith('{\n  "include_layers": true\n}');
});
it("scrolls through every line of a long result and copies the full value", async () => {
  const user = userEvent.setup();
  const write = jest.spyOn(navigator.clipboard, "writeText");
  const result = JSON.stringify({
    start: "first finding",
    findings: Array.from({ length: 800 }, (_, index) => `finding ${index}`),
    end: "last source",
  });
  render(<ToolStructuredResult result={result} />);
  const viewport = screen.getByLabelText("完整 JSON 内容");
  const lines = viewport.querySelector('[data-slot="tool-json-lines"]');
  expect(lines).toHaveTextContent("first finding");
  expect(lines).not.toHaveTextContent('"finding 400"');
  const sharedBlock = lines?.querySelectorAll("pre")[1];
  expect(sharedBlock).toBeDefined();
  fireEvent.scroll(viewport, { target: { scrollTop: 40 * 18 } });
  expect(lines?.querySelector("pre")).toBe(sharedBlock);
  expect(lines).toHaveTextContent('"finding 40"');
  fireEvent.scroll(viewport, { target: { scrollTop: 400 * 18 } });
  await waitFor(() => expect(lines).toHaveTextContent('"finding 400"'));
  expect(lines).not.toHaveTextContent("first finding");
  fireEvent.scroll(viewport, { target: { scrollTop: 790 * 18 } });
  await waitFor(() => expect(lines).toHaveTextContent("last source"));
  expect(lines).toHaveTextContent('"finding 799"');
  await user.click(screen.getByRole("button", { name: "复制 JSON" }));
  expect(JSON.parse(jest.mocked(write).mock.lastCall![0])).toEqual(
    JSON.parse(result),
  );
});
it("keeps official theme classes and formats a standard null-artifact result", () => {
  const { container } = render(
    <ToolStructuredResult
      result={{ content: [{ type: "text", text: "Documentation" }] }}
      artifact={null}
    />,
  );
  expect(screen.queryByText("Result:")).not.toBeInTheDocument();
  expect(container.querySelector("pre.hidden")).toHaveClass("dark:block");
  expect(container.querySelector("pre.dark\\:hidden")).toBeInTheDocument();
});
