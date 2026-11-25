import { render, screen } from "@testing-library/react";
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
it("bounds the preview of large tool results and copies the full value", async () => {
  const user = userEvent.setup();
  const write = jest.spyOn(navigator.clipboard, "writeText");
  const result = JSON.stringify({
    start: "first finding",
    findings: Array.from({ length: 800 }, (_, index) => `finding ${index}`),
    end: "last source",
  });
  const { container } = render(<ToolStructuredResult result={result} />);
  const previews = container.querySelectorAll("pre");
  expect(previews.length).toBe(1);
  expect(previews[0]?.textContent?.length).toBeLessThan(4200);
  expect(previews[0]).toHaveTextContent("first finding");
  expect(previews[0]).toHaveTextContent("last source");
  expect(previews[0]).not.toHaveTextContent('"finding 400"');
  await user.click(screen.getByRole("button", { name: "复制完整 JSON" }));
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
