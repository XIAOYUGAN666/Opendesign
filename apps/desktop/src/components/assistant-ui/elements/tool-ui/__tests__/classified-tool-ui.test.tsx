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
